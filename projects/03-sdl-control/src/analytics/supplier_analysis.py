"""SDL Control supplier analytics: delivery segmentation, late-delivery risk and exception detection.

Every method has a baseline and is scored against the generator's hidden truth (`data/ground_truth`),
which never enters a feature or a rule. Rules and thresholds below are assumed business thresholds
written down before the evaluation; the weakness is stated in docs/model_card.md: the author of the
rules also wrote the generator, so agreement with the truth is not evidence about real suppliers.
All outputs are `data_origin = analytical_estimate`.
"""

# ruff: noqa: E501  (long report strings and formulas)
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from sdl.evaluation import assert_chronological_order, assert_no_label_leakage

SEGMENTS = ("reliable", "erratic", "chronically_late", "short_shipper")
# Assumed business thresholds (not tuned on the ground truth).
MIN_LINES = 20  # fewer closed lines: segment "insufficient_data"
SHORT_SHIPPER_IN_FULL = 0.85  # in-full rate below this
LATE_CHRONIC = 0.40  # share of lines not on time
LATE_ERRATIC = 0.20
BASELINE_ON_TIME = 0.80  # baseline: on-time rate below this = problem supplier
FEATURE_COLUMNS = [
    "late_rate_all",
    "late_rate_60d",
    "mean_gap_all",
    "in_full_all",
    "log_n_all",
    "promised_lead_days",
    "log_qty",
    "mode_ocean",
    "mode_air",
]
FORBIDDEN_LABELS = ["profile", "p_delay", "mean_delay_days", "transit_sigma", "short_prob"]


# ------------------------------------------------------------------------------ segmentation
def supplier_features(curated: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Observed delivery behaviour per supplier over the whole window (no ground truth)."""
    po = curated["po_line_fact"]
    po = po[po["in_scope"]]
    g = po.groupby("supplier_id")
    feat = pd.DataFrame(
        {
            "n_lines": g.size(),
            "on_time_rate": g["is_on_time"].mean(),
            "late_rate": 1.0 - g["is_on_time"].mean(),
            "in_full_rate": g["is_in_full"].mean(),
        }
    )
    rec = po[po["is_received"]].groupby("supplier_id")
    feat["mean_gap_days"] = rec["lead_gap_days"].mean()
    feat["std_gap_days"] = rec["lead_gap_days"].std()
    feat["lead_time_cv"] = rec["lead_time_days"].std() / rec["lead_time_days"].mean()
    return feat.reset_index()


def segment_suppliers(feat: pd.DataFrame) -> pd.DataFrame:
    """Rule-based segmentation, applied in priority order. Observed features only."""
    out = feat.copy()
    seg = np.full(len(out), "reliable", dtype=object)
    seg[(out["late_rate"] >= LATE_ERRATIC).to_numpy()] = "erratic"
    seg[(out["late_rate"] >= LATE_CHRONIC).to_numpy()] = "chronically_late"
    seg[(out["in_full_rate"] < SHORT_SHIPPER_IN_FULL).to_numpy()] = "short_shipper"
    seg[(out["n_lines"] < MIN_LINES).to_numpy()] = "insufficient_data"
    out["segment"] = seg
    out["baseline_problem"] = out["on_time_rate"] < BASELINE_ON_TIME
    return out


def evaluate_segmentation(seg: pd.DataFrame, gt: pd.DataFrame) -> dict:
    """Four-class agreement with the hidden profile, and problem-supplier detection against the
    single-metric baseline (on-time rate below 80%)."""
    m = seg.merge(gt[["supplier_id", "profile"]], on="supplier_id")
    m = m[m["segment"] != "insufficient_data"]
    conf = pd.crosstab(m["profile"], m["segment"]).reindex(
        index=list(SEGMENTS), columns=list(SEGMENTS), fill_value=0
    )
    truth = m["profile"] != "reliable"
    cand = m["segment"] != "reliable"
    base = m["baseline_problem"]

    def pr(pred):
        tp = int((pred & truth).sum())
        return {
            "precision": tp / pred.sum() if pred.sum() else float("nan"),
            "recall": tp / truth.sum() if truth.sum() else float("nan"),
        }

    return {
        "n": len(m),
        "accuracy": float((m["profile"] == m["segment"]).mean()) if len(m) else float("nan"),
        "confusion": conf,
        "candidate": pr(cand),
        "baseline": pr(base),
    }


# ------------------------------------------------------------------------------ as-of features
def asof_supplier_features(events: pd.DataFrame, queries: pd.DataFrame, window_days: int = 60):
    """Supplier history known at each query date, from events received strictly before it.

    events: supplier_id, received_date, late (bool), gap (days), in_full (bool).
    queries: supplier_id, as_of (date). Returns one row per query with the as-of statistics.
    """
    n = len(queries)
    out = {
        k: np.full(n, np.nan)
        for k in ("n_all", "late_rate_all", "mean_gap_all", "in_full_all", "n_60d", "late_rate_60d")
    }
    ev_by = {k: v for k, v in events.sort_values("received_date").groupby("supplier_id")}
    q_sup = queries["supplier_id"].to_numpy()
    q_day = queries["as_of"].to_numpy().astype("datetime64[D]").astype(np.int64)
    for sup in np.unique(q_sup):
        idx = np.nonzero(q_sup == sup)[0]
        ev = ev_by.get(sup)
        if ev is None:
            out["n_all"][idx] = 0
            out["n_60d"][idx] = 0
            continue
        ed = ev["received_date"].to_numpy().astype("datetime64[D]").astype(np.int64)
        late = np.concatenate([[0], np.cumsum(ev["late"].to_numpy(dtype=float))])
        gap = np.concatenate([[0], np.cumsum(ev["gap"].to_numpy(dtype=float))])
        full = np.concatenate([[0], np.cumsum(ev["in_full"].to_numpy(dtype=float))])
        hi = np.searchsorted(ed, q_day[idx], side="left")
        lo = np.searchsorted(ed, q_day[idx] - window_days, side="left")
        cnt, cnt60 = hi, hi - lo
        with np.errstate(invalid="ignore", divide="ignore"):
            out["n_all"][idx] = cnt
            out["late_rate_all"][idx] = np.where(cnt > 0, late[hi] / cnt, np.nan)
            out["mean_gap_all"][idx] = np.where(cnt > 0, gap[hi] / cnt, np.nan)
            out["in_full_all"][idx] = np.where(cnt > 0, full[hi] / cnt, np.nan)
            out["n_60d"][idx] = cnt60
            out["late_rate_60d"][idx] = np.where(cnt60 > 0, (late[hi] - late[lo]) / cnt60, np.nan)
    return pd.DataFrame(out, index=queries.index)


def late_risk_dataset(curated: dict[str, pd.DataFrame], tables: dict[str, pd.DataFrame]):
    """PO lines in scope with their as-of features (known at the order date) and the late label."""
    pf = curated["po_line_fact"]
    ev = pf[pf["is_received"]].assign(
        late=lambda x: ~x["is_on_time"],
        gap=lambda x: x["lead_gap_days"],
        in_full=lambda x: x["is_in_full"],
    )[["supplier_id", "received_date", "late", "gap", "in_full"]]
    lines = pf[pf["in_scope"]].copy()
    asof = asof_supplier_features(
        ev, lines.rename(columns={"po_date": "as_of"})[["supplier_id", "as_of"]]
    )
    lines = lines.join(asof)
    mode = tables["dim_supplier"].set_index("supplier_id")["shipping_mode"]
    lines["mode_ocean"] = (lines["supplier_id"].map(mode) == "ocean").astype(float)
    lines["mode_air"] = (lines["supplier_id"].map(mode) == "air").astype(float)
    lines["log_n_all"] = np.log1p(lines["n_all"])
    lines["log_qty"] = np.log1p(lines["ordered_qty"])
    lines["late"] = ~lines["is_on_time"]
    return lines


def fit_evaluate_late_risk(lines: pd.DataFrame, test_weeks: int = 12) -> dict:
    """Chronological split on the promised date: the last `test_weeks` weeks are the test period.

    Training uses only lines promised before the cut-off (their outcome is known by then).
    """
    assert_no_label_leakage(FEATURE_COLUMNS, FORBIDDEN_LABELS + ["late", "is_on_time", "is_otif"])
    cutoff = lines["promised_date"].max() - pd.Timedelta(weeks=test_weeks) + pd.Timedelta(days=1)
    train = lines[lines["promised_date"] < cutoff]
    test = lines[lines["promised_date"] >= cutoff]
    assert_chronological_order(train, test, "promised_date")
    prior = float(train["late"].mean())

    def feats(df):
        x = df[FEATURE_COLUMNS].copy()
        x["late_rate_all"] = x["late_rate_all"].fillna(prior)
        x["late_rate_60d"] = x["late_rate_60d"].fillna(x["late_rate_all"])
        x["mean_gap_all"] = x["mean_gap_all"].fillna(0.0)
        x["in_full_all"] = x["in_full_all"].fillna(1.0)
        return x

    res = {"cutoff": cutoff, "n_train": len(train), "n_test": len(test), "prior": prior}
    if train["late"].nunique() < 2 or test["late"].nunique() < 2:
        return {**res, "models": {}, "predictions": test.assign(p_model=np.nan, p_baseline=np.nan)}
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    model.fit(feats(train), train["late"])
    pred = test.copy()
    pred["p_model"] = model.predict_proba(feats(test))[:, 1]
    pred["p_baseline"] = feats(test)["late_rate_all"]  # supplier's own history, else the prior
    pred["p_prior"] = prior
    y = pred["late"].to_numpy()
    res["models"] = {
        "logistic (candidate)": _scores(y, pred["p_model"]),
        "supplier history (baseline)": _scores(y, pred["p_baseline"]),
        "global prior (baseline)": _scores(y, pred["p_prior"]),
    }
    res["predictions"] = pred
    return res


def _scores(y, p) -> dict:
    p = np.asarray(p, float)
    return {
        "auc": float(roc_auc_score(y, p)) if len(np.unique(p)) > 1 else 0.5,
        "brier": float(brier_score_loss(y, p)),
    }


def calibration_table(pred: pd.DataFrame, col: str = "p_model", bins: int = 10) -> pd.DataFrame:
    q = pd.qcut(pred[col], bins, duplicates="drop")
    return (
        pred.groupby(q, observed=True)
        .agg(n=("late", "size"), predicted=(col, "mean"), observed=("late", "mean"))
        .reset_index(drop=True)
    )


# ------------------------------------------------------------------------------ exceptions
SUPPLIER_DELAY_MIN = 5.0  # days of departure delay (weekly mean) to flag a supplier-week
SUPPLIER_MIN_SHIPMENTS = 3
LANE_EXTRA_DAYS = 2.0  # extra transit delay over the warehouse's usual level
SPIKE_RATIO = 1.4  # weekly category demand over its trailing 8-week mean
TOLERANCE_DAYS = 7  # a flag within this many days after a window still counts as detecting it


def detect_exceptions(
    curated: dict[str, pd.DataFrame], tables: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """Weekly exception flags from observed data: supplier outage, lane congestion, demand spike."""
    sh = curated["shipment_fact"]
    dep = sh[sh["departure_date"].notna()].copy()
    dep["week"] = dep["departure_date"].dt.to_period("W-SUN").dt.start_time
    rows = []
    # supplier outage: weekly departure delay far above the supplier's own recent level
    sw = (
        dep.groupby(["supplier_id", "week"])["supplier_delay_days"]
        .agg(["mean", "size"])
        .reset_index()
        .sort_values(["supplier_id", "week"])
    )
    prev = sw.groupby("supplier_id")["mean"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=2).mean()
    )
    sw["score"] = sw["mean"] - prev.fillna(sw["mean"].median())
    sw["flagged"] = (
        (sw["mean"] >= SUPPLIER_DELAY_MIN)
        & (sw["size"] >= SUPPLIER_MIN_SHIPMENTS)
        & (sw["score"] >= SUPPLIER_DELAY_MIN)
    )
    sw["baseline_flag"] = (sw["mean"] >= SUPPLIER_DELAY_MIN) & (
        sw["size"] >= SUPPLIER_MIN_SHIPMENTS
    )
    rows.append(
        sw.assign(kind="supplier_outage", entity=sw["supplier_id"]).rename(
            columns={"mean": "value"}
        )
    )
    # lane congestion: weekly transit delay of a warehouse over its usual level
    arr = dep[dep["is_arrived"]]
    lw = (
        arr.groupby(["warehouse_id", "week"])["transit_delay_days"]
        .agg(["mean", "size"])
        .reset_index()
        .sort_values(["warehouse_id", "week"])
    )
    usual = lw.groupby("warehouse_id")["mean"].transform("median")
    lw["score"] = lw["mean"] - usual
    lw["flagged"] = lw["score"] >= LANE_EXTRA_DAYS
    lw["baseline_flag"] = lw["mean"] >= 3.0
    rows.append(
        lw.assign(kind="lane_congestion", entity=lw["warehouse_id"]).rename(
            columns={"mean": "value"}
        )
    )
    # demand spike: weekly category demand over its trailing mean
    sf = curated["sku_dc_week"]
    cw = sf.groupby(["category", "week_key"], as_index=False).agg(
        value=("ordered_qty", "sum"), snapshot_date=("snapshot_date", "first")
    )
    cw = cw.sort_values(["category", "week_key"])
    trail = cw.groupby("category")["value"].transform(
        lambda s: s.shift(1).rolling(8, min_periods=4).mean()
    )
    cw["score"] = cw["value"] / trail
    cw["week"] = cw["snapshot_date"] - pd.Timedelta(days=6)
    cw["flagged"] = cw["score"] >= SPIKE_RATIO
    cw["baseline_flag"] = cw["score"] >= 2.0
    cw["size"] = 1
    rows.append(cw.assign(kind="demand_spike", entity=cw["category"]))
    cols = ["kind", "entity", "week", "value", "score", "size", "flagged", "baseline_flag"]
    out = pd.concat([r[cols] for r in rows], ignore_index=True)
    out["entity"] = out["entity"].astype(str)
    return out


def evaluate_exceptions(flags: pd.DataFrame, gt: pd.DataFrame) -> pd.DataFrame:
    """Per kind: windows detected (recall) and flagged weeks that hit a window (precision)."""
    out = []
    for kind in ("supplier_outage", "lane_congestion", "demand_spike"):
        truth = gt[gt["kind"] == kind]
        key = {
            "supplier_outage": "supplier_id",
            "lane_congestion": "warehouse_id",
            "demand_spike": "category",
        }[kind]
        f = flags[flags["kind"] == kind]
        for name, col in (
            ("rule (candidate)", "flagged"),
            ("simple threshold (baseline)", "baseline_flag"),
        ):
            fl = f[f[col].fillna(False)]
            hit = np.zeros(len(fl), dtype=bool)
            found = 0
            for t in truth.itertuples():
                raw_ent = getattr(t, key)
                ent = str(int(raw_ent)) if key != "category" else str(raw_ent)
                lo, hi = t.start_date, t.end_date + pd.Timedelta(days=TOLERANCE_DAYS)
                in_win = (
                    (fl["entity"] == ent)
                    & (fl["week"] + pd.Timedelta(days=6) >= lo)
                    & (fl["week"] <= hi)
                )
                hit |= in_win.to_numpy()
                found += int(in_win.any())
            out.append(
                {
                    "kind": kind,
                    "method": name,
                    "windows": len(truth),
                    "detected": found,
                    "flagged_weeks": len(fl),
                    "flagged_in_window": int(hit.sum()),
                    "precision": float(hit.mean()) if len(fl) else float("nan"),
                }
            )
    return pd.DataFrame(out)
