"""SDL Control regression pins: seed-stream aggregates of the dev dataset.

These are aggregates, not byte hashes (ADR-009). A change means the generator or its config
changed: re-pin deliberately and record why in CHANGELOG.md. Demo aggregates are pinned in
tests/integration/test_control_generator.py (they need the 2-minute demo build).
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_control_pinned_build",
    ROOT / "projects/03-sdl-control/src/generation/build_dataset.py",
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    return bd.build("dev", out=tmp_path_factory.mktemp("control_pin"))[1].tables


def test_dev_row_counts_are_pinned(dev):
    assert {k: len(v) for k, v in dev.items()} == {
        "dim_calendar": 454,
        "dim_supplier": 5,
        "dim_warehouse": 4,
        "dim_sku": 30,
        "dim_sku_dc": 30,
        "purchase_order": 1925,
        "purchase_order_line": 2933,
        "shipment": 1925,
        "shipment_event": 3880,
        "sales_order": 1762,
        "sales_order_line": 4723,
        "inventory_ledger": 7796,
        "inventory_snapshot": 1560,
        "demand_history": 1555,
    }


def test_dev_quantity_aggregates_are_pinned(dev):
    pol, sol = dev["purchase_order_line"], dev["sales_order_line"]
    assert int(pol["ordered_qty"].sum()) == 101857
    assert int(pol["received_qty"].sum()) == 99106
    assert int(sol["ordered_qty"].sum()) == 99049
    assert int(sol["filled_qty_first_pass"].sum()) == 93246
    assert int(sol["backordered_qty"].sum()) == 5803
    assert int(sol["cancelled_qty"].sum()) == 0
    assert int(dev["inventory_snapshot"]["on_hand_qty"].sum()) == 202928
