"""SDL Integrity generator: contracts, reproducibility, process causality, schemes and leakage guards."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "05-sdl-integrity"
_spec = importlib.util.spec_from_file_location(
    "sdl_integrity_build_t", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
contracts = bd._load("contracts")


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("intg_dev")
    cfg, result, report, derived = bd.build("dev", out=out)
    return cfg, result, report, out


@pytest.fixture(scope="module")
def demo(intg_demo_build):
    cfg, result, report, derived, out = intg_demo_build
    return cfg, result, report, out


def _labelled(result, doc_type, cls=None):
    lab = result.ground_truth["gt_document_label"]
    lab = lab[lab["document_type"] == doc_type]
    if cls:
        lab = lab[lab["anomaly_class"] == cls]
    return set(lab["document_id"])


def test_dev_passes_every_contract(dev):
    _, _, report, _ = dev
    assert report.passed, [f.message for f in report.failures]
    assert len(report.results) >= 95


def test_demo_passes_every_contract_and_volume_target(demo):
    _, result, report, _ = demo
    assert report.passed, [f.message for f in report.failures]
    assert not report.warnings, [w.message for w in report.warnings]
    t = result.tables
    assert len(t["purchase_order"]) >= 80_000 and len(t["invoice"]) >= 250_000
    assert 20_000 <= len(t["payment"]) <= 31_250
    assert len(t["dim_supplier"]) >= 2_000


def test_files_are_written_with_ground_truth_in_its_own_folder(dev):
    out = dev[3]
    assert (out / "raw" / "invoice.parquet").is_file()
    assert (out / "ground_truth" / "gt_document_label.parquet").is_file()
    assert not (out / "raw" / "gt_document_label.parquet").exists()
    assert (out / "provenance.json").is_file()


def test_ground_truth_never_reaches_the_tables(dev):
    _, result, _, _ = dev
    assert not set(result.tables) & set(result.ground_truth)
    for name, df in result.tables.items():
        for c in df.columns:
            assert not c.lower().startswith(("gt_", "anomaly", "scheme", "label", "is_fraud")), (
                name,
                c,
            )


def test_same_seed_gives_identical_content_and_other_seed_differs(tmp_path):
    a = bd.build("dev", out=tmp_path / "a")[1]
    b = bd.build("dev", out=tmp_path / "b")[1]
    c = bd.build("dev", out=tmp_path / "c", seed=7)[1]
    assert a.provenance.content_hash() == b.provenance.content_hash()
    for name in a.tables:
        pd.testing.assert_frame_equal(a.tables[name], b.tables[name])
    assert a.provenance.content_hash() != c.provenance.content_hash()


def test_a_broken_payment_fails_the_contracts(dev):
    cfg, result, _, _ = dev
    t = {k: v.copy() for k, v in result.tables.items()}
    t["payment"].loc[0, "amount"] += 0.01
    report = contracts.validate_integrity_dataset(t, result.ground_truth, cfg)
    names = {f.name for f in report.failures}
    assert "payment_equals_invoices" in names


def test_normal_orders_are_approved_at_their_level(demo):
    cfg, result, _, _ = demo
    t = result.tables
    po, ap, emp = t["purchase_order"], t["approval"], t["dim_employee"]
    m = po.merge(ap[ap["document_type"] == "po"], left_on="po_id", right_on="document_id").merge(
        emp[["employee_id", "approval_level"]], left_on="approver_id", right_on="employee_id"
    )
    limits = [lv["max_amount"] for lv in cfg.raw["approval_levels"] if lv["max_amount"]]
    req = 1 + np.searchsorted(limits, m["po_amount"].to_numpy(), side="left")
    bypass = m["po_id"].isin(_labelled(result, "po", "approval_bypass"))
    assert (m.loc[~bypass, "approval_level"].to_numpy() == req[~bypass]).all()
    assert (m.loc[bypass, "approval_level"].to_numpy() < req[bypass]).all()
    self_appr = m["approver_id"] == m["requester_id"]
    assert self_appr.sum() > 0 and bypass[self_appr].all()


def test_normal_invoices_bill_what_was_received(demo):
    """Causal rule: invoiced follows received; deviations come from known causes only."""
    _, result, _, _ = demo
    t = result.tables
    inv = t["invoice"][t["invoice"]["po_id"].notna()].assign(po_id=lambda d: d["po_id"].astype(int))
    touched = {
        int(p) for p in inv.loc[inv["invoice_id"].isin(_labelled(result, "invoice")), "po_id"]
    } | _labelled(result, "po")
    inv = inv[~inv["po_id"].isin(touched)]
    invoiced = inv.groupby("po_id")["amount"].sum()
    received = t["goods_receipt"].groupby("po_id")["received_amount"].sum()
    ratio = (invoiced / received.reindex(invoiced.index)).dropna()
    # price noise 0.4% and 3% of invoices with a 2-6% surcharge: the ratio stays near 1
    assert ratio.median() == pytest.approx(1.0, abs=0.003)
    assert (ratio.between(0.97, 1.07)).mean() > 0.98


def test_schemes_are_visible_in_the_documents(demo):
    _, result, _, _ = demo
    inv = result.tables["invoice"]
    lab = result.ground_truth["gt_document_label"]
    # an exact duplicate shares supplier, number, amount and date with an earlier posting
    dup = inv[inv["invoice_id"].isin(_labelled(result, "invoice", "duplicate_exact"))]
    key = ["supplier_id", "invoice_number", "amount", "invoice_date"]
    counts = inv.groupby(key).size()
    assert (counts.reindex(pd.MultiIndex.from_frame(dup[key])) >= 2).all()
    # bank diversion: unapproved bank changes, each labelled
    ch = result.tables["vendor_change_event"]
    div = ch[ch["change_id"].isin(_labelled(result, "vendor_change", "bank_diversion"))]
    assert (
        len(div)
        and div["approved_by"].isna().all()
        and (div["change_type"] == "bank_account").all()
    )
    # ghost vendors bill without orders
    ghost_inv = inv[inv["invoice_id"].isin(_labelled(result, "invoice", "ghost_vendor"))]
    assert len(ghost_inv) and ghost_inv["po_id"].isna().all()
    # off-hours postings are at night or on a weekend, just below 10,000
    oh = inv[inv["invoice_id"].isin(_labelled(result, "invoice", "off_hours_posting"))]
    ts = oh["posted_ts"]
    assert ((ts.dt.hour >= 20) | (ts.dt.hour < 6) | (ts.dt.day_of_week >= 5)).all()
    assert oh["amount"].between(9000, 10000).all()
    assert set(lab["anomaly_class"]) == set(contracts.ANOMALY_CLASSES)


def test_benign_look_alikes_exist_and_are_not_labelled(demo):
    _, result, _, _ = demo
    t = result.tables
    labelled = _labelled(result, "invoice")
    inv = t["invoice"]
    rent_sup = t["dim_supplier"].loc[t["dim_supplier"]["category_id"] == 6, "supplier_id"]
    rent = inv[inv["supplier_id"].isin(rent_sup) & ~inv["invoice_id"].isin(labelled)]
    repeats = rent.groupby("supplier_id")["amount"].nunique()
    assert (repeats == 1).mean() > 0.9  # fixed monthly rent
    ch = t["vendor_change_event"]
    legit = ch[(ch["change_type"] == "bank_account") & ch["approved_by"].notna()]
    assert len(legit) > 50
    ts = inv.loc[~inv["invoice_id"].isin(labelled), "posted_ts"]
    assert (ts.dt.day_of_week >= 5).sum() > 100  # month-end weekend postings


def test_identifiers_do_not_reveal_injected_documents(demo):
    _, result, _, _ = demo
    inv = result.tables["invoice"]
    lab = inv["invoice_id"].isin(_labelled(result, "invoice"))
    # ids follow posting time, so injected invoices are spread over the id range
    assert inv["invoice_id"].is_monotonic_increasing
    assert inv["posted_ts"].is_monotonic_increasing
    q = inv.loc[lab, "invoice_id"].quantile([0.1, 0.9]) / len(inv)
    assert q.iloc[0] < 0.3 and q.iloc[1] > 0.7


def test_labelled_share_is_rare_and_exposure_positive_for_money_schemes(demo):
    _, result, _, _ = demo
    share = len(_labelled(result, "invoice")) / len(result.tables["invoice"])
    assert 0.01 < share < 0.03
    sc = result.ground_truth["gt_scheme"]
    money = sc[~sc["anomaly_class"].isin(["split_purchase", "approval_bypass"])]
    assert (money["exposure"] > 0).all()
    assert (
        sc.loc[sc["anomaly_class"].isin(["split_purchase", "approval_bypass"]), "exposure"] == 0
    ).all()


def test_cases_are_mostly_benign_and_find_some_schemes(demo):
    _, result, _, _ = demo
    cs = result.tables["investigation_case"]
    on_scheme = cs["document_id"].isin(_labelled(result, "invoice"))
    assert 0.10 < on_scheme.mean() < 0.20
    closed = cs[cs["closed_date"].notna()]
    assert (
        closed.loc[~closed["document_id"].isin(_labelled(result, "invoice")), "outcome"]
        == "no_issue"
    ).mean() > 0.8
    assert cs["closed_date"].isna().sum() > 0  # some cases still open at the end
