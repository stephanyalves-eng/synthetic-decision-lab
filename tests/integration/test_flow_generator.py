"""SDL Flow generator: contracts, reproducibility, causality, anomalies and leakage guards."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.evaluation import assert_no_label_leakage

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "02-sdl-flow"
_spec = importlib.util.spec_from_file_location(
    "sdl_flow_build_t", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
contracts = bd._load("contracts")


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("flow_dev")
    cfg, result, report, _curated = bd.build("dev", out=out)
    return cfg, result, report, out


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("flow_demo")
    cfg, result, report, _curated = bd.build("demo", out=out)
    return cfg, result, report, out


def _enriched(t):
    m = t["dim_machine"].merge(t["dim_work_center"], on="work_center_id")
    return t["production_event"].merge(
        m[["machine_id", "line_id", "station_type"]], on="machine_id"
    )


def test_dev_passes_every_contract_and_reconciliation(dev):
    _, _, report, _ = dev
    assert report.passed, [f.message for f in report.failures]
    assert len(report.results) >= 70


def test_demo_passes_every_contract_and_reconciliation(demo):
    _, _, report, _ = demo
    assert report.passed, [f.message for f in report.failures]


def test_entity_counts_follow_the_mode(dev, demo):
    t_dev, t_demo = dev[1].tables, demo[1].tables
    assert len(t_dev["production_order"]) == 60 and len(t_dev["dim_product"]) == 4
    assert len(t_demo["production_order"]) == 6000 and len(t_demo["dim_product"]) == 40
    for t in (t_dev, t_demo):  # topology is identical in every mode
        assert len(t["dim_production_line"]) == 3 and len(t["dim_machine"]) == 20
        assert len(t["dim_shift"]) == 3 and len(t["dim_work_center"]) == 15
    assert len(t_demo["dim_calendar"]) == 365


def test_files_are_written_with_ground_truth_in_its_own_folder(dev):
    out = dev[3]
    assert (out / "raw" / "production_event.parquet").is_file()
    assert (out / "ground_truth" / "gt_machine_profile.parquet").is_file()
    assert not (out / "raw" / "gt_machine_profile.parquet").exists()
    assert (out / "provenance.json").is_file()


def test_ground_truth_never_reaches_the_tables(dev):
    _, result, _, _ = dev
    assert not set(result.tables) & set(result.ground_truth)
    label_cols = {c for df in result.ground_truth.values() for c in df.columns} - {
        "machine_id",
        "line_id",
        "shift_id",
        "start_ts",
        "end_ts",
    }
    table_cols = [c for df in result.tables.values() for c in df.columns]
    assert_no_label_leakage(table_cols, label_cols)
    assert not any(c.startswith("gt_") for c in table_cols)


def test_same_seed_gives_identical_content_and_other_seed_differs(tmp_path):
    _, a, *_ = bd.build("dev", out=tmp_path / "a")
    _, b, *_ = bd.build("dev", out=tmp_path / "b")
    _, c, *_ = bd.build("dev", out=tmp_path / "c", seed=7)
    for name in ("production_event", "downtime_event", "maintenance_event", "production_order"):
        pd.testing.assert_frame_equal(a.tables[name], b.tables[name])
    for name in a.ground_truth:
        pd.testing.assert_frame_equal(a.ground_truth[name], b.ground_truth[name])
    assert not a.tables["downtime_event"].equals(c.tables["downtime_event"])


def test_checks_catch_corrupted_data(dev):
    tables = {k: v.copy() for k, v in dev[1].tables.items()}
    pe = tables["production_event"].copy()
    pe.loc[pe.index[3], "qty_good"] += 5  # break the quantity balance
    pe.loc[pe.index[10], "qty_in"] += 1  # break station reconciliation
    pe.loc[pe.index[20], "end_ts"] = pe.loc[pe.index[20], "start_ts"] - pd.Timedelta(minutes=1)
    tables["production_event"] = pe
    tables["downtime_event"] = tables["downtime_event"].iloc[:-50].reset_index(drop=True)
    failed = {f.name for f in contracts.validate_flow_dataset(tables).failures}
    assert {
        "qty_balance",
        "station_reconciliation",
        "chronological_order",
        "machine_time_partition",
    } <= failed


def test_routing_is_followed_and_quantities_reconcile_between_stations(demo):
    t = demo[1].tables
    e = _enriched(t).sort_values(["order_id", "step_seq"])
    done = e[e["is_complete"]]
    assert (done["qty_good"] + done["qty_scrap"] == done["qty_in"]).all()
    nxt = e.groupby("order_id")["qty_in"].shift(-1)
    mask = nxt.notna() & e["is_complete"]
    assert (nxt[mask] == e.loc[mask, "qty_good"]).all()
    final = e.groupby("order_id").tail(1).merge(t["production_order"], on="order_id")
    assert (final["qty_good"] <= final["planned_qty"]).all()
    # route R3 (no CUT) exists and R2 skips TEST
    stations = e.groupby("order_id")["station_type"].agg(tuple)
    assert ("MACHINE", "ASSEMBLE", "TEST", "PACK") in set(stations)
    assert ("CUT", "MACHINE", "ASSEMBLE", "PACK") in set(stations)


def test_machine_never_beats_its_ideal_cycle_time(demo):
    e = demo[1].tables["production_event"]
    e = e[e["is_complete"]]
    perf = (e["ideal_cycle_seconds"] * e["qty_in"] / 60.0).sum() / e["run_minutes"].sum()
    assert 0.80 < perf <= 1.0


def test_flow_losses_are_caused_by_the_bottleneck_not_equipment(demo):
    t, gt = demo[1].tables, demo[1].ground_truth
    e = _enriched(t)
    dt = t["downtime_event"].merge(
        t["dim_machine"].merge(t["dim_work_center"], on="work_center_id")[
            ["machine_id", "line_id", "station_type"]
        ],
        on="machine_id",
    )
    flagged = set(gt["gt_machine_profile"].query("is_structural_bottleneck")["machine_id"])
    assert flagged
    # per line, the flagged station has the most run hours per machine
    mach = t["dim_machine"].merge(t["dim_work_center"], on="work_center_id")
    n = mach.groupby(["line_id", "station_type"])["machine_id"].count()
    run = e.groupby(["line_id", "station_type"])["run_minutes"].sum() / n
    for line, grp in run.groupby(level=0):
        top = grp.idxmax()[1]
        assert (
            set(mach[(mach["line_id"] == line) & (mach["station_type"] == top)]["machine_id"])
            <= flagged
        )
    # blocking happens upstream of the busiest station, so it dominates on the busiest line
    blocked = dt[dt["category"] == "blocked"].groupby("line_id")["duration_minutes"].sum()
    assert blocked.idxmax() == 3  # line 3 has a single assembler
    assert dt[dt["category"].isin(["starved", "blocked"])]["cause_code"].isna().all()


def test_problem_machines_fail_more_and_wear_rate_shapes_failures(demo):
    t, gt = demo[1].tables, demo[1].ground_truth
    prof = gt["gt_machine_profile"].set_index("machine_id")
    run_h = t["production_event"].groupby("machine_id")["run_minutes"].sum() / 60.0
    fails = (
        t["downtime_event"].query("category == 'equipment_failure'").groupby("machine_id").size()
    )
    rate = (fails.reindex(run_h.index, fill_value=0) / run_h).rename("rate")
    flagged = prof["is_problem_machine"]
    assert rate[flagged[flagged].index].min() > rate[flagged[~flagged].index].median()
    assert np.corrcoef(rate, prof.loc[rate.index, "base_failure_rate_per_hour"])[0, 1] > 0.5


def test_injected_anomalies_are_visible_in_the_data(demo):
    t, gt = demo[1].tables, demo[1].ground_truth
    anomalies = gt["gt_injected_anomaly"]
    assert set(anomalies["kind"]) == {"failure_burst", "scrap_drift", "degraded_shift"}
    assert anomalies["label"].all()
    dt = t["downtime_event"].query("category == 'equipment_failure'")
    run = t["production_event"]
    ratios = []
    for a in anomalies.query("kind == 'failure_burst'").itertuples():
        mine = dt[dt["machine_id"] == a.machine_id]
        inside = ((mine["start_ts"] >= a.start_ts) & (mine["start_ts"] < a.end_ts)).sum()
        hours_in = (a.end_ts - a.start_ts).total_seconds() / 3600
        outside = len(mine) - inside
        hours_out = 365 * 24 - hours_in
        ratios.append((inside / hours_in) / max(outside / hours_out, 1e-9))
    assert np.median(ratios) > 2.0
    for a in anomalies.query("kind == 'scrap_drift'").itertuples():
        ev = run[(run["machine_id"] == a.machine_id) & run["is_complete"]]
        mid = a.start_ts + (a.end_ts - a.start_ts) / 2
        late = ev[(ev["start_ts"] >= mid) & (ev["start_ts"] < a.end_ts)]
        ref = ev[(ev["start_ts"] < a.start_ts) | (ev["start_ts"] >= a.end_ts)]
        if len(late) >= 5:
            assert (
                late["qty_scrap"].sum() / late["qty_in"].sum()
                > ref["qty_scrap"].sum() / ref["qty_in"].sum()
            )


def test_demand_is_seasonal_and_orders_stop_before_the_end(demo):
    o = demo[1].tables["production_order"]
    per_month = o["release_ts"].dt.month.value_counts()
    assert per_month[10] > per_month[4]
    assert o["release_ts"].max() < pd.Timestamp("2025-12-25")
    assert (o["due_ts"] > o["release_ts"]).all()
    assert (o["status"] == "completed").mean() > 0.95
