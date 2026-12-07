"""SDL Control analytics (M4) on the dev dataset: tags, chronology, no-future leakage, scenarios."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "03-sdl-control"
_spec = importlib.util.spec_from_file_location(
    "sdl_control_build_a", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
so = bd._load_path("sdl_control_so_a", PROJECT / "src" / "analytics" / "stockout_risk.py")
kp = bd._load_path("sdl_control_kp_a", PROJECT / "src" / "analytics" / "kpis.py")
sc = bd._load_path("sdl_control_sc_a", PROJECT / "src" / "simulation" / "scenarios.py")

ANALYTIC = [
    "supplier_segment",
    "exception_flag",
    "demand_forecast",
    "sku_variability",
    "stockout_risk",
]


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("control_an")
    cfg, result, report, curated = bd.build("dev", out=out)
    return cfg, result, report, curated, out


def test_analytical_tables_are_tagged_written_and_reported(dev):
    _, _, report, curated, out = dev
    assert report.passed
    for name in ANALYTIC:
        assert (curated[name]["data_origin"] == "analytical_estimate").all(), name
        assert (out / "curated" / f"{name}.parquet").is_file()
    assert (out / "evaluation" / "evaluation_dev.md").is_file()
    assert (out / "evaluation" / "forecast_eval_dev.csv").is_file()
    prov = (out / "provenance.json").read_text(encoding="utf-8")
    assert "demand_forecast" in prov and "stockout_risk" in prov


def test_every_forecast_is_made_before_its_target_week(dev):
    fc = dev[3]["demand_forecast"]
    assert (fc["origin_week_key"] < fc["target_week_key"]).all()
    assert fc["horizon_weeks"].between(1, 4).all()
    assert fc.groupby(["sku_id", "origin_week_key", "horizon_weeks", "model"]).size().max() == 1


def test_risk_is_a_probability_and_the_kpis_use_it(dev):
    _, _, _, curated, _ = dev
    r = curated["stockout_risk"]
    assert r["risk"].between(0, 1).all() and r["risk_structural"].between(0, 1).all()
    got = kp.compute_all(curated)
    assert 0 <= got["stockout_risk"] <= 1
    assert 0 < got["forecast_accuracy"] <= 1
    assert np.isfinite(got["forecast_bias"])
    plain = kp.compute_all({k: v for k, v in curated.items() if k not in ANALYTIC})
    assert np.isnan(plain["forecast_accuracy"]) and np.isnan(plain["stockout_risk"])
    assert plain["otif_line"] == got["otif_line"]  # the facts do not depend on the estimates


def test_stockout_risk_at_an_origin_uses_nothing_after_it(dev):
    cfg, _, _, curated, _ = dev
    full = so.stockout_risk(curated)
    week = 20
    d = pd.Timestamp(curated["sku_dc_week"].query("week_no == @week")["snapshot_date"].iloc[0])
    cut = {
        "sku_dc_week": curated["sku_dc_week"][curated["sku_dc_week"]["snapshot_date"] <= d],
        "sales_line_fact": curated["sales_line_fact"][
            pd.to_datetime(curated["sales_line_fact"]["requested_date"]) <= d
        ],
        "po_line_fact": curated["po_line_fact"][
            pd.to_datetime(curated["po_line_fact"]["po_date"]) <= d
        ],
    }
    part = so.stockout_risk(cut)
    key = ["sku_id", "warehouse_id"]
    a = full[full["week_no"] == week].sort_values(key)[key + ["risk"]].reset_index(drop=True)
    b = part[part["week_no"] == week].sort_values(key)[key + ["risk"]].reset_index(drop=True)
    assert len(a) == len(b) > 0
    np.testing.assert_allclose(a["risk"], b["risk"], atol=1e-12)


def test_calibration_never_sees_test_outcomes(dev):
    _, _, _, curated, _ = dev
    scored = so.attach_outcome(so.stockout_risk(curated), curated)
    base = so.calibrate(scored, test_weeks=12)
    flipped = scored.copy()
    last = int(flipped["week_no"].max())
    mask = flipped["week_no"] >= last - 12 + 1
    flipped.loc[mask, "stockout_next_14d"] = 1 - flipped.loc[mask, "stockout_next_14d"]
    other = so.calibrate(flipped, test_weeks=12)
    np.testing.assert_allclose(base["risk_cal"], other["risk_cal"])


def test_scenarios_are_tagged_and_the_outage_hurts_service():
    runs = sc.run_scenarios("dev", replications=2, keys=["A", "S1"])
    assert (runs["data_origin"] == "scenario").all()
    assert set(runs["scenario_key"]) == {"A", "S1"} and len(runs) == 4
    d = sc.paired_deltas(runs, kpis=["on_time_rate", "fill_rate_unit"])
    assert (d["data_origin"] == "scenario").all()
    ot = d[(d["scenario_key"] == "S1") & (d["kpi"] == "on_time_rate")].iloc[0]
    assert ot["delta_mean"] < 0
