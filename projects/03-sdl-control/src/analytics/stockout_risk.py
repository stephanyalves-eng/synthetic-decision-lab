"""SDL Control stockout risk: P(stockout in the next 14 days) from the state known at each weekly origin.

For each SKU x DC at the Sunday snapshot D the model uses only information available at D:
on-hand, backorder, open purchase-order lines (placed on or before D and not yet received at D),
the trailing 28-day demand mean and standard deviation, and the supplier's as-of delay and fill
(lines received on or before D). Expected arrival of an open line is its promised date plus the
supplier's as-of mean delay; the quantity is scaled by the as-of fill. Demand over the horizon is
approximated as normal. The result is an `analytical_estimate`: a model score, not a validated
probability, checked against the simulated outcome (stockout days in the next two weeks).
"""

# ruff: noqa: E501  (long report strings and formulas)
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score

HORIZON_DAYS = 14
TRAILING_DAYS = 28
MIN_ORIGIN_WEEK = 4  # first origin with a full trailing window
DELAY_CLIP = (0.0, 21.0)
MIN_SUPPLIER_LINES = 5


def _daily_demand(sales: pd.DataFrame, sku_ids: np.ndarray, start: pd.Timestamp, n_days: int):
    idx = pd.Series(np.arange(len(sku_ids)), index=sku_ids)
    mat = np.zeros((len(sku_ids), n_days))
    day = (pd.to_datetime(sales["requested_date"]) - start).dt.days.to_numpy()
    ok = (day >= 0) & (day < n_days)
    np.add.at(
        mat,
        (idx.reindex(sales["sku_id"]).to_numpy()[ok], day[ok]),
        sales["ordered_qty"].to_numpy()[ok],
    )
    return mat


def _asof_supplier(po: pd.DataFrame, d: pd.Timestamp, n_sup: int):
    """Mean delay (days) and fill per supplier from lines received on or before d."""
    rec = po[
        po["received_date"].notna() & (po["received_date"] <= d) & (po["received_date"].notna())
    ]
    delay = (rec["received_date"] - rec["promised_date"]).dt.days
    g = pd.DataFrame(
        {
            "s": rec["supplier_id"].to_numpy(),
            "delay": delay.to_numpy(float),
            "ordered": rec["ordered_qty"].to_numpy(float),
            "recv": rec["received_qty"].to_numpy(float),
        }
    ).groupby("s")
    agg = g.agg(
        delay=("delay", "mean"),
        n=("delay", "size"),
        ordered=("ordered", "sum"),
        recv=("recv", "sum"),
    )
    all_delay = float(delay.mean()) if len(delay) else 0.0
    all_fill = (
        float(rec["received_qty"].sum() / max(rec["ordered_qty"].sum(), 1.0)) if len(rec) else 1.0
    )
    d_s = np.full(n_sup, all_delay)
    f_s = np.full(n_sup, all_fill)
    enough = agg["n"] >= MIN_SUPPLIER_LINES
    d_s[agg.index[enough].to_numpy()] = agg.loc[enough, "delay"].to_numpy()
    f_s[agg.index[enough].to_numpy()] = (
        (agg.loc[enough, "recv"] / agg.loc[enough, "ordered"]).clip(0, 1).to_numpy()
    )
    return np.clip(d_s, *DELAY_CLIP), f_s


def stockout_risk(
    curated: dict[str, pd.DataFrame], horizon_days: int = HORIZON_DAYS
) -> pd.DataFrame:
    """Risk table, one row per live SKU x DC x weekly origin (week_no >= MIN_ORIGIN_WEEK)."""
    w = curated["sku_dc_week"]
    po = curated["po_line_fact"]
    sales = curated["sales_line_fact"]
    sku_ids = np.sort(w["sku_id"].unique())
    pos = pd.Series(np.arange(len(sku_ids)), index=sku_ids)
    n_sup = int(max(po["supplier_id"].max(), w["supplier_id"].max())) + 1
    weeks = w.drop_duplicates("week_key").sort_values("snapshot_date")
    start = pd.Timestamp(weeks["snapshot_date"].min()) - pd.Timedelta(days=6)
    n_days = int((pd.Timestamp(weeks["snapshot_date"].max()) - start).days) + 1
    daily = _daily_demand(sales, sku_ids, start, n_days)
    po = po.assign(
        po_date=pd.to_datetime(po["po_date"]),
        promised_date=pd.to_datetime(po["promised_date"]),
        received_date=pd.to_datetime(po["received_date"]),
    )
    po_sku = pos.reindex(po["sku_id"]).to_numpy()
    out = []
    for _, wk in weeks.iterrows():
        if wk["week_no"] < MIN_ORIGIN_WEEK:
            continue
        d = pd.Timestamp(wk["snapshot_date"])
        last = int((d - start).days)
        hist = daily[:, last - TRAILING_DAYS + 1 : last + 1]
        mu, sd = hist.mean(axis=1), hist.std(axis=1, ddof=1)
        d_s, f_s = _asof_supplier(po, d, n_sup)
        open_ = (po["po_date"] <= d) & ~(po["received_date"] <= d)
        o = po[open_]
        arrive = o["promised_date"] + pd.to_timedelta(
            np.rint(d_s[o["supplier_id"].to_numpy()]).astype(int), unit="D"
        )
        arrive = np.maximum(arrive, d + pd.Timedelta(days=1))
        inside = (arrive <= d + pd.Timedelta(days=horizon_days)).to_numpy()
        qty = o["ordered_qty"].to_numpy(float) * f_s[o["supplier_id"].to_numpy()]
        inbound = np.bincount(
            po_sku[open_.to_numpy()][inside], weights=qty[inside], minlength=len(sku_ids)
        )
        rows = w[w["snapshot_date"] == wk["snapshot_date"]]
        i = pos.reindex(rows["sku_id"]).to_numpy()
        avail = (
            rows["on_hand_qty"].to_numpy(float) + inbound[i] - rows["backorder_qty"].to_numpy(float)
        )
        mean_h, sd_h = horizon_days * mu[i], np.sqrt(horizon_days) * sd[i]
        z = np.where(
            sd_h > 0,
            (avail - mean_h) / np.where(sd_h > 0, sd_h, 1.0),
            np.where(avail >= mean_h, 9.0, -9.0),
        )
        risk = 1.0 - norm.cdf(z)
        out.append(
            pd.DataFrame(
                {
                    "sku_id": rows["sku_id"].to_numpy(),
                    "warehouse_id": rows["warehouse_id"].to_numpy(),
                    "supplier_id": rows["supplier_id"].to_numpy(),
                    "category": rows["category"].to_numpy(),
                    "week_key": rows["week_key"].to_numpy(),
                    "week_no": rows["week_no"].to_numpy(),
                    "origin_date": d,
                    "year_month": rows["year_month"].to_numpy(),
                    "is_live": rows["is_live"].to_numpy(),
                    "days_of_supply": np.where(
                        mu[i] > 0,
                        rows["on_hand_qty"].to_numpy(float) / np.where(mu[i] > 0, mu[i], 1.0),
                        np.inf,
                    ),
                    "risk": risk,
                }
            )
        )
    res = pd.concat(out, ignore_index=True)
    return res[res["is_live"]].drop(columns="is_live").reset_index(drop=True)


def attach_outcome(risk: pd.DataFrame, curated: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Add the realised outcome: any stockout day in the two weeks after the origin (evaluation only)."""
    w = curated["sku_dc_week"][["sku_id", "week_no", "stockout_days"]]
    nxt = w.assign(week_no=w["week_no"] - 1).rename(columns={"stockout_days": "so1"})
    nxt2 = w.assign(week_no=w["week_no"] - 2).rename(columns={"stockout_days": "so2"})
    m = risk.merge(nxt, on=["sku_id", "week_no"], how="left").merge(
        nxt2, on=["sku_id", "week_no"], how="left"
    )
    m["has_outcome"] = m["so1"].notna() & m["so2"].notna()
    m["stockout_next_14d"] = ((m["so1"].fillna(0) + m["so2"].fillna(0)) > 0).astype(int)
    return m.drop(columns=["so1", "so2"])


def evaluate_risk(scored: pd.DataFrame, bins: int = 10) -> dict:
    """AUC and Brier of the model against the baseline (low days of supply), plus a decile calibration."""
    s = scored[scored["has_outcome"]]
    y = s["stockout_next_14d"].to_numpy()
    base = -np.minimum(s["days_of_supply"].to_numpy(), 1e6)
    res = {
        "n": int(len(s)),
        "event_rate": float(y.mean()),
        "auc_model": float(roc_auc_score(y, s["risk"])),
        "auc_baseline_dos": float(roc_auc_score(y, base)),
        "brier_model": float(brier_score_loss(y, s["risk"])),
        "brier_constant": float(brier_score_loss(y, np.full(len(y), y.mean()))),
    }
    q = pd.qcut(s["risk"].rank(method="first"), bins, labels=False)
    cal = s.groupby(q).agg(
        mean_risk=("risk", "mean"), observed=("stockout_next_14d", "mean"), n=("risk", "size")
    )
    res["calibration"] = cal.reset_index(names="decile")
    return res


def _design(df: pd.DataFrame) -> np.ndarray:
    r = df["risk"].clip(1e-4, 1 - 1e-4)
    dos = np.minimum(df["days_of_supply"].to_numpy(), 400.0)
    return np.column_stack([np.log(r / (1 - r)), np.log1p(dos)])


def calibrate(scored: pd.DataFrame, test_weeks: int = 12) -> pd.DataFrame:
    """Logistic recalibration of the structural risk, fitted on origins whose outcome ends before the
    test period (chronological); `risk_cal` is defined for every row, `in_test` marks the test origins."""
    last = int(scored["week_no"].max())
    test_start = last - test_weeks + 1
    train = scored[scored["has_outcome"] & (scored["week_no"] + 2 < test_start)]
    lr = LogisticRegression(C=1.0, max_iter=500).fit(_design(train), train["stockout_next_14d"])
    out = scored.copy()
    out["risk_cal"] = lr.predict_proba(_design(out))[:, 1]
    out["in_test"] = out["week_no"] >= test_start
    out.attrs["test_start"] = test_start
    return out
