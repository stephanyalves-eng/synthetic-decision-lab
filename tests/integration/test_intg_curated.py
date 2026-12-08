"""SDL Integrity curated layer: an independent pandas rebuild of the match, every rule and the KPIs."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "05-sdl-integrity"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bd = _load("sdl_integrity_build_c", PROJECT / "src/generation/build_dataset.py")
kp = _load("sdl_integrity_kpis_c", PROJECT / "src/analytics/kpis.py")
contracts = bd._load("contracts")


@pytest.fixture(scope="module")
def demo(intg_demo_build):
    cfg, result, report, curated, _ = intg_demo_build
    return cfg, result.tables, curated, report


def _norm(s: pd.Series) -> pd.Series:
    return s.str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)


def rebuild(cfg, t) -> dict[str, set]:
    """Every rule from the raw tables, written from kpi_definitions.md without the SQL."""
    det = cfg.raw["detection"]
    limits = [lv["max_amount"] for lv in cfg.raw["approval_levels"] if lv["max_amount"]]
    inv = t["invoice"].copy()
    inv["cents"] = np.round(inv["amount"] * 100).astype(np.int64)
    inv["norm"] = _norm(inv["invoice_number"])
    inv["pdate"] = inv["posted_ts"].dt.normalize()
    inv = inv.sort_values(["posted_ts", "invoice_id"]).reset_index(drop=True)
    inv["order"] = np.arange(len(inv))
    out: dict[str, set] = {}
    out["R01"] = set(
        inv.loc[inv.duplicated(["supplier_id", "norm", "cents", "invoice_date"]), "invoice_id"]
    )
    pairs = inv.merge(inv, on=["supplier_id", "cents"], suffixes=("", "_j"))
    pairs = pairs[
        (pairs["order_j"] < pairs["order"])
        & (pairs["norm_j"] != pairs["norm"])
        & (
            (pairs["invoice_date"] - pairs["invoice_date_j"]).abs().dt.days
            <= det["duplicate_window_days"]
        )
    ]
    out["R02"] = set(pairs["invoice_id"]) - out["R01"]
    # three-way match
    po_inv = inv[inv["po_id"].notna()].copy()
    po_inv["po_id"] = po_inv["po_id"].astype(int)
    po_inv["cum"] = po_inv.groupby("po_id")["amount"].cumsum()
    rec = t["goods_receipt"]
    m = po_inv[["invoice_id", "po_id", "pdate"]].merge(rec, on="po_id", how="left")
    m = m[m["receipt_date"] <= m["pdate"]]
    received = m.groupby("invoice_id")["received_amount"].sum()
    po_inv["received"] = po_inv["invoice_id"].map(received).fillna(0.0)
    po_inv["excess"] = po_inv["cum"] - po_inv["received"]
    no_rec = po_inv["received"].round(2) == 0
    var = (
        ~no_rec
        & (po_inv["excess"].round(2) > det["price_tolerance"] * po_inv["received"].round(2))
        & (po_inv["excess"].round(2) >= det["price_tolerance_min_cu"])
    )
    out["R06"], out["R07"] = (
        set(po_inv.loc[var, "invoice_id"]),
        set(po_inv.loc[no_rec, "invoice_id"]),
    )
    # POs
    po = t["purchase_order"].merge(
        t["approval"].query("document_type == 'po'")[["document_id", "approver_id"]],
        left_on="po_id",
        right_on="document_id",
    )
    lvl = t["dim_employee"].set_index("employee_id")["approval_level"]
    po["approver_level"] = po["approver_id"].map(lvl).fillna(0)
    po["required"] = 1 + np.searchsorted(limits, po["po_amount"].to_numpy(), side="left")
    out["R04"] = set(po.loc[po["approver_level"] < po["required"], "po_id"])
    out["R05"] = set(po.loc[po["approver_id"] == po["requester_id"], "po_id"])
    bands = []
    for i, lim in enumerate(limits, start=1):
        b = po[(po["po_amount"] >= det["split_min_share_of_limit"] * lim) & (po["po_amount"] < lim)]
        bands.append(b.assign(band=i))
    b = pd.concat(bands)
    bp = b.merge(b, on=["requester_id", "supplier_id", "band"], suffixes=("", "_j"))
    bp = bp[
        (bp["po_id"] != bp["po_id_j"])
        & ((bp["po_date"] - bp["po_date_j"]).abs().dt.days <= det["split_window_days"])
    ]
    out["R03"] = set(bp["po_id"])
    # payments
    acc = t["vendor_bank_account"]
    pay = t["payment"].merge(
        acc[["bank_account_id", "account_number", "valid_from"]], on="bank_account_id"
    )
    first = acc.groupby("supplier_id")["valid_from"].min()
    recent = (pay["payment_date"] - pay["valid_from"]).dt.days <= det["bank_change_window_days"]
    out["R08"] = set(
        pay.loc[recent & (pay["valid_from"] > pay["supplier_id"].map(first)), "payment_id"]
    )
    owners = acc.groupby("account_number")["supplier_id"].nunique()
    shared = pay["account_number"].map(owners) > 1
    payroll = pay["account_number"].isin(set(t["dim_employee"]["payroll_account"]))
    out["R09"] = set(pay.loc[shared | payroll, "payment_id"])
    # non-PO invoice rules
    nonpo = inv[inv["po_id"].isna()].merge(
        t["dim_supplier"][["supplier_id", "onboarding_date"]], on="supplier_id"
    )
    out["R10"] = set(
        nonpo.loc[
            (nonpo["pdate"] - nonpo["onboarding_date"]).dt.days < det["new_vendor_days"],
            "invoice_id",
        ]
    )
    h, dow = nonpo["posted_ts"].dt.hour, nonpo["posted_ts"].dt.day_of_week
    oh = det["off_hours"]
    out["R11"] = set(nonpo.loc[(h >= oh["start"]) | (h < oh["end"]) | (dow >= 5), "invoice_id"])
    lo, hi = det["threshold_band"]
    out["R12"] = set(
        nonpo.loc[
            (nonpo["amount"] >= lo * limits[0]) & (nonpo["amount"] < hi * limits[0]), "invoice_id"
        ]
    )
    return out


def test_every_rule_matches_an_independent_rebuild(demo):
    cfg, t, curated, _ = demo
    expected = rebuild(cfg, t)
    a = curated["alert"]
    for rule, ids in expected.items():
        got = set(a.loc[a["rule_id"] == rule, "document_id"].astype(int))
        assert got == ids, (rule, len(got), len(ids), sorted(got ^ ids)[:5])
        assert len(ids) > 0, rule


def test_match_status_matches_the_rebuild(demo):
    cfg, t, curated, _ = demo
    exp = rebuild(cfg, t)
    m = curated["invoice_match"]
    assert set(m.loc[m["match_status"] == "price_variance", "invoice_id"]) == exp["R06"]
    assert set(m.loc[m["match_status"] == "no_receipt", "invoice_id"]) == exp["R07"]
    assert (m["match_status"] == "no_po").sum() == t["invoice"]["po_id"].isna().sum()


def test_invoice_hits_inherit_po_and_payment_alerts(demo):
    _, t, curated, _ = demo
    a, inv = curated["alert"], t["invoice"]
    own = a[a["document_type"] == "invoice"][["document_id", "rule_id"]].rename(
        columns={"document_id": "invoice_id"}
    )
    po_a = a[a["document_type"] == "po"].merge(
        inv[["invoice_id", "po_id"]].dropna(), left_on="document_id", right_on="po_id"
    )
    pay_a = a[a["document_type"] == "payment"].merge(
        inv[["invoice_id", "payment_id"]].dropna(), left_on="document_id", right_on="payment_id"
    )
    exp = pd.concat(
        [own, po_a[["invoice_id", "rule_id"]], pay_a[["invoice_id", "rule_id"]]]
    ).drop_duplicates()
    got = curated["invoice_rule_hit"]
    assert set(map(tuple, exp.astype({"invoice_id": int}).to_numpy())) == set(
        map(tuple, got.to_numpy())
    )


def test_yearly_kpis_match_a_rebuild_from_raw(demo):
    _, t, curated, _ = demo
    inv = t["invoice"]
    year = inv["posted_ts"].dt.year
    for y in (2024, 2025):
        v = kp.compute_all(curated, year=y)
        assert v["invoice_count"] == (year == y).sum()
        assert v["invoice_value"] == pytest.approx(inv.loc[year == y, "amount"].sum(), rel=1e-9)
        p = t["payment"]
        assert v["payment_value"] == pytest.approx(
            p.loc[p["payment_date"].dt.year == y, "amount"].sum(), rel=1e-9
        )
        assert v["po_count"] == (t["purchase_order"]["po_date"].dt.year == y).sum()
    whole = kp.compute_all(curated)
    parts = [kp.compute_all(curated, year=y) for y in (2024, 2025)]
    for key in (
        "invoice_count",
        "alert_count",
        "alerted_invoice_value",
        "unmatched_invoice_value",
        "high_risk_payment_exposure",
        "cases_opened",
    ):
        assert whole[key] == pytest.approx(sum(p[key] for p in parts), rel=1e-9)
    by_cat = kp.compute_by_category(curated)
    assert by_cat["invoice_value"].sum() == pytest.approx(whole["invoice_value"], rel=1e-9)


def test_backlog_matches_a_rebuild(demo):
    _, t, curated, _ = demo
    cs = t["investigation_case"]
    for month in (202406, 202412, 202512):
        end = pd.Period(f"{month // 100}-{month % 100:02d}", "M").end_time.normalize()
        exp = (
            (cs["opened_date"] <= end) & (cs["closed_date"].isna() | (cs["closed_date"] > end))
        ).sum()
        assert kp.compute_all(curated, month=month)["investigation_backlog"] == exp


def test_curated_checks_pass_and_a_broken_table_fails(demo):
    cfg, t, curated, report = demo
    assert report.passed, [f.message for f in report.failures]
    broken = dict(curated)
    broken["invoice_match"] = curated["invoice_match"].iloc[1:]
    names = {r.name for r in contracts.curated_checks(t, broken, cfg) if not r.passed}
    assert {"one_row_per_invoice", "match_amount_reconciles"} <= names
    broken = dict(curated)
    broken["invoice_features"] = curated["invoice_features"].assign(rule_score=1)
    names = {r.name for r in contracts.curated_checks(t, broken, cfg) if not r.passed}
    assert "features_without_labels_or_alerts" in names
