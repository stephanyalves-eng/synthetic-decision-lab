"""Render docs/kpi_catalog.md, docs/kpi_definitions.md and docs/data_dictionary.md from the code.

Usage (repository root, venv active):
    python projects/08-sdl-liquidity/src/analytics/build_docs.py

The KPI pages come from the registry; the data dictionary reads the columns and types of a dev
build, so a test can compare it with the data and the docs cannot drift from the tables.
"""

# ruff: noqa: E501
from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]

TABLES = {
    "dim_period": "Month (period_key = year * 100 + month).",
    "dim_calendar": "Calendar day.",
    "dim_customer": "Customer with segment, region and contractual terms.",
    "dim_supplier": "Supplier with category and contractual terms.",
    "dim_bank_account": "The six bank accounts and their opening balances.",
    "dim_debt_facility": "Two term loans and one revolving credit facility.",
    "dim_treasury_policy": "Minimum cash policy, revolver limit and rate, average weekly outflows.",
    "receivable": "Customer invoice (accounts receivable), including balances carried in from before the window.",
    "payable": "Supplier invoice (accounts payable), including balances carried in.",
    "payroll_run": "Biweekly payroll payment.",
    "operating_expense": "Operating expense payment by category.",
    "capex_payment": "Capital expenditure instalment.",
    "debt_schedule": "Contractual principal and interest of the term loans (extends past the window).",
    "cash_transaction": "The cash ledger: every cash movement on a bank account, signed (inflow positive).",
    "bank_balance": "Daily opening, inflows, outflows and closing balance of every account.",
    "cash_week": "Consolidated weekly cash: flows by type, opening and closing cash, revolver, minimum daily cash.",
    "customer_week": "Customer by week: invoiced, collected, delay-weighted amounts, collection buckets, receivables and aging at week end.",
    "supplier_week": "Supplier by week: purchases, paid, receivables-like payables and aging at week end.",
    "account_week": "Bank account by week: closing and minimum balance.",
    "cash_forecast": "Thirteen-week forecast by origin, method and horizon, with the actuals for backtest origins (analytical estimate).",
    "forecast_origin": "One row per origin and method: minimum forecast cash, funding gap against the policy (analytical estimate).",
    "scenario_def": "The stress scenarios and lever combinations that were simulated.",
    "scenario_kpi": "Monte Carlo outcome of each run: mean, interval of the mean and percentiles per KPI (scenario).",
    "scenario_delta": "Paired difference of each run against its base run with a confidence interval (scenario).",
    "scenario_path": "Weekly closing cash distribution of each run: mean and percentiles (scenario).",
    "scenario_sensitivity": "One-at-a-time sweeps of delay, supplier squeeze and invoicing change (scenario).",
    "gt_event": "Planted events: customer deterioration and supplier terms squeeze.",
    "gt_customer_truth": "True payment bias and spread of each customer.",
    "gt_receivable_truth": "True payment delay, dispute and never-paid flag of each invoice.",
}

COLUMNS = {
    "period_key": "Month key, year * 100 + month.",
    "week_start": "Monday of the week; the week belongs to the month of its Monday.",
    "week_index": "Horizon week, 1 to 13.",
    "origin_week": "Monday on which the forecast was made.",
    "target_week": "Monday of the forecast week.",
    "horizon": "Weeks after the origin (1 to 13).",
    "method": "ledger_model, naive_average or seasonal_naive.",
    "is_backtest": "1 when the 13 weeks are all in the history and the actuals are known.",
    "customer_id": "Customer key.",
    "supplier_id": "Supplier key.",
    "account_id": "Bank account key.",
    "facility_id": "Debt facility key.",
    "receivable_id": "Invoice key.",
    "payable_id": "Supplier invoice key.",
    "customer_name": "Display name.",
    "supplier_name": "Display name.",
    "account_name": "Display name.",
    "facility_name": "Display name.",
    "segment": "Enterprise, Mid-market or Small business.",
    "region": "North or South.",
    "category": "Supplier or expense category.",
    "role": "Account role (operating, collections, payroll, capex and debt, reserve).",
    "payment_terms_days": "Contractual days from invoice to due date.",
    "terms_days": "Days from invoice to due date.",
    "invoice_date": "Date of the invoice.",
    "due_date": "Invoice date plus terms.",
    "paid_date": "Payment date (business day); blank when unpaid at the end of the window.",
    "carried_in": "True for a balance invoiced before the window and open at its start.",
    "amount": "Amount in currency units (CU), integer cents.",
    "txn_id": "Ledger line key.",
    "txn_date": "Booking date.",
    "flow_type": "receipt, supplier_payment, payroll, operating_expense, capex, debt_principal, debt_interest, revolver_draw, revolver_repay, transfer_in or transfer_out.",
    "source_id": "Invoice or schedule line that the movement settles.",
    "balance_date": "Day of the balance.",
    "opening_balance": "Balance at the start of the day (or the account's opening balance).",
    "total_inflows": "Sum of the day's positive movements.",
    "total_outflows": "Sum of the day's negative movements, as a positive number.",
    "closing_balance": "Balance at the end of the day or week.",
    "min_balance": "Lowest daily closing balance of the week.",
    "pay_date": "Payroll payment date (a Friday every 14 days).",
    "payroll_id": "Payroll run key.",
    "expense_id": "Operating expense key.",
    "expense_date": "Payment date.",
    "capex_id": "Capex key.",
    "project_id": "Capital project.",
    "installment": "Instalment number.",
    "payment_date": "Payment date.",
    "schedule_id": "Schedule line key.",
    "principal_due": "Principal due.",
    "interest_due": "Interest due.",
    "facility_type": "term_loan or revolver.",
    "annual_rate": "Annual interest rate.",
    "amount_limit": "Facility limit.",
    "maturity_date": "Maturity.",
    "min_cash": "Minimum cash policy.",
    "revolver_limit": "Revolver limit.",
    "revolver_rate": "Revolver annual rate.",
    "avg_weekly_outflows": "Average weekly cash outflows used to size the policy.",
    "policy_id": "Policy key.",
    "opening_cash": "Consolidated cash at the start of the week.",
    "closing_cash": "Consolidated cash at the end of the week.",
    "receipts": "Customer receipts.",
    "supplier_payments": "Payments to suppliers.",
    "payroll": "Payroll.",
    "operating_expenses": "Operating expenses.",
    "capex": "Capital expenditure.",
    "debt_principal": "Debt principal repaid.",
    "debt_interest": "Interest paid, including revolver interest.",
    "debt_service": "Principal plus interest of the term loans (forecast).",
    "total_disbursements": "All payments of the week.",
    "net_cash_flow": "Receipts less disbursements.",
    "revolver_draw": "Revolver drawn in the week.",
    "revolver_repay": "Revolver repaid in the week.",
    "revolver_net": "Draws less repayments.",
    "min_daily_cash": "Lowest consolidated daily cash of the week.",
    "revolver_drawn_end": "Revolver balance at the end of the week.",
    "invoiced": "Amount invoiced in the week.",
    "invoice_count": "Invoices issued in the week.",
    "purchases": "Amount invoiced by the supplier in the week.",
    "collected": "Cash received in the week.",
    "paid": "Cash paid in the week.",
    "delay_amount_days": "Sum of amount times days paid after due (negative when early); delay is the ratio to the amount.",
    "coll_on_time": "Collected on or before due.",
    "coll_1_15": "Collected 1 to 15 days late.",
    "coll_16_30": "Collected 16 to 30 days late.",
    "coll_31p": "Collected more than 30 days late.",
    "ar_end": "Receivables open at the end of the week.",
    "ap_end": "Payables open at the end of the week.",
    "ar_current": "Not yet due.",
    "ar_1_30": "1 to 30 days overdue.",
    "ar_31_60": "31 to 60 days overdue.",
    "ar_61_90": "61 to 90 days overdue.",
    "ar_90p": "More than 90 days overdue.",
    "ap_current": "Not yet due.",
    "ap_1_30": "1 to 30 days overdue.",
    "ap_31_60": "31 to 60 days overdue.",
    "ap_61_90": "61 to 90 days overdue.",
    "ap_90p": "More than 90 days overdue.",
    "actual_receipts": "Receipts that happened (backtest origins).",
    "actual_disbursements": "Disbursements that happened.",
    "actual_net_cash_flow": "Net cash flow that happened.",
    "actual_closing_cash": "Closing cash that happened, from the origin's opening cash.",
    "forecast_closing_cash": "Opening cash at the origin plus the cumulative forecast net flow (before any revolver draw).",
    "opening_cash_at_origin": "Consolidated cash at the origin.",
    "actual_gross": "Actual receipts plus disbursements (denominator of the forecast error).",
    "abs_net_error": "Absolute error of the net cash flow.",
    "closing_error": "Forecast less actual closing cash.",
    "min_forecast_cash": "Lowest forecast weekly closing cash of the horizon.",
    "actual_min_cash": "Lowest actual closing cash over the same weeks.",
    "min_cash_policy": "Policy minimum.",
    "funding_gap": "max(0, policy minimum less minimum forecast cash).",
    "actual_funding_gap": "The same gap from the actual path.",
    "run_key": "S0 to S5, or S5+L1 to S5+L4 for a lever on top of S5.",
    "name": "Scenario or lever name.",
    "description": "What the run changes.",
    "run_type": "stress or lever.",
    "base_key": "Run the paired difference is taken against.",
    "policy_min_cash": "Policy minimum used by the run.",
    "kpi_key": "min_cash, end_cash, funding_gap, weeks_below_policy, breach_frequency, receipts or liquidity_at_risk.",
    "n": "Replications.",
    "mean": "Mean over the replications.",
    "std": "Standard deviation.",
    "ci_low": "Lower 95% limit of the mean (paired for deltas).",
    "ci_high": "Upper 95% limit.",
    "p05": "5th percentile.",
    "p25": "25th percentile.",
    "p50": "Median.",
    "p75": "75th percentile.",
    "p95": "95th percentile.",
    "delta": "Mean paired difference against the base run.",
    "parameter": "Swept parameter.",
    "parameter_label": "Display label.",
    "value": "Value of the parameter.",
    "mean_min_cash": "Mean minimum cash.",
    "p05_min_cash": "5th percentile of the minimum cash.",
    "mean_end_cash": "Mean ending cash.",
    "mean_funding_gap": "Mean funding gap.",
    "breach_frequency": "Share of replications below the policy minimum.",
    "data_origin": "synthetic_fact, analytical_estimate or scenario.",
    "scenario_key": "Origin tag column of the shared engine (not a scenario key in this project; see run_key).",
    "date": "Calendar date.",
    "date_key": "Date as yyyymmdd.",
    "year": "Year.",
    "quarter": "Quarter.",
    "month": "Month number.",
    "month_name": "Month name.",
    "month_label": "Month label.",
    "year_month": "Year and month.",
    "iso_week": "ISO week.",
    "day_of_week": "Day of week (Monday = 0).",
    "is_weekend": "Saturday or Sunday.",
    "fiscal_month": "Fiscal month.",
    "fiscal_year": "Fiscal year.",
    "period_start": "First day of the month.",
    "period_end": "Last day of the month.",
    "event_id": "Event key.",
    "event_type": "customer_deterioration or supplier_terms_squeeze.",
    "entity": "customer or supplier.",
    "entity_id": "Affected customer or supplier.",
    "start_week": "First week.",
    "end_week": "Last week.",
    "magnitude": "Days added to the payment delay.",
    "true_bias_days": "True mean days late of the customer.",
    "true_sd_days": "True spread of the delay.",
    "deteriorated": "1 if a deterioration event hits the customer.",
    "true_delay_days": "True days between due date and payment.",
    "disputed": "1 if the invoice was disputed.",
    "never_paid": "1 if it was never paid.",
}


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def render_data_dictionary(raw: dict, gt: dict, derived: dict) -> str:
    out = [
        "# SDL Liquidity: data dictionary",
        "",
        "Synthetic data. Column lists and types are read from the dev build by `src/analytics/build_docs.py`; the demo and stress builds have the same columns. Money is in currency units (CU), kept in whole cents. `data_origin` separates synthetic facts (`synthetic_fact`), analytical estimates (`analytical_estimate`) and scenarios (`scenario`).",
        "",
        "Cash sign convention: in `cash_transaction` an inflow is positive and a payment negative; in `cash_week` and the forecast, payments are positive numbers and the net flow is receipts less disbursements.",
        "",
    ]
    sections = (
        ("Raw tables (`data/raw`)", raw),
        ("Ground truth (`data/ground_truth`, evaluation only, never a feature)", gt),
        ("Curated and analytical tables (`data/curated`)", derived),
    )
    for title, tabs in sections:
        out += [f"## {title}", ""]
        for name, df in tabs.items():
            out += [
                f"### `{name}`",
                "",
                TABLES.get(name, ""),
                "",
                "| Column | Type | Meaning |",
                "|---|---|---|",
            ]
            for c in df.columns:
                out.append(f"| `{c}` | {df[c].dtype} | {COLUMNS.get(c, '')} |")
            out.append("")
    return "\n".join(out).rstrip() + "\n"


def render_definitions(registry) -> str:
    out = [
        "# SDL Liquidity: KPI definitions",
        "",
        "Synthetic data. The Python reference is `src/analytics/kpis.py`; the DAX twin is `powerbi/dax/measures.dax`; parity is checked in `powerbi/validation/VALIDATION_LOG.md`. A test compares the names with the registry.",
        "",
        "## Rules",
        "",
        "- Every aggregate is a sum or a ratio of sums over the rows of the selection, never an average of ratios.",
        "- 104 Monday-start weeks (2024-01-01 to 2025-12-28); a week belongs to the month of its Monday.",
        "- Flows add the weeks of the selection; balances are snapshots at the last week (opening cash at the first).",
        "- DSO = 7 x average weekly receivables / invoiced per week; DPO the same for payables; the cash conversion cycle is DSO less DPO (there is no inventory in this project).",
        "- Forecast KPIs use the ledger model and ignore the month and year selection; they follow the origin and method slicers.",
        "- Undefined values are blank, not zero.",
        "",
        "## KPIs",
        "",
        "| KPI | Definition | Formula | Unit |",
        "|---|---|---|---|",
    ]
    for k in registry:
        out.append(f"| {k.name} | {k.definition} | `{k.formula}` | {k.unit} |")
    return "\n".join(out) + "\n"


def main() -> int:
    kp = _load("sdl_liquidity_kpis_docs", HERE / "kpis.py")
    bd = _load("sdl_liquidity_build_docs", PROJECT / "src/generation/build_dataset.py")
    cfg, result, _, derived = bd.build("dev", out=Path(tempfile.mkdtemp(prefix="liq_docs_")))
    docs = PROJECT / "docs"
    (docs / "kpi_catalog.md").write_text(kp.render_catalog(), encoding="utf-8")
    (docs / "kpi_definitions.md").write_text(
        render_definitions(kp.build_registry()), encoding="utf-8"
    )
    cur = {n: derived[n].drop(columns=[], errors="ignore") for n in derived}
    (docs / "data_dictionary.md").write_text(
        render_data_dictionary(result.tables, result.ground_truth, cur), encoding="utf-8"
    )
    print("wrote kpi_catalog.md, kpi_definitions.md, data_dictionary.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
