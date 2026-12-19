"""Information-theoretic, game-theoretic, and statistical math primitives for AGORA-K."""

from __future__ import annotations

import hashlib
import math
from typing import Dict, Iterable, Mapping, Sequence, Tuple


def clamp(value: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(value)))


def normalize_distribution(
    dist: Mapping[str, float],
    keys: Iterable[str] | None = None,
    eps: float = 1e-12,
) -> Dict[str, float]:
    """Normalize a nonnegative weight mapping into a valid probability simplex."""
    all_keys = list(dict.fromkeys(list(keys) if keys is not None else list(dist.keys())))
    if not all_keys:
        return {}
    raw = {k: max(0.0, float(dist.get(k, 0.0))) for k in all_keys}
    total = sum(raw.values())
    if total <= eps:
        uniform = 1.0 / len(all_keys)
        return {k: uniform for k in all_keys}
    return {k: v / total for k, v in raw.items()}


def shannon_entropy(dist: Mapping[str, float], base: float = 2.0) -> float:
    """Compute Shannon entropy H(P) in bits (default base=2)."""
    p = normalize_distribution(dist)
    log_fn = math.log2 if base == 2.0 else (lambda x: math.log(x) / math.log(base))
    return -sum(v * log_fn(v) for v in p.values() if v > 1e-15)


def kl_divergence(
    p_dist: Mapping[str, float],
    q_dist: Mapping[str, float],
    eps: float = 1e-9,
    base: float = 2.0,
) -> float:
    """Compute D_KL(P || Q) with Laplace smoothing floor eps on Q."""
    keys = list(dict.fromkeys(list(p_dist.keys()) + list(q_dist.keys())))
    if not keys:
        return 0.0
    p = normalize_distribution(p_dist, keys=keys)
    q_raw = {k: max(0.0, float(q_dist.get(k, 0.0))) + eps for k in keys}
    q = normalize_distribution(q_raw, keys=keys)
    log_fn = math.log2 if base == 2.0 else (lambda x: math.log(x) / math.log(base))
    total = 0.0
    for k in keys:
        pk = p[k]
        qk = max(q[k], eps)
        if pk > 1e-15:
            total += pk * log_fn(pk / qk)
    return max(0.0, total)


def jensen_shannon_divergence(
    p_dist: Mapping[str, float],
    q_dist: Mapping[str, float],
    base: float = 2.0,
) -> float:
    """Compute Jensen-Shannon Divergence D_JS(P || Q) in [0, 1] when base=2."""
    keys = list(dict.fromkeys(list(p_dist.keys()) + list(q_dist.keys())))
    if not keys:
        return 0.0
    p = normalize_distribution(p_dist, keys=keys)
    q = normalize_distribution(q_dist, keys=keys)
    m = {k: 0.5 * (p[k] + q[k]) for k in keys}
    return max(
        0.0,
        min(
            1.0,
            0.5 * kl_divergence(p, m, eps=1e-12, base=base)
            + 0.5 * kl_divergence(q, m, eps=1e-12, base=base),
        ),
    )


def bayesian_update(
    prior: Mapping[str, float],
    likelihoods: Mapping[str, float],
    eps: float = 1e-9,
) -> Dict[str, float]:
    """Exact Bayes update over a discrete hypothesis set."""
    keys = list(dict.fromkeys(list(prior.keys()) + list(likelihoods.keys())))
    if not keys:
        return {}
    p = normalize_distribution(prior, keys=keys)
    unnorm = {k: p[k] * max(eps, float(likelihoods.get(k, eps))) for k in keys}
    return normalize_distribution(unnorm, keys=keys)


def brier_score(predicted_probs: Mapping[str, float], true_outcome: str) -> float:
    """Multi-class Brier score in [0, 2] (lower is better; 0 is perfect)."""
    keys = list(dict.fromkeys(list(predicted_probs.keys()) + [true_outcome]))
    p = normalize_distribution(predicted_probs, keys=keys)
    return sum((p[k] - (1.0 if k == true_outcome else 0.0)) ** 2 for k in keys)


def maximin_score(values: Sequence[float]) -> float:
    """Maximin floor: min_i v_i."""
    if not values:
        return 0.0
    return float(min(values))


def nash_social_welfare(values: Sequence[float], eps: float = 1e-6) -> float:
    """Geometric mean (normalized Nash Social Welfare): (prod_i max(v_i, eps))^(1/n)."""
    if not values:
        return 0.0
    n = len(values)
    log_sum = sum(math.log(max(eps, float(v))) for v in values)
    return math.exp(log_sum / n)


def ols_slope(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Ordinary least squares slope dy/dx."""
    if len(xs) != len(ys) or len(xs) < 2:
        return 0.0
    n = len(xs)
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    denom = sum((x - mean_x) ** 2 for x in xs)
    if abs(denom) < 1e-12:
        return 0.0
    numer = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys))
    return numer / denom


def derive_deterministic_seed(*parts: object) -> int:
    """Derive a stable 64-bit integer seed from arbitrary components."""
    payload = "|".join(str(p) for p in parts).encode("utf-8")
    digest = hashlib.sha256(payload).digest()
    return int.from_bytes(digest[:8], "big")


def verify_artifact_digest(artifact_id: str, payload: str, salt: str = "agora-k-v1") -> str:
    """Compute a verifiable provenance digest for raw telemetry/audit artifacts."""
    h = hashlib.sha256(f"{salt}:{artifact_id}:{payload}".encode("utf-8")).hexdigest()
    return f"sha256:{h[:24]}"
