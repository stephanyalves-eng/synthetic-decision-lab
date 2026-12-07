"""SDL Control KPIs against a hand-computed fixture, registry hygiene and the catalog."""

import importlib.util
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "03-sdl-control"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


k = _load("sdl_control_kpis_t", PROJECT / "src" / "analytics" / "kpis.py")


def fixture() -> dict[str, pd.DataFrame]:
    # PO A (lines 1, 2), PO B (lines 3, 4), PO C (lines 5 to 7); supplier 1 for A and B, 2 for C.
    po = pd.DataFrame(
        {
            "po_id": [1, 1, 2, 2, 3, 3, 3],
            "line_no": [1, 2, 1, 2, 1, 2, 3],
            "supplier_id": [1, 1, 1, 1, 2, 2, 2],
            "warehouse_id": [1, 1, 1, 1, 2, 2, 2],
            "category": ["X", "X", "X", "X", "Y", "Y", "Y"],
            "year_month": ["2025-01"] * 7,
            "in_scope": [True] * 7,
            "is_received": [True] * 7,
            "lead_time_days": [10, 11, 12, 14, 10, 10, 10],
            "is_on_time": [True, False, True, True, True, True, True],
            "is_in_full": [True, True, False, True, True, True, True],
            "ordered_qty": [100, 100, 100, 100, 50, 50, 50],
            "received_qty": [100, 100, 80, 100, 50, 50, 50],
        }
    )
    po["is_otif"] = po["is_on_time"] & po["is_in_full"]
    po["qty_within_order"] = po[["ordered_qty", "received_qty"]].min(axis=1)
    # an out-of-scope line and an unreceived late line that must not leak into January
    extra = po.iloc[[0]].assign(year_month="2025-02", po_id=9)
    po = pd.concat([po, extra], ignore_index=True)
    po.loc[po.index[-1], "is_on_time"] = False
    po["is_otif"] = po["is_on_time"] & po["is_in_full"]
    ship = pd.DataFrame(
        {
            "supplier_id": [1, 1, 2, 2],
            "warehouse_id": [1, 1, 2, 2],
            "year_month": ["2025-01"] * 4,
            "is_arrived": [True] * 4,
            "is_delayed": [True, False, False, False],
            "has_exception": [True, True, False, False],
        }
    )
    sales = pd.DataFrame(
        {
            "sales_order_id": [1, 1, 2],
            "supplier_id": [1, 1, 2],
            "warehouse_id": [1, 1, 2],
            "category": ["X", "X", "Y"],
            "year_month": ["2025-01"] * 3,
            "ordered_qty": [100, 50, 10],
            "filled_qty": [100, 30, 0],
            "backordered_qty": [0, 20, 5],
            "cancelled_qty": [0, 0, 5],
            "is_line_filled": [True, False, False],
        }
    )
    inv = pd.DataFrame(
        {
            "supplier_id": [1, 1, 2],
            "warehouse_id": [1, 1, 2],
            "category": ["X", "X", "Y"],
            "year_month": ["2025-01"] * 3,
            "has_full_trailing": [True, True, False],
            "demand_28d": [56, 0, 80],
            "on_hand_qty": [40, 10, 5],
            "on_hand_value": [400.0, 200.0, 0.0],
            "cogs_value": [100.0, 50.0, 0.0],
            "stockout_days": [2, 1, 0],
            "is_live": [True, True, False],
        }
    )
    return {"po_line_fact": po, "shipment_fact": ship, "sales_line_fact": sales, "sku_dc_week": inv}


def val(key, **sel):
    c = fixture()
    return {kp.key: kp.compute(k.select(c, **sel)) for kp in k.build_registry()}[key]


def test_inbound_kpis_match_the_hand_computation():
    # 7 lines in January, 5 on time and in full (lines 1, 4, 5, 6, 7); POs 1 and 2 fail, PO 3 passes
    assert val("otif_line", month="2025-01") == pytest.approx(5 / 7)
    assert val("otif_order", month="2025-01") == pytest.approx(1 / 3)
    assert val("on_time_rate", month="2025-01") == pytest.approx(6 / 7)
    assert val("in_full_rate", month="2025-01") == pytest.approx(6 / 7)
    assert val("supplier_fill_qty", month="2025-01") == pytest.approx(530 / 550)
    assert val("lead_time_days", month="2025-01") == pytest.approx(77 / 7)
    # sorted lead times 10 10 10 10 11 12 14: P90 at position 5.4 -> 12 + 0.4 x 2
    assert val("lead_time_p90_days", month="2025-01") == pytest.approx(12.8)


def test_otif_never_above_on_time_or_in_full_and_late_line_stays_in_its_month():
    for m in ("2025-01", "2025-02"):
        assert val("otif_line", month=m) <= val("on_time_rate", month=m)
        assert val("otif_line", month=m) <= val("in_full_rate", month=m)
    assert val("otif_line", month="2025-02") == 0.0  # the late line is February's, not January's


def test_lead_time_variability_weights_suppliers_and_needs_enough_lines():
    c = fixture()
    # default minimum of 10 received lines: nobody qualifies
    assert math.isnan(k.lead_time_cv(k.select(c, month="2025-01")))
    sel = k.select(c, month="2025-01", min_lead_lines=3)
    # supplier 1: lead times 10, 11, 12, 14 (mean 11.75, sample std 1.707825); supplier 2: constant
    cv1 = math.sqrt(8.75 / 3) / 11.75
    assert k.lead_time_cv(sel) == pytest.approx(4 * cv1 / 7)
    only2 = k.select(c, month="2025-01", supplier=2, min_lead_lines=3)
    assert k.lead_time_cv(only2) == 0.0


def test_shipment_kpis_and_category_selection():
    assert val("delayed_shipment_rate", month="2025-01") == pytest.approx(0.25)
    assert val("exception_rate", month="2025-01") == pytest.approx(0.5)
    assert math.isnan(val("delayed_shipment_rate", month="2025-01", category="X"))
    assert val("exception_rate", month="2025-01", supplier=2) == 0.0


def test_outbound_kpis_and_the_fill_backorder_cancel_identity():
    fill, back, canc = (
        val(x, month="2025-01") for x in ("fill_rate_unit", "backorder_rate", "cancelled_rate")
    )
    assert fill == pytest.approx(130 / 160)
    assert back == pytest.approx(25 / 160)
    assert canc == pytest.approx(5 / 160)
    assert fill + back + canc == pytest.approx(1.0)
    assert val("fill_rate_line", month="2025-01") == pytest.approx(1 / 3)
    assert val("perfect_order_rate", month="2025-01") == 0.0
    assert val("perfect_order_rate", month="2025-01", warehouse=1) == 0.0


def test_inventory_kpis():
    # only row 1 qualifies for days of supply: 40 on hand over 56 / 28 = 2 per day
    assert val("days_of_supply", month="2025-01") == pytest.approx(20.0)
    assert val("inventory_turnover", month="2025-01") == pytest.approx(150 * 365 / (7 * 600))
    assert val("stockout_rate", month="2025-01") == pytest.approx(3 / 14)


def test_ratios_of_sums_not_averages_of_ratios():
    # supplier 1: 3 of 4 lines on time; supplier 2: 3 of 3. Pooled 6/7, not (0.75 + 1) / 2.
    assert val("on_time_rate", month="2025-01") == pytest.approx(6 / 7)
    assert val("on_time_rate", month="2025-01") != pytest.approx((0.75 + 1.0) / 2)
    # the parts add up to the whole: on-time lines of the two suppliers
    n1 = val("on_time_rate", month="2025-01", supplier=1) * 4
    n2 = val("on_time_rate", month="2025-01", supplier=2) * 3
    assert (n1 + n2) / 7 == pytest.approx(val("on_time_rate", month="2025-01"))


def test_empty_selection_gives_nan_not_an_error():
    for kp in k.build_registry():
        assert math.isnan(kp.compute(k.select(fixture(), month="2030-01")))


def test_registry_is_documented_and_unique():
    reg = k.build_registry()
    assert len(reg) == 21
    assert reg.undocumented() == []
    keys = [kp.key for kp in reg]
    assert len(set(keys)) == len(keys)
    assert {kp.display_folder for kp in reg} == {"Inbound", "Outbound", "Inventory"}


def test_constants_follow_the_config():
    cfg = load_config(
        ROOT / "configs/base.yaml", ROOT / "configs/environments/demo.yaml", PROJECT / "config.yaml"
    )
    assert cfg.raw["kpi"]["lead_time_min_orders"] == k.LEAD_TIME_MIN_LINES
    assert cfg.raw["kpi"]["dos_trailing_days"] == k.TRAILING_DAYS


def test_catalog_mentions_every_kpi_and_is_labelled_synthetic():
    md = k.render_catalog()
    assert "Synthetic data" in md or "synthetic" in md.lower()
    for kp in k.build_registry():
        assert kp.name in md


def test_committed_catalog_equals_a_fresh_render():
    committed = (PROJECT / "docs" / "kpi_catalog.md").read_text(encoding="utf-8")
    assert committed.strip() == k.render_catalog().strip()
