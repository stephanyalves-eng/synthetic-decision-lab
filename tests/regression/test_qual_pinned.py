"""SDL Quality pinned aggregates (ADR-009): counts exact, value sums within 1e-6 relative."""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_quality_build_pin", ROOT / "projects/06-sdl-quality/src/generation/build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)

DEV_ROWS = {
    "specification": 12,
    "production_batch": 300,
    "parameter_reading": 1200,
    "measurement": 4800,
    "inspection": 300,
    "defect_event": 184,
    "calibration_event": 32,
}


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    return bd.build("dev", out=tmp_path_factory.mktemp("qual_pin"))


def test_dev_row_counts_are_pinned(dev):
    _, result, _, _ = dev
    assert {n: len(result.tables[n]) for n in DEV_ROWS} == DEV_ROWS
    gt = result.ground_truth
    assert (len(gt["gt_special_cause"]), len(gt["gt_batch_label"])) == (12, 236)


def test_dev_sums_are_pinned(dev):
    _, result, _, _ = dev
    t = result.tables
    assert t["production_batch"]["quantity_produced"].sum() == 120_753
    assert t["defect_event"]["units_affected"].sum() == 2_085
    assert t["defect_event"]["units_returned"].sum() == 57
    assert t["measurement"]["value"].sum() == pytest.approx(241_635.45694, rel=1e-6)
