"""SDL Inventory curated layer: independent pandas rebuild of the DuckDB SQL (dev build)."""

import numpy as np
import pytest

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def parts(inv_dev_build):
    cfg, result, _, curated, _ = inv_dev_build
    t = result.tables
    cat = t["dim_category"]
    hr = [c for c in cat.columns if "holding" in c][0]
    pos = t["dim_position"].merge(t["dim_sku"], on="sku_id")
    pos = pos.merge(cat[["category_id", hr]].rename(columns={hr: "holding_rate"}), on="category_id")
    w = t["demand_history"].merge(t["inventory_position"], on=["position_id", "week_start"])
    w = w.merge(pos, on="position_id").sort_values(["position_id", "week_start"])
    return cfg, t, curated, w


def test_row_counts_and_keys(parts):
    _, t, curated, w = parts
    pw = curated["position_week"]
    assert len(pw) == len(w)
    assert not pw.duplicated(["position_id", "week_start"]).any()
    assert pw["period_key"].eq(pw["week_start"].dt.year * 100 + pw["week_start"].dt.month).all()
    assert len(curated["order_fact"]) == len(t["replenishment_order"])
    assert curated["order_fact"]["order_id"].is_unique
    assert curated["position_dim"]["position_id"].is_unique


def test_values_match_an_independent_rebuild(parts):
    cfg, _, curated, w = parts
    c = cfg.raw["costs"]
    pw = curated["position_week"].sort_values(["position_id", "week_start"]).reset_index(drop=True)
    w = w.reset_index(drop=True)
    assert np.allclose(pw["end_inventory_value"], w["on_hand_end"] * w["unit_cost"])
    assert np.allclose(pw["avg_inventory_value"], w["on_hand_avg"] * w["unit_cost"])
    assert np.allclose(pw["consumption_cost"], w["units_fulfilled"] * w["unit_cost"])
    lost = w["units_demanded"] - w["units_fulfilled"]
    assert np.allclose(pw["lost_margin"], lost * (w["unit_price"] - w["unit_cost"]))
    assert (pw["stockout_week"] == (lost > 0).astype(int)).all()
    carry = w["on_hand_avg"] * w["unit_cost"] * (w["holding_rate"] + c["capital_rate"]) / 52
    assert np.allclose(pw["carrying_cost"], carry)

    g = w.groupby("position_id")
    avg13 = g["units_demanded"].transform(lambda s: s.rolling(13, min_periods=1).mean())
    cover = np.maximum(c["excess_cover_weeks"] * avg13, w["moq_units"].astype(float))
    excess = np.maximum(0.0, w["on_hand_end"] - cover) * w["unit_cost"]
    assert np.allclose(pw["excess_value"], excess)

    k = c["slow_window_weeks"]
    ful = g["units_fulfilled"].transform(lambda s: s.rolling(k, min_periods=1).sum())
    n = g["units_fulfilled"].transform(lambda s: s.rolling(k, min_periods=1).count())
    slow = (
        (n == k)
        & (w["on_hand_end"] > 0)
        & (ful * (52 / k) < c["slow_turnover_threshold"] * w["on_hand_end"])
    )
    slow_val = np.where(slow, w["on_hand_end"] * w["unit_cost"] - excess, 0.0)
    assert np.allclose(pw["slow_moving_value"], slow_val)
    assert (pw["excess_value"] + pw["slow_moving_value"] <= pw["end_inventory_value"] + 1e-6).all()


def test_order_flags_match_the_dates(parts):
    _, t, curated, _ = parts
    of = curated["order_fact"].set_index("order_id")
    o = t["replenishment_order"].set_index("order_id")
    rec = o["status"] == "received"
    assert (of["received_flag"] == rec.astype(int)).all()
    lt = (o["receipt_date"] - o["order_date"]).dt.days
    assert (of.loc[rec, "lead_time_days"] == lt[rec]).all()
    assert of.loc[~rec, "lead_time_days"].isna().all()
    ontime = rec & (o["receipt_date"] <= o["promised_date"])
    assert (of["on_time_flag"] == ontime.astype(int)).all()
    full = rec & (o["qty_received"] >= o["qty_ordered"])
    assert (of["in_full_flag"] == full.astype(int)).all()
    assert (of["otif_flag"] == (ontime & full).astype(int)).all()
    assert (of["otif_flag"] <= of["on_time_flag"]).all()


def test_segments_cover_every_position_and_abc_follows_value(parts):
    _, _, curated, _ = parts
    seg = curated["position_segment"]
    assert seg["position_id"].is_unique
    assert set(seg["abc_class"]) <= {"A", "B", "C", "N"} and set(seg["xyz_class"]) <= {
        "X",
        "Y",
        "Z",
        "N",
    }
    pw = curated["position_week"]
    assert pw["segment_id"].notna().all()
    assert (pw["segment_id"] == pw["abc_class"] + pw["xyz_class"]).all()
    val = pw.groupby("position_id")["consumption_cost"].sum().rename("v")
    m = seg.merge(val, on="position_id")
    med = m.groupby("abc_class")["v"].mean()
    if {"A", "C"} <= set(med.index):
        assert med["A"] > med["C"]
