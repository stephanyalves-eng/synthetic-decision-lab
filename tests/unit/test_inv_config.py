"""SDL Inventory configuration: window, structure, policies and scenarios agree."""

from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "07-sdl-inventory"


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
    assert gen["seed"] == 20260107
    start, end = pd.Timestamp(gen["start_date"]), pd.Timestamp(gen["end_date"])
    assert start.day_of_week == 0 and end.day_of_week == 6
    assert (end - start).days + 1 == 104 * 7


def test_demo_counts_are_the_spec_counts_and_scale_by_mode():
    demo, dev, stress = (_cfg(e) for e in ("demo", "dev", "stress"))
    assert demo.raw["entities_demo"]["skus"] == 5000
    assert demo.raw["entities_demo"]["warehouses"] == 4
    assert demo.raw["entities_demo"]["suppliers"] == 200
    assert demo.count(5000) == 5000 and dev.count(5000) == 50 and stress.count(5000) == 50000


def test_forecast_split_is_chronological_and_covers_the_window(raw):
    fc = raw["forecast"]
    assert fc["train_weeks"] + fc["holdout_weeks"] == 104
    assert fc["train_weeks"] > fc["holdout_weeks"] > 0


def test_service_policies_are_ordered_and_shares_sum_to_one(raw):
    pol = raw["service_policies"]
    shares = sum(p["share"] for p in pol)
    assert shares == pytest.approx(1.0)
    targets = [p["target_fill_rate"] for p in sorted(pol, key=lambda p: p["policy_id"])]
    assert targets == sorted(targets, reverse=True)
    assert all(0.5 < t < 1 for t in targets)


def test_scenarios_have_a_baseline_and_a_frontier(raw):
    sc = raw["scenario"]
    keys = {s["key"] if isinstance(s, dict) else s for s in raw["scenarios"]}
    assert sc["baseline"] in keys and keys == {"I1", "I2", "I3", "I4", "I5"}
    assert sc["replications"] >= 30
    assert sorted(sc["frontier_targets"]) == list(sc["frontier_targets"])
    assert 0 < sc["lead_time_reduction"] < 1 and sc["service_uplift"] > 0


def test_supplier_quote_is_optimistic_not_pessimistic(raw):
    lo, hi = raw["suppliers"]["quote_noise"]
    assert lo < 1 < hi and raw["suppliers"]["quote_bias"] == 0.0
