"""SDL Liquidity KPI registry: definitions and reference implementations.

Every aggregate is a sum or a ratio of sums over the curated rows of the selection (never an average
of ratios). The Python values are the reference that the DAX measures must reproduce.

Selection: one month (`month`, a period key such as 202403) or one year (`year`), optionally a
customer `segment` or `region` (receivables) or a supplier `category` (payables). Cash KPIs read the
consolidated `cash_week` and ignore customer and supplier filters. Flow KPIs add the weeks of the
selection; balance KPIs (closing cash, receivables, payables, drawn revolver) are snapshots at the
last week of the selection, opening cash at its first. DSO and DPO use the average balance of the
selection's weeks over the amount invoiced in them. The forecast KPIs read `cash_forecast`.
Synthetic data; a forecast is an analytical estimate and a stress test a simulation.
"""

# ruff: noqa: E501  (the registry holds long definition strings)
from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry, safe_divide
from sdl.reporting_utils import kpi_catalog_markdown

NAN = float("nan")
AR_OVERDUE = ("ar_1_30", "ar_31_60", "ar_61_90", "ar_90p")
FILTERS = {"segment": "segment", "region": "region", "category": "category"}


def _ratio(n, d) -> float:
    return float(safe_divide(float(n), float(d)))


def select(curated: dict[str, pd.DataFrame], month=None, year=None, **flt) -> dict:
    """Rows of each curated fact that belong to the selection."""
    out = {}
    cu, su = curated["customer_week"], curated["supplier_week"]
    cu = cu.merge(curated["dim_customer"][["customer_id", "segment", "region"]], on="customer_id")
    su = su.merge(curated["dim_supplier"][["supplier_id", "category"]], on="supplier_id")
    for key, df in (("cw", curated["cash_week"]), ("cu", cu), ("su", su)):
        if month is not None:
            df = df[df["period_key"] == month]
        if year is not None:
            df = df[df["period_key"] // 100 == year]
        if key == "cu":
            for name in ("segment", "region"):
                if flt.get(name) is not None:
                    df = df[df[name] == flt[name]]
        if key == "su" and flt.get("category") is not None:
            df = df[df["category"] == flt["category"]]
        out[key] = df
    out["fc"] = curated.get("cash_forecast")
    out["policy"] = curated.get("dim_treasury_policy")
    return out


def _first(df: pd.DataFrame, col: str) -> float:
    return float(df.loc[df["week_start"] == df["week_start"].min(), col].sum()) if len(df) else NAN


def _last(df: pd.DataFrame, col: str) -> float:
    return float(df.loc[df["week_start"] == df["week_start"].max(), col].sum()) if len(df) else NAN


def _n_weeks(df: pd.DataFrame) -> int:
    return int(df["week_start"].nunique())


# ---------------------------------------------------------------- cash KPIs
def opening_cash(s) -> float:
    return _first(s["cw"], "opening_cash")


def closing_cash(s) -> float:
    return _last(s["cw"], "closing_cash")


def net_cash_flow(s) -> float:
    return float(s["cw"]["net_cash_flow"].sum())


def total_receipts(s) -> float:
    return float(s["cw"]["receipts"].sum())


def total_disbursements(s) -> float:
    return float(s["cw"]["total_disbursements"].sum())


def revolver_drawn(s) -> float:
    return _last(s["cw"], "revolver_drawn_end")


def lowest_daily_cash(s) -> float:
    return float(s["cw"]["min_daily_cash"].min()) if len(s["cw"]) else NAN


def weeks_of_cash_cover(s) -> float:
    cw = s["cw"]
    return _ratio(_last(cw, "closing_cash"), cw["total_disbursements"].sum() / max(_n_weeks(cw), 1))


# ---------------------------------------------------------------- receivables and payables
def invoiced(s) -> float:
    return float(s["cu"]["invoiced"].sum())


def collected(s) -> float:
    return float(s["cu"]["collected"].sum())


def receivables_balance(s) -> float:
    return _last(s["cu"], "ar_end")


def overdue_receivables(s) -> float:
    cu = s["cu"]
    return float(sum(_last(cu, c) for c in AR_OVERDUE)) if len(cu) else NAN


def overdue_share(s) -> float:
    return _ratio(overdue_receivables(s), receivables_balance(s))


def dso(s) -> float:
    cu = s["cu"]
    return _ratio(7.0 * cu["ar_end"].sum(), cu["invoiced"].sum())


def average_days_late(s) -> float:
    cu = s["cu"]
    return _ratio(cu["delay_amount_days"].sum(), cu["collected"].sum())


def purchases(s) -> float:
    return float(s["su"]["purchases"].sum())


def supplier_paid(s) -> float:
    return float(s["su"]["paid"].sum())


def payables_balance(s) -> float:
    return _last(s["su"], "ap_end")


def dpo(s) -> float:
    su = s["su"]
    return _ratio(7.0 * su["ap_end"].sum(), su["purchases"].sum())


def average_days_paid_vs_due(s) -> float:
    su = s["su"]
    return _ratio(su["delay_amount_days"].sum(), su["paid"].sum())


def cash_conversion_cycle(s) -> float:
    return dso(s) - dpo(s)


# ---------------------------------------------------------------- forecast KPIs (ledger model by default)
def _fc(s, method="ledger_model", backtest=True) -> pd.DataFrame:
    fc = s["fc"]
    if fc is None:
        return pd.DataFrame()
    fc = fc[fc["method"] == method]
    return fc[fc["is_backtest"] == 1] if backtest else fc[fc["is_backtest"] == 0]


def forecast_error(s) -> float:
    """Absolute error of the weekly net cash flow over the actual gross flows (receipts + disbursements)."""
    f = _fc(s)
    gross = (f["actual_receipts"] + f["actual_disbursements"]).sum()
    return _ratio((f["net_cash_flow"] - f["actual_net_cash_flow"]).abs().sum(), gross)


def forecast_bias(s) -> float:
    """Mean error of the forecast closing cash (positive = the forecast was too optimistic)."""
    f = _fc(s)
    return float((f["forecast_closing_cash"] - f["actual_closing_cash"]).mean()) if len(f) else NAN


def minimum_forecast_cash(s) -> float:
    """Lowest weekly closing cash of the latest 13-week forecast, before any revolver draw."""
    f = _fc(s, backtest=False)
    return float(f["forecast_closing_cash"].min()) if len(f) else NAN


def funding_gap(s) -> float:
    m = minimum_forecast_cash(s)
    return NAN if np.isnan(m) else max(0.0, float(s["policy"]["min_cash"].iloc[0]) - m)


def build_registry() -> KpiRegistry:
    reg = KpiRegistry()

    def add(key, name, fn, definition, formula, grain, unit, hib, folder, filters, behavior=""):
        reg.register(
            KpiDefinition(
                key, name, definition, formula, grain, unit, hib,
                display_folder=folder, filters=filters, behavior=behavior, compute=fn,
            )
        )  # fmt: skip

    cash, rcv, pyb, fct = "Cash", "Receivables", "Payables", "Forecast"
    f_c = "Month and year; customer, supplier and bank-account filters do not apply (consolidated cash)."
    f_r = "Month and year; customer segment and region."
    f_p = "Month and year; supplier category."
    add("opening_cash", "Opening Cash Balance", opening_cash,
        "Cash in all bank accounts at the start of the first week of the selection.",
        "sum(account opening balances) on the first day of the first week", "week", "CU", None, cash, f_c,
        "The first week of the history opens at the sum of the accounts' opening balances.")  # fmt: skip
    add("closing_cash", "Closing Cash Balance", closing_cash,
        "Cash in all bank accounts at the end of the last week of the selection.",
        "sum(account closing balances) on the last day of the last week", "week", "CU", True, cash, f_c,
        "Opening + net cash flow + net revolver draw = closing, week by week and for any selection of consecutive weeks.")  # fmt: skip
    add("net_cash_flow", "Net Cash Flow", net_cash_flow,
        "Receipts minus disbursements of the selection, before revolver draws and repayments.",
        "sum(receipts) - sum(supplier payments + payroll + operating expenses + capex + debt service)",
        "week", "CU", True, cash, f_c, "Internal transfers between accounts are not cash flow.")  # fmt: skip
    add("total_receipts", "Cash Receipts", total_receipts,
        "Cash collected from customers.", "sum(receipts)", "week", "CU", True, cash, f_c)  # fmt: skip
    add("total_disbursements", "Cash Disbursements", total_disbursements,
        "Cash paid to suppliers, staff, for operating costs, capex and debt service (principal and interest).",
        "sum(supplier payments + payroll + operating expenses + capex + principal + interest)",
        "week", "CU", False, cash, f_c)  # fmt: skip
    add("revolver_drawn", "Revolver Drawn", revolver_drawn,
        "Drawn balance of the revolving credit facility at the end of the selection.",
        "cumulative draws - repayments at the last week", "week", "CU", False, cash, f_c)  # fmt: skip
    add("lowest_daily_cash", "Lowest Daily Cash", lowest_daily_cash,
        "Lowest end-of-day consolidated cash in the selection.", "min(daily closing cash)", "day", "CU", True,
        cash, f_c)  # fmt: skip
    add("weeks_of_cash_cover", "Weeks of Cash Cover", weeks_of_cash_cover,
        "How many average weeks of disbursements the closing cash covers.",
        "closing cash / (sum(disbursements) / number of weeks)", "week", "weeks", True, cash, f_c)  # fmt: skip
    add("invoiced", "Invoiced Sales", invoiced, "Customer invoices issued in the selection.",
        "sum(invoice amounts by invoice date)", "customer-week", "CU", None, rcv, f_r)  # fmt: skip
    add("collected", "Collected", collected, "Customer invoices paid in the selection.",
        "sum(invoice amounts by payment date)", "customer-week", "CU", True, rcv, f_r)  # fmt: skip
    add("receivables_balance", "Receivables Balance", receivables_balance,
        "Customer invoices issued and not yet paid at the end of the selection.",
        "sum(open invoice amounts) at the last week", "customer-week", "CU", False, rcv, f_r)  # fmt: skip
    add("overdue_receivables", "Overdue Receivables", overdue_receivables,
        "Open invoices past their due date at the end of the selection.",
        "sum(open invoices with days past due >= 1) at the last week", "customer-week", "CU", False, rcv, f_r)  # fmt: skip
    add("overdue_share", "Overdue Share", overdue_share,
        "Share of the receivables balance that is past due.", "Overdue Receivables / Receivables Balance",
        "customer-week", "ratio", False, rcv, f_r)  # fmt: skip
    add("dso", "DSO", dso,
        "Days sales outstanding: how many days of invoicing the average receivables balance represents.",
        "7 x sum(weekly receivables balance) / sum(invoiced)", "customer-week", "days", False, rcv, f_r,
        "Average-balance method over the weeks of the selection; the balance includes disputed and never-paid invoices.")  # fmt: skip
    add("average_days_late", "Average Days Late", average_days_late,
        "Amount-weighted days between the due date and the payment date of the invoices collected in the selection.",
        "sum(amount x (paid date - due date)) / sum(collected)", "customer-week", "days", False, rcv, f_r,
        "Negative means paid early. A causal driver of the cash timing: a later payment moves cash later.")  # fmt: skip
    add("purchases", "Purchases Invoiced", purchases, "Supplier invoices received in the selection.",
        "sum(supplier invoice amounts by invoice date)", "supplier-week", "CU", None, pyb, f_p)  # fmt: skip
    add("supplier_paid", "Paid to Suppliers", supplier_paid, "Supplier invoices paid in the selection.",
        "sum(supplier invoice amounts by payment date)", "supplier-week", "CU", None, pyb, f_p)  # fmt: skip
    add("payables_balance", "Payables Balance", payables_balance,
        "Supplier invoices received and not yet paid at the end of the selection.",
        "sum(open supplier invoices) at the last week", "supplier-week", "CU", None, pyb, f_p)  # fmt: skip
    add("dpo", "DPO", dpo,
        "Days payable outstanding: how many days of purchases the average payables balance represents.",
        "7 x sum(weekly payables balance) / sum(purchases invoiced)", "supplier-week", "days", None, pyb, f_p,
        "Purchases invoiced are the base, since there is no cost-of-goods ledger; higher is more supplier financing.")  # fmt: skip
    add("average_days_paid_vs_due", "Average Days Paid vs Due", average_days_paid_vs_due,
        "Amount-weighted days between the due date and the date the company paid its suppliers.",
        "sum(amount x (paid date - due date)) / sum(paid)", "supplier-week", "days", False, pyb, f_p)  # fmt: skip
    add("cash_conversion_cycle", "Cash Conversion Cycle", cash_conversion_cycle,
        "Days between paying suppliers and collecting from customers, with no inventory: DSO - DPO.",
        "DSO - DPO", "week", "days", False, pyb, "Month and year only.",
        "There is no inventory in this model (days of inventory = 0); compare with SDL Inventory for that term.")  # fmt: skip
    add("forecast_error", "Forecast Error", forecast_error,
        "Absolute error of the 13-week weekly net cash flow forecast of the ledger model, relative to the actual gross cash flows.",
        "sum(|forecast net - actual net|) / sum(actual receipts + actual disbursements), backtest origins",
        "origin-week", "ratio", False, fct, "Backtest origins of the ledger model; the baselines are in the evaluation report.",
        "An analytical estimate. Net flow is near zero, so the error is scaled by gross flows.")  # fmt: skip
    add("forecast_bias", "Forecast Cash Bias", forecast_bias,
        "Mean difference between the forecast and the actual closing cash before revolver draws; positive is optimistic.",
        "mean(forecast closing cash - actual closing cash before revolver)", "origin-week", "CU", None, fct,
        "Backtest origins of the ledger model.")  # fmt: skip
    add("minimum_forecast_cash", "Minimum Forecast Cash", minimum_forecast_cash,
        "Lowest weekly closing cash of the latest 13-week forecast, before any revolver draw.",
        "min(forecast closing cash) over weeks 1 to 13 after the last week", "week", "CU", True, fct,
        "Latest origin, ledger model.", "An analytical estimate, not a prediction of a shortfall.")  # fmt: skip
    add("funding_gap", "Funding Gap", funding_gap,
        "Cash needed to keep the minimum cash policy in the forecast: the shortfall of the lowest forecast cash against the policy.",
        "max(0, minimum cash policy - Minimum Forecast Cash)", "week", "CU", False, fct,
        "Latest origin, ledger model.", "Zero means the forecast stays above the policy. It is not borrowing capacity: compare with the undrawn revolver.")  # fmt: skip
    return reg


REGISTRY_KEYS = [k.key for k in build_registry()]
CASH_KEYS = REGISTRY_KEYS[:8]


def compute_all(curated, **selection) -> dict[str, float]:
    sel = select(curated, **selection)
    return {k.key: k.compute(sel) for k in build_registry()}


def compute_monthly(curated, **selection) -> pd.DataFrame:
    months = sorted(curated["cash_week"]["period_key"].unique())
    frame = pd.DataFrame({m: compute_all(curated, month=int(m), **selection) for m in months}).T
    frame.index.name = "period_key"
    return frame


def compute_yearly(curated, **selection) -> pd.DataFrame:
    years = sorted((curated["cash_week"]["period_key"] // 100).unique())
    frame = pd.DataFrame({y: compute_all(curated, year=int(y), **selection) for y in years}).T
    frame.index.name = "year"
    return frame


def compute_by(curated, dim: str) -> pd.DataFrame:
    """KPIs for every member of one dimension over the whole history (reference for DAX parity)."""
    src = {"segment": "dim_customer", "region": "dim_customer", "category": "dim_supplier"}[dim]
    members = sorted(curated[src][FILTERS[dim]].unique())
    rows = [{FILTERS[dim]: m, **compute_all(curated, **{dim: m})} for m in members]
    return pd.DataFrame(rows)


CATALOG_INTRO = """Every KPI is a sum or a ratio of sums over the curated rows of the selection
(`cash_week`, `customer_week`, `supplier_week`), so a month or a segment is always the sum of its
parts. Cash balances are snapshots at the first or last week of the selection; flows add the weeks.
DSO and DPO divide the average weekly balance by the amount invoiced, so a selection of any weeks
gives a consistent value. Forecast KPIs read `cash_forecast` and are analytical estimates; the stress
tests are simulations (scenario KPIs are listed at the end). The verification tests are in
`tests/unit/test_liq_kpis.py` (hand-computed fixtures) and `tests/integration/test_liq_curated.py`
(independent pandas rebuild of the curated layer from the raw tables). Nothing here is a real result."""

SCENARIO_KPI_NOTES = """
## Scenario KPIs (data_origin = scenario)

Computed over the Monte Carlo replications of each stress test (`src/simulation/scenarios.py`); the
table `scenario_kpi` holds the mean, the 95% confidence interval of the mean and the 5th, 50th and 95th
percentiles of every replication outcome. They are simulations of the next 13 weeks under stated
assumptions (`docs/assumptions.md`), not forecasts, and the shares are simulated frequencies, not
validated risk probabilities.

| KPI | Definition |
|---|---|
| Minimum Cash | Lowest weekly closing cash of the 13 weeks, before any revolver draw |
| Ending Cash | Closing cash of week 13 |
| Funding Gap | max(0, minimum cash policy - Minimum Cash) |
| Weeks Below Policy | Weeks of the 13 whose closing cash is under the minimum cash policy |
| Breach Frequency | Share of replications with Minimum Cash under the policy (a simulated frequency) |
| Liquidity-at-Risk (95%) | Mean Minimum Cash - its 5th percentile: the extra cash cushion the worst 5% of replications consume |
| Receipts (13 weeks) | Total simulated collections |
"""


def render_catalog() -> str:
    return (
        kpi_catalog_markdown(build_registry(), "SDL Liquidity: KPI catalog", CATALOG_INTRO)
        + SCENARIO_KPI_NOTES
    )


__all__ = [
    "build_registry",
    "compute_all",
    "compute_by",
    "compute_monthly",
    "compute_yearly",
    "render_catalog",
    "select",
]
