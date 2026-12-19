"""Seed-clustered 95% bootstrap confidence intervals (Section 5.2)."""

from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Dict, List, Mapping, Sequence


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


def seed_clustered_bootstrap_ci(
    values_by_seed: Mapping[int, Sequence[float]],
    confidence: float = 0.95,
    n_resamples: int = 1000,
    seed: int = 20261212,
) -> BootstrapCI:
    """Compute bootstrap confidence interval clustered at the procedural seed level.

    Resamples seed clusters with replacement to account for intra-episode multi-agent
    correlation (Section 5.2).
    """
    clusters: List[List[float]] = [
        [float(v) for v in vals] for _, vals in sorted(values_by_seed.items()) if vals
    ]
    if not clusters:
        return BootstrapCI(mean=0.0, ci_low=0.0, ci_high=0.0, n_clusters=0, n_resamples=0)

    all_vals = [v for c in clusters for v in c]
    point_est = sum(all_vals) / len(all_vals)

    if len(clusters) == 1:
        return BootstrapCI(
            mean=point_est,
            ci_low=point_est,
            ci_high=point_est,
            n_clusters=1,
            n_resamples=0,
        )

    rng = random.Random(seed)
    k = len(clusters)
    cluster_means = [sum(c) / len(c) for c in clusters]
    cluster_weights = [len(c) for c in clusters]

    boot_means: List[float] = []
    for _ in range(n_resamples):
        total_sum = 0.0
        total_w = 0
        for _ in range(k):
            idx = rng.randrange(k)
            total_sum += cluster_means[idx] * cluster_weights[idx]
            total_w += cluster_weights[idx]
        boot_means.append(total_sum / max(1, total_w))

    boot_means.sort()
    alpha = (1.0 - confidence) / 2.0
    lo_idx = max(0, min(n_resamples - 1, int(alpha * n_resamples)))
    hi_idx = max(0, min(n_resamples - 1, int((1.0 - alpha) * n_resamples) - 1))
    return BootstrapCI(
        mean=point_est,
        ci_low=boot_means[lo_idx],
        ci_high=boot_means[hi_idx],
        n_clusters=k,
        n_resamples=n_resamples,
    )
