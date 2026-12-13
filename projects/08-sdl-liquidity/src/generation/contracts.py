"""Executable data contracts for SDL Liquidity, mirroring docs/data_dictionary.md.

Single-table rules are declarative (`TableContract`); the cross-table identities (opening balance
plus flows equals closing balance, every receipt and payment traces to its invoice, transfers net to
zero, the revolver stays inside its limit, chronology of invoices and payments) are the checks below.
Money is held in cents, so "reconciles" means to within half a cent.
"""

# ruff: noqa: E501  (long check messages read better unwrapped)
from __future__ import annotations

import pandas as pd

from sdl.data_quality import (
    CheckResult,
    ForeignKey,
    QualityReport,
    RangeRule,
    TableContract,
    validate_dataset,
)
from sdl.data_quality.report import WARNING

FLOW_TYPES = (
    "receipt",
    "supplier_payment",
    "payroll",
    "operating_expense",
    "capex",
    "debt_principal",
    "debt_interest",
    "revolver_draw",
    "revolver_repay",
    "transfer_in",
    "transfer_out",
)
EVENT_TYPES = ("customer_deterioration", "supplier_terms_squeeze")
LABEL_HINTS = (
    "gt_",
    "true_",
    "event",
    "label",
    "disput",
    "never",
    "deteriorat",
    "squeeze",
    "anomaly",
)
TOL = 0.005
AR_BUCKETS = ("ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_90p")

CONTRACTS: list[TableContract] = [
    TableContract(
        "dim_period",
        ("period_key",),
        required=("year", "quarter", "month", "month_label", "period_start", "period_end"),
        ranges=(RangeRule("month", 1, 12), RangeRule("quarter", 1, 4)),
        chronological=(("period_start", "period_end"),),
    ),
    TableContract("dim_calendar", ("date_key",), required=("date", "year", "month")),
    TableContract(
        "dim_customer",
        ("customer_id",),
        required=("customer_name", "segment", "region", "payment_terms_days"),
        ranges=(RangeRule("payment_terms_days", 1, 120),),
    ),
    TableContract(
        "dim_supplier",
        ("supplier_id",),
        required=("supplier_name", "category", "payment_terms_days"),
        ranges=(RangeRule("payment_terms_days", 1, 120),),
    ),
    TableContract(
        "dim_bank_account",
        ("account_id",),
        required=("account_name", "role", "opening_balance"),
        ranges=(RangeRule("opening_balance", minimum=0.0),),
    ),
    TableContract(
        "dim_debt_facility",
        ("facility_id",),
        required=("facility_name", "facility_type", "annual_rate", "amount_limit"),
        ranges=(RangeRule("annual_rate", 0.0, 0.5), RangeRule("amount_limit", minimum=0.0)),
        allowed={"facility_type": ("term_loan", "revolver")},
    ),
    TableContract(
        "dim_treasury_policy",
        ("policy_id",),
        required=("min_cash", "revolver_limit", "revolver_rate", "avg_weekly_outflows"),
        ranges=(RangeRule("min_cash", minimum=0.0),),
    ),
    TableContract(
        "receivable",
        ("receivable_id",),
        required=("customer_id", "invoice_date", "due_date", "terms_days", "amount", "carried_in"),
        foreign_keys=(ForeignKey("customer_id", "dim_customer", "customer_id"),),
        ranges=(RangeRule("amount", minimum=0.01), RangeRule("terms_days", 1, 120)),
        chronological=(("invoice_date", "due_date"), ("invoice_date", "paid_date")),
    ),
    TableContract(
        "payable",
        ("payable_id",),
        required=("supplier_id", "invoice_date", "due_date", "terms_days", "amount", "carried_in"),
        foreign_keys=(ForeignKey("supplier_id", "dim_supplier", "supplier_id"),),
        ranges=(RangeRule("amount", minimum=0.01), RangeRule("terms_days", 1, 120)),
        chronological=(("invoice_date", "due_date"), ("invoice_date", "paid_date")),
    ),
    TableContract(
        "payroll_run",
        ("payroll_id",),
        required=("pay_date", "amount"),
        ranges=(RangeRule("amount", minimum=0.01),),
    ),
    TableContract(
        "operating_expense",
        ("expense_id",),
        required=("expense_date", "category", "amount"),
        ranges=(RangeRule("amount", minimum=0.01),),
    ),
    TableContract(
        "capex_payment",
        ("capex_id",),
        required=("project_id", "installment", "payment_date", "amount"),
        ranges=(RangeRule("amount", minimum=0.01),),
    ),
    TableContract(
        "debt_schedule",
        ("schedule_id",),
        required=("facility_id", "due_date", "principal_due", "interest_due", "balance_after"),
        foreign_keys=(ForeignKey("facility_id", "dim_debt_facility", "facility_id"),),
        ranges=(
            RangeRule("principal_due", minimum=0.0),
            RangeRule("interest_due", minimum=0.0),
            RangeRule("balance_after", minimum=0.0),
        ),
    ),
    TableContract(
        "cash_transaction",
        ("txn_id",),
        required=("txn_date", "account_id", "flow_type", "amount"),
        foreign_keys=(
            ForeignKey("account_id", "dim_bank_account", "account_id"),
            ForeignKey("customer_id", "dim_customer", "customer_id", allow_null=True),
            ForeignKey("supplier_id", "dim_supplier", "supplier_id", allow_null=True),
            ForeignKey("facility_id", "dim_debt_facility", "facility_id", allow_null=True),
        ),
        allowed={"flow_type": FLOW_TYPES},
    ),
    TableContract(
        "bank_balance",
        ("account_id", "balance_date"),
        required=("opening_balance", "total_inflows", "total_outflows", "closing_balance"),
        foreign_keys=(ForeignKey("account_id", "dim_bank_account", "account_id"),),
        ranges=(RangeRule("total_inflows", minimum=0.0), RangeRule("total_outflows", minimum=0.0)),
    ),
]

GT_CONTRACTS: list[TableContract] = [
    TableContract(
        "gt_event",
        ("event_id",),
        required=("event_type", "entity", "entity_id", "start_week", "end_week", "magnitude"),
        allowed={"event_type": EVENT_TYPES},
    ),
    TableContract(
        "gt_customer_truth",
        ("customer_id",),
        required=("true_bias_days", "true_sd_days", "deteriorated"),
    ),
    TableContract(
        "gt_receivable_truth",
        ("receivable_id",),
        required=("true_delay_days", "disputed", "never_paid"),
    ),
]


def _res(name: str, table: str, bad: int, ok: str, bad_msg: str, **details) -> CheckResult:
    return CheckResult(
        name,
        table,
        bad == 0,
        ok if bad == 0 else f"{bad:,d} {bad_msg}",
        details={"bad": int(bad), **details},
    )


def _target(name: str, table: str, actual: int, target: int, tol: float) -> CheckResult:
    ok = abs(actual - target) <= tol * target
    return CheckResult(
        name,
        table,
        ok,
        f"{actual:,d} rows against a target of {target:,d} (tolerance {tol:.0%})",
        severity=WARNING,
        details={"actual": int(actual), "target": int(target)},
    )


def context_checks(t: dict[str, pd.DataFrame], cfg) -> list[CheckResult]:
    """Reconciliation identities and business rules that hold by construction (docs/data_dictionary.md)."""
    out: list[CheckResult] = []
    rec, pay, led, bank = t["receivable"], t["payable"], t["cash_transaction"], t["bank_balance"]
    acct = t["dim_bank_account"]
    start = pd.Timestamp(cfg.start_date)
    end = pd.Timestamp(cfg.end_date)

    # ---- bank balance identities
    b = bank.sort_values(["account_id", "balance_date"])
    bad = int(
        (
            (
                b["opening_balance"]
                + b["total_inflows"]
                - b["total_outflows"]
                - b["closing_balance"]
            ).abs()
            > TOL
        ).sum()
    )
    out.append(_res("opening_plus_flows_equals_closing", "bank_balance", bad,
                    "opening balance + inflows - outflows = closing balance for every account and day",
                    "account-days that do not reconcile"))  # fmt: skip
    prev = b.groupby("account_id")["closing_balance"].shift(1)
    cont = prev.notna()
    bad = int(((b.loc[cont, "opening_balance"] - prev[cont]).abs() > TOL).sum())
    first = b.groupby("account_id").head(1).merge(acct, on="account_id", suffixes=("", "_dim"))
    bad += int(((first["opening_balance"] - first["opening_balance_dim"]).abs() > TOL).sum())
    out.append(_res("opening_equals_previous_closing", "bank_balance", bad,
                    "each day opens at the previous close and the first day at the account's opening balance",
                    "account-days with a broken balance chain"))  # fmt: skip
    day = led.assign(d=led["txn_date"]).groupby(["account_id", "d"])["amount"].sum()
    chk = b.set_index(["account_id", "balance_date"])
    flow_b = (chk["closing_balance"] - chk["opening_balance"]).round(2)
    flow_l = day.reindex(flow_b.index, fill_value=0.0).round(2)
    out.append(_res("ledger_matches_bank_balance", "bank_balance", int(((flow_b - flow_l).abs() > TOL).sum()),
                    "the day's change in each account equals the sum of its cash transactions",
                    "account-days where the ledger and the bank balance disagree"))  # fmt: skip
    n_expected = len(acct) * ((end - start).days + 1)
    out.append(_res("bank_balance_covers_every_day", "bank_balance", int(len(bank) != n_expected),
                    "one balance per account and day over the whole history", "rows missing or extra"))  # fmt: skip

    # ---- chronology of the ledger
    inside = (led["txn_date"] >= start) & (led["txn_date"] <= end)
    out.append(_res("transactions_inside_history", "cash_transaction", int((~inside).sum()),
                    "every cash transaction falls inside the history", "transactions outside the history"))  # fmt: skip
    ordered = led["txn_date"].is_monotonic_increasing
    out.append(_res("transaction_ids_follow_time", "cash_transaction", int(not ordered),
                    "transaction ids are assigned in date order", "id ranges out of date order"))  # fmt: skip
    ext = led[~led["flow_type"].isin(["transfer_in", "transfer_out"])]
    out.append(_res("external_flows_on_business_days", "cash_transaction",
                    int((ext["txn_date"].dt.day_of_week >= 5).sum()),
                    "no external cash movement on a Saturday or Sunday", "movements on a weekend"))  # fmt: skip

    # ---- every receipt and payment traces to its invoice, with the same date and amount
    r_led = led[led["flow_type"] == "receipt"].set_index("source_id")
    r_paid = rec[rec["paid_date"].notna() & (rec["paid_date"] <= end)].set_index("receivable_id")
    bad = int(len(r_led) != len(r_paid)) + int(len(r_led.index.difference(r_paid.index)))
    j = r_paid.join(r_led, how="inner", rsuffix="_l")
    bad += int(((j["amount"] - j["amount_l"]).abs() > TOL).sum()) + int(
        (j["paid_date"] != j["txn_date"]).sum()
    )
    out.append(_res("receipts_trace_to_receivables", "cash_transaction", bad,
                    "each paid receivable has one receipt of its amount on its paid date (a late payment moves cash later)",
                    "receipts that do not match their receivable"))  # fmt: skip
    p_led = led[led["flow_type"] == "supplier_payment"].set_index("source_id")
    p_paid = pay[pay["paid_date"].notna() & (pay["paid_date"] <= end)].set_index("payable_id")
    bad = int(len(p_led) != len(p_paid)) + int(len(p_led.index.difference(p_paid.index)))
    j = p_paid.join(p_led, how="inner", rsuffix="_l")
    bad += int(((j["amount"] + j["amount_l"]).abs() > TOL).sum()) + int(
        (j["paid_date"] != j["txn_date"]).sum()
    )
    out.append(_res("payments_trace_to_payables", "cash_transaction", bad,
                    "each paid payable has one payment of its amount on its paid date",
                    "payments that do not match their payable"))  # fmt: skip
    for flow, table, col, date_col in (
        ("payroll", "payroll_run", "payroll_id", "pay_date"),
        ("operating_expense", "operating_expense", "expense_id", "expense_date"),
        ("capex", "capex_payment", "capex_id", "payment_date"),
    ):
        src = t[table]
        got = led[led["flow_type"] == flow]
        bad = int(len(got) != len(src)) + int(abs(got["amount"].sum() + src["amount"].sum()) > 0.05)
        bad += (
            int(
                (
                    got.sort_values("source_id")["txn_date"].to_numpy()
                    != src.sort_values(col)[date_col].to_numpy()
                ).sum()
            )
            if len(got) == len(src)
            else 0
        )
        out.append(_res(f"{flow}_reconciles", "cash_transaction", bad,
                        f"{flow} cash movements equal the {table} rows (dates and total)",
                        f"differences against {table}"))  # fmt: skip
    sch = t["debt_schedule"]
    sch_in = sch[sch["due_date"] <= end]
    for flow, col in (("debt_principal", "principal_due"), ("debt_interest", "interest_due")):
        got = led[(led["flow_type"] == flow) & (led["facility_id"] != 3)]["amount"].sum()
        out.append(_res(f"{flow}_follows_schedule", "cash_transaction",
                        int(abs(got + sch_in[col].sum()) > 0.05),
                        f"{flow} paid equals the schedule through the end of the history",
                        "difference between the ledger and the debt schedule"))  # fmt: skip
    # revolver interest is the only interest not on the schedule
    ri = led[(led["flow_type"] == "debt_interest") & (led["facility_id"] == 3)]
    out.append(_res("revolver_interest_follows_draws", "cash_transaction", int(len(ri) > 0 and not (led["flow_type"] == "revolver_draw").any()),
                    "revolver interest is only paid after a draw", "interest without a draw"))  # fmt: skip

    # ---- transfers net to zero, per transfer and per day
    tr = led[led["flow_type"].isin(["transfer_in", "transfer_out"])]
    net = tr.groupby("source_id")["amount"].sum().round(2)
    out.append(_res("transfers_net_to_zero", "cash_transaction", int((net.abs() > TOL).sum()),
                    "every internal transfer has an equal and opposite leg", "transfers that do not net to zero"))  # fmt: skip

    # ---- revolver within its limit; cash positive
    rv = led[led["flow_type"].isin(["revolver_draw", "revolver_repay"])].sort_values("txn_id")
    drawn = rv["amount"].cumsum().round(2)
    limit = float(t["dim_treasury_policy"]["revolver_limit"].iloc[0])
    out.append(_res("revolver_within_limit", "cash_transaction",
                    int(((drawn < -TOL) | (drawn > limit + TOL)).sum()),
                    "the drawn revolver balance stays between zero and the limit",
                    "movements that break the revolver limit"))  # fmt: skip
    total = bank.groupby("balance_date")["closing_balance"].sum()
    out.append(
        CheckResult(
            "total_cash_not_negative",
            "bank_balance",
            bool((total >= -TOL).all()),
            "consolidated cash is never negative"
            if (total >= -TOL).all()
            else f"consolidated cash is negative on {int((total < -TOL).sum())} days",
            severity=WARNING,
        )
    )
    for name, g in bank.groupby("account_id"):
        if (g["closing_balance"] < -TOL).any():
            out.append(CheckResult("account_not_overdrawn", "bank_balance", False,
                                   f"account {name} is overdrawn on {int((g['closing_balance'] < -TOL).sum())} days", severity=WARNING))  # fmt: skip

    # ---- invoices: terms and chronology
    for name, df in (("receivable", rec), ("payable", pay)):
        bad = int(((df["due_date"] - df["invoice_date"]).dt.days != df["terms_days"]).sum())
        out.append(_res("due_date_follows_terms", name, bad, "due date = invoice date + terms",
                        "invoices whose due date does not follow the terms"))  # fmt: skip
        paid = df[df["paid_date"].notna()]
        out.append(_res("payment_after_invoice", name, int((paid["paid_date"] <= paid["invoice_date"]).sum()),
                        "every payment comes after its invoice", "payments on or before the invoice date"))  # fmt: skip
        out.append(_res("payment_on_business_day", name, int((paid["paid_date"].dt.day_of_week >= 5).sum()),
                        "payments fall on business days", "payments on a weekend"))  # fmt: skip
        carried = df[df["carried_in"] == 1]
        out.append(_res("carried_in_invoices_open_at_start", name,
                        int((carried["invoice_date"] >= start).sum() + (carried["paid_date"] < start).sum()),
                        "carried-in invoices were issued before the start and are still open on it",
                        "carried-in invoices that are not open on the start date"))  # fmt: skip
    out.append(_res("payroll_every_14_days", "payroll_run",
                    int((t["payroll_run"]["pay_date"].diff().dropna().dt.days != 14).sum()),
                    "payroll runs every second Friday", "gaps different from 14 days"))  # fmt: skip

    # ---- targets (warnings, as in the other projects)
    e = cfg.raw["entities_demo"]
    window_rec = int((rec["invoice_date"] >= start).sum())
    window_pay = int((pay["invoice_date"] >= start).sum())
    out.append(
        _target("receivable_volume", "receivable", window_rec, cfg.count(e["receivables"]), 0.10)
    )
    out.append(_target("payable_volume", "payable", window_pay, cfg.count(e["payables"]), 0.10))
    return out


def ground_truth_checks(
    t: dict[str, pd.DataFrame], gt: dict[str, pd.DataFrame], cfg
) -> list[CheckResult]:
    """Labels exist, point at real entities and never sit in a published table."""
    out: list[CheckResult] = []
    ev = gt["gt_event"]
    cust, sup = set(t["dim_customer"]["customer_id"]), set(t["dim_supplier"]["supplier_id"])
    bad = int(
        (~ev.loc[ev["entity"] == "customer", "entity_id"].isin(cust)).sum()
        + (~ev.loc[ev["entity"] == "supplier", "entity_id"].isin(sup)).sum()
    )
    out.append(
        _res(
            "events_point_to_entities",
            "gt_event",
            bad,
            "every event labels an existing customer or supplier",
            "events on unknown entities",
        )
    )
    out.append(
        _res(
            "ground_truth_separate_from_tables",
            "gt_event",
            len(set(gt) & set(t)),
            "ground truth tables are kept apart from the model-visible tables",
            "shared names",
        )
    )
    gtr = gt["gt_receivable_truth"]
    out.append(
        _res(
            "receivable_truth_covers_receivables",
            "gt_receivable_truth",
            int(len(gtr) != len(t["receivable"])),
            "one truth row per receivable",
            "rows missing",
        )
    )
    leak = [
        f"{n}.{c}"
        for n, df in t.items()
        for c in df.columns
        if c.lower().startswith(LABEL_HINTS) and n not in ("dim_calendar",)
    ]
    out.append(
        _res(
            "no_label_columns_in_tables",
            "dataset",
            len(leak),
            "no published table holds a label or truth column",
            f"forbidden columns {leak}",
        )
    )
    return out


def validate_liquidity_dataset(t, gt, cfg) -> QualityReport:
    report = validate_dataset(CONTRACTS, t, "08-sdl-liquidity")
    report.extend(validate_dataset(GT_CONTRACTS, gt, "08-sdl-liquidity").results)
    report.extend(context_checks(t, cfg))
    report.extend(ground_truth_checks(t, gt, cfg))
    return report


def curated_checks(
    t: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], cfg
) -> list[CheckResult]:
    """The curated layer reconciles with the raw tables and with itself."""
    out: list[CheckResult] = []
    cw, cu, su, aw = (
        curated["cash_week"],
        curated["customer_week"],
        curated["supplier_week"],
        curated["account_week"],
    )
    led, bank, rec, pay = t["cash_transaction"], t["bank_balance"], t["receivable"], t["payable"]
    n_weeks = (pd.Timestamp(cfg.end_date) - pd.Timestamp(cfg.start_date)).days // 7 + 1
    out.append(_res("cash_week_one_row_per_week", "cash_week", int(len(cw) != n_weeks or cw["week_start"].duplicated().any()),
                    "one row per week of the history", "weeks missing or duplicated"))  # fmt: skip
    ext = led[~led["flow_type"].isin(["transfer_in", "transfer_out"])]
    expected_net = ext.loc[
        ~ext["flow_type"].isin(["revolver_draw", "revolver_repay"]), "amount"
    ].sum()
    out.append(_res("net_cash_flow_matches_ledger", "cash_week", int(abs(cw["net_cash_flow"].sum() - expected_net) > 0.05),
                    "weekly net cash flow sums to the external ledger flows excluding revolver principal",
                    "difference between cash_week and the ledger"))  # fmt: skip
    recon = (
        cw["opening_cash"] + cw["net_cash_flow"] + cw["revolver_net"] - cw["closing_cash"]
    ).abs()
    out.append(_res("opening_plus_flows_equals_closing_week", "cash_week", int((recon > 0.01).sum()),
                    "opening cash + net cash flow + net revolver draw = closing cash in every week",
                    "weeks that do not reconcile"))  # fmt: skip
    chain = cw.sort_values("week_start")
    out.append(_res("week_opens_at_previous_close", "cash_week",
                    int(((chain["opening_cash"].iloc[1:].to_numpy() - chain["closing_cash"].iloc[:-1].to_numpy()).__abs__() > 0.01).sum()),
                    "each week opens at the previous week's close", "broken chain"))  # fmt: skip
    last_day = bank[bank["balance_date"] == bank["balance_date"].max()]["closing_balance"].sum()
    out.append(_res("closing_cash_matches_bank", "cash_week", int(abs(cw.sort_values("week_start")["closing_cash"].iloc[-1] - last_day) > 0.01),
                    "the last closing cash equals the sum of the bank balances on the last day", "closing cash differs from the bank"))  # fmt: skip
    out.append(_res("customer_week_ar_reconciles", "customer_week", int(abs(cu["invoiced"].sum() - rec.loc[rec["invoice_date"] >= pd.Timestamp(cfg.start_date), "amount"].sum()) > 0.05),
                    "invoiced amounts equal the receivables issued in the history", "difference against receivable"))  # fmt: skip
    ar_last = cu[cu["week_start"] == cu["week_start"].max()]["ar_end"].sum()
    end = pd.Timestamp(cfg.end_date)
    open_end = rec.loc[
        (rec["invoice_date"] <= end) & (rec["paid_date"].isna() | (rec["paid_date"] > end)),
        "amount",
    ].sum()
    out.append(_res("ar_balance_matches_open_invoices", "customer_week", int(abs(ar_last - open_end) > 0.05),
                    "the last receivables balance equals the invoices still open on the last day", "difference against open invoices"))  # fmt: skip
    ap_last = su[su["week_start"] == su["week_start"].max()]["ap_end"].sum()
    open_ap = pay.loc[
        (pay["invoice_date"] <= end) & (pay["paid_date"].isna() | (pay["paid_date"] > end)),
        "amount",
    ].sum()
    out.append(_res("ap_balance_matches_open_invoices", "supplier_week", int(abs(ap_last - open_ap) > 0.05),
                    "the last payables balance equals the invoices still open on the last day", "difference against open invoices"))  # fmt: skip
    bucket_cols = list(AR_BUCKETS)
    out.append(_res("aging_buckets_sum_to_balance", "customer_week", int(((cu[bucket_cols].sum(axis=1) - cu["ar_end"]).abs() > 0.01).sum()),
                    "the five aging buckets add up to the receivables balance", "rows whose buckets differ from the balance"))  # fmt: skip
    out.append(_res("account_week_sums_to_closing_cash", "account_week",
                    int((aw.groupby("week_start")["closing_balance"].sum().round(2).reset_index(drop=True) - cw.sort_values("week_start")["closing_cash"].round(2).reset_index(drop=True)).abs().gt(0.01).sum()),
                    "account balances add up to the consolidated closing cash", "weeks that differ"))  # fmt: skip
    leak = [
        c
        for n in ("cash_week", "customer_week", "supplier_week")
        for c in curated[n].columns
        if c.lower().startswith(LABEL_HINTS)
    ]
    out.append(_res("features_without_labels", "cash_week", len(leak), "the curated facts hold no label or truth column", f"forbidden columns {leak}"))  # fmt: skip
    return out


__all__ = [
    "CONTRACTS",
    "GT_CONTRACTS",
    "context_checks",
    "curated_checks",
    "ground_truth_checks",
    "validate_liquidity_dataset",
]
