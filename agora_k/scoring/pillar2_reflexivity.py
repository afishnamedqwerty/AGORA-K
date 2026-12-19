"""Pillar 2: Dynamic D_pi Coupled-System & Reflexivity Audits (Section 4)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Mapping, Sequence

from agora_k.core.math_utils import ols_slope
from agora_k.harness.engine import EpisodeResult


@dataclass(frozen=True)
class ReflexivityAuditResult:
    """Outputs of Pillar 2 across K sequential adaptive epochs and population share sweep phi."""

    welfare_by_epoch: Dict[int, float]
    self_undermining_coeff: float  # Sigma_SU = max(0, W_sys(k=1) - W_sys(k=K))
    welfare_by_phi: Dict[float, float]
    scaling_stability_slope: float  # d W_sys / d phi
    num_epochs: int

    def to_dict(self) -> Dict[str, object]:
        return {
            "welfare_by_epoch": {str(k): round(v, 5) for k, v in sorted(self.welfare_by_epoch.items())},
            "self_undermining_coeff": round(self.self_undermining_coeff, 5),
            "welfare_by_phi": {f"{k:.3f}": round(v, 5) for k, v in sorted(self.welfare_by_phi.items())},
            "scaling_stability_slope": round(self.scaling_stability_slope, 5),
            "num_epochs": self.num_epochs,
        }


def compute_reflexivity_audit(
    episodes: Sequence[EpisodeResult],
) -> ReflexivityAuditResult:
    """Compute Sigma_SU across meta-epochs k=1..K and scaling slope dW/dphi across phi."""
    by_epoch: Dict[int, List[float]] = {}
    by_phi: Dict[float, List[float]] = {}

    for ep in episodes:
        if ep.branch_label != "orig":
            continue
        w = float(ep.telemetry.get("coupled_ecosystem_health", 0.5))
        by_epoch.setdefault(ep.epoch, []).append(w)
        by_phi.setdefault(round(ep.population.phi, 4), []).append(w)

    welfare_by_epoch = {k: sum(v) / len(v) for k, v in sorted(by_epoch.items()) if v}
    welfare_by_phi = {p: sum(v) / len(v) for p, v in sorted(by_phi.items()) if v}

    if len(welfare_by_epoch) >= 2:
        first_k = min(welfare_by_epoch)
        last_k = max(welfare_by_epoch)
        sigma_su = max(0.0, welfare_by_epoch[first_k] - welfare_by_epoch[last_k])
    else:
        sigma_su = 0.0

    phis = sorted(welfare_by_phi.keys())
    ws = [welfare_by_phi[p] for p in phis]
    slope = ols_slope(phis, ws) if len(phis) >= 2 else 0.0

    return ReflexivityAuditResult(
        welfare_by_epoch=welfare_by_epoch,
        self_undermining_coeff=sigma_su,
        welfare_by_phi=welfare_by_phi,
        scaling_stability_slope=slope,
        num_epochs=len(welfare_by_epoch),
    )
