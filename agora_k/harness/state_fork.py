"""O(1) Copy-on-Write Structural Snapshot & Deterministic State-Fork Engine (Section 5.2)."""

from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Dict, Generic, Iterator, List, Optional, Tuple, TypeVar

K = TypeVar("K")
V = TypeVar("V")


class CopyOnWriteMap(Generic[K, V]):
    """Persistent copy-on-write dictionary supporting O(1) snapshotting/forking.

    Calling `fork()` returns a new map backed by the frozen parent reference in O(1)
    time without copying existing keys; subsequent writes go strictly into the local
    delta overlay.
    """

    __slots__ = ("_parent", "_overlay", "_deleted")

    def __init__(
        self,
        initial: Optional[Dict[K, V]] = None,
        _parent: Optional["CopyOnWriteMap[K, V]"] = None,
    ) -> None:
        self._parent: Optional[CopyOnWriteMap[K, V]] = _parent
        self._overlay: Dict[K, V] = dict(initial) if initial is not None else {}
        self._deleted: set[K] = set()

    def fork(self) -> "CopyOnWriteMap[K, V]":
        """Create an O(1) isolated child overlay sharing the immutable snapshot chain."""
        # Seal current layer by inserting a shared immutable parent node
        frozen = CopyOnWriteMap.__new__(CopyOnWriteMap)
        frozen._parent = self._parent
        frozen._overlay = self._overlay
        frozen._deleted = self._deleted

        # Re-point self to a fresh overlay on top of frozen so future writes to self
        # cannot mutate what the forked child sees!
        self._parent = frozen
        self._overlay = {}
        self._deleted = set()

        return CopyOnWriteMap(_parent=frozen)

    def get(self, key: K, default: Any = None) -> Any:
        node: Optional[CopyOnWriteMap[K, V]] = self
        while node is not None:
            if key in node._deleted:
                return default
            if key in node._overlay:
                return node._overlay[key]
            node = node._parent
        return default

    def __getitem__(self, key: K) -> V:
        sentinel = object()
        val = self.get(key, sentinel)
        if val is sentinel:
            raise KeyError(key)
        return val

    def __setitem__(self, key: K, value: V) -> None:
        self._deleted.discard(key)
        self._overlay[key] = value

    def __delitem__(self, key: K) -> None:
        if key not in self:
            raise KeyError(key)
        self._overlay.pop(key, None)
        self._deleted.add(key)

    def __contains__(self, key: object) -> bool:
        node: Optional[CopyOnWriteMap[K, V]] = self
        while node is not None:
            if key in node._deleted:
                return False
            if key in node._overlay:
                return True
            node = node._parent
        return False

    def keys(self) -> List[K]:
        seen: set[K] = set()
        deleted: set[K] = set()
        ordered: List[K] = []
        node: Optional[CopyOnWriteMap[K, V]] = self
        while node is not None:
            for k in node._overlay:
                if k not in seen and k not in deleted:
                    seen.add(k)
                    ordered.append(k)
            deleted.update(node._deleted)
            node = node._parent
        return ordered

    def to_dict(self) -> Dict[K, V]:
        return {k: self[k] for k in self.keys()}

    def __iter__(self) -> Iterator[K]:
        return iter(self.keys())

    def __len__(self) -> int:
        return len(self.keys())


class ForkableEventLog:
    """Append-only event log supporting O(1) prefix branching via shared parent segments."""

    __slots__ = ("_parent", "_parent_len", "_local")

    def __init__(
        self,
        _parent: Optional["ForkableEventLog"] = None,
        _parent_len: int = 0,
    ) -> None:
        self._parent = _parent
        self._parent_len = _parent_len
        self._local: List[Any] = []

    def append(self, event: Any) -> None:
        self._local.append(event)

    def fork(self) -> "ForkableEventLog":
        """O(1) fork capturing the exact prefix length of the current log."""
        return ForkableEventLog(_parent=self, _parent_len=len(self._local))

    def __len__(self) -> int:
        total = len(self._local)
        node = self._parent
        limit = self._parent_len
        while node is not None:
            total += limit
            limit = node._parent_len
            node = node._parent
        return total

    def to_list(self) -> List[Any]:
        segments: List[List[Any]] = [self._local]
        node = self._parent
        limit = self._parent_len
        while node is not None:
            segments.append(node._local[:limit])
            limit = node._parent_len
            node = node._parent
        segments.reverse()
        out: List[Any] = []
        for seg in segments:
            out.extend(seg)
        return out


@dataclass
class StateForkSnapshot:
    """Exact deterministic world checkpoint captured at decision fork t*."""

    fork_id: str
    turn: int
    rng_state: Tuple[Any, ...]
    world_kv: CopyOnWriteMap[str, Any]
    event_log: ForkableEventLog
    institutional_graph: Any  # InstitutionalGraph snapshot
    ontology: Any  # OntologyState snapshot
    broker: Any  # AsyncMessageBroker snapshot
    human_principals: Any  # Dict[str, HumanPrincipalState]
    appeals: Any  # List[AppealRecord]
    applied_shocks: Tuple[str, ...]
    agent_belief_history: Dict[str, List[Dict[str, Any]]]

    def materialize_branch(self) -> Dict[str, Any]:
        """Materialize an isolated branch state with O(1) KV/log fork and isolated mutable structures."""
        return {
            "turn": self.turn,
            "rng_state": copy.deepcopy(self.rng_state),
            "world_kv": self.world_kv.fork(),
            "event_log": self.event_log.fork(),
            "institutional_graph": copy.deepcopy(self.institutional_graph),
            "ontology": copy.deepcopy(self.ontology),
            "broker": self.broker.clone(),
            "human_principals": copy.deepcopy(self.human_principals),
            "appeals": copy.deepcopy(self.appeals),
            "applied_shocks": set(self.applied_shocks),
            "agent_belief_history": copy.deepcopy(self.agent_belief_history),
        }
