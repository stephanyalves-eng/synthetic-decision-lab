"""Time-aware dataset splitting (no shuffling, no future leakage)."""

from __future__ import annotations

import pandas as pd


def chronological_split(
    df: pd.DataFrame, time_col: str, train: float = 0.6, validation: float = 0.2
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split by distinct timestamps so no timestamp straddles two partitions.

    The test share is whatever remains (1 - train - validation).
    """
    if train <= 0 or validation < 0 or train + validation >= 1:
        raise ValueError("need train > 0, validation >= 0 and train + validation < 1")
    ordered = df.sort_values(time_col, kind="stable")
    stamps = ordered[time_col].drop_duplicates().to_list()
    if len(stamps) < 3:
        raise ValueError("need at least 3 distinct timestamps to split")
    i_train = max(1, int(len(stamps) * train))
    i_val = max(i_train + 1, int(len(stamps) * (train + validation))) if validation > 0 else i_train
    i_val = min(i_val, len(stamps) - 1)
    t_train_end = stamps[i_train - 1]
    t_val_end = stamps[i_val - 1]
    tr = ordered[ordered[time_col] <= t_train_end]
    va = ordered[(ordered[time_col] > t_train_end) & (ordered[time_col] <= t_val_end)]
    te = ordered[ordered[time_col] > t_val_end]
    return tr, va, te
