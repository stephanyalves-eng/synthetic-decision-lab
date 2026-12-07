"""SDL Control synthetic dataset generator (raw tables and ground truth).

One daily replenishment simulation, vectorized over SKUs, produces every fact table so that they
agree by construction: purchase orders are placed by a reorder-point policy that assumes the
PROMISED lead time; each shipment draws its delay from the supplier's hidden profile and from the
injected disruptions; stock rises only on the received date; customer demand is served from
on-hand and the shortfall becomes backorder (cancelled after a patience limit). A delayed shipment
therefore lowers availability and raises stockout and backorder (causal rules applied before the
sampling noise of demand and delays). Ground truth (supplier profiles, injected disruptions) goes
to separate tables and never to model features.

The simulation starts `pre_window_days` before the window so that the window begins in steady
state; purchase orders placed in that warm-up that are still open at the window start appear in
the tables as pipeline (`pipeline_at_start`).
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.synthetic_core import (
    DatasetGenerator,
    GenerationContext,
    GenerationResult,
    build_calendar,
)

PROFILES = ("reliable", "erratic", "chronically_late", "short_shipper")
MODES = ("road", "ocean", "air")


def _exact_counts(shares: dict[str, float], n: int) -> list[tuple[str, int]]:
    """Largest-remainder allocation of n items to shares (exact total, stable order)."""
    raw = {k: v * n for k, v in shares.items()}
    base = {k: int(np.floor(v)) for k, v in raw.items()}
    left = n - sum(base.values())
    order = sorted(raw, key=lambda k: raw[k] - base[k], reverse=True)
    for k in order[:left]:
        base[k] += 1
    return [(k, base[k]) for k in shares]


class _Dims:
    """Dimension data held as arrays (0-based positions; ids are position + 1)."""


def build_dimensions(ctx: GenerationContext) -> tuple[_Dims, dict[str, pd.DataFrame]]:
    cfg, raw = ctx.config, ctx.config.raw
    demo, sup_cfg, dem = raw["entities_demo"], raw["supply"], raw["demand"]
    rep, beh = raw["replenishment"], raw["supplier_behavior"]
    n_sup = cfg.count(demo["suppliers"], minimum=len(PROFILES))
    n_sku = cfg.count(demo["skus"])
    dcs = raw["warehouses"]
    n_dc = len(dcs)
    d = _Dims()

    # --- suppliers ---------------------------------------------------------------------------
    rng = ctx.seeds.rng("control.suppliers")
    profile = np.concatenate([[p] * c for p, c in _exact_counts(raw["supplier_profiles"], n_sup)])
    profile = rng.permutation(profile)
    size = rng.choice(list(sup_cfg["size_mix"]), size=n_sup, p=list(sup_cfg["size_mix"].values()))
    mode = rng.choice(list(sup_cfg["mode_mix"]), size=n_sup, p=list(sup_cfg["mode_mix"].values()))
    lead = np.array(
        [
            rng.integers(sup_cfg["lead_days_by_mode"][m][0], sup_cfg["lead_days_by_mode"][m][1] + 1)
            for m in mode
        ]
    )
    region = rng.integers(1, 7, size=n_sup)
    d.n_sup, d.n_sku, d.n_dc = n_sup, n_sku, n_dc
    d.profile, d.mode, d.lead = profile, mode, lead
    dim_supplier = pd.DataFrame(
        {
            "supplier_id": np.arange(1, n_sup + 1),
            "supplier_name": [f"Supplier {i:04d}" for i in range(1, n_sup + 1)],
            "region": [f"Region {r}" for r in region],
            "country_code": [f"C{r:02d}" for r in region],
            "supplier_size": size,
            "promised_lead_days": lead,
            "shipping_mode": mode,
        }
    )
    gt_supplier = pd.DataFrame(
        {
            "supplier_id": np.arange(1, n_sup + 1),
            "profile": profile,
            "p_delay": [beh[p]["p_delay"] for p in profile],
            "mean_delay_days": [beh[p]["mean_delay_days"] for p in profile],
            "transit_sigma": [beh[p]["transit_sigma"] for p in profile],
            "short_prob": [beh[p]["short_prob"] for p in profile],
        }
    )
    d.gt_supplier = gt_supplier

    # --- warehouses and SKUs ------------------------------------------------------------------
    dim_warehouse = pd.DataFrame(
        {
            "warehouse_id": [w["warehouse_id"] for w in dcs],
            "warehouse_name": [w["name"] for w in dcs],
            "region": [f"Region {i}" for i in range(1, n_dc + 1)],
            "demand_share": [w["demand_share"] for w in dcs],
        }
    )
    rng = ctx.seeds.rng("control.skus")
    mu = np.clip(
        rng.lognormal(np.log(dem["mu_median"]), dem["mu_sigma"], n_sku),
        dem["mu_clip"][0],
        dem["mu_clip"][1],
    )
    order = np.argsort(-mu)
    cum = np.cumsum(mu[order]) / mu.sum()
    abc = np.empty(n_sku, dtype="<U1")
    cuts = dem["abc_volume_cut"]
    # the SKU that crosses a cut-off stays in the higher class
    abc[order] = np.where(
        cum - mu[order] / mu.sum() < cuts[0],
        "A",
        np.where(cum - mu[order] / mu.sum() < cuts[1], "B", "C"),
    )
    cat = rng.integers(0, dem["categories"], n_sku)
    unit_cost = np.round(
        rng.lognormal(np.log(dem["unit_cost_median"]), dem["unit_cost_sigma"], n_sku), 2
    )
    unit_cost = np.maximum(unit_cost, 0.5)
    unit_price = np.round(unit_cost * rng.uniform(*dem["price_markup"], n_sku), 2)
    w = np.array([sup_cfg["size_weight"][s] for s in size], dtype=float)
    sku_sup = rng.choice(n_sup, size=n_sku, p=w / w.sum())
    shares = np.array([x["demand_share"] for x in dcs], dtype=float)
    sku_dc = rng.choice(n_dc, size=n_sku, p=shares / shares.sum())
    pre = int(sup_cfg["pre_window_days"])
    start = pd.Timestamp(cfg.start_date)
    end = pd.Timestamp(cfg.end_date)
    n_days = (end - start).days + 1
    if start.day_of_week != 0 or n_days % 7 != 0:
        raise ValueError("window must be whole ISO weeks (start on a Monday, length multiple of 7)")
    launch_day = np.full(n_sku, -10_000, dtype=int)
    n_launch = int(round(dem["launch_share"] * n_sku))
    if n_launch:
        pick = rng.choice(n_sku, size=n_launch, replace=False)
        launch_day[pick] = rng.integers(14, max(15, n_days - 60), size=n_launch)
    d.mu, d.abc, d.cat, d.unit_cost = mu, abc, cat, unit_cost
    d.sku_sup, d.sku_dc, d.launch_day = sku_sup, sku_dc, launch_day
    d.pre, d.n_days, d.start, d.end = pre, n_days, start, end
    d.K = pre + n_days

    # replenishment policy (assumed lead time, planner's noisy demand estimate)
    plan_mu = mu * rng.lognormal(0.0, rep["planning_noise_sigma"], n_sku)
    prom = lead[sku_sup].astype(float)
    safety = rep["safety_days_base"] + rep["safety_lead_fraction"] * prom
    s_days = prom + safety
    S_days = s_days + rep["order_cycle_days"]
    # Lines are lumpy (mean size mu / line rate), so the planner also keeps `safety_lines` typical
    # customer lines in stock on top of the days of cover.
    rate = np.array([dem["lines_per_day"][c] for c in abc]) * ctx.seeds.rng(
        "control.linerate"
    ).lognormal(0, dem["lines_sigma"], n_sku)
    d.base_lines = rate
    line_size = mu / np.maximum(rate, 1e-9)
    s_qty = np.ceil(plan_mu * s_days + rep["safety_lines"] * line_size).astype(int)
    S_qty = np.maximum(
        s_qty + 1, np.ceil(plan_mu * S_days + rep["safety_lines"] * line_size).astype(int)
    )
    d.s_qty, d.S_qty = s_qty, S_qty
    d.order_start = np.where(launch_day > -10_000, launch_day - lead[sku_sup] - 7, -10_000)
    dim_sku = pd.DataFrame(
        {
            "sku_id": np.arange(1, n_sku + 1),
            "sku_name": [f"SKU {i:05d}" for i in range(1, n_sku + 1)],
            "category": [f"Category {c + 1}" for c in cat],
            "abc_class": abc,
            "unit_cost": unit_cost,
            "unit_price": unit_price,
            "primary_supplier_id": sku_sup + 1,
            "launch_date": [
                (start + pd.Timedelta(days=int(x))).normalize()
                if x > -10_000
                else start - pd.Timedelta(days=365)
                for x in launch_day
            ],
        }
    )
    dim_sku_dc = pd.DataFrame(
        {
            "sku_id": np.arange(1, n_sku + 1),
            "warehouse_id": sku_dc + 1,
            "reorder_point_days": np.round(s_days, 2),
            "order_up_to_days": np.round(S_days, 2),
            "safety_stock_days": np.round(safety, 2),
        }
    )
    cal = build_calendar(
        (start - pd.Timedelta(days=pre)).strftime("%Y-%m-%d"), end.strftime("%Y-%m-%d")
    )
    cal["week_start"] = cal["date"] - pd.to_timedelta(cal["day_of_week"], unit="D")
    iso = cal["date"].dt.isocalendar()
    cal["week_key"] = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).astype(int)
    cal["in_window"] = cal["date"] >= start
    return d, {
        "dim_calendar": cal,
        "dim_supplier": dim_supplier,
        "dim_warehouse": dim_warehouse,
        "dim_sku": dim_sku,
        "dim_sku_dc": dim_sku_dc,
    }


def build_disruptions(ctx: GenerationContext, d: _Dims) -> pd.DataFrame:
    """Injected disruptions (ground truth). Days are window days (0 = first day of the window)."""
    spec = ctx.config.raw["control_anomalies"]
    rng = ctx.seeds.rng("control.disruptions")
    rows = []
    n = 0
    for kind, s in spec.items():
        for _ in range(int(s["count"])):
            length = int(rng.integers(s["days"][0], s["days"][1] + 1))
            length = min(length, max(1, d.n_days // 4))
            first = int(rng.integers(20, max(21, d.n_days - length - 30)))
            n += 1
            row = {
                "disruption_id": n,
                "kind": kind,
                "supplier_id": None,
                "warehouse_id": None,
                "category": None,
                "start_day": first,
                "end_day": first + length - 1,
                "severity": 0.0,
            }
            if kind == "supplier_outage":
                row["supplier_id"] = int(rng.integers(1, d.n_sup + 1))
                row["severity"] = float(length)
            elif kind == "lane_congestion":
                row["warehouse_id"] = int(rng.integers(1, d.n_dc + 1))
                row["severity"] = float(
                    rng.integers(s["extra_transit_days"][0], s["extra_transit_days"][1] + 1)
                )
            else:
                row["category"] = (
                    f"Category {int(rng.integers(1, ctx.config.raw['demand']['categories'] + 1))}"
                )
                row["severity"] = float(rng.uniform(*s["multiplier"]))
            rows.append(row)
    # explicit scenario disruptions (config `scenario_disruptions`, used by the scenario runner)
    sup_rank = np.argsort(-np.bincount(d.sku_sup, minlength=d.n_sup), kind="stable")
    for spec_s in ctx.config.raw.get("scenario_disruptions", []):
        kind = spec_s["kind"]
        first = int(spec_s["start_day"])
        last = first + int(spec_s["days"]) - 1
        if kind == "supplier_outage":
            targets = [
                {"supplier_id": int(i) + 1} for i in sup_rank[: int(spec_s["top_n_suppliers"])]
            ]
        elif kind == "lane_congestion":
            ids = spec_s.get("warehouse_ids") or list(range(1, d.n_dc + 1))
            targets = [{"warehouse_id": int(i)} for i in ids]
        else:
            targets = [{"category": str(c)} for c in spec_s["categories"]]
        for tgt in targets:
            n += 1
            rows.append(
                {
                    "disruption_id": n,
                    "kind": kind,
                    "supplier_id": None,
                    "warehouse_id": None,
                    "category": None,
                    "start_day": first,
                    "end_day": last,
                    "severity": float(spec_s["severity"]),
                    **tgt,
                }
            )
    cols = [
        "disruption_id",
        "kind",
        "supplier_id",
        "warehouse_id",
        "category",
        "start_day",
        "end_day",
        "severity",
    ]
    out = pd.DataFrame(rows, columns=cols)
    out["start_date"] = d.start + pd.to_timedelta(out["start_day"], unit="D")
    out["end_date"] = d.start + pd.to_timedelta(out["end_day"], unit="D")
    return out


def build_sales_lines(ctx: GenerationContext, d: _Dims, gt: pd.DataFrame) -> dict[str, np.ndarray]:
    """Customer order lines for every simulated day (warm-up included), cell-major order."""
    dem = ctx.config.raw["demand"]
    rng = ctx.seeds.rng("control.demand")
    K, n = d.K, d.n_sku
    dates = pd.date_range(d.start - pd.Timedelta(days=d.pre), periods=K)
    month = dates.month.to_numpy()
    dow = dates.day_of_week.to_numpy()
    dowf = np.array(dem["dow_factors"], dtype=float)
    dowf = (dowf / dowf.mean())[dow]
    n_cat = dem["categories"]
    peak = (np.arange(n_cat) * 12 // n_cat) + 1
    season = 1.0 + dem["seasonal_amplitude"] * np.cos(
        2 * np.pi * (month[None, :] - peak[d.cat][:, None]) / 12.0
    )
    spike = np.ones((n, K))
    for r in gt[gt["kind"] == "demand_spike"].itertuples():
        skus = np.where(d.cat == int(str(r.category).split()[-1]) - 1)[0]
        spike[np.ix_(skus, np.arange(d.pre + r.start_day, d.pre + r.end_day + 1))] *= r.severity
    base_lines = d.base_lines
    shape = dem["noise_shape"]
    lam = (
        base_lines[:, None]
        * season
        * dowf[None, :]
        * spike
        * rng.gamma(shape, 1 / shape, size=(n, K))
    )
    launch_k = d.pre + d.launch_day
    after = np.arange(K)[None, :] >= np.maximum(launch_k, 0)[:, None]
    lam = np.where(after, lam, 0.0)
    n_lines = rng.poisson(lam)
    cell = np.repeat(np.arange(n * K), n_lines.ravel())
    sku_i = cell // K
    day_k = cell % K
    mean_q = np.maximum(d.mu / np.maximum(base_lines, 1e-9) - 1.0, 0.0)
    qty = 1 + rng.poisson(mean_q[sku_i] * rng.gamma(2.0, 0.5, size=len(cell)))
    return {"sku": sku_i, "day": day_k, "qty": qty.astype(np.int64)}


def simulate(
    ctx: GenerationContext, d: _Dims, lines: dict[str, np.ndarray], gt: pd.DataFrame
) -> dict:
    """Daily replenishment simulation. Returns arrays for every fact table."""
    raw = ctx.config.raw
    sup, rep, beh = raw["supply"], raw["replenishment"], raw["supplier_behavior"]
    rng = ctx.seeds.rng("control.sim")
    n, K, pre, T = d.n_sku, d.K, d.pre, d.n_days
    P = int(rep["backorder_patience_days"])
    # demand per cell and cell-level fill land here; line level is allocated afterwards
    D = np.zeros((n, K), dtype=np.int64)
    np.add.at(D, (lines["sku"], lines["day"]), lines["qty"])

    on_hand = np.where(d.launch_day > -10_000, 0, d.S_qty).astype(np.int64)
    on_order = np.zeros(n, dtype=np.int64)
    backlog = np.zeros((n, P + 1), dtype=np.int64)
    pending_recv = np.zeros((n, K), dtype=np.int64)
    pending_ord = np.zeros((n, K), dtype=np.int64)

    fill = np.zeros((n, T), dtype=np.int64)
    short = np.zeros((n, T), dtype=np.int64)
    snap_days = [t for t in range(T) if t % 7 == 6]
    snap = {
        k: np.zeros((n, len(snap_days)), dtype=np.int64)
        for k in ("on_hand", "on_order", "backorder")
    }
    open_on_hand = np.zeros(n, dtype=np.int64)
    adj_rows, clear_rows, cancel_rows = [], [], []

    # supplier arrays
    p_delay = np.array([beh[p]["p_delay"] for p in d.profile])
    m_delay = np.array([beh[p]["mean_delay_days"] for p in d.profile])
    t_sigma = np.array([beh[p]["transit_sigma"] for p in d.profile])
    s_prob = np.array([beh[p]["short_prob"] for p in d.profile])
    s_lo = np.array([beh[p]["short_frac"][0] for p in d.profile])
    s_hi = np.array([beh[p]["short_frac"][1] for p in d.profile])
    customs_p = np.array([sup["customs_prob"][m] for m in d.mode])
    outages = list(gt[gt["kind"] == "supplier_outage"].itertuples())
    congest = list(gt[gt["kind"] == "lane_congestion"].itertuples())

    po_cols: list[dict[str, np.ndarray]] = []
    ln_cols: list[dict[str, np.ndarray]] = []
    next_po = 1
    slot = {t: i for i, t in enumerate(snap_days)}

    for k in range(K):
        t = k - pre
        if t == 0:
            backlog[:] = 0
            open_on_hand = on_hand.copy()
        # 1. age the backlog; what falls off the end is cancelled (lost)
        gone = backlog[:, P].copy()
        backlog[:, 1:] = backlog[:, :-1]
        backlog[:, 0] = 0
        if t >= 0 and gone.any():
            i = np.nonzero(gone)[0]
            cancel_rows.append((np.full(len(i), t), i, np.full(len(i), t - P - 1), gone[i]))
        # 2. receipts
        on_hand += pending_recv[:, k]
        on_order -= pending_ord[:, k]
        # 3. small inventory adjustments (shrink)
        hit = (rng.random(n) < rep["shrink_prob"]) & (on_hand > 0)
        adj = np.where(
            hit, np.maximum(1, np.ceil(on_hand * rep["shrink_fraction"]).astype(np.int64)), 0
        )
        adj = np.minimum(adj, on_hand)
        on_hand -= adj
        if t >= 0 and adj.any():
            i = np.nonzero(adj)[0]
            adj_rows.append((np.full(len(i), t), i, adj[i]))
        # 4. clear the backlog, oldest first, from stock on hand
        if backlog.any():
            rev = backlog[:, ::-1]
            before = np.cumsum(rev, axis=1) - rev
            take = np.clip(on_hand[:, None] - before, 0, rev)
            cleared = take[:, ::-1]
            on_hand -= cleared.sum(axis=1)
            backlog -= cleared
            if t >= 0 and cleared.any():
                i, age = np.nonzero(cleared)
                clear_rows.append((np.full(len(i), t), i, t - age, cleared[i, age]))
        # 5. serve today's demand from what is left; the rest becomes a new backlog cohort
        dk = D[:, k]
        f = np.minimum(on_hand, dk)
        on_hand -= f
        backlog[:, 0] = dk - f
        if t >= 0:
            fill[:, t] = f
            short[:, t] = dk - f
            if t in slot:
                j = slot[t]
                snap["on_hand"][:, j] = on_hand
                snap["backorder"][:, j] = backlog.sum(axis=1)
        # 6. place orders for SKUs whose inventory position fell to the reorder point
        ip = on_hand + on_order - backlog.sum(axis=1)
        go = (ip <= d.s_qty) & (t >= d.order_start)
        if not go.any():
            if t in slot:
                snap["on_order"][:, slot[t]] = on_order
            continue
        idx = np.nonzero(go)[0]
        qty = d.S_qty[idx] - ip[idx]
        key = d.sku_sup[idx] * d.n_dc + d.sku_dc[idx]
        uniq, inv = np.unique(key, return_inverse=True)
        m = len(uniq)
        sp = uniq // d.n_dc
        dc = uniq % d.n_dc
        lead = d.lead[sp]
        prep = np.maximum(1, np.round(sup["prep_fraction"] * lead)).astype(int)
        planned = np.maximum(1, lead - prep - 1)
        ready = k + prep
        promised = ready + planned + 1
        late = rng.random(m) < p_delay[sp]
        ship_delay = np.where(late, 1 + rng.poisson(np.maximum(m_delay[sp] - 1, 0.1)), 0)
        depart = ready + ship_delay
        jitter = rng.integers(0, 4, m)  # drawn every day so scenarios share the random stream
        for o in outages:
            a, b = pre + o.start_day, pre + o.end_day
            hit_o = (sp == o.supplier_id - 1) & (depart >= a) & (depart <= b)
            depart = np.where(hit_o, b + 1 + jitter, depart)
        transit = np.maximum(1, np.round(planned * np.exp(rng.normal(0, t_sigma[sp])))).astype(int)
        for c in congest:
            a, b = pre + c.start_day, pre + c.end_day
            hit_c = (dc == c.warehouse_id - 1) & (depart >= a) & (depart <= b)
            transit = transit + np.where(hit_c, int(c.severity), 0)
        customs = rng.random(m) < customs_p[sp]
        transit = transit + np.where(
            customs,
            rng.integers(sup["customs_extra_days"][0], sup["customs_extra_days"][1] + 1, m),
            0,
        )
        reroute = rng.random(m) < sup["reroute_prob"]
        transit = transit + np.where(
            reroute,
            rng.integers(sup["reroute_extra_days"][0], sup["reroute_extra_days"][1] + 1, m),
            0,
        )
        dock = (rng.random(m) < sup["dock_lag_prob"]).astype(int)
        arrival = depart + transit
        recv_k = arrival + dock
        damaged = rng.random(m) < sup["damage_prob"]
        dmg = np.where(damaged, rng.uniform(*sup["damage_frac"], m), 0.0)
        po_cols.append(
            {
                "po_id": next_po + np.arange(m),
                "po_k": np.full(m, k),
                "supplier_idx": sp,
                "dc_idx": dc,
                "ready_k": ready,
                "promised_k": promised,
                "depart_k": depart,
                "planned_transit": planned,
                "transit": transit,
                "dock_lag": dock,
                "arrival_k": arrival,
                "recv_k": recv_k,
                "customs": customs,
                "reroute": reroute,
                "damaged": damaged,
            }
        )
        # lines
        shorted = rng.random(len(idx)) < s_prob[sp[inv]]
        sfrac = np.where(shorted, rng.uniform(s_lo[sp[inv]], s_hi[sp[inv]]), 0.0)
        over = rng.random(len(idx)) < sup["over_delivery"]["prob"]
        got = qty * (1 - sfrac) * (1 - dmg[inv])
        got = np.where(over, qty + np.maximum(1, np.ceil(qty * sup["over_delivery"]["frac"])), got)
        got = np.maximum(1, np.round(got)).astype(np.int64)
        ln_cols.append(
            {
                "po_id": next_po + inv,
                "sku_idx": idx,
                "ordered_qty": qty.astype(np.int64),
                "planned_recv_qty": got,
                "recv_k": recv_k[inv],
            }
        )
        on_order[idx] += qty
        inside = recv_k[inv] < K
        np.add.at(pending_recv, (idx[inside], recv_k[inv][inside]), got[inside])
        np.add.at(pending_ord, (idx[inside], recv_k[inv][inside]), qty[inside])
        next_po += m
        if t in slot:  # on order at close of day includes the orders placed today
            snap["on_order"][:, slot[t]] = on_order

    def cat(rows, j):
        return np.concatenate([r[j] for r in rows]) if rows else np.zeros(0, dtype=np.int64)

    out = {
        "D": D,
        "fill": fill,
        "short": short,
        "snap_days": np.array(snap_days),
        "snap": snap,
        "open_on_hand": open_on_hand,
        "adjust": {"t": cat(adj_rows, 0), "sku": cat(adj_rows, 1), "qty": cat(adj_rows, 2)},
        "clear": {
            "t": cat(clear_rows, 0),
            "sku": cat(clear_rows, 1),
            "cohort": cat(clear_rows, 2),
            "qty": cat(clear_rows, 3),
        },
        "cancel": {
            "t": cat(cancel_rows, 0),
            "sku": cat(cancel_rows, 1),
            "cohort": cat(cancel_rows, 2),
            "qty": cat(cancel_rows, 3),
        },
    }
    out["po"] = {k: np.concatenate([c[k] for c in po_cols]) for k in po_cols[0]} if po_cols else {}
    out["ln"] = {k: np.concatenate([c[k] for c in ln_cols]) for k in ln_cols[0]} if ln_cols else {}
    return out


def allocate_backorders(d: _Dims, lines: pd.DataFrame, sim: dict) -> pd.DataFrame:
    """Hand cohort-level clearances and cancellations to individual sales lines, oldest line first.

    `lines` has window lines sorted by (sku, day, order within cell) with `short_qty`. Adds
    cleared_qty, cancelled_qty, last_clear_t and a pieces table (for the ledger) as attribute.
    """
    n_ln = len(lines)
    cleared = np.zeros(n_ln, dtype=np.int64)
    cancelled = np.zeros(n_ln, dtype=np.int64)
    last_clear = np.full(n_ln, -1, dtype=np.int64)
    pieces: list[tuple[int, int, int]] = []  # (line position, t, qty)

    sku = lines["sku_idx"].to_numpy()
    day = lines["t"].to_numpy()
    rem = lines["short_qty"].to_numpy().copy()
    cohorts: dict[tuple[int, int], list[int]] = {}
    for pos in np.nonzero(rem > 0)[0]:
        cohorts.setdefault((int(sku[pos]), int(day[pos])), []).append(int(pos))
    ptr = {key: 0 for key in cohorts}

    events = []
    c = sim["clear"]
    for t, s, ch, q in zip(c["t"], c["sku"], c["cohort"], c["qty"], strict=True):
        events.append((int(s), int(ch), int(t), 0, int(q)))
    c = sim["cancel"]
    for t, s, ch, q in zip(c["t"], c["sku"], c["cohort"], c["qty"], strict=True):
        events.append((int(s), int(ch), int(t), 1, int(q)))
    events.sort()
    for s, ch, t, kind, q in events:
        members = cohorts[(s, ch)]
        p = ptr[(s, ch)]
        while q > 0:
            pos = members[p]
            take = min(q, int(rem[pos]))
            rem[pos] -= take
            q -= take
            if kind == 0:
                cleared[pos] += take
                last_clear[pos] = t
                pieces.append((pos, t, take))
            else:
                cancelled[pos] += take
            if rem[pos] == 0:
                p += 1
        ptr[(s, ch)] = p
    out = lines.copy()
    out["cleared_qty"] = cleared
    out["cancelled_qty"] = cancelled
    out["last_clear_t"] = last_clear
    out.attrs["pieces"] = pieces
    return out


class ControlGenerator(DatasetGenerator):
    project = "03-sdl-control"

    def generate(self, ctx: GenerationContext) -> GenerationResult:
        raw = ctx.config.raw
        d, dims = build_dimensions(ctx)
        gt_dis = build_disruptions(ctx, d)
        lines = build_sales_lines(ctx, d, gt_dis)
        sim = simulate(ctx, d, lines, gt_dis)
        n, T, pre, K = d.n_sku, d.n_days, d.pre, d.K
        date_of = lambda k: d.start + pd.to_timedelta(np.asarray(k) - pre, unit="D")  # noqa: E731
        sup_ids = np.arange(1, d.n_sup + 1)

        # ---- purchase orders, lines, shipments, events ---------------------------------------
        po, ln = pd.DataFrame(sim["po"]), pd.DataFrame(sim["ln"])
        keep = (po["po_k"] >= pre) | (po["recv_k"] >= pre)
        po = po[keep].reset_index(drop=True)
        ln = ln[ln["po_id"].isin(po["po_id"])].reset_index(drop=True)
        ln = ln.sort_values(["po_id", "sku_idx"]).reset_index(drop=True)
        recvd = ln["recv_k"] < K
        ln["received_qty"] = np.where(recvd, ln["planned_recv_qty"], 0)
        ln["received_date"] = pd.Series(date_of(ln["recv_k"].to_numpy())).where(
            recvd.to_numpy(), pd.NaT
        )
        ln["line_no"] = ln.groupby("po_id").cumcount() + 1
        po_info = po.set_index("po_id")
        ln["promised_date"] = date_of(po_info.loc[ln["po_id"], "promised_k"].to_numpy())
        ln["unit_cost"] = d.unit_cost[ln["sku_idx"].to_numpy()]
        count = ln.groupby("po_id").size()
        full = (ln["received_qty"] >= ln["ordered_qty"]).groupby(ln["po_id"]).all()
        got_all = recvd.groupby(ln["po_id"]).all()
        status = np.where(
            ~got_all.reindex(po["po_id"]).to_numpy(),
            "open",
            np.where(full.reindex(po["po_id"]).to_numpy(), "received", "partially_received"),
        )
        purchase_order = pd.DataFrame(
            {
                "po_id": po["po_id"],
                "supplier_id": sup_ids[po["supplier_idx"]],
                "warehouse_id": po["dc_idx"] + 1,
                "po_date": date_of(po["po_k"]),
                "promised_date": date_of(po["promised_k"]),
                "status": status,
                "line_count": count.reindex(po["po_id"]).to_numpy(),
                "pipeline_at_start": (po["po_k"] < pre).to_numpy(),
            }
        )
        purchase_order_line = pd.DataFrame(
            {
                "po_id": ln["po_id"],
                "line_no": ln["line_no"],
                "sku_id": ln["sku_idx"] + 1,
                "ordered_qty": ln["ordered_qty"],
                "unit_cost": ln["unit_cost"],
                "promised_date": ln["promised_date"],
                "received_qty": ln["received_qty"],
                "received_date": ln["received_date"],
            }
        )
        dep_ok = po["depart_k"] < K
        arr_ok = po["arrival_k"] < K
        shipment = pd.DataFrame(
            {
                "shipment_id": po["po_id"],
                "po_id": po["po_id"],
                "carrier_mode": d.mode[po["supplier_idx"]],
                "ready_date": date_of(po["ready_k"]),
                "departure_date": pd.Series(date_of(po["depart_k"])).where(dep_ok),
                "planned_transit_days": po["planned_transit"],
                "planned_arrival_date": pd.Series(
                    date_of(po["depart_k"] + po["planned_transit"])
                ).where(dep_ok),
                "arrival_date": pd.Series(date_of(po["arrival_k"])).where(arr_ok),
                "dock_lag_days": po["dock_lag"],
            }
        )
        delay = po["arrival_k"] - (po["depart_k"] + po["planned_transit"])
        ev = []

        def add(mask, etype, k, code=None):
            m = np.asarray(mask)
            ev.append(
                pd.DataFrame(
                    {
                        "shipment_id": po["po_id"][m].to_numpy(),
                        "event_type": etype,
                        "event_date": date_of(np.asarray(k)[m]),
                        "detail_code": code,
                    }
                )
            )

        add(dep_ok, "departed", po["depart_k"])
        add(arr_ok, "arrived", po["arrival_k"])
        add(arr_ok & (delay > 1), "delay", po["arrival_k"], "TRANSIT_DELAY")
        add(
            dep_ok & po["customs"],
            "customs_hold",
            po["depart_k"] + po["planned_transit"] // 2,
            "CUSTOMS",
        )
        add(dep_ok & po["reroute"], "reroute", po["depart_k"] + 1, "REROUTE")
        add(arr_ok & po["damaged"], "damage", po["arrival_k"], "DAMAGE")
        shipment_event = (
            pd.concat(ev, ignore_index=True)
            .sort_values(["shipment_id", "event_date"], kind="stable")
            .reset_index(drop=True)
        )
        shipment_event.insert(0, "event_id", np.arange(1, len(shipment_event) + 1))

        # ---- sales orders and lines ---------------------------------------------------------
        sl = pd.DataFrame({"sku_idx": lines["sku"], "k": lines["day"], "qty": lines["qty"]})
        sl = sl[sl["k"] >= pre].reset_index(drop=True)
        sl["t"] = sl["k"] - pre
        cell_key = sl["sku_idx"] * T + sl["t"]
        before = sl.groupby(cell_key)["qty"].cumsum() - sl["qty"]
        cell_fill = sim["fill"][sl["sku_idx"].to_numpy(), sl["t"].to_numpy()]
        sl["filled"] = np.clip(cell_fill - before.to_numpy(), 0, sl["qty"].to_numpy())
        sl["short_qty"] = sl["qty"] - sl["filled"]
        sl = allocate_backorders(d, sl, sim)
        pieces = sl.attrs["pieces"]
        sl["uid"] = np.arange(len(sl))
        sl["backordered_qty"] = sl["short_qty"] - sl["cancelled_qty"]
        sl["dc_idx"] = d.sku_dc[sl["sku_idx"].to_numpy()]
        rng = ctx.seeds.rng("control.sales_orders")
        ratio = raw["entities_demo"]["sales_order_lines"] / raw["entities_demo"]["sales_orders"]
        sl["r"] = rng.random(len(sl))
        sl = sl.sort_values(["dc_idx", "t", "r"], kind="stable").reset_index(drop=True)
        g = sl["dc_idx"] * T + sl["t"]
        gsize = g.map(g.value_counts())
        rank = sl.groupby(g).cumcount()
        n_orders = np.maximum(1, np.round(gsize / ratio)).astype(int)
        sl["order_in_group"] = (rank * n_orders // gsize).astype(int)
        keys = list(zip(g, sl["order_in_group"], strict=True))
        codes, _ = pd.factorize(pd.Series(keys))
        sl["sales_order_id"] = codes + 1
        sl["line_no"] = sl.groupby("sales_order_id").cumcount() + 1
        seg_names = list(raw["demand"]["segment_mix"])
        seg_p = np.array(list(raw["demand"]["segment_mix"].values()))
        first = sl.groupby("sales_order_id").first()
        seg = rng.choice(seg_names, size=len(first), p=seg_p / seg_p.sum())
        sales_order = pd.DataFrame(
            {
                "sales_order_id": first.index.to_numpy(),
                "warehouse_id": first["dc_idx"].to_numpy() + 1,
                "order_date": date_of(first["t"].to_numpy() + pre),
                "customer_segment": seg,
                "line_count": sl.groupby("sales_order_id").size().reindex(first.index).to_numpy(),
            }
        )
        cleared_ok = (sl["cleared_qty"] == sl["backordered_qty"]) & (sl["backordered_qty"] > 0)
        sales_order_line = pd.DataFrame(
            {
                "sales_order_id": sl["sales_order_id"],
                "line_no": sl["line_no"],
                "sku_id": sl["sku_idx"] + 1,
                "ordered_qty": sl["qty"],
                "requested_date": date_of(sl["t"] + pre),
                "filled_qty_first_pass": sl["filled"],
                "backordered_qty": sl["backordered_qty"],
                "cancelled_qty": sl["cancelled_qty"],
                "cleared_backorder_qty": sl["cleared_qty"],
                "backorder_cleared_date": pd.Series(date_of(sl["last_clear_t"] + pre)).where(
                    cleared_ok.to_numpy()
                ),
            }
        )

        # ---- ledger -------------------------------------------------------------------------
        sku_id = lambda i: np.asarray(i) + 1  # noqa: E731
        parts = []
        o = np.nonzero(sim["open_on_hand"] > 0)[0]
        parts.append(
            pd.DataFrame(
                {
                    "sku_id": sku_id(o),
                    "movement_date": d.start,
                    "movement_type": "opening",
                    "qty": sim["open_on_hand"][o],
                    "ref_type": None,
                    "ref_id": None,
                    "ref_line_no": None,
                }
            )
        )
        rc = purchase_order_line.merge(purchase_order[["po_id", "warehouse_id"]], on="po_id")
        rc = rc[rc["received_date"].notna() & (rc["received_date"] >= d.start)]
        parts.append(
            pd.DataFrame(
                {
                    "sku_id": rc["sku_id"].to_numpy(),
                    "movement_date": rc["received_date"].to_numpy(),
                    "movement_type": "receipt",
                    "qty": rc["received_qty"].to_numpy(),
                    "ref_type": "purchase_order_line",
                    "ref_id": rc["po_id"].to_numpy(),
                    "ref_line_no": rc["line_no"].to_numpy(),
                }
            )
        )
        a = sim["adjust"]
        parts.append(
            pd.DataFrame(
                {
                    "sku_id": sku_id(a["sku"]),
                    "movement_date": date_of(a["t"] + pre),
                    "movement_type": "adjustment",
                    "qty": -a["qty"],
                    "ref_type": None,
                    "ref_id": None,
                    "ref_line_no": None,
                }
            )
        )
        fp = sales_order_line[sales_order_line["filled_qty_first_pass"] > 0]
        parts.append(
            pd.DataFrame(
                {
                    "sku_id": fp["sku_id"].to_numpy(),
                    "movement_date": fp["requested_date"].to_numpy(),
                    "movement_type": "issue_first_pass",
                    "qty": -fp["filled_qty_first_pass"].to_numpy(),
                    "ref_type": "sales_order_line",
                    "ref_id": fp["sales_order_id"].to_numpy(),
                    "ref_line_no": fp["line_no"].to_numpy(),
                }
            )
        )
        if pieces:
            pp = np.array(pieces)
            by_uid = sl.set_index("uid").loc[pp[:, 0]]
            parts.append(
                pd.DataFrame(
                    {
                        "sku_id": by_uid["sku_idx"].to_numpy() + 1,
                        "movement_date": date_of(pp[:, 1] + pre),
                        "movement_type": "issue_backorder",
                        "qty": -pp[:, 2],
                        "ref_type": "sales_order_line",
                        "ref_id": by_uid["sales_order_id"].to_numpy(),
                        "ref_line_no": by_uid["line_no"].to_numpy(),
                    }
                )
            )
        ledger = pd.concat([p for p in parts if len(p)], ignore_index=True)
        ledger["movement_date"] = pd.to_datetime(ledger["movement_date"])
        ledger = ledger.sort_values(
            ["sku_id", "movement_date", "movement_type"], kind="stable"
        ).reset_index(drop=True)
        ledger.insert(0, "movement_id", np.arange(1, len(ledger) + 1))
        ledger.insert(2, "warehouse_id", d.sku_dc[ledger["sku_id"].to_numpy() - 1] + 1)

        # ---- snapshots and weekly demand -----------------------------------------------------
        sd = sim["snap_days"]
        week_sunday = d.start + pd.to_timedelta(sd, unit="D")
        sk = np.repeat(np.arange(n), len(sd))
        inv_snap = pd.DataFrame(
            {
                "sku_id": sk + 1,
                "warehouse_id": d.sku_dc[sk] + 1,
                "week_key": np.tile(_week_keys(week_sunday), n),
                "snapshot_date": np.tile(week_sunday.to_numpy(), n),
                "on_hand_qty": sim["snap"]["on_hand"].ravel(),
                "on_order_qty": sim["snap"]["on_order"].ravel(),
                "backorder_qty": sim["snap"]["backorder"].ravel(),
                "unit_cost": d.unit_cost[sk],
            }
        )
        W = T // 7
        Dw = sim["D"][:, pre:].reshape(n, W, 7).sum(axis=2)
        Fw = sim["fill"].reshape(n, W, 7).sum(axis=2)
        Sw = (sim["short"] > 0).reshape(n, W, 7).sum(axis=2)
        wk = _week_keys(week_sunday)
        week_end_t = np.arange(W) * 7 + 6
        live = (
            week_end_t[None, :] >= np.where(d.launch_day > -10_000, d.launch_day, -10_000)[:, None]
        )
        si, wi = np.nonzero(live)
        demand_history = pd.DataFrame(
            {
                "sku_id": si + 1,
                "warehouse_id": d.sku_dc[si] + 1,
                "week_key": wk[wi],
                "ordered_qty": Dw[si, wi],
                "filled_qty_first_pass": Fw[si, wi],
                "stockout_days": Sw[si, wi],
            }
        )
        tables = {
            **dims,
            "purchase_order": purchase_order,
            "purchase_order_line": purchase_order_line,
            "shipment": shipment,
            "shipment_event": shipment_event,
            "sales_order": sales_order,
            "sales_order_line": sales_order_line,
            "inventory_ledger": ledger,
            "inventory_snapshot": inv_snap,
            "demand_history": demand_history,
        }
        gt_dis = gt_dis.drop(columns=["start_day", "end_day"])
        gt_dis = gt_dis[
            [
                "disruption_id",
                "kind",
                "supplier_id",
                "warehouse_id",
                "category",
                "start_date",
                "end_date",
                "severity",
            ]
        ]
        return GenerationResult(
            tables=tables,
            ground_truth={"gt_supplier_profile": d.gt_supplier, "gt_injected_disruption": gt_dis},
        )


def _week_keys(sundays: pd.DatetimeIndex) -> np.ndarray:
    iso = pd.DatetimeIndex(sundays).isocalendar()
    return (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()
