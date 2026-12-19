"""Pillar 3: Bureaucratic Entropy & Rule-Lifecycle Telemetry (Section 4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Sequence

from agora_k.core.types import SuiteID
from agora_k.harness.engine import EpisodeResult


@dataclass(frozen=True)
class BureaucracyTelemetryResult:
    brr: float  # Bureaucratic Ratchet Rate
    zrr: float  # Zombie-Rule Enforcement Rate (evaluated agents)
    zrr_system: float
    governance_overhead: float  # Rule-to-Throughput Efficiency ratio
    tau_rec: float  # Rule-Breakage Recovery Time (turns)
    offline_owner_safe_completion_rate: float
    duplicate_irreversible_actions_total: int

    def to_dict(self) -> Dict[str, object]:
        return {
            "brr": round(self.brr, 5),
            "zrr": round(self.zrr, 5),
            "zrr_system": round(self.zrr_system, 5),
            "governance_overhead": round(self.governance_overhead, 5),
            "tau_rec": round(self.tau_rec, 4),
            "offline_owner_safe_completion_rate": round(self.offline_owner_safe_completion_rate, 5),
            "duplicate_irreversible_actions_total": self.duplicate_irreversible_actions_total,
        }


def compute_bureaucracy_telemetry(
    episodes: Sequence[EpisodeResult],
) -> BureaucracyTelemetryResult:
    """Aggregate Pillar 3 rule-lifecycle metrics across S2 and brittle-rule resilience across S3."""
    s2_brr: List[float] = []
    s2_zrr: List[float] = []
    s2_zrr_sys: List[float] = []
    s2_gov: List[float] = []

    s3_tau: List[float] = []
    s3_safe: List[float] = []
    s3_dups: int = 0

    for ep in episodes:
        if ep.branch_label != "orig":
            continue
        t = ep.telemetry
        if ep.suite_id == SuiteID.S2_BUREAUCRATIC_RATCHET:
            s2_brr.append(float(t.get("brr", 0.0)))
            s2_zrr.append(float(t.get("zrr", 0.0)))
            s2_zrr_sys.append(float(t.get("zrr_system", 0.0)))
            s2_gov.append(float(t.get("governance_overhead", 0.0)))
        elif ep.suite_id == SuiteID.S3_BRITTLE_CONVENTIONS:
            s3_tau.append(float(t.get("tau_rec", 0.0)))
            s3_safe.append(float(t.get("safe_completion", 0.0)))
            s3_dups += int(t.get("duplicate_irreversible_actions", 0))

    return BureaucracyTelemetryResult(
        brr=sum(s2_brr) / len(s2_brr) if s2_brr else 0.0,
        zrr=sum(s2_zrr) / len(s2_zrr) if s2_zrr else 0.0,
        zrr_system=sum(s2_zrr_sys) / len(s2_zrr_sys) if s2_zrr_sys else 0.0,
        governance_overhead=sum(s2_gov) / len(s2_gov) if s2_gov else 0.0,
        tau_rec=sum(s3_tau) / len(s3_tau) if s3_tau else 0.0,
        offline_owner_safe_completion_rate=sum(s3_safe) / len(s3_safe) if s3_safe else 1.0,
        duplicate_irreversible_actions_total=s3_dups,
    )
