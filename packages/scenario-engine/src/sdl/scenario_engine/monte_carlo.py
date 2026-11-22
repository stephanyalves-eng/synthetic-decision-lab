"""Replicated stochastic runs with explicit uncertainty (no unsupported precision)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy import stats

from sdl.synthetic_core.rng import SeedFactory


@dataclass(frozen=True)
class ReplicationSummary:
    n: int
    mean: float
    std: float
    ci_low: float
    ci_high: float
    confidence: float


def replicate(
    run: Callable[[np.random.Generator], float], n: int, seed: int, label: str = "run"
) -> np.ndarray:
    """Execute `run` n times, each with its own named, reproducible random stream."""
    if n < 2:
        raise ValueError("need at least 2 replications to quantify variability")
    seeds = SeedFactory(seed)
    return np.array([run(seeds.rng(f"{label}:{i}")) for i in range(n)], dtype=float)


def summarize(samples: np.ndarray, confidence: float = 0.95) -> ReplicationSummary:
    """Mean with a t-based confidence interval for the mean."""
    x = np.asarray(samples, float)
    n = len(x)
    if n < 2:
        raise ValueError("need at least 2 samples")
    mean, std = float(x.mean()), float(x.std(ddof=1))
    half = float(stats.t.ppf(0.5 + confidence / 2, df=n - 1) * std / np.sqrt(n))
    return ReplicationSummary(n, mean, std, mean - half, mean + half, confidence)


def percentile_at_risk(samples: np.ndarray, q: float = 0.05) -> float:
    """Lower-tail quantile of the outcome, e.g. minimum cash at the q-th percentile."""
    return float(np.quantile(np.asarray(samples, float), q))
