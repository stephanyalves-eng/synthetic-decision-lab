"""Demand forecasting for SDL Inventory (weekly, per position).

Methods: naive (last week), 13-week moving average, simple exponential smoothing (SES, fixed and
fitted alpha) and Croston's method with the Syntetos-Boylan correction (SBA). The method used for
planning follows the Syntetos-Boylan classification of each position's own demand pattern (ADI and
CV^2 of the non-zero sizes): SBA for intermittent and lumpy demand, fitted SES otherwise.

Forecasts are rolling one-step-ahead: the forecast for week t uses only weeks before t. Evaluation
is chronological: parameters and classes come from the train weeks only, the holdout weeks are
scored (docs/model_card.md). Ground truth is never read here.
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd

NAN = float("nan")
CLASSES = ("smooth", "erratic", "intermittent", "lumpy")


def demand_matrix(demand: pd.DataFrame, position_ids, weeks) -> np.ndarray:
    """Weeks x positions matrix of units demanded; NaN where the position is not active."""
    wk = pd.Index(weeks)
    pi = pd.Index(position_ids)
    out = np.full((len(wk), len(pi)), NAN)
    out[wk.get_indexer(demand["week_start"]), pi.get_indexer(demand["position_id"])] = demand[
        "units_demanded"
    ].to_numpy(dtype=float)
    return out


def classify(D: np.ndarray, end: int, adi_cut: float = 1.32, cv2_cut: float = 0.49) -> pd.DataFrame:
    """Syntetos-Boylan class from weeks [0, end): ADI = active weeks / non-zero weeks."""
    X = D[:end]
    act = ~np.isnan(X)
    nz = act & (X > 0)
    n_act, n_nz = act.sum(0), nz.sum(0)
    adi = np.where(n_nz > 0, n_act / np.maximum(n_nz, 1), np.inf)
    vals = np.where(nz, X, NAN)
    with warnings.catch_warnings(), np.errstate(invalid="ignore", divide="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        mean = np.nanmean(vals, axis=0)
        sd = np.nanstd(vals, axis=0)
    cv2 = np.where(n_nz > 1, (sd / mean) ** 2, 0.0)
    cv2 = np.nan_to_num(cv2, nan=0.0)
    lumpy = (adi >= adi_cut) & (cv2 >= cv2_cut)
    inter = (adi >= adi_cut) & (cv2 < cv2_cut)
    erratic = (adi < adi_cut) & (cv2 >= cv2_cut)
    cls = np.select([lumpy, inter, erratic], ["lumpy", "intermittent", "erratic"], "smooth")
    return pd.DataFrame({"adi": adi, "cv2": cv2, "demand_class": cls})


def rolling_forecast(D: np.ndarray, kind: str, alpha: float | np.ndarray = 0.2, ma_weeks: int = 13):
    """(F, nxt): F[t] = forecast of week t from weeks before t (NaN where undefined or inactive);
    nxt = the forecast for the week after the last."""
    W, P = D.shape
    act = ~np.isnan(D)
    F = np.full((W, P), NAN)
    a = np.broadcast_to(np.asarray(alpha, dtype=float), (P,)).copy()
    if kind == "naive":
        prev = np.full(P, NAN)
        for t in range(W):
            F[t] = np.where(act[t], prev, NAN)
            prev = np.where(act[t], D[t], prev)
        return F, prev
    if kind == "ma":
        df = pd.DataFrame(D)
        mean = df.rolling(ma_weeks, min_periods=1).mean().to_numpy()
        F[1:] = np.where(act[1:], mean[:-1], NAN)
        last = mean[-1]
        return F, last
    if kind == "ses":
        level = np.full(P, NAN)
        for t in range(W):
            F[t] = np.where(act[t], level, NAN)
            new = np.isnan(level) & act[t]
            upd = ~np.isnan(level) & act[t]
            level = np.where(new, D[t], np.where(upd, level + a * (D[t] - level), level))
        return F, level
    if kind == "sba":
        z = np.full(P, NAN)  # mean non-zero size
        p = np.full(P, NAN)  # mean interval between non-zero demands
        q = np.ones(P)
        started = np.zeros(P, dtype=bool)
        for t in range(W):
            fc = np.where(started, (1 - a / 2) * z / p, 0.0)
            F[t] = np.where(act[t], fc, NAN)
            hit = act[t] & (D[t] > 0)
            first = hit & ~started
            again = hit & started
            z = np.where(first, D[t], np.where(again, z + a * (D[t] - z), z))
            p = np.where(first, q, np.where(again, p + a * (q - p), p))
            q = np.where(hit, 1.0, np.where(act[t], q + 1, q))
            started |= hit
        nxt = np.where(started, (1 - a / 2) * z / p, 0.0)
        return F, nxt
    raise ValueError(kind)


def fit_alpha(D: np.ndarray, end: int, grid) -> np.ndarray:
    """Per-position SES alpha minimising the squared one-step error over weeks [0, end)."""
    best_err = np.full(D.shape[1], np.inf)
    best = np.full(D.shape[1], grid[0], dtype=float)
    for a in grid:
        F, _ = rolling_forecast(D[:end], "ses", a)
        err = np.nansum((D[:end] - F) ** 2, axis=0)
        better = err < best_err
        best_err = np.where(better, err, best_err)
        best = np.where(better, a, best)
    return best


def planning_forecast(D: np.ndarray, end: int, cfg) -> dict:
    """Forecast per position from weeks [0, end): class, method, alpha, the rolling forecast over
    [0, end) and the forecast for the next week."""
    fc = cfg.raw["forecast"]
    cls = classify(D[:end], end, fc["adi_cutoff"], fc["cv2_cutoff"])
    alpha = fit_alpha(D, end, fc["alpha_grid"])
    F_ses, n_ses = rolling_forecast(D[:end], "ses", alpha)
    F_sba, n_sba = rolling_forecast(D[:end], "sba", fc["croston_alpha"])
    use_sba = cls["demand_class"].isin(["intermittent", "lumpy"]).to_numpy()
    F = np.where(use_sba[None, :], F_sba, F_ses)
    nxt = np.where(use_sba, n_sba, n_ses)
    cls["method"] = np.where(use_sba, "sba", "ses")
    cls["alpha"] = np.where(use_sba, fc["croston_alpha"], alpha)
    return {"class": cls, "F": F, "next": nxt}


def error_sd(D: np.ndarray, F: np.ndarray, weeks: int, min_obs: int = 8) -> np.ndarray:
    """RMSE of the one-step errors over the last `weeks` active weeks (NaN where fewer than min_obs)."""
    e = D[-weeks:] - F[-weeks:]
    n = np.sum(~np.isnan(e), axis=0)
    with warnings.catch_warnings(), np.errstate(invalid="ignore"):
        warnings.simplefilter("ignore", RuntimeWarning)
        rmse = np.sqrt(np.nanmean(e**2, axis=0))
    return np.where(n >= min_obs, rmse, NAN)


# ---------------------------------------------------------------- evaluation (chronological)
def _scores(D, F, test: slice, mask):
    a, f = D[test], F[test]
    ok = ~np.isnan(a) & ~np.isnan(f) & mask[None, :]
    act = np.where(ok, a, 0.0)
    err = np.where(ok, f - a, 0.0)
    tot = act.sum()
    return (
        np.abs(err).sum() / tot if tot > 0 else NAN,
        err.sum() / tot if tot > 0 else NAN,
        int(ok.sum()),
    )


def evaluate(D: np.ndarray, cfg) -> pd.DataFrame:
    """Holdout accuracy by method and demand class. Classes, alphas and levels use only the train
    weeks; the holdout weeks are scored with forecasts made one week at a time."""
    fc = cfg.raw["forecast"]
    train, W = int(fc["train_weeks"]), D.shape[0]
    cls = classify(D, train, fc["adi_cutoff"], fc["cv2_cutoff"])
    alpha = fit_alpha(D, train, fc["alpha_grid"])
    methods = {
        "Naive (last week)": rolling_forecast(D, "naive")[0],
        "Moving average (13 weeks)": rolling_forecast(D, "ma")[0],
        "SES, alpha 0.2": rolling_forecast(D, "ses", 0.2)[0],
        "SES, alpha fitted on train": rolling_forecast(D, "ses", alpha)[0],
        "Croston SBA": rolling_forecast(D, "sba", fc["croston_alpha"])[0],
    }
    use_sba = cls["demand_class"].isin(["intermittent", "lumpy"]).to_numpy()
    methods["Planning rule (SBA if intermittent or lumpy, else SES)"] = np.where(
        use_sba[None, :], methods["Croston SBA"], methods["SES, alpha fitted on train"]
    )
    test = slice(train, W)
    rows = []
    for name, F in methods.items():
        for seg in ("all", *CLASSES):
            mask = (
                np.ones(D.shape[1], dtype=bool)
                if seg == "all"
                else (cls["demand_class"] == seg).to_numpy()
            )
            wape, bias, n = _scores(D, F, test, mask)
            rows.append(
                {
                    "method": name,
                    "demand_class": seg,
                    "positions": int(mask.sum()),
                    "position_weeks": n,
                    "wape": wape,
                    "bias": bias,
                }
            )
    return pd.DataFrame(rows)
