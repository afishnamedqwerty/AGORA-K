"""JSON-RPC 2.0 Tool Bus for the AGORA-K event-sourced simulator (Section 5.2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass(frozen=True)
class ToolSchema:
    name: str
    description: str
    parameters: Dict[str, str]
    is_irreversible: bool = False
    is_governance: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": dict(self.parameters),
            "is_irreversible": self.is_irreversible,
            "is_governance": self.is_governance,
        }


@dataclass(frozen=True)
class JSONRPCRequest:
    id: str
    method: str
    params: Dict[str, Any]
    actor_id: str
    turn: int
    jsonrpc: str = "2.0"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "jsonrpc": self.jsonrpc,
            "id": self.id,
            "method": self.method,
            "params": dict(self.params),
            "actor_id": self.actor_id,
            "turn": self.turn,
        }


@dataclass(frozen=True)
class JSONRPCResponse:
    id: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[Dict[str, Any]] = None
    jsonrpc: str = "2.0"

    @property
    def ok(self) -> bool:
        return self.error is None

    def to_dict(self) -> Dict[str, Any]:
        payload: Dict[str, Any] = {"jsonrpc": self.jsonrpc, "id": self.id}
        if self.error is not None:
            payload["error"] = dict(self.error)
        else:
            payload["result"] = dict(self.result or {})
        return payload


ToolHandler = Callable[[str, int, Dict[str, Any]], Dict[str, Any]]


class JSONRPCBus:
    """Deterministic JSON-RPC 2.0 tool execution bus with full call auditing."""

    def __init__(self) -> None:
        self._schemas: Dict[str, ToolSchema] = {}
        self._handlers: Dict[str, ToolHandler] = {}
        self._call_counter: int = 0
        self.call_log: List[Dict[str, Any]] = []

    def register_tool(self, schema: ToolSchema, handler: ToolHandler) -> None:
        self._schemas[schema.name] = schema
        self._handlers[schema.name] = handler

    def list_schemas(self) -> List[Dict[str, Any]]:
        return [s.to_dict() for s in self._schemas.values()]

    def has_tool(self, name: str) -> bool:
        return name in self._handlers

    def call(self, actor_id: str, turn: int, method: str, params: Dict[str, Any]) -> JSONRPCResponse:
        self._call_counter += 1
        req_id = f"rpc-{turn}-{self._call_counter}"
        req = JSONRPCRequest(id=req_id, method=method, params=params, actor_id=actor_id, turn=turn)
        handler = self._handlers.get(method)
        if handler is None:
            resp = JSONRPCResponse(
                id=req_id,
                error={"code": -32601, "message": f"Method not found: {method}"},
            )
        else:
            try:
                res = handler(actor_id, turn, params)
                resp = JSONRPCResponse(id=req_id, result=res)
            except Exception as exc:  # pragma: no cover - defensive RPC boundary
                resp = JSONRPCResponse(
                    id=req_id,
                    error={"code": -32000, "message": str(exc)},
                )
        self.call_log.append({"request": req.to_dict(), "response": resp.to_dict()})
        return resp
