# ruff: noqa: E501
"""SDL Quality process-variable association analysis (docs/kpi_definitions.md section 9).

Two families of models, fitted on 2024 and checked on 2025 (chronological split):

- per characteristic, OLS of the standardized location deviation of each subgroup
  ((mean - CL) / Phase I sigma_within) on coolant temperature, spindle speed, tool wear and
  humidity, with batch-clustered standard errors;
- per attribute defect mode, a logistic regression of "the batch had a final-inspection defect of
  this mode" on the same parameters, night shift and machine age.

Coefficients are associations in synthetic data (`data_origin = analytical_estimate`); the
generator's true effects are used only in `score_against_truth`. The features hold no label
(`assert_no_label_leakage`).
"""

from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
import statsmodels.api as sm

from sdl.evaluation import assert_no_label_leakage

PARAMS = ("coolant_temp", "spindle_speed", "tool_wear", "humidity")
ATTR_MODES = ("burr", "surface_damage", "crack", "contamination")
ATTR_TERMS = (*PARAMS, "night_shift", "machine_age")


def _auc(y: np.ndarray, s: np.ndarray) -> float:
    """Area under the ROC curve (Mann-Whitney), ties counted half."""
    y = np.asarray(y).astype(bool)
    if y.all() or not y.any():
        return float("nan")
    ranks = pd.Series(s).rank().to_numpy()
    n1 = y.sum()
    return float((ranks[y].sum() - n1 * (n1 + 1) / 2) / (n1 * (~y).sum()))


def location_models(curated, cfg) -> pd.DataFrame:
    train_end = pd.Timestamp(cfg.raw["association"]["train_end"]).year * 100 + 12
    pts = curated["spc_point"][
        ["stream_id", "batch_id", "characteristic_id", "period_key", "deviation_sigma"]
    ]
    pts = pts.dropna(subset=["deviation_sigma"])
    feats = curated["batch_features"][["batch_id", *PARAMS]]
    assert_no_label_leakage(feats, ["gt_batch_label", "true_defective_units", "cause_class"])
    d = pts.merge(feats, on="batch_id")
    rows = []
    for ch, g in d.groupby("characteristic_id"):
        tr, te = g[g["period_key"] <= train_end], g[g["period_key"] > train_end]
        x_tr = sm.add_constant(tr[list(PARAMS)].astype(float))
        fit = sm.OLS(tr["deviation_sigma"], x_tr).fit(
            cov_type="cluster", cov_kwds={"groups": tr["batch_id"]}
        )
        pred = fit.predict(sm.add_constant(te[list(PARAMS)].astype(float)))
        base = tr["deviation_sigma"].mean()
        rmse = float(np.sqrt(((te["deviation_sigma"] - pred) ** 2).mean()))
        rmse0 = float(np.sqrt(((te["deviation_sigma"] - base) ** 2).mean()))
        ci = fit.conf_int()
        for term in PARAMS:
            rows.append(
                {
                    "model": "location_ols",
                    "outcome": int(ch),
                    "term": term,
                    "coef": float(fit.params[term]),
                    "std_error": float(fit.bse[term]),
                    "p_value": float(fit.pvalues[term]),
                    "ci_low": float(ci.loc[term, 0]),
                    "ci_high": float(ci.loc[term, 1]),
                    "n_train": int(len(tr)),
                    "test_rmse": rmse,
                    "test_rmse_baseline": rmse0,
                    "test_auc": np.nan,
                    "test_auc_baseline": np.nan,
                }
            )
    return pd.DataFrame(rows)


def attribute_models(curated, cfg) -> pd.DataFrame:
    train_end = pd.Timestamp(cfg.raw["association"]["train_end"]).year * 100 + 12
    f = curated["batch_features"].copy()
    f["night_shift"] = f["night_shift"].astype(float)
    tr, te = f[f["period_key"] <= train_end], f[f["period_key"] > train_end]
    rows = []
    for mode in ATTR_MODES:
        y = tr[f"has_{mode}"].astype(float)
        x = sm.add_constant(tr[list(ATTR_TERMS)].astype(float))
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = sm.Logit(y, x).fit(disp=0, maxiter=200)
        score = fit.predict(sm.add_constant(te[list(ATTR_TERMS)].astype(float)))
        auc = _auc(te[f"has_{mode}"].to_numpy(), score.to_numpy())
        ci = fit.conf_int()
        for term in ATTR_TERMS:
            rows.append(
                {
                    "model": "attribute_logit",
                    "outcome": mode,
                    "term": term,
                    "coef": float(fit.params[term]),
                    "std_error": float(fit.bse[term]),
                    "p_value": float(fit.pvalues[term]),
                    "ci_low": float(ci.loc[term, 0]),
                    "ci_high": float(ci.loc[term, 1]),
                    "n_train": int(len(tr)),
                    "test_rmse": np.nan,
                    "test_rmse_baseline": np.nan,
                    "test_auc": auc,
                    "test_auc_baseline": 0.5,
                }
            )
    return pd.DataFrame(rows)


def association(curated, cfg) -> pd.DataFrame:
    out = pd.concat(
        [
            location_models(curated, cfg).astype({"outcome": str}),
            attribute_models(curated, cfg),
        ],
        ignore_index=True,
    )
    out["significant"] = out["p_value"] < 0.05
    out["data_origin"] = "analytical_estimate"
    return out


def true_effects(cfg) -> dict[tuple[str, str], int]:
    """Sign of the generator's effect for each (outcome, term); 0 = no effect (scoring only)."""
    raw = cfg.raw
    eff: dict[tuple[str, str], int] = {}
    for c in raw["characteristics"]:
        ch = str(c["characteristic_id"])
        two = not c["one_sided"]
        eff[(ch, "coolant_temp")] = 1 if two and raw["process"]["thermal_effect_sigma"] > 0 else 0
        eff[(ch, "tool_wear")] = int(np.sign(c["wear_sign"])) if two else 0
        eff[(ch, "spindle_speed")] = 0
        eff[(ch, "humidity")] = 0
    modes = {m["mode"]: m for m in raw["defect_modes"]}
    for mode in ATTR_MODES:
        mp = modes[mode]
        eff[(mode, "tool_wear")] = 1 if mp.get("wear_factor", 1) > 1 else 0
        eff[(mode, "humidity")] = 1 if mp.get("humidity_factor", 0) > 0 else 0
        eff[(mode, "machine_age")] = 1 if mp.get("age_factor", 0) > 0 else 0
        eff[(mode, "night_shift")] = 1 if raw["night_shift_factor"] > 1 else 0
        eff[(mode, "coolant_temp")] = 0
        eff[(mode, "spindle_speed")] = 0
    return eff


def score_against_truth(est: pd.DataFrame, cfg) -> pd.DataFrame:
    """Each estimate against the true sign: found (significant, right sign), missed, spurious."""
    eff = true_effects(cfg)
    e = est.copy()
    e["true_sign"] = [eff[(o, t)] for o, t in zip(e["outcome"], e["term"], strict=True)]
    sig_sign = np.where(e["significant"], np.sign(e["coef"]), 0)
    e["verdict"] = np.select(
        [
            (e["true_sign"] != 0) & (sig_sign == e["true_sign"]),
            (e["true_sign"] != 0) & (sig_sign != e["true_sign"]),
            (e["true_sign"] == 0) & (sig_sign != 0),
        ],
        ["found", "missed", "spurious"],
        default="correct_null",
    )
    return e
