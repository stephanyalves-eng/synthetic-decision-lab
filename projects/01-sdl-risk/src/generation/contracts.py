"""Executable data contracts for SDL Risk, mirroring docs/data_dictionary.md."""

from __future__ import annotations

import pandas as pd

from sdl.data_quality import (
    CheckResult,
    ForeignKey,
    QualityReport,
    RangeRule,
    TableContract,
    check_reconciliation,
    validate_dataset,
)

TIERS = (1, 2, 3, 4)
SEVERITIES = ("critical", "high", "medium", "low")
BANDS = ("low", "medium", "high", "critical")

CONTRACTS: list[TableContract] = [
    TableContract("dim_calendar", ("date_key",)),
    TableContract(
        "dim_country_risk",
        ("country_code",),
        required=("country_name", "risk_tier"),
        allowed={"risk_tier": TIERS},
    ),
    TableContract(
        "dim_category_risk",
        ("category_code",),
        required=("category_name", "risk_tier"),
        allowed={"risk_tier": TIERS},
    ),
    TableContract(
        "supplier",
        ("supplier_id",),
        required=("supplier_name", "country_code", "category_code", "criticality_tier", "status"),
        foreign_keys=(
            ForeignKey("country_code", "dim_country_risk", "country_code"),
            ForeignKey("category_code", "dim_category_risk", "category_code"),
        ),
        allowed={
            "criticality_tier": ("critical", "important", "standard"),
            "status": ("active", "inactive"),
        },
    ),
    TableContract(
        "supplier_location",
        ("location_id",),
        required=("supplier_id", "country_code"),
        foreign_keys=(
            ForeignKey("supplier_id", "supplier", "supplier_id"),
            ForeignKey("country_code", "dim_country_risk", "country_code"),
        ),
        allowed={"location_type": ("headquarters", "plant", "warehouse")},
    ),
    TableContract(
        "due_diligence_assessment",
        ("assessment_id",),
        required=("supplier_id", "due_date"),
        foreign_keys=(ForeignKey("supplier_id", "supplier", "supplier_id"),),
        chronological=(("completed_date", "expiry_date"),),
        allowed={"outcome": ("approved", "conditional"), "risk_rating": ("low", "medium", "high")},
    ),
    TableContract(
        "audit_event",
        ("audit_id",),
        required=("supplier_id", "audit_date", "outcome"),
        foreign_keys=(ForeignKey("supplier_id", "supplier", "supplier_id"),),
        allowed={
            "audit_type": ("onsite", "remote", "certification"),
            "outcome": ("pass", "minor", "major", "critical"),
        },
    ),
    TableContract(
        "compliance_finding",
        ("finding_id",),
        required=("supplier_id", "severity", "identified_date", "due_date"),
        foreign_keys=(
            ForeignKey("supplier_id", "supplier", "supplier_id"),
            ForeignKey("audit_id", "audit_event", "audit_id", allow_null=True),
        ),
        chronological=(("identified_date", "due_date"), ("identified_date", "closed_date")),
        allowed={
            "severity": SEVERITIES,
            "source": ("audit", "due_diligence", "monitoring"),
        },
    ),
    TableContract(
        "corrective_action",
        ("action_id",),
        required=("finding_id", "opened_date", "due_date"),
        foreign_keys=(ForeignKey("finding_id", "compliance_finding", "finding_id"),),
        chronological=(("opened_date", "due_date"), ("opened_date", "closed_date")),
    ),
    TableContract(
        "purchase_order",
        ("po_id",),
        required=("supplier_id", "order_date", "due_date", "amount_usd"),
        foreign_keys=(ForeignKey("supplier_id", "supplier", "supplier_id"),),
        ranges=(RangeRule("amount_usd", minimum=0.01),),
        chronological=(("order_date", "due_date"), ("order_date", "delivered_date")),
    ),
    TableContract(
        "supplier_performance",
        ("supplier_id", "month_start"),
        required=("spend_usd", "po_count", "delivered_po_count", "on_time_po_count", "reject_rate"),
        foreign_keys=(ForeignKey("supplier_id", "supplier", "supplier_id"),),
        ranges=(
            RangeRule("spend_usd", minimum=0),
            RangeRule("po_count", minimum=0),
            RangeRule("otd_pct", minimum=0, maximum=100),
            RangeRule("reject_rate", minimum=0, maximum=1),
        ),
    ),
    TableContract(
        "risk_assessment",
        ("supplier_id", "as_of_date"),
        required=("model_version", "score", "band", "history_months"),
        foreign_keys=(ForeignKey("supplier_id", "supplier", "supplier_id"),),
        ranges=(
            RangeRule("score", minimum=0, maximum=100),
            RangeRule("history_months", minimum=0, maximum=12),
        ),
        allowed={"band": BANDS, "band_raw": BANDS},
    ),
    TableContract(
        "risk_reason",
        ("supplier_id", "as_of_date", "code", "detail"),
        required=("dimension",),
    ),
]


def reconciliation_checks(tables: dict[str, pd.DataFrame]) -> list[CheckResult]:
    """Cross-table business rules that single-table contracts cannot express."""
    out: list[CheckResult] = []
    po, perf = tables["purchase_order"], tables["supplier_performance"]
    po_month = po.assign(
        month_start=pd.to_datetime(po["order_date"]).dt.to_period("M").dt.to_timestamp()
    )
    by_po = po_month.groupby(["supplier_id", "month_start"])["amount_usd"].sum()
    by_perf = perf.assign(month_start=pd.to_datetime(perf["month_start"])).set_index(
        ["supplier_id", "month_start"]
    )["spend_usd"]
    diff = (
        (
            by_perf.reindex(by_po.index.union(by_perf.index), fill_value=0.0)
            - by_po.reindex(by_po.index.union(by_perf.index), fill_value=0.0)
        )
        .abs()
        .max()
    )
    out.append(
        check_reconciliation(
            "supplier_performance",
            "monthly spend vs purchase orders",
            float(perf["spend_usd"].sum()),
            float(po["amount_usd"].sum()),
            tolerance=0.01,
        )
    )
    out.append(
        CheckResult(
            "reconciliation",
            "supplier_performance",
            float(diff) <= 0.01,
            "supplier-month spend equals purchase orders"
            if float(diff) <= 0.01
            else f"max supplier-month spend difference {float(diff):.2f}",
            details={"max_abs_diff": float(diff)},
        )
    )
    if "risk_assessment" in tables:
        ra = tables["risk_assessment"]
        parts = (
            ra["findings_contribution"]
            + ra["due_diligence_contribution"]
            + ra["audit_remediation_contribution"]
            + ra["operations_contribution"]
            + ra["inherent_contribution"]
            + ra["override_uplift"]
        )
        worst = float((parts - ra["score"]).abs().max()) if len(ra) else 0.0
        out.append(
            CheckResult(
                "reconciliation",
                "risk_assessment",
                worst <= 0.01,
                "contributions plus override equal score"
                if worst <= 0.01
                else f"max score decomposition gap {worst:.4f}",
                details={"max_abs_gap": worst},
            )
        )
    cf, ca = tables["compliance_finding"], tables["corrective_action"]
    uncovered = int((~cf["finding_id"].isin(ca["finding_id"])).sum())
    out.append(
        CheckResult(
            "finding_has_action",
            "compliance_finding",
            uncovered == 0,
            "every finding has a corrective action"
            if uncovered == 0
            else f"{uncovered} findings without a corrective action",
            details={"uncovered": uncovered},
        )
    )
    audits = tables["audit_event"][["audit_id", "supplier_id", "audit_date"]]
    linked = cf[cf["audit_id"].notna()]
    joined = linked.merge(audits, on="audit_id", how="left", suffixes=("", "_audit"))
    mismatch = int(
        (
            (joined["supplier_id"] != joined["supplier_id_audit"])
            | (pd.to_datetime(joined["identified_date"]) != pd.to_datetime(joined["audit_date"]))
        ).sum()
    )
    out.append(
        CheckResult(
            "finding_matches_audit",
            "compliance_finding",
            mismatch == 0,
            "audit-sourced findings match their audit"
            if mismatch == 0
            else f"{mismatch} findings disagree with their audit on supplier or date",
            details={"mismatches": mismatch},
        )
    )
    return out


def validate_risk_dataset(tables: dict[str, pd.DataFrame]) -> QualityReport:
    present = [c for c in CONTRACTS if c.name in tables]
    report = validate_dataset(present, tables, project="01-sdl-risk")
    report.extend(reconciliation_checks(tables))
    return report
