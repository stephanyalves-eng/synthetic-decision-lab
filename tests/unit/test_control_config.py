"""SDL Control configuration: window, structure and mode scaling are internally consistent."""

from pathlib import Path

import pytest

from sdl.synthetic_core import load_config

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "03-sdl-control"


def _cfg(env: str):
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
    )


@pytest.fixture(scope="module")
def raw():
    return _cfg("demo").raw


def test_window_is_52_whole_iso_weeks_and_seed_is_project_seed(raw):
    import pandas as pd

    assert raw["generation"]["seed"] == 20260103
    start, end = (
        pd.Timestamp(raw["generation"]["start_date"]),
        pd.Timestamp(raw["generation"]["end_date"]),
    )
    assert start.day_of_week == 0 and end.day_of_week == 6
    assert (end - start).days + 1 == 52 * 7


def test_warehouses_match_demo_count_and_shares_sum_to_one(raw):
    dcs = raw["warehouses"]
    assert len(dcs) == raw["entities_demo"]["warehouses"] == 4
    assert [d["warehouse_id"] for d in dcs] == [1, 2, 3, 4]
    assert sum(d["demand_share"] for d in dcs) == pytest.approx(1.0)


def test_supplier_profile_shares_sum_to_one(raw):
    shares = raw["supplier_profiles"]
    assert sum(shares.values()) == pytest.approx(1.0)
    assert all(v > 0 for v in shares.values())


def test_demand_observations_are_about_skus_times_weeks(raw):
    demo, fc = raw["entities_demo"], raw["forecast"]
    full = demo["skus"] * fc["history_weeks"]
    # some SKUs launch during the year, so the target sits slightly below the full grid
    assert 0.9 * full <= demo["demand_observations"] <= full


def test_forecast_split_is_chronological_and_leaves_training_history(raw):
    fc = raw["forecast"]
    assert fc["history_weeks"] == 52
    assert fc["test_weeks"] < fc["history_weeks"] / 2
    assert 1 <= fc["horizon_weeks"] <= fc["test_weeks"]


def test_kpi_parameters_are_sane(raw):
    k = raw["kpi"]
    assert k["on_time_tolerance_days"] >= 0
    assert 0 <= k["in_full_tolerance"] < 1
    assert k["dos_trailing_days"] >= 7
    assert k["stockout_horizon_days"] >= 1
    assert k["lead_time_min_orders"] >= 2


def test_disruption_counts_are_positive(raw):
    for spec in raw["control_anomalies"].values():
        assert spec["count"] > 0
        lo, hi = spec["days"]
        assert 0 < lo <= hi


@pytest.mark.parametrize(
    ("env", "suppliers", "skus", "pos"),
    [("dev", 5, 30, 2000), ("demo", 500, 3000, 200000), ("stress", 5000, 30000, 2000000)],
)
def test_volume_scales_by_mode_but_warehouses_do_not(env, suppliers, skus, pos):
    cfg = _cfg(env)
    demo = cfg.raw["entities_demo"]
    n_profiles = len(cfg.raw["supplier_profiles"])
    assert cfg.count(demo["suppliers"], minimum=n_profiles) == suppliers
    assert cfg.count(demo["skus"]) == skus
    assert cfg.count(demo["purchase_orders"]) == pos
    assert len(cfg.raw["warehouses"]) == 4
