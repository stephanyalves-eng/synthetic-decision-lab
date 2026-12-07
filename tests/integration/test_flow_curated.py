"""SDL Flow curated layer (DuckDB), KPI values on the demo data and the bottleneck evaluation."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "02-sdl-flow"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bd = _load("sdl_flow_build_c", PROJECT / "src/generation/build_dataset.py")
kp = _load("sdl_flow_kpis_c", PROJECT / "src/analytics/kpis.py")
fa = _load("sdl_flow_fa_c", PROJECT / "src/analytics/flow_analysis.py")
contracts = bd._load("contracts")


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("flow_cur")
    cfg, result, report, curated = bd.build("demo", out=out)
    return result, report, curated, out


def test_curated_reconciles_with_raw_and_all_checks_pass(demo):
    _, report, _, _ = demo
    assert report.passed, [f.message for f in report.failures]
    names = {r.table for r in report.results}
    assert {"machine_period", "order_flow", "line_day"} <= names


def test_reconciliation_catches_a_lost_minute(demo):
    result, _, curated, _ = demo
    broken = {k: v.copy() for k, v in curated.items()}
    broken["machine_period"].loc[0, "good_count"] += 3
    failed = contracts.validate_flow_dataset(result.tables, broken).failures
    assert any("good units" in f.message for f in failed)


def test_every_machine_day_partitions_exactly(demo):
    mp = demo[2]["machine_period"]
    parts = (
        mp["operating_min"] + mp["setup_min"] + mp["min_failure"] + mp["min_minor_stop"]
        + mp["min_starved"] + mp["min_blocked"] + mp["min_break"] + mp["min_pm"]
    )  # fmt: skip
    assert np.allclose(parts, mp["scheduled_min"], atol=1e-6)
    assert (mp["operating_min"] >= 0).all()


def test_order_flow_is_consistent_with_events(demo):
    result, _, curated, _ = demo
    of = curated["order_flow"]
    done = of[of["status"] == "completed"]
    assert (done["lead_time_hours"] > 0).all()
    assert (done["final_good"] <= done["planned_qty"]).all()
    assert (done["attained_qty"] <= done["planned_qty"]).all()
    assert (of["queue_wait_hours"] >= 0).all()
    # lead time is at least the time the order spent queueing and in machines
    assert (
        done["lead_time_hours"] + 1e-6 >= done["queue_wait_hours"] + done["in_machine_hours"] - 1e-6
    ).all()


def test_demo_kpis_are_inside_plausible_ranges_and_obey_identities(demo):
    curated = demo[2]
    m = kp.compute_monthly(curated)
    assert len(m) == 12
    assert m[["oee", "availability", "performance", "quality", "oee_equipment"]].gt(0).all().all()
    assert m[["oee", "availability", "performance", "quality", "oee_equipment"]].le(1).all().all()
    assert (m["oee"] <= m["oee_equipment"]).all()
    assert np.allclose(m["oee"], m["availability"] * m["performance"] * m["quality"])
    assert np.allclose(m["capacity_utilization"], m["availability"] * m["performance"])
    year = kp.compute_all(curated)
    mp = curated["machine_period"]
    assert year["oee"] == pytest.approx(mp["ideal_good_min"].sum() / mp["ppt_min"].sum())
    assert year["mtbf_hours"] == pytest.approx(
        mp["operating_min"].sum() / 60 / mp["failure_count"].sum()
    )
    assert 0 < year["scrap_rate"] < 0.05


def test_station_and_line_kpis_roll_up_to_the_plant(demo):
    curated = demo[2]
    year = kp.compute_all(curated)
    by_line = {ln: kp.compute_all(curated, line=ln) for ln in (1, 2, 3)}
    mp = curated["machine_period"]
    share = mp.groupby("line_id")["ppt_min"].sum() / mp["ppt_min"].sum()
    rebuilt = sum(by_line[ln]["availability"] * share[ln] for ln in by_line)
    assert year["availability"] == pytest.approx(rebuilt)  # ratio of sums = weighted by PPT
    assert by_line[3]["wip_units"] > by_line[2]["wip_units"] * 0  # defined for lines
    assert np.isnan(kp.compute_all(curated, station="CUT")["wip_units"])


def test_loss_waterfall_adds_up_on_real_data_and_flow_loss_dominates(demo):
    mp = demo[2]["machine_period"]
    w = fa.loss_waterfall(mp)
    assert w["minutes"].sum() == pytest.approx(mp["ppt_min"].sum(), rel=1e-9)
    pareto = fa.loss_pareto(mp)
    assert (
        pareto.index[0] == "starved"
    )  # most of the plant waits for work: the plant is not saturated
    assert pareto["cumulative_share"].iloc[-1] == pytest.approx(1.0)


def test_bottleneck_rules_are_scored_without_using_ground_truth(demo):
    result, _, curated, _ = demo
    st = fa.flow_scores(fa.station_table(curated, result.tables))
    assert not any(c.startswith("gt_") or c.startswith("is_") for c in st.columns)
    ev = fa.evaluate(curated, result.tables, result.ground_truth["gt_machine_profile"])
    assert ev["n_line_months"] == 36
    assert ev["annual_hit_rate"]["flow_signature"] >= 2 / 3
    assert ev["monthly_hit_rate"]["flow_signature"] > ev["chance_rate"] * 2
    ident = fa.identify(curated, result.tables)
    assert list(ident.columns) == ["line_id", "naive_station", "flow_station"]


def test_blocking_signature_shows_on_the_busiest_line(demo):
    result, _, curated, _ = demo
    st = fa.station_table(curated, result.tables).set_index(["line_id", "station_type"])
    assert st.loc[(3, "MACHINE"), "blocked_share"] > st.loc[(1, "MACHINE"), "blocked_share"]
    assert st.loc[(3, "ASSEMBLE"), "blocked_share"] < 0.01  # the bottleneck itself is not blocked
    assert st.loc[(3, "TEST"), "starved_share"] > st.loc[(3, "ASSEMBLE"), "starved_share"]


def test_outputs_are_written(demo):
    out = demo[3]
    assert (out / "curated" / "machine_period.parquet").is_file()
    assert (out / "quality" / "kpi_monthly_demo.csv").is_file()
    csv = pd.read_csv(out / "quality" / "kpi_monthly_demo.csv", index_col=0)
    assert list(csv.index)[0] == "2025-01" and csv.shape == (12, 17)
    assert (out / "evaluation" / "bottleneck_demo.md").is_file()
