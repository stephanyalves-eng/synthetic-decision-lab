import numpy as np
import pandas as pd
import pytest

from sdl.analytics_core import KpiDefinition, KpiRegistry
from sdl.reporting_utils import BRAND, SYNTHETIC_BANNER, kpi_catalog_markdown
from sdl.scenario_engine import (
    DataOrigin,
    Scenario,
    apply_overrides,
    percentile_at_risk,
    replicate,
    summarize,
    tag_origin,
)


def test_scenario_overrides_reject_unknown_parameter():
    base = {"changeover_min": 30, "operators": 4}
    s = Scenario("b", "Reduce changeover", "-20%", {"changeover_min": 24})
    assert apply_overrides(base, s) == {"changeover_min": 24, "operators": 4}
    with pytest.raises(KeyError):
        apply_overrides(base, Scenario("typo", "x", "x", {"changeover_mn": 1}))


def test_origin_tagging_separates_facts_from_scenarios():
    df = pd.DataFrame({"v": [1, 2]})
    fact = tag_origin(df, DataOrigin.SYNTHETIC_FACT)
    scen = tag_origin(df, DataOrigin.SCENARIO, "B")
    assert set(fact["data_origin"]) == {"synthetic_fact"} and set(scen["scenario_key"]) == {"B"}
    assert "data_origin" not in df.columns


def test_replications_are_reproducible_and_report_uncertainty():
    def run(rng: np.random.Generator) -> float:
        return float(rng.normal(100, 10))

    a = replicate(run, n=200, seed=5)
    b = replicate(run, n=200, seed=5)
    assert np.array_equal(a, b)
    s = summarize(a)
    assert s.ci_low < s.mean < s.ci_high and s.n == 200
    assert s.ci_low < 100 < s.ci_high
    assert percentile_at_risk(a, 0.05) < s.mean
    with pytest.raises(ValueError):
        replicate(run, n=1, seed=5)


def test_kpi_catalog_markdown_carries_synthetic_banner():
    reg = KpiRegistry()
    reg.register(
        KpiDefinition(
            "oee", "OEE", "A x P x Q", "availability*performance*quality", "machine-shift", "%"
        )
    )
    md = kpi_catalog_markdown(reg)
    assert "`oee`" in md and SYNTHETIC_BANNER in md
    assert BRAND == "SIGNAL & STRUCTURE | Synthetic Decision Lab"
