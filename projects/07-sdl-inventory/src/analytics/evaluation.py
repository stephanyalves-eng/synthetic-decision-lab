"""Evaluation of the analytics against the generator's ground truth.

Ground truth is read only here and in the tests, never by a forecast, a policy or a simulation.
Every comparison says what the generator knows and the method did not: the results show whether
the methods recover planted patterns in synthetic data, not that they would on a real network.
"""

from __future__ import annotations

import pandas as pd


def forecast_vs_truth(
    fc: pd.DataFrame, gt_pos: pd.DataFrame, gt_event: pd.DataFrame, pos: pd.DataFrame
) -> pd.DataFrame:
    """Planning forecast against the true mean weekly demand of 2025, on positions with no event."""
    ev_sku = set(gt_event.loc[gt_event["event_type"] == "obsolescence", "entity_id"])
    ev_pos = set(gt_event.loc[gt_event["event_type"] == "demand_spike", "entity_id"])
    m = fc.merge(gt_pos, on="position_id").merge(pos[["position_id", "sku_id"]], on="position_id")
    m["clean"] = ~m["sku_id"].isin(ev_sku) & ~m["position_id"].isin(ev_pos)
    rows = []
    for cls in ("all", "smooth", "erratic", "intermittent", "lumpy"):
        g = m[m["clean"] & ((m["demand_class"] == cls) | (cls == "all"))]
        g = g[g["true_weekly_demand_2025"] > 0]
        ratio = g["forecast_weekly"] / g["true_weekly_demand_2025"]
        rows.append(
            {
                "demand_class": cls,
                "positions": len(g),
                "median_ratio": float(ratio.median()),
                "p10": float(ratio.quantile(0.10)),
                "p90": float(ratio.quantile(0.90)),
            }
        )
    return pd.DataFrame(rows)


def obsolescence_detection(
    curated: dict, gt_event: pd.DataFrame, pos: pd.DataFrame
) -> pd.DataFrame:
    """Does the slow-moving or excess flag at the last week find the SKUs whose demand collapsed?"""
    pw = curated["position_week"]
    last = pw[pw["week_start"] == pw["week_start"].max()].merge(
        pos[["position_id", "sku_id"]], on="position_id", suffixes=("", "_p")
    )
    obs = set(gt_event.loc[gt_event["event_type"] == "obsolescence", "entity_id"])
    truth = last["sku_id"].isin(obs)
    rows = []
    for name, flag in (
        ("slow-moving flag", last["slow_moving_flag"] == 1),
        ("excess or slow-moving value > 0", (last["excess_value"] + last["slow_moving_value"]) > 0),
    ):
        tp = int((flag & truth).sum())
        fp = int((flag & ~truth).sum())
        fn = int((~flag & truth).sum())
        rows.append(
            {
                "flag": name,
                "collapsed_positions": int(truth.sum()),
                "flagged": int(flag.sum()),
                "true_positive": tp,
                "precision": tp / max(tp + fp, 1),
                "recall": tp / max(tp + fn, 1),
            }
        )
    return pd.DataFrame(rows)


def supplier_degradation_detection(
    order_fact: pd.DataFrame, gt_sup: pd.DataFrame, min_orders: int = 8, ratio_cut: float = 1.25
) -> pd.DataFrame:
    """A supplier is flagged when its mean lead time over the last 26 weeks exceeds its earlier mean by `ratio_cut`."""
    rec = order_fact[order_fact["received_flag"] == 1]
    cut = rec["order_date"].max() - pd.Timedelta(weeks=26)
    new = (
        rec[rec["order_date"] > cut].groupby("supplier_id")["lead_time_days"].agg(["mean", "size"])
    )
    old = (
        rec[rec["order_date"] <= cut].groupby("supplier_id")["lead_time_days"].agg(["mean", "size"])
    )
    j = new.join(old, lsuffix="_new", rsuffix="_old", how="inner")
    j = j[(j["size_new"] >= min_orders) & (j["size_old"] >= min_orders)]
    j["flag"] = j["mean_new"] / j["mean_old"] > ratio_cut
    truth = gt_sup.set_index("supplier_id")["degradation_start_week"].reindex(j.index) >= 0
    tp, fp, fn = (
        int((j["flag"] & truth).sum()),
        int((j["flag"] & ~truth).sum()),
        int((~j["flag"] & truth).sum()),
    )
    return pd.DataFrame(
        [
            {
                "suppliers_assessed": len(j),
                "degraded": int(truth.sum()),
                "flagged": int(j["flag"].sum()),
                "true_positive": tp,
                "precision": tp / max(tp + fp, 1),
                "recall": tp / max(tp + fn, 1),
            }
        ]
    )


def lead_time_estimate_error(lt: pd.DataFrame, gt_sup: pd.DataFrame) -> pd.DataFrame:
    """Estimated supplier lead time against the true (pre-degradation) mean, by estimate source."""
    m = lt.merge(gt_sup, on="supplier_id")
    m["err"] = m["lead_time_mean_days"] / m["true_lead_time_mean"] - 1
    rows = []
    for name, g in (
        ("all suppliers", m),
        ("not degraded", m[m["degradation_start_week"] < 0]),
        ("degraded", m[m["degradation_start_week"] >= 0]),
    ):
        rows.append(
            {
                "suppliers": name,
                "n": len(g),
                "median_relative_error": float(g["err"].median()),
                "mean_abs_relative_error": float(g["err"].abs().mean()),
            }
        )
    return pd.DataFrame(rows)


def policy_calibration(rec: pd.DataFrame) -> pd.DataFrame:
    """Target fill rate against the simulated fill rate of the optimized policy, by demand class.

    Each row weights positions by their simulated demand; the gap is the error of the normal
    approximation (negative = the policy delivers less than its target)."""
    r = rec[rec["sim_demand_optimized"] > 0]
    rows = []
    for cls in ("all", "smooth", "erratic", "intermittent", "lumpy"):
        g = r if cls == "all" else r[r["demand_class"] == cls]
        w = g["sim_demand_optimized"]
        target = float((g["target_fill_rate"] * w).sum() / w.sum())
        achieved = float(g["sim_fulfilled_optimized"].sum() / w.sum())
        cur = float(g["sim_fulfilled_current"].sum() / g["sim_demand_current"].sum())
        rows.append(
            {
                "demand_class": cls,
                "positions": len(g),
                "target_fill_rate": target,
                "simulated_fill_optimized": achieved,
                "gap": achieved - target,
                "simulated_fill_current": cur,
            }
        )
    return pd.DataFrame(rows)


def evaluation_summary(tables, curated, gt, fc, lt, rec) -> dict:
    pos = tables["dim_position"]
    return {
        "forecast_truth": forecast_vs_truth(fc, gt["gt_position_truth"], gt["gt_event"], pos),
        "obsolescence": obsolescence_detection(curated, gt["gt_event"], pos),
        "supplier_degradation": supplier_degradation_detection(
            curated["order_fact"], gt["gt_supplier_truth"]
        ),
        "lead_time_error": lead_time_estimate_error(lt, gt["gt_supplier_truth"]),
        "calibration": policy_calibration(rec),
    }


__all__ = ["evaluation_summary"]
