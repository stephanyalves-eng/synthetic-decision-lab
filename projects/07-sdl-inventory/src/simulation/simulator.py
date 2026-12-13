"""MOQ-aware replenishment simulator for SDL Inventory.

Daily, vectorised over positions and replications. Each position follows a continuous-review
(s, Q) policy: when the inventory position (on hand + on order) is at or below the reorder point
s, it orders k lots of Q, with k the smallest number that lifts the position above s. Q is always
a multiple of the pack size and at least the MOQ (checked by the caller), so every order respects
both. Demand is gamma-Poisson (negative binomial) from the estimated weekly mean and
forecast-error sd; lead times are gamma from the supplier's estimated mean and sd; a receipt is
short with the supplier's estimated rate. Unmet demand is lost (no backorders), so stock on hand
never goes negative: the invariant is asserted every day.

Random draws are made in a fixed order for every day, replication and position whether or not an
order is placed, so two policies simulated with the same stream see the same demand and the same
lead-time draws (common random numbers) and their difference is a paired difference.
"""

from __future__ import annotations

from collections import defaultdict

import numpy as np

MAX_LT = 120


class InvariantError(AssertionError):
    pass


def simulate(
    inp: dict,
    rop: np.ndarray,
    q: np.ndarray,
    rng: np.random.Generator,
    reps: int,
    days: int,
    lt_mult: float = 1.0,
) -> dict:
    """Run `reps` replications of `days` days. `inp` holds per-position arrays:
    mu_week, sd_week, lt_mean, lt_sd (days), short_rate, short_fill, on_hand0, pipeline
    (list of (day, position index, quantity)). Returns per-(replication, position) totals."""
    P = len(rop)
    R = reps
    m = np.maximum(inp["mu_week"], 0.0) / 7.0
    var_d = np.maximum(inp["sd_week"] ** 2, inp["mu_week"]) / 7.0
    over = np.maximum(var_d - m, 1e-12)
    r_shape = np.where(m > 0, np.minimum(m**2 / over, 1e6), 1e6)
    scale = np.where(m > 0, m / r_shape, 0.0)
    lt_mean = np.maximum(inp["lt_mean"] * lt_mult, 1.0)
    lt_cv = np.clip(inp["lt_sd"] / np.maximum(inp["lt_mean"], 1e-9), 0.02, 2.0)
    lt_shape = 1.0 / lt_cv**2
    lt_scale = lt_mean * lt_cv**2
    short_rate, short_fill = inp["short_rate"], inp["short_fill"]
    rop64, q64 = rop.astype(np.int64), q.astype(np.int64)

    on_hand = np.broadcast_to(inp["on_hand0"].astype(np.int64), (R, P)).copy()
    on_order = np.zeros((R, P), dtype=np.int64)
    pending: dict[int, list] = defaultdict(list)
    for day, pidx, qty in inp["pipeline"]:
        pending[day].append(
            (
                np.arange(R) * P + pidx,
                np.full(R, qty, dtype=np.int64),
                np.full(R, qty, dtype=np.int64),
            )
        )
    dem = np.zeros((R, P))
    ful = np.zeros((R, P))
    inv_days = np.zeros((R, P))
    orders = np.zeros((R, P), dtype=np.int64)
    out_weeks = np.zeros((R, P))
    wk_lost = np.zeros((R, P))
    min_on_hand = 0
    oh, oo = on_hand.reshape(-1), on_order.reshape(-1)
    for d in range(1, days + 1):
        for flat, recv, ordq in pending.pop(d, ()):
            oh[flat] += recv
            oo[flat] -= ordq
        lam = rng.gamma(r_shape[None, :], scale[None, :], (R, P))
        demand = rng.poisson(lam)
        lt = np.clip(
            np.round(rng.gamma(lt_shape[None, :], lt_scale[None, :], (R, P))), 1, MAX_LT
        ).astype(np.int64)
        u = rng.random((R, P))
        served = np.minimum(demand, on_hand)
        on_hand -= served
        lost = demand - served
        dem += demand
        ful += served
        wk_lost += lost
        inv_days += on_hand
        ip = on_hand + on_order
        need = ip <= rop64[None, :]
        idx = np.flatnonzero(need.reshape(-1))
        if idx.size:
            p = idx % P
            k = (rop64[p] - ip.reshape(-1)[idx]) // q64[p] + 1
            qty = k * q64[p]
            short = u.reshape(-1)[idx] < short_rate[p]
            recv = np.where(short, np.maximum(1, np.floor(qty * short_fill[p])), qty).astype(
                np.int64
            )
            arr = d + lt.reshape(-1)[idx]
            oo[idx] += qty
            orders.reshape(-1)[idx] += 1
            for day in np.unique(arr):
                sel = arr == day
                pending[int(day)].append((idx[sel], recv[sel], qty[sel]))
        if d % 7 == 0:
            out_weeks += wk_lost > 0
            wk_lost[:] = 0
        mn = int(on_hand.min())
        min_on_hand = min(min_on_hand, mn)
        if mn < 0:
            raise InvariantError(f"stock on hand went negative on day {d}")
    return {
        "demand": dem, "fulfilled": ful, "inv_days": inv_days / days, "orders": orders,
        "stockout_weeks": out_weeks, "end_on_hand": on_hand.copy(), "min_on_hand": min_on_hand, "days": days,
    }  # fmt: skip
