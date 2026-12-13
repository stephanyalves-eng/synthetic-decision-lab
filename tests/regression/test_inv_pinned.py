"""SDL Inventory pinned aggregates (dev build, seed 20260107): counts exact, sums within 1e-6."""

import pytest

pytestmark = pytest.mark.regression

DEV_ROWS = {
    "dim_sku": 50,
    "dim_position": 55,
    "dim_supplier": 5,
    "demand_history": 5370,
    "inventory_position": 5370,
    "policy_parameter": 106,
    "replenishment_order": 329,
}


def test_dev_row_counts_are_pinned(inv_dev_build):
    _, result, _, _, _ = inv_dev_build
    assert {n: len(result.tables[n]) for n in DEV_ROWS} == DEV_ROWS
    assert {n: len(df) for n, df in result.ground_truth.items()} == {
        "gt_event": 5, "gt_position_truth": 55, "gt_supplier_truth": 5,
    }  # fmt: skip


def test_dev_sums_are_pinned(inv_dev_build):
    _, result, _, curated, _ = inv_dev_build
    t = result.tables
    assert t["demand_history"]["units_demanded"].sum() == 426_167
    assert t["demand_history"]["units_fulfilled"].sum() == 417_404
    assert t["replenishment_order"]["qty_ordered"].sum() == 421_885
    assert t["inventory_position"]["on_hand_end"].sum() == 4_144_068
    pw = curated["position_week"]
    assert pw["end_inventory_value"].sum() == pytest.approx(9_023_741.76, rel=1e-6)
    assert pw["consumption_cost"].sum() == pytest.approx(876_916.28, rel=1e-6)


def test_dev_scenario_total_cost_is_pinned(inv_dev_build):
    k = inv_dev_build[3]["scenario_kpi"]
    tc = k[k["kpi"] == "total_cost"].set_index("scenario")["mean"]
    assert tc["I1"] == pytest.approx(34_642.94, rel=1e-4)
    assert tc["I2"] == pytest.approx(33_198.11, rel=1e-4)
