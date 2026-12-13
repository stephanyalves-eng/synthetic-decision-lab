"""SDL Inventory KPI registry: definitions and reference implementations.

Definitions are in docs/kpi_definitions.md and must not drift from this file. Every aggregate is a
sum or a ratio of sums over the curated rows of the selection (never an average of ratios). The
Python values are the reference that the DAX measures must reproduce.

Selection: one month (`month`, a period key such as 202403) or one year (`year`), optionally a
warehouse, category, supplier, service policy, ABC class, XYZ class or segment id (e.g. "AX").
Flow KPIs (demand, service, cost, turnover) sum the weeks of the selection. Stock KPIs (inventory
value, excess, slow-moving, exposure, active positions) are snapshots: they read the last week of
the selection. Order KPIs read the replenishment orders placed in the selection.
Synthetic data; a recommendation or a scenario is never a KPI of the facts.
"""

# ruff: noqa: E501  (the registry holds long definition strings)
from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry, safe_divide
from sdl.reporting_utils import kpi_catalog_markdown

NAN = float("nan")
FILTERS = {
    "warehouse": "warehouse_id",
    "category": "category_id",
    "supplier": "supplier_id",
    "policy": "policy_id",
    "abc": "abc_class",
    "xyz": "xyz_class",
    "segment": "segment_id",
}


def _ratio(n, d) -> float:
    return float(safe_divide(float(n), float(d)))


def prepare(curated: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    return curated


def select(curated: dict[str, pd.DataFrame], month=None, year=None, **flt) -> dict:
    """Rows of each curated fact that belong to the selection."""
    out = {}
    for key, table in (("pw", "position_week"), ("of", "order_fact")):
        df = curated[table]
        if month is not None:
            df = df[df["period_key"] == month]
        if year is not None:
            df = df[df["period_key"] // 100 == year]
        for name, col in FILTERS.items():
            if flt.get(name) is not None:
                df = df[df[col] == flt[name]]
        out[key] = df
    return out


def _last_week(s) -> pd.DataFrame:
    pw = s["pw"]
    return pw[pw["week_start"] == pw["week_start"].max()] if len(pw) else pw


# ---------------------------------------------------------------- KPI functions
def units_demanded(s) -> float:
    return float(s["pw"]["units_demanded"].sum())


def units_lost(s) -> float:
    return float(s["pw"]["units_lost"].sum())


def service_level(s) -> float:
    p = s["pw"]
    return _ratio(p["units_fulfilled"].sum(), p["units_demanded"].sum())


def stockout_frequency(s) -> float:
    p = s["pw"]
    return _ratio(p["stockout_week"].sum(), len(p))


def lost_margin(s) -> float:
    return float(s["pw"]["lost_margin"].sum())


def consumption_cost(s) -> float:
    return float(s["pw"]["consumption_cost"].sum())


def average_inventory_value(s) -> float:
    p = s["pw"]
    return _ratio(p["avg_inventory_value"].sum(), p["week_start"].nunique())


def inventory_turnover(s) -> float:
    p = s["pw"]
    return _ratio(52 * p["consumption_cost"].sum(), p["avg_inventory_value"].sum())


def days_of_inventory(s) -> float:
    p = s["pw"]
    return _ratio(7 * p["avg_inventory_value"].sum(), p["consumption_cost"].sum())


def inventory_value(s) -> float:
    return float(_last_week(s)["end_inventory_value"].sum())


def active_positions(s) -> float:
    return float(len(_last_week(s)))


def excess_inventory(s) -> float:
    return float(_last_week(s)["excess_value"].sum())


def slow_moving_inventory(s) -> float:
    return float(_last_week(s)["slow_moving_value"].sum())


def working_capital_exposure(s) -> float:
    return excess_inventory(s) + slow_moving_inventory(s)


def exposure_share(s) -> float:
    return _ratio(working_capital_exposure(s), inventory_value(s))


def carrying_cost(s) -> float:
    return float(s["pw"]["carrying_cost"].sum())


def orders_placed(s) -> float:
    return float(len(s["of"]))


def orders_received(s) -> float:
    return float(s["of"]["received_flag"].sum())


def ordering_cost(s) -> float:
    return float(s["of"]["order_cost"].sum())


def procurement_spend(s) -> float:
    return float(s["of"]["spend"].sum())


def purchase_price_variance(s) -> float:
    return float(s["of"]["price_variance"].sum())


def on_time_rate(s) -> float:
    o = s["of"]
    return _ratio(o["on_time_flag"].sum(), o["received_flag"].sum())


def in_full_rate(s) -> float:
    o = s["of"]
    return _ratio(o["in_full_flag"].sum(), o["received_flag"].sum())


def otif_rate(s) -> float:
    o = s["of"]
    return _ratio(o["otif_flag"].sum(), o["received_flag"].sum())


def average_lead_time(s) -> float:
    o = s["of"]
    return _ratio(o["lead_time_days"].sum(), o["received_flag"].sum())


def lead_time_std_dev(s) -> float:
    lt = s["of"]["lead_time_days"].dropna().to_numpy(dtype=float)
    return float(np.std(lt)) if len(lt) else NAN


def average_delay_vs_quote(s) -> float:
    o = s["of"]
    return _ratio(o["delay_days"].sum(), o["received_flag"].sum())


# ---------------------------------------------------------------- registry
def build_registry() -> KpiRegistry:
    reg = KpiRegistry()

    def add(key, name, fn, definition, formula, grain, unit, better, folder, filters, behavior=""):
        reg.register(
            KpiDefinition(
                key, name, definition, formula, grain, unit, better, folder, filters, behavior, fn
            )
        )

    f_p = "Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class."
    f_o = "Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class."
    f_s = f_p + " A snapshot: the last week of the selection."
    flow, stock, repl = "Inventory flow", "Inventory stock", "Replenishment"
    add(
        "units_demanded",
        "Units Demanded",
        units_demanded,
        "Units customers asked for, fulfilled or not.",
        "sum(units_demanded)",
        "position-week",
        "units",
        None,
        flow,
        f_p,
    )
    add(
        "units_lost",
        "Units Lost",
        units_lost,
        "Demand that could not be served from stock. Lost sales are not backordered.",
        "sum(units_demanded - units_fulfilled)",
        "position-week",
        "units",
        False,
        flow,
        f_p,
    )
    add(
        "service_level",
        "Service Level",
        service_level,
        "Fill rate: share of demanded units served from stock.",
        "sum(units_fulfilled) / sum(units_demanded)",
        "position-week",
        "ratio",
        True,
        flow,
        f_p,
        "A fill rate, not the probability of no stockout in a cycle.",
    )
    add(
        "stockout_frequency",
        "Stockout Frequency",
        stockout_frequency,
        "Share of position-weeks with at least one unit of demand lost.",
        "count(weeks with units_lost > 0) / count(position-weeks)",
        "position-week",
        "ratio",
        False,
        flow,
        f_p,
    )
    add(
        "lost_margin",
        "Lost Margin",
        lost_margin,
        "Margin on the units lost, at the selling price over the standard cost.",
        "sum(units_lost x (unit_price - unit_cost))",
        "position-week",
        "CU",
        False,
        flow,
        f_p,
        "An estimate of forgone margin; no demand is assumed to return later.",
    )
    add(
        "consumption_cost",
        "Consumption Cost",
        consumption_cost,
        "Standard cost of the units fulfilled (cost of goods consumed).",
        "sum(units_fulfilled x unit_cost)",
        "position-week",
        "CU",
        None,
        flow,
        f_p,
    )
    add(
        "average_inventory_value",
        "Average Inventory Value",
        average_inventory_value,
        "Mean over the weeks of the selection of the week's stock value, using each week's average daily on-hand at standard cost.",
        "sum(avg on-hand x unit_cost) / count(distinct weeks)",
        "week",
        "CU",
        None,
        flow,
        f_p,
    )
    add(
        "inventory_turnover",
        "Inventory Turnover",
        inventory_turnover,
        "Annualised consumption cost over the average inventory value.",
        "52 x sum(consumption cost) / sum(avg on-hand x unit_cost over position-weeks)",
        "position-week",
        "turns per year",
        True,
        flow,
        f_p,
        "Equals 364 / Days of Inventory.",
    )
    add(
        "days_of_inventory",
        "Days of Inventory",
        days_of_inventory,
        "Days of consumption the average inventory covers.",
        "7 x sum(avg on-hand x unit_cost) / sum(consumption cost)",
        "position-week",
        "days",
        False,
        flow,
        f_p,
    )
    add(
        "inventory_value",
        "Inventory Value",
        inventory_value,
        "Stock on hand at the end of the last week of the selection, at standard cost.",
        "sum(on_hand_end x unit_cost) in the last week",
        "position",
        "CU",
        None,
        stock,
        f_s,
    )
    add(
        "active_positions",
        "Active Positions",
        active_positions,
        "Positions (SKU at warehouse) stocked in the last week of the selection.",
        "count(position-weeks in the last week)",
        "position",
        "positions",
        None,
        stock,
        f_s,
    )
    add(
        "excess_inventory",
        "Excess Inventory",
        excess_inventory,
        "Stock above the larger of 26 weeks of trailing demand and the MOQ, at standard cost.",
        "sum(max(0, on_hand_end - max(26 x avg demand 13w, MOQ)) x unit_cost) in the last week",
        "position",
        "CU",
        False,
        stock,
        f_s,
        "Excess is judged against recent demand; a collapsing demand turns its stock into excess.",
    )
    add(
        "slow_moving_inventory",
        "Slow-Moving Inventory",
        slow_moving_inventory,
        "Stock of positions whose annualised 26-week turnover is below 1, not already counted as excess.",
        "sum(on_hand_end x unit_cost - excess value) where 26-week units fulfilled x 2 < on_hand_end",
        "position",
        "CU",
        False,
        stock,
        f_s,
    )
    add(
        "working_capital_exposure",
        "Working Capital Exposure",
        working_capital_exposure,
        "Capital tied up in stock that recent demand does not need: excess plus slow-moving.",
        "Excess Inventory + Slow-Moving Inventory",
        "position",
        "CU",
        False,
        stock,
        f_s,
        "Exposure, not a loss: part of it may still sell.",
    )
    add(
        "exposure_share",
        "Exposure Share",
        exposure_share,
        "Working capital exposure as a share of inventory value.",
        "Working Capital Exposure / Inventory Value",
        "position",
        "ratio",
        False,
        stock,
        f_s,
    )
    add(
        "carrying_cost",
        "Carrying Cost",
        carrying_cost,
        "Cost of holding the average stock: cost of capital plus the category's storage and obsolescence rate.",
        "sum(avg on-hand x unit_cost x (holding_rate + capital_rate) / 52)",
        "position-week",
        "CU",
        False,
        flow,
        f_p,
        "A policy rate on standard cost, not a ledger figure.",
    )
    add(
        "orders_placed",
        "Orders Placed",
        orders_placed,
        "Replenishment orders placed in the selection (received, open or cancelled).",
        "count(orders)",
        "order",
        "orders",
        None,
        repl,
        f_o,
    )
    add(
        "orders_received",
        "Orders Received",
        orders_received,
        "Orders placed in the selection that have been received.",
        "count(orders where status = received)",
        "order",
        "orders",
        None,
        repl,
        f_o,
    )
    add(
        "ordering_cost",
        "Ordering Cost",
        ordering_cost,
        "Fixed cost of placing the orders, by supplier.",
        "sum(supplier order cost per order)",
        "order",
        "CU",
        False,
        repl,
        f_o,
    )
    add(
        "procurement_spend",
        "Procurement Spend",
        procurement_spend,
        "Value of the quantities received at the price paid.",
        "sum(qty_received x unit_cost_paid)",
        "order",
        "CU",
        None,
        repl,
        f_o,
    )
    add(
        "purchase_price_variance",
        "Purchase Price Variance",
        purchase_price_variance,
        "Price paid against standard cost on the quantities received (positive = paid more).",
        "sum(qty_received x (unit_cost_paid - unit_cost))",
        "order",
        "CU",
        False,
        repl,
        f_o,
    )
    add(
        "on_time_rate",
        "On-Time Rate",
        on_time_rate,
        "Share of received orders that arrived on or before the supplier's promised date.",
        "count(received on time) / count(received)",
        "order",
        "ratio",
        True,
        repl,
        f_o,
    )
    add(
        "in_full_rate",
        "In-Full Rate",
        in_full_rate,
        "Share of received orders delivered in the ordered quantity.",
        "count(qty_received >= qty_ordered) / count(received)",
        "order",
        "ratio",
        True,
        repl,
        f_o,
    )
    add(
        "otif_rate",
        "OTIF Rate",
        otif_rate,
        "Share of received orders both on time and in full.",
        "count(on time and in full) / count(received)",
        "order",
        "ratio",
        True,
        repl,
        f_o,
    )
    add(
        "average_lead_time",
        "Average Lead Time",
        average_lead_time,
        "Mean days from order to receipt, received orders.",
        "sum(receipt_date - order_date) / count(received)",
        "order",
        "days",
        False,
        repl,
        f_o,
    )
    add(
        "lead_time_std_dev",
        "Lead Time Std Dev",
        lead_time_std_dev,
        "Population standard deviation of order-to-receipt days (the variability the safety stock must cover).",
        "stdev.p(receipt_date - order_date)",
        "order",
        "days",
        False,
        repl,
        f_o,
    )
    add(
        "average_delay_vs_quote",
        "Average Delay vs Quote",
        average_delay_vs_quote,
        "Mean days received after the promised date (negative = early); negative means earlier than promised.",
        "sum(receipt_date - promised_date) / count(received)",
        "order",
        "days",
        False,
        repl,
        f_o,
    )
    return reg


REGISTRY_KEYS = [k.key for k in build_registry()]


def compute_all(curated, **selection) -> dict[str, float]:
    sel = select(curated, **selection)
    return {k.key: k.compute(sel) for k in build_registry()}


def compute_monthly(curated, **selection) -> pd.DataFrame:
    months = sorted(curated["position_week"]["period_key"].unique())
    frame = pd.DataFrame({m: compute_all(curated, month=int(m), **selection) for m in months}).T
    frame.index.name = "period_key"
    return frame


def compute_yearly(curated, **selection) -> pd.DataFrame:
    years = sorted((curated["position_week"]["period_key"] // 100).unique())
    frame = pd.DataFrame({y: compute_all(curated, year=int(y), **selection) for y in years}).T
    frame.index.name = "year"
    return frame


def compute_by(curated, dim: str) -> pd.DataFrame:
    """KPIs for every member of one dimension over the whole history (reference for DAX parity)."""
    col = FILTERS[dim]
    members = sorted(curated["position_week"][col].unique())
    rows = [{col: m, **compute_all(curated, **{dim: m})} for m in members]
    return pd.DataFrame(rows)


CATALOG_INTRO = """Every KPI is a sum or a ratio of sums over the curated rows of the selection
(`position_week` and `order_fact`), so a month, a warehouse or a segment is always the sum of its
parts. Stock KPIs are snapshots at the last week of the selection; flow KPIs add the weeks.
Definitions, thresholds and the forecast and safety-stock formulas are in
[kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_inv_kpis.py` (hand-computed fixtures) and `tests/integration/test_inv_curated.py`
(independent pandas rebuild of the curated layer from the raw tables). Service level is a fill
rate; excess and exposure are measured against recent demand; none of these is a real-world result."""


def render_catalog() -> str:
    return kpi_catalog_markdown(build_registry(), "SDL Inventory: KPI catalog", CATALOG_INTRO)


__all__ = [
    "build_registry",
    "compute_all",
    "compute_by",
    "compute_monthly",
    "compute_yearly",
    "select",
]
