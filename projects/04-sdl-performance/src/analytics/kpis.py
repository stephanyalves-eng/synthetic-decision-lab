"""SDL Performance KPI registry: definitions and reference implementations.

Definitions are in docs/kpi_definitions.md and must not drift from this file. Every aggregate is a
ratio of sums of signed amounts over the curated rows of the selection (never an average of
ratios). The Python values are the reference that the DAX measures must reproduce (M5).

Selection: one month (`month`, a period key such as 202403) or one fiscal year (`year`), and
optionally one business unit (`business_unit`, 9 = Corporate), one segment (`segment`) or one
product (`product`). With a segment or product selected, only the KPIs defined at product level
(net revenue, contribution margin and their variances and PVM) have a value; the rest are NaN,
because fixed costs are not allocated (kpi_definitions.md section 3). Synthetic data only.
"""

# ruff: noqa: E501  (the registry holds long definition strings)
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry, safe_divide
from sdl.reporting_utils import kpi_catalog_markdown

NAN = float("nan")
VARIANCE_PCT_MIN_BASE = 1.0  # config.yaml kpi.variance_pct_min_base (checked by a test)
DOL_ARC_MIN_REVENUE_CHANGE = 0.01  # config.yaml kpi.dol_arc_min_revenue_change
REVENUE_LINES = ("gross_revenue", "deductions")


def _load_pvm():
    name = "sdl_performance_pvm"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name("pvm.py"))
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


pvm = _load_pvm()


def _ratio(n, d) -> float:
    return float(safe_divide(float(n), float(d)))


def _variance_pct(actual: float, base: float) -> float:
    if np.isnan(actual) or np.isnan(base) or abs(base) < VARIANCE_PCT_MIN_BASE:
        return NAN
    return (actual - base) / abs(base)


def _period_filter(df: pd.DataFrame, month, year) -> pd.DataFrame:
    if month is not None:
        df = df[df["period_key"] == month]
    if year is not None:
        df = df[df["fiscal_year"] == year]
    return df


def select(
    curated: dict[str, pd.DataFrame],
    month: int | None = None,
    year: int | None = None,
    business_unit: int | None = None,
    segment: int | None = None,
    product: int | None = None,
    _prior: bool = True,
) -> dict:
    """Rows of each curated table that belong to the selection (and the prior-year selection)."""
    pnl = _period_filter(curated["pnl_month"], month, year)
    psm = _period_filter(curated["product_segment_month"], month, year)
    if business_unit is not None:
        pnl = pnl[pnl["business_unit_id"] == business_unit]
        psm = psm[psm["business_unit_id"] == business_unit]
    if segment is not None:
        psm = psm[psm["segment_id"] == segment]
    if product is not None:
        psm = psm[psm["product_id"] == product]
    product_level = segment is not None or product is not None
    sel = {"pnl": None if product_level else pnl, "psm": psm, "prior": None}
    if _prior and (month is not None or year is not None):
        prior_args = {
            "month": None if month is None else month - 100,
            "year": None if year is None else year - 1,
            "business_unit": business_unit,
            "segment": segment,
            "product": product,
            "_prior": False,
        }
        prior = select(curated, **prior_args)
        if len(prior["psm"]) or (prior["pnl"] is not None and len(prior["pnl"])):
            sel["prior"] = prior
    return sel


# ---------------------------------------------------------------- P&L building blocks
def _line_sum(sel, lines, column="actual", where=None) -> float:
    p = sel["pnl"]
    if p is None:
        return NAN
    rows = p[p["pnl_line"].isin(lines)]
    if where is not None:
        rows = rows[where(rows)]
    if column == "forecast":
        rows = rows[rows["forecast"].notna()]
    return float(rows[column].sum())


def _net_revenue(sel, column="actual") -> float:
    if sel["pnl"] is None:  # product level: from the product table
        col = {"actual": "act", "budget": "bud", "forecast": "fct"}[column]
        rows = sel["psm"]
        if column == "forecast":
            rows = rows[rows["fct_net_revenue"].notna()]
        return float(rows[f"{col}_net_revenue"].sum())
    return _line_sum(sel, REVENUE_LINES, column)


def _contribution(sel, column="actual") -> float:
    if sel["pnl"] is None:
        col = {"actual": "act", "budget": "bud", "forecast": "fct"}[column]
        rows = sel["psm"]
        if column == "forecast":
            rows = rows[rows["fct_contribution"].notna()]
        return float(rows[f"{col}_contribution"].sum())
    p = sel["pnl"]
    rows = p[p["behavior"] == "variable"]
    if column == "forecast":
        rows = rows[rows["forecast"].notna()]
    return float(rows[column].sum())


def _ebitda(sel, column="actual") -> float:
    p = sel["pnl"]
    if p is None:
        return NAN
    rows = p[p["is_above_ebitda"]]
    if column == "forecast":
        rows = rows[rows["forecast"].notna()]
    return float(rows[column].sum())


def _fixed(sel, column="actual") -> float:
    p = sel["pnl"]
    if p is None:
        return NAN
    return float(p.loc[(p["behavior"] == "fixed") & p["is_above_ebitda"], column].sum())


# ---------------------------------------------------------------- profitability
def net_revenue(sel) -> float:
    return _net_revenue(sel)


def gross_profit(sel) -> float:
    return _line_sum(sel, (*REVENUE_LINES, "cogs"))


def gross_margin(sel) -> float:
    return _ratio(gross_profit(sel), net_revenue(sel))


def contribution_margin(sel) -> float:
    return _contribution(sel)


def contribution_margin_ratio(sel) -> float:
    return _ratio(contribution_margin(sel), net_revenue(sel))


def fixed_costs(sel) -> float:
    return _fixed(sel)


def ebitda(sel) -> float:
    return _ebitda(sel)


def ebitda_margin(sel) -> float:
    return _ratio(ebitda(sel), net_revenue(sel))


def ebit(sel) -> float:
    p = sel["pnl"]
    return NAN if p is None else float(p["actual"].sum())


def break_even_revenue(sel) -> float:
    ratio = contribution_margin_ratio(sel)
    if np.isnan(ratio) or ratio <= 0 or np.isnan(fixed_costs(sel)):
        return NAN
    return -fixed_costs(sel) / ratio


def margin_of_safety(sel) -> float:
    return _ratio(net_revenue(sel) - break_even_revenue(sel), net_revenue(sel))


def operating_leverage(sel) -> float:
    e = ebitda(sel)
    return NAN if np.isnan(e) or e <= 0 else contribution_margin(sel) / e


def operating_leverage_arc(sel) -> float:
    prior = sel["prior"]
    if prior is None or sel["pnl"] is None:
        return NAN
    nr, nr0 = net_revenue(sel), net_revenue(prior)
    e, e0 = ebitda(sel), ebitda(prior)
    if nr0 == 0 or np.isnan(e0) or e0 <= 0:
        return NAN
    dr = nr / nr0 - 1
    if abs(dr) < DOL_ARC_MIN_REVENUE_CHANGE:
        return NAN
    return (e / e0 - 1) / dr


# ---------------------------------------------------------------- plans
def net_revenue_budget(sel) -> float:
    return _net_revenue(sel, "budget")


def net_revenue_vs_budget(sel) -> float:
    return net_revenue(sel) - net_revenue_budget(sel)


def net_revenue_vs_budget_pct(sel) -> float:
    return _variance_pct(net_revenue(sel), net_revenue_budget(sel))


def ebitda_budget(sel) -> float:
    return _ebitda(sel, "budget")


def ebitda_vs_budget(sel) -> float:
    return ebitda(sel) - ebitda_budget(sel)


def ebitda_vs_budget_pct(sel) -> float:
    return _variance_pct(ebitda(sel), ebitda_budget(sel))


def contribution_vs_budget(sel) -> float:
    return contribution_margin(sel) - _contribution(sel, "budget")


def _forecast_months_actual(sel, fn_name: str) -> float:
    """Actual over the months that have a reference forecast only."""
    if sel["pnl"] is None:
        psm = sel["psm"]
        rows = psm[psm["fct_net_revenue"].notna()]
        if fn_name != "net_revenue":
            return NAN
        return float(rows["act_net_revenue"].sum())
    p = sel["pnl"]
    p = p[p["forecast"].notna()]
    sub = {"pnl": p, "psm": None, "prior": None}
    return {"net_revenue": _net_revenue, "ebitda": _ebitda}[fn_name](sub)


def _has_forecast(sel) -> bool:
    if sel["pnl"] is None:
        return bool(sel["psm"]["fct_net_revenue"].notna().any())
    return bool(sel["pnl"]["forecast"].notna().any())


def net_revenue_vs_forecast(sel) -> float:
    if not _has_forecast(sel):
        return NAN
    return _forecast_months_actual(sel, "net_revenue") - _net_revenue(sel, "forecast")


def net_revenue_vs_forecast_pct(sel) -> float:
    if not _has_forecast(sel):
        return NAN
    return _variance_pct(_forecast_months_actual(sel, "net_revenue"), _net_revenue(sel, "forecast"))


def ebitda_vs_forecast(sel) -> float:
    if not _has_forecast(sel) or sel["pnl"] is None:
        return NAN
    return _forecast_months_actual(sel, "ebitda") - _ebitda(sel, "forecast")


def ebitda_vs_forecast_pct(sel) -> float:
    if not _has_forecast(sel) or sel["pnl"] is None:
        return NAN
    return _variance_pct(_forecast_months_actual(sel, "ebitda"), _ebitda(sel, "forecast"))


# ---------------------------------------------------------------- price-volume-mix vs budget
def _pvm_budget(sel) -> dict[str, float]:
    psm = sel["psm"]
    if psm.empty:
        return {}
    key = "_pvm_budget"
    if key not in sel:
        sel[key] = pvm.decompose(pvm.by_product(psm, "act"), pvm.by_product(psm, "bud"))
    return sel[key]


def _pvm_component(name: str):
    def fn(sel) -> float:
        return _pvm_budget(sel).get(name, NAN)

    return fn


pvm_volume = _pvm_component("rev_volume")
pvm_mix = _pvm_component("rev_mix")
pvm_price = _pvm_component("rev_price")
pvm_new_lost = _pvm_component("rev_new_lost")
pvm_cost = _pvm_component("cm_cost")


def build_registry() -> KpiRegistry:
    reg = KpiRegistry()

    def add(
        key, name, fn, definition, formula, grain, unit, better, folder, filters="", behavior=""
    ):
        reg.register(
            KpiDefinition(
                key=key,
                name=name,
                definition=definition,
                formula=formula,
                grain=grain,
                unit=unit,
                higher_is_better=better,
                display_folder=folder,
                filters=filters,
                behavior=behavior,
                compute=fn,
            )
        )

    prof, plan, mix = "Profitability", "Budget and forecast", "Price-volume-mix"
    f_all = "Month or fiscal year, business unit (Corporate included), segment, product."
    f_bu = "Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated)."
    add("net_revenue", "Net Revenue", net_revenue,
        "Gross revenue plus discounts and rebates (signed ledger amounts).",
        "sum(4000) + sum(4100)", "invoice line", "CU", True, prof, f_all,
        "Corporate has none. Equals the product table at any grain (tested).")  # fmt: skip
    add("gross_profit", "Gross Profit", gross_profit,
        "Net revenue plus cost of goods sold (materials, direct labor, manufacturing overhead).",
        "Net Revenue + sum(5000, 5100, 5200)", "business unit x month", "CU", True, prof, f_bu)  # fmt: skip
    add("gross_margin", "Gross Margin", gross_margin,
        "Gross profit as a share of net revenue.",
        "Gross Profit / Net Revenue", "business unit x month", "ratio", True, prof, f_bu,
        "NaN when net revenue is 0 (Corporate).")  # fmt: skip
    add("contribution_margin", "Contribution Margin", contribution_margin,
        "Net revenue plus every variable cost (materials, direct labor, freight, commissions).",
        "Net Revenue + sum(5000, 5100, 6000, 6050)", "invoice line", "CU", True, prof, f_all)  # fmt: skip
    add("contribution_margin_ratio", "Contribution Margin Ratio", contribution_margin_ratio,
        "Contribution margin as a share of net revenue.",
        "Contribution Margin / Net Revenue", "invoice line", "ratio", True, prof, f_all)  # fmt: skip
    add("fixed_costs", "Fixed Costs", fixed_costs,
        "Fixed cash costs above EBITDA, signed (negative): manufacturing overhead and operating expenses. D&A excluded.",
        "sum(5200, 6100 to 6900)", "cost center x month", "CU", None, prof, f_bu,
        "EBITDA = Contribution Margin + Fixed Costs (tested).")  # fmt: skip
    add("ebitda", "EBITDA", ebitda,
        "Profit before depreciation and amortization: every account above the EBITDA line.",
        "sum(accounts with is_above_ebitda)", "cost center x month", "CU", True, prof, f_bu,
        "Company EBITDA = the five operating units + Corporate (negative); Corporate is not allocated.")  # fmt: skip
    add("ebitda_margin", "EBITDA Margin", ebitda_margin,
        "EBITDA as a share of net revenue.",
        "EBITDA / Net Revenue", "business unit x month", "ratio", True, prof, f_bu,
        "NaN for Corporate alone (no revenue); the company margin includes the Corporate costs.")  # fmt: skip
    add("ebit", "EBIT", ebit,
        "EBITDA plus depreciation and amortization: the sum of every ledger amount.",
        "sum(all accounts)", "cost center x month", "CU", True, prof, f_bu)  # fmt: skip
    add("break_even_revenue", "Break-Even Revenue", break_even_revenue,
        "Net revenue at which EBITDA is 0 with the selection's cost structure.",
        "-Fixed Costs / Contribution Margin Ratio", "business unit x month", "CU", False, prof, f_bu,
        "NaN when the contribution margin ratio is <= 0.")  # fmt: skip
    add("margin_of_safety", "Margin of Safety", margin_of_safety,
        "How far net revenue can fall before EBITDA reaches 0, as a share of net revenue.",
        "(Net Revenue - Break-Even Revenue) / Net Revenue", "business unit x month", "ratio", True, prof, f_bu)  # fmt: skip
    add("operating_leverage", "Operating Leverage", operating_leverage,
        "Degree of operating leverage at the point: contribution margin over EBITDA.",
        "Contribution Margin / EBITDA", "business unit x month", "ratio", None, prof, f_bu,
        "NaN when EBITDA <= 0. The headline value.")  # fmt: skip
    add("operating_leverage_arc", "Operating Leverage (year on year)", operating_leverage_arc,
        "Percentage change of EBITDA over percentage change of net revenue against the same period a year earlier.",
        "(EBITDA / EBITDA prior year - 1) / (Net Revenue / Net Revenue prior year - 1)",
        "business unit x month", "ratio", None, prof, f_bu + " Needs a month or year selection with a prior year (FY2024 and FY2025).",
        "NaN when |net revenue change| < 1% or prior EBITDA <= 0. Shown next to the point value, never instead of it.")  # fmt: skip
    add("net_revenue_vs_budget", "Net Revenue vs Budget", net_revenue_vs_budget,
        "Actual minus budget net revenue; positive is favorable.",
        "Net Revenue - Net Revenue budget", "product x segment x month", "CU", True, plan, f_all)  # fmt: skip
    add("net_revenue_vs_budget_pct", "Net Revenue vs Budget %", net_revenue_vs_budget_pct,
        "Net revenue variance as a share of the absolute budget.",
        "(actual - budget) / |budget|", "product x segment x month", "ratio", True, plan, f_all,
        "NaN when |budget| < 1 CU.")  # fmt: skip
    add("ebitda_vs_budget", "EBITDA vs Budget", ebitda_vs_budget,
        "Actual minus budget EBITDA; positive is favorable.",
        "EBITDA - EBITDA budget", "cost center x month", "CU", True, plan, f_bu)  # fmt: skip
    add("ebitda_vs_budget_pct", "EBITDA vs Budget %", ebitda_vs_budget_pct,
        "EBITDA variance as a share of the absolute budget (Corporate's budget is negative, so a smaller cost is positive).",
        "(actual - budget) / |budget|", "cost center x month", "ratio", True, plan, f_bu,
        "NaN when |budget| < 1 CU.")  # fmt: skip
    add("contribution_vs_budget", "Contribution Margin vs Budget", contribution_vs_budget,
        "Actual minus budget contribution margin; positive is favorable.",
        "Contribution Margin - Contribution Margin budget", "product x segment x month", "CU", True, plan, f_all)  # fmt: skip
    f_fc = (
        " Only months with a reference company forecast (April to December) count, on both sides."
    )
    add("net_revenue_vs_forecast", "Net Revenue vs Forecast", net_revenue_vs_forecast,
        "Actual minus the latest company forecast made before each month; positive is favorable.",
        "sum over months with a forecast (actual - forecast)", "product x segment x month", "CU", True, plan, f_all + f_fc,
        "NaN for January to March (no forecast yet); a year adds each month's own reference version.")  # fmt: skip
    add("net_revenue_vs_forecast_pct", "Net Revenue vs Forecast %", net_revenue_vs_forecast_pct,
        "Net revenue variance against the company forecast as a share of the absolute forecast.",
        "(actual - forecast) / |forecast|", "product x segment x month", "ratio", True, plan, f_all + f_fc)  # fmt: skip
    add("ebitda_vs_forecast", "EBITDA vs Forecast", ebitda_vs_forecast,
        "Actual minus the latest company forecast EBITDA made before each month.",
        "sum over months with a forecast (actual - forecast)", "cost center x month", "CU", True, plan, f_bu + f_fc)  # fmt: skip
    add("ebitda_vs_forecast_pct", "EBITDA vs Forecast %", ebitda_vs_forecast_pct,
        "EBITDA variance against the company forecast as a share of the absolute forecast.",
        "(actual - forecast) / |forecast|", "cost center x month", "ratio", True, plan, f_bu + f_fc)  # fmt: skip
    f_pvm = f_all + " Mix level: product (segments are summed inside a product first)."
    b_pvm = "Volume, mix, price and new/lost sum exactly to Net Revenue vs Budget (tested). Volume and mix are not additive across business units."
    add("pvm_volume", "PVM Volume Effect", pvm_volume,
        "Net revenue change from total continuing units at the budget average net price.",
        "(Q_A - Q_B) x avg_P_B", "product x month", "CU", True, mix, f_pvm, b_pvm)  # fmt: skip
    add("pvm_mix", "PVM Mix Effect", pvm_mix,
        "Net revenue change from the product mix of continuing units, at budget prices.",
        "sum_i Q_A,i x P_B,i - Q_A x avg_P_B", "product x month", "CU", True, mix, f_pvm, b_pvm)  # fmt: skip
    add("pvm_price", "PVM Price Effect", pvm_price,
        "Net revenue change from net price per unit of continuing products (includes segment mix inside a product).",
        "sum_i Q_A,i x (P_A,i - P_B,i)", "product x month", "CU", True, mix, f_pvm, b_pvm)  # fmt: skip
    add("pvm_new_lost", "PVM New/Lost Effect", pvm_new_lost,
        "Net revenue of products sold without a budget minus budget revenue of products not sold.",
        "R_A(only in A) - R_B(only in B)", "product x month", "CU", True, mix, f_pvm, b_pvm)  # fmt: skip
    add("pvm_cost", "PVM Cost Effect", pvm_cost,
        "Contribution margin change from variable cost per unit of continuing products against budget.",
        "-sum_i Q_A,i x (C_A,i - C_B,i)", "product x month", "CU", True, mix, f_pvm,
        "With volume, mix, price and new/lost on contribution margin it sums to Contribution Margin vs Budget (tested).")  # fmt: skip
    return reg


REGISTRY_KEYS = [k.key for k in build_registry()]


def compute_all(curated, **selection) -> dict[str, float]:
    sel = select(curated, **selection)
    return {k.key: k.compute(sel) for k in build_registry()}


def compute_monthly(curated, **selection) -> pd.DataFrame:
    months = sorted(curated["pnl_month"]["period_key"].unique())
    frame = pd.DataFrame({m: compute_all(curated, month=int(m), **selection) for m in months}).T
    frame.index.name = "period_key"
    return frame


def compute_yearly(curated, **selection) -> pd.DataFrame:
    years = sorted(curated["pnl_month"]["fiscal_year"].unique())
    frame = pd.DataFrame({y: compute_all(curated, year=int(y), **selection) for y in years}).T
    frame.index.name = "fiscal_year"
    return frame


def compute_by_unit(curated) -> pd.DataFrame:
    rows = []
    for unit in sorted(curated["pnl_month"]["business_unit_id"].unique()):
        frame = compute_yearly(curated, business_unit=int(unit))
        frame.insert(0, "business_unit_id", int(unit))
        rows.append(frame.reset_index())
    return pd.concat(rows, ignore_index=True)


CATALOG_INTRO = """Every KPI is a sum or a ratio of sums of signed ledger amounts over the curated rows
of the selection (`pnl_month`, `product_segment_month`), so a month, a business unit or a product is
always the sum of its parts. Definitions, the sign convention, the chart of accounts and worked
examples are in [kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_perf_kpis.py` (hand-computed fixtures from the worked examples) and
`tests/integration/test_perf_curated.py` (independent rebuild from the raw tables). The full
price-volume-mix table (actual vs budget and vs prior year, on net revenue and contribution margin)
is `pvm_component`."""


def render_catalog() -> str:
    return kpi_catalog_markdown(build_registry(), "SDL Performance: KPI catalog", CATALOG_INTRO)


__all__ = ["build_registry", "compute_all", "compute_by_unit", "compute_monthly", "select"]
