"""SDL Risk contracts: executable on a tiny hand-built dataset and consistent with the dictionary."""

import importlib.util
import re
import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT = Path(__file__).resolve().parents[2] / "projects" / "01-sdl-risk"
_spec = importlib.util.spec_from_file_location(
    "sdl_risk_contracts", PROJECT / "src" / "generation" / "contracts.py"
)
rc = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = rc
_spec.loader.exec_module(rc)


def d(s):
    return pd.Timestamp(s)


def minimal_tables():
    return {
        "dim_calendar": pd.DataFrame({"date_key": [20240101, 20240102]}),
        "dim_country_risk": pd.DataFrame(
            {"country_code": ["AA"], "country_name": ["Aland"], "risk_tier": [2]}
        ),
        "dim_category_risk": pd.DataFrame(
            {"category_code": ["C1"], "category_name": ["Components"], "risk_tier": [1]}
        ),
        "supplier": pd.DataFrame(
            {
                "supplier_id": [1],
                "supplier_name": ["Northwind Test"],
                "country_code": ["AA"],
                "category_code": ["C1"],
                "criticality_tier": ["critical"],
                "onboarded_date": [d("2023-01-01")],
                "status": ["active"],
            }
        ),
        "supplier_location": pd.DataFrame(
            {
                "location_id": [1],
                "supplier_id": [1],
                "country_code": ["AA"],
                "city": ["Testville"],
                "location_type": ["headquarters"],
            }
        ),
        "due_diligence_assessment": pd.DataFrame(
            {
                "assessment_id": [1, 2],
                "supplier_id": [1, 1],
                "due_date": [d("2024-01-31"), d("2025-01-31")],
                "completed_date": [d("2024-01-20"), pd.NaT],
                "expiry_date": [d("2025-01-20"), pd.NaT],
                "outcome": ["approved", None],
                "risk_rating": ["low", None],
            }
        ),
        "audit_event": pd.DataFrame(
            {
                "audit_id": [1],
                "supplier_id": [1],
                "audit_date": [d("2024-03-01")],
                "audit_type": ["onsite"],
                "outcome": ["major"],
            }
        ),
        "compliance_finding": pd.DataFrame(
            {
                "finding_id": [1, 2],
                "supplier_id": [1, 1],
                "audit_id": [1, None],
                "source": ["audit", "monitoring"],
                "severity": ["high", "low"],
                "finding_category": ["labor", "safety"],
                "identified_date": [d("2024-03-01"), d("2024-05-01")],
                "due_date": [d("2024-04-01"), d("2024-06-01")],
                "closed_date": [d("2024-03-25"), pd.NaT],
            }
        ),
        "corrective_action": pd.DataFrame(
            {
                "action_id": [1, 2],
                "finding_id": [1, 2],
                "opened_date": [d("2024-03-02"), d("2024-05-02")],
                "due_date": [d("2024-03-30"), d("2024-06-01")],
                "closed_date": [d("2024-03-25"), pd.NaT],
            }
        ),
        "purchase_order": pd.DataFrame(
            {
                "po_id": [1, 2, 3],
                "supplier_id": [1, 1, 1],
                "order_date": [d("2024-01-05"), d("2024-01-20"), d("2024-02-03")],
                "due_date": [d("2024-01-25"), d("2024-02-10"), d("2024-02-20")],
                "delivered_date": [d("2024-01-24"), d("2024-02-12"), pd.NaT],
                "amount_usd": [1000.0, 500.5, 250.0],
            }
        ),
        "supplier_performance": pd.DataFrame(
            {
                "supplier_id": [1, 1],
                "month_start": [d("2024-01-01"), d("2024-02-01")],
                "spend_usd": [1500.5, 250.0],
                "po_count": [2, 1],
                "delivered_po_count": [1, 1],
                "on_time_po_count": [1, 0],
                "otd_pct": [100.0, 0.0],
                "reject_rate": [0.01, 0.02],
            }
        ),
        "risk_assessment": pd.DataFrame(
            {
                "supplier_id": [1],
                "as_of_date": [d("2024-03-31")],
                "model_version": ["1.2"],
                "score": [30.0],
                "band": ["medium"],
                "band_raw": ["medium"],
                "findings_contribution": [10.0],
                "due_diligence_contribution": [5.0],
                "audit_remediation_contribution": [8.0],
                "operations_contribution": [4.0],
                "inherent_contribution": [3.0],
                "override_uplift": [0.0],
                "history_months": [3],
            }
        ),
        "risk_reason": pd.DataFrame(
            {
                "supplier_id": [1],
                "as_of_date": [d("2024-03-31")],
                "code": ["AUD-MAJOR"],
                "dimension": ["audit_remediation"],
                "detail": ["last audit major"],
            }
        ),
    }


def failed(report):
    return {(r.table, r.name) for r in report.failures}


def test_minimal_valid_dataset_passes_every_contract_and_reconciliation():
    report = rc.validate_risk_dataset(minimal_tables())
    assert report.passed, report.to_markdown()
    assert len(report.results) > 40


def test_orphan_corrective_action_is_caught():
    t = minimal_tables()
    t["corrective_action"].loc[0, "finding_id"] = 99
    f = failed(rc.validate_risk_dataset(t))
    assert ("corrective_action", "foreign_key_valid") in f
    assert ("compliance_finding", "finding_has_action") in f


def test_closed_before_identified_is_caught():
    t = minimal_tables()
    t["compliance_finding"].loc[0, "closed_date"] = d("2024-02-01")
    assert ("compliance_finding", "chronological_order") in failed(rc.validate_risk_dataset(t))


def test_delivery_before_order_is_caught():
    t = minimal_tables()
    t["purchase_order"].loc[0, "delivered_date"] = d("2024-01-01")
    assert ("purchase_order", "chronological_order") in failed(rc.validate_risk_dataset(t))


def test_spend_that_does_not_reconcile_is_caught():
    t = minimal_tables()
    t["supplier_performance"].loc[0, "spend_usd"] = 1400.0
    assert ("supplier_performance", "reconciliation") in failed(rc.validate_risk_dataset(t))


def test_score_decomposition_gap_is_caught():
    t = minimal_tables()
    t["risk_assessment"].loc[0, "score"] = 45.0
    assert ("risk_assessment", "reconciliation") in failed(rc.validate_risk_dataset(t))


def test_audit_finding_must_match_its_audit_date():
    t = minimal_tables()
    t["compliance_finding"].loc[0, "identified_date"] = d("2024-03-05")
    assert ("compliance_finding", "finding_matches_audit") in failed(rc.validate_risk_dataset(t))


def test_invalid_severity_and_band_are_caught():
    t = minimal_tables()
    t["compliance_finding"].loc[1, "severity"] = "severe"
    t["risk_assessment"].loc[0, "band"] = "extreme"
    f = failed(rc.validate_risk_dataset(t))
    assert ("compliance_finding", "allowed_values") in f and (
        "risk_assessment",
        "allowed_values",
    ) in f


def _section(text: str, table: str) -> str:
    m = re.search(rf"^### {table}\b(.*?)(?=^### |^## )", text, re.S | re.M)
    assert m, f"no dictionary section for {table}"
    return m.group(1)


def _contract_columns(c) -> set[str]:
    cols = set(c.primary_key) | set(c.required) | set(c.allowed)
    cols |= {fk.column for fk in c.foreign_keys} | {r.column for r in c.ranges}
    for a, b in c.chronological:
        cols |= {a, b}
    return cols


@pytest.mark.parametrize("contract", rc.CONTRACTS, ids=lambda c: c.name)
def test_contract_columns_are_documented_in_the_dictionary(contract):
    text = (PROJECT / "docs" / "data_dictionary.md").read_text(encoding="utf-8")
    section = _section(text, contract.name)
    missing = [c for c in _contract_columns(contract) if c not in section]
    assert not missing, f"{contract.name}: undocumented columns {missing}"


def test_fk_parents_all_have_contracts():
    names = {c.name for c in rc.CONTRACTS}
    for c in rc.CONTRACTS:
        for fk in c.foreign_keys:
            assert fk.parent_table in names
