"""SDL Performance FY2026 scenarios: the driver model re-run under shocks, with paired replications.

The FY2026 baseline is built from FY2025 by product x segment x month, using only estimates from
the data (never the hidden ground truth):
- Volume = FY2025 volume of the cell (the mean of October to December for products launched in
  FY2025) x (1 + the unit's underlying growth FY2025 vs FY2024, price effect removed) x the
  response to the list price change, x random noise: a cell term and a unit x month term,
  log-normal, with spreads measured on the FY2025 one-month-ahead forecast errors.
- List price = FY2025 list price x (1 + the unit's mean January increase of FY2023 to FY2025);
  discount = the cell's FY2025 rate.
- Material per unit = the cell's FY2025 mean x the unit's material index path (a random walk from
  December 2025 with the drift and spread of its FY2023 to FY2025 monthly changes) / the FY2025
  mean index. Labor and freight per unit = FY2025 mean x (1 + FY2025 vs FY2024 change); commission
  = the cell's FY2025 rate x net revenue.
- Fixed costs above EBITDA = FY2025 actual per cost center and account x (1 + the account's
  FY2025 vs FY2024 change); no randomness (the one-off expenses of FY2025 are carried over).
- Price response = (price factor) ^ elasticity, with the segment elasticity drawn per replication
  from N(estimate, standard error) of the instrumented M4 estimate, capped at 0.

Replication r uses the seed `base + r * seed_step` in every scenario, and every random draw is
made before the scenario's factors are applied, so scenario and baseline share all their draws
(exact common random numbers). Differences are the mean of the paired differences with a 95% t
interval over the replications; the 2.5% to 97.5% range of the replications is reported next to
it as the spread of outcomes. Everything here is `data_origin = scenario`: a simulation under
stated assumptions, not a forecast of real events.
"""

# ruff: noqa: E501  (long report strings)
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from sdl.scenario_engine import DataOrigin, summarize, tag_origin
from sdl.synthetic_core import SeedFactory

KPIS = [
    "net_revenue",
    "units",
    "contribution_margin",
    "contribution_margin_ratio",
    "fixed_costs",
    "ebitda",
    "ebitda_margin",
    "break_even_revenue",
]
FACTORS = ("material_factor", "freight_factor", "price_factor", "volume_factor")


@dataclass
class Base:
    """FY2026 drivers per cell (rows) and month (columns 0..11), estimated from the data."""

    unit: np.ndarray
    segment: np.ndarray
    qty: np.ndarray  # (n, 12) expected volume before noise and before the list price response
    list_price: np.ndarray  # (n,) FY2026 list price
    list_change: np.ndarray  # (n,) FY2026 / FY2025 list price
    discount: np.ndarray
    material: np.ndarray  # (n,) FY2025 mean material cost per unit
    labor: np.ndarray
    freight: np.ndarray
    commission_rate: np.ndarray
    idx_start: dict  # unit -> December 2025 index / FY2025 mean index
    idx_drift: dict
    idx_sd: dict
    fixed: float  # fixed costs above EBITDA (signed, negative)
    sigma_cell: float
    sigma_unit: float
    elasticity: pd.DataFrame  # by segment: elasticity, std_error


def build_base(
    tables: dict, curated: dict, elasticity: pd.DataFrame, forecast_tab: pd.DataFrame, year: int
) -> Base:
    last = year - 1
    st = tables["sales_transaction"]
    st = st[st["period_key"] // 100 >= last - 1].assign(
        fy=lambda d: d["period_key"] // 100, m=lambda d: d["period_key"] % 100
    )
    prod = tables["dim_product"].set_index("product_id")
    gone = prod["discontinue_period"].notna() & (
        prod["discontinue_period"].fillna(0) <= last * 100 + 12
    )
    cur = st[(st["fy"] == last) & ~st["product_id"].isin(prod.index[gone])]
    keys = ["product_id", "segment_id"]
    q = (
        cur.pivot_table(index=keys, columns="m", values="quantity", aggfunc="sum", fill_value=0)
        .reindex(columns=range(1, 13), fill_value=0)
        .astype(float)
    )
    cells = q.index
    unit = prod.loc[cells.get_level_values(0), "business_unit_id"].to_numpy()
    segment = cells.get_level_values(1).to_numpy()
    sums = (
        cur.groupby(keys)[
            [
                "quantity",
                "net_amount",
                "gross_amount",
                "material_cost",
                "labor_cost",
                "freight_cost",
                "commission_cost",
            ]
        ]
        .sum()
        .reindex(cells)
    )
    qty_y = sums["quantity"].to_numpy()

    launched = (
        prod.loc[cells.get_level_values(0), "launch_period"].fillna(0).to_numpy() // 100 == last
    )
    late = q[[10, 11, 12]].mean(axis=1).to_numpy()
    qty = np.where(launched[:, None], late[:, None], q.to_numpy())

    # underlying growth by unit (FY2025 vs FY2024 on cells sold in both, price effect removed)
    el = elasticity.reindex(segment)["elasticity"].to_numpy()
    both = st.groupby(["fy", *keys])[["quantity", "net_amount"]].sum()
    prev, now = both.loc[last - 1].reindex(cells), both.loc[last].reindex(cells)
    ok = (prev["quantity"] > 0).to_numpy() & (now["quantity"] > 0).to_numpy() & ~launched
    p_ratio = (now["net_amount"] / now["quantity"]) / (prev["net_amount"] / prev["quantity"])
    adj = prev["quantity"].to_numpy() * p_ratio.to_numpy() ** el
    g = (
        pd.DataFrame(
            {"u": unit, "num": np.where(ok, now["quantity"], 0), "den": np.where(ok, adj, 0)}
        )
        .groupby("u")[["num", "den"]]
        .sum()
    )
    growth = (g["num"] / g["den"]).clip(0.7, 1.3).reindex(unit).to_numpy()
    qty = qty * growth[:, None]

    pl = tables["product_price_list"]
    inc = pl[pl["fiscal_year"].between(last - 2, last)].merge(
        prod[["business_unit_id"]], left_on="product_id", right_index=True
    )
    unit_inc = inc.groupby("business_unit_id")["price_change_pct"].mean()
    lp_last = (
        pl[pl["fiscal_year"] == last]
        .set_index("product_id")["list_price"]
        .reindex(cells.get_level_values(0))
        .to_numpy()
    )
    list_change = 1 + unit_inc.reindex(unit).to_numpy()

    def per_unit_change(col):
        a = st.groupby(["fy", "business_unit_id"]).apply(
            lambda d: d[col].sum() / d["quantity"].sum(), include_groups=False
        )
        return (a.loc[last] / a.loc[last - 1]).reindex(unit).to_numpy()

    idx = (
        tables["input_cost_index"]
        .assign(fy=lambda d: d["period_key"] // 100)
        .sort_values("period_key")
    )
    start, drift, sd = {}, {}, {}
    for u, d in idx.groupby("business_unit_id"):
        dl = np.diff(np.log(d["material_index"].to_numpy()))
        start[u] = float(
            d["material_index"].iloc[-1] / d.loc[d["fy"] == last, "material_index"].mean()
        )
        drift[u], sd[u] = float(dl.mean()), float(dl.std(ddof=1))

    pnl = curated["pnl_month"]
    fx = pnl[pnl["is_above_ebitda"] & (pnl["behavior"] == "fixed")]
    by_acct = fx.groupby(["fiscal_year", "account_id"])["actual"].sum()
    change = (by_acct.loc[last] / by_acct.loc[last - 1]).replace([np.inf, -np.inf], 1.0).fillna(1.0)
    fixed = float((by_acct.loc[last] * change).sum())

    h1 = forecast_tab[
        (forecast_tab["horizon"] == 1)
        & (forecast_tab["actual_net_revenue"] > 0)
        & (forecast_tab["driver_net_revenue"] > 0)
    ]
    lr = np.log(h1["actual_net_revenue"] / h1["driver_net_revenue"])
    unit_mean = lr.groupby([h1["business_unit_id"], h1["target"]]).transform("mean")
    sigma_cell = float((lr - unit_mean).std(ddof=1))
    um = h1.groupby(["business_unit_id", "target"])[
        ["actual_net_revenue", "driver_net_revenue"]
    ].sum()
    sigma_unit = float(np.log(um["actual_net_revenue"] / um["driver_net_revenue"]).std(ddof=1))

    return Base(
        unit=unit,
        segment=segment,
        qty=qty,
        list_price=lp_last * list_change,
        list_change=list_change,
        discount=(1 - sums["net_amount"] / sums["gross_amount"]).to_numpy(),
        material=(sums["material_cost"] / qty_y).to_numpy(),
        labor=(sums["labor_cost"] / qty_y).to_numpy() * per_unit_change("labor_cost"),
        freight=(sums["freight_cost"] / qty_y).to_numpy() * per_unit_change("freight_cost"),
        commission_rate=(sums["commission_cost"] / sums["net_amount"]).to_numpy(),
        idx_start=start,
        idx_drift=drift,
        idx_sd=sd,
        fixed=fixed,
        sigma_cell=sigma_cell,
        sigma_unit=sigma_unit,
        elasticity=elasticity[["elasticity", "std_error"]],
    )


def draws(base: Base, seed: int) -> dict:
    """Every random draw of one replication (shared by all scenarios)."""
    s = SeedFactory(seed)
    n = len(base.unit)
    units = sorted(set(base.unit))
    z_cell = s.rng("scenario:cell_noise").standard_normal((n, 12))
    z_unit = s.rng("scenario:unit_noise").standard_normal((len(units), 12))
    rng_i = s.rng("scenario:material_index")
    index = {}
    for u in units:
        steps = rng_i.normal(base.idx_drift[u], base.idx_sd[u], 12)
        index[u] = base.idx_start[u] * np.exp(np.cumsum(steps))
    e = base.elasticity
    eps = np.minimum(s.rng("scenario:elasticity").normal(e["elasticity"], e["std_error"]), 0.0)
    return {
        "z_cell": z_cell,
        "z_unit": z_unit[[units.index(u) for u in base.unit]],
        "index": np.vstack([index[u] for u in base.unit]),
        "elasticity": pd.Series(eps, index=e.index).reindex(base.segment).to_numpy(),
    }


def simulate(base: Base, d: dict, factors: dict) -> dict:
    f = {k: float(factors.get(k, 1.0)) for k in FACTORS}
    sc, su = base.sigma_cell, base.sigma_unit
    noise = np.exp(sc * d["z_cell"] + su * d["z_unit"] - 0.5 * (sc**2 + su**2))
    response = (base.list_change * f["price_factor"]) ** d["elasticity"]
    qty = base.qty * noise * response[:, None] * f["volume_factor"]
    net_price = base.list_price * f["price_factor"] * (1 - base.discount)
    revenue = qty * net_price[:, None]
    material = base.material[:, None] * d["index"] * f["material_factor"]
    unit_var = material + (base.labor + base.freight * f["freight_factor"])[:, None]
    variable = qty * unit_var + revenue * base.commission_rate[:, None]
    nr, var = float(revenue.sum()), float(variable.sum())
    cm = nr - var
    ebitda = cm + base.fixed
    ratio = cm / nr
    return {
        "net_revenue": nr,
        "units": float(qty.sum()),
        "contribution_margin": cm,
        "contribution_margin_ratio": ratio,
        "fixed_costs": base.fixed,
        "ebitda": ebitda,
        "ebitda_margin": ebitda / nr,
        "break_even_revenue": -base.fixed / ratio if ratio > 0 else np.nan,
    }


def run_scenarios(base: Base, raw: dict) -> pd.DataFrame:
    runs = raw["scenario_runs"]
    seed0, step = int(raw["generation"]["seed"]), int(runs["seed_step"])
    rows = []
    for r in range(int(runs["replications"])):
        d = draws(base, seed0 + r * step)
        for key, sc in raw["scenarios"].items():
            rows.append({"scenario_key": key, "replication": r, **simulate(base, d, sc)})
    return pd.DataFrame(rows)


def summarize_runs(runs: pd.DataFrame, raw: dict) -> pd.DataFrame:
    rows = []
    for key, g in runs.groupby("scenario_key", sort=False):
        for k in KPIS:
            x = g[k].to_numpy(float)
            s = summarize(x)
            rows.append(
                {
                    "scenario_key": key,
                    "scenario_name": raw["scenarios"][key]["name"],
                    "kpi": k,
                    "mean": s.mean,
                    "ci_low": s.ci_low,
                    "ci_high": s.ci_high,
                    "p2_5": float(np.quantile(x, 0.025)),
                    "p97_5": float(np.quantile(x, 0.975)),
                    "n": s.n,
                }
            )
    return pd.DataFrame(rows)


def paired_deltas(runs: pd.DataFrame, raw: dict) -> pd.DataFrame:
    base_key = raw["scenario_runs"]["baseline"]
    b = runs[runs["scenario_key"] == base_key].set_index("replication")
    rows = []
    for key, g in runs[runs["scenario_key"] != base_key].groupby("scenario_key", sort=False):
        a = g.set_index("replication")
        for k in KPIS:
            diff = (a[k] - b.loc[a.index, k]).to_numpy(float)
            s = summarize(diff)
            rows.append(
                {
                    "scenario_key": key,
                    "scenario_name": raw["scenarios"][key]["name"],
                    "kpi": k,
                    "mean_delta": s.mean,
                    "ci_low": s.ci_low,
                    "ci_high": s.ci_high,
                    "p2_5": float(np.quantile(diff, 0.025)),
                    "p97_5": float(np.quantile(diff, 0.975)),
                    "n": s.n,
                }
            )
    return pd.DataFrame(rows)


def tag(df: pd.DataFrame) -> pd.DataFrame:
    out = tag_origin(df.drop(columns="scenario_key"), DataOrigin.SCENARIO)
    out["scenario_key"] = df["scenario_key"].to_numpy()
    return out


def report_markdown(
    env: str, raw: dict, base: Base, summary: pd.DataFrame, deltas: pd.DataFrame
) -> str:
    runs = raw["scenario_runs"]
    money = {"net_revenue", "contribution_margin", "fixed_costs", "ebitda", "break_even_revenue"}

    def fmt(k, v):
        if k in money:
            return f"{v / 1e6:,.2f} M"
        if k == "units":
            return f"{v / 1e3:,.0f} k"
        return f"{v:.2%}" if k in ("contribution_margin_ratio", "ebitda_margin") else f"{v:,.3f}"

    ratios = {"contribution_margin_ratio", "ebitda_margin"}

    def fmt_d(k, v):
        if k in ratios:
            return f"{v * 100:+.2f} pp"
        if k == "units":
            return f"{v / 1e3:+,.0f} k"
        return f"{v / 1e6:+,.2f} M"

    L = [
        f"# SDL Performance scenarios ({env}), FY{runs['horizon_year']}",
        "",
        "_Synthetic data. Scenarios are simulations under stated assumptions (`data_origin = scenario`), not forecasts of real events or validated estimates._",
        "",
        f"{runs['replications']} paired replications per scenario (common random numbers: every scenario uses the same draws). Money in million CU. Mean with a 95% t interval of the mean; the 2.5% to 97.5% range of the replications is the spread of outcomes. Fixed costs are not random. Noise spreads from the FY2025 forecast errors: cell {base.sigma_cell:.3f}, unit x month {base.sigma_unit:.3f} (log scale).",
        "",
        "## Scenario definitions",
        "",
        "| Key | Scenario | Definition |",
        "|---|---|---|",
    ]
    L += [f"| {k} | {v['name']} | {v['description']} |" for k, v in raw["scenarios"].items()]
    L += [
        "",
        "## KPI levels",
        "",
        "| Scenario | " + " | ".join(KPIS) + " |",
        "|---|" + "---|" * len(KPIS),
    ]
    for key in raw["scenarios"]:
        s = summary[summary["scenario_key"] == key].set_index("kpi")
        L.append(f"| {key} | " + " | ".join(fmt(k, s.loc[k, "mean"]) for k in KPIS) + " |")
    L += [
        "",
        "## Paired differences against the baseline",
        "",
        "| Scenario | KPI | Mean difference | 95% interval of the mean | 2.5% to 97.5% of replications |",
        "|---|---|---|---|---|",
    ]
    for _, r in deltas[
        deltas["kpi"].isin(
            ["net_revenue", "units", "contribution_margin", "ebitda", "ebitda_margin"]
        )
    ].iterrows():
        k = r["kpi"]
        L.append(
            f"| {r['scenario_key']} {r['scenario_name']} | {k} | {fmt_d(k, r['mean_delta'])} | {fmt_d(k, r['ci_low'])} to {fmt_d(k, r['ci_high'])} | {fmt_d(k, r['p2_5'])} to {fmt_d(k, r['p97_5'])} |"
        )
    L += [
        "",
        "## Reading the results",
        "",
        "- The intervals cover the simulation noise and, for the price scenarios, the uncertainty of the estimated elasticities. They do not cover model error: the FY2026 drivers are extrapolated from FY2025 and the elasticities are constant by segment.",
        "- Fixed costs carry FY2025 over with each account's last change, one-off expenses included.",
        "",
    ]
    return "\n".join(L)
