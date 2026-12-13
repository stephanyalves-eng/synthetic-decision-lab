"""SDL Liquidity forecast and Monte Carlo: no leakage, beats baselines, paired and reproducible scenarios."""

import copy
import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from _liq_support import build_module, dev_build

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def liq_dev_build():
    return dev_build()


@pytest.fixture(scope="module")
def liq_build_module():
    return build_module()


ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "projects/08-sdl-liquidity/src"


def _mod(name, rel):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, SRC / rel)
        m = importlib.util.module_from_spec(spec)
        sys.modules[name] = m
        spec.loader.exec_module(m)
    return sys.modules[name]


@pytest.fixture(scope="module")
def mid(liq_build_module):
    """A tenth-scale build (about 40 customers, 6,000 invoices): enough volume for the models to be meaningful."""
    from sdl.synthetic_core import GenerationContext, load_config

    cfg = load_config(
        ROOT / "configs/base.yaml",
        ROOT / "configs/environments/dev.yaml",
        ROOT / "projects/08-sdl-liquidity/config.yaml",
        overrides={"generation": {"scale": 0.1}},
    )
    result = (
        liq_build_module._load("generator")
        .LiquidityGenerator()
        .run(GenerationContext.from_config(cfg))
    )
    curated = liq_build_module.build_curated_layer(result.tables, cfg)
    fcm = _mod("sdl_liquidity_forecast", "analytics/forecast.py")
    prep = fcm.prepare(result.tables, curated, cfg)
    return cfg, result, curated, prep, fcm


@pytest.fixture(scope="module")
def forecast(mid):
    _, _, _, prep, fcm = mid
    return fcm.forecast_table(prep)


def test_no_future_information_reaches_an_origin_forecast(mid):
    """Rewriting everything that happens after an origin must not change that origin's forecast."""
    cfg, result, curated, prep, fcm = mid
    w0 = 60
    origin = prep.start + pd.Timedelta(days=7 * w0)
    before = fcm.expected_components(fcm.build_state(prep, w0))

    t = copy.deepcopy(result.tables)
    for name in ("receivable", "payable"):
        d = t[name]
        d.loc[d["paid_date"] > origin, "paid_date"] += pd.Timedelta(days=35)
        t[name] = d[d["invoice_date"] < origin].copy()
    cur = copy.deepcopy(curated)
    cw = cur["cash_week"]
    later = cw["week_start"] >= origin
    for col in ("receipts", "supplier_payments", "payroll", "operating_expenses", "capex"):
        cw.loc[later, col] = cw.loc[later, col] * 3.0
    altered = fcm.prepare(t, cur, cfg)
    after = fcm.expected_components(fcm.build_state(altered, w0))
    pd.testing.assert_frame_equal(
        before.reset_index(drop=True), after.reset_index(drop=True), check_exact=False, rtol=1e-9
    )


def test_ledger_model_beats_both_baselines_out_of_sample(forecast):
    bt = forecast[(forecast["is_backtest"] == 1) & forecast["actual_net_cash_flow"].notna()]
    wape = {m: g["abs_net_error"].sum() / g["actual_gross"].sum() for m, g in bt.groupby("method")}
    assert wape["ledger_model"] < wape["naive_average"]
    assert wape["ledger_model"] < wape["seasonal_naive"]
    assert wape["ledger_model"] < 0.15


def test_backtest_origins_are_chronological_and_the_forward_origin_has_no_actuals(mid, forecast):
    _, _, _, prep, _ = mid
    assert (forecast["target_week"] > forecast["origin_week"] - pd.Timedelta(days=1)).all()
    fwd = forecast[forecast["is_backtest"] == 0]
    assert fwd["origin_week"].nunique() == 1
    assert fwd["actual_net_cash_flow"].isna().all()
    assert fwd["origin_week"].iloc[0] == prep.start + pd.Timedelta(days=7 * prep.n_weeks)
    assert set(forecast["method"]) == {"ledger_model", "naive_average", "seasonal_naive"}
    assert forecast["horizon"].between(1, 13).all()


def test_forecast_net_is_receipts_less_disbursements(forecast):
    d = forecast["receipts"] - forecast["total_disbursements"] - forecast["net_cash_flow"]
    assert np.allclose(d, 0.0, atol=1e-6)


@pytest.fixture(scope="module")
def runs(mid):
    cfg, _, _, prep, _ = mid
    scn = _mod("sdl_liquidity_scenarios", "simulation/scenarios.py")
    return scn.run_all(prep, cfg, 150), scn, cfg, prep


def test_scenario_runs_are_tagged_and_ordered(runs):
    out, _, _, _ = runs
    keys = set(out["scenario_def"]["run_key"])
    assert keys == {"S0", "S1", "S2", "S3", "S4", "S5", "S5+L1", "S5+L2", "S5+L3", "S5+L4"}
    for df in out.values():
        assert set(df["data_origin"]) == {"scenario"}
    k = out["scenario_kpi"].dropna(subset=["p05"])  # liquidity-at-risk is a single value per run
    assert ((k["p05"] <= k["p50"]) & (k["p50"] <= k["p95"])).all()
    paths = out["scenario_path"]
    assert ((paths["p05"] <= paths["p50"]) & (paths["p50"] <= paths["p95"])).all()


def test_stress_hurts_and_levers_help(runs):
    out, _, _, _ = runs
    mean = out["scenario_kpi"].query("kpi_key == 'min_cash'").set_index("run_key")["mean"]
    for s in ("S1", "S2", "S4", "S5"):
        assert mean[s] < mean["S0"]
    assert mean["S5"] == mean[["S1", "S2", "S4", "S5"]].min()
    for lv in ("L1", "L2", "L3", "L4"):
        assert mean[f"S5+{lv}"] > mean["S5"]
    assert mean["S5+L4"] == mean[[f"S5+L{i}" for i in (1, 2, 3, 4)]].max()
    gap = out["scenario_kpi"].query("kpi_key == 'funding_gap'").set_index("run_key")["mean"]
    assert gap["S5"] > gap["S0"] and (gap >= 0).all()


def test_deltas_are_paired_against_the_right_base(runs):
    out, _, _, _ = runs
    d = out["scenario_delta"]
    assert set(d.loc[d["run_key"].str.startswith("S5+"), "base_key"]) == {"S5"}
    assert set(d.loc[~d["run_key"].str.startswith("S5+"), "base_key"]) == {"S0"}
    mean = out["scenario_kpi"].query("kpi_key == 'min_cash'").set_index("run_key")["mean"]
    row = d[(d["run_key"] == "S1") & (d["kpi_key"] == "min_cash")].iloc[0]
    assert row["delta"] == pytest.approx(mean["S1"] - mean["S0"])
    assert row["ci_high"] - row["ci_low"] < abs(
        row["delta"]
    )  # common random numbers: a tight paired interval


def test_monte_carlo_is_reproducible(mid):
    cfg, _, _, prep, fcm = mid
    scn = _mod("sdl_liquidity_scenarios", "simulation/scenarios.py")
    a = scn.run_all(prep, cfg, 40)["scenario_kpi"]
    b = scn.run_all(prep, cfg, 40)["scenario_kpi"]
    pd.testing.assert_frame_equal(a, b)


def test_noise_free_simulation_matches_the_analytic_forecast(mid):
    cfg, _, _, prep, fcm = mid
    sim = _mod("sdl_liquidity_simulator", "simulation/simulator.py")
    c2 = copy.deepcopy(cfg)
    s = c2.raw["scenario"]
    s.update(global_delay_sd_days=0.0, slow_customer_probability=0.0, invoicing_noise_sd=0.0,
             opex_noise_sd=0.0, capex_surprise_probability=0.0)  # fmt: skip
    sm = sim.Simulator(fcm.build_state(prep, prep.n_weeks), c2)
    rng = np.random.default_rng(5)
    mean = np.mean([sm.simulate(sim.BASE_PARAMS, rng)["closing"] for _ in range(200)], axis=0)
    exp = sm.expected()
    scale = np.abs(exp - sm.st.opening).max()
    assert np.abs(mean - exp).max() < 0.03 * scale
