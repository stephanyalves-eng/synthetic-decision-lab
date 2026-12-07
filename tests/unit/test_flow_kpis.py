"""SDL Flow KPIs against a hand-computed fixture, registry hygiene and the catalog."""

import importlib.util
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT = Path(__file__).resolve().parents[2] / "projects" / "02-sdl-flow"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


k = _load("sdl_flow_kpis_t", PROJECT / "src" / "analytics" / "kpis.py")
bn = _load("sdl_flow_bn_t", PROJECT / "src" / "analytics" / "flow_analysis.py")

MP_COLS = [
    "machine_id", "line_id", "station_type", "year_month", "ppt_min", "work_min", "operating_min",
    "setup_min", "setup_count", "min_failure", "min_minor_stop", "min_starved", "min_blocked",
    "failure_count", "failure_minutes", "total_count", "good_count", "scrap_count", "ideal_min",
    "ideal_good_min",
]  # fmt: skip


def hand():
    rows = [
        # machine 1: CUT on line 1
        (1, 1, "CUT", "2025-01", 1000, 650, 600, 50, 2, 60, 40, 200, 50, 2, 60, 100, 95, 5, 540, 513),
        # machine 2: ASSEMBLE on line 1
        (2, 1, "ASSEMBLE", "2025-01", 500, 420, 400, 20, 1, 30, 10, 40, 0, 1, 30, 80, 80, 0, 360, 360),
        # machine 3: PACK on line 2, no failures
        (3, 2, "PACK", "2025-01", 100, 100, 80, 20, 0, 0, 0, 0, 0, 0, 0, 10, 10, 0, 60, 60),
    ]  # fmt: skip
    mp = pd.DataFrame(rows, columns=MP_COLS)
    ts = pd.Timestamp
    orders = pd.DataFrame(
        {
            "order_id": [1, 2, 3], "line_id": [1, 1, 1],
            "status": ["completed", "completed", "in_process"],
            "completed_ts": [ts("2025-01-10"), ts("2025-01-20"), pd.NaT],
            "due_ts": [ts("2025-01-12"), ts("2025-01-15"), ts("2025-01-25")],
            "planned_qty": [100, 100, 50], "final_good": [90, 100, 0], "attained_qty": [90, 100, 0],
            "lead_time_hours": [30.0, 50.0, math.nan], "on_time": [True, False, False],
        }
    )  # fmt: skip
    line_day = pd.DataFrame(
        {
            "line_id": [1, 1], "date_key": [20250101, 20250102], "year_month": ["2025-01"] * 2,
            "wip_units": [100, 300], "good_units_out": [90, 100],
        }
    )  # fmt: skip
    return {"machine_period": mp, "order_flow": orders, "line_day": line_day}


def kp(**sel):
    return k.compute_all(hand(), **sel)


def test_line_one_kpis_match_hand_calculation():
    v = kp(month="2025-01", line=1)
    assert v["availability"] == pytest.approx(1000 / 1500)  # ratio of sums, not (0.6 + 0.8) / 2
    assert v["performance"] == pytest.approx(900 / 1000)
    assert v["quality"] == pytest.approx(873 / 900)
    assert v["oee"] == pytest.approx(873 / 1500)
    assert v["oee"] == pytest.approx(v["availability"] * v["performance"] * v["quality"])
    assert v["availability_equipment"] == pytest.approx(1000 / (1500 - 290))
    assert v["oee_equipment"] == pytest.approx(v["availability_equipment"] * 0.9 * 873 / 900)
    assert v["capacity_utilization"] == pytest.approx(900 / 1500)
    assert v["capacity_utilization"] == pytest.approx(v["availability"] * v["performance"])
    assert v["scrap_rate"] == pytest.approx(5 / 180)
    assert v["mtbf_hours"] == pytest.approx(1000 / 60 / 3)
    assert v["mttr_minutes"] == pytest.approx(90 / 3)
    assert v["avg_setup_minutes"] == pytest.approx(70 / 3)


def test_order_and_flow_kpis_match_hand_calculation():
    v = kp(month="2025-01", line=1)
    assert v["first_pass_yield"] == pytest.approx(190 / 200)  # completed orders only
    assert v["lead_time_hours"] == pytest.approx(40.0)
    assert v["plan_adherence"] == pytest.approx(190 / 250)  # in-process order counts as 0 good
    assert v["on_time_rate"] == pytest.approx(1 / 3)
    assert v["throughput_per_line_hour"] == pytest.approx(190 / (1 * 2 * 24))
    assert v["wip_units"] == pytest.approx(400 / 2)


def test_zero_failures_gives_nan_not_infinity_and_empty_orders_give_nan():
    v = kp(month="2025-01", line=2)
    assert math.isnan(v["mtbf_hours"]) and math.isnan(v["mttr_minutes"])
    assert math.isnan(v["lead_time_hours"]) and math.isnan(v["wip_units"])


def test_order_kpis_are_not_defined_for_a_station_or_machine_selection():
    v = kp(month="2025-01", station="CUT")
    assert v["availability"] == pytest.approx(600 / 1000)
    assert all(math.isnan(v[x]) for x in ("lead_time_hours", "wip_units", "plan_adherence"))
    assert kp(month="2025-01", machine=2)["mtbf_hours"] == pytest.approx(400 / 60)


def test_performance_is_capped_at_one():
    c = hand()
    c["machine_period"].loc[0, "ideal_min"] = 700.0  # impossible: more ideal time than run time
    assert k.compute_all(c, machine=1)["performance"] == 1.0


def test_registry_is_documented_and_has_unique_keys():
    reg = k.build_registry()
    assert len(reg) == 17
    assert reg.undocumented() == []
    assert all(x.compute is not None for x in reg)


def test_committed_catalog_matches_the_registry():
    committed = (PROJECT / "docs" / "kpi_catalog.md").read_text(encoding="utf-8")
    assert committed == k.render_catalog(), "run: python projects/02-sdl-flow/src/analytics/kpis.py"


def test_loss_waterfall_adds_up_to_planned_production_time():
    mp = hand()["machine_period"]
    # build a consistent two-row fixture: ppt = good + scrap + speed + setup + minor + failure + flow
    w = bn.loss_waterfall(mp[mp["line_id"] == 1])
    assert w["minutes"].sum() == pytest.approx(1500.0)
    assert w.loc["good_output", "minutes"] == pytest.approx(873.0)
    assert w.loc["speed", "minutes"] == pytest.approx(100.0)
    pareto = bn.loss_pareto(mp[mp["line_id"] == 1])
    assert pareto["minutes"].is_monotonic_decreasing
    assert pareto["cumulative_share"].iloc[-1] == pytest.approx(1.0)
    assert pareto.index[0] == "starved"


def test_flow_score_points_at_the_station_with_blocked_upstream_and_starved_downstream():
    st = pd.DataFrame(
        {
            "line_id": [1, 1, 1],
            "station_type": ["CUT", "ASSEMBLE", "PACK"],
            "flow_position": [1, 3, 5],
            "utilization": [0.60, 0.70, 0.40],
            "starved_share": [0.10, 0.05, 0.50],
            "blocked_share": [0.30, 0.00, 0.00],
        }
    )
    scored = bn.flow_scores(st).set_index("station_type")["flow_score"]
    assert scored.idxmax() == "ASSEMBLE"
    assert scored["ASSEMBLE"] == pytest.approx(0.30 + 0.50 - 0.05 - 0.0)
