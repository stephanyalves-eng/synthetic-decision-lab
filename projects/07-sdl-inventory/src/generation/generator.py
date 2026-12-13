"""SDL Inventory synthetic dataset generator (raw inventory tables and ground truth).

The world is built in the order of cause and effect (docs/kpi_definitions.md section 3):

1. Warehouses, categories, suppliers (true lead-time behaviour, quoted lead time, order cost) and
   SKUs (cost, price, MOQ and pack size from the SKU's own volume, service policy, lifecycle).
   A SKU is stocked at one warehouse and, for some, a second one: each (SKU, warehouse) is a
   position.
2. Demand per position: a yearly level from the category, growth, seasonality, weekly noise and
   lumpy order lines. Events are injected and labelled in ground truth only: obsolescence (demand
   collapses), demand spikes and supplier degradation (longer, more variable lead times).
3. The company's legacy replenishment policy (reorder point from the supplier's quoted lead time
   plus a fixed safety margin, order quantity as weeks of demand, at least the MOQ) runs day by day
   for two years. Lost sales are not backordered, so stock never goes negative. Orders, receipts
   (some short), weekly demand and weekly stock snapshots are the raw facts.

Keys are assigned in time order with a random tie-break, so an identifier never reveals whether a
SKU, position or order was touched by an event. Ground truth never enters a published table.
"""

# ruff: noqa: E501  (long config-style rows read better unwrapped)
from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.synthetic_core import DatasetGenerator, GenerationContext, GenerationResult

BUFFER = 160  # ring buffer of arrivals, days; longer than any lead time
MAX_LT = 120
STOP_WEEKS = 8  # no new orders in the 8 weeks before a discontinuation


def split_counts(shares, n: int, minimum: int = 0) -> list[int]:
    """Integer counts that sum to n, at least `minimum` each, largest remainder on the rest."""
    k = len(shares)
    rest = n - minimum * k
    if rest < 0:
        raise ValueError(f"{n} items cannot give {minimum} to each of {k} groups")
    raw = np.asarray(shares, dtype=float) / sum(shares) * rest
    base = np.floor(raw).astype(int)
    order = np.argsort(-(raw - base), kind="stable")
    base[order[: rest - base.sum()]] += 1
    return [int(b) + minimum for b in base]


def round_up_to(x: np.ndarray, pack: np.ndarray) -> np.ndarray:
    return (np.ceil(np.asarray(x, dtype=float) / pack) * pack).astype(np.int64)


class World:
    def __init__(self, ctx: GenerationContext) -> None:
        self.ctx = ctx
        self.cfg = ctx.config
        self.raw = ctx.config.raw
        self.seeds = ctx.seeds
        self.start = pd.Timestamp(self.raw["generation"]["start_date"])
        end = pd.Timestamp(self.raw["generation"]["end_date"])
        self.n_days = int((end - self.start).days) + 1
        assert self.start.weekday() == 0 and self.n_days % 7 == 0, "whole Monday-start weeks"
        self.n_weeks = self.n_days // 7
        self.weeks = pd.DatetimeIndex(
            [self.start + pd.Timedelta(days=7 * w) for w in range(self.n_weeks)]
        )
        self.cats = pd.DataFrame(self.raw["categories"])

    def rng(self, name: str) -> np.random.Generator:
        return self.seeds.rng(name)

    def count(self, name: str, minimum: int = 1) -> int:
        return self.cfg.count(self.raw["entities_demo"][name], minimum)

    def week_date(self, w) -> pd.DatetimeIndex:
        return self.start + pd.to_timedelta(np.asarray(w) * 7, unit="D")


# ------------------------------------------------------------------------------ dimensions
def build_period(w: World) -> pd.DataFrame:
    months = pd.period_range(w.weeks[0], w.weeks[-1], freq="M")
    rows = []
    for p in months:
        rows.append(
            {
                "period_key": p.year * 100 + p.month,
                "year": p.year,
                "quarter": (p.month - 1) // 3 + 1,
                "month": p.month,
                "month_label": p.start_time.strftime("%b %Y"),
                "period_start": p.start_time.normalize(),
                "period_end": p.end_time.normalize(),
            }
        )
    return pd.DataFrame(rows)


def build_suppliers(w: World):
    r, s = w.rng("suppliers"), w.raw["suppliers"]
    n = w.cfg.count(w.raw["entities_demo"]["suppliers"], w.raw["min_suppliers"])
    lo, hi = s["lead_time_days"]
    mean = np.clip(np.exp(r.normal(np.log(np.sqrt(lo * hi)), 0.45, n)), lo, hi)
    cv = r.uniform(*s["lead_time_cv"], n)
    short_p = r.uniform(*s["short_ship_prob"], n)
    quote = np.maximum(
        1, np.round(mean * (1 - s["quote_bias"]) * r.uniform(*s["quote_noise"], n))
    ).astype(int)
    order_cost = np.round(r.uniform(*s["order_cost"], n), 2)
    terms = r.choice(s["payment_terms_days"], n)
    dim = pd.DataFrame(
        {
            "supplier_id": np.arange(1, n + 1),
            "supplier_name": [f"Supplier {i:03d}" for i in range(1, n + 1)],
            "quoted_lead_time_days": quote,
            "order_cost": order_cost,
            "payment_terms_days": terms.astype(int),
        }
    )
    return dim, {"mean": mean, "cv": cv, "short_p": short_p}


def build_skus(w: World, n_sup: int):
    r = w.rng("skus")
    n = w.count("skus")
    cats = w.cats
    counts = split_counts(cats["sku_share"].tolist(), n)
    cat_of = r.permutation(np.repeat(cats["category_id"].to_numpy(), counts))
    ci = cat_of - 1
    med_c = np.array([c[0] for c in cats["unit_cost"]])[ci]
    sd_c = np.array([c[1] for c in cats["unit_cost"]])[ci]
    med_u = np.array([c[0] for c in cats["annual_units"]])[ci]
    sd_u = np.array([c[1] for c in cats["annual_units"]])[ci]
    cost = np.round(np.clip(np.exp(r.normal(np.log(med_c), sd_c * 0.6)), 0.05, 4000), 2)
    annual = np.clip(np.exp(r.normal(np.log(med_u), sd_u)), 4, 600_000)
    markup = cats["markup"].to_numpy()[ci] * r.uniform(0.8, 1.2, n)
    price = np.round(cost * (1 + markup), 2)
    pack_choices = np.array([p for p in cats["pack"]])
    pack = pack_choices[ci, r.integers(0, 3, n)].astype(int)
    lo, hi = w.raw["moq"]["cover_weeks"]
    moq = round_up_to(np.maximum(1, annual / 52 * r.uniform(lo, hi, n)), pack)
    pol = w.raw["service_policies"]
    pcounts = split_counts([p["share"] for p in pol], n)
    policy = r.permutation(np.repeat([p["policy_id"] for p in pol], pcounts))
    supplier = r.integers(1, n_sup + 1, n)
    nw = w.n_weeks
    st = w.raw["stocking"]
    launch = np.zeros(n, dtype=int)
    disc = np.full(n, nw, dtype=int)
    order = r.permutation(n)
    k_l, k_d = int(round(st["launch_share"] * n)), int(round(st["discontinue_share"] * n))
    launch[order[:k_l]] = r.integers(4, int(0.7 * nw), k_l)
    disc[order[k_l : k_l + k_d]] = r.integers(int(0.73 * nw), nw - 4, k_d)
    sku = pd.DataFrame(
        {
            "sku_id": np.arange(1, n + 1),
            "sku_code": [f"SKU-{i:05d}" for i in range(1, n + 1)],
            "sku_name": [
                f"{cats['name'].iloc[c]} {i:05d}" for i, c in zip(range(1, n + 1), ci, strict=True)
            ],
            "category_id": cat_of,
            "supplier_id": supplier,
            "policy_id": policy,
            "unit_cost": cost,
            "unit_price": price,
            "order_multiple": pack,
            "moq_units": moq,
            "launch_date": pd.Series(w.week_date(launch)).where(launch > 0),
            "discontinued_date": pd.Series(w.week_date(disc)).where(disc < nw),
        }
    )
    return sku, {"annual": annual, "launch": launch, "disc": disc}


def build_positions(w: World, n_sku: int):
    r = w.rng("positions")
    whs = pd.DataFrame(w.raw["warehouses"])
    share = whs["demand_share"].to_numpy() / whs["demand_share"].sum()
    primary = r.choice(whs["warehouse_id"].to_numpy(), n_sku, p=share)
    second = r.random(n_sku) < w.raw["stocking"]["second_location_share"]
    sec_wh = np.array([r.choice([x for x in whs["warehouse_id"] if x != p]) for p in primary])
    split = r.uniform(*w.raw["stocking"]["second_location_demand_split"], n_sku)
    rows = []
    for i in range(n_sku):
        rows.append((i + 1, int(primary[i]), 1.0 if not second[i] else float(split[i])))
        if second[i]:
            rows.append((i + 1, int(sec_wh[i]), 1.0 - float(split[i])))
    pos = pd.DataFrame(rows, columns=["sku_id", "warehouse_id", "demand_share"])
    pos.insert(0, "position_id", np.arange(1, len(pos) + 1))
    return whs, pos


# ------------------------------------------------------------------------------ events
def draw_events(w: World, sku, pos, base, sup_truth):
    """Event parameters per position/supplier plus the label table (ground truth only)."""
    r = w.rng("events")
    ev = w.raw["events"]
    nw = w.n_weeks
    n_sku = len(sku)
    labels = []
    obs_start = np.full(n_sku, -1)
    eligible = np.flatnonzero((base["disc"] == nw) & (base["launch"] < 40))
    k = min(len(eligible), max(1, int(round(ev["obsolescence"]["share"] * n_sku))))
    pick = r.choice(eligible, k, replace=False) if len(eligible) else np.array([], dtype=int)
    obs_start[pick] = r.integers(*ev["obsolescence"]["start_week"], len(pick))
    for i in pick:
        labels.append(
            (
                "obsolescence",
                "sku",
                int(i) + 1,
                int(obs_start[i]),
                int(obs_start[i]) + ev["obsolescence"]["decay_weeks"],
                0.0,
            )
        )
    n_pos = len(pos)
    spike_w0 = np.full(n_pos, -1)
    spike_w1 = np.full(n_pos, -1)
    spike_f = np.ones(n_pos)
    k = max(1, int(round(ev["demand_spike"]["share"] * n_pos)))
    for p in r.choice(n_pos, min(k, n_pos), replace=False):
        d = int(r.integers(*ev["demand_spike"]["weeks"]))
        s0 = int(r.integers(max(8, int(base["launch"][pos["sku_id"].iat[p] - 1]) + 4), nw - d))
        spike_w0[p], spike_w1[p], spike_f[p] = s0, s0 + d, r.uniform(*ev["demand_spike"]["factor"])
        labels.append(
            (
                "demand_spike",
                "position",
                int(pos["position_id"].iat[p]),
                s0,
                s0 + d,
                float(spike_f[p]),
            )
        )
    n_sup = len(sup_truth["mean"])
    deg_w = np.full(n_sup, -1)
    deg_f = np.ones(n_sup)
    k = max(1, int(round(ev["supplier_degradation"]["share"] * n_sup)))
    for s in r.choice(n_sup, min(k, n_sup), replace=False):
        deg_w[s] = int(r.integers(*ev["supplier_degradation"]["start_week"]))
        deg_f[s] = r.uniform(*ev["supplier_degradation"]["lead_time_factor"])
        labels.append(
            ("supplier_degradation", "supplier", int(s) + 1, int(deg_w[s]), nw, float(deg_f[s]))
        )
    lab = pd.DataFrame(
        labels, columns=["event_type", "entity", "entity_id", "start_week", "end_week", "magnitude"]
    )
    return {
        "obs_start": obs_start,
        "spike_w0": spike_w0,
        "spike_w1": spike_w1,
        "spike_f": spike_f,
        "deg_w": deg_w,
        "deg_f": deg_f,
    }, lab


def demand_surface(w: World, sku, pos, base, evs):
    """Expected weekly demand per position and week (weeks x positions), before weekly noise."""
    r = w.rng("demand_level")
    nw, n_pos = w.n_weeks, len(pos)
    si = pos["sku_id"].to_numpy() - 1
    cats = w.cats
    ci = sku["category_id"].to_numpy()[si] - 1
    mu0 = base["annual"][si] * pos["demand_share"].to_numpy() / 52.0
    d = w.raw["demand"]
    growth = r.normal(d["trend_mean"], d["trend_sd"], len(sku))[si]
    wk = np.arange(nw)[:, None].astype(float)
    trend = np.exp(growth[None, :] * wk / 52.0)
    amp = np.array([c[0] for c in cats["season"]])[ci]
    peak = np.array([c[1] for c in cats["season"]])[ci]
    season = 1 + amp[None, :] * np.cos(2 * np.pi * (wk - peak[None, :]) / 52.0)
    level = trend * season
    # obsolescence: linear collapse to a residual level over decay_weeks, then flat
    o0 = evs["obs_start"][si]
    dec = float(w.raw["events"]["obsolescence"]["decay_weeks"])
    resid = d["zero_weeks_after_obsolescence"]
    frac = np.clip((wk - o0[None, :]) / dec, 0, 1)
    obs = np.where(o0[None, :] >= 0, 1 - (1 - resid) * frac, 1.0)
    # spikes
    s0, s1, sf = evs["spike_w0"][None, :], evs["spike_w1"][None, :], evs["spike_f"][None, :]
    spike = np.where((wk >= s0) & (wk < s1) & (s0 >= 0), sf, 1.0)
    shape = r.uniform(*d["sigma_noise_shape"], n_pos)
    noise = r.gamma(shape[None, :], 1.0 / shape[None, :], (nw, n_pos))
    expected = mu0[None, :] * level * obs * spike
    return mu0, expected, noise, shape


# ------------------------------------------------------------------------------ simulation
def simulate_history(w: World, sku, sup, sup_truth, pos, base, evs, mu0, expected, noise):
    """Run the legacy replenishment policy for every day of the history."""
    r_dem, r_lt, r_pol = w.rng("demand_daily"), w.rng("lead_time"), w.rng("legacy_policy")
    P, nw, nd = len(pos), w.n_weeks, w.n_days
    si = pos["sku_id"].to_numpy() - 1
    ci = sku["category_id"].to_numpy()[si] - 1
    line_qty = w.cats["line_qty"].to_numpy(dtype=float)[ci]
    supp = sku["supplier_id"].to_numpy()[si] - 1
    pack = sku["order_multiple"].to_numpy()[si]
    moq = sku["moq_units"].to_numpy()[si]
    # position share of the SKU's MOQ: keep the SKU MOQ (the supplier's rule is per order)
    launch = base["launch"][si]
    disc = base["disc"][si]
    quoted = sup["quoted_lead_time_days"].to_numpy()[supp].astype(float)
    lam = expected * noise / 7.0 / line_qty[None, :]  # order lines per day, by week
    lg = w.raw["legacy_policy"]
    wkf = np.arange(nw)[:, None]
    active_w = (wkf >= launch[None, :]) & (wkf < disc[None, :])

    def policy(mu_est):
        rop = np.ceil(mu_est * (quoted / 7.0 + lg["safety_weeks"])).astype(np.int64)
        q = np.maximum(moq, round_up_to(np.maximum(1.0, lg["order_weeks"] * mu_est), pack))
        return rop, q

    mu_ref = expected[
        np.clip(launch, 0, nw - 1), np.arange(P)
    ]  # level at the start of the SKU's life
    mu1 = mu_ref * np.exp(r_pol.normal(0, lg["estimate_noise_sd"], P))
    rop, q = policy(mu1)
    rop1, q1 = rop.copy(), q.copy()
    pol_rows = [(np.arange(P), np.maximum(launch, 0), rop1, q1)]
    on_hand = np.zeros(P, dtype=np.int64)
    on_order = np.zeros(P, dtype=np.int64)
    ring_recv = np.zeros((BUFFER, P), dtype=np.int64)
    ring_ord = np.zeros((BUFFER, P), dtype=np.int64)
    # opening stock for positions that exist from the first week
    first = launch == 0
    on_hand[first] = np.round(
        r_pol.uniform(*lg["initial_stock"], first.sum()) * (rop[first] + q[first] / 2)
    ).astype(np.int64)
    tm = w.raw["suppliers"]
    deg_mult = np.ones((nw, len(sup)))
    deg_cv = np.zeros((nw, len(sup)))
    for s in np.flatnonzero(evs["deg_w"] >= 0):
        deg_mult[evs["deg_w"][s] :, s] = evs["deg_f"][s]
        deg_cv[evs["deg_w"][s] :, s] = w.raw["events"]["supplier_degradation"]["cv_add"]

    dem_w = np.zeros((nw, P), dtype=np.int64)
    ful_w = np.zeros((nw, P), dtype=np.int64)
    recv_w = np.zeros((nw, P), dtype=np.int64)
    out_w = np.zeros((nw, P), dtype=np.int16)
    oh_end = np.zeros((nw, P), dtype=np.int64)
    oo_end = np.zeros((nw, P), dtype=np.int64)
    oh_sum = np.zeros((nw, P), dtype=np.float64)
    orders = []
    realized_2024 = np.zeros(P)
    for d in range(nd):
        wk = d // 7
        act = active_w[wk]
        if d % 7 == 0:
            new = launch == wk  # a new position receives its first delivery
            new &= wk > 0
            if new.any():
                on_hand[new] += q[new]
                recv_w[wk, new] += q[new]
        if d == 364:  # yearly refresh from the 2024 history, for positions that existed
            existed = launch < 52
            active_weeks = np.maximum(1, np.minimum(52, disc) - launch)
            mu2 = realized_2024 / active_weeks * np.exp(r_pol.normal(0, 0.10, P))
            rop2, q2 = policy(np.maximum(mu2, 0.05))
            rop = np.where(existed, rop2, rop)
            q = np.where(existed, q2, q)
            pol_rows.append(
                (np.flatnonzero(existed), np.full(existed.sum(), 52), rop2[existed], q2[existed])
            )
        slot = d % BUFFER
        arr = ring_recv[slot] * act
        on_hand += arr
        on_order -= ring_ord[slot]
        recv_w[wk] += arr
        ring_recv[slot] = 0
        ring_ord[slot] = 0
        on_order[~act] = 0
        lines = r_dem.poisson(lam[wk])
        units = (lines + r_dem.poisson(lines * (line_qty - 1.0))) * act
        ful = np.minimum(units, on_hand)
        on_hand -= ful
        dem_w[wk] += units
        ful_w[wk] += ful
        out_w[wk] += units > ful
        oh_sum[wk] += on_hand
        if d < 364:
            realized_2024 += units
        ip = on_hand + on_order
        need = act & (ip <= rop) & ~((disc < nw) & (wk >= disc - STOP_WEEKS))
        idx = np.flatnonzero(need)
        if idx.size:
            k = (rop[idx] - ip[idx]) // q[idx] + 1
            qty = k * q[idx]
            ss = supp[idx]
            mean = sup_truth["mean"][ss] * deg_mult[wk, ss]
            cv = sup_truth["cv"][ss] + deg_cv[wk, ss]
            shape = 1.0 / cv**2
            lt = np.clip(np.round(r_lt.gamma(shape, mean / shape)), 1, MAX_LT).astype(np.int64)
            short = r_lt.random(idx.size) < sup_truth["short_p"][ss]
            recv = np.where(
                short,
                np.maximum(1, np.floor(qty * r_lt.uniform(*tm["short_ship_fill"], idx.size))),
                qty,
            ).astype(np.int64)
            arr_day = d + lt
            np.add.at(ring_recv, (arr_day % BUFFER, idx), recv)
            np.add.at(ring_ord, (arr_day % BUFFER, idx), qty)
            on_order[idx] += qty
            orders.append((np.full(idx.size, d), idx, qty, recv, arr_day))
        if d % 7 == 6:
            oh_end[wk] = on_hand
            oo_end[wk] = on_order
    return {
        "active_w": active_w, "dem_w": dem_w, "ful_w": ful_w, "recv_w": recv_w, "out_w": out_w,
        "oh_end": oh_end, "oo_end": oo_end, "oh_avg": oh_sum / 7.0, "orders": orders, "pol_rows": pol_rows,
        "line_qty": line_qty, "supp": supp,
    }  # fmt: skip


# ------------------------------------------------------------------------------ tables
def build_tables(w: World, sku, sup, pos, base, sim, mu0, expected):
    r = w.rng("keys")
    nw, P = w.n_weeks, len(pos)
    act = sim["active_w"]
    wi, pi = np.nonzero(act)
    week_start = w.week_date(wi)
    pos_id = pos["position_id"].to_numpy()[pi]
    demand = pd.DataFrame(
        {
            "position_id": pos_id,
            "week_start": week_start,
            "units_demanded": sim["dem_w"][wi, pi],
            "units_fulfilled": sim["ful_w"][wi, pi],
        }
    )
    inv = pd.DataFrame(
        {
            "position_id": pos_id,
            "week_start": week_start,
            "on_hand_end": sim["oh_end"][wi, pi],
            "on_hand_avg": np.round(sim["oh_avg"][wi, pi], 3),
            "on_order_end": sim["oo_end"][wi, pi],
            "units_received": sim["recv_w"][wi, pi],
            "stockout_days": sim["out_w"][wi, pi].astype(int),
        }
    )
    # orders
    od = np.concatenate([o[0] for o in sim["orders"]]) if sim["orders"] else np.array([], dtype=int)
    cols = [
        np.concatenate([o[k] for o in sim["orders"]]) if sim["orders"] else np.array([], dtype=int)
        for k in range(1, 5)
    ]
    oidx, qty, recv, arr_day = cols
    disc = base["disc"][pos["sku_id"].to_numpy()[oidx] - 1]
    arr_week = arr_day // 7
    cancelled = (arr_week >= disc) & (disc < nw)
    status = np.where(cancelled, "cancelled", np.where(arr_day >= w.n_days, "open", "received"))
    supplier_id = sim["supp"][oidx] + 1
    quote = sup["quoted_lead_time_days"].to_numpy()[supplier_id - 1]
    sk = pos["sku_id"].to_numpy()[oidx] - 1
    cost = sku["unit_cost"].to_numpy()[sk]
    pr = w.raw["price"]
    paid = np.round(
        cost
        * np.exp(r.normal(0, pr["paid_noise_sd"], len(od)))
        * (1 + pr["inflation_per_year"]) ** (od / 365.0),
        4,
    )
    tie = r.random(len(od))
    order = np.lexsort((tie, od))
    new_id = np.empty(len(od), dtype=np.int64)
    new_id[order] = np.arange(1, len(od) + 1)
    receipt = pd.Series(w.start + pd.to_timedelta(arr_day, unit="D")).where(status == "received")
    orders = pd.DataFrame(
        {
            "order_id": new_id,
            "position_id": pos["position_id"].to_numpy()[oidx],
            "supplier_id": supplier_id,
            "order_date": w.start + pd.to_timedelta(od, unit="D"),
            "promised_date": w.start + pd.to_timedelta(od + quote, unit="D"),
            "receipt_date": receipt,
            "qty_ordered": qty,
            "qty_received": np.where(status == "received", recv, 0),
            "unit_cost_paid": paid,
            "status": status,
        }
    ).sort_values("order_id", ignore_index=True)
    # policy parameters in force (a row per revision)
    rows = []
    for idx, wk, rop, q in sim["pol_rows"]:
        rows.append(
            pd.DataFrame(
                {
                    "position_id": pos["position_id"].to_numpy()[idx],
                    "effective_date": w.week_date(wk),
                    "reorder_point": rop[idx] if len(rop) == P else rop,
                    "order_quantity": q[idx] if len(q) == P else q,
                }
            )
        )
    policy = pd.concat(rows, ignore_index=True).sort_values(
        ["position_id", "effective_date"], ignore_index=True
    )
    return demand, inv, orders, policy


# ------------------------------------------------------------------------------ generator
class InventoryGenerator(DatasetGenerator):
    project = "07-sdl-inventory"

    def generate(self, ctx: GenerationContext) -> GenerationResult:
        w = World(ctx)
        period = build_period(w)
        sup, sup_truth = build_suppliers(w)
        sku, base = build_skus(w, len(sup))
        whs, pos = build_positions(w, len(sku))
        evs, labels = draw_events(w, sku, pos, base, sup_truth)
        mu0, expected, noise, shape = demand_surface(w, sku, pos, base, evs)
        sim = simulate_history(w, sku, sup, sup_truth, pos, base, evs, mu0, expected, noise)
        demand, inv, orders, policy = build_tables(w, sku, sup, pos, base, sim, mu0, expected)
        dim_wh = whs[["warehouse_id", "name", "region"]].rename(columns={"name": "warehouse_name"})
        dim_cat = w.cats[["category_id", "name", "holding_rate", "markup"]].rename(
            columns={"name": "category_name"}
        )
        dim_pol = pd.DataFrame(w.raw["service_policies"])[
            ["policy_id", "name", "target_fill_rate"]
        ].rename(columns={"name": "policy_name"})
        dim_pos = pos[["position_id", "sku_id", "warehouse_id"]].copy()
        dim_pos["stocking_start"] = w.week_date(base["launch"][pos["sku_id"].to_numpy() - 1])
        tables = {
            "dim_period": period,
            "dim_warehouse": dim_wh,
            "dim_category": dim_cat,
            "dim_service_policy": dim_pol,
            "dim_supplier": sup,
            "dim_sku": sku,
            "dim_position": dim_pos,
            "policy_parameter": policy,
            "demand_history": demand,
            "inventory_position": inv,
            "replenishment_order": orders,
        }
        lab = labels.copy()
        lab.insert(0, "event_id", np.arange(1, len(lab) + 1))
        lab["start_date"] = w.week_date(lab["start_week"].to_numpy())
        lab["end_date"] = w.week_date(np.minimum(lab["end_week"].to_numpy(), w.n_weeks))
        truth_pos = pd.DataFrame(
            {
                "position_id": pos["position_id"],
                "true_weekly_demand_2025": expected[52:].mean(axis=0),
                "true_line_quantity": sim["line_qty"],
                "obsolescence_start_week": evs["obs_start"][pos["sku_id"].to_numpy() - 1],
            }
        )
        truth_sup = pd.DataFrame(
            {
                "supplier_id": sup["supplier_id"],
                "true_lead_time_mean": sup_truth["mean"],
                "true_lead_time_cv": sup_truth["cv"],
                "true_short_ship_prob": sup_truth["short_p"],
                "degradation_start_week": evs["deg_w"],
                "degradation_factor": evs["deg_f"],
            }
        )
        gt = {"gt_event": lab, "gt_position_truth": truth_pos, "gt_supplier_truth": truth_sup}
        return GenerationResult(tables=tables, ground_truth=gt)
