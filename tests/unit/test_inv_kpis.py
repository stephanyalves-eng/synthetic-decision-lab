"""SDL Inventory KPIs against hand-computed values on a tiny fixture."""

import importlib.util
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_inv_kpis_unit", ROOT / "projects/07-sdl-inventory/src/analytics/kpis.py"
)
kp = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = kp
_spec.loader.exec_module(kp)

W1, W2 = pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-08")


def _pw():
    rows = [
        # pos, week, dem, ful, lost, stockout, lost_margin, cons_cost, avg_inv, end_inv, excess, slow, carry
        (1, W1, 10, 8, 2, 1, 4.0, 80.0, 100.0, 90.0, 10.0, 0.0, 1.0),
        (2, W1, 5, 5, 0, 0, 0.0, 50.0, 200.0, 180.0, 0.0, 20.0, 2.0),
        (1, W2, 10, 10, 0, 0, 0.0, 100.0, 120.0, 110.0, 30.0, 0.0, 1.5),
        (2, W2, 0, 0, 0, 0, 0.0, 0.0, 200.0, 200.0, 0.0, 40.0, 2.0),
    ]
    cols = [
        "position_id", "week_start", "units_demanded", "units_fulfilled", "units_lost",
        "stockout_week", "lost_margin", "consumption_cost", "avg_inventory_value",
        "end_inventory_value", "excess_value", "slow_moving_value", "carrying_cost",
    ]  # fmt: skip
    df = pd.DataFrame(rows, columns=cols)
    df["period_key"] = 202401
    for c in ("warehouse_id", "category_id", "supplier_id", "policy_id"):
        df[c] = 1
    df["abc_class"], df["xyz_class"], df["segment_id"] = "A", "X", "AX"
    return df


def _of():
    df = pd.DataFrame(
        {
            "order_id": [1, 2, 3, 4],
            "received_flag": [1, 1, 1, 0],
            "lead_time_days": [10.0, 14.0, 12.0, math.nan],
            "delay_days": [2.0, -1.0, 0.0, math.nan],
            "on_time_flag": [0, 1, 1, 0],
            "in_full_flag": [1, 1, 0, 0],
            "otif_flag": [0, 1, 0, 0],
            "order_cost": [50.0, 50.0, 50.0, 50.0],
            "spend": [100.0, 200.0, 300.0, 0.0],
            "price_variance": [1.0, -2.0, 0.5, 0.0],
        }
    )
    df["period_key"] = 202401
    for c in ("warehouse_id", "category_id", "supplier_id", "policy_id"):
        df[c] = 1
    df["abc_class"], df["xyz_class"], df["segment_id"] = "A", "X", "AX"
    return df


@pytest.fixture(scope="module")
def vals():
    return kp.compute_all({"position_week": _pw(), "order_fact": _of()})


def test_registry_has_27_unique_kpis_with_definitions():
    reg = list(kp.build_registry())
    assert len(reg) == 27 and len({k.key for k in reg}) == 27
    assert all(k.definition and k.formula and k.unit for k in reg)


def test_flow_kpis_are_ratios_of_sums(vals):
    assert vals["units_demanded"] == 25 and vals["units_lost"] == 2
    assert vals["service_level"] == pytest.approx(23 / 25)
    assert vals["stockout_frequency"] == pytest.approx(1 / 4)
    assert vals["consumption_cost"] == 230.0 and vals["lost_margin"] == 4.0
    # average inventory value: sum(avg) / distinct weeks = 620 / 2
    assert vals["average_inventory_value"] == pytest.approx(310.0)
    assert vals["inventory_turnover"] == pytest.approx(52 * 230 / 620)
    assert vals["days_of_inventory"] == pytest.approx(7 * 620 / 230)
    assert vals["inventory_turnover"] * vals["days_of_inventory"] == pytest.approx(364)
    assert vals["carrying_cost"] == pytest.approx(6.5)


def test_stock_kpis_are_snapshots_of_the_last_week(vals):
    assert vals["inventory_value"] == 310.0 and vals["active_positions"] == 2
    assert vals["excess_inventory"] == 30.0 and vals["slow_moving_inventory"] == 40.0
    assert vals["working_capital_exposure"] == 70.0
    assert vals["exposure_share"] == pytest.approx(70 / 310)


def test_order_kpis(vals):
    assert vals["orders_placed"] == 4 and vals["orders_received"] == 3
    assert vals["ordering_cost"] == 200.0 and vals["procurement_spend"] == 600.0
    assert vals["purchase_price_variance"] == pytest.approx(-0.5)
    assert vals["on_time_rate"] == pytest.approx(2 / 3)
    assert vals["in_full_rate"] == pytest.approx(2 / 3)
    assert vals["otif_rate"] == pytest.approx(1 / 3)
    assert vals["average_lead_time"] == pytest.approx(12.0)
    assert vals["lead_time_std_dev"] == pytest.approx(math.sqrt(8 / 3))  # population sd
    assert vals["average_delay_vs_quote"] == pytest.approx(1 / 3)


def test_selection_by_week_and_filters_gives_blank_not_zero():
    cur = {"position_week": _pw(), "order_fact": _of()}
    empty = kp.compute_all(cur, warehouse=99)
    assert math.isnan(empty["service_level"]) and math.isnan(empty["lead_time_std_dev"])
    assert empty["units_demanded"] == 0
    only = kp.compute_all(cur, segment="AX")
    assert only["units_demanded"] == 25


def test_parts_add_up_to_the_whole():
    pw = _pw()
    pw.loc[pw["position_id"] == 2, "warehouse_id"] = 2
    cur = {"position_week": pw, "order_fact": _of()}
    whole = kp.compute_all(cur)
    parts = [kp.compute_all(cur, warehouse=w) for w in (1, 2)]
    for key in ("units_demanded", "consumption_cost", "inventory_value", "excess_inventory"):
        assert sum(p[key] for p in parts) == pytest.approx(whole[key])
