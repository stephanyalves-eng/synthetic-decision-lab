"""Run the M4 analytics on a curated dataset and render the evaluation report.

`run_analytics(...)` returns the analytical tables (tagged `analytical_estimate`) and the evaluation
results. Ground truth is used only inside the evaluation functions, never to build a feature.
"""

# ruff: noqa: E501  (long report strings and formulas)
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from sdl.scenario_engine import DataOrigin, tag_origin

HERE = Path(__file__).resolve().parent


def _load(name: str):
    mod_name = f"sdl_control_{name}_an"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def run_analytics(cfg, tables: dict, curated: dict, ground_truth: dict) -> tuple[dict, dict]:
    sa, da, so = _load("supplier_analysis"), _load("demand_analysis"), _load("stockout_risk")
    fcfg = cfg.raw["forecast"]
    ev: dict = {}
    out: dict[str, pd.DataFrame] = {}

    # suppliers
    seg = sa.segment_suppliers(sa.supplier_features(curated))
    ev["segmentation"] = sa.evaluate_segmentation(seg, ground_truth["gt_supplier_profile"])
    out["supplier_segment"] = seg
    late = sa.fit_evaluate_late_risk(sa.late_risk_dataset(curated, tables), fcfg["test_weeks"])
    ev["late_risk"] = {k: v for k, v in late.items() if k != "predictions"}
    if late.get("models"):
        ev["late_risk"]["calibration"] = sa.calibration_table(late["predictions"])
    flags = sa.detect_exceptions(curated, tables)
    ev["exceptions"] = sa.evaluate_exceptions(flags, ground_truth["gt_injected_disruption"])
    fl = flags[flags["flagged"].fillna(False)].reset_index(drop=True)
    fl["year_month"] = pd.to_datetime(fl["week"]).dt.strftime("%Y-%m")  # month of the week start
    out["exception_flag"] = fl

    # demand
    var = da.sku_variability(curated)
    ev["abc_xyz"] = da.abc_xyz_table(var)
    fc = da.forecast_table(curated, fcfg["test_weeks"], fcfg["horizon_weeks"])
    ev["forecast_tuning"] = fc.attrs["tuning"]
    ev["forecast"] = da.evaluate_forecasts(fc)
    out["demand_forecast"] = fc
    out["sku_variability"] = var

    # stockout risk
    scored = so.attach_outcome(
        so.stockout_risk(curated, cfg.raw["kpi"]["stockout_horizon_days"]), curated
    )
    cal = so.calibrate(scored, fcfg["test_weeks"])
    test = cal[cal["in_test"]]
    ev["stockout"] = {
        "test_start_week": int(cal.attrs["test_start"]),
        "structural": so.evaluate_risk(test),
        "calibrated": so.evaluate_risk(test.assign(risk=test["risk_cal"])),
    }
    risk = cal.rename(columns={"risk": "risk_structural", "risk_cal": "risk"})
    risk = risk.drop(columns=["has_outcome", "stockout_next_14d"])
    # no demand in the trailing window gives infinite days of supply; stored as missing (BI-safe)
    risk["days_of_supply"] = risk["days_of_supply"].replace([np.inf, -np.inf], np.nan)
    out["stockout_risk"] = risk
    out = {k: tag_origin(v, DataOrigin.ANALYTICAL_ESTIMATE) for k, v in out.items()}
    return out, ev


def _t(df: pd.DataFrame, fmt: str = "{:.3f}") -> list[str]:
    cols = list(df.columns)
    rows = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for r in df.itertuples(index=False):
        rows.append(
            "| " + " | ".join(fmt.format(v) if isinstance(v, float) else str(v) for v in r) + " |"
        )
    return rows


def evaluation_markdown(env: str, ev: dict) -> str:
    seg, lr, ex = ev["segmentation"], ev["late_risk"], ev["exceptions"]
    st, tun = ev["stockout"], ev["forecast_tuning"]
    L = [
        f"# SDL Control analytical evaluation ({env})",
        "",
        "Synthetic data. The outputs are `analytical_estimate`: model results checked against the "
        "simulated truth, not findings about a real supply chain. The rules and thresholds were written "
        "by the project author, who also wrote the generator, so agreement with the truth is weaker "
        "evidence than agreement with an independent source would be.",
        "",
        "## Supplier segmentation",
        "",
        f"Four hidden profiles against four observed-behaviour segments: accuracy {seg['accuracy']:.1%} "
        f"over {seg['n']} suppliers with enough history (>= 20 closed lines).",
        "",
        "| Method | Precision | Recall |",
        "|---|---|---|",
        f"| Segmentation (any non-reliable segment) | {seg['candidate']['precision']:.3f} | {seg['candidate']['recall']:.3f} |",
        f"| Baseline (on-time rate below 80%) | {seg['baseline']['precision']:.3f} | {seg['baseline']['recall']:.3f} |",
        "",
        "Confusion (rows = hidden profile, columns = segment):",
        "",
        *_t(seg["confusion"].reset_index(), "{:.0f}"),
        "",
        "## Late-delivery risk of a purchase-order line",
        "",
    ]
    if lr.get("models"):
        L += [
            f"Chronological split at {pd.Timestamp(lr['cutoff']).date()} (train {lr['n_train']:,} lines, "
            f"test {lr['n_test']:,}). Features are known at the order date (supplier history before it).",
            "",
            *_t(pd.DataFrame(lr["models"]).T.reset_index(names="model")),
            "",
            "A model that does not beat the supplier-history baseline adds nothing to it; read the table that way.",
        ]
    else:
        L.append("Not evaluated: train or test period has a single outcome class.")
    L += ["", "## Exception detection against the injected disruptions", "", *_t(ex), ""]
    L += [
        "## Demand forecast",
        "",
        f"Test period: the last weeks of the window, from week index {tun['test_start']} "
        f"(config forecast.test_weeks). Smoothing constant tuned per ABC class on the weeks before the test; "
        f"selected model: **{tun['selected']}** (validation WAPE: "
        + ", ".join(f"{k} {v:.3f}" for k, v in tun["validation_wape"].items())
        + ").",
        "",
        *_t(ev["forecast"]),
        "",
        "Accuracy = 1 - WAPE; bias > 0 means over-forecasting. Naive and moving average are the baselines.",
        "",
        "## Stockout risk (next 14 days)",
        "",
        f"Origins from week {st['test_start_week']} on (test); the calibration was fitted on earlier "
        "origins only. AUC is the ranking quality; Brier is lower-is-better; the constant Brier is the "
        "event rate used for everyone.",
        "",
    ]
    rows = []
    for name, key in (("structural (normal demand)", "structural"), ("calibrated", "calibrated")):
        r = st[key]
        rows.append({"model": name, "n": r["n"], "event_rate": r["event_rate"], "auc": r["auc_model"],
                     "brier": r["brier_model"]})  # fmt: skip
    b = st["calibrated"]
    rows.append({"model": "baseline: low days of supply", "n": b["n"], "event_rate": b["event_rate"],
                 "auc": b["auc_baseline_dos"], "brier": float("nan")})  # fmt: skip
    rows.append({"model": "baseline: constant", "n": b["n"], "event_rate": b["event_rate"],
                 "auc": 0.5, "brier": b["brier_constant"]})  # fmt: skip
    L += [*_t(pd.DataFrame(rows)), "", "Calibration of the calibrated risk (deciles of risk):", ""]
    L += _t(st["calibrated"]["calibration"])
    L += [
        "",
        "The output is a model score checked against simulated outcomes; it is not a validated risk "
        "probability for any real operation.",
        "",
    ]
    return "\n".join(L)
