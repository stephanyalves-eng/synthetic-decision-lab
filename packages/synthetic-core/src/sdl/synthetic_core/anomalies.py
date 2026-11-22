"""Anomaly injection. Labels are returned separately and never mixed into features."""

from __future__ import annotations

from enum import StrEnum

import numpy as np
import pandas as pd


class AnomalyKind(StrEnum):
    POINT = "point"
    CONTEXTUAL = "contextual"
    COLLECTIVE = "collective"
    DETERIORATION = "gradual_deterioration"
    EXCEPTIONAL_EVENT = "exceptional_event"
    DATA_QUALITY = "data_quality_error"


def _label_frame(labels: np.ndarray) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "row": np.arange(len(labels)),
            "is_anomaly": labels != "",
            "anomaly_kind": labels,
        }
    )


def inject_point(
    values: np.ndarray,
    rate: float,
    magnitude: float,
    rng: np.random.Generator,
    non_negative: bool = True,
) -> tuple[np.ndarray, pd.DataFrame]:
    """Scale isolated points by (1 +/- magnitude).

    With non_negative=True the multiplier is floored at 0, so a downward anomaly on a
    non-negative quantity (amounts, counts, durations) can never flip its sign.
    """
    out = np.asarray(values, dtype=float).copy()
    n = len(out)
    idx = np.flatnonzero(rng.random(n) < rate)
    signs = rng.choice([-1.0, 1.0], size=len(idx))
    factor = 1.0 + signs * magnitude
    if non_negative:
        factor = np.maximum(factor, 0.0)
    out[idx] = out[idx] * factor
    labels = np.full(n, "", dtype=object)
    labels[idx] = AnomalyKind.POINT.value
    return out, _label_frame(labels)


def inject_contextual(
    values: np.ndarray,
    context_mask: np.ndarray,
    rate: float,
    magnitude: float,
    rng: np.random.Generator,
) -> tuple[np.ndarray, pd.DataFrame]:
    """Anomalies only where context_mask is True (normal values elsewhere)."""
    out = np.asarray(values, dtype=float).copy()
    n = len(out)
    idx = np.flatnonzero(np.asarray(context_mask, dtype=bool) & (rng.random(n) < rate))
    out[idx] = out[idx] * (1.0 + magnitude)
    labels = np.full(n, "", dtype=object)
    labels[idx] = AnomalyKind.CONTEXTUAL.value
    return out, _label_frame(labels)


def inject_collective(
    values: np.ndarray,
    n_events: int,
    length: int,
    magnitude: float,
    rng: np.random.Generator,
) -> tuple[np.ndarray, pd.DataFrame]:
    """Contiguous, non-overlapping windows shifted together; each window is one event."""
    out = np.asarray(values, dtype=float).copy()
    n = len(out)
    labels = np.full(n, "", dtype=object)
    if n_events > 0 and n >= n_events * length:
        slots = n // length
        chosen = rng.choice(slots, size=min(n_events, slots), replace=False)
        for slot in chosen:
            s = int(slot) * length
            out[s : s + length] = out[s : s + length] * (1.0 + magnitude)
            labels[s : s + length] = AnomalyKind.COLLECTIVE.value
    return out, _label_frame(labels)
