"""Guards against label and future-information leakage."""

from __future__ import annotations

from collections.abc import Iterable

import pandas as pd


class LeakageError(ValueError):
    pass


def assert_no_label_leakage(
    feature_columns: Iterable[str],
    forbidden: Iterable[str],
    extra_prefixes: Iterable[str] = ("gt_",),
) -> None:
    """Raise if any model feature is a ground-truth label column or uses a label prefix."""
    feats = list(feature_columns)
    forbidden_set = set(forbidden)
    prefixes = tuple(extra_prefixes)
    bad = [c for c in feats if c in forbidden_set or (prefixes and c.startswith(prefixes))]
    if bad:
        raise LeakageError(f"ground-truth columns used as features: {bad}")


def assert_chronological_order(train: pd.DataFrame, test: pd.DataFrame, time_col: str) -> None:
    """Raise if any training row is dated after the earliest test row."""
    if len(train) and len(test) and train[time_col].max() >= test[time_col].min():
        raise LeakageError("training data overlaps or follows test period")
