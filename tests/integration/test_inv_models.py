"""SDL Inventory models and scenarios (dev build): split, origins, MOQ/pack, savings, service."""

import pandas as pd
import pytest

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def cur(inv_dev_build):
    return inv_dev_build[3]


def test_scenario_and_estimate_origins_are_distinct(cur):
    scen = ["scenario_policy", "scenario_run", "scenario_kpi", "scenario_delta", "scenario_segment",
            "scenario_service", "scenario_frontier", "policy_recommendation"]  # fmt: skip
    est = ["demand_forecast", "forecast_evaluation", "supplier_lead_time"]
    for n in scen:
        assert cur[n]["data_origin"].eq("scenario").all(), n
    for n in est:
        assert cur[n]["data_origin"].eq("analytical_estimate").all(), n
    for n in ("position_week", "order_fact"):
        assert "data_origin" not in cur[n].columns  # facts are never tagged as models


def test_savings_theoretical_and_simulated_are_kept_apart(cur):
    s = cur["savings_summary"]
    assert set(s["basis"]) == {"theoretical", "simulated"}
    th, si = s[s["basis"] == "theoretical"], s[s["basis"] == "simulated"]
    assert (
        th["data_origin"].eq("analytical_estimate").all() and si["data_origin"].eq("scenario").all()
    )
    assert (
        th["net_ci_low"].isna().all() and si["net_ci_low"].notna().all()
    )  # only simulations have intervals
    assert set(th["scenario"]) == set(si["scenario"]) == {"I2", "I3", "I4", "I5"}
    row = si.iloc[0]
    parts = row["holding_saving"] + row["ordering_saving"] + row["lost_margin_saving"]
    assert parts == pytest.approx(row["net_saving"])
    assert (si["net_ci_low"] <= si["net_saving"]).all() and (
        si["net_saving"] <= si["net_ci_high"]
    ).all()
    assert not th["net_saving"].round(2).equals(si["net_saving"].round(2))


def test_policies_respect_moq_and_pack_in_every_scenario(cur, inv_dev_build):
    t = inv_dev_build[1].tables
    sku = t["dim_position"].merge(t["dim_sku"], on="sku_id")[
        ["position_id", "moq_units", "order_multiple"]
    ]
    m = cur["scenario_policy"].merge(sku, on="position_id")
    live = m[m["reorder_point"] >= 0]
    assert (live["order_quantity"] >= live["moq_units"]).all()
    assert (live["order_quantity"] % live["order_multiple"] == 0).all()
    assert set(cur["scenario_policy"]["scenario"]) == {"I1", "I2", "I3", "I4", "I5"}


def test_baseline_is_i1_and_deltas_are_paired_against_it(cur):
    d = cur["scenario_delta"]
    assert "I1" not in set(d["scenario"]) and set(d["scenario"]) == {"I2", "I3", "I4", "I5"}
    assert (d["ci_low"] <= d["mean_delta"]).all() and (d["mean_delta"] <= d["ci_high"]).all()
    assert d["share_better"].between(0, 1).all()
    k = cur["scenario_kpi"]
    base = k[(k["scenario"] == "I1") & (k["kpi"] == "total_cost")]["mean"].iloc[0]
    for sc in ("I2", "I4"):
        m = k[(k["scenario"] == sc) & (k["kpi"] == "total_cost")]["mean"].iloc[0]
        delta = d[(d["scenario"] == sc) & (d["kpi"] == "total_cost")]["mean_delta"].iloc[0]
        assert m - base == pytest.approx(delta, rel=1e-6)


def test_cost_decomposes_and_service_cost_tradeoff_is_visible(cur):
    k = cur["scenario_kpi"].pivot(index="scenario", columns="kpi", values="mean")
    parts = k["holding_cost"] + k["ordering_cost"] + k["lost_margin"]
    assert (parts - k["total_cost"]).abs().max() < 1e-6 * k["total_cost"].max()
    assert k.loc["I3", "avg_inventory_value"] < k.loc["I1", "avg_inventory_value"]
    assert k.loc["I3", "lost_margin"] > k.loc["I1", "lost_margin"]  # less stock, more lost sales
    assert k["fill_rate"].between(0.5, 1).all()


def test_frontier_has_every_target_and_the_current_policy(cur, inv_dev_build):
    f = cur["scenario_frontier"]
    targets = inv_dev_build[0].raw["scenario"]["frontier_targets"]
    assert len(f) == len(targets) + 1 and "CUR" in set(f["point_key"])
    assert f["is_cost_minimum"].sum() == 1
    assert f["total_cost"].min() == f.loc[f["is_cost_minimum"], "total_cost"].iloc[0]


def test_service_by_policy_reports_the_gap_to_target(cur):
    s = cur["scenario_service"]
    assert len(s) == 15 and s["simulated_fill_rate"].between(0.5, 1).all()
    assert s["demand_share_below_target"].between(0, 1).all()


def test_forecast_evaluation_is_a_chronological_holdout(cur, inv_dev_build):
    cfg = inv_dev_build[0].raw["forecast"]
    assert cfg["train_weeks"] + cfg["holdout_weeks"] == 104
    fe = cur["forecast_evaluation"]
    assert {"all", "smooth", "erratic", "intermittent", "lumpy"} == set(fe["demand_class"])
    allr = fe[fe["demand_class"] == "all"]
    assert allr["wape"].notna().all() and len(allr) == 6
    naive = allr[allr["method"].str.startswith("Naive")]["wape"].iloc[0]
    assert allr["wape"].min() < naive  # a fitted method beats last week


def test_recommendation_covers_positions_and_actions_follow_the_safety_stock(cur):
    r = cur["policy_recommendation"]
    assert r["position_id"].is_unique and set(r["action"]) <= {
        "keep",
        "reduce safety stock",
        "increase safety stock",
    }
    inc, red = r[r["action"] == "increase safety stock"], r[r["action"] == "reduce safety stock"]
    assert (inc["ss_delta_units"] > 0).all() and (red["ss_delta_units"] < 0).all()
    assert pd.Series(r["target_fill_rate"]).between(0.5, 1).all()
