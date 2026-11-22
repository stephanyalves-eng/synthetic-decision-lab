"""Scenarios keep synthetic facts, analytical estimates and hypotheticals distinguishable."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

import pandas as pd


class DataOrigin(StrEnum):
    SYNTHETIC_FACT = "synthetic_fact"  # generated observation
    ANALYTICAL_ESTIMATE = "analytical_estimate"  # derived from facts by a model
    SCENARIO = "scenario"  # hypothetical intervention


@dataclass(frozen=True)
class Scenario:
    key: str
    name: str
    description: str
    overrides: dict[str, Any] = field(default_factory=dict)
    is_baseline: bool = False


def tag_origin(
    df: pd.DataFrame, origin: DataOrigin, scenario_key: str | None = None
) -> pd.DataFrame:
    """Return a copy tagged so BI models can never mix facts with hypotheticals."""
    out = df.copy()
    out["data_origin"] = origin.value
    out["scenario_key"] = scenario_key if scenario_key is not None else ""
    return out


def apply_overrides(base_params: dict[str, Any], scenario: Scenario) -> dict[str, Any]:
    """Apply scenario overrides; unknown parameter names raise (typos must not pass silently)."""
    unknown = sorted(set(scenario.overrides) - set(base_params))
    if unknown:
        raise KeyError(f"scenario {scenario.key!r} overrides unknown parameters: {unknown}")
    return {**base_params, **scenario.overrides}
