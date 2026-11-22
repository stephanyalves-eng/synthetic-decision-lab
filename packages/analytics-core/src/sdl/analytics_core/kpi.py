"""KPI definitions as data: every KPI has a documented, testable business definition."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd


def safe_divide(numerator: float | pd.Series, denominator: float | pd.Series) -> float | pd.Series:
    """Division returning NaN (never inf or an exception) when the denominator is zero."""
    if isinstance(numerator, pd.Series) or isinstance(denominator, pd.Series):
        den = pd.Series(denominator).replace(0, np.nan)
        return pd.Series(numerator) / den
    return float("nan") if denominator == 0 else numerator / denominator


@dataclass(frozen=True)
class KpiDefinition:
    key: str
    name: str
    definition: str  # business definition in words
    formula: str  # human-readable formula
    grain: str  # lowest level at which the KPI is valid
    unit: str
    higher_is_better: bool | None = None
    display_folder: str = "Executive KPIs"
    filters: str = ""  # scope and filter context the KPI assumes
    behavior: str = ""  # expected behavior, edge cases and known caveats
    compute: Callable[..., float] | None = field(default=None, compare=False, repr=False)


class KpiRegistry:
    def __init__(self) -> None:
        self._kpis: dict[str, KpiDefinition] = {}

    def register(self, kpi: KpiDefinition) -> KpiDefinition:
        if kpi.key in self._kpis:
            raise ValueError(f"duplicate KPI key: {kpi.key}")
        self._kpis[kpi.key] = kpi
        return kpi

    def get(self, key: str) -> KpiDefinition:
        return self._kpis[key]

    def __iter__(self):
        return iter(self._kpis.values())

    def __len__(self) -> int:
        return len(self._kpis)

    def undocumented(self) -> list[str]:
        """Keys missing a definition, formula or grain. Used as a CI gate."""
        return [k.key for k in self if not (k.definition and k.formula and k.grain)]
