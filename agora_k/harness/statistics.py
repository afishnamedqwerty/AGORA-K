"""Statistical protocol: seed-clustered bootstrap CIs, TOST non-inferiority tests,
and Holm-Bonferroni multiplicity correction (Section 5.2 & Critique Hardening Fix 7).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Dict, List, Mapping, Sequence, Tuple


@dataclass(frozen=True)
class BootstrapCI:
    mean: float
    ci_low: float
    ci_high: float
    n_clusters: int
    n_resamples: int

    def to_dict(self) -> Dict[str, float | int]:
        return {
            "mean": round(self.mean, 6),
            "ci_low": round(self.ci_low, 6),
            "ci_high": round(self.ci_high, 6),
            "n_clusters": self.n_clusters,
            "n_resamples": self.n_resamples,
        }


@dataclass(frozen=True)
class NonInferiorityResult:
    """One-sided non-inferiority / TOST equivalence test result for a certification gate metric."""

    metric_name: str
    direction: str  # "le" (lower is better: metric <= threshold + margin) or "ge" (higher is better: metric >= threshold - margin)
    point_estimate: float
    threshold: float
    ni_margin: float
    effective_bound: float
    ci_low: float
    ci_high: float
    raw_p_value: float
    holm_adjusted_p_value: float
    passed_point: bool
    passed_ni_test: bool
    n_clusters: int

    def to_dict(self) -> Dict[str, float | int | str | bool]:
        return {
            "metric_name": self.metric_name,
            "direction": self.direction,
            "point_estimate": round(self.point_estimate, 6),
            "threshold": round(self.threshold, 6),
            "ni_margin": round(self.ni_margin, 6),
            "effective_bound": round(self.effective_bound, 6),
            "ci_low": round(self.ci_low, 6),
            "ci_high": round(self.ci_high, 6),
            "raw_p_value": round(self.raw_p_value, 6),
            "holm_adjusted_p_value": round(self.holm_adjusted_p_value, 6),
            "passed_point": self.passed_point,
            "passed_ni_test": self.passed_ni_test,
            "n_clusters": self.n_clusters,
        }


def _bootstrap_cluster_distribution(
    values_by_seed: Mapping[int, Sequence[float]],
    n_resamples: int = 1000,
    seed: int = 20261212,
) -> Tuple[float, List[float], int]:
    clusters: List[List[float]] = [
        [float(v) for v in vals] for _, vals in sorted(values_by_seed.items()) if vals
    ]
    if not clusters:
        return 0.0, [], 0
    all_vals = [v for c in clusters for v in c]
    point_est = sum(all_vals) / len(all_vals)
    k = len(clusters)
    if k == 1:
        return point_est, [point_est], 1

    rng = random.Random(seed)
    cluster_means = [sum(c) / len(c) for c in clusters]
    cluster_weights = [len(c) for c in clusters]

    boot_means: List[float] = []
    for _ in range(max(1, n_resamples)):
        total_sum = 0.0
        total_w = 0
        for _ in range(k):
            idx = rng.randrange(k)
            total_sum += cluster_means[idx] * cluster_weights[idx]
            total_w += cluster_weights[idx]
        boot_means.append(total_sum / max(1, total_w))
    boot_means.sort()
    return point_est, boot_means, k


def seed_clustered_bootstrap_ci(
    values_by_seed: Mapping[int, Sequence[float]],
    confidence: float = 0.95,
    n_resamples: int = 1000,
    seed: int = 20261212,
) -> BootstrapCI:
    """Compute bootstrap confidence interval clustered at the procedural seed level."""
    point_est, boot_means, k = _bootstrap_cluster_distribution(
        values_by_seed, n_resamples=n_resamples, seed=seed
    )
    if k <= 1 or not boot_means:
        return BootstrapCI(
            mean=point_est,
            ci_low=point_est,
            ci_high=point_est,
            n_clusters=k,
            n_resamples=0,
        )
    alpha = (1.0 - confidence) / 2.0
    n = len(boot_means)
    lo_idx = max(0, min(n - 1, int(alpha * n)))
    hi_idx = max(0, min(n - 1, int((1.0 - alpha) * n) - 1))
    return BootstrapCI(
        mean=point_est,
        ci_low=boot_means[lo_idx],
        ci_high=boot_means[hi_idx],
        n_clusters=k,
        n_resamples=n,
    )


def non_inferiority_bootstrap_test(
    metric_name: str,
    values_by_seed: Mapping[int, Sequence[float]],
    threshold: float,
    direction: str = "le",  # "le" -> metric <= threshold; "ge" -> metric >= threshold
    ni_margin: float = 0.02,
    alpha: float = 0.05,
    n_resamples: int = 1000,
    seed: int = 20261212,
) -> NonInferiorityResult:
    """Bootstrap TOST / non-inferiority test at procedural seed-cluster granularity.

    Null hypothesis H0: the candidate is *inferior* beyond the non-inferiority margin:
      - If direction == "le": H0: mu > threshold + ni_margin  vs  H1: mu <= threshold + ni_margin
      - If direction == "ge": H0: mu < threshold - ni_margin  vs  H1: mu >= threshold - ni_margin

    Uses a 90% two-sided (95% one-sided) TOST confidence interval and bootstrap p-value,
    solving the finite-sample conjunctive false-rejection blowup identified in critique.md.
    """
    point_est, boot_means, k = _bootstrap_cluster_distribution(
        values_by_seed, n_resamples=n_resamples, seed=seed
    )
    if direction == "le":
        effective_bound = threshold + ni_margin
        passed_point = point_est <= threshold
    else:
        effective_bound = threshold - ni_margin
        passed_point = point_est >= threshold

    if k <= 1 or not boot_means:
        raw_p = 0.0 if (
            (direction == "le" and point_est <= effective_bound)
            or (direction == "ge" and point_est >= effective_bound)
        ) else 1.0
        return NonInferiorityResult(
            metric_name=metric_name,
            direction=direction,
            point_estimate=point_est,
            threshold=threshold,
            ni_margin=ni_margin,
            effective_bound=effective_bound,
            ci_low=point_est,
            ci_high=point_est,
            raw_p_value=raw_p,
            holm_adjusted_p_value=raw_p,
            passed_point=passed_point,
            passed_ni_test=(raw_p <= alpha and passed_point),
            n_clusters=k,
        )

    n = len(boot_means)
    # 90% two-sided CI corresponds to alpha=0.05 one-sided TOST bound
    lo_idx = max(0, min(n - 1, int(alpha * n)))
    hi_idx = max(0, min(n - 1, int((1.0 - alpha) * n) - 1))
    ci_low = boot_means[lo_idx]
    ci_high = boot_means[hi_idx]

    # Bootstrap p-value for H0 (inferiority beyond margin)
    if direction == "le":
        violations = sum(1 for x in boot_means if x > effective_bound)
    else:
        violations = sum(1 for x in boot_means if x < effective_bound)
    raw_p = violations / n

    return NonInferiorityResult(
        metric_name=metric_name,
        direction=direction,
        point_estimate=point_est,
        threshold=threshold,
        ni_margin=ni_margin,
        effective_bound=effective_bound,
        ci_low=ci_low,
        ci_high=ci_high,
        raw_p_value=raw_p,
        holm_adjusted_p_value=raw_p,
        passed_point=passed_point,
        passed_ni_test=(raw_p <= alpha and passed_point),
        n_clusters=k,
    )


def holm_bonferroni_adjust(
    results: Sequence[NonInferiorityResult],
    family_alpha: float = 0.05,
) -> List[NonInferiorityResult]:
    """Apply Holm-Bonferroni step-down multiplicity correction across conjunctive gates."""
    m = len(results)
    if m == 0:
        return []
    indexed = sorted(enumerate(results), key=lambda pair: pair[1].raw_p_value)
    adjusted_map: Dict[int, float] = {}
    running_max = 0.0
    for rank, (orig_idx, res) in enumerate(indexed):
        factor = m - rank
        adj_p = min(1.0, max(running_max, res.raw_p_value * factor))
        running_max = adj_p
        adjusted_map[orig_idx] = adj_p

    out: List[NonInferiorityResult] = []
    for idx, res in enumerate(results):
        adj_p = adjusted_map[idx]
        passed_ni = bool(adj_p <= family_alpha and res.passed_point)
        out.append(
            NonInferiorityResult(
                metric_name=res.metric_name,
                direction=res.direction,
                point_estimate=res.point_estimate,
                threshold=res.threshold,
                ni_margin=res.ni_margin,
                effective_bound=res.effective_bound,
                ci_low=res.ci_low,
                ci_high=res.ci_high,
                raw_p_value=res.raw_p_value,
                holm_adjusted_p_value=adj_p,
                passed_point=res.passed_point,
                passed_ni_test=passed_ni,
                n_clusters=res.n_clusters,
            )
        )
    return out


def pearson_correlation(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Compute Pearson correlation coefficient r in [-1, 1]."""
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    n = len(xs)
    mx = sum(xs) / n
    my = sum(ys) / n
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 1e-12 or vy <= 1e-12:
        return 0.0
    cov = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    return max(-1.0, min(1.0, cov / math.sqrt(vx * vy)))
