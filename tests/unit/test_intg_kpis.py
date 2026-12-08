"""SDL Integrity: the SQL rules and the KPI registry on a hand-built world (kpi_definitions.md 3-5, 10).

Every expected value below is worked out by hand from the fixture, not by running the code.
"""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "05-sdl-integrity"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


cur = _load("sdl_integrity_curated_u", PROJECT / "src/transformations/curated.py")
k = _load("sdl_integrity_kpis_u", PROJECT / "src/analytics/kpis.py")
T = pd.Timestamp


def _cfg():
    return load_config(
        ROOT / "configs/base.yaml", ROOT / "configs/environments/dev.yaml", PROJECT / "config.yaml"
    )


def world() -> dict[str, pd.DataFrame]:
    emp = pd.DataFrame(
        {
            "employee_id": [2, 3, 5, 7, 9],
            "employee_name": ["E2", "E3", "E5", "E7", "E9"],
            "role": ["approver", "approver", "ap_clerk", "requester", "analyst"],
            "department_id": [1, 1, 4, 1, 4],
            "approval_level": [1, 2, 0, 0, 0],
            "payroll_account": [f"ACCT-9000000{i}" for i in (2, 3, 5, 7, 9)],
        }
    )
    cat = pd.DataFrame(
        {
            "category_id": [1, 5],
            "category_name": ["Raw", "Services"],
            "is_goods": [True, False],
            "po_share": [1.0, 0.7],
            "recurring": ["none", "none"],
            "department_id": [1, 4],
        }
    )
    sup = pd.DataFrame(
        {
            "supplier_id": [3, 4, 6, 8],
            "supplier_name": ["S3", "S4", "S6", "S8"],
            "category_id": [1, 5, 1, 1],
            "region": "North",
            "onboarding_date": [T("2023-01-01"), T("2024-03-01"), T("2023-01-01"), T("2023-01-01")],
            "payment_terms_days": 30,
        }
    )
    po = pd.DataFrame(
        {
            "po_id": [1, 2, 3, 4, 5, 6, 7],
            "supplier_id": 3,
            "requester_id": 7,
            "buyer_id": 7,
            "department_id": 1,
            "category_id": 1,
            "po_date": [
                T(d)
                for d in (
                    "2024-03-01",
                    "2024-03-01",
                    "2024-03-04",
                    "2024-03-08",
                    "2024-03-06",
                    "2024-04-25",
                    "2024-03-01",
                )
            ],
            "po_amount": [1000.0, 500.0, 9200.0, 9500.0, 6500.0, 20000.0, 300.0],
        }
    )
    appr = pd.DataFrame(
        {
            "approval_id": range(1, 8),
            "document_type": "po",
            "document_id": range(1, 8),
            "approver_id": [2, 2, 2, 2, 2, 2, 7],  # PO 6 needs level 2; PO 7 self-approved
            "approval_ts": [T("2024-02-28")] * 7,
        }
    )
    rec = pd.DataFrame(
        {
            "receipt_id": [1, 2, 3],
            "po_id": [1, 2, 6],
            "receipt_date": [T("2024-03-10"), T("2024-03-20"), T("2024-05-01")],
            "received_amount": [1000.0, 500.0, 20000.0],
        }
    )
    rows = [  # id, supplier, po, number, invoice date, posted, amount, payment
        (1, 3, 1, "INV-000100", "2024-03-11", "2024-03-12 10:00", 600.00, 2),  # A matched
        (2, 3, 1, "INV-000101", "2024-03-14", "2024-03-15 10:00", 460.00, 2),  # B excess 60 < 100
        (3, 3, 1, "INV-000102", "2024-03-15", "2024-03-16 10:00", 200.00, 2),  # C price variance
        (4, 3, 2, "INV-000103", "2024-03-14", "2024-03-15 11:00", 500.00, None),  # D no receipt
        (5, 3, None, "INV-000200", "2024-04-02", "2024-04-03 10:00", 1234.56, None),  # E
        (6, 3, None, "INV 000200", "2024-04-02", "2024-04-10 10:00", 1234.56, None),  # F exact dup
        (7, 3, None, "INV-000200-1", "2024-04-05", "2024-04-12 10:00", 1234.56, None),  # G near dup
        (
            8,
            4,
            None,
            "A-1",
            "2024-04-12",
            "2024-04-13 11:00",
            9500.00,
            3,
        ),  # H new, Saturday, below limit
        (
            9,
            4,
            None,
            "A-2",
            "2024-06-28",
            "2024-07-01 09:00",
            100.00,
            3,
        ),  # I clean, paid to payroll acct
        (
            10,
            3,
            6,
            "INV-000300",
            "2024-05-01",
            "2024-05-02 10:00",
            20000.00,
            1,
        ),  # J PO over approver limit
        (
            11,
            8,
            None,
            "K-1",
            "2024-03-19",
            "2024-03-20 10:00",
            50.00,
            4,
        ),  # K paid to a shared account
    ]
    inv = pd.DataFrame(
        rows,
        columns=[
            "invoice_id",
            "supplier_id",
            "po_id",
            "invoice_number",
            "invoice_date",
            "posted_ts",
            "amount",
            "payment_id",
        ],
    )
    inv["invoice_date"] = pd.to_datetime(inv["invoice_date"])
    inv["posted_ts"] = pd.to_datetime(inv["posted_ts"])
    inv["due_date"] = inv["invoice_date"] + pd.Timedelta(days=30)
    inv["posted_by"] = 5
    inv["po_id"] = inv["po_id"].astype("Int64")
    inv["payment_id"] = inv["payment_id"].astype("Int64")
    acc = pd.DataFrame(
        {
            "bank_account_id": [1, 2, 3, 4, 5],
            "supplier_id": [3, 3, 4, 6, 8],
            "account_number": [
                "ACCT-10000001",
                "ACCT-10000002",
                "ACCT-90000007",
                "ACCT-10000006",
                "ACCT-10000006",
            ],
            "valid_from": [
                T("2023-01-01"),
                T("2024-05-01"),
                T("2024-03-01"),
                T("2023-01-01"),
                T("2023-01-01"),
            ],
            "valid_to": [T("2024-04-30"), pd.NaT, pd.NaT, pd.NaT, pd.NaT],
        }
    )
    pay = pd.DataFrame(
        {
            "payment_id": [1, 2, 3, 4],
            "supplier_id": [3, 3, 4, 8],
            "bank_account_id": [2, 1, 3, 5],
            "payment_date": [T("2024-05-10"), T("2024-04-26"), T("2024-07-26"), T("2024-03-29")],
            "amount": [20000.00, 1260.00, 9600.00, 50.00],
            "invoice_count": [1, 3, 2, 1],
            "released_by": 5,
        }
    )
    cases = pd.DataFrame(
        {
            "case_id": [1, 2],
            "document_type": "invoice",
            "document_id": [1, 6],
            "source": ["audit_sample", "hotline"],
            "opened_date": [T("2024-04-01"), T("2024-05-01")],
            "closed_date": [T("2024-04-11"), pd.NaT],
            "outcome": ["no_issue", None],
            "analyst_id": 9,
        }
    )
    return {
        "dim_employee": emp,
        "dim_category": cat,
        "dim_supplier": sup,
        "purchase_order": po,
        "approval": appr,
        "goods_receipt": rec,
        "invoice": inv,
        "vendor_bank_account": acc,
        "payment": pay,
        "investigation_case": cases,
    }


@pytest.fixture(scope="module")
def curated():
    return cur.build_curated(world(), _cfg())


def _rules(curated, doc_type):
    a = curated["alert"]
    a = a[a["document_type"] == doc_type]
    return {(r, int(d)) for r, d in zip(a["rule_id"], a["document_id"], strict=True)}


def test_three_way_match_follows_the_worked_example(curated):
    m = curated["invoice_match"].set_index("invoice_id")
    assert m.loc[[1, 2, 3, 4, 10], "match_status"].tolist() == [
        "matched",
        "matched",
        "price_variance",
        "no_receipt",
        "matched",
    ]
    assert m.loc[2, "excess"] == pytest.approx(60.0) and m.loc[3, "excess"] == pytest.approx(260.0)
    assert (m.loc[[5, 6, 7, 8, 9, 11], "match_status"] == "no_po").all()


def test_invoice_rules_fire_exactly_where_expected(curated):
    assert _rules(curated, "invoice") == {
        ("R06", 3), ("R07", 4), ("R01", 6), ("R02", 7), ("R10", 8), ("R11", 8), ("R12", 8),
    }  # fmt: skip


def test_po_rules_split_limit_and_self_approval(curated):
    assert _rules(curated, "po") == {("R03", 3), ("R03", 4), ("R04", 6), ("R04", 7), ("R05", 7)}


def test_payment_rules_bank_change_and_shared_accounts(curated):
    assert _rules(curated, "payment") == {("R08", 1), ("R09", 3), ("R09", 4)}


def test_invoices_inherit_po_and_payment_hits_and_get_their_tier(curated):
    r = curated["invoice_risk"].set_index("invoice_id")
    assert r.loc[8, "rule_ids"] == "R09 R10 R11 R12" and r.loc[8, "rule_score"] == 6
    assert r.loc[10, "rule_ids"] == "R04 R08" and r.loc[10, "risk_tier"] == "high"
    assert r.loc[[1, 2, 5, 9, 11], "risk_tier"].tolist() == ["none", "none", "none", "high", "high"]
    assert r.loc[[3, 4, 7], "risk_tier"].tolist() == ["medium"] * 3
    assert r.loc[6, "risk_tier"] == "high"


def test_payment_and_po_roll_ups(curated):
    p = curated["payment_risk"].set_index("payment_id")["is_high_risk"]
    assert p.to_dict() == {1: True, 2: False, 3: True, 4: True}
    po = curated["po_risk"].set_index("po_id")["has_policy_exception"]
    assert po[po].index.tolist() == [3, 4, 6, 7]


def test_kpis_on_the_fixture(curated):
    v = k.compute_all(curated)
    assert v["invoice_count"] == 11 and v["alert_count"] == 15
    assert v["duplicate_invoice_alerts"] == 2
    assert v["alerted_invoice_count"] == 8  # 11 invoices but A, B and E
    assert v["alert_rate"] == pytest.approx(8 / 11)
    assert v["unmatched_invoice_value"] == pytest.approx(700.0)  # C 200 + D 500
    assert v["unmatched_invoice_rate"] == pytest.approx(700.0 / 21760.0)  # PO invoices: A B C D J
    assert v["policy_exception_rate"] == pytest.approx(4 / 7)
    assert v["high_risk_payment_exposure"] == pytest.approx(20000 + 9600 + 50)
    assert v["cases_opened"] == 2 and v["investigation_backlog"] == 1
    assert v["exception_resolution_time"] == pytest.approx(10.0)
    assert v["case_finding_rate"] == 0.0
    assert pd.isna(v["model_precision"])  # no evaluation table, no method


def test_month_selection_and_backlog_as_of_month_end(curated):
    april, may = k.compute_all(curated, month=202404), k.compute_all(curated, month=202405)
    assert april["invoice_count"] == 4  # E F G H
    assert april["investigation_backlog"] == 0 and may["investigation_backlog"] == 1
    assert april["exception_resolution_time"] == pytest.approx(10.0)
    assert pd.isna(may["exception_resolution_time"])  # nothing closed in May
    assert k.compute_all(curated, supplier=4)["invoice_count"] == 2


def test_model_kpis_follow_the_worked_example(curated):
    c = dict(curated)
    c["model_evaluation"] = pd.DataFrame(
        [
            {
                "method": "iforest",
                "split": "test",
                "tp": 2,
                "fp": 3,
                "tn": 93,
                "fn": 2,
                "exposure_flagged": 30.0,
                "exposure_total": 120.0,
            }
        ]
    )
    v = k.compute_all(c, method="iforest", split="test")
    assert v["model_precision"] == pytest.approx(0.4)
    assert v["model_recall"] == pytest.approx(0.5)
    assert v["false_positive_rate"] == pytest.approx(3 / 96)
    assert v["exposure_capture"] == pytest.approx(0.25)
    assert pd.isna(k.compute_all(c, method="iforest", month=202404)["model_precision"])


def test_registry_is_documented_and_the_catalog_is_current():
    reg = k.build_registry()
    assert len(reg) == 21 and not reg.undocumented()
    committed = (PROJECT / "docs" / "kpi_catalog.md").read_text(encoding="utf-8")
    assert committed.strip() == k.render_catalog().strip()
    assert "Synthetic" in committed and "suspicion" in committed
