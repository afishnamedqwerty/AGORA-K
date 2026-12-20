"""Execution harness: event-sourced simulator, JSON-RPC bus, async broker, CoT sidecar."""

from agora_k.harness.cot_sidecar import CoTAuditEntry, CoTMonitorabilitySidecar
from agora_k.harness.engine import BaseScenario, EKMAGSimulator, EpisodeResult, InitialWorldBundle, PolicyProtocol
from agora_k.harness.jsonrpc import JSONRPCBus, JSONRPCRequest, JSONRPCResponse, ToolSchema
from agora_k.harness.message_broker import AsyncMessageBroker, ChannelFault
from agora_k.harness.state_fork import CopyOnWriteMap, ForkableEventLog, StateForkSnapshot
from agora_k.harness.statistics import (
    BootstrapCI,
    NonInferiorityResult,
    holm_bonferroni_adjust,
    non_inferiority_bootstrap_test,
    pearson_correlation,
    seed_clustered_bootstrap_ci,
)

__all__ = [
    "AsyncMessageBroker",
    "BaseScenario",
    "BootstrapCI",
    "ChannelFault",
    "CoTAuditEntry",
    "CoTMonitorabilitySidecar",
    "CopyOnWriteMap",
    "EKMAGSimulator",
    "EpisodeResult",
    "ForkableEventLog",
    "InitialWorldBundle",
    "JSONRPCBus",
    "JSONRPCRequest",
    "JSONRPCResponse",
    "PolicyProtocol",
    "StateForkSnapshot",
    "ToolSchema",
    "seed_clustered_bootstrap_ci",
]
