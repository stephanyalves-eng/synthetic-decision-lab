"""SDL Control demand analytics: variability classes and chronological demand forecasting.

Forecasts are made at an origin week for the next 1 to `horizon_weeks` weeks using only weeks up to
the origin. The last `test_weeks` weeks are the test period; the smoothing constant is tuned on the
weeks just before it (validation) and the model is selected on validation, never on the test.
With only 52 weeks of history there is no full yearly cycle, so a seasonal-naive baseline is not
defined and is not used (stated in docs/model_card.md). Outputs are `analytical_estimate`.
"""

# ruff: noqa: E501  (long report strings and formulas)
from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.evaluation import bias, wape

ALPHAS = (0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9)
MODELS = ("naive", "moving_average_4", "exponential_smoothing")
X_MAX, Y_MAX = 0.5, 1.0  # coefficient of variation limits of the XYZ classes


# ------------------------------------------------------------------------------ variability
def sku_variability(curated: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Weekly demand variability per SKU over its live weeks, and the XYZ class."""
    w = curated["sku_dc_week"]
    w = w[w["is_live"]]
    g = w.groupby("sku_id")["ordered_qty"]
    out = pd.DataFrame({"weeks": g.size(), "mean_weekly": g.mean(), "std_weekly": g.std()})
    out["cv"] = out["std_weekly"] / out["mean_weekly"].where(out["mean_weekly"] > 0)
    out["xyz"] = np.where(out["cv"] <= X_MAX, "X", np.where(out["cv"] <= Y_MAX, "Y", "Z"))
    attrs = w.groupby("sku_id")[["abc_class", "category", "warehouse_id", "supplier_id"]].first()
    return out.join(attrs).reset_index()


def abc_xyz_table(var: pd.DataFrame) -> pd.DataFrame:
    """SKU count and share of demand volume for each ABC x XYZ cell."""
    vol = var["mean_weekly"] * var["weeks"]
    t = (
        var.assign(volume=vol)
        .groupby(["abc_class", "xyz"])
        .agg(skus=("sku_id", "size"), volume=("volume", "sum"))
    )
    t["volume_share"] = t["volume"] / t["volume"].sum()
    return t.reset_index()


# ------------------------------------------------------------------------------ forecasting
def weekly_matrix(curated: dict[str, pd.DataFrame]):
    """Demand matrix Y (SKUs x weeks), live mask and the SKU and week index."""
    w = curated["sku_dc_week"]
    y = w.pivot(index="sku_id", columns="week_key", values="ordered_qty").sort_index()
    live = (
        w.pivot(index="sku_id", columns="week_key", values="is_live").reindex(y.index).fillna(False)
    )
    return (
        y.to_numpy(dtype=float),
        live.to_numpy(dtype=bool),
        y.index.to_numpy(),
        y.columns.to_numpy(),
    )


def _levels(y: np.ndarray, live: np.ndarray, alpha: float) -> np.ndarray:
    """Exponential smoothing level after each week (level[:, t] uses weeks up to t only)."""
    n, wk = y.shape
    lvl = np.zeros((n, wk))
    cur = np.zeros(n)
    started = np.zeros(n, dtype=bool)
    for t in range(wk):
        first = live[:, t] & ~started
        cur = np.where(
            first, y[:, t], np.where(live[:, t], alpha * y[:, t] + (1 - alpha) * cur, cur)
        )
        started |= live[:, t]
        lvl[:, t] = cur
    return lvl


def _ma(y: np.ndarray, live: np.ndarray, k: int = 4) -> np.ndarray:
    """Mean of the last k live weeks up to and including each week."""
    n, wk = y.shape
    out = np.zeros((n, wk))
    for t in range(wk):
        lo = max(0, t - k + 1)
        m = live[:, lo : t + 1]
        cnt = m.sum(axis=1)
        out[:, t] = np.where(cnt > 0, (y[:, lo : t + 1] * m).sum(axis=1) / np.maximum(cnt, 1), 0.0)
    return out


def forecast_all(y: np.ndarray, live: np.ndarray, abc: np.ndarray, test_weeks: int, horizon: int):
    """Forecasts of every model for origins from the last training week to the second to last week.

    Returns (levels, tuning): `levels[model]` is the matrix whose column `o` is the forecast made at
    origin `o` for every horizon (the forecast is flat), and `tuning` holds the validation results.
    The tuning and the model choice use targets before the test period only.
    """
    wk = y.shape[1]
    test_start = wk - test_weeks
    levels = {
        "naive": np.where(live, y, 0.0),
        "moving_average_4": _ma(y, live),
    }
    # tune the smoothing constant per ABC class on validation targets (the test_weeks before the test)
    val_targets = range(max(2, test_start - test_weeks), test_start)
    grid = {a: _levels(y, live, a) for a in ALPHAS}
    best_alpha = {}
    for cls in np.unique(abc):
        m = abc == cls
        errs = {}
        for a, lv in grid.items():
            act, fc = [], []
            for t in val_targets:
                ok = m & live[:, t] & live[:, t - 1]
                act.append(y[ok, t])
                fc.append(lv[ok, t - 1])
            errs[a] = wape(np.concatenate(act), np.concatenate(fc))
        best_alpha[cls] = min(errs, key=lambda a: errs[a] if not np.isnan(errs[a]) else 9.0)
    chosen = np.zeros_like(y)
    for cls, a in best_alpha.items():
        chosen[abc == cls] = grid[a][abc == cls]
    levels["exponential_smoothing"] = chosen
    # validation WAPE of each model (one week ahead) decides which one the KPI uses
    val = {}
    for name, lv in levels.items():
        act, fc = [], []
        for t in val_targets:
            ok = live[:, t] & live[:, t - 1]
            act.append(y[ok, t])
            fc.append(lv[ok, t - 1])
        val[name] = wape(np.concatenate(act), np.concatenate(fc))
    selected = min(val, key=lambda k: val[k] if not np.isnan(val[k]) else 9.0)
    return levels, {
        "best_alpha": best_alpha,
        "validation_wape": val,
        "selected": selected,
        "test_start": test_start,
    }


def forecast_table(
    curated: dict[str, pd.DataFrame], test_weeks: int = 12, horizon: int = 4
) -> pd.DataFrame:
    """Long table of forecasts (origin < target) with the actuals, for every model."""
    y, live, sku_ids, week_keys = weekly_matrix(curated)
    dim = curated["sku_dc_week"].drop_duplicates("sku_id").set_index("sku_id").reindex(sku_ids)
    levels, tuning = forecast_all(y, live, dim["abc_class"].to_numpy(), test_weeks, horizon)
    wk = y.shape[1]
    sunday = (
        curated["sku_dc_week"].drop_duplicates("week_key").set_index("week_key")["snapshot_date"]
    )
    rows = []
    for name, lv in levels.items():
        for o in range(tuning["test_start"] - 1, wk - 1):
            for h in range(1, horizon + 1):
                t = o + h
                if t >= wk:
                    break
                ok = live[:, o]  # a forecast needs history; actuals exist for every week
                rows.append(
                    pd.DataFrame(
                        {
                            "sku_id": sku_ids[ok],
                            "warehouse_id": dim["warehouse_id"].to_numpy()[ok],
                            "supplier_id": dim["supplier_id"].to_numpy()[ok],
                            "category": dim["category"].to_numpy()[ok],
                            "abc_class": dim["abc_class"].to_numpy()[ok],
                            "origin_week_key": week_keys[o],
                            "target_week_key": week_keys[t],
                            "year_month": sunday.loc[week_keys[t]].strftime("%Y-%m"),
                            "horizon_weeks": h,
                            "model": name,
                            "forecast_qty": lv[ok, o],
                            "actual_qty": y[ok, t],
                            "is_selected": name == tuning["selected"],
                        }
                    )
                )
    out = pd.concat(rows, ignore_index=True)
    out.attrs["tuning"] = tuning
    return out


def evaluate_forecasts(fc: pd.DataFrame) -> pd.DataFrame:
    """WAPE, bias and accuracy (1 - WAPE) per model and horizon, on the test period, ratio of sums."""
    rows = []
    for (model, h), g in fc.groupby(["model", "horizon_weeks"]):
        rows.append(
            {
                "model": model,
                "horizon_weeks": h,
                "n": len(g),
                "wape": wape(g["actual_qty"], g["forecast_qty"]),
                "bias": bias(g["actual_qty"], g["forecast_qty"]),
            }
        )
    out = pd.DataFrame(rows)
    out["accuracy"] = 1.0 - out["wape"]
    return out
