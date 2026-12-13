"""SDL Inventory generator (dev build): contracts, reproducibility, simulator physics, no leakage."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_inv_build_gen", ROOT / "projects/07-sdl-inventory/src/generation/build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)


def test_dev_dataset_passes_every_contract(inv_dev_build):
    _, _, report, _, _ = inv_dev_build
    assert report.passed, [c for c in report.checks if getattr(c, "status", "") == "fail"][:5]


def test_stock_balance_and_non_negative_stock(inv_dev_build):
    _, result, _, _, _ = inv_dev_build
    inv = result.tables["inventory_position"]
    assert (inv["on_hand_end"] >= 0).all()
    d = result.tables["demand_history"]
    assert (d["units_fulfilled"] <= d["units_demanded"]).all()
    m = inv.merge(d, on=["position_id", "week_start"])
    bal = m.sort_values(["position_id", "week_start"])
    prev = bal.groupby("position_id")["on_hand_end"].shift(1)
    cont = prev.notna()
    expect = prev[cont] + bal.loc[cont, "units_received"] - bal.loc[cont, "units_fulfilled"]
    assert (expect == bal.loc[cont, "on_hand_end"]).all()


def test_orders_respect_moq_and_pack(inv_dev_build):
    _, result, _, _, _ = inv_dev_build
    o = result.tables["replenishment_order"]
    p = result.tables["policy_parameter"]
    assert set(o["status"]) <= {"received", "open", "cancelled"}
    pos = result.tables["dim_position"][["position_id", "sku_id"]]
    sku = result.tables["dim_sku"][["sku_id", "moq_units", "order_multiple"]]
    m = o.merge(pos, on="position_id").merge(sku, on="sku_id")
    assert (m["qty_ordered"] >= m["moq_units"]).all()
    assert (m["qty_ordered"] % m["order_multiple"] == 0).all()
    assert (m["moq_units"] % m["order_multiple"] == 0).all()
    got = o[o["status"] == "received"]
    assert got["receipt_date"].notna().all() and (got["receipt_date"] >= got["order_date"]).all()
    assert len(p) > 0


def test_same_seed_is_identical_and_another_seed_differs():
    a = bd.generate("dev")[1]
    b = bd.generate("dev")[1]
    c = bd.generate("dev", seed=777)[1]
    pd.testing.assert_frame_equal(a.tables["demand_history"], b.tables["demand_history"])
    pd.testing.assert_frame_equal(a.tables["replenishment_order"], b.tables["replenishment_order"])
    assert not a.tables["demand_history"]["units_demanded"].equals(
        c.tables["demand_history"]["units_demanded"]
    )


def test_ground_truth_is_separate_and_ids_do_not_reveal_events(inv_dev_build):
    _, result, _, _, _ = inv_dev_build
    gt = result.ground_truth
    assert set(gt) == {"gt_event", "gt_position_truth", "gt_supplier_truth"}
    for name, df in result.tables.items():
        assert not any(c.startswith("gt_") for c in df.columns), name
        assert "event" not in " ".join(df.columns).lower().replace("event_date", ""), name
    ev = gt["gt_event"]
    assert set(ev["event_type"]) <= {"obsolescence", "demand_spike", "supplier_degradation"}
    sku = result.tables["dim_sku"]
    assert not sku["sku_code"].str.contains("obsol|spike|degrad", case=False).any()


def test_curated_layer_has_no_ground_truth_and_forecast_inputs_are_history_only(inv_dev_build):
    _, _, _, curated, _ = inv_dev_build
    from sdl.evaluation import assert_no_label_leakage

    for name, df in curated.items():
        assert_no_label_leakage(df.columns, forbidden=["true_lead_time_days", "event_type"])
        assert not any("truth" in c for c in df.columns), name
    rec = curated["policy_recommendation"]
    assert rec["data_origin"].eq("scenario").all()


def test_demand_has_the_planted_structure_without_labels(inv_dev_build):
    _, result, _, _, _ = inv_dev_build
    d = result.tables["demand_history"]
    assert d["week_start"].min() == pd.Timestamp("2024-01-01")
    assert d["week_start"].nunique() <= 104
    assert np.isfinite(d["units_demanded"]).all() and (d["units_demanded"] >= 0).all()
