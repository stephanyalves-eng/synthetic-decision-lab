"""Simple baselines every candidate model must beat."""

from __future__ import annotations

import numpy as np


def naive_forecast(history, horizon: int) -> np.ndarray:
    """Repeat the last observed value."""
    h = np.asarray(history, float)
    if h.size == 0:
        raise ValueError("history is empty")
    return np.repeat(h[-1], horizon)


def seasonal_naive_forecast(history, horizon: int, season_length: int) -> np.ndarray:
    """Repeat the last full season."""
    h = np.asarray(history, float)
    if h.size < season_length:
        raise ValueError("history shorter than one season")
    last = h[-season_length:]
    reps = int(np.ceil(horizon / season_length))
    return np.tile(last, reps)[:horizon]
