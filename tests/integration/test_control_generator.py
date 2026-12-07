"""SDL Control generator: contracts, reproducibility, causality, disruptions and leakage guards."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.evaluation import assert_no_label_leakage

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "03-sdl-control"
_spec = importlib.util.spec_from_file_location(
    "sdl_control_build_t", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
contracts = bd._load("contracts")
START = pd.Timestamp("2024-12-30")
N_DAYS = 364


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("control_dev")
    cfg, result, report, _curated = bd.build("dev", out=out)
    return cfg, result, report, out


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("control_demo")
    cfg, result, report, _curated = bd.build("demo", out=out)
    return cfg, result, report, out


def test_dev_passes_every_contract_and_reconciliation(dev):
    _, _, report, _ = dev
    assert report.passed, [f.message for f in report.failures]
    assert len(report.results) >= 90


def test_demo_passes_every_contract_reconciliation_and_volume_target(demo):
    _, _, report, _ = demo
    assert report.passed, [f.message for f in report.failures]
    assert not report.warnings, [w.message for w in report.warnings]


def test_entity_counts_follow_the_mode(dev, demo):
    t_dev, t_demo = dev[1].tables, demo[1].tables
    assert len(t_dev["dim_sku"]) == 30 and len(t_demo["dim_sku"]) == 3000
    assert len(t_demo["dim_supplier"]) == 500
    for t in (t_dev, t_demo):  # distribution centers are structural
        assert len(t["dim_warehouse"]) == 4
    assert len(t_demo["inventory_snapshot"]) == 3000 * 52
    assert 0.9 * 3000 * 52 <= len(t_demo["demand_history"]) <= 3000 * 52


def test_files_are_written_with_ground_truth_in_its_own_folder(dev):
    out = dev[3]
    assert (out / "raw" / "purchase_order.parquet").is_file()
    assert (out / "ground_truth" / "gt_supplier_profile.parquet").is_file()
    assert not (out / "raw" / "gt_supplier_profile.parquet").exists()
    assert (out / "provenance.json").is_file()


def test_ground_truth_never_reaches_the_tables(dev):
    _, result, _, _ = dev
    assert not set(result.tables) & set(result.ground_truth)
    label_cols = {
        "profile",
        "p_delay",
        "mean_delay_days",
        "transit_sigma",
        "short_prob",
        "severity",
        "kind",
        "disruption_id",
    }
    table_cols = [c for df in result.tables.values() for c in df.columns]
    assert_no_label_leakage(table_cols, label_cols)
    assert not any(c.startswith("gt_") for c in table_cols)


def test_same_seed_gives_identical_content_and_other_seed_differs(tmp_path):
    _, a, *_ = bd.build("dev", out=tmp_path / "a")
    _, b, *_ = bd.build("dev", out=tmp_path / "b")
    _, c, *_ = bd.build("dev", out=tmp_path / "c", seed=7)
    for name in a.tables:
        pd.testing.assert_frame_equal(a.tables[name], b.tables[name])
    for name in a.ground_truth:
        pd.testing.assert_frame_equal(a.ground_truth[name], b.ground_truth[name])
    assert not a.tables["purchase_order_line"].equals(c.tables["purchase_order_line"])


def test_checks_catch_corrupted_data(dev):
    cfg, result, _, _ = dev
    t = {k: v.copy() for k, v in result.tables.items()}
    t["sales_order_line"].loc[t["sales_order_line"].index[3], "filled_qty_first_pass"] += 5
    t["purchase_order"].loc[t["purchase_order"].index[2], "line_count"] += 1
    t["inventory_ledger"].loc[t["inventory_ledger"].index[10], "qty"] += 7
    t["inventory_snapshot"].loc[t["inventory_snapshot"].index[5], "backorder_qty"] += 1
    t["shipment_event"] = t["shipment_event"].iloc[:-30].reset_index(drop=True)
    failed = {f.name for f in contracts.validate_control_dataset(t, cfg).failures}
    assert {
        "fill_backorder_cancel_identity",
        "po_line_count",
        "snapshot_reconciliation",
        "snapshot_backorder",
        "ledger_receipts",
    } & failed
    assert "fill_backorder_cancel_identity" in failed
    assert "po_line_count" in failed
    assert "snapshot_reconciliation" in failed
    assert "snapshot_backorder" in failed
    assert failed & {"arrived_event", "departed_event", "delay_event_exact"}


def test_lines_aggregate_into_orders_and_quantities_balance(demo):
    t = demo[1].tables
    po, pol, sol = t["purchase_order"], t["purchase_order_line"], t["sales_order_line"]
    assert (
        pol.groupby("po_id").size().reindex(po["po_id"]).to_numpy().tolist()
        == po["line_count"].tolist()
    )
    bal = sol["filled_qty_first_pass"] + sol["backordered_qty"] + sol["cancelled_qty"]
    assert (bal == sol["ordered_qty"]).all()
    assert sol["cleared_backorder_qty"].le(sol["backordered_qty"]).all()


def test_ledger_rebuilds_the_weekly_balances_exactly(demo):
    t = demo[1].tables
    led, snap = t["inventory_ledger"], t["inventory_snapshot"]
    led = led.assign(d=(led["movement_date"] - START).dt.days)
    daily = (
        led.groupby(["sku_id", "d"])["qty"]
        .sum()
        .unstack(fill_value=0)
        .reindex(columns=range(N_DAYS), fill_value=0)
    )
    bal = daily.cumsum(axis=1)
    sd = (snap["snapshot_date"] - START).dt.days.to_numpy()
    got = bal.reindex(snap["sku_id"]).to_numpy()[np.arange(len(snap)), sd]
    assert (got == snap["on_hand_qty"].to_numpy()).all()
    assert (bal.to_numpy() >= 0).all()


def test_supplier_profiles_show_up_in_delivery_performance(demo):
    t, gt = demo[1].tables, demo[1].ground_truth["gt_supplier_profile"]
    pol = t["purchase_order_line"].merge(t["purchase_order"][["po_id", "supplier_id"]], on="po_id")
    pol = pol[
        (pol["promised_date"] >= START) & (pol["promised_date"] < START + pd.Timedelta(days=N_DAYS))
    ]
    pol = pol.merge(gt[["supplier_id", "profile"]], on="supplier_id")
    pol["on_time"] = pol["received_date"].notna() & (pol["received_date"] <= pol["promised_date"])
    pol["in_full"] = pol["received_qty"] >= pol["ordered_qty"]
    g = pol.groupby("profile")[["on_time", "in_full"]].mean()
    assert (
        g.loc["reliable", "on_time"]
        > g.loc["erratic", "on_time"]
        > g.loc["chronically_late", "on_time"]
    )
    assert g.loc["short_shipper", "in_full"] < g.loc["reliable", "in_full"] - 0.15
    overall = (pol["on_time"] & pol["in_full"]).mean()
    assert 0.55 < overall < 0.9


def test_a_delayed_shipment_lowers_availability_and_causes_stockouts(demo):
    """Causal chain: between the promised date and a late receipt the SKU stocks out more often."""
    t = demo[1].tables
    sol, pol = t["sales_order_line"], t["purchase_order_line"]
    n_sku = len(t["dim_sku"])
    d = (sol["requested_date"] - START).dt.days.to_numpy()
    stockout = np.zeros((n_sku, N_DAYS), dtype=bool)
    short = (sol["filled_qty_first_pass"] < sol["ordered_qty"]).to_numpy()
    stockout[sol["sku_id"].to_numpy()[short] - 1, d[short]] = True
    sold = np.zeros((n_sku, N_DAYS), dtype=bool)
    sold[sol["sku_id"].to_numpy() - 1, d] = True
    late = pol[
        pol["received_date"].notna() & ((pol["received_date"] - pol["promised_date"]).dt.days > 2)
    ]
    gap = np.zeros((n_sku, N_DAYS), dtype=bool)
    for sku, a, b in zip(
        late["sku_id"] - 1,
        (late["promised_date"] - START).dt.days,
        (late["received_date"] - START).dt.days,
        strict=True,
    ):
        gap[sku, max(a, 0) : min(b, N_DAYS)] = True
    in_gap = stockout[gap & sold].mean()
    outside = stockout[~gap & sold].mean()
    assert in_gap > 1.5 * outside, (in_gap, outside)


def test_late_suppliers_have_worse_customer_fill_than_reliable_ones(demo):
    t, gt = demo[1].tables, demo[1].ground_truth["gt_supplier_profile"]
    sol = t["sales_order_line"].merge(t["dim_sku"][["sku_id", "primary_supplier_id"]], on="sku_id")
    sol = sol.merge(
        gt.rename(columns={"supplier_id": "primary_supplier_id"})[
            ["primary_supplier_id", "profile"]
        ],
        on="primary_supplier_id",
    )
    g = sol.groupby("profile")[["filled_qty_first_pass", "ordered_qty"]].sum()
    fill = g["filled_qty_first_pass"] / g["ordered_qty"]
    assert fill["reliable"] > fill["chronically_late"]
    assert fill["reliable"] > fill["erratic"]
    total = sol["filled_qty_first_pass"].sum() / sol["ordered_qty"].sum()
    assert 0.85 < total < 0.98


def test_injected_disruptions_are_visible_in_the_data(demo):
    t, gt = demo[1].tables, demo[1].ground_truth["gt_injected_disruption"]
    sh = t["shipment"].merge(
        t["purchase_order"][["po_id", "supplier_id", "warehouse_id"]], on="po_id"
    )
    sh["ship_delay"] = (sh["departure_date"] - sh["ready_date"]).dt.days
    sh["transit_delay"] = (sh["arrival_date"] - sh["planned_arrival_date"]).dt.days
    out = gt[gt["kind"] == "supplier_outage"].iloc[0]
    mine = sh[sh["supplier_id"] == out["supplier_id"]]
    inside = (mine["ready_date"] >= out["start_date"]) & (mine["ready_date"] <= out["end_date"])
    assert mine.loc[inside, "ship_delay"].mean() > mine.loc[~inside, "ship_delay"].mean() + 3
    con = gt[gt["kind"] == "lane_congestion"].iloc[0]
    dc = sh[sh["warehouse_id"] == con["warehouse_id"]]
    inside = (dc["departure_date"] >= con["start_date"]) & (dc["departure_date"] <= con["end_date"])
    assert dc.loc[inside, "transit_delay"].mean() > dc.loc[~inside, "transit_delay"].mean() + 2
    spk = gt[gt["kind"] == "demand_spike"].iloc[0]
    sol = t["sales_order_line"].merge(t["dim_sku"][["sku_id", "category"]], on="sku_id")
    cat = sol[sol["category"] == spk["category"]]
    inside = (cat["requested_date"] >= spk["start_date"]) & (
        cat["requested_date"] <= spk["end_date"]
    )
    days_in = (spk["end_date"] - spk["start_date"]).days + 1
    rate_in = cat.loc[inside, "ordered_qty"].sum() / days_in
    rate_out = cat.loc[~inside, "ordered_qty"].sum() / (N_DAYS - days_in)
    assert rate_in > 1.4 * rate_out


def test_disruptions_are_kept_in_ground_truth_only(demo):
    gt = demo[1].ground_truth["gt_injected_disruption"]
    assert set(gt["kind"]) == {"supplier_outage", "lane_congestion", "demand_spike"}
    assert len(gt) == 8
    assert (gt["start_date"] >= START).all()


def test_demand_history_has_one_row_per_sku_week_from_launch(demo):
    t = demo[1].tables
    dh, sku = t["demand_history"], t["dim_sku"]
    assert not dh.duplicated(["sku_id", "week_key"]).any()
    assert dh["week_key"].nunique() == 52
    launched = (sku["launch_date"] >= START).sum()
    assert launched == round(0.04 * 3000)


def test_demo_aggregates_are_pinned(demo):
    t = demo[1].tables
    pol, sol = t["purchase_order_line"], t["sales_order_line"]
    assert {
        k: len(t[k])
        for k in (
            "purchase_order",
            "shipment_event",
            "sales_order",
            "sales_order_line",
            "inventory_ledger",
            "demand_history",
        )
    } == {
        "purchase_order": 205925,
        "shipment_event": 420721,
        "sales_order": 120101,
        "sales_order_line": 400312,
        "inventory_ledger": 679666,
        "demand_history": 153161,
    }
    assert int(pol["ordered_qty"].sum()) == 11642622
    assert int(pol["received_qty"].sum()) == 11022109
    assert int(sol["ordered_qty"].sum()) == 11045367
    assert int(sol["filled_qty_first_pass"].sum()) == 10181674
    assert int(sol["backordered_qty"].sum()) == 792904
    assert int(sol["cancelled_qty"].sum()) == 70789
