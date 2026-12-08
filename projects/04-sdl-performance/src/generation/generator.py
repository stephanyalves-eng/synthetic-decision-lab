"""SDL Performance synthetic dataset generator (raw tables and ground truth).

One monthly simulation over FY2022 to FY2025 (FY2022 is a warm-up year, never published) builds
every table so that they agree by construction (docs/kpi_definitions.md):

1. Drivers: list prices change every January; the material cost index of each business unit and a
   company freight index drift monthly; wages rise every January.
2. Demand per product x segment x month = base x lifecycle x seasonality x trend x
   (expected net price / reference price) ^ hidden elasticity x injected volume loss, then noise.
   Price is therefore a cause of volume (causal rule applied before the noise draw).
3. Monthly demand is split into invoice lines; each line carries its discount and its variable
   unit costs, so revenue and contribution margin are consequences of demand, price and cost.
4. Fixed costs follow cost center run-rates and become cost documents (vendor invoices, payroll,
   accruals and their reversals, depreciation), plus the injected one-off expenses.
5. The synthetic company plans: each budget is built from the prior year (actuals to September
   plus the 9+3 reforecast) with its growth target and a hidden planning bias; quarterly
   reforecasts re-plan the rest of the year from year-to-date run-rates.
6. The ledger is the monthly posting of both subledgers with the account's natural sign.

Ground truth (elasticities, planning bias, injected events, misclassified documents) goes to
separate tables and never to the model-visible ones.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from sdl.synthetic_core import DatasetGenerator, GenerationContext, GenerationResult

YEARS = (2022, 2023, 2024, 2025)
N_MONTHS = 12 * len(YEARS)
PUBLISHED_FROM = 12  # month index of 2023-01; FY2022 is the warm-up year
SALES_ACCOUNTS = (4000, 4100, 5000, 5100, 6000, 6050)
MANUFACTURING_ACCOUNTS = (5000, 5100)  # sales-subledger accounts posted to Manufacturing
CORPORATE_ID = 9
FUNCTIONS = ("manufacturing", "sales", "marketing")
VENDOR_EXCLUDED = (6100, 7000)  # payroll and depreciation are not vendor documents
ONE_OFF_ACCOUNT = 6700


def period_key(t: np.ndarray | int) -> np.ndarray | int:
    """Month index t (0 = 2022-01) to period key YYYYMM."""
    return (YEARS[0] + np.asarray(t) // 12) * 100 + np.asarray(t) % 12 + 1


def split_counts(shares: list[float], n: int, minimum: int = 0) -> list[int]:
    """Integer counts that sum to n, at least `minimum` each, largest remainder on the rest."""
    k = len(shares)
    if n < minimum * k:
        raise ValueError(f"{n} items cannot give {minimum} to each of {k} groups")
    rest = n - minimum * k
    raw = np.asarray(shares, dtype=float) / sum(shares) * rest
    base = np.floor(raw).astype(int)
    order = np.argsort(-(raw - base), kind="stable")
    base[order[: rest - base.sum()]] += 1
    return [int(b) + minimum for b in base]


def round_half_up(x: float) -> int:
    return int(np.floor(x + 0.5))


def split_quantity(rng: np.random.Generator, q: int, k: int) -> np.ndarray:
    """Split q units into k positive integer lines (k <= q)."""
    return 1 + rng.multinomial(q - k, np.full(k, 1.0 / k))


def split_cents(rng: np.random.Generator, total: int, k: int) -> np.ndarray:
    """Split an amount in cents into k positive parts that sum exactly to it."""
    if k == 1 or total < k:
        return np.array([total])
    w = rng.dirichlet(np.full(k, 2.0))
    parts = np.floor(w * total).astype(np.int64)
    parts = np.maximum(parts, 1)
    parts[0] += total - parts.sum()
    if parts[0] < 1:  # rare: give the deficit back from the largest part
        j = int(np.argmax(parts[1:])) + 1
        parts[j] += parts[0] - 1
        parts[0] = 1
    return parts


def demand_multiplier(net_price: np.ndarray, ref_price: np.ndarray, elasticity: np.ndarray):
    """Constant-elasticity price response: (P / P_ref) ^ elasticity (elasticity < 0)."""
    return (net_price / ref_price) ** elasticity


@dataclass
class World:
    """Structure and drivers shared by every step. Arrays are indexed [product, segment, month]."""

    n_p: int
    bu_ids: np.ndarray  # operating unit ids, shape (5,)
    seg_ids: np.ndarray  # shape (4,)
    prod_bu: np.ndarray  # unit id per product
    prod_bu_idx: np.ndarray  # 0..4 per product
    launch_t: np.ndarray  # month index or -1 (sold before the window)
    disc_t: np.ndarray  # first month without sales or N_MONTHS
    base_units: np.ndarray
    list_price: np.ndarray  # (n_p, len(YEARS))
    elasticity: np.ndarray  # (n_p, 4) true elasticity incl. segment factor
    base_elasticity: np.ndarray
    seg_factor: np.ndarray
    seg_share: np.ndarray
    seg_discount: np.ndarray
    commission: np.ndarray  # by segment
    mat_base: np.ndarray
    lab_base: np.ndarray
    fr_base: np.ndarray
    season: np.ndarray  # (5, 12) unit seasonal factor by calendar month
    trend: np.ndarray  # (5,) yearly demand growth
    mat_index: np.ndarray  # (5, N_MONTHS)
    fr_index: np.ndarray  # (N_MONTHS,)
    unit_material: np.ndarray  # (n_p, N_MONTHS)
    unit_labor: np.ndarray
    unit_freight: np.ndarray
    alive: np.ndarray  # (n_p, N_MONTHS) bool
    life: np.ndarray  # (n_p, N_MONTHS) lifecycle factor
    bias: np.ndarray  # (5,) hidden planning bias
    growth_target: np.ndarray  # (5,)


def _ar1(rng: np.random.Generator, n: int, phi: float, sigma: float, size=()) -> np.ndarray:
    eps = rng.normal(0.0, sigma, size=(*size, n))
    out = np.zeros_like(eps)
    out[..., 0] = eps[..., 0] / np.sqrt(1 - phi**2)
    for t in range(1, n):
        out[..., t] = phi * out[..., t - 1] + eps[..., t]
    return out


def build_world(ctx: GenerationContext) -> World:
    raw = ctx.config.raw
    dm, pr, co = raw["demand"], raw["pricing"], raw["costs"]
    bus = raw["business_units"]
    segs = raw["customer_segments"]
    bu_ids = np.array([b["business_unit_id"] for b in bus])
    seg_ids = np.array([s["segment_id"] for s in segs])
    n_min = raw["min_products_per_bu"] * len(bus)
    n_p = ctx.config.count(raw["entities_demo"]["products"], minimum=n_min)
    counts = split_counts([b["product_share"] for b in bus], n_p, raw["min_products_per_bu"])
    prod_bu_idx = np.repeat(np.arange(len(bus)), counts)
    prod_bu = bu_ids[prod_bu_idx]

    rng = ctx.seeds.rng("products")
    base_units = rng.lognormal(np.log(dm["base_units_median"]), dm["base_units_sigma"], n_p)
    lp0 = np.round(rng.lognormal(np.log(pr["list_price_median"]), pr["list_price_sigma"], n_p), 2)
    lp0 = np.maximum(lp0, 1.0)
    lo, hi = dm["elasticity_range"]
    base_el = rng.uniform(lo, hi, n_p)
    mat_base = lp0 * rng.uniform(*co["material_share"], n_p)
    lab_base = lp0 * rng.uniform(*co["labor_share"], n_p)
    fr_base = lp0 * rng.uniform(*co["freight_share"], n_p)

    # lifecycle: launches inside the window (first half of a year), discontinuations later
    life_rng = ctx.seeds.rng("lifecycle")
    lc = raw["product_lifecycle"]
    n_launch = round_half_up(lc["launch_share"] * n_p)
    n_disc = round_half_up(lc["discontinue_share"] * n_p)
    picks = life_rng.permutation(n_p)
    launch_t = np.full(n_p, -1)
    disc_t = np.full(n_p, N_MONTHS)
    m_lo, m_hi = dm["launch_months"]
    for p in picks[:n_launch]:
        year = life_rng.integers(1, len(YEARS))  # 2023 to 2025
        launch_t[p] = 12 * year + life_rng.integers(m_lo, m_hi + 1) - 1
    for p in picks[n_launch : n_launch + n_disc]:
        disc_t[p] = life_rng.integers(PUBLISHED_FROM + 6, N_MONTHS - 2)
    t = np.arange(N_MONTHS)
    alive = (t[None, :] >= np.maximum(launch_t, 0)[:, None]) & (t[None, :] < disc_t[:, None])
    life = np.ones((n_p, N_MONTHS))
    launched = launch_t >= 0
    age = t[None, :] - launch_t[:, None] + 1
    ramp = 1 - np.exp(-np.maximum(age, 0) / dm["ramp_months"])
    life = np.where(launched[:, None], ramp, life)
    fade, floor = dm["fade_months"], dm["fade_floor"]
    step = t[None, :] - (disc_t[:, None] - fade) + 1  # 1..fade in the fading months
    fading = (step >= 1) & (step <= fade) & (disc_t < N_MONTHS)[:, None]
    life = np.where(fading, life * (1 - (1 - floor) * step / fade), life)
    life = np.where(alive, life, 0.0)

    # yearly list prices
    price_rng = ctx.seeds.rng("prices")
    list_price = np.zeros((n_p, len(YEARS)))
    list_price[:, 0] = lp0
    mu = np.array([pr["yearly_change_by_bu"][int(b)] for b in prod_bu])
    for y in range(1, len(YEARS)):
        change = price_rng.normal(mu, pr["yearly_change_sd"])
        list_price[:, y] = np.round(list_price[:, y - 1] * (1 + change), 2)

    seg_factor = np.array([s["elasticity_factor"] for s in segs])
    elasticity = base_el[:, None] * seg_factor[None, :]
    seg_share = np.array([s["volume_share"] for s in segs])
    seg_discount = np.array([s["discount_mean"] for s in segs])
    commission = np.array([co["commission_rate"][int(s)] for s in seg_ids])

    # seasonality and trend per unit
    months = np.arange(1, 13)
    amp = dm["seasonal_amplitude"]
    season = np.array(
        [1 + amp * np.cos(2 * np.pi * (months - b["seasonality_peak_month"]) / 12) for b in bus]
    )
    trend_rng = ctx.seeds.rng("trend")
    trend = trend_rng.normal(dm["trend_mean"], dm["trend_sd"], len(bus))

    # cost indices: drift + AR(1) noise, normalized to a FY2022 average of 1
    idx_rng = ctx.seeds.rng("cost_index")
    log_mat = np.log1p(co["material_index_trend"]) * t[None, :] / 12 + _ar1(
        idx_rng, N_MONTHS, co["material_index_phi"], co["material_index_sigma"], (len(bus),)
    )
    mat_index = np.exp(log_mat)
    mat_index /= mat_index[:, :12].mean(axis=1, keepdims=True)
    fr_index = np.exp(_ar1(idx_rng, N_MONTHS, co["freight_index_phi"], co["freight_index_sigma"]))
    fr_index /= fr_index[:12].mean()

    plan = raw["planning"]
    bias_rng = ctx.seeds.rng("planning_bias")
    bias = bias_rng.uniform(raw["planning_bias"]["min"], raw["planning_bias"]["max"], len(bus))
    growth_target = np.array([plan["growth_target_by_bu"][int(b)] for b in bu_ids])

    return World(
        n_p=n_p,
        bu_ids=bu_ids,
        seg_ids=seg_ids,
        prod_bu=prod_bu,
        prod_bu_idx=prod_bu_idx,
        launch_t=launch_t,
        disc_t=disc_t,
        base_units=base_units,
        list_price=list_price,
        elasticity=elasticity,
        base_elasticity=base_el,
        seg_factor=seg_factor,
        seg_share=seg_share,
        seg_discount=seg_discount,
        commission=commission,
        mat_base=mat_base,
        lab_base=lab_base,
        fr_base=fr_base,
        season=season,
        trend=trend,
        mat_index=mat_index,
        fr_index=fr_index,
        unit_material=np.zeros((n_p, N_MONTHS)),
        unit_labor=np.zeros((n_p, N_MONTHS)),
        unit_freight=np.zeros((n_p, N_MONTHS)),
        alive=alive,
        life=life,
        bias=bias,
        growth_target=growth_target,
    )


# ---- injected events ------------------------------------------------------------------------


def build_events(ctx: GenerationContext, w: World) -> pd.DataFrame:
    """Sales-side and one-off events (misclassified postings are drawn with the documents)."""
    spec = ctx.config.raw["performance_anomalies"]
    rng = ctx.seeds.rng("events")
    rows = []
    last = N_MONTHS - 1

    def window(lo_len: int, hi_len: int) -> tuple[int, int]:
        length = int(rng.integers(lo_len, hi_len + 1))
        start = int(rng.integers(PUBLISHED_FROM + 1, last - length + 2))
        return start, start + length - 1

    for bu_idx in rng.choice(len(w.bu_ids), spec["input_cost_shock"]["count"], replace=False):
        s, e = window(*spec["input_cost_shock"]["months"])
        sev = rng.uniform(*spec["input_cost_shock"]["index_jump"])
        rows.append(("input_cost_shock", w.bu_ids[bu_idx], None, None, s, e, sev))
    pairs = [(b, s) for b in range(len(w.bu_ids)) for s in range(len(w.seg_ids))]
    chosen = rng.choice(
        len(pairs), spec["price_war"]["count"] + spec["volume_loss"]["count"], replace=False
    )
    for j, k in enumerate(chosen):
        b, s = pairs[k]
        if j < spec["price_war"]["count"]:
            st, en = window(*spec["price_war"]["months"])
            sev = rng.uniform(*spec["price_war"]["extra_discount"])
            rows.append(("price_war", w.bu_ids[b], w.seg_ids[s], None, st, en, sev))
        else:
            st, en = window(*spec["volume_loss"]["months"])
            sev = rng.uniform(*spec["volume_loss"]["loss_share"])
            rows.append(("volume_loss", w.bu_ids[b], w.seg_ids[s], None, st, en, sev))
    cc_ids = all_cost_center_ids(ctx.config.raw)
    for cc in rng.choice(cc_ids, spec["one_off_expense"]["count"], replace=False):
        t0 = int(rng.integers(PUBLISHED_FROM, N_MONTHS))
        sev = rng.uniform(*spec["one_off_expense"]["amount_months_of_opex"])
        rows.append(("one_off_expense", cost_center_bu(int(cc)), None, int(cc), t0, t0, sev))
    ev = pd.DataFrame(
        rows,
        columns=[
            "kind",
            "business_unit_id",
            "segment_id",
            "cost_center_id",
            "t0",
            "t1",
            "severity",
        ],  # noqa: E501
    )
    ev.insert(0, "event_id", np.arange(1, len(ev) + 1))
    return ev


def apply_sales_events(w: World, ev: pd.DataFrame):
    """Return (extra discount, volume factor) arrays [5, 4, N_MONTHS] and shock the index."""
    war = np.zeros((len(w.bu_ids), len(w.seg_ids), N_MONTHS))
    loss = np.ones_like(war)
    bu_pos = {int(b): i for i, b in enumerate(w.bu_ids)}
    seg_pos = {int(s): i for i, s in enumerate(w.seg_ids)}
    for e in ev.itertuples():
        months = slice(int(e.t0), int(e.t1) + 1)
        if e.kind == "input_cost_shock":
            w.mat_index[bu_pos[int(e.business_unit_id)], months] *= 1 + e.severity
        elif e.kind == "price_war":
            war[bu_pos[int(e.business_unit_id)], seg_pos[int(e.segment_id)], months] += e.severity
        elif e.kind == "volume_loss":
            loss[bu_pos[int(e.business_unit_id)], seg_pos[int(e.segment_id)], months] *= (
                1 - e.severity
            )
    return war, loss


# ---- cost centers ---------------------------------------------------------------------------


def cost_center_table(raw: dict) -> pd.DataFrame:
    cc = raw["cost_centers"]
    rows = []
    for b in raw["business_units"]:
        bid = b["business_unit_id"]
        for j, name in enumerate(cc["per_business_unit"], start=1):
            rows.append((10 * bid + j, f"{b['name']} {name}", name.lower(), bid))
    for j, name in enumerate(cc["corporate"], start=1):
        rows.append((10 * CORPORATE_ID + j, f"Corporate {name}", "corporate", CORPORATE_ID))
    return pd.DataFrame(
        rows, columns=["cost_center_id", "cost_center_name", "function", "business_unit_id"]
    )


def all_cost_center_ids(raw: dict) -> np.ndarray:
    return cost_center_table(raw)["cost_center_id"].to_numpy()


def cost_center_bu(cc_id: int) -> int:
    return cc_id // 10


def run_rate_key(row) -> str:
    """Key of `fixed_costs` for a cost center: its function, or its name under Corporate."""
    if row.function == "corporate":
        return row.cost_center_name.removeprefix("Corporate ")
    return row.function


def allowed_accounts(raw: dict) -> dict[int, set[int]]:
    """Fixed accounts each cost center may carry (identity 8), plus 6700 everywhere."""
    fc = raw["fixed_costs"]
    out = {}
    for row in cost_center_table(raw).itertuples():
        out[row.cost_center_id] = set(fc[run_rate_key(row)]) | {ONE_OFF_ACCOUNT}
    return out


# ---- demand and invoice lines ---------------------------------------------------------------


def expected_demand(w: World, war: np.ndarray, loss: np.ndarray, events: bool = True):
    """Mean units per product x segment x month (before noise), and the expected net price."""
    t = np.arange(N_MONTHS)
    year = t // 12
    lp = w.list_price[:, year]  # (n_p, T)
    disc = w.seg_discount[None, :, None] + (war[w.prod_bu_idx] if events else 0.0)
    net_exp = lp[:, None, :] * (1 - disc)
    ref = w.list_price[:, 0][:, None, None] * (1 - w.seg_discount)[None, :, None]
    price = demand_multiplier(net_exp, ref, w.elasticity[:, :, None])
    season = w.season[w.prod_bu_idx][:, t % 12]  # (n_p, T)
    growth = (1 + w.trend[w.prod_bu_idx])[:, None] ** (t[None, :] / 12)
    mu = (
        w.base_units[:, None, None]
        * w.seg_share[None, :, None]
        * (w.life * season * growth)[:, None, :]
        * price
    )
    if events:
        mu = mu * loss[w.prod_bu_idx]
    return mu


def draw_unit_costs(ctx: GenerationContext, w: World) -> None:
    co = ctx.config.raw["costs"]
    rng = ctx.seeds.rng("unit_costs")
    t = np.arange(N_MONTHS)
    w.unit_material = np.round(w.mat_base[:, None] * w.mat_index[w.prod_bu_idx], 4)
    wage = (1 + co["wage_increase"]) ** (t // 12)
    noise = rng.normal(0.0, co["labor_noise_sd"], (w.n_p, N_MONTHS))
    w.unit_labor = np.round(w.lab_base[:, None] * wage[None, :] * (1 + noise), 4)
    w.unit_freight = np.round(w.fr_base[:, None] * w.fr_index[None, :], 4)


def business_days(t: int) -> np.ndarray:
    year, month = YEARS[0] + t // 12, t % 12 + 1
    days = pd.date_range(f"{year}-{month:02d}-01", periods=31, freq="D")
    days = days[(days.month == month) & (days.day_of_week < 5)]
    return days.to_numpy()


def build_sales_lines(ctx: GenerationContext, w: World, war: np.ndarray, loss: np.ndarray):
    """Invoice lines for every month (warm-up included); money columns in integer cents."""
    raw = ctx.config.raw
    inv = raw["invoice"]
    mu = expected_demand(w, war, loss)
    rng = ctx.seeds.rng("demand")
    sigma = raw["demand"]["noise_sigma"]
    noise = rng.lognormal(-(sigma**2) / 2, sigma, mu.shape)
    q = rng.poisson(mu * noise)
    q = np.where(w.alive[:, None, :], q, 0)

    weight = np.array([inv["units_per_line_weight"][int(s)] for s in w.seg_ids])
    target = ctx.config.count(raw["entities_demo"]["sales_transactions"])
    pub = q[:, :, PUBLISHED_FROM:]
    units_per_line = (pub / weight[None, :, None]).sum() / target
    k = np.clip(np.rint(q / (weight[None, :, None] * units_per_line)), 1, None)
    k = np.minimum(k, q).astype(np.int64)

    line_rng = ctx.seeds.rng("invoice_lines")
    pp, ss, tt = np.nonzero(q)
    parts, cell = [], []
    for j, (p, s, t) in enumerate(zip(pp, ss, tt, strict=True)):
        lines = split_quantity(line_rng, int(q[p, s, t]), int(k[p, s, t]))
        parts.append(lines)
        cell.append(np.full(len(lines), j))
    qty = np.concatenate(parts)
    cell = np.concatenate(cell)
    p, s, t = pp[cell], ss[cell], tt[cell]
    n = len(qty)

    date_rng = ctx.seeds.rng("invoice_dates")
    bdays = [business_days(m) for m in range(N_MONTHS)]
    pick = date_rng.random(n)
    dates = np.empty(n, dtype="datetime64[ns]")
    for m in range(N_MONTHS):
        sel = t == m
        days = bdays[m]
        dates[sel] = days[(pick[sel] * len(days)).astype(int)]

    disc_rng = ctx.seeds.rng("discounts")
    d = w.seg_discount[s] + war[w.prod_bu_idx[p], s, t]
    d = d + disc_rng.normal(0.0, inv["discount_noise_sd"], n)
    d = np.round(np.clip(d, 0.0, 0.5), 4)
    lp = w.list_price[p, t // 12]
    um, ul, uf = w.unit_material[p, t], w.unit_labor[p, t], w.unit_freight[p, t]
    rate = w.commission[s]
    gross = np.rint(qty * lp * 100).astype(np.int64)
    disc = np.rint(gross * d).astype(np.int64)
    net = gross - disc
    lines = pd.DataFrame(
        {
            "t": t,
            "p": p,
            "s": s,
            "invoice_date": dates,
            "quantity": qty.astype(np.int64),
            "list_price": lp,
            "discount_rate": d,
            "gross_c": gross,
            "disc_c": disc,
            "net_c": net,
            "unit_material_cost": um,
            "unit_labor_cost": ul,
            "unit_freight_cost": uf,
            "commission_rate": rate,
            "mat_c": np.rint(qty * um * 100).astype(np.int64),
            "lab_c": np.rint(qty * ul * 100).astype(np.int64),
            "fr_c": np.rint(qty * uf * 100).astype(np.int64),
            "com_c": np.rint(net * rate).astype(np.int64),
        }
    )
    lines["shuffle"] = ctx.seeds.rng("invoice_grouping").random(n)
    return lines, q


def number_invoices(lines: pd.DataFrame, w: World, per_invoice: int) -> pd.DataFrame:
    """Group lines of one unit, segment and date into invoices of up to `per_invoice` lines."""
    df = lines.copy()
    df["bu"] = w.prod_bu[df["p"].to_numpy()]
    df = df.sort_values(["invoice_date", "bu", "s", "shuffle"], kind="stable").reset_index(
        drop=True
    )
    pos = df.groupby(["invoice_date", "bu", "s"], sort=False).cumcount()
    chunk = pos // per_invoice
    key = pd.MultiIndex.from_arrays([df["invoice_date"], df["bu"], df["s"], chunk])
    df["invoice_id"] = pd.factorize(key)[0] + 1
    df["line_no"] = (pos % per_invoice) + 1
    return df


# ---- fixed costs ----------------------------------------------------------------------------


def fixed_cost_plan(ctx: GenerationContext, w: World, mu_noevent: np.ndarray) -> pd.DataFrame:
    """Actual monthly amount (cents, before one-offs) per cost center x account x month."""
    raw = ctx.config.raw
    fc = raw["fixed_costs"]
    t = np.arange(N_MONTHS)
    # expected FY2022 net revenue per unit (the scale of the run-rates)
    net_ref = w.list_price[:, 0][:, None, None] * (1 - w.seg_discount)[None, :, None]
    rev = (mu_noevent[:, :, :12] * net_ref).sum(axis=(1, 2))
    rev_bu = np.array([rev[w.prod_bu_idx == i].sum() for i in range(len(w.bu_ids))])
    bu_pos = {int(b): i for i, b in enumerate(w.bu_ids)}
    rng = ctx.seeds.rng("fixed_costs")
    rows = []
    for row in cost_center_table(raw).itertuples():
        key = run_rate_key(row)
        base = rev_bu.sum() if row.function == "corporate" else rev_bu[bu_pos[row.business_unit_id]]
        for account, share in fc[key].items():
            account = int(account)
            annual = np.zeros(len(YEARS))
            annual[0] = share * base
            for y in range(1, len(YEARS)):
                if account == 6100:
                    inc = rng.uniform(*fc["salary_increase"])
                elif account == 7000:
                    inc = rng.uniform(*fc["depreciation_step"])
                else:
                    inc = rng.uniform(*fc["inflation"])
                annual[y] = annual[y - 1] * (1 + inc)
            phase = np.ones(N_MONTHS)
            if account == 6200 and row.function == "marketing":
                bi = bu_pos[row.business_unit_id]
                amp = fc["marketing_seasonal_amplitude"] / raw["demand"]["seasonal_amplitude"]
                phase = 1 + amp * (w.season[bi][t % 12] - 1)
                phase = phase / phase[:12].mean()
            if account == 7000:
                noise = np.ones(N_MONTHS)
            elif account == 6100:
                noise = rng.lognormal(0.0, fc["payroll_noise_sigma"], N_MONTHS)
            else:
                noise = rng.lognormal(0.0, fc["month_noise_sigma"], N_MONTHS)
            amount = annual[t // 12] / 12 * phase * noise
            for m in range(N_MONTHS):
                rows.append((row.cost_center_id, account, m, int(np.rint(amount[m] * 100))))
    return pd.DataFrame(rows, columns=["cost_center_id", "account_id", "t", "amount_c"])


def build_cost_documents(
    ctx: GenerationContext, w: World, fixed: pd.DataFrame, ev: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Cost documents for the published months, the one-off amounts and misclassified docs."""
    raw = ctx.config.raw
    fc = raw["fixed_costs"]
    rng = ctx.seeds.rng("cost_documents")
    pub = fixed[fixed["t"] >= PUBLISHED_FROM]
    vendor = ~pub["account_id"].isin(VENDOR_EXCLUDED)
    n_structural = int((~vendor).sum())
    n_months = N_MONTHS - PUBLISHED_FROM
    combos = pub[vendor].groupby(["cost_center_id", "account_id"])["amount_c"].mean()
    target = ctx.config.count(raw["entities_demo"]["cost_transactions"])
    exp_accrual = 2 * fc["accrual_prob"] * len(combos) * n_months
    vendor_docs = max(target - n_structural - exp_accrual, len(combos) * n_months)
    weight = np.sqrt(combos.to_numpy())
    lam = pd.Series(vendor_docs * weight / weight.sum() / n_months, index=combos.index)

    docs = []  # (t, cc, account, type, cents, reverses_local)
    one_off_rows = []
    month_total = fixed.groupby(["cost_center_id", "t"])["amount_c"].sum()
    for e in ev[ev["kind"] == "one_off_expense"].itertuples():
        amount = int(np.rint(e.severity * month_total.loc[(int(e.cost_center_id), int(e.t0))]))
        one_off_rows.append((int(e.cost_center_id), ONE_OFF_ACCOUNT, int(e.t0), amount))

    open_accrual: dict[tuple[int, int], tuple[int, int]] = {}
    for (cc, acct), grp in pub.groupby(["cost_center_id", "account_id"], sort=True):
        for m, cents in zip(grp["t"], grp["amount_c"], strict=True):
            m, cents = int(m), int(cents)
            if acct == 6100:
                docs.append((m, cc, acct, "payroll", cents, -1))
                continue
            if acct == 7000:
                docs.append((m, cc, acct, "depreciation", cents, -1))
                continue
            late = 0
            prev = open_accrual.pop((cc, acct), None)
            if prev is not None:  # reverse last month's accrual; its invoice arrives now
                late = prev[1]
                docs.append((m, cc, acct, "accrual_reversal", late, prev[0]))
            accrued = 0
            if rng.random() < fc["accrual_prob"]:
                accrued = int(np.rint(cents * rng.uniform(*fc["accrual_share"])))
                docs.append((m, cc, acct, "accrual", accrued, -1))
                open_accrual[(cc, acct)] = (len(docs) - 1, accrued)
            invoiced = cents - accrued + late
            k = 1 + int(rng.poisson(max(lam.loc[(cc, acct)] - 1, 0.0)))
            for part in split_cents(rng, invoiced, k):
                docs.append((m, cc, acct, "vendor_invoice", int(part), -1))
    for cc, acct, m, amount in one_off_rows:
        docs.append((m, cc, acct, "vendor_invoice", amount, -1))

    d = pd.DataFrame(
        docs, columns=["t", "cost_center_id", "account_id", "document_type", "amount_c", "rev"]
    )
    d["local"] = np.arange(len(d))
    d["shuffle"] = rng.random(len(d))
    d = d.sort_values(["t", "cost_center_id", "account_id", "local"]).reset_index(drop=True)
    d["document_id"] = np.arange(1, len(d) + 1)
    id_of_local = pd.Series(d["document_id"].to_numpy(), index=d["local"].to_numpy())
    d["reverses_document_id"] = pd.array(
        [id_of_local[r] if r >= 0 else pd.NA for r in d["rev"]], dtype="Int64"
    )
    # the vendor is fixed before any misclassification: a wrong account keeps its true vendor
    d["vendor_code"] = [
        None if typ in ("payroll", "depreciation") else f"V{cc:03d}{acct % 1000:03d}"
        for typ, cc, acct in zip(
            d["document_type"], d["cost_center_id"], d["account_id"], strict=True
        )
    ]

    # misclassified postings: some vendor invoices of one combo land on another allowed account
    spec = raw["performance_anomalies"]["misclassified_posting"]
    allowed = allowed_accounts(raw)
    mis_rng = ctx.seeds.rng("misclassified")
    inv = d[d["document_type"] == "vendor_invoice"]
    groups = inv.groupby(["cost_center_id", "account_id"]).size()
    candidates = [
        (cc, a)
        for (cc, a) in groups.index
        if len(allowed[cc] - {a, ONE_OFF_ACCOUNT, *VENDOR_EXCLUDED}) >= 1
    ]
    mis = []
    used_docs: set[int] = set()
    for j in mis_rng.choice(len(candidates), spec["count"], replace=False):
        cc, a = candidates[j]
        alt = sorted(allowed[cc] - {a, ONE_OFF_ACCOUNT, *VENDOR_EXCLUDED})
        new = int(alt[mis_rng.integers(len(alt))])
        t0 = int(mis_rng.integers(PUBLISHED_FROM, N_MONTHS - 2))
        pool = inv[
            (inv["cost_center_id"] == cc) & (inv["account_id"] == a) & inv["t"].between(t0, t0 + 2)
        ]
        pool = pool[~pool["document_id"].isin(used_docs)]
        # skip months with a reversal on this combo: moving its late invoice away would leave the
        # reversal alone and turn the month's net against the account's natural sign
        rev_months = d.loc[
            (d["document_type"] == "accrual_reversal")
            & (d["cost_center_id"] == cc)
            & (d["account_id"] == a),
            "t",
        ]
        pool = pool[~pool["t"].isin(rev_months)]
        k = min(int(mis_rng.integers(spec["documents"][0], spec["documents"][1] + 1)), len(pool))
        ids = mis_rng.choice(pool["document_id"].to_numpy(), k, replace=False)
        for doc in sorted(ids.tolist()):
            used_docs.add(doc)
            mis.append((doc, new, a, cc, t0))
    mis_df = pd.DataFrame(
        mis,
        columns=["document_id", "posted_account_id", "correct_account_id", "cost_center_id", "t0"],
    )
    if len(mis_df):
        pos = d.set_index("document_id").index.get_indexer(mis_df["document_id"])
        d.loc[pos, "account_id"] = mis_df["posted_account_id"].to_numpy()
    one_off = pd.DataFrame(one_off_rows, columns=["cost_center_id", "account_id", "t", "amount_c"])
    return d, one_off, mis_df


# ---- plans: budget and quarterly reforecasts ------------------------------------------------


def _ratio(actual: np.ndarray, plan: np.ndarray, clip: tuple[float, float]) -> np.ndarray:
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(plan > 0, actual / plan, 1.0)
    return np.clip(r, *clip)


def build_sales_plans(ctx: GenerationContext, w: World, act: dict, mu_noevent: np.ndarray):
    """Budget and reforecast quantities and drivers for every product x segment x month."""
    raw = ctx.config.raw
    plan = raw["planning"]
    co = raw["costs"]
    clip = tuple(plan["forecast_ratio_clip"])
    cutoffs = [v["cutoff_month"] for v in raw["company_forecast"]["versions"]]
    names = [v["version"] for v in raw["company_forecast"]["versions"]]
    n_p, n_s = w.n_p, len(w.seg_ids)
    bq = np.full((n_p, n_s, N_MONTHS), np.nan)  # budget quantity, NaN = no budget
    fq = {v: np.full((n_p, n_s, N_MONTHS), np.nan) for v in names}
    fdisc = {v: np.full((len(w.bu_ids), n_s, N_MONTHS), np.nan) for v in names}
    fcost = {v: np.full((3, n_p, N_MONTHS), np.nan) for v in names}
    A = act["q"].astype(float)
    bias = (1 + w.bias)[w.prod_bu_idx][:, None]
    for y in range(len(YEARS)):
        months = np.arange(12 * y, 12 * y + 12)
        alive = w.alive[:, months]  # (n_p, 12)
        if y == 0:
            q = mu_noevent[:, :, months] * bias[:, :, None]
            planned = alive & (w.launch_t < 0)[:, None]
        else:
            prev = np.arange(12 * (y - 1), 12 * y)
            prior = A[:, :, prev].copy()
            prior[:, :, 9:] = fq[names[-1]][:, :, prev[9:]]  # 9+3 outlook for Oct to Dec
            known = w.alive[:, prev][:, None, :] & ~np.isnan(prior)
            known[:, :, 9:] &= ~np.isnan(fq[names[-1]][:, :, prev[9:]])
            prior = np.where(known, prior, np.nan)
            n_known = known.sum(axis=2, keepdims=True)
            total = np.where(known, prior, 0.0).sum(axis=2, keepdims=True)
            mean_prior = np.where(n_known > 0, total / np.maximum(n_known, 1), np.nan)
            prior = np.where(known, prior, mean_prior)
            price_ratio = w.list_price[:, y] / w.list_price[:, y - 1]
            factor = (
                (1 + w.growth_target[w.prod_bu_idx]) * price_ratio ** plan["assumed_elasticity"]
            )[:, None, None]
            q = prior * factor * bias[:, :, None]
            launched_now = (w.launch_t >= 12 * y) & (w.launch_t < 12 * y + 12)
            planned = alive & ~launched_now[:, None] & ~np.isnan(mean_prior[:, 0, 0])[:, None]
        q = np.where(planned[:, None, :], np.rint(np.nan_to_num(q)), np.nan)
        bq[:, :, months] = q

        # quarterly reforecasts: re-plan the months after the cutoff from YTD run-rates
        for c, v in zip(cutoffs, names, strict=True):
            ytd = months[:c]
            rest = months[c:]
            has_b = ~np.isnan(bq[:, :, ytd])
            a_ytd = np.where(has_b, A[:, :, ytd], 0.0)
            b_ytd = np.nan_to_num(bq[:, :, ytd])
            r = np.zeros((len(w.bu_ids), n_s))
            for b in range(len(w.bu_ids)):
                sel = w.prod_bu_idx == b
                r[b] = _ratio(a_ytd[sel].sum(axis=(0, 2)), b_ytd[sel].sum(axis=(0, 2)), clip)
            fq[v][:, :, rest] = np.rint(bq[:, :, rest] * r[w.prod_bu_idx][:, :, None])
            gross = act["gross_bu"][:, :, ytd].sum(axis=2)
            disc = act["disc_bu"][:, :, ytd].sum(axis=2)
            with np.errstate(divide="ignore", invalid="ignore"):
                d_ytd = np.where(gross > 0, disc / gross, w.seg_discount[None, :])
            fdisc[v][:, :, rest] = np.round(d_ytd, 4)[:, :, None]
            last = months[c - 1]
            fcost[v][0][:, rest] = w.unit_material[:, [last]]
            fcost[v][1][:, rest] = w.unit_labor[:, [last]]
            fcost[v][2][:, rest] = w.unit_freight[:, [last]]

    # budget drivers: policy discount, standard costs from Jan to Sep of the prior year
    b_mat = np.zeros((n_p, N_MONTHS))
    b_fr = np.zeros(N_MONTHS)
    b_lab = np.zeros((n_p, N_MONTHS))
    for y in range(len(YEARS)):
        months = np.arange(12 * y, 12 * y + 12)
        if y == 0:
            mi, fi = np.ones(len(w.bu_ids)), 1.0
        else:
            prev9 = np.arange(12 * (y - 1), 12 * (y - 1) + 9)
            mi = w.mat_index[:, prev9].mean(axis=1) * (1 + plan["material_inflation"])
            fi = w.fr_index[prev9].mean()
        b_mat[:, months] = np.round(w.mat_base * mi[w.prod_bu_idx], 4)[:, None]
        b_fr[months] = fi
        b_lab[:, months] = np.round(w.lab_base * (1 + co["wage_increase"]) ** y, 4)[:, None]
    b_fr_unit = np.round(w.fr_base[:, None] * b_fr[None, :], 4)
    return {
        "bq": bq,
        "fq": fq,
        "fdisc": fdisc,
        "fcost": fcost,
        "b_mat": b_mat,
        "b_lab": b_lab,
        "b_fr": b_fr_unit,
    }


def plan_rows(
    w: World,
    q: np.ndarray,
    disc: np.ndarray,
    mat: np.ndarray,
    lab: np.ndarray,
    fr: np.ndarray,
    version: str,
) -> pd.DataFrame:
    """Plan rows for the published months with the amounts derived from the drivers."""
    pp, ss, tt = np.nonzero(~np.isnan(q))
    keep = tt >= PUBLISHED_FROM
    pp, ss, tt = pp[keep], ss[keep], tt[keep]
    qty = q[pp, ss, tt].astype(np.int64)
    lp = w.list_price[pp, tt // 12]
    d = disc[pp, ss, tt]
    um, ul, uf = mat[pp, tt], lab[pp, tt], fr[pp, tt]
    rate = w.commission[ss]
    gross = np.rint(qty * lp * 100).astype(np.int64)
    dc = np.rint(gross * d).astype(np.int64)
    net = gross - dc
    df = pd.DataFrame(
        {
            "plan_version": version,
            "fiscal_year": YEARS[0] + tt // 12,
            "period_key": period_key(tt),
            "product_id": pp + 1,
            "segment_id": w.seg_ids[ss],
            "quantity": qty,
            "list_price": lp,
            "discount_rate": d,
            "unit_material_cost": um,
            "unit_labor_cost": ul,
            "unit_freight_cost": uf,
            "commission_rate": rate,
            "gross_revenue": gross / 100,
            "discounts": -dc / 100,
            "materials": -np.rint(qty * um * 100) / 100,
            "labor": -np.rint(qty * ul * 100) / 100,
            "freight": -np.rint(qty * uf * 100) / 100,
            "commissions": -np.rint(net * rate) / 100,
        }
    )
    return df.sort_values(["period_key", "product_id", "segment_id"]).reset_index(drop=True)


def build_fixed_plans(raw: dict, fixed: pd.DataFrame, one_off: pd.DataFrame, w: World):
    """Budget and reforecast amounts (signed) per cost center x account x month."""
    plan = raw["planning"]
    clip = tuple(plan["forecast_ratio_clip"])
    versions = raw["company_forecast"]["versions"]
    act = fixed.set_index(["cost_center_id", "account_id", "t"])["amount_c"].astype(float)
    ledger_act = act.copy()  # what the company sees: includes one-offs
    for r in one_off.itertuples():
        key = (r.cost_center_id, r.account_id, r.t)
        ledger_act.loc[key] = ledger_act.get(key, 0.0) + r.amount_c
    act, ledger_act = act.sort_index(), ledger_act.sort_index()
    bu_pos = {int(b): i for i, b in enumerate(w.bu_ids)}
    rows_b, rows_f = [], []
    combos = fixed[["cost_center_id", "account_id"]].drop_duplicates().itertuples(index=False)
    for cc, acct in combos:
        a = act.loc[(cc, acct)].reindex(range(N_MONTHS)).to_numpy()
        la = ledger_act.loc[(cc, acct)].reindex(range(N_MONTHS)).to_numpy()
        if acct == 6100:
            inc = plan["salary_increase"]
        elif acct == 7000:
            inc = plan["depreciation_increase"]
        else:
            inc = plan["inflation"]
        phase = np.ones(12)
        if acct == 6200 and cc // 10 != CORPORATE_ID:
            s = w.season[bu_pos[cc // 10]]
            amp = (
                raw["fixed_costs"]["marketing_seasonal_amplitude"]
                / raw["demand"]["seasonal_amplitude"]
            )
            phase = 1 + amp * (s - 1)
        phase = phase / phase.sum()
        budget = np.zeros(N_MONTHS)
        fcst = {v["version"]: np.full(N_MONTHS, np.nan) for v in versions}
        for y in range(len(YEARS)):
            months = np.arange(12 * y, 12 * y + 12)
            if y == 0:
                annual = a[months].sum()  # FY2022 plan = the run-rate (never published)
            else:
                prev = np.arange(12 * (y - 1), 12 * y)
                outlook = a[prev[:9]].sum() + fcst[versions[-1]["version"]][prev[9:]].sum()
                annual = outlook * (1 + inc)
            budget[months] = np.rint(annual * phase)
            for v in versions:
                c = v["cutoff_month"]
                r = _ratio(la[months[:c]].sum(), budget[months[:c]].sum(), clip)
                fcst[v["version"]][months[c:]] = np.rint(budget[months[c:]] * r)
        for m in range(PUBLISHED_FROM, N_MONTHS):
            rows_b.append(("budget", cc, acct, m, budget[m]))
            for v in versions:
                if not np.isnan(fcst[v["version"]][m]):
                    rows_f.append((v["version"], cc, acct, m, fcst[v["version"]][m]))

    def frame(rows):
        df = pd.DataFrame(rows, columns=["plan_version", "cost_center_id", "account_id", "t", "c"])
        df["fiscal_year"] = YEARS[0] + df["t"] // 12
        df["period_key"] = period_key(df["t"].to_numpy())
        df["business_unit_id"] = df["cost_center_id"] // 10
        df["amount"] = -df["c"] / 100
        cols = ["plan_version", "fiscal_year", "period_key", "cost_center_id"]
        cols += ["business_unit_id", "account_id", "amount"]
        return df[cols].sort_values(cols[:4] + ["account_id"]).reset_index(drop=True)

    return frame(rows_b), frame(rows_f)


# ---- the generator --------------------------------------------------------------------------


class PerformanceGenerator(DatasetGenerator):
    project = "04-sdl-performance"

    def generate(self, ctx: GenerationContext) -> GenerationResult:
        raw = ctx.config.raw
        w = build_world(ctx)
        ev = build_events(ctx, w)
        war, loss = apply_sales_events(w, ev)  # also shocks w.mat_index
        draw_unit_costs(ctx, w)
        no_war = np.zeros_like(war)
        mu_noevent = expected_demand(w, no_war, np.ones_like(loss), events=False)
        lines, q = build_sales_lines(ctx, w, war, loss)

        # actual aggregates the planners see (all months, warm-up included)
        bu_idx = w.prod_bu_idx[lines["p"].to_numpy()]
        gross_bu = np.zeros((len(w.bu_ids), len(w.seg_ids), N_MONTHS))
        disc_bu = np.zeros_like(gross_bu)
        where = (bu_idx, lines["s"].to_numpy(), lines["t"].to_numpy())
        np.add.at(gross_bu, where, lines["gross_c"].to_numpy())
        np.add.at(disc_bu, where, lines["disc_c"].to_numpy())
        act = {"q": q, "gross_bu": gross_bu, "disc_bu": disc_bu}
        plans = build_sales_plans(ctx, w, act, mu_noevent)
        fixed = fixed_cost_plan(ctx, w, mu_noevent)
        docs, one_off, mis = build_cost_documents(ctx, w, fixed, ev)
        budget_fixed, forecast_fixed = build_fixed_plans(raw, fixed, one_off, w)

        tables = self._dimensions(raw, w)
        tables["input_cost_index"] = self._cost_index(w)
        sales = self._sales_table(raw, w, lines)
        tables["sales_transaction"] = sales
        tables["cost_transaction"] = self._cost_table(docs)
        tables["gl_journal_line"] = post_ledger(w, sales, tables["cost_transaction"])
        tables["budget_sales"] = plan_rows(
            w,
            plans["bq"],
            np.broadcast_to(w.seg_discount[None, :, None], plans["bq"].shape),
            plans["b_mat"],
            plans["b_lab"],
            plans["b_fr"],
            "budget",
        )
        fc = []
        for v in raw["company_forecast"]["versions"]:
            name = v["version"]
            disc = plans["fdisc"][name][w.prod_bu_idx]
            mat, lab, fr = plans["fcost"][name]
            fc.append(plan_rows(w, plans["fq"][name], disc, mat, lab, fr, name))
        tables["forecast_sales"] = pd.concat(fc, ignore_index=True)
        tables["budget_fixed_cost"] = budget_fixed
        tables["forecast_fixed_cost"] = forecast_fixed
        gt = self._ground_truth(raw, w, ev, mis)
        return GenerationResult(tables=tables, ground_truth=gt)

    # ---- table builders ----

    @staticmethod
    def _dimensions(raw: dict, w: World) -> dict[str, pd.DataFrame]:
        t = np.arange(PUBLISHED_FROM, N_MONTHS)
        pk = period_key(t)
        start = pd.to_datetime([f"{k // 100}-{k % 100:02d}-01" for k in pk])
        dim_period = pd.DataFrame(
            {
                "period_key": pk,
                "fiscal_year": pk // 100,
                "fiscal_quarter": (pk % 100 - 1) // 3 + 1,
                "month": pk % 100,
                "period_start": start,
                "period_end": start + pd.offsets.MonthEnd(0),
                "month_label": [f"{k // 100}-{k % 100:02d}" for k in pk],
            }
        )
        bus = raw["business_units"]
        dim_bu = pd.DataFrame(
            {
                "business_unit_id": [b["business_unit_id"] for b in bus] + [CORPORATE_ID],
                "business_unit_name": [b["name"] for b in bus] + [raw["corporate_unit"]["name"]],
                "is_operating": [True] * len(bus) + [False],
                "seasonality_peak_month": pd.array(
                    [b["seasonality_peak_month"] for b in bus] + [None], dtype="Int64"
                ),
            }
        )
        accts = pd.DataFrame(raw["accounts"]).rename(
            columns={"name": "account_name", "ebitda": "is_above_ebitda"}
        )
        order = {line: i + 1 for i, line in enumerate(raw["pnl_lines"])}
        accts["pnl_line_order"] = accts["pnl_line"].map(order)
        accts["subledger"] = np.where(accts["account_id"].isin(SALES_ACCOUNTS), "sales", "cost")
        dim_account = accts[
            [
                "account_id",
                "account_name",
                "pnl_line",
                "pnl_line_order",
                "behavior",
                "is_above_ebitda",
                "natural_sign",
                "subledger",
            ]
        ]
        segs = raw["customer_segments"]
        dim_segment = pd.DataFrame(
            {
                "segment_id": [s["segment_id"] for s in segs],
                "segment_name": [s["name"] for s in segs],
                "discount_mean": [s["discount_mean"] for s in segs],
            }
        )
        fam = np.zeros(w.n_p, dtype=int)
        for b in range(len(w.bu_ids)):
            idx = np.nonzero(w.prod_bu_idx == b)[0]
            n_fam = min(4, max(2, len(idx) // 4))
            fam[idx] = np.arange(len(idx)) % n_fam + 1
        launch = np.where(w.launch_t >= 0, period_key(np.maximum(w.launch_t, 0)), -1)
        disc = np.where(w.disc_t < N_MONTHS, period_key(np.minimum(w.disc_t, N_MONTHS - 1)), -1)
        dim_product = pd.DataFrame(
            {
                "product_id": np.arange(1, w.n_p + 1),
                "product_name": [f"Product {i:03d}" for i in range(1, w.n_p + 1)],
                "business_unit_id": w.prod_bu,
                "product_family": [
                    f"BU{b} Family {f}" for b, f in zip(w.prod_bu, fam, strict=True)
                ],
                "launch_period": pd.array(np.where(launch > 0, launch, None), dtype="Int64"),
                "discontinue_period": pd.array(np.where(disc > 0, disc, None), dtype="Int64"),
            }
        )
        rows = []
        for p in range(w.n_p):
            for y, year in enumerate(YEARS):
                if w.alive[p, 12 * y : 12 * y + 12].any():
                    prev = w.list_price[p, y - 1] if y > 0 and w.alive[p, : 12 * y].any() else None
                    chg = None if prev is None else round(w.list_price[p, y] / prev - 1, 6)
                    rows.append((p + 1, year, w.list_price[p, y], chg))
        price_list = pd.DataFrame(
            rows, columns=["product_id", "fiscal_year", "list_price", "price_change_pct"]
        )
        return {
            "dim_period": dim_period,
            "dim_business_unit": dim_bu,
            "dim_cost_center": cost_center_table(raw),
            "dim_account": dim_account.reset_index(drop=True),
            "dim_customer_segment": dim_segment,
            "dim_product": dim_product,
            "product_price_list": price_list,
        }

    @staticmethod
    def _cost_index(w: World) -> pd.DataFrame:
        t = np.arange(PUBLISHED_FROM, N_MONTHS)
        return pd.DataFrame(
            {
                "business_unit_id": np.repeat(w.bu_ids, len(t)),
                "period_key": np.tile(period_key(t), len(w.bu_ids)),
                "material_index": np.round(w.mat_index[:, t].ravel(), 6),
            }
        )

    @staticmethod
    def _sales_table(raw: dict, w: World, lines: pd.DataFrame) -> pd.DataFrame:
        pub = lines[lines["t"] >= PUBLISHED_FROM]
        df = number_invoices(pub, w, raw["invoice"]["lines_per_invoice"])
        p = df["p"].to_numpy()
        return pd.DataFrame(
            {
                "invoice_id": df["invoice_id"].astype(np.int64),
                "line_no": df["line_no"].astype(np.int64),
                "invoice_date": df["invoice_date"],
                "period_key": period_key(df["t"].to_numpy()),
                "product_id": p + 1,
                "business_unit_id": w.prod_bu[p],
                "segment_id": w.seg_ids[df["s"].to_numpy()],
                "quantity": df["quantity"],
                "list_price": df["list_price"],
                "discount_rate": df["discount_rate"],
                "gross_amount": df["gross_c"] / 100,
                "discount_amount": df["disc_c"] / 100,
                "net_amount": df["net_c"] / 100,
                "unit_material_cost": df["unit_material_cost"],
                "unit_labor_cost": df["unit_labor_cost"],
                "unit_freight_cost": df["unit_freight_cost"],
                "commission_rate": df["commission_rate"],
                "material_cost": df["mat_c"] / 100,
                "labor_cost": df["lab_c"] / 100,
                "freight_cost": df["fr_c"] / 100,
                "commission_cost": df["com_c"] / 100,
            }
        ).sort_values(["invoice_id", "line_no"], ignore_index=True)

    @staticmethod
    def _cost_table(d: pd.DataFrame) -> pd.DataFrame:
        t = d["t"].to_numpy()
        days = np.array([business_days(m)[-1] for m in range(N_MONTHS)])
        firsts = np.array([business_days(m)[0] for m in range(N_MONTHS)])
        # payroll, depreciation and accruals at month end; reversals on the first business day;
        # vendor invoices spread over the month by their order
        span = (days[t] - firsts[t]).astype("timedelta64[D]").astype(int)
        frac = d["shuffle"].to_numpy()
        spread = firsts[t] + (np.floor(frac * (span + 1))).astype("timedelta64[D]")
        posting = np.where(
            d["document_type"].isin(["payroll", "depreciation", "accrual"]),
            days[t],
            np.where(d["document_type"] == "accrual_reversal", firsts[t], spread),
        )
        out = pd.DataFrame(
            {
                "document_id": d["document_id"].astype(np.int64),
                "posting_date": pd.to_datetime(posting),
                "period_key": period_key(t),
                "cost_center_id": d["cost_center_id"].astype(np.int64),
                "business_unit_id": (d["cost_center_id"] // 10).astype(np.int64),
                "account_id": d["account_id"].astype(np.int64),
                "document_type": d["document_type"],
                "amount_abs": d["amount_c"] / 100,
                "reverses_document_id": d["reverses_document_id"],
                "vendor_code": d["vendor_code"],
            }
        )
        return out

    @staticmethod
    def _ground_truth(raw: dict, w: World, ev: pd.DataFrame, mis: pd.DataFrame):
        pp, ss = np.meshgrid(np.arange(w.n_p), np.arange(len(w.seg_ids)), indexing="ij")
        elastic = pd.DataFrame(
            {
                "product_id": pp.ravel() + 1,
                "segment_id": w.seg_ids[ss.ravel()],
                "base_elasticity": np.round(w.base_elasticity[pp.ravel()], 6),
                "segment_factor": w.seg_factor[ss.ravel()],
                "true_elasticity": np.round(w.elasticity.ravel(), 6),
            }
        )
        bias = pd.DataFrame(
            {
                "business_unit_id": w.bu_ids,
                "planning_bias": np.round(w.bias, 6),
                "budget_growth_target": w.growth_target,
                "true_demand_trend": np.round(w.trend, 6),
            }
        )
        events = pd.DataFrame(
            {
                "event_id": ev["event_id"],
                "kind": ev["kind"],
                "business_unit_id": ev["business_unit_id"].astype(np.int64),
                "segment_id": pd.array(ev["segment_id"], dtype="Int64"),
                "cost_center_id": pd.array(ev["cost_center_id"], dtype="Int64"),
                "start_period": period_key(ev["t0"].to_numpy()),
                "end_period": period_key(ev["t1"].to_numpy()),
                "severity": np.round(ev["severity"].astype(float), 6),
            }
        )
        n0 = len(events)
        if len(mis):
            groups = mis.groupby(
                ["cost_center_id", "correct_account_id", "posted_account_id", "t0"], sort=False
            ).size()
            extra = pd.DataFrame(
                {
                    "event_id": np.arange(n0 + 1, n0 + 1 + len(groups)),
                    "kind": "misclassified_posting",
                    "business_unit_id": [k[0] // 10 for k in groups.index],
                    "segment_id": pd.array([None] * len(groups), dtype="Int64"),
                    "cost_center_id": pd.array([k[0] for k in groups.index], dtype="Int64"),
                    "start_period": period_key(np.array([k[3] for k in groups.index])),
                    "end_period": period_key(np.array([k[3] + 2 for k in groups.index])),
                    "severity": groups.to_numpy().astype(float),
                }
            )
            events = pd.concat([events, extra], ignore_index=True)
        mis_doc = mis[["document_id", "posted_account_id", "correct_account_id"]].reset_index(
            drop=True
        )
        return {
            "gt_product_elasticity": elastic,
            "gt_planning_bias": bias,
            "gt_injected_event": events,
            "gt_misclassified_document": mis_doc,
        }


# ---- ledger ---------------------------------------------------------------------------------

SALES_COLUMN = {
    4000: ("gross_amount", 1),
    4100: ("discount_amount", -1),
    5000: ("material_cost", -1),
    5100: ("labor_cost", -1),
    6000: ("freight_cost", -1),
    6050: ("commission_cost", -1),
}


def cents(x) -> np.ndarray:
    return np.rint(np.asarray(x, dtype=float) * 100).astype(np.int64)


def post_ledger(w: World, sales: pd.DataFrame, costs: pd.DataFrame) -> pd.DataFrame:
    """Monthly posting of both subledgers (kpi_definitions.md identity 2)."""
    parts = []
    keys = ["period_key", "business_unit_id", "product_id", "segment_id"]
    for account, (col, sign) in SALES_COLUMN.items():
        g = (
            sales.assign(c=cents(sales[col]))
            .groupby(keys, sort=True)
            .agg(c=("c", "sum"), n=("c", "size"))
            .reset_index()
        )
        g["account_id"] = account
        function = 1 if account in MANUFACTURING_ACCOUNTS else 2
        g["cost_center_id"] = g["business_unit_id"] * 10 + function
        g["amount"] = sign * g["c"] / 100
        g["source"] = "sales"
        parts.append(g)
    nat = -1
    signed = np.where(costs["document_type"] == "accrual_reversal", -nat, nat)
    cg = (
        costs.assign(c=cents(costs["amount_abs"]) * signed)
        .groupby(["period_key", "business_unit_id", "cost_center_id", "account_id"], sort=True)
        .agg(c=("c", "sum"), n=("c", "size"))
        .reset_index()
    )
    cg["amount"] = cg["c"] / 100
    cg["source"] = "cost"
    cg["product_id"] = pd.NA
    cg["segment_id"] = pd.NA
    parts.append(cg)
    gl = pd.concat(parts, ignore_index=True)
    gl["product_id"] = pd.array(gl["product_id"], dtype="Int64")
    gl["segment_id"] = pd.array(gl["segment_id"], dtype="Int64")
    gl = gl.sort_values(
        ["period_key", "source", "account_id", "cost_center_id", "product_id", "segment_id"],
        kind="stable",
        na_position="first",
    ).reset_index(drop=True)
    return pd.DataFrame(
        {
            "journal_line_id": np.arange(1, len(gl) + 1),
            "period_key": gl["period_key"].astype(np.int64),
            "account_id": gl["account_id"].astype(np.int64),
            "cost_center_id": gl["cost_center_id"].astype(np.int64),
            "business_unit_id": gl["business_unit_id"].astype(np.int64),
            "product_id": pd.array(gl["product_id"], dtype="Int64"),
            "segment_id": pd.array(gl["segment_id"], dtype="Int64"),
            "source": gl["source"],
            "amount": gl["amount"].astype(float),
            "source_row_count": gl["n"].astype(np.int64),
        }
    )
