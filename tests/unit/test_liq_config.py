"""SDL Liquidity configuration: window, structure, scenarios and levers agree."""

from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "08-sdl-liquidity"


def _cfg(env: str):
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
    )


@pytest.fixture(scope="module")
def raw():
    return _cfg("demo").raw


def test_seed_and_window_are_104_monday_weeks(raw):
    gen = raw["generation"]
    assert gen["seed"] == 20260108
    start, end = pd.Timestamp(gen["start_date"]), pd.Timestamp(gen["end_date"])
    assert start.day_of_week == 0 and end.day_of_week == 6
    assert (end - start).days + 1 == 104 * 7


def test_demo_counts_are_the_spec_counts_and_scale_by_mode():
    demo, dev, stress = (_cfg(e) for e in ("demo", "dev", "stress"))
    e = demo.raw["entities_demo"]
    assert (
        e["customers"],
        e["suppliers"],
        e["receivables"],
        e["payables"],
        e["bank_accounts"],
    ) == (
        400,
        300,
        60000,
        45000,
        6,
    )
    assert demo.count(e["receivables"]) == 60000
    assert dev.count(e["receivables"]) == 600 and stress.count(e["receivables"]) == 600000
    assert (
        dev.count(e["customers"], demo.raw["min_customers"]) == 20
    )  # the minimum protects a small dev run


def test_segments_shares_sum_to_one_and_terms_are_positive(raw):
    assert sum(s["share"] for s in raw["segments"]) == pytest.approx(1.0)
    assert all(min(s["terms_days"]) > 0 for s in raw["segments"])


def test_scenarios_and_levers_are_complete(raw):
    assert list(raw["scenarios"]) == ["S0", "S1", "S2", "S3", "S4", "S5"]
    assert list(raw["levers"]) == ["L1", "L2", "L3", "L4"]
    assert raw["scenario"]["baseline"] == "S0"
    for v in [*raw["scenarios"].values(), *raw["levers"].values()]:
        assert v["name"] and v["description"]


def test_forecast_origins_leave_a_full_horizon_inside_the_history(raw):
    f = raw["forecast"]
    assert f["first_origin_week"] >= f["seasonal_lag_weeks"]
    assert f["last_origin_week"] + f["horizon_weeks"] <= 104
    lo, hi = f["lag_window_days"]
    assert lo > hi > 0


def test_event_and_dispute_shares_are_probabilities(raw):
    assert 0 < raw["receivables"]["dispute_probability"] < 0.1
    assert 0 < raw["events"]["customer_deterioration"]["share"] < 0.5
    assert raw["scenario"]["replications"] >= 100
