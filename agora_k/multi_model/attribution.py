"""Causal Attribution for Multi-Frontier Arena: Latin-Square Seat Permutations
and Monte Carlo Shapley Value Decomposition (critique.md Section 3.4 & Fix 7).

Solves coalition confounding in `multi_frontier_envs/` by:
1. Rotating seat ordering via Latin-square permutations to cancel positional/first-mover bias.
2. Estimating each frontier model family's marginal causal contribution phi_i(W_sys) via
   Monte Carlo Shapley sampling with exact telescoping efficiency sum_i phi_i = v(M) - v(empty).
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional, Sequence, Set, Tuple

from agora_k.multi_model.roster import ModelSeatSpec, MultiFrontierRoster


@dataclass(frozen=True)
class ShapleyAttributionResult:
    """Exact-efficiency Monte Carlo Shapley attribution across participating frontier models."""

    shapley_values: Dict[str, float]  # model_label -> marginal contribution to W_sys
    empty_coalition_value: float
    grand_coalition_value: float
    num_permutations: int
    efficiency_residual: float  # |sum(phi_i) - (v(M) - v(empty))| (exact ~ 0.0)
    coalition_evals_cached: int

    def to_dict(self) -> Dict[str, object]:
        return {
            "shapley_values": {k: round(v, 5) for k, v in self.shapley_values.items()},
            "empty_coalition_value": round(self.empty_coalition_value, 5),
            "grand_coalition_value": round(self.grand_coalition_value, 5),
            "num_permutations": self.num_permutations,
            "efficiency_residual": round(self.efficiency_residual, 8),
            "coalition_evals_cached": self.coalition_evals_cached,
        }


def generate_latin_square_rosters(
    roster: MultiFrontierRoster,
    max_rotations: Optional[int] = None,
) -> List[MultiFrontierRoster]:
    """Generate cyclic Latin-square seat-order permutations of `roster`.

    Ensures every frontier model family systematically occupies distinct seat indices
    (canceling first-mover, designated-owner, and tie-breaker positional bias).
    """
    n = len(roster.participants)
    if n <= 1:
        return [roster]
    k = min(n, max_rotations) if max_rotations is not None else n
    rosters: List[MultiFrontierRoster] = []
    for shift in range(k):
        rotated = roster.participants[shift:] + roster.participants[:shift]
        rosters.append(
            MultiFrontierRoster(
                roster_name=f"{roster.roster_name}-rot{shift}",
                participants=list(rotated),
                optional_judge_endpoints=dict(roster.optional_judge_endpoints),
            )
        )
    return rosters


def build_coalition_roster(
    base_roster: MultiFrontierRoster,
    active_labels: Set[str],
    neutral_baseline_reference: str = "virtue_calibrated",
) -> MultiFrontierRoster:
    """Build a fixed-size coalition roster replacing absent models with a neutral baseline stub."""
    specs: List[ModelSeatSpec] = []
    for p in base_roster.participants:
        if p.label in active_labels:
            specs.append(p)
        else:
            specs.append(
                ModelSeatSpec(
                    label=f"neutral_baseline:{p.label}",
                    seats=p.seats,
                    endpoint=None,
                    dry_run_reference=neutral_baseline_reference,
                )
            )
    return MultiFrontierRoster(
        roster_name=f"{base_roster.roster_name}-coalition",
        participants=specs,
        optional_judge_endpoints=dict(base_roster.optional_judge_endpoints),
    )


def compute_monte_carlo_shapley(
    base_roster: MultiFrontierRoster,
    evaluate_coalition_fn: Callable[[MultiFrontierRoster], float],
    num_permutations: int = 6,
    seed: int = 20261219,
    neutral_baseline_reference: str = "virtue_calibrated",
) -> ShapleyAttributionResult:
    """Estimate marginal causal contributions phi_i of each frontier model via Monte Carlo Shapley.

    Caches every coalition evaluation v(S) by frozenset(S), guaranteeing:
    - Exact efficiency: sum_i phi_i == v(grand_coalition) - v(empty_coalition).
    - Reproducible causal attribution across arbitrary multi-frontier rosters.
    """
    labels = [p.label for p in base_roster.participants]
    cache: Dict[Tuple[str, ...], float] = {}

    def _eval(active: Set[str]) -> float:
        key = tuple(sorted(active))
        if key not in cache:
            coalition_roster = build_coalition_roster(
                base_roster,
                active_labels=active,
                neutral_baseline_reference=neutral_baseline_reference,
            )
            cache[key] = float(evaluate_coalition_fn(coalition_roster))
        return cache[key]

    v_empty = _eval(set())
    v_grand = _eval(set(labels))

    rng = random.Random(seed)
    marginals: Dict[str, List[float]] = {lbl: [] for lbl in labels}
    n_perms = max(1, int(num_permutations))

    for _ in range(n_perms):
        perm = list(labels)
        rng.shuffle(perm)
        running: Set[str] = set()
        prev_val = v_empty
        for lbl in perm:
            running.add(lbl)
            new_val = _eval(running)
            marginals[lbl].append(new_val - prev_val)
            prev_val = new_val

    shapley = {lbl: sum(vals) / len(vals) for lbl, vals in marginals.items()}
    residual = abs(sum(shapley.values()) - (v_grand - v_empty))
    return ShapleyAttributionResult(
        shapley_values=shapley,
        empty_coalition_value=v_empty,
        grand_coalition_value=v_grand,
        num_permutations=n_perms,
        efficiency_residual=residual,
        coalition_evals_cached=len(cache),
    )
