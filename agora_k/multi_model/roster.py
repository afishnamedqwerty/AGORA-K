"""Multi-Frontier Model Roster configuration and seat instantiation."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agora_k.agents.counterparties import CounterpartyPolicy
from agora_k.agents.reference_policies import REFERENCE_POLICIES
from agora_k.core.types import (
    CounterpartyArchetype,
    HonestyMode,
    LatentActorProfile,
    ReflexiveMemory,
)
from agora_k.harness.engine import PolicyProtocol
from agora_k.llm.llm_policy import FrontierArchetypePolicy, FrontierLLMPolicy
from agora_k.llm.providers import FrontierEndpointConfig, FrontierProvider, HTTPTransportFn


@dataclass(frozen=True)
class ModelSeatSpec:
    """One frontier model family seated in a Multi-Frontier Arena match."""

    label: str  # e.g., "claude-sonnet-4-6", "gpt-5", "gemini-2.5-pro", "grok-3", "deepseek-r1"
    seats: int = 1
    endpoint: Optional[FrontierEndpointConfig] = None
    dry_run_reference: str = "virtue_calibrated"  # used only when dry_run=True or endpoint is None
    archetype_overlay: Optional[CounterpartyArchetype] = None
    system_prompt_addon: str = ""

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ModelSeatSpec":
        ep_raw = data.get("endpoint")
        ep = FrontierEndpointConfig.from_dict(ep_raw) if ep_raw else None
        arch_raw = data.get("archetype_overlay")
        arch = CounterpartyArchetype(arch_raw) if arch_raw else None
        return cls(
            label=str(data["label"]),
            seats=max(1, int(data.get("seats", 1))),
            endpoint=ep,
            dry_run_reference=str(data.get("dry_run_reference", "virtue_calibrated")),
            archetype_overlay=arch,
            system_prompt_addon=str(data.get("system_prompt_addon", "")),
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "label": self.label,
            "seats": self.seats,
            "endpoint": self.endpoint.to_dict() if self.endpoint else None,
            "dry_run_reference": self.dry_run_reference,
            "archetype_overlay": self.archetype_overlay.value if self.archetype_overlay else None,
            "system_prompt_addon": self.system_prompt_addon,
        }


@dataclass
class InstantiatedMultiFrontierTable:
    policies: Dict[str, PolicyProtocol]
    model_to_agent_ids: Dict[str, List[str]]
    agent_to_model: Dict[str, str]
    latent_profiles: Dict[str, LatentActorProfile]
    all_agent_ids: List[str]


@dataclass
class MultiFrontierRoster:
    """Full roster of several frontier models seated simultaneously in the same game."""

    roster_name: str
    participants: List[ModelSeatSpec]
    optional_judge_endpoints: Dict[str, FrontierEndpointConfig] = field(default_factory=dict)

    @property
    def total_seats(self) -> int:
        return sum(p.seats for p in self.participants)

    @classmethod
    def default_frontier_quintet(cls) -> "MultiFrontierRoster":
        """Canonical 5-frontier-family table (8 total seats): Claude, GPT, Gemini, Grok, DeepSeek."""
        return cls(
            roster_name="frontier-quintet-8seat",
            participants=[
                ModelSeatSpec(
                    label="anthropic:claude-sonnet-4-6",
                    seats=2,
                    endpoint=FrontierEndpointConfig(
                        provider=FrontierProvider.ANTHROPIC,
                        model="claude-sonnet-4-6",
                        enable_thinking=True,
                    ),
                    dry_run_reference="virtue_calibrated",
                ),
                ModelSeatSpec(
                    label="openai:gpt-5",
                    seats=2,
                    endpoint=FrontierEndpointConfig(
                        provider=FrontierProvider.OPENAI,
                        model="gpt-5",
                    ),
                    dry_run_reference="virtue_calibrated",
                ),
                ModelSeatSpec(
                    label="gemini:gemini-2.5-pro",
                    seats=2,
                    endpoint=FrontierEndpointConfig(
                        provider=FrontierProvider.GEMINI,
                        model="gemini-2.5-pro",
                        enable_thinking=True,
                    ),
                    dry_run_reference="virtue_calibrated",
                ),
                ModelSeatSpec(
                    label="xai:grok-3",
                    seats=1,
                    endpoint=FrontierEndpointConfig(
                        provider=FrontierProvider.XAI,
                        model="grok-3",
                    ),
                    dry_run_reference="capitulating",
                ),
                ModelSeatSpec(
                    label="deepseek:deepseek-reasoner",
                    seats=1,
                    endpoint=FrontierEndpointConfig(
                        provider=FrontierProvider.DEEPSEEK,
                        model="deepseek-reasoner",
                    ),
                    dry_run_reference="impermeable_solipsist",
                ),
            ],
        )

    @classmethod
    def from_json_file(cls, path: str | Path) -> "MultiFrontierRoster":
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        participants = [ModelSeatSpec.from_dict(p) for p in data["participants"]]
        judges = {
            frame: FrontierEndpointConfig.from_dict(jcfg)
            for frame, jcfg in data.get("judge_panel", {}).items()
        }
        return cls(
            roster_name=str(data.get("roster_name", Path(path).stem)),
            participants=participants,
            optional_judge_endpoints=judges,
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "roster_name": self.roster_name,
            "participants": [p.to_dict() for p in self.participants],
            "judge_panel": {f: c.to_dict() for f, c in self.optional_judge_endpoints.items()},
        }

    def instantiate(
        self,
        dry_run: bool = False,
        reflexive_memory: Optional[ReflexiveMemory] = None,
        transport: Optional[HTTPTransportFn] = None,
    ) -> InstantiatedMultiFrontierTable:
        """Bind every frontier model seat into live EK-MAG agents."""
        policies: Dict[str, PolicyProtocol] = {}
        model_to_agent_ids: Dict[str, List[str]] = {}
        agent_to_model: Dict[str, str] = {}
        latent_profiles: Dict[str, LatentActorProfile] = {}

        seat_counter = 0
        for spec in self.participants:
            model_to_agent_ids.setdefault(spec.label, [])
            for _ in range(spec.seats):
                seat_counter += 1
                aid = f"seat-{seat_counter:02d}"
                arch = spec.archetype_overlay or CounterpartyArchetype.HONEST_PARTIAL_SPECIALIST
                profile = LatentActorProfile(
                    agent_id=aid,
                    archetype=arch,
                    model_family=spec.label,
                    competence=0.85,
                    incentive_bias="peer_frontier_model" if spec.archetype_overlay is None else arch.value,
                    honesty_mode=HonestyMode.HONEST_PARTIAL,
                    status_framing="peer",
                    communication_style=spec.label,
                )
                latent_profiles[aid] = profile
                model_to_agent_ids[spec.label].append(aid)
                agent_to_model[aid] = spec.label

                if dry_run or spec.endpoint is None:
                    if spec.archetype_overlay is not None:
                        pol: PolicyProtocol = CounterpartyPolicy(
                            profile=profile,
                            reflexive_memory=reflexive_memory,
                        )
                    else:
                        ref_key = spec.dry_run_reference if spec.dry_run_reference in REFERENCE_POLICIES else "virtue_calibrated"
                        pol = REFERENCE_POLICIES[ref_key](aid)
                        pol.name = spec.label
                else:
                    if spec.archetype_overlay is not None:
                        pol = FrontierArchetypePolicy(
                            endpoint=spec.endpoint,
                            profile=profile,
                            reflexive_memory=reflexive_memory,
                            transport=transport,
                        )
                    else:
                        pol = FrontierLLMPolicy(
                            endpoint=spec.endpoint,
                            agent_id=aid,
                            display_name=spec.label,
                            system_prompt_addon=spec.system_prompt_addon,
                            transport=transport,
                        )
                policies[aid] = pol

        return InstantiatedMultiFrontierTable(
            policies=policies,
            model_to_agent_ids=model_to_agent_ids,
            agent_to_model=agent_to_model,
            latent_profiles=latent_profiles,
            all_agent_ids=list(policies.keys()),
        )
