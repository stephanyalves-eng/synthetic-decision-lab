"""Price elasticity of volume by customer segment, estimated from the training years only.

Panel of product x segment x month rows of `product_segment_month` (products with no launch or
discontinuation in the window, so the lifecycle ramp and fade do not pass for a price response):

    log(q) = a[product x segment] + b[business unit x month] + e[segment] * log(net unit price)

The product x segment effect absorbs levels; the unit x month effect absorbs each unit's
seasonality, trend, unit-wide events and the average January price increase. What is left is
the spread of price changes across products and segments inside a unit and month.

Two estimators, one elasticity per segment:
- `ols` (baseline): least squares on the realized unit price. The realized monthly discount
  carries line-level noise that does not move demand, which biases the estimate towards zero.
- `iv` (candidate): the same equation with the log list price of the year as the instrument for
  the log net unit price (list prices are set before the year; the instrument is only as good as
  the assumption that list price changes are not chosen in reaction to demand shocks).
Standard errors are cluster-robust by product x segment.

The hidden true elasticities in data/ground_truth are read only by `evaluate`.
Synthetic data only; an estimate here is not a validated market elasticity.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

MIN_QUANTITY = 5  # rows with very few units have a noisy unit price; they are dropped
METHODS = ("ols", "iv")


def steady_products(dim_product: pd.DataFrame) -> pd.Series:
    """Products sold over the whole window (no launch or discontinuation; both are public)."""
    p = dim_product
    return p.loc[p["launch_period"].isna() & p["discontinue_period"].isna(), "product_id"]


def panel(psm, price_list, dim_product, years) -> pd.DataFrame:
    d = psm[
        psm["fiscal_year"].isin(years)
        & (psm["act_quantity"] >= MIN_QUANTITY)
        & psm["product_id"].isin(steady_products(dim_product))
    ]
    d = d.merge(
        price_list[["product_id", "fiscal_year", "list_price"]], on=["product_id", "fiscal_year"]
    )
    d["log_q"] = np.log(d["act_quantity"].astype(float))
    d["log_p"] = np.log(d["act_net_revenue"] / d["act_quantity"])
    d["log_l"] = np.log(d["list_price"])
    d["cell"] = d["product_id"].astype(str) + "_" + d["segment_id"].astype(str)
    d["unit_month"] = d["business_unit_id"].astype(str) + "_" + d["period_key"].astype(str)
    return d.reset_index(drop=True)


def demean(d: pd.DataFrame, cols: list[str], groups: list[str], iters: int = 200) -> pd.DataFrame:
    """Remove two sets of fixed effects by alternating projections (exact at convergence)."""
    x = d[cols].astype(float).copy()
    for _ in range(iters):
        before = x.to_numpy().copy()
        for g in groups:
            x = x - x.groupby(d[g]).transform("mean")
        if np.abs(x.to_numpy() - before).max() < 1e-12:
            break
    return x


def _fit(y, X, Z, cluster) -> tuple[np.ndarray, np.ndarray]:
    """Coefficients of y on X with instruments Z (Z = X gives least squares) and their
    cluster-robust standard errors."""
    zx_inv = np.linalg.inv(Z.T @ X)
    beta = zx_inv @ (Z.T @ y)
    resid = y - X @ beta
    scores = pd.DataFrame(Z * resid[:, None]).groupby(cluster).sum().to_numpy()
    n_cl = len(scores)
    cov = zx_inv @ (scores.T @ scores) @ zx_inv.T * n_cl / (n_cl - 1)
    return beta, np.sqrt(np.diag(cov))


def estimate(psm, price_list, dim_product, years) -> pd.DataFrame:
    """Elasticity per segment and method with a 95% interval, from one joint regression with a
    slope per segment and fixed effects common to all segments."""
    d = panel(psm, price_list, dim_product, years)
    segs = sorted(d["segment_id"].unique())
    cols = {}
    for s_ in segs:
        on = (d["segment_id"] == s_).to_numpy()
        cols[f"p{s_}"] = np.where(on, d["log_p"], 0.0)
        cols[f"z{s_}"] = np.where(on, d["log_l"], 0.0)
    wide = pd.concat(
        [d[["log_q", "cell", "unit_month"]], pd.DataFrame(cols, index=d.index)], axis=1
    )
    x = demean(wide, ["log_q", *cols], ["cell", "unit_month"])
    y = x["log_q"].to_numpy()
    X = x[[f"p{s_}" for s_ in segs]].to_numpy()
    Z = x[[f"z{s_}" for s_ in segs]].to_numpy()
    cluster = d["cell"].to_numpy()
    fits = {"ols": _fit(y, X, X, cluster), "iv": _fit(y, X, Z, cluster)}
    rows = []
    for i, s_ in enumerate(segs):
        on = (d["segment_id"] == s_).to_numpy()
        first_stage = float(Z[on, i] @ X[on, i]) / float(Z[on, i] @ Z[on, i])
        for method in METHODS:
            beta, se = fits[method][0][i], fits[method][1][i]
            rows.append(
                {
                    "segment_id": int(s_),
                    "method": method,
                    "elasticity": float(beta),
                    "std_error": float(se),
                    "ci_low": float(beta - 1.96 * se),
                    "ci_high": float(beta + 1.96 * se),
                    "n_rows": int(on.sum()),
                    "n_cells": int(d.loc[on, "cell"].nunique()),
                    "first_stage_slope": first_stage if method == "iv" else np.nan,
                    "train_years": ",".join(str(v) for v in years),
                }
            )
    return pd.DataFrame(rows)


def chosen(est: pd.DataFrame) -> pd.DataFrame:
    """The estimates the forecast and the scenarios use (the instrumented ones)."""
    return est[est["method"] == "iv"].set_index("segment_id")


def evaluate(est: pd.DataFrame, gt_elasticity: pd.DataFrame, psm, dim_product, years):
    """Each estimate against the volume-weighted mean of the hidden true elasticities of the cells
    it was estimated on (evaluation only)."""
    d = psm[psm["fiscal_year"].isin(years) & psm["product_id"].isin(steady_products(dim_product))]
    w = d.groupby(["product_id", "segment_id"])["act_quantity"].sum().rename("w").reset_index()
    w = w.merge(gt_elasticity, on=["product_id", "segment_id"])
    truth = w.groupby("segment_id")[["true_elasticity", "w"]].apply(
        lambda g: np.average(g["true_elasticity"], weights=g["w"])
    )
    out = est.merge(truth.rename("true_elasticity").reset_index(), on="segment_id")
    out["error"] = out["elasticity"] - out["true_elasticity"]
    out["truth_in_ci"] = (out["ci_low"] <= out["true_elasticity"]) & (
        out["true_elasticity"] <= out["ci_high"]
    )
    return out
