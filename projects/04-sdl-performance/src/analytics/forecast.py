"""Driver-based forecast of net revenue and contribution margin, with baselines (M4).

Grain: product x segment x target month. Test year FY2025 with monthly origins: origin o is the
last month with actuals (202412 to 202511) and the forecast covers o+1 to o+3 inside FY2025. A
forecast at origin o reads only rows with period <= o, the price list of the target year (set
before the year) and the public product lifecycle (launch and discontinuation months).

Driver model: volume x net price, and volume x unit contribution.
- Net price = list price of the target year x (1 - discount rate of the cell over the three months
  up to the origin).
- Volume = volume of the cell a year before the target x the underlying growth of its business
  unit and segment x (forecast net price / net price a year before) ^ estimated elasticity of the
  segment. Underlying growth = volume of the last three months / the same months a year earlier
  after removing the price effect, clipped to [0.7, 1.3].
- Cells without a usable year-ago month (launched less than 15 months before the target, or in
  the six months before a discontinuation) use the mean volume of the last three months instead.
  Cells with no history at all (not yet launched at the origin) use the company budget volume.
  Discontinued products are 0 from their discontinuation month.
- Unit variable cost = the cell's mean over the last three months (forecast contribution margin).

Baselines: seasonal naive (the cell's actual a year before) and the company budget. The company's
own reforecast available at the origin (latest version with a cutoff at or before the origin
inside the target year, else the budget) is reported as a third reference. Synthetic data only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

GROWTH_CLIP = (0.7, 1.3)
WINDOW = 3
METHODS = ("driver", "seasonal_naive", "company_budget", "company_forecast")
CUTOFF = {"3+9": 3, "6+6": 6, "9+3": 9}


def _add_months(period: int, n: int) -> int:
    y, m = divmod(period // 100 * 12 + period % 100 - 1 + n, 12)
    return y * 100 + m + 1


def _cube(psm: pd.DataFrame, col: str, periods) -> pd.DataFrame:
    return (
        psm.astype({col: float})
        .pivot_table(
            index=["product_id", "segment_id"],
            columns="period_key",
            values=col,
            aggfunc="sum",
            fill_value=0.0,
        )
        .reindex(columns=periods, fill_value=0.0)
        .astype(float)
    )


class Inputs:
    """Cell x month matrices built once; every forecast reads them only up to its origin."""

    def __init__(self, psm, price_list, dim_product, budget_sales, forecast_sales, elasticity):
        self.periods = sorted(psm["period_key"].unique())
        c = {k: _cube(psm, f"act_{k}", self.periods) for k in ("quantity", "net_revenue")}
        c["gross"] = _cube(psm, "act_gross_revenue", self.periods)
        c["vcost"] = _cube(psm, "act_variable_cost", self.periods)
        cells = c["quantity"].index
        self.cells = cells
        self.q, self.r, self.g, self.v = (
            c[k].to_numpy() for k in ("quantity", "net_revenue", "gross", "vcost")
        )
        b = budget_sales.assign(net=budget_sales["gross_revenue"] + budget_sales["discounts"])
        b["var"] = b[["materials", "labor", "freight", "commissions"]].sum(axis=1)
        self.bud = {
            k: _cube(b.rename(columns={col: f"act_{k}"}), f"act_{k}", self.periods)
            .reindex(cells, fill_value=0.0)
            .to_numpy()
            for k, col in (
                ("quantity", "quantity"),
                ("net_revenue", "net"),
                ("variable_cost", "var"),
            )
        }
        f = forecast_sales.assign(net=forecast_sales["gross_revenue"] + forecast_sales["discounts"])
        f["var"] = f[["materials", "labor", "freight", "commissions"]].sum(axis=1)
        self.fct = {
            v: {
                k: _cube(fv.rename(columns={col: f"act_{k}"}), f"act_{k}", self.periods)
                .reindex(cells, fill_value=0.0)
                .to_numpy()
                for k, col in (("net_revenue", "net"), ("variable_cost", "var"))
            }
            for v, fv in f.groupby("plan_version")
        }
        prod = dim_product.set_index("product_id").loc[cells.get_level_values(0)]
        self.launch = prod["launch_period"].fillna(0).astype(int).to_numpy()
        self.discontinue = prod["discontinue_period"].fillna(999999).astype(int).to_numpy()
        self.unit = prod["business_unit_id"].to_numpy()
        self.segment = cells.get_level_values(1).to_numpy()
        lp = price_list.set_index(["product_id", "fiscal_year"])["list_price"]
        self.list_price = {
            y: lp.reindex(
                pd.MultiIndex.from_arrays([cells.get_level_values(0), np.full(len(cells), y)])
            ).to_numpy()
            for y in sorted({p // 100 for p in self.periods})
        }
        self.elasticity = elasticity.reindex(self.segment).to_numpy()
        self.col = {p: i for i, p in enumerate(self.periods)}


def _unit_price(r, q):
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(q > 0, r / q, np.nan)


def driver_forecast(x: Inputs, origin: int, target: int) -> dict[str, np.ndarray]:
    """Quantity, net revenue and variable cost (signed) per cell for one origin and target."""
    oi, ti = x.col[origin], x.col[target]
    win = slice(oi - WINDOW + 1, oi + 1)
    q_w, r_w, g_w, v_w = (
        x.q[:, win].sum(1),
        x.r[:, win].sum(1),
        x.g[:, win].sum(1),
        x.v[:, win].sum(1),
    )
    with np.errstate(divide="ignore", invalid="ignore"):
        disc = np.where(g_w > 0, 1 - r_w / g_w, np.nan)
        uvc = np.where(q_w > 0, v_w / q_w, np.nan)
    price = x.list_price[target // 100] * (1 - disc)
    eps = x.elasticity

    # underlying growth of the unit and segment, price effect removed (all from <= origin)
    ago = slice(oi - WINDOW + 1 - 12, oi + 1 - 12)
    p_now = _unit_price(x.r[:, win], x.q[:, win])
    p_ago = _unit_price(x.r[:, ago], x.q[:, ago])
    adj = x.q[:, ago] * (p_now / p_ago) ** eps[:, None]
    ok = np.isfinite(adj) & (x.q[:, ago] > 0)
    key = pd.MultiIndex.from_arrays([x.unit, x.segment])
    num = pd.Series(np.where(ok, x.q[:, win], 0).sum(1), index=key).groupby(level=[0, 1]).sum()
    den = pd.Series(np.where(ok, adj, 0).sum(1), index=key).groupby(level=[0, 1]).sum()
    growth = (num / den.replace(0, np.nan)).fillna(1.0).clip(*GROWTH_CLIP)
    growth = growth.reindex(key).to_numpy()

    year_ago = ti - 12
    q_ago, p_ago_t = x.q[:, year_ago], _unit_price(x.r[:, year_ago], x.q[:, year_ago])
    seasonal = q_ago * growth * (price / p_ago_t) ** eps
    usable = (
        (x.launch <= _add_months(target, -15))
        & (x.discontinue > _add_months(target, 6))
        & (q_ago > 0)
        & np.isfinite(seasonal)
    )
    recent = q_w / WINDOW
    qty = np.where(usable, seasonal, recent)
    no_history = (q_w == 0) & ~usable
    qty = np.where(no_history, x.bud["quantity"][:, ti], qty)
    bud_price = _unit_price(x.bud["net_revenue"][:, ti], x.bud["quantity"][:, ti])
    bud_uvc = _unit_price(x.bud["variable_cost"][:, ti], x.bud["quantity"][:, ti])
    price = np.where(np.isfinite(price), price, bud_price)
    uvc = np.where(np.isfinite(uvc), uvc, bud_uvc)
    live = (x.launch <= target) & (x.discontinue > target)
    qty = np.where(live, np.nan_to_num(qty), 0.0)
    return {
        "quantity": qty,
        "net_revenue": qty * np.nan_to_num(price),
        "variable_cost": qty * np.nan_to_num(uvc),
    }


def company_version(origin: int, target: int) -> str | None:
    """The latest company reforecast made at or before the origin for the target's year."""
    if origin // 100 != target // 100:
        return None
    done = [v for v, c in CUTOFF.items() if c <= origin % 100]
    return done[-1] if done else None


def forecast_table(x: Inputs, test_year: int, horizon: int) -> pd.DataFrame:
    """Every method for every origin, horizon and cell of the test year (actuals for evaluation)."""
    frames = []
    first = x.col[test_year * 100 + 1]
    for oi in range(first - 1, len(x.periods) - 1):
        origin = x.periods[oi]
        for h in range(1, horizon + 1):
            ti = oi + h
            if ti >= len(x.periods) or x.periods[ti] // 100 != test_year:
                continue
            target = x.periods[ti]
            d = driver_forecast(x, origin, target)
            version = company_version(origin, target)
            src = x.fct[version] if version else x.bud
            frame = pd.DataFrame(
                {
                    "origin": origin,
                    "target": target,
                    "horizon": h,
                    "product_id": x.cells.get_level_values(0),
                    "segment_id": x.segment,
                    "business_unit_id": x.unit,
                    "actual_net_revenue": x.r[:, ti],
                    "actual_contribution": x.r[:, ti] + x.v[:, ti],
                    "driver_net_revenue": d["net_revenue"],
                    "driver_contribution": d["net_revenue"] + d["variable_cost"],
                    "seasonal_naive_net_revenue": x.r[:, ti - 12],
                    "seasonal_naive_contribution": x.r[:, ti - 12] + x.v[:, ti - 12],
                    "company_budget_net_revenue": x.bud["net_revenue"][:, ti],
                    "company_budget_contribution": x.bud["net_revenue"][:, ti]
                    + x.bud["variable_cost"][:, ti],
                    "company_forecast_net_revenue": src["net_revenue"][:, ti],
                    "company_forecast_contribution": src["net_revenue"][:, ti]
                    + src["variable_cost"][:, ti],
                    "company_forecast_version": version or "budget",
                }
            )
            frames.append(frame)
    out = pd.concat(frames, ignore_index=True)
    keep = out.filter(like="_net_revenue").abs().sum(axis=1) > 0
    return out[keep].reset_index(drop=True)


def evaluate(table: pd.DataFrame) -> pd.DataFrame:
    """WAPE and bias (kpi_definitions.md section 7) by grain, measure, method and horizon."""
    rows = []
    grains = {"product_month": ["product_id"], "unit_month": ["business_unit_id"]}
    for grain, keys in grains.items():
        for measure in ("net_revenue", "contribution"):
            cols = [f"actual_{measure}"] + [f"{m}_{measure}" for m in METHODS]
            g = table.groupby(["origin", "target", "horizon", *keys])[cols].sum().reset_index()
            for h in [*sorted(g["horizon"].unique()), "all"]:
                s = g if h == "all" else g[g["horizon"] == h]
                a = s[f"actual_{measure}"]
                for m in METHODS:
                    f = s[f"{m}_{measure}"]
                    rows.append(
                        {
                            "grain": grain,
                            "measure": measure,
                            "method": m,
                            "horizon": str(h),
                            "n": len(s),
                            "wape": float((a - f).abs().sum() / a.abs().sum()),
                            "bias": float((f - a).sum() / a.abs().sum()),
                        }
                    )
    return pd.DataFrame(rows)
