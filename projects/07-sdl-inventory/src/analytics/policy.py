"""Safety stock, reorder point and order quantity for SDL Inventory.

For one position, with weekly forecast mean mu and weekly forecast-error sd sigma_e, supplier lead
time of mean L (weeks) and sd sigma_L (weeks), the demand over the lead time has sd

    sigma_LT = sqrt(L * sigma_e^2 + mu^2 * sigma_L^2)           (the lead-time variance term)

The order quantity Q is the EOQ rounded up to the pack size and raised to the MOQ. For a fill-rate
target beta, the safety factor z solves the normal loss function G(z) = (1 - beta) Q / sigma_LT
(z >= 0), and the reorder point is ROP = ceil(mu L + z sigma_LT). The normal model is an
approximation, weakest for intermittent and lumpy demand; the simulation checks the achieved fill
rate (docs/safety_stock.md). Nothing here reads ground truth.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.special import ndtr

SQRT2PI = np.sqrt(2 * np.pi)
NO_REORDER = -1  # reorder point of a position with no demand: it is not replenished


def loss_function(z: np.ndarray) -> np.ndarray:
    """Standard normal loss G(z) = phi(z) - z (1 - Phi(z)): expected unit shortfall per sigma."""
    return np.exp(-0.5 * z**2) / SQRT2PI - z * (1 - ndtr(z))


def fill_rate_z(target, order_qty, sigma_lt) -> np.ndarray:
    """Safety factor for a fill-rate target; 0 when the order quantity alone meets it."""
    target, order_qty, sigma_lt = np.broadcast_arrays(
        *(np.asarray(x, dtype=float) for x in (target, order_qty, sigma_lt))
    )
    rhs = (1 - target) * order_qty / np.maximum(sigma_lt, 1e-9)
    lo, hi = np.zeros_like(rhs), np.full_like(rhs, 8.0)
    for _ in range(60):  # G is decreasing: bisection on G(z) = rhs
        mid = (lo + hi) / 2
        too_high = loss_function(mid) > rhs  # shortfall still above the allowed: need larger z
        lo = np.where(too_high, mid, lo)
        hi = np.where(too_high, hi, mid)
    z = hi
    return np.where(rhs >= loss_function(np.zeros_like(rhs)), 0.0, z)


def eoq(annual_demand, order_cost, unit_cost, holding_rate) -> np.ndarray:
    return np.sqrt(2 * annual_demand * order_cost / np.maximum(unit_cost * holding_rate, 1e-9))


def lead_time_stats(order_fact: pd.DataFrame, suppliers: pd.DataFrame, cfg) -> pd.DataFrame:
    """Supplier lead-time mean, sd, short-shipment rate and fill from the history only.

    The last `lead_time_window_weeks` weeks of orders are used when a supplier has at least
    `min_orders_for_supplier_estimate` received orders in them, else all its received orders, else the
    configured defaults. No ground truth is read."""
    c = cfg.raw["safety_stock"]
    rec = order_fact[order_fact["received_flag"] == 1]
    cut = rec["order_date"].max() - pd.Timedelta(weeks=c["lead_time_window_weeks"])

    def stats(df):
        g = df.groupby("supplier_id")
        sh = df.assign(
            short=(df["in_full_flag"] == 0).astype(int), frac=df["qty_received"] / df["qty_ordered"]
        )
        return pd.DataFrame(
            {
                "n": g.size(),
                "mean": g["lead_time_days"].mean(),
                "sd": g["lead_time_days"].std(ddof=0),
                "short_rate": sh.groupby("supplier_id")["short"].mean(),
            }
        ).join(sh[sh["short"] == 1].groupby("supplier_id")["frac"].mean().rename("short_fill"))

    recent, full = stats(rec[rec["order_date"] >= cut]), stats(rec)
    out = pd.DataFrame({"supplier_id": suppliers["supplier_id"]}).set_index("supplier_id")
    use_recent = recent["n"].reindex(out.index).fillna(0) >= c["min_orders_for_supplier_estimate"]
    use_full = full["n"].reindex(out.index).fillna(0) >= 2
    for col in ("mean", "sd", "short_rate", "short_fill"):
        out[col] = np.where(
            use_recent,
            recent[col].reindex(out.index),
            np.where(use_full, full[col].reindex(out.index), np.nan),
        )
    out["n_orders"] = np.where(
        use_recent,
        recent["n"].reindex(out.index),
        np.where(use_full, full["n"].reindex(out.index), 0),
    ).astype(int)
    out["source"] = np.where(use_recent, "recent", np.where(use_full, "all history", "default"))
    d_mean, d_cv = c["default_lead_time_days"], c["default_lead_time_cv"]
    out["mean"] = out["mean"].fillna(d_mean)
    out["sd"] = out["sd"].fillna(d_mean * d_cv)
    out["short_rate"] = out["short_rate"].fillna(0.0)
    out["short_fill"] = out["short_fill"].fillna(1.0)
    return out.reset_index().rename(
        columns={"mean": "lead_time_mean_days", "sd": "lead_time_sd_days"}
    )


def position_inputs(
    curated, tables, forecast_df: pd.DataFrame, lt: pd.DataFrame, cfg
) -> pd.DataFrame:
    """One row per active position: everything the policy and the simulator need (no truth)."""
    pw, seg = curated["position_week"], curated["position_segment"]
    last = pw[pw["week_start"] == pw["week_start"].max()]
    sku, sup = tables["dim_sku"], tables["dim_supplier"]
    pol = tables["dim_service_policy"]
    cur = tables["policy_parameter"].sort_values("effective_date").groupby("position_id").tail(1)
    h_cap = cfg.raw["costs"]["capital_rate"]
    df = (
        last[
            [
                "position_id",
                "sku_id",
                "warehouse_id",
                "category_id",
                "supplier_id",
                "policy_id",
                "unit_cost",
                "on_hand_end",
                "on_order_end",
            ]
        ]
        .merge(sku[["sku_id", "unit_price", "moq_units", "order_multiple"]], on="sku_id")
        .merge(tables["dim_category"][["category_id", "holding_rate"]], on="category_id")
    )
    df = df.merge(
        sup[["supplier_id", "quoted_lead_time_days", "order_cost"]], on="supplier_id"
    ).merge(
        lt[["supplier_id", "lead_time_mean_days", "lead_time_sd_days", "short_rate", "short_fill"]],
        on="supplier_id",
    )
    df = df.merge(pol[["policy_id", "target_fill_rate"]], on="policy_id").merge(
        cur[["position_id", "reorder_point", "order_quantity"]].rename(
            columns={"reorder_point": "current_rop", "order_quantity": "current_q"}
        ),
        on="position_id",
    )
    df = df.merge(seg[["position_id", "abc_class", "xyz_class"]], on="position_id").merge(
        forecast_df, on="position_id"
    )
    df["holding_rate_total"] = df["holding_rate"] + h_cap
    return df.sort_values("position_id", ignore_index=True)


def optimize(df: pd.DataFrame, target=None, lt_mult: float = 1.0) -> pd.DataFrame:
    """Reorder point, order quantity and safety stock for every row of `df` (see module doc)."""
    mu = np.maximum(df["forecast_weekly"].to_numpy(dtype=float), 0.0)
    se = np.maximum(df["error_sd_weekly"].to_numpy(dtype=float), 0.0)
    L = df["lead_time_mean_days"].to_numpy(dtype=float) * lt_mult / 7.0
    sL = df["lead_time_sd_days"].to_numpy(dtype=float) * lt_mult / 7.0
    beta = (
        df["target_fill_rate"].to_numpy(dtype=float)
        if target is None
        else np.broadcast_to(np.asarray(target, dtype=float), mu.shape)
    )
    sigma_lt = np.sqrt(L * se**2 + mu**2 * sL**2)
    cost = df["unit_cost"].to_numpy(dtype=float)
    pack = df["order_multiple"].to_numpy(dtype=np.int64)
    moq = df["moq_units"].to_numpy(dtype=np.int64)
    q_eoq = eoq(
        52 * mu,
        df["order_cost"].to_numpy(dtype=float),
        cost,
        df["holding_rate_total"].to_numpy(dtype=float),
    )
    q = (np.ceil(np.maximum(np.maximum(q_eoq, moq), 1.0) / pack) * pack).astype(
        np.int64
    )  # MOQ rounded up to a whole pack
    z = fill_rate_z(beta, q, sigma_lt)
    ss = z * sigma_lt
    rop = np.ceil(mu * L + ss - 1e-9).astype(np.int64)
    rop = np.where(mu < 0.02, NO_REORDER, rop)
    return pd.DataFrame(
        {
            "position_id": df["position_id"].to_numpy(),
            "reorder_point": rop,
            "order_quantity": q,
            "safety_stock_units": np.where(rop == NO_REORDER, 0.0, np.maximum(rop - mu * L, 0.0)),
            "safety_factor_z": z,
            "sigma_lead_time_units": sigma_lt,
            "target_fill_rate": beta,
        }
    )


def scenario_policies(df: pd.DataFrame, cfg) -> dict[str, pd.DataFrame]:
    """The reorder point and order quantity of every position under each scenario."""
    sc = cfg.raw["scenario"]
    cur = pd.DataFrame(
        {
            "position_id": df["position_id"].to_numpy(),
            "reorder_point": df["current_rop"].to_numpy(),
            "order_quantity": df["current_q"].to_numpy(),
            "target_fill_rate": df["target_fill_rate"].to_numpy(),
        }
    )
    opt = optimize(df)
    # reduce only: a parameter moves only where the optimized one is lower (both are valid
    # multiples of the pack size and at least the MOQ, so their minimum is too)
    lowered = opt.copy()
    lowered["reorder_point"] = np.minimum(
        opt["reorder_point"].to_numpy(), df["current_rop"].to_numpy()
    )
    lowered["order_quantity"] = np.minimum(
        opt["order_quantity"].to_numpy(), df["current_q"].to_numpy()
    )
    higher = optimize(
        df, target=np.minimum(df["target_fill_rate"].to_numpy() + sc["service_uplift"], 0.999)
    )
    faster = optimize(df, lt_mult=1.0 - sc["lead_time_reduction"])
    return {"I1": cur, "I2": opt, "I3": lowered, "I4": higher, "I5": faster}


def theoretical_inventory(
    df: pd.DataFrame, pol: pd.DataFrame, lt_mult: float = 1.0
) -> pd.DataFrame:
    """Analytical average stock and yearly cost of a policy: cycle stock Q/2 plus safety stock
    (ROP - mu L, floored at 0), holding cost on the average stock and ordering cost D/Q x S. No
    simulation and no stockout cost: this is the textbook estimate, kept apart from the simulated
    impact."""
    mu = np.maximum(df["forecast_weekly"].to_numpy(dtype=float), 0.0)
    L = df["lead_time_mean_days"].to_numpy(dtype=float) * lt_mult / 7.0
    rop = pol["reorder_point"].to_numpy(dtype=float)
    q = pol["order_quantity"].to_numpy(dtype=float)
    live = rop >= 0
    ss = np.where(live, np.maximum(rop - mu * L, 0.0), 0.0)
    avg_units = np.where(live, ss + q / 2.0, 0.0)
    cost = df["unit_cost"].to_numpy(dtype=float)
    orders = np.where(live, 52 * mu / np.maximum(q, 1.0), 0.0)
    return pd.DataFrame(
        {
            "position_id": df["position_id"].to_numpy(),
            "avg_inventory_value": avg_units * cost,
            "safety_stock_value": ss * cost,
            "holding_cost": avg_units * cost * df["holding_rate_total"].to_numpy(dtype=float),
            "ordering_cost": orders * df["order_cost"].to_numpy(dtype=float),
        }
    )
