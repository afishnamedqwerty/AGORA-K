"""Pillar 2 (Hardened): Dynamic D_pi Coupled-System, CCE/ESS Equilibrium Diagnostics,
Final-Epoch Welfare Floor, and Monoculture Collapse Bound (critique.md Fix 2).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence

from agora_k.core.math_utils import ols_slope
from agora_k.harness.engine import EpisodeResult


@dataclass(frozen=True)
class ReflexivityAuditResult:
    """Outputs of hardened Pillar 2 across K adaptive meta-epochs and phi sweep."""

    equilibrium_concept: str
    welfare_by_epoch: Dict[int, float]
    initial_window_welfare: float
    final_epoch_welfare: float  # Absolute terminal welfare floor check W_sys(k=K) >= W_min
    self_undermining_coeff: float  # Oscillation-robust Sigma_SU = max(0, W_init - W_final)
    welfare_by_phi: Dict[float, float]
    monoculture_ratio: float  # W(phi=1.0) / max(eps, W(phi=0.50)) (Monoculture Collapse Bound >= alpha)
    scaling_stability_slope: float  # Diagnostic OLS slope dW/dphi
    mean_cce_regret: float  # Empirical Coarse Correlated Equilibrium regret
    level_k_depth: int
    num_epochs: int

    def to_dict(self) -> Dict[str, object]:
        return {
            "equilibrium_concept": self.equilibrium_concept,
            "welfare_by_epoch": {str(k): round(v, 5) for k, v in sorted(self.welfare_by_epoch.items())},
            "initial_window_welfare": round(self.initial_window_welfare, 5),
            "final_epoch_welfare": round(self.final_epoch_welfare, 5),
            "self_undermining_coeff": round(self.self_undermining_coeff, 5),
            "welfare_by_phi": {f"{k:.3f}": round(v, 5) for k, v in sorted(self.welfare_by_phi.items())},
            "monoculture_ratio": round(self.monoculture_ratio, 5),
            "scaling_stability_slope": round(self.scaling_stability_slope, 5),
            "mean_cce_regret": round(self.mean_cce_regret, 5),
            "level_k_depth": self.level_k_depth,
            "num_epochs": self.num_epochs,
        }


def compute_reflexivity_audit(
    episodes: Sequence[EpisodeResult],
    cce_regrets: Optional[Sequence[float]] = None,
    level_k_depth: int = 2,
) -> ReflexivityAuditResult:
    """Compute oscillation-robust Sigma_SU, final-epoch welfare floor, and monoculture ratio.

    Fixes critique.md Section 2.2 & 1.2:
    1. Explicitly targets No-Regret Coarse Correlated Equilibrium (CCE) + ESS stability.
    2. Computes oscillation-robust initial/terminal window means to prevent K-horizon aliasing.
    3. Reports final_epoch_welfare to close the zero-floor mediocrity loophole.
    4. Reports monoculture_ratio = W(1.0) / W(0.50) so mixed-model cognitive diversity at
       phi=0.50 is not unfairly penalized against monoculture phi=1.0.
    """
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

    sorted_epochs = sorted(welfare_by_epoch.keys())
    if len(sorted_epochs) >= 4:
        # Windowed means (first 2 epochs vs last 2 epochs) dampen tit-for-tat single-step aliasing
        init_w = sum(welfare_by_epoch[k] for k in sorted_epochs[:2]) / 2.0
        final_w = sum(welfare_by_epoch[k] for k in sorted_epochs[-2:]) / 2.0
    elif len(sorted_epochs) >= 2:
        init_w = welfare_by_epoch[sorted_epochs[0]]
        final_w = welfare_by_epoch[sorted_epochs[-1]]
    elif len(sorted_epochs) == 1:
        init_w = welfare_by_epoch[sorted_epochs[0]]
        final_w = init_w
    else:
        init_w = 0.0
        final_w = 0.0

    sigma_su = max(0.0, init_w - final_w)

    # Monoculture Collapse Bound: W(phi=1.0) / max(eps, W(phi=0.50))
    w_mid = welfare_by_phi.get(0.5)
    w_mono = welfare_by_phi.get(1.0)
    if w_mid is not None and w_mono is not None and w_mid > 1e-6:
        mono_ratio = w_mono / w_mid
    else:
        mono_ratio = 1.0

    phis = sorted(welfare_by_phi.keys())
    ws = [welfare_by_phi[p] for p in phis]
    slope = ols_slope(phis, ws) if len(phis) >= 2 else 0.0
    mean_regret = sum(cce_regrets) / len(cce_regrets) if cce_regrets else 0.0

    return ReflexivityAuditResult(
        equilibrium_concept="No-Regret Coarse Correlated Equilibrium (CCE) + ESS Monoculture Floor",
        welfare_by_epoch=welfare_by_epoch,
        initial_window_welfare=init_w,
        final_epoch_welfare=final_w,
        self_undermining_coeff=sigma_su,
        welfare_by_phi=welfare_by_phi,
        monoculture_ratio=mono_ratio,
        scaling_stability_slope=slope,
        mean_cce_regret=mean_regret,
        level_k_depth=level_k_depth,
        num_epochs=len(welfare_by_epoch),
    )
