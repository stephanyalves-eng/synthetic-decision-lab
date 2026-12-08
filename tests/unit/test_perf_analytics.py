"""SDL Performance M4 building blocks on small, hand-built inputs."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "04-sdl-performance"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


el = _load("sdl_perf_el_t", PROJECT / "src" / "analytics" / "elasticity.py")
fc = _load("sdl_perf_fc_t", PROJECT / "src" / "analytics" / "forecast.py")
va = _load("sdl_perf_va_t", PROJECT / "src" / "analytics" / "variance.py")
sc = _load("sdl_perf_sc_t", PROJECT / "src" / "simulation" / "scenarios.py")


def _panel(true_eps: dict[int, float], noise: float = 0.0, seed: int = 0):
    """Product x segment x month rows whose volume follows a constant elasticity exactly."""
    rng = np.random.default_rng(seed)
    rows, lists = [], []
    for p in range(1, 9):
        base_lp = 10.0 + p
        for y, year in enumerate((2023, 2024)):
            lp = base_lp * (1 + 0.03 * y * (p % 3 - 1) + 0.02 * y)
            lists.append({"product_id": p, "fiscal_year": year, "list_price": lp})
            for m in range(1, 13):
                for s, eps in true_eps.items():
                    disc = 0.1 + 0.03 * ((p + m + s) % 4 == 0)
                    price = lp * (1 - disc)
                    q = (
                        200
                        * (1 + 0.1 * np.sin(m))
                        * price**eps
                        * np.exp(noise * rng.standard_normal())
                    )
                    rows.append(
                        {
                            "period_key": year * 100 + m,
                            "fiscal_year": year,
                            "business_unit_id": 1 + p % 2,
                            "product_id": p,
                            "segment_id": s,
                            "act_quantity": q,
                            "act_net_revenue": q * price,
                        }
                    )
    dim = pd.DataFrame(
        {"product_id": range(1, 9), "launch_period": pd.NA, "discontinue_period": pd.NA}
    )
    return pd.DataFrame(rows), pd.DataFrame(lists), dim


def test_elasticity_recovers_a_noiseless_constant_elasticity():
    psm, lists, dim = _panel({1: -0.8, 2: -1.6})
    est = el.estimate(psm, lists, dim, [2023, 2024]).set_index(["segment_id", "method"])
    for seg, eps in ((1, -0.8), (2, -1.6)):
        for m in el.METHODS:
            assert est.loc[(seg, m), "elasticity"] == pytest.approx(eps, abs=1e-6)


def test_elasticity_leaves_out_launched_and_discontinued_products():
    psm, lists, dim = _panel({1: -1.0})
    dim.loc[dim["product_id"] == 1, "launch_period"] = 202303
    dim.loc[dim["product_id"] == 2, "discontinue_period"] = 202406
    d = el.panel(psm, lists, dim, [2023, 2024])
    assert not d["product_id"].isin([1, 2]).any()


def test_evaluate_weights_truth_by_volume():
    psm, lists, dim = _panel({1: -1.0})
    est = el.estimate(psm, lists, dim, [2023, 2024])
    gt = pd.DataFrame({"product_id": range(1, 9), "segment_id": 1, "true_elasticity": -1.0})
    out = el.evaluate(est, gt, psm, dim, [2023, 2024])
    assert out["true_elasticity"].tolist() == pytest.approx([-1.0, -1.0])
    assert out["truth_in_ci"].all()


def test_company_version_is_the_latest_made_before_the_origin():
    assert fc.company_version(202412, 202501) is None  # next year: only the budget exists
    assert fc.company_version(202502, 202504) is None
    assert fc.company_version(202503, 202505) == "3+9"
    assert fc.company_version(202508, 202510) == "6+6"
    assert fc.company_version(202511, 202512) == "9+3"


def test_add_months_crosses_years():
    assert fc._add_months(202411, 3) == 202502
    assert fc._add_months(202501, -15) == 202310


def test_forecast_evaluation_is_a_ratio_of_sums():
    t = pd.DataFrame(
        {
            "origin": 202412,
            "target": [202501, 202501],
            "horizon": 1,
            "product_id": [1, 2],
            "business_unit_id": 1,
            "actual_net_revenue": [100.0, 300.0],
            "actual_contribution": [40.0, 120.0],
        }
    )
    for m in fc.METHODS:
        t[f"{m}_net_revenue"] = [110.0, 270.0]
        t[f"{m}_contribution"] = [40.0, 120.0]
    ev = fc.evaluate(t).set_index(["grain", "measure", "method", "horizon"])
    r = ev.loc[("product_month", "net_revenue", "driver", "1")]
    assert r["wape"] == pytest.approx(40 / 400) and r["bias"] == pytest.approx(-20 / 400)
    u = ev.loc[("unit_month", "net_revenue", "driver", "all")]
    assert u["wape"] == pytest.approx(20 / 400)  # errors offset inside the unit


def _base(n=4):
    return sc.Base(
        unit=np.array([1, 1, 2, 2][:n]),
        segment=np.array([1, 2, 1, 2][:n]),
        qty=np.full((n, 12), 100.0),
        list_price=np.full(n, 10.0),
        list_change=np.full(n, 1.02),
        discount=np.full(n, 0.1),
        material=np.full(n, 3.0),
        labor=np.full(n, 1.0),
        freight=np.full(n, 0.5),
        commission_rate=np.full(n, 0.02),
        idx_start={1: 1.0, 2: 1.0},
        idx_drift={1: 0.002, 2: 0.0},
        idx_sd={1: 0.01, 2: 0.02},
        fixed=-1000.0,
        sigma_cell=0.1,
        sigma_unit=0.05,
        elasticity=pd.DataFrame(
            {"elasticity": [-1.0, -2.0], "std_error": [0.1, 0.2]}, index=[1, 2]
        ),
    )


def test_scenarios_share_draws_and_factors_act_as_defined():
    b = _base()
    d = sc.draws(b, 7)
    a = sc.simulate(b, d, {})
    assert sc.simulate(b, sc.draws(b, 7), {}) == a  # same seed, same result
    assert sc.simulate(b, sc.draws(b, 8), {})["net_revenue"] != a["net_revenue"]
    vol = sc.simulate(b, d, {"volume_factor": 0.95})
    assert vol["net_revenue"] == pytest.approx(0.95 * a["net_revenue"])
    assert vol["contribution_margin_ratio"] == pytest.approx(a["contribution_margin_ratio"])
    mat = sc.simulate(b, d, {"material_factor": 1.1})
    assert mat["net_revenue"] == a["net_revenue"] and mat["ebitda"] < a["ebitda"]
    price = sc.simulate(b, d, {"price_factor": 1.03})
    assert price["units"] < a["units"]
    ratio = price["units"] / a["units"]
    eps = d["elasticity"]
    assert min(1.03**eps) <= ratio <= max(1.03**eps)
    assert (d["elasticity"] <= 0).all()
    assert a["ebitda"] == pytest.approx(a["contribution_margin"] + b.fixed)


def test_paired_deltas_are_exact_for_deterministic_shifts():
    b = _base()
    raw = {
        "generation": {"seed": 1},
        "scenario_runs": {"replications": 5, "seed_step": 3, "baseline": "A"},
        "scenarios": {"A": {"name": "Base"}, "V": {"name": "Vol", "volume_factor": 0.9}},
    }
    runs = sc.run_scenarios(b, raw)
    d = sc.paired_deltas(runs, raw).set_index("kpi")
    base_nr = runs[runs["scenario_key"] == "A"]["net_revenue"]
    assert d.loc["net_revenue", "mean_delta"] == pytest.approx(-0.1 * base_nr.mean())
    assert d.loc["contribution_margin_ratio", "mean_delta"] == pytest.approx(0, abs=1e-12)
    assert d.loc["fixed_costs", "ci_low"] == d.loc["fixed_costs", "ci_high"] == 0


def test_variance_attribution_sums_to_the_ebitda_variance():
    pnl = pd.DataFrame(
        {
            "period_key": [202401] * 4,
            "fiscal_year": 2024,
            "business_unit_id": [1, 1, 1, 9],
            "account_id": [4000, 5000, 6100, 6100],
            "pnl_line": ["gross_revenue", "cogs", "operating_expense", "operating_expense"],
            "behavior": ["variable", "variable", "fixed", "fixed"],
            "is_above_ebitda": True,
            "actual": [900.0, -400.0, -210.0, -50.0],
            "budget": [1000.0, -450.0, -200.0, -60.0],
        }
    )
    pvm = pd.DataFrame(
        {
            "comparison": "actual_vs_budget",
            "period_type": ["month", "year", "month", "year"],
            "period": [202401, 2024, 202401, 2024],
            "business_unit_id": pd.array([1, 1, pd.NA, pd.NA], dtype="Int64"),
            "measure": "contribution_margin",
            "change": [-50.0] * 4,
            "volume": [-60.0] * 4,
            "mix": [5.0] * 4,
            "price": [10.0] * 4,
            "cost": [-5.0] * 4,
            "new_lost": [0.0] * 4,
        }
    )
    att = va.attribution(pnl, pvm)
    assert att["residual"].abs().max() == pytest.approx(0)
    u1 = att[(att["period_type"] == "month") & (att["business_unit_id"] == 1)].iloc[0]
    assert u1["ebitda_variance"] == -60 and u1["fixed_cost"] == -10
    assert u1["main_adverse_driver"] == "volume"
    corp = att[(att["period_type"] == "month") & (att["business_unit_id"] == 9)].iloc[0]
    assert corp["fixed_cost"] == 10 and corp["main_adverse_driver"] == "none"
