"""SDL Control KPI registry: definitions and reference implementations.

Definitions are in docs/kpi_definitions.md and must not drift from this file. Every aggregate is a
ratio of sums over the curated rows of the selection (never an average of ratios), except the
documented order-level KPIs (which group lines into orders first) and lead time variability.
The Python values are the reference that the DAX measures must reproduce.

Selection: a calendar month ('YYYY-MM'), optionally one supplier, one warehouse or one category.
Inbound KPIs are attributed to the promised date, outbound KPIs to the requested date, inventory
KPIs to the snapshot date. Shipment KPIs have no category and are NaN when a category is selected.
Synthetic data only; results are not outcomes from a real supply chain.
"""

# ruff: noqa: E501  (the registry holds long definition strings)
from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry, safe_divide
from sdl.reporting_utils import kpi_catalog_markdown

NAN = float("nan")
LEAD_TIME_MIN_LINES = 10  # config.yaml kpi.lead_time_min_orders (checked by a test)
TRAILING_DAYS = 28  # four snapshot weeks (config.yaml kpi.dos_trailing_days, checked by a test)


def _ratio(n, d) -> float:
    return float(safe_divide(float(n), float(d)))


def _filter(df: pd.DataFrame, month, supplier, warehouse, category, month_col="year_month"):
    if month is not None:
        df = df[df[month_col] == month]
    if supplier is not None:
        df = df[df["supplier_id"] == supplier]
    if warehouse is not None:
        df = df[df["warehouse_id"] == warehouse]
    if category is not None and "category" in df:
        df = df[df["category"] == category]
    return df


def select(
    curated: dict[str, pd.DataFrame],
    month: str | None = None,
    supplier: int | None = None,
    warehouse: int | None = None,
    category: str | None = None,
    min_lead_lines: int = LEAD_TIME_MIN_LINES,
) -> dict:
    """Rows of each curated table that belong to the selection."""
    po = curated["po_line_fact"]
    po = po[po["in_scope"]]
    ship = curated["shipment_fact"]
    ship = ship[ship["is_arrived"]]
    fc = curated.get("demand_forecast")
    if fc is not None:
        fc = fc[fc["is_selected"] & (fc["horizon_weeks"] == 1)]
        fc = _filter(fc, month, supplier, warehouse, category)
    rk = curated.get("stockout_risk")
    if rk is not None:
        rk = _filter(rk, month, supplier, warehouse, category)
    return {
        "forecast": fc,
        "risk": rk,
        "po": _filter(po, month, supplier, warehouse, category),
        "ship": None if category is not None else _filter(ship, month, supplier, warehouse, None),
        "sales": _filter(curated["sales_line_fact"], month, supplier, warehouse, category),
        "inv": _filter(curated["sku_dc_week"], month, supplier, warehouse, category),
        "min_lead_lines": min_lead_lines,
    }


# ------------------------------------------------------------------------------ inbound
def otif_line(sel) -> float:
    po = sel["po"]
    return _ratio(po["is_otif"].sum(), len(po))


def otif_order(sel) -> float:
    po = sel["po"]
    if po.empty:
        return NAN
    g = po.groupby("po_id")[["is_on_time", "is_in_full"]].all()
    return _ratio((g["is_on_time"] & g["is_in_full"]).sum(), len(g))


def on_time_rate(sel) -> float:
    return _ratio(sel["po"]["is_on_time"].sum(), len(sel["po"]))


def in_full_rate(sel) -> float:
    return _ratio(sel["po"]["is_in_full"].sum(), len(sel["po"]))


def supplier_fill_qty(sel) -> float:
    po = sel["po"]
    return _ratio(po["qty_within_order"].sum(), po["ordered_qty"].sum())


def _received(sel) -> pd.DataFrame:
    po = sel["po"]
    return po[po["is_received"]]


def lead_time_days(sel) -> float:
    r = _received(sel)
    return _ratio(r["lead_time_days"].sum(), len(r))


def lead_time_p90_days(sel) -> float:
    r = _received(sel)
    return float(np.percentile(r["lead_time_days"], 90)) if len(r) else NAN


def lead_time_cv(sel) -> float:
    """Line-weighted mean of supplier coefficients of variation (sample std / mean)."""
    r = _received(sel)
    if r.empty:
        return NAN
    g = r.groupby("supplier_id")["lead_time_days"].agg(["count", "mean", "std"])
    g = g[(g["count"] >= sel["min_lead_lines"]) & (g["mean"] > 0)]
    if g.empty:
        return NAN
    return float(((g["std"] / g["mean"]) * g["count"]).sum() / g["count"].sum())


def delayed_shipment_rate(sel) -> float:
    s = sel["ship"]
    return NAN if s is None else _ratio(s["is_delayed"].sum(), len(s))


def exception_rate(sel) -> float:
    s = sel["ship"]
    return NAN if s is None else _ratio(s["has_exception"].sum(), len(s))


# ------------------------------------------------------------------------------ outbound
def fill_rate_unit(sel) -> float:
    s = sel["sales"]
    return _ratio(s["filled_qty"].sum(), s["ordered_qty"].sum())


def fill_rate_line(sel) -> float:
    s = sel["sales"]
    return _ratio(s["is_line_filled"].sum(), len(s))


def perfect_order_rate(sel) -> float:
    s = sel["sales"]
    if s.empty:
        return NAN
    g = s.groupby("sales_order_id")["is_line_filled"].all()
    return _ratio(g.sum(), len(g))


def backorder_rate(sel) -> float:
    s = sel["sales"]
    return _ratio(s["backordered_qty"].sum(), s["ordered_qty"].sum())


def cancelled_rate(sel) -> float:
    s = sel["sales"]
    return _ratio(s["cancelled_qty"].sum(), s["ordered_qty"].sum())


# ------------------------------------------------------------------------------ inventory
def days_of_supply(sel) -> float:
    v = sel["inv"]
    v = v[v["has_full_trailing"] & (v["demand_28d"] > 0)]
    return _ratio(v["on_hand_qty"].sum(), (v["demand_28d"] / TRAILING_DAYS).sum())


def inventory_turnover(sel) -> float:
    v = sel["inv"]
    return _ratio(v["cogs_value"].sum() * 365.0, 7.0 * v["on_hand_value"].sum())


def stockout_rate(sel) -> float:
    v = sel["inv"]
    return _ratio(v["stockout_days"].sum(), 7.0 * v["is_live"].sum())


# ------------------------------------------------------------------------------ analytical (M4)
def forecast_accuracy(sel) -> float:
    f = sel.get("forecast")
    if f is None or f.empty:
        return NAN
    return 1.0 - _ratio((f["forecast_qty"] - f["actual_qty"]).abs().sum(), f["actual_qty"].sum())


def forecast_bias(sel) -> float:
    f = sel.get("forecast")
    if f is None or f.empty:
        return NAN
    return _ratio((f["forecast_qty"] - f["actual_qty"]).sum(), f["actual_qty"].sum())


def stockout_risk(sel) -> float:
    r = sel.get("risk")
    if r is None or r.empty:
        return NAN
    return _ratio(r["risk"].sum(), len(r))


# ------------------------------------------------------------------------------ registry
def build_registry() -> KpiRegistry:
    reg = KpiRegistry()
    K = KpiDefinition

    def add(
        key, name, fn, definition, formula, grain, unit, better, folder, filters="", behavior=""
    ):
        reg.register(
            K(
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

    inb, outb, inv = "Inbound", "Outbound", "Inventory"
    f_in = "Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only."
    f_out = "Month, supplier (of the SKU), warehouse, category. Attributed to the requested date."
    f_inv = "Month, supplier (of the SKU), warehouse, category. Weekly snapshots whose Sunday falls in the month."
    add(
        "otif_line",
        "OTIF (line)",
        otif_line,
        "Share of PO lines received on time and in full.",
        "lines on time and in full / lines",
        "PO line",
        "ratio",
        True,
        inb,
        f_in,
        "Headline OTIF. Unreceived lines past their promised date count as failed. Never above On-Time or In-Full (a line needs both).",
    )
    add(
        "otif_order",
        "OTIF (order)",
        otif_order,
        "Share of POs where every line is on time and in full.",
        "POs with all lines on time and in full / POs",
        "PO",
        "ratio",
        True,
        inb,
        f_in,
        "Usually below the line value because multi-line orders fail more easily, but not guaranteed. With a category filter an order is judged on its selected lines only.",
    )
    add(
        "on_time_rate",
        "On-Time Delivery",
        on_time_rate,
        "Share of PO lines received on or before the promised date plus the tolerance.",
        "lines with received date <= promised date + tolerance / lines",
        "PO line",
        "ratio",
        True,
        inb,
        f_in,
        "Early receipts count as on time. An unreceived line is not on time.",
    )
    add(
        "in_full_rate",
        "In-Full Delivery",
        in_full_rate,
        "Share of PO lines whose received quantity covers the ordered quantity.",
        "lines with received qty >= ordered qty x (1 - tolerance) / lines",
        "PO line",
        "ratio",
        True,
        inb,
        f_in,
        "Over-delivery counts as in full. Received quantity is net of shortage and damage.",
    )
    add(
        "supplier_fill_qty",
        "Supplier Quantity Fill",
        supplier_fill_qty,
        "Quantity received (capped at the ordered quantity) over quantity ordered.",
        "sum(min(received, ordered)) / sum(ordered)",
        "PO line",
        "ratio",
        True,
        inb,
        f_in,
        "Unit companion of In-Full; a short line costs a little here and a whole line there, so the two can differ either way.",
    )
    add(
        "lead_time_days",
        "Supplier Lead Time",
        lead_time_days,
        "Mean days from PO date to received date over received lines.",
        "sum(received date - PO date) / received lines",
        "PO line",
        "days",
        False,
        inb,
        f_in,
        "Lines never received have no lead time. Attributed by promised month, so a late line is not in the month it arrived.",
    )
    add(
        "lead_time_p90_days",
        "Supplier Lead Time (P90)",
        lead_time_p90_days,
        "90th percentile of the lead time over received lines.",
        "P90 of (received date - PO date)",
        "PO line",
        "days",
        False,
        inb,
        f_in,
        "A percentile, not a ratio of sums: it is computed on the selected lines.",
    )
    add(
        "lead_time_cv",
        "Lead Time Variability",
        lead_time_cv,
        "Coefficient of variation of the lead time per supplier, averaged over suppliers weighted by received lines.",
        "sum(n_s x std_s / mean_s) / sum(n_s), suppliers with at least 10 received lines",
        "Supplier",
        "coefficient",
        False,
        inb,
        f_in,
        "Sample standard deviation. Suppliers below the minimum line count are left out; NaN if none qualifies.",
    )
    add(
        "delayed_shipment_rate",
        "Delayed Shipment Rate",
        delayed_shipment_rate,
        "Share of arrived shipments that arrived more than 1 day after the planned arrival.",
        "shipments with arrival - planned arrival > 1 / arrived shipments",
        "Shipment",
        "ratio",
        False,
        inb,
        "Month (of arrival), supplier, warehouse. NaN when a category is selected.",
        "Transit delay only; supplier-side departure delay is a separate column.",
    )
    add(
        "exception_rate",
        "Logistics Exception Rate",
        exception_rate,
        "Share of arrived shipments with at least one exception event (delay, customs hold, damage, reroute).",
        "arrived shipments with an exception / arrived shipments",
        "Shipment",
        "ratio",
        False,
        inb,
        "Month (of arrival), supplier, warehouse. NaN when a category is selected.",
        "Counted per shipment, not per event.",
    )
    add(
        "fill_rate_unit",
        "Fill Rate",
        fill_rate_unit,
        "Quantity filled from stock on the order date over quantity ordered.",
        "sum(filled first pass) / sum(ordered)",
        "Sales order line",
        "ratio",
        True,
        outb,
        f_out,
        "Headline fill rate. Fill + backorder + cancelled rates = 1.",
    )
    add(
        "fill_rate_line",
        "Fill Rate (line)",
        fill_rate_line,
        "Share of order lines filled completely on the order date.",
        "lines with filled = ordered / lines",
        "Sales order line",
        "ratio",
        True,
        outb,
        f_out,
        "Counts a partly filled line as not filled, so it is usually below the unit fill rate, but not guaranteed.",
    )
    add(
        "perfect_order_rate",
        "Perfect Order Rate",
        perfect_order_rate,
        "Share of sales orders where every line was filled completely on the order date.",
        "orders with all lines filled / orders",
        "Sales order",
        "ratio",
        True,
        outb,
        f_out,
        "Depends on how many lines an order has; not ordered against the line value.",
    )
    add(
        "backorder_rate",
        "Backorder Rate",
        backorder_rate,
        "First-pass shortfall that the customer kept waiting for, over quantity ordered.",
        "sum(backordered) / sum(ordered)",
        "Sales order line",
        "ratio",
        False,
        outb,
        f_out,
        "Includes backorders cleared later and those still open at the window end.",
    )
    add(
        "cancelled_rate",
        "Cancelled (Lost) Rate",
        cancelled_rate,
        "Shortfall abandoned after the patience limit, over quantity ordered.",
        "sum(cancelled) / sum(ordered)",
        "Sales order line",
        "ratio",
        False,
        outb,
        f_out,
        "A lost sale in the synthetic world.",
    )
    add(
        "days_of_supply",
        "Days of Supply",
        days_of_supply,
        "On-hand units over the trailing 28-day average daily demand.",
        "sum(on hand) / sum(demand last 4 weeks / 28)",
        "SKU x week",
        "days",
        None,
        inv,
        f_inv,
        "Only weeks with 4 weeks of history and positive demand; the first 3 weeks have none. Observed demand, never a forecast.",
    )
    add(
        "inventory_turnover",
        "Inventory Turnover",
        inventory_turnover,
        "Annualized cost of goods sold over inventory value.",
        "sum(COGS) x 365 / (7 x sum(weekly on-hand value))",
        "SKU x week",
        "turns per year",
        True,
        inv,
        f_inv,
        "COGS = first-pass fills and cleared backorders at unit cost. Constant unit cost per SKU.",
    )
    add(
        "stockout_rate",
        "Stockout Rate",
        stockout_rate,
        "Share of SKU-days with unmet demand.",
        "sum(stockout days) / (7 x live SKU-weeks)",
        "SKU x week",
        "ratio",
        False,
        inv,
        f_inv,
        "A fact. The Stockout Risk estimate (a probability from a model) is an analytical output of M4.",
    )
    f_ml = "Month, supplier (of the SKU), warehouse, category. Needs the analytical tables demand_forecast and stockout_risk; NaN when they are absent or the month has no rows."
    add(
        "forecast_accuracy",
        "Forecast Accuracy",
        forecast_accuracy,
        "One minus the weighted absolute percentage error of the one-week-ahead demand forecast.",
        "1 - sum(|forecast - actual|) / sum(actual)",
        "SKU x DC x target week",
        "ratio",
        True,
        inv,
        f_ml,
        "analytical_estimate. Selected model (chosen on validation), test weeks only (the last 12). Month = target week.",
    )
    add(
        "forecast_bias",
        "Forecast Bias",
        forecast_bias,
        "Signed relative error of the one-week-ahead forecast; positive means over-forecasting.",
        "sum(forecast - actual) / sum(actual)",
        "SKU x DC x target week",
        "ratio",
        None,
        inv,
        f_ml,
        "analytical_estimate. Same rows as Forecast Accuracy. Neither higher nor lower is better; zero is the target.",
    )
    add(
        "stockout_risk",
        "Stockout Risk",
        stockout_risk,
        "Average modelled probability that a live SKU at a DC has a stockout day in the next 14 days.",
        "sum(calibrated risk) / count(live SKU x DC x origin week)",
        "SKU x DC x origin week",
        "probability",
        False,
        inv,
        f_ml,
        "analytical_estimate: a model score calibrated on earlier weeks, not a validated risk probability. Month = origin week (Sunday). Uses only information known at the origin.",
    )
    return reg


REGISTRY_KEYS = [k.key for k in build_registry()]


def compute_all(curated, **selection) -> dict[str, float]:
    sel = select(curated, **selection)
    return {k.key: k.compute(sel) for k in build_registry()}


def months_of(curated) -> list[str]:
    po = curated["po_line_fact"]
    ms = set(po.loc[po["in_scope"], "year_month"])
    ms |= set(curated["sales_line_fact"]["year_month"]) | set(curated["sku_dc_week"]["year_month"])
    return sorted(ms)


def compute_monthly(curated, **selection) -> pd.DataFrame:
    return pd.DataFrame(
        {m: compute_all(curated, month=m, **selection) for m in months_of(curated)}
    ).T


def compute_by(curated, dim: str = "warehouse") -> pd.DataFrame:
    key = {"warehouse": "warehouse_id", "supplier": "supplier_id", "category": "category"}[dim]
    values = sorted(curated["sku_dc_week"][key].unique())
    rows = []
    for v in values:
        frame = compute_monthly(curated, **{dim: v})
        frame.insert(0, dim, v)
        frame.index.name = "year_month"
        rows.append(frame.reset_index())
    return pd.concat(rows, ignore_index=True)


CATALOG_INTRO = """Every KPI is a ratio of sums over the curated rows of the selection, so a month, a
warehouse or a supplier is always the sum of its parts. Definitions, grains and worked examples are
in [kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_control_kpis.py` (hand-computed fixtures). Forecast Accuracy, Forecast Bias and
Stockout Risk are analytical estimates (M4): they need the tables `demand_forecast` and
`stockout_risk` and are NaN when those are absent."""


def render_catalog() -> str:
    return kpi_catalog_markdown(build_registry(), "SDL Control: KPI catalog", CATALOG_INTRO)


__all__ = ["build_registry", "compute_all", "compute_by", "compute_monthly", "select"]
