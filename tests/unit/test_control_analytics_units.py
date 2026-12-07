"""SDL Control analytics (M4): chronology, as-of features, hand-computed KPI values, scenario config."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "03-sdl-control"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, PROJECT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


da = _load("sdl_control_da_u", "src/analytics/demand_analysis.py")
sa = _load("sdl_control_sa_u", "src/analytics/supplier_analysis.py")
kp = _load("sdl_control_kp_u", "src/analytics/kpis.py")
sc = _load("sdl_control_sc_u", "src/simulation/scenarios.py")


def test_forecasts_at_an_origin_ignore_every_later_week():
    rng = np.random.default_rng(3)
    y = rng.poisson(20, (40, 30)).astype(float)
    live = np.ones_like(y, dtype=bool)
    abc = np.array(["A", "B", "C", "A"] * 10)
    base, _ = da.forecast_all(y, live, abc, test_weeks=8, horizon=4)
    origin = 24  # inside the test period
    y2 = y.copy()
    y2[:, origin + 1 :] *= 7.0
    shifted, _ = da.forecast_all(y2, live, abc, test_weeks=8, horizon=4)
    for name in base:
        np.testing.assert_allclose(base[name][:, : origin + 1], shifted[name][:, : origin + 1])


def test_model_choice_does_not_use_the_test_period():
    rng = np.random.default_rng(4)
    y = rng.poisson(20, (40, 30)).astype(float)
    live = np.ones_like(y, dtype=bool)
    abc = np.array(["A", "B", "C", "A"] * 10)
    _, t1 = da.forecast_all(y, live, abc, test_weeks=8, horizon=4)
    y2 = y.copy()
    y2[:, 22:] = 0.0  # the test period starts at week 22
    _, t2 = da.forecast_all(y2, live, abc, test_weeks=8, horizon=4)
    assert t1["selected"] == t2["selected"] and t1["best_alpha"] == t2["best_alpha"]


def test_as_of_supplier_features_use_only_events_before_the_query():
    ev = pd.DataFrame(
        {
            "supplier_id": [1, 1, 1],
            "received_date": pd.to_datetime(["2025-01-05", "2025-01-10", "2025-01-20"]),
            "late": [True, False, True],
            "gap": [3.0, 0.0, 5.0],
            "in_full": [True, True, False],
        }
    )
    q = pd.DataFrame({"supplier_id": [1, 1], "as_of": pd.to_datetime(["2025-01-10", "2025-01-21"])})
    out = sa.asof_supplier_features(ev, q)
    assert out["n_all"].tolist() == [1, 3]  # the 10th event is not before the 10th
    assert out["late_rate_all"].iloc[1] == pytest.approx(2 / 3)


def test_forecast_and_risk_kpis_match_hand_values_and_are_nan_when_absent():
    fc = pd.DataFrame(
        {
            "year_month": ["2025-10"] * 2,
            "supplier_id": [1, 2],
            "warehouse_id": [1, 1],
            "category": ["Category 1"] * 2,
            "horizon_weeks": [1, 1],
            "is_selected": [True, True],
            "forecast_qty": [10.0, 20.0],
            "actual_qty": [12.0, 18.0],
        }
    )
    rk = pd.DataFrame(
        {
            "year_month": ["2025-10"] * 4,
            "supplier_id": [1, 1, 2, 2],
            "warehouse_id": [1] * 4,
            "category": ["Category 1"] * 4,
            "risk": [0.1, 0.2, 0.3, 0.4],
        }
    )
    sel = {"forecast": fc, "risk": rk}
    assert kp.forecast_accuracy(sel) == pytest.approx(1 - 4 / 30)
    assert kp.forecast_bias(sel) == pytest.approx(0.0)
    assert kp.stockout_risk(sel) == pytest.approx(0.25)
    assert np.isnan(kp.forecast_accuracy({"forecast": None, "risk": None}))
    assert np.isnan(kp.stockout_risk({"forecast": None, "risk": None}))


def test_scenario_overrides_switch_anomalies_off_and_set_the_scenario_disruption():
    raw = sc.base_config("dev").raw
    s1 = next(s for s in sc.load_scenarios(raw) if s.key == "S1")
    o = sc.scenario_overrides(raw, s1, replication=2)
    assert all(v["count"] == 0 for v in o["control_anomalies"].values())
    assert (
        o["generation"]["seed"] == raw["generation"]["seed"] + 2 * raw["scenario_runs"]["seed_step"]
    )
    assert o["scenario_disruptions"][0]["start_day"] == raw["scenario_runs"]["disruption_start_day"]
    base = next(s for s in sc.load_scenarios(raw) if s.is_baseline)
    assert sc.scenario_overrides(raw, base, 0)["scenario_disruptions"] == []


def test_paired_deltas_report_scenario_minus_baseline_with_an_interval():
    runs = pd.DataFrame(
        {
            "scenario_key": ["A"] * 3 + ["S1"] * 3,
            "replication": [0, 1, 2] * 2,
            "fill_rate_unit": [0.95, 0.96, 0.94, 0.93, 0.93, 0.92],
        }
    )
    d = sc.paired_deltas(runs, kpis=["fill_rate_unit"])
    row = d.iloc[0]
    assert row["delta_mean"] == pytest.approx(np.mean([-0.02, -0.03, -0.02]))
    assert row["excludes_zero"] and (d["data_origin"] == "scenario").all()
    assert (d["scenario_key"] == "S1").all()
