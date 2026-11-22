"""Trend and seasonality building blocks for causally structured series."""

from __future__ import annotations

import numpy as np
import pandas as pd


def linear_trend(n: int, total_change: float) -> np.ndarray:
    """Multiplicative trend factors from 1.0 to 1.0 + total_change."""
    return 1.0 + total_change * np.linspace(0.0, 1.0, n)


def seasonal_index(dates: pd.Series, amplitude: float = 0.2, peak_month: int = 12) -> np.ndarray:
    """Annual seasonal factor (mean close to one) peaking in `peak_month`."""
    month = pd.to_datetime(dates).dt.month.to_numpy()
    return 1.0 + amplitude * np.cos(2 * np.pi * (month - peak_month) / 12.0)
