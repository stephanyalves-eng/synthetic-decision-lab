"""Executable data contracts for SDL Integrity, mirroring docs/data_dictionary.md.

Single-table rules are declarative (`TableContract`); the reconciliation identities of
docs/kpi_definitions.md section 9 are cross-table checks below. Money is compared in integer
cents, so "reconciles" means exactly.
"""

from __future__ import annotations

import numpy as np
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

ANOMALY_CLASSES = (
    "duplicate_exact",
    "duplicate_near",
    "split_purchase",
    "approval_bypass",
    "overbilling",
    "billing_without_receipt",
    "bank_diversion",
    "ghost_vendor",
    "off_hours_posting",
)
OUTCOMES = ("no_issue", "error_corrected", "recovery_requested", "referred")
LABEL_HINTS = ("gt_", "anomaly", "scheme", "is_fraud", "label")

CONTRACTS: list[TableContract] = [
    TableContract(
        "dim_period",
        ("period_key",),
        required=("year", "quarter", "month", "month_label", "period_start", "period_end"),
        ranges=(RangeRule("month", 1, 12), RangeRule("quarter", 1, 4)),
        chronological=(("period_start", "period_end"),),
    ),
    TableContract(
        "dim_category",
        ("category_id",),
        required=("category_name", "is_goods", "po_share", "recurring", "department_id"),
        foreign_keys=(ForeignKey("department_id", "dim_department", "department_id"),),
        ranges=(RangeRule("po_share", 0.0, 1.0),),
        allowed={"recurring": ("none", "fixed", "variable")},
    ),
    TableContract("dim_department", ("department_id",), required=("department_name",)),
    TableContract(
        "dim_employee",
        ("employee_id",),
        required=("employee_name", "role", "department_id", "approval_level", "payroll_account"),
        foreign_keys=(ForeignKey("department_id", "dim_department", "department_id"),),
        ranges=(RangeRule("approval_level", 0, 4),),
        allowed={"role": ("requester", "buyer", "approver", "ap_clerk", "analyst")},
    ),
    TableContract(
        "dim_supplier",
        ("supplier_id",),
        required=(
            "supplier_name",
            "category_id",
            "region",
            "onboarding_date",
            "payment_terms_days",
        ),
        foreign_keys=(ForeignKey("category_id", "dim_category", "category_id"),),
        allowed={"payment_terms_days": (30, 45, 60)},
    ),
    TableContract(
        "vendor_bank_account",
        ("bank_account_id",),
        required=("supplier_id", "account_number", "valid_from"),
        foreign_keys=(ForeignKey("supplier_id", "dim_supplier", "supplier_id"),),
        chronological=(("valid_from", "valid_to"),),
    ),
    TableContract(
        "vendor_change_event",
        ("change_id",),
        required=("supplier_id", "change_type", "change_ts", "changed_by"),
        foreign_keys=(
            ForeignKey("supplier_id", "dim_supplier", "supplier_id"),
            ForeignKey("changed_by", "dim_employee", "employee_id"),
            ForeignKey("approved_by", "dim_employee", "employee_id", allow_null=True),
            ForeignKey(
                "new_bank_account_id", "vendor_bank_account", "bank_account_id", allow_null=True
            ),
        ),
        allowed={"change_type": ("bank_account", "address", "contact", "payment_terms")},
    ),
    TableContract(
        "purchase_order",
        ("po_id",),
        required=(
            "supplier_id",
            "requester_id",
            "buyer_id",
            "department_id",
            "category_id",
            "po_date",
            "po_amount",
        ),
        foreign_keys=(
            ForeignKey("supplier_id", "dim_supplier", "supplier_id"),
            ForeignKey("requester_id", "dim_employee", "employee_id"),
            ForeignKey("buyer_id", "dim_employee", "employee_id"),
            ForeignKey("department_id", "dim_department", "department_id"),
            ForeignKey("category_id", "dim_category", "category_id"),
        ),
        ranges=(RangeRule("po_amount", minimum=0.01),),
    ),
    TableContract(
        "approval",
        ("approval_id",),
        required=("document_type", "document_id", "approver_id", "approval_ts"),
        foreign_keys=(ForeignKey("approver_id", "dim_employee", "employee_id"),),
        allowed={"document_type": ("po", "invoice")},
    ),
    TableContract(
        "goods_receipt",
        ("receipt_id",),
        required=("po_id", "receipt_date", "received_amount"),
        foreign_keys=(ForeignKey("po_id", "purchase_order", "po_id"),),
        ranges=(RangeRule("received_amount", minimum=0.01),),
    ),
    TableContract(
        "invoice",
        ("invoice_id",),
        required=(
            "supplier_id",
            "invoice_number",
            "invoice_date",
            "posted_ts",
            "due_date",
            "amount",
            "posted_by",
        ),
        foreign_keys=(
            ForeignKey("supplier_id", "dim_supplier", "supplier_id"),
            ForeignKey("po_id", "purchase_order", "po_id", allow_null=True),
            ForeignKey("posted_by", "dim_employee", "employee_id"),
            ForeignKey("payment_id", "payment", "payment_id", allow_null=True),
        ),
        ranges=(RangeRule("amount", minimum=0.01),),
        chronological=(("invoice_date", "due_date"),),
    ),
    TableContract(
        "payment",
        ("payment_id",),
        required=(
            "supplier_id",
            "bank_account_id",
            "payment_date",
            "amount",
            "invoice_count",
            "released_by",
        ),
        foreign_keys=(
            ForeignKey("supplier_id", "dim_supplier", "supplier_id"),
            ForeignKey("bank_account_id", "vendor_bank_account", "bank_account_id"),
            ForeignKey("released_by", "dim_employee", "employee_id"),
        ),
        ranges=(RangeRule("amount", minimum=0.01), RangeRule("invoice_count", minimum=1)),
    ),
    TableContract(
        "investigation_case",
        ("case_id",),
        required=("document_type", "document_id", "source", "opened_date", "analyst_id"),
        foreign_keys=(
            ForeignKey("document_id", "invoice", "invoice_id"),
            ForeignKey("analyst_id", "dim_employee", "employee_id"),
        ),
        chronological=(("opened_date", "closed_date"),),
        allowed={"document_type": ("invoice",), "source": ("audit_sample", "hotline")},
    ),
]


def cents(x) -> np.ndarray:
    return np.round(np.asarray(x, dtype=float) * 100).astype(np.int64)


def _res(name: str, table: str, bad: int, ok: str, bad_msg: str, **details) -> CheckResult:
    return CheckResult(
        name,
        table,
        bad == 0,
        ok if bad == 0 else f"{bad:,d} {bad_msg}",
        details={"bad": int(bad), **details},
    )


def _day(s: pd.Series) -> pd.Series:
    return pd.to_datetime(s).dt.normalize()


def process_checks(t: dict[str, pd.DataFrame], cfg) -> list[CheckResult]:
    start = pd.Timestamp(cfg.raw["generation"]["start_date"])
    end = pd.Timestamp(cfg.raw["generation"]["end_date"])
    po, inv, rec, pay = t["purchase_order"], t["invoice"], t["goods_receipt"], t["payment"]
    out = []
    pinv = (
        inv[inv["po_id"].notna()]
        .assign(po_id=lambda d: d["po_id"].astype(int))
        .merge(po[["po_id", "supplier_id", "po_date"]], on="po_id", suffixes=("", "_po"))
    )
    out.append(
        _res(
            "po_invoice_supplier",
            "invoice",
            int((pinv["supplier_id"] != pinv["supplier_id_po"]).sum()),
            "every PO invoice is from the PO's supplier",
            "PO invoices from another supplier",
        )
    )
    out.append(
        _res(
            "invoice_after_po",
            "invoice",
            int((pinv["invoice_date"] < pinv["po_date"]).sum()),
            "every PO invoice is dated on or after its PO",
            "PO invoices dated before the PO",
        )
    )
    r = rec.merge(po[["po_id", "po_date"]], on="po_id")
    out.append(
        _res(
            "receipt_after_po",
            "goods_receipt",
            int((r["receipt_date"] < r["po_date"]).sum()),
            "every receipt is on or after its PO date",
            "receipts before the PO",
        )
    )
    out.append(
        _res(
            "posted_after_invoice_date",
            "invoice",
            int((_day(inv["posted_ts"]) < inv["invoice_date"]).sum()),
            "every invoice is posted on or after its date",
            "invoices posted before their date",
        )
    )
    for name, df, col in (
        ("invoice", inv, "posted_ts"),
        ("purchase_order", po, "po_date"),
        ("payment", pay, "payment_date"),
        ("goods_receipt", rec, "receipt_date"),
    ):
        d = _day(df[col])
        out.append(
            _res(
                f"{col}_in_window",
                name,
                int(((d < start) | (d > end)).sum()),
                f"every {col} is inside the window",
                f"rows with {col} outside the window",
            )
        )
    # payments
    paid = inv[inv["payment_id"].notna()].assign(payment_id=lambda d: d["payment_id"].astype(int))
    agg = paid.groupby("payment_id").agg(
        c=("amount", lambda s: cents(s).sum()),
        n=("invoice_id", "size"),
        sup=("supplier_id", "nunique"),
        first_sup=("supplier_id", "first"),
        last_post=("posted_ts", "max"),
    )
    p = pay.set_index("payment_id").join(agg, how="left")
    out.append(
        _res(
            "payment_equals_invoices",
            "payment",
            int((cents(p["amount"]) != p["c"].fillna(-1)).sum()),
            "every payment equals the sum of its invoices to the cent",
            "payments that differ from their invoices",
        )
    )
    out.append(
        _res(
            "payment_invoice_count",
            "payment",
            int((p["invoice_count"] != p["n"].fillna(0)).sum()),
            "invoice_count matches the invoices paid",
            "payments with a wrong invoice count",
        )
    )
    out.append(
        _res(
            "payment_one_supplier",
            "payment",
            int(((p["sup"] != 1) | (p["first_sup"] != p["supplier_id"])).sum()),
            "every payment pays invoices of its own supplier only",
            "payments mixing suppliers",
        )
    )
    out.append(
        _res(
            "paid_after_posting",
            "payment",
            int((p["payment_date"] < _day(p["last_post"])).sum()),
            "every invoice is paid on or after its posting date",
            "payments before an invoice was posted",
        )
    )
    # bank accounts
    acc = t["vendor_bank_account"]
    m = pay.merge(acc, on="bank_account_id", suffixes=("", "_acc"))
    valid = (m["valid_from"] <= m["payment_date"]) & (
        m["valid_to"].isna() | (m["payment_date"] <= m["valid_to"])
    )
    out.append(
        _res(
            "payment_account_valid",
            "payment",
            int(((m["supplier_id"] != m["supplier_id_acc"]) | ~valid).sum()),
            "every payment goes to an account of its supplier valid on the payment date",
            "payments to an account not valid for the supplier on that date",
        )
    )
    a = acc.sort_values(["supplier_id", "valid_from"])
    nxt = a.groupby("supplier_id")["valid_from"].shift(-1)
    gap = nxt.notna() & (a["valid_to"] + pd.Timedelta(days=1) != nxt)
    open_count = a.groupby("supplier_id")["valid_to"].apply(lambda s: s.isna().sum())
    sup = t["dim_supplier"].set_index("supplier_id")
    first = a.groupby("supplier_id")["valid_from"].min()
    bad = (
        int(gap.sum())
        + int((open_count != 1).sum())
        + int((first != sup.loc[first.index, "onboarding_date"]).sum())
    )
    bad += int(len(set(sup.index) - set(first.index)))
    out.append(
        _res(
            "one_valid_account_per_day",
            "vendor_bank_account",
            bad,
            "each supplier has exactly one valid account on every day from onboarding",
            "gaps, overlaps or missing accounts",
        )
    )
    ch = t["vendor_change_event"]
    bc = ch[ch["change_type"] == "bank_account"]
    out.append(
        _res(
            "bank_change_has_account",
            "vendor_change_event",
            int(
                bc["new_bank_account_id"].isna().sum()
                + ch.loc[ch["change_type"] != "bank_account", "new_bank_account_id"].notna().sum()
            ),
            "bank changes and only bank changes point to a new account",
            "change events with a wrong account link",
        )
    )
    # approvals
    ap = t["approval"]
    po_ap = ap[ap["document_type"] == "po"]
    inv_ap = ap[ap["document_type"] == "invoice"]
    bad = int((po_ap["document_id"].value_counts() != 1).sum()) + len(
        set(po["po_id"]) ^ set(po_ap["document_id"])
    )
    non_po = set(inv.loc[inv["po_id"].isna(), "invoice_id"])
    bad += int((inv_ap["document_id"].value_counts() != 1).sum()) + len(
        non_po ^ set(inv_ap["document_id"])
    )
    out.append(
        _res(
            "one_approval_per_document",
            "approval",
            bad,
            "one approval per PO and per non-PO invoice",
            "documents with a missing or extra approval",
        )
    )
    pa = po_ap.merge(po[["po_id", "po_date"]], left_on="document_id", right_on="po_id")
    out.append(
        _res(
            "po_approved_before_release",
            "approval",
            int((pa["approval_ts"] >= pa["po_date"]).sum()),
            "every PO approval precedes the PO date",
            "PO approvals on or after the PO date",
        )
    )
    # cases
    cs = t["investigation_case"]
    bad = int(
        (cs["closed_date"].isna() & cs["outcome"].notna()).sum()
        + (cs["closed_date"].notna() & cs["outcome"].isna()).sum()
    )
    bad += int((~cs["outcome"].dropna().isin(OUTCOMES)).sum())
    out.append(
        _res(
            "case_outcome_when_closed",
            "investigation_case",
            bad,
            "closed cases have an outcome, open cases none",
            "cases with an inconsistent outcome",
        )
    )
    return out


def ground_truth_checks(
    t: dict[str, pd.DataFrame], gt: dict[str, pd.DataFrame]
) -> list[CheckResult]:
    out = []
    lab, sc = gt["gt_document_label"], gt["gt_scheme"]
    keys = {
        "invoice": set(t["invoice"]["invoice_id"]),
        "po": set(t["purchase_order"]["po_id"]),
        "payment": set(t["payment"]["payment_id"]),
        "supplier": set(t["dim_supplier"]["supplier_id"]),
        "vendor_change": set(t["vendor_change_event"]["change_id"]),
        "receipt": set(t["goods_receipt"]["receipt_id"]),
    }
    bad = sum(int((~g["document_id"].isin(keys[d])).sum()) for d, g in lab.groupby("document_type"))
    bad += int((~lab["document_type"].isin(list(keys))).sum())
    out.append(
        _res(
            "labels_point_to_documents",
            "gt_document_label",
            bad,
            "every labelled document exists in the raw tables",
            "labels without a document",
        )
    )
    out.append(
        _res(
            "labels_have_schemes",
            "gt_document_label",
            int((~lab["scheme_id"].isin(sc["scheme_id"])).sum()),
            "every label belongs to a scheme",
            "labels without a scheme",
        )
    )
    out.append(
        _res(
            "scheme_classes",
            "gt_scheme",
            int((~sc["anomaly_class"].isin(ANOMALY_CLASSES)).sum()),
            "every scheme has a known class",
            "schemes with an unknown class",
        )
    )
    no_doc = set(sc["scheme_id"]) - set(lab["scheme_id"])
    out.append(
        _res(
            "schemes_touch_documents",
            "gt_scheme",
            len(no_doc),
            "every scheme touches at least one document",
            "schemes that touch nothing",
        )
    )
    leaks = [
        f"{n}.{c}" for n, df in t.items() for c in df.columns if c.lower().startswith(LABEL_HINTS)
    ]
    out.append(
        _res(
            "no_label_columns_in_raw",
            "raw",
            len(leaks),
            "no raw table carries a label column",
            f"label-like columns: {leaks}",
        )
    )
    return out


def volume_checks(t: dict[str, pd.DataFrame], gt, cfg) -> list[CheckResult]:
    """Generation targets (warnings): counts against config, prevalence of labelled invoices."""
    e = cfg.raw["entities_demo"]
    out = []
    for table, key, tol in (
        ("purchase_order", "purchase_orders", 0.05),
        ("invoice", "invoices", 0.05),
        ("payment", "payments", 0.25),
        ("dim_supplier", "suppliers", 0.05),
        ("investigation_case", "investigation_cases", 0.25),
    ):
        target = cfg.count(e[key])
        n = len(t[table])
        ok = abs(n - target) <= tol * target
        out.append(
            CheckResult(
                "volume_target",
                table,
                ok,
                f"{n:,d} rows against a target of {target:,d} (tolerance {tol:.0%})",
                severity=WARNING,
                details={"rows": n, "target": target},
            )
        )
    lab = gt["gt_document_label"]
    share = lab.loc[lab["document_type"] == "invoice", "document_id"].nunique() / len(t["invoice"])
    out.append(
        CheckResult(
            "labelled_invoice_share",
            "invoice",
            0.005 <= share <= 0.05,
            f"{share:.2%} of invoices are touched by a scheme (expected 0.5% to 5%)",
            severity=WARNING,
            details={"share": share},
        )
    )
    return out


def validate_integrity_dataset(
    t: dict[str, pd.DataFrame], gt: dict[str, pd.DataFrame], cfg
) -> QualityReport:
    report = validate_dataset(CONTRACTS, t)
    report.extend(process_checks(t, cfg))
    report.extend(ground_truth_checks(t, gt))
    report.extend(volume_checks(t, gt, cfg))
    return report


def curated_checks(
    t: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], cfg
) -> list[CheckResult]:
    """The curated layer against the raw tables (integer cents) and the rule taxonomy."""
    out = []
    inv, m, risk = t["invoice"], curated["invoice_match"], curated["invoice_risk"]
    for name, df in (
        ("invoice_match", m),
        ("invoice_risk", risk),
        ("invoice_features", curated["invoice_features"]),
    ):
        bad = int(
            len(df) != len(inv)
            or set(df["invoice_id"]) != set(inv["invoice_id"])
            or df["invoice_id"].duplicated().any()
        )
        out.append(
            _res(
                "one_row_per_invoice",
                name,
                bad,
                "one row per raw invoice",
                "row-count or key mismatch",
            )
        )
    bad = int(cents(m["amount"]).sum() != cents(inv["amount"]).sum())
    out.append(
        _res(
            "match_amount_reconciles",
            "invoice_match",
            bad,
            "amounts sum to the raw invoices to the cent",
            "amount total differs from the raw invoices",
        )
    )
    po_inv = m[m["po_id"].notna()]
    bad = int(
        (po_inv["match_status"] == "no_po").sum()
        + (m.loc[m["po_id"].isna(), "match_status"] != "no_po").sum()
    )
    out.append(
        _res(
            "match_status_consistent",
            "invoice_match",
            bad,
            "no_po exactly for invoices without a PO",
            "inconsistent match status",
        )
    )
    rules = {r["rule_id"]: r for r in cfg.raw["detection"]["rules"]}
    a = curated["alert"]
    level = a["rule_id"].map({r: v["level"] for r, v in rules.items()})
    bad = int((level != a["document_type"]).sum())
    out.append(
        _res(
            "alerts_follow_taxonomy",
            "alert",
            bad,
            "every alert has a known rule at the rule's level",
            "alerts with an unknown rule or a wrong document level",
        )
    )
    keys = {
        "invoice": set(inv["invoice_id"]),
        "po": set(t["purchase_order"]["po_id"]),
        "payment": set(t["payment"]["payment_id"]),
    }
    bad = sum(int((~g["document_id"].isin(keys[d])).sum()) for d, g in a.groupby("document_type"))
    bad += int(a.duplicated(["rule_id", "document_type", "document_id"]).sum())
    out.append(
        _res(
            "alerts_point_to_documents",
            "alert",
            bad,
            "one alert per rule and existing document",
            "alerts without a document or duplicated",
        )
    )
    hits = curated["invoice_rule_hit"].groupby("invoice_id").size()
    bad = int(
        (
            risk.set_index("invoice_id")["rule_count"]
            != hits.reindex(risk["invoice_id"]).fillna(0).to_numpy()
        ).sum()
    )
    out.append(
        _res(
            "risk_counts_hits",
            "invoice_risk",
            bad,
            "rule_count equals the invoice's distinct rule hits",
            "invoices whose rule count differs from their hits",
        )
    )
    pay = curated["payment_risk"]
    bad = int(len(pay) != len(t["payment"])) + int(
        cents(pay["amount"]).sum() != cents(t["payment"]["amount"]).sum()
    )
    out.append(
        _res(
            "payment_risk_reconciles",
            "payment_risk",
            bad,
            "one row per payment, amounts to the cent",
            "payment_risk differs from the raw payments",
        )
    )
    feats = curated["invoice_features"]
    leak = [
        c
        for c in feats.columns
        if c.lower().startswith(LABEL_HINTS)
        or c in ("rule_count", "rule_score", "risk_tier", "outcome")
    ]
    out.append(
        _res(
            "features_without_labels_or_alerts",
            "invoice_features",
            len(leak),
            "features hold no label, alert or case column",
            f"forbidden feature columns {leak}",
        )
    )
    return out
