"""SDL Performance M4: elasticity, forecast, variance attribution and FY2026 scenarios.

`run_analytics` returns the analytical tables (tagged `analytical_estimate`), the scenario tables
(tagged `scenario`) and the evaluation results. Ground truth is passed only to the evaluation
functions. Synthetic data only.
"""

# ruff: noqa: E501  (long report strings)
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd

from sdl.evaluation import assert_no_label_leakage
from sdl.scenario_engine import DataOrigin, tag_origin

PROJECT = Path(__file__).resolve().parents[2]


def _load(name: str, folder: str = "analytics"):
    mod_name = f"sdl_performance_{name}"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, PROJECT / "src" / folder / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


FORECAST_FEATURES = [
    "act_quantity",
    "act_net_revenue",
    "act_gross_revenue",
    "act_variable_cost",
    "bud_quantity",
    "bud_net_revenue",
    "bud_variable_cost",
    "list_price",
    "launch_period",
    "discontinue_period",
    "elasticity",
]


def run_analytics(cfg, tables: dict, curated: dict, ground_truth: dict):
    el, fc, va, sc = (
        _load("elasticity"),
        _load("forecast"),
        _load("variance"),
        _load("scenarios", "simulation"),
    )
    fcfg = cfg.raw["forecast"]
    train, test = list(fcfg["train_years"]), int(fcfg["test_year"])
    forbidden = {c for df in ground_truth.values() for c in df.columns} - {
        "product_id",
        "segment_id",
        "business_unit_id",
        "cost_center_id",
        "event_id",
        "document_id",
    }
    assert_no_label_leakage(FORECAST_FEATURES, forbidden)
    psm, pnl = curated["product_segment_month"], curated["pnl_month"]
    ev: dict = {}

    est = el.estimate(psm, tables["product_price_list"], tables["dim_product"], train)
    ev["elasticity"] = el.evaluate(
        est, ground_truth["gt_product_elasticity"], psm, tables["dim_product"], train
    )
    chosen = el.chosen(est)

    x = fc.Inputs(
        psm,
        tables["product_price_list"],
        tables["dim_product"],
        tables["budget_sales"],
        tables["forecast_sales"],
        chosen["elasticity"],
    )
    table = fc.forecast_table(x, test, int(fcfg["horizon_months"]))
    ev["forecast"] = fc.evaluate(table)

    att = va.attribution(pnl, curated["pvm_component"])
    ev["events"] = va.evaluate_events(att, ground_truth["gt_injected_event"], pnl)
    ev["bias"] = va.evaluate_bias(att, ground_truth["gt_planning_bias"], pnl)

    base = sc.build_base(
        tables, curated, chosen, table, int(cfg.raw["scenario_runs"]["horizon_year"])
    )
    runs = sc.run_scenarios(base, cfg.raw)
    summary, deltas = sc.summarize_runs(runs, cfg.raw), sc.paired_deltas(runs, cfg.raw)
    ev["scenarios"] = {"base": base, "summary": summary, "deltas": deltas}

    analytic = {
        "elasticity_estimate": est,
        "model_forecast": table,
        "variance_attribution": att,
    }
    analytic = {k: tag_origin(v, DataOrigin.ANALYTICAL_ESTIMATE) for k, v in analytic.items()}
    scenario = {
        "scenario_run": sc.tag(runs),
        "scenario_kpi": sc.tag(summary),
        "scenario_delta": sc.tag(deltas),
    }
    return {**analytic, **scenario}, ev


def _table(df: pd.DataFrame, fmt: str = "{:.3f}") -> list[str]:
    cols = list(df.columns)
    rows = ["| " + " | ".join(str(c) for c in cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        cells = [fmt.format(v) if isinstance(v, float) else str(v) for v in r]
        rows.append("| " + " | ".join(cells) + " |")
    return rows


def forecast_summary(ev: dict, grain: str, measure: str, col: str = "wape") -> pd.DataFrame:
    f = ev["forecast"]
    f = f[(f["grain"] == grain) & (f["measure"] == measure)]
    out = f.pivot_table(index="horizon", columns="method", values=col)
    return out[["driver", "seasonal_naive", "company_budget", "company_forecast"]].reset_index()


def evaluation_markdown(env: str, cfg, ev: dict) -> str:
    fcfg = cfg.raw["forecast"]
    L = [
        f"# SDL Performance evaluation ({env})",
        "",
        "_Synthetic data. Estimates are checked against the simulated truth in `data/ground_truth`, which no model reads. Nothing here is a validated estimate of a real market or company._",
        "",
        "## Price elasticity by segment",
        "",
        f"Estimated on FY{fcfg['train_years'][0]} to FY{fcfg['train_years'][-1]} (steady products only), compared with the volume-weighted mean of the hidden true elasticities of the same cells. `ols` is the baseline (realized price), `iv` the candidate (list price as instrument); the forecast and the scenarios use `iv`.",
        "",
    ]
    e = ev["elasticity"][
        [
            "segment_id",
            "method",
            "elasticity",
            "ci_low",
            "ci_high",
            "true_elasticity",
            "error",
            "truth_in_ci",
        ]
    ]
    L += _table(e)
    L += [
        "",
        f"## Forecast of FY{fcfg['test_year']} (origins month by month, horizons 1 to {fcfg['horizon_months']})",
        "",
    ]
    L += [
        "WAPE (lower is better) and bias (positive = over-forecast) on actual rows of the test year. `company_forecast` is the company's own reforecast available at the origin, shown for reference.",
        "",
    ]
    for grain, label in (
        ("product_month", "product x month"),
        ("unit_month", "business unit x month"),
    ):
        for measure in ("net_revenue", "contribution"):
            L += [f"### WAPE, {measure.replace('_', ' ')}, {label}", ""]
            L += _table(forecast_summary(ev, grain, measure), "{:.4f}")
            L += [""]
    L += ["### Bias, all horizons", ""]
    b = (
        ev["forecast"][ev["forecast"]["horizon"] == "all"]
        .pivot_table(index=["grain", "measure"], columns="method", values="bias")
        .reset_index()
    )
    L += _table(b, "{:+.4f}")
    L += ["", "## Variance attribution against the injected events", ""]
    L += [
        "Each event's matching component (in % of the unit's monthly budget net revenue; fixed costs in % of the unit's monthly budget fixed costs) in the event months and in the unit's other months.",
        "",
    ]
    L += _table(ev["events"])
    bias = ev["bias"]
    L += [
        "",
        f"Volume effect vs hidden planning bias across unit x year: Spearman {bias['spearman']:+.2f} (n = {bias['n']}; indicative only). A negative value means more optimistic plans show more adverse volume effects.",
        "",
    ]
    return "\n".join(L)
