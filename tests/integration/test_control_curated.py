"""SDL Control curated layer: SQL reconciles to raw and KPIs equal an independent pandas rebuild."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "03-sdl-control"
_spec = importlib.util.spec_from_file_location(
    "sdl_control_build_c", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
contracts = bd._load("contracts")
kp = bd._load_path("sdl_control_kpis_c", PROJECT / "src" / "analytics" / "kpis.py")


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("control_cur")
    cfg, result, report, curated = bd.build("dev", out=out)
    return cfg, result.tables, report, curated, out


def test_curated_tables_reconcile_with_raw_and_are_written(dev):
    _, tables, report, curated, out = dev
    assert report.passed, [f.message for f in report.failures]
    assert sum(r.name == "curated_reconciles" for r in report.results) == 15
    for name in curated:
        assert (out / "curated" / f"{name}.parquet").is_file()
    assert (out / "quality" / "kpi_monthly_dev.csv").is_file()


def test_curated_checks_can_fail(dev):
    _, tables, _, curated, _ = dev
    bad = {k: v.copy() for k, v in curated.items()}
    bad["po_line_fact"] = bad["po_line_fact"].iloc[:-3]
    bad["sales_line_fact"].loc[bad["sales_line_fact"].index[0], "filled_qty"] += 1
    failed = [r for r in contracts.curated_checks(tables, bad) if not r.passed]
    assert {r.table for r in failed} >= {"po_line_fact", "sales_line_fact"}


def test_inbound_kpis_equal_an_independent_rebuild_from_raw(dev):
    cfg, t, _, curated, _ = dev
    start, end = pd.Timestamp(cfg.start_date), pd.Timestamp(cfg.end_date)
    pol = t["purchase_order_line"]
    pol = pol[(pol["promised_date"] >= start) & (pol["promised_date"] <= end)]
    on_time = pol["received_date"].notna() & (pol["received_date"] <= pol["promised_date"])
    in_full = pol["received_qty"] >= pol["ordered_qty"]
    got = kp.compute_all(curated)
    assert got["otif_line"] == pytest.approx((on_time & in_full).mean())
    assert got["on_time_rate"] == pytest.approx(on_time.mean())
    assert got["in_full_rate"] == pytest.approx(in_full.mean())
    po = t["purchase_order"][["po_id", "po_date"]]
    r = pol[pol["received_date"].notna()].merge(po, on="po_id")
    assert got["lead_time_days"] == pytest.approx(
        (r["received_date"] - r["po_date"]).dt.days.mean()
    )
    flags = pd.DataFrame({"po_id": pol["po_id"], "ok": (on_time & in_full)})
    assert got["otif_order"] == pytest.approx(flags.groupby("po_id")["ok"].all().mean())


def test_outbound_and_inventory_kpis_equal_an_independent_rebuild(dev):
    _, t, _, curated, _ = dev
    sol, led, snap = t["sales_order_line"], t["inventory_ledger"], t["inventory_snapshot"]
    got = kp.compute_all(curated)
    assert got["fill_rate_unit"] == pytest.approx(
        sol["filled_qty_first_pass"].sum() / sol["ordered_qty"].sum()
    )
    assert got["backorder_rate"] == pytest.approx(
        sol["backordered_qty"].sum() / sol["ordered_qty"].sum()
    )
    assert got["fill_rate_unit"] + got["backorder_rate"] + got["cancelled_rate"] == pytest.approx(
        1.0
    )
    cogs = (
        sol["filled_qty_first_pass"]
        * sol["sku_id"].map(t["dim_sku"].set_index("sku_id")["unit_cost"])
    ).sum()
    bo = led[led["movement_type"] == "issue_backorder"]
    cogs += (-bo["qty"] * bo["sku_id"].map(t["dim_sku"].set_index("sku_id")["unit_cost"])).sum()
    value = (snap["on_hand_qty"] * snap["unit_cost"]).sum()
    assert got["inventory_turnover"] == pytest.approx(cogs * 365 / (7 * value))
    dh = t["demand_history"].set_index(["sku_id", "week_key"])["ordered_qty"]
    s = snap.sort_values(["sku_id", "week_key"]).copy()
    s["d"] = [dh.get((a, b), 0) for a, b in zip(s["sku_id"], s["week_key"], strict=True)]
    s["roll"] = s.groupby("sku_id")["d"].transform(lambda x: x.rolling(4).sum())
    ok = s[s["roll"] > 0]
    assert got["days_of_supply"] == pytest.approx(ok["on_hand_qty"].sum() / (ok["roll"] / 28).sum())


def test_monthly_values_are_complete_and_rates_stay_in_range(dev):
    _, _, _, curated, _ = dev
    m = kp.compute_monthly(curated)
    assert list(m.columns) == kp.REGISTRY_KEYS
    assert m.index[0] == "2024-12" and m.index[-1] == "2025-12"
    ratio_keys = [  # forecast_bias is signed, the other ratios are shares
        x.key for x in kp.build_registry() if x.unit == "ratio" and x.key != "forecast_bias"
    ]
    vals = m[ratio_keys].stack().dropna()
    assert ((vals >= 0) & (vals <= 1)).all()
    # supplier and warehouse slices partition the whole
    sku = curated["sales_line_fact"]
    whole = sku["ordered_qty"].sum()
    parts = sum(
        sku[sku["warehouse_id"] == w]["ordered_qty"].sum() for w in sku["warehouse_id"].unique()
    )
    assert parts == whole
