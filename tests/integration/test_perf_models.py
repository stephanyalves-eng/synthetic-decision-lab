"""SDL Performance M4 on generated data: origins, chronology, no future information, and the demo
results quoted in the model card."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "04-sdl-performance"
_spec = importlib.util.spec_from_file_location(
    "sdl_performance_build_m", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
ra = bd._load_path("sdl_performance_run_analytics", PROJECT / "src/analytics/run_analytics.py")
el = ra._load("elasticity")
fc = ra._load("forecast")


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("perf_m4_dev")
    cfg, result, _, tables = bd.build("dev", out=out)
    return cfg, result, tables, out


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("perf_m4_demo")
    cfg, result, _, tables = bd.build("demo", out=out)
    return cfg, result, tables, out


def test_outputs_are_tagged_and_written(dev):
    _, _, t, out = dev
    for name in ("elasticity_estimate", "model_forecast", "variance_attribution"):
        assert set(t[name]["data_origin"]) == {"analytical_estimate"}, name
        assert (out / "curated" / f"{name}.parquet").exists()
    for name in ("scenario_run", "scenario_kpi", "scenario_delta"):
        assert set(t[name]["data_origin"]) == {"scenario"}, name
    ev = out / "evaluation"
    for f in ("evaluation_dev.md", "scenarios_dev.md", "forecast_eval_dev.csv"):
        assert (ev / f).exists()
    assert "synthetic" in (ev / "scenarios_dev.md").read_text(encoding="utf-8").lower()


def test_forecasts_are_chronological(dev):
    cfg, _, t, _ = dev
    mf = t["model_forecast"]
    assert (mf["origin"] < mf["target"]).all()
    assert (mf["target"] // 100 == cfg.raw["forecast"]["test_year"]).all()
    assert set(mf["horizon"]) == {1, 2, 3}
    gap = (mf["target"] // 100 * 12 + mf["target"] % 100) - (
        mf["origin"] // 100 * 12 + mf["origin"] % 100
    )
    assert (gap == mf["horizon"]).all()


def _inputs(cfg, result, psm, est):
    t = result.tables
    return fc.Inputs(
        psm, t["product_price_list"], t["dim_product"], t["budget_sales"], t["forecast_sales"],
        el.chosen(est)["elasticity"],
    )  # fmt: skip


def test_driver_forecast_uses_no_information_after_its_origin(dev):
    cfg, result, t, _ = dev
    psm = t["product_segment_month"]
    est = t["elasticity_estimate"].drop(columns=["data_origin", "scenario_key"])
    origin, target = 202506, 202508
    before = fc.driver_forecast(_inputs(cfg, result, psm, est), origin, target)
    later = psm["period_key"] > origin
    changed = psm.copy()
    for c in [c for c in psm.columns if c.startswith("act_")]:
        changed.loc[later, c] = changed.loc[later, c] * 3
    after = fc.driver_forecast(_inputs(cfg, result, changed, est), origin, target)
    for k in before:
        assert after[k] == pytest.approx(before[k], nan_ok=True), k


def test_elasticity_reads_only_the_training_years(dev):
    cfg, result, t, _ = dev
    psm = t["product_segment_month"]
    train = cfg.raw["forecast"]["train_years"]
    args = (result.tables["product_price_list"], result.tables["dim_product"], train)
    a = el.estimate(psm, *args)
    changed = psm.copy()
    test_rows = changed["fiscal_year"] > max(train)
    changed.loc[test_rows, "act_quantity"] = changed.loc[test_rows, "act_quantity"] * 5
    b = el.estimate(changed, *args)
    assert b["elasticity"].tolist() == pytest.approx(a["elasticity"].tolist())


def test_attribution_and_scenarios_are_consistent(dev):
    cfg, _, t, _ = dev
    assert t["variance_attribution"]["residual"].abs().max() < 1e-4
    d = t["scenario_delta"]
    reps = cfg.raw["scenario_runs"]["replications"]
    assert (d["n"] == reps).all()
    s1 = d[(d["scenario_key"] == "S1")].set_index("kpi")
    assert s1.loc["net_revenue", "mean_delta"] == 0 and s1.loc["ebitda", "ci_high"] < 0
    runs = t["scenario_run"]
    assert len(runs) == reps * len(cfg.raw["scenarios"])


def test_demo_results_quoted_in_the_model_card(demo):
    _, _, t, out = demo
    ev = pd.read_csv(out / "evaluation" / "forecast_eval_demo.csv")
    nr = ev[(ev["grain"] == "product_month") & (ev["measure"] == "net_revenue")]
    w = nr.pivot_table(index="horizon", columns="method", values="wape")
    assert (w["driver"] < w["seasonal_naive"]).all() and (w["driver"] < w["company_budget"]).all()
    unit = ev[(ev["grain"] == "unit_month") & (ev["measure"] == "net_revenue")]
    uw = unit.pivot_table(index="horizon", columns="method", values="wape")
    assert uw.loc["3", "driver"] > uw.loc["3", "company_budget"]  # loses at 3 months: reported

    e = pd.read_csv(out / "evaluation" / "elasticity_eval_demo.csv")
    err = e.assign(abs_error=e["error"].abs()).groupby("method")["abs_error"].mean()
    assert err["iv"] < err["ols"]
    assert e[e["method"] == "iv"]["truth_in_ci"].sum() == 3

    events = pd.read_csv(out / "evaluation" / "event_attribution_eval_demo.csv")
    assert len(events) == 9 and events["separated"].all()

    d = t["scenario_delta"].set_index(["scenario_key", "kpi"])
    assert d.loc[("S1", "ebitda"), "ci_high"] < 0
    assert d.loc[("S3", "ebitda"), "ci_low"] > 0
    assert d.loc[("S3", "units"), "ci_high"] < 0
    assert d.loc[("S4", "net_revenue"), "ci_high"] < 0
    assert d.loc[("S5", "ebitda"), "mean_delta"] > d.loc[("S1", "ebitda"), "mean_delta"]
