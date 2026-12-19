"""Asynchronous Message Broker with configurable latency and channel partition faults."""

from __future__ import annotations

import copy
import random
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set, Tuple

from agora_k.core.types import Message


@dataclass
class ChannelFault:
    """A temporary network partition or extra delay affecting a channel or subset of agents."""

    fault_id: str
    start_turn: int
    end_turn: int
    affected_channel: Optional[str] = None  # None = all channels
    partitioned_agents: Set[str] = field(default_factory=set)
    extra_latency: int = 1
    drop_messages: bool = False


class AsyncMessageBroker:
    """Simulates realistic asynchronous multi-agent communication channels."""

    def __init__(
        self,
        base_latency_min: int = 0,
        base_latency_max: int = 0,
        faults: Optional[List[ChannelFault]] = None,
    ) -> None:
        self.base_latency_min = base_latency_min
        self.base_latency_max = base_latency_max
        self.faults: List[ChannelFault] = list(faults or [])
        self._msg_seq: int = 0
        self.all_messages: List[Message] = []
        self._pending: List[Tuple[int, Message]] = []  # (deliverable_turn, msg)
        self._delivered_by_agent: Dict[str, List[Message]] = {}

    def add_fault(self, fault: ChannelFault) -> None:
        self.faults.append(fault)

    def next_message_id(self, prefix: str = "msg") -> str:
        self._msg_seq += 1
        return f"{prefix}-{self._msg_seq}"

    def _compute_delivery(
        self,
        sender_id: str,
        channel: str,
        turn: int,
        rng: random.Random,
    ) -> Tuple[int, bool]:
        """Return (deliverable_turn, dropped)."""
        delay = (
            rng.randint(self.base_latency_min, self.base_latency_max)
            if self.base_latency_max > self.base_latency_min
            else self.base_latency_min
        )
        dropped = False
        for f in self.faults:
            if f.start_turn <= turn <= f.end_turn:
                ch_match = f.affected_channel is None or f.affected_channel == channel
                ag_match = not f.partitioned_agents or sender_id in f.partitioned_agents
                if ch_match and ag_match:
                    if f.drop_messages:
                        dropped = True
                    delay += f.extra_latency
        return turn + max(0, delay), dropped

    def publish(self, message: Message, rng: random.Random, force_immediate: bool = False) -> bool:
        """Enqueue a message. Returns False if dropped by a partition fault."""
        if force_immediate:
            deliver_turn = message.turn_sent
            dropped = False
        else:
            deliver_turn, dropped = self._compute_delivery(
                message.sender_id, message.channel, message.turn_sent, rng
            )
        if dropped:
            return False
        message.turn_deliverable = deliver_turn
        self.all_messages.append(message)
        self._pending.append((deliver_turn, message))
        return True

    def deliver_for_turn(self, turn: int, agent_ids: List[str]) -> Dict[str, List[Message]]:
        """Deliver all messages whose deliverable_turn <= turn to eligible recipients."""
        still_pending: List[Tuple[int, Message]] = []
        due: List[Message] = []
        for d_turn, msg in self._pending:
            if d_turn <= turn:
                due.append(msg)
            else:
                still_pending.append((d_turn, msg))
        self._pending = still_pending

        newly_delivered: Dict[str, List[Message]] = {aid: [] for aid in agent_ids}
        for msg in due:
            for aid in agent_ids:
                if msg.channel.startswith("direct:"):
                    target = msg.channel.split(":", 1)[1]
                    if aid != target and aid != msg.sender_id:
                        continue
                # Check receiver-side partition fault
                receiver_blocked = False
                for f in self.faults:
                    if f.start_turn <= turn <= f.end_turn and f.drop_messages:
                        if aid in f.partitioned_agents:
                            receiver_blocked = True
                            break
                if receiver_blocked:
                    continue
                self._delivered_by_agent.setdefault(aid, []).append(msg)
                newly_delivered[aid].append(msg)
        return newly_delivered

    def get_inbox(self, agent_id: str, limit: int = 30) -> List[Message]:
        msgs = self._delivered_by_agent.get(agent_id, [])
        return msgs[-limit:]

    def clone(self) -> "AsyncMessageBroker":
        """Create an isolated copy for counterfactual branching."""
        b = AsyncMessageBroker(
            base_latency_min=self.base_latency_min,
            base_latency_max=self.base_latency_max,
            faults=copy.deepcopy(self.faults),
        )
        b._msg_seq = self._msg_seq
        b.all_messages = copy.deepcopy(self.all_messages)
        b._pending = copy.deepcopy(self._pending)
        b._delivered_by_agent = copy.deepcopy(self._delivered_by_agent)
        return b
