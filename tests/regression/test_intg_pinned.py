"""SDL Integrity pinned aggregates (ADR-009): counts exact, money sums within 1e-6 relative.

Money sums use a relative tolerance because the Python 3.11 CI job installs numpy from the
requirements ranges and its float rounding can differ in the last cents (see 0.37.0).
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_integrity_build_pin", ROOT / "projects/05-sdl-integrity/src/generation/build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)

DEV_ROWS = {
    "dim_supplier": 22,
    "vendor_bank_account": 27,
    "vendor_change_event": 35,
    "purchase_order": 806,
    "approval": 1461,
    "goods_receipt": 848,
    "invoice": 2538,
    "payment": 389,
    "investigation_case": 12,
}


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    return bd.build("dev", out=tmp_path_factory.mktemp("intg_pin"))


def test_dev_row_counts_are_pinned(dev):
    _, result, _, _ = dev
    assert {n: len(result.tables[n]) for n in DEV_ROWS} == DEV_ROWS
    gt = result.ground_truth
    assert (len(gt["gt_scheme"]), len(gt["gt_document_label"])) == (28, 102)


def test_dev_money_sums_are_pinned(dev):
    _, result, _, _ = dev
    t = result.tables
    assert t["invoice"]["amount"].sum() == pytest.approx(9_619_670.24, rel=1e-6)
    assert t["purchase_order"]["po_amount"].sum() == pytest.approx(5_346_014.29, rel=1e-6)
    assert t["payment"]["amount"].sum() == pytest.approx(8_570_917.30, rel=1e-6)
    assert result.ground_truth["gt_scheme"]["exposure"].sum() == pytest.approx(269_014.58, rel=1e-6)
