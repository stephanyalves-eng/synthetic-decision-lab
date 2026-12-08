"""SDL Performance KPIs and PVM against the worked examples of docs/kpi_definitions.md."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.synthetic_core import load_config

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "04-sdl-performance"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


k = _load("sdl_performance_kpis_t", PROJECT / "src" / "analytics" / "kpis.py")
pvm = k.pvm
CFG = load_config(
    ROOT / "configs/base.yaml", ROOT / "configs/environments/demo.yaml", PROJECT / "config.yaml"
)
ACCOUNTS = pd.DataFrame(CFG.raw["accounts"]).set_index("account_id")


def _pnl(period, unit, actual, budget, forecast=None):
    """pnl_month rows for one month and unit from {account: amount} dicts."""
    version = {4: "3+9", 5: "3+9", 6: "3+9", 7: "6+6", 8: "6+6", 9: "6+6"}.get(period % 100)
    version = version or ("9+3" if period % 100 >= 10 else None)
    rows = []
    for acct in sorted(set(actual) | set(budget)):
        a = ACCOUNTS.loc[acct]
        fc = None if version is None else (forecast or {}).get(acct, 0.0)
        rows.append(
            {
                "period_key": period,
                "fiscal_year": period // 100,
                "business_unit_id": unit,
                "account_id": acct,
                "pnl_line": a["pnl_line"],
                "behavior": a["behavior"],
                "is_above_ebitda": bool(a["ebitda"]),
                "actual": float(actual.get(acct, 0.0)),
                "budget": float(budget.get(acct, 0.0)),
                "forecast": fc,
                "forecast_version": version,
            }
        )
    return rows


# Worked example of section 4 (actual), with the budget and forecast of section 5.
ACT = {4000: 1000, 4100: -100, 5000: -300, 5100: -120, 5200: -80, 6000: -30, 6050: -27}
ACT |= {6100: -200, 7000: -40}
BUD = {4000: 1050, 4100: -100, 5000: -350, 5100: -130, 5200: -80, 6000: -32, 6050: -28}
BUD |= {6100: -180, 7000: -40}
FCT = dict(ACT) | {4000: 980, 6100: -190}


def _psm(period, unit, rows):
    out = []
    for product, segment, qa, ra, va, qb, rb, vb in rows:
        out.append(
            {
                "period_key": period,
                "fiscal_year": period // 100,
                "month": period % 100,
                "business_unit_id": unit,
                "product_id": product,
                "segment_id": segment,
                "act_quantity": qa,
                "act_net_revenue": ra,
                "act_variable_cost": va,
                "act_contribution": ra + va,
                "bud_quantity": qb,
                "bud_net_revenue": rb,
                "bud_variable_cost": vb,
                "bud_contribution": rb + vb,
                "fct_quantity": None,
                "fct_net_revenue": None,
                "fct_variable_cost": None,
                "fct_contribution": None,
            }
        )
    return out


# PVM worked example of section 6: X (sold to two segments), Y, and the launch Z.
PVM_ROWS = [
    (1, 1, 70, 770.0, -455.0, 100, 1000.0, -600.0),
    (1, 2, 50, 550.0, -325.0, 0, 0.0, 0.0),
    (2, 1, 60, 1140.0, -720.0, 100, 2000.0, -1200.0),
    (3, 1, 10, 300.0, -200.0, 0, 0.0, 0.0),
]


def fixture() -> dict[str, pd.DataFrame]:
    pnl = (
        _pnl(202404, 1, ACT, BUD, FCT)
        + _pnl(202304, 1, {4000: 800, 6100: -680}, {}, {4000: 800, 6100: -680})
        + _pnl(202401, 1, {4000: 500, 6100: -400}, {4000: 500, 6100: -400})
        + _pnl(202404, 9, {6100: -50}, {6100: -60}, {6100: -55})
    )
    return {
        "pnl_month": pd.DataFrame(pnl),
        "product_segment_month": pd.DataFrame(_psm(202405, 1, PVM_ROWS)),
    }


C = fixture()


def test_profitability_kpis_match_the_worked_example():
    v = k.compute_all(C, month=202404, business_unit=1)
    assert v["net_revenue"] == 900
    assert v["gross_profit"] == 400
    assert v["gross_margin"] == pytest.approx(400 / 900)
    assert v["contribution_margin"] == 423
    assert v["contribution_margin_ratio"] == pytest.approx(0.47)
    assert v["fixed_costs"] == -280
    assert v["ebitda"] == 143
    assert v["ebitda"] == v["contribution_margin"] + v["fixed_costs"]
    assert v["ebitda_margin"] == pytest.approx(143 / 900)
    assert v["ebit"] == 103
    assert v["break_even_revenue"] == pytest.approx(595.745, abs=1e-3)
    assert v["margin_of_safety"] == pytest.approx(0.338, abs=1e-3)
    assert v["operating_leverage"] == pytest.approx(2.958, abs=1e-3)
    # prior year 202304: net revenue 800, EBITDA 120 -> (143/120 - 1) / (900/800 - 1)
    assert v["operating_leverage_arc"] == pytest.approx((143 / 120 - 1) / 0.125)


def test_budget_and_forecast_variances_match_the_worked_example():
    v = k.compute_all(C, month=202404, business_unit=1)
    assert v["net_revenue_vs_budget"] == -50
    assert v["net_revenue_vs_budget_pct"] == pytest.approx(-50 / 950)
    assert v["ebitda_vs_budget"] == -7
    assert v["ebitda_vs_budget_pct"] == pytest.approx(-7 / 150)
    assert v["contribution_vs_budget"] == 423 - 410
    assert v["net_revenue_vs_forecast"] == 20
    assert v["net_revenue_vs_forecast_pct"] == pytest.approx(20 / 880)
    assert v["ebitda_vs_forecast"] == 10
    assert v["ebitda_vs_forecast_pct"] == pytest.approx(10 / 133)


def test_corporate_is_part_of_the_company_but_has_no_margin():
    corp = k.compute_all(C, month=202404, business_unit=9)
    assert corp["net_revenue"] == 0 and corp["ebitda"] == -50
    assert math.isnan(corp["ebitda_margin"]) and math.isnan(corp["gross_margin"])
    assert math.isnan(corp["operating_leverage"])  # EBITDA <= 0
    company = k.compute_all(C, month=202404)
    assert company["ebitda"] == 143 - 50
    assert company["ebitda_vs_budget"] == 93 - (150 - 60)
    assert company["ebitda_vs_budget_pct"] == pytest.approx(3 / 90)  # favorable: a smaller cost
    assert company["ebitda_vs_forecast"] == 93 - (133 - 55)


def test_months_without_forecast_are_blank_and_left_out_of_the_year():
    jan = k.compute_all(C, month=202401, business_unit=1)
    assert math.isnan(jan["net_revenue_vs_forecast"]) and math.isnan(jan["ebitda_vs_forecast"])
    assert jan["net_revenue_vs_budget"] == 0
    year = k.compute_all(C, year=2024, business_unit=1)
    assert year["net_revenue"] == 1400
    assert year["net_revenue_vs_forecast"] == 20  # January counts on neither side
    assert year["ebitda_vs_forecast"] == 10


def test_ratios_of_sums_not_averages_of_ratios():
    year = k.compute_all(C, year=2024, business_unit=1)
    assert year["ebitda"] == 243
    assert year["ebitda_margin"] == pytest.approx(243 / 1400)
    assert year["ebitda_margin"] != pytest.approx((143 / 900 + 100 / 500) / 2)


def test_pvm_matches_the_worked_example_and_reconciles():
    v = k.compute_all(C, month=202405, business_unit=1)
    assert v["pvm_volume"] == pytest.approx(-300)
    assert v["pvm_mix"] == pytest.approx(-300)
    assert v["pvm_price"] == pytest.approx(60)
    assert v["pvm_new_lost"] == pytest.approx(300)
    assert v["pvm_cost"] == pytest.approx(-60)
    psm = C["product_segment_month"]
    d = pvm.decompose(pvm.by_product(psm, "act"), pvm.by_product(psm, "bud"))
    assert d["rev_change"] == pytest.approx(2760 - 3000)
    assert (d["cm_volume"], d["cm_mix"], d["cm_price"]) == pytest.approx((-120, -120, 60))
    assert d["cm_new_lost"] == pytest.approx(100)
    assert d["cm_change"] == pytest.approx(1060 - 1200)
    assert pvm.residual(d, "rev") == pytest.approx(0, abs=1e-9)
    assert pvm.residual(d, "cm") == pytest.approx(0, abs=1e-9)


def test_pvm_reconciles_on_random_sets_with_launches_and_losses():
    rng = np.random.default_rng(5)
    for _ in range(50):
        n = 12
        q_a = rng.integers(0, 50, n).astype(float)
        q_b = rng.integers(0, 50, n).astype(float)
        a = pd.DataFrame(
            {"q": q_a, "r": q_a * rng.uniform(5, 50, n), "v": -q_a * rng.uniform(1, 20, n)}
        )
        b = pd.DataFrame(
            {"q": q_b, "r": q_b * rng.uniform(5, 50, n), "v": -q_b * rng.uniform(1, 20, n)}
        )
        d = pvm.decompose(a, b)
        assert pvm.residual(d, "rev") == pytest.approx(0, abs=1e-6)
        assert pvm.residual(d, "cm") == pytest.approx(0, abs=1e-6)
        assert d["rev_cost"] == 0


def test_pvm_with_nothing_changed_is_all_zero():
    a = pd.DataFrame({"q": [10.0, 5.0], "r": [100.0, 80.0], "v": [-40.0, -30.0]})
    d = pvm.decompose(a, a.copy())
    for c in pvm.COMPONENTS:
        assert d[f"rev_{c}"] == pytest.approx(0) and d[f"cm_{c}"] == pytest.approx(0)


def test_product_and_segment_selections_stop_at_contribution_margin():
    v = k.compute_all(C, month=202405, product=1)
    assert v["net_revenue"] == 1320
    assert v["contribution_margin"] == 1320 - 780
    assert v["net_revenue_vs_budget"] == 1320 - 1000
    for key in ("gross_profit", "ebitda", "ebit", "fixed_costs", "break_even_revenue"):
        assert math.isnan(v[key]), key
    s = k.compute_all(C, month=202405, segment=2)
    assert s["net_revenue"] == 550 and math.isnan(s["ebitda_margin"])


def test_variance_pct_is_nan_on_a_tiny_budget_and_empty_selections_do_not_fail():
    assert math.isnan(k._variance_pct(10.0, 0.5))
    assert k._variance_pct(10.0, -5.0) == pytest.approx(3.0)
    v = k.compute_all(C, month=202312)
    assert v["net_revenue"] == 0
    assert math.isnan(v["gross_margin"]) and math.isnan(v["pvm_price"])


def test_registry_is_documented_and_unique():
    reg = k.build_registry()
    assert not reg.undocumented()
    keys = [x.key for x in reg]
    assert len(keys) == len(set(keys)) == 27
    spec = (PROJECT / "PROJECT_SPEC.md").read_text(encoding="utf-8")
    names = {x.name for x in reg}
    for metric in ("Net Revenue", "Gross Profit", "Gross Margin", "EBITDA", "EBITDA Margin"):
        assert metric in names and metric in spec
    assert {"Contribution Margin", "Break-Even Revenue", "Operating Leverage"} <= names


def test_constants_follow_the_config():
    assert CFG.raw["kpi"]["variance_pct_min_base"] == k.VARIANCE_PCT_MIN_BASE
    assert CFG.raw["kpi"]["dol_arc_min_revenue_change"] == k.DOL_ARC_MIN_REVENUE_CHANGE


def test_catalog_mentions_every_kpi_and_is_labelled_synthetic():
    md = k.render_catalog()
    assert "synthetic" in md.lower()
    for x in k.build_registry():
        assert x.name in md


def test_committed_catalog_equals_a_fresh_render():
    committed = (PROJECT / "docs" / "kpi_catalog.md").read_text(encoding="utf-8")
    assert committed.strip() == k.render_catalog().strip()
