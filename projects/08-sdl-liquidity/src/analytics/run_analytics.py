# ruff: noqa: E501
"""Run the SDL Liquidity analytics: 13-week forecast with backtest, stress tests, levers, sensitivity.

Ground truth is passed only to the evaluation function, never to the forecast or the simulation.
Output tables: cash_forecast and forecast_origin (analytical_estimate); scenario_def, scenario_kpi,
scenario_delta, scenario_path and scenario_sensitivity (scenario).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from sdl.evaluation import assert_no_label_leakage
from sdl.scenario_engine import DataOrigin, tag_origin

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


fcm = _load("sdl_liquidity_forecast", HERE / "forecast.py")
scn = _load("sdl_liquidity_scenarios", PROJECT / "src/simulation/scenarios.py")
kp = _load("sdl_liquidity_kpis", HERE / "kpis.py")

USED_TABLES = (
    "receivable",
    "payable",
    "dim_customer",
    "dim_supplier",
    "dim_treasury_policy",
    "debt_schedule",
    "payroll_run",
    "operating_expense",
)
LABEL_KEYS = {"customer_id", "receivable_id", "event_id"}


def backtest_summary(fc: pd.DataFrame) -> pd.DataFrame:
    """Error of each method on the backtest origins, overall and by horizon group."""
    b = fc[fc["is_backtest"] == 1].copy()
    b["gross"] = b["actual_receipts"] + b["actual_disbursements"]
    b["abs_net"] = (b["net_cash_flow"] - b["actual_net_cash_flow"]).abs()
    b["abs_rec"] = (b["receipts"] - b["actual_receipts"]).abs()
    b["close_err"] = b["forecast_closing_cash"] - b["actual_closing_cash"]
    groups = {
        "weeks 1-4": b["horizon"] <= 4,
        "weeks 5-8": b["horizon"].between(5, 8),
        "weeks 9-13": b["horizon"] >= 9,
        "all weeks": b["horizon"] >= 1,
    }
    rows = []
    for method, g in b.groupby("method"):
        for name, m in groups.items():
            d = g[m.loc[g.index]]
            rows.append(
                {
                    "method": method, "horizon_group": name, "n": len(d),
                    "forecast_error": d["abs_net"].sum() / d["gross"].sum(),
                    "receipts_wape": d["abs_rec"].sum() / d["actual_receipts"].sum(),
                    "closing_cash_mae": d["close_err"].abs().mean(),
                    "closing_cash_bias": d["close_err"].mean(),
                }
            )  # fmt: skip
    return pd.DataFrame(rows)


def delay_estimate_check(prep, tables: dict, gt: dict, w0: int) -> dict:
    """Evaluation only: the estimated mean delay of each customer against the truth planted in ground truth."""
    st = fcm.build_state(prep, w0)
    truth = gt["gt_customer_truth"].set_index("customer_id")
    ev = gt["gt_event"]
    shift = ev[ev["event_type"] == "customer_deterioration"].set_index("entity_id")["magnitude"]
    cid = tables["dim_customer"]["customer_id"].to_numpy()
    true_now = (
        truth.loc[cid, "true_bias_days"].to_numpy() + shift.reindex(cid).fillna(0.0).to_numpy()
    )
    est = st.cust_mean
    det = truth.loc[cid, "deteriorated"].to_numpy() == 1
    return {
        "corr": float(np.corrcoef(est, true_now)[0, 1]),
        "mae_days": float(np.abs(est - true_now).mean()),
        "mae_deteriorated_days": float(np.abs(est - true_now)[det].mean())
        if det.any()
        else float("nan"),
        "mae_stable_days": float(np.abs(est - true_now)[~det].mean()),
        "n_customers": int(len(cid)),
    }


def run_analytics(cfg, tables: dict, curated: dict, gt: dict, replications: int | None = None):
    # the forecast sees only the raw ledger tables and the curated weekly facts, never a label
    features = [c for t in USED_TABLES for c in tables[t].columns] + list(
        curated["cash_week"].columns
    )
    labels = {c for t in gt.values() for c in t.columns} - LABEL_KEYS
    assert_no_label_leakage(features, forbidden=labels)
    prep = fcm.prepare(tables, curated, cfg)
    fc = fcm.forecast_table(prep)
    origin = fcm.origin_summary(fc, prep.min_cash)
    out = {
        "cash_forecast": tag_origin(fc, DataOrigin.ANALYTICAL_ESTIMATE),
        "forecast_origin": tag_origin(origin, DataOrigin.ANALYTICAL_ESTIMATE),
    }
    out.update(scn.run_all(prep, cfg, replications))
    info = {
        "backtest": backtest_summary(fc),
        "delay_check": delay_estimate_check(prep, tables, gt, prep.n_weeks),
        "min_cash": prep.min_cash,
        "revolver_limit": prep.revolver_limit,
        "origin": origin,
    }
    return out, info


def _md_table(df: pd.DataFrame, fmt: dict | None = None) -> list[str]:
    fmt = fmt or {}
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    for _, r in df.iterrows():
        cells = []
        for c in df.columns:
            v = r[c]
            cells.append(
                fmt[c](v)
                if c in fmt and pd.notna(v)
                else (f"{v:,.2f}" if isinstance(v, float) else str(v))
            )
        lines.append("| " + " | ".join(cells) + " |")
    return lines


def write_reports(env: str, edir: Path, cfg, info: dict, analytic: dict) -> None:
    edir.mkdir(parents=True, exist_ok=True)
    bt = info["backtest"]
    bt.to_csv(edir / f"backtest_{env}.csv", index=False, float_format="%.6f")
    sk = analytic["scenario_kpi"]
    sk.to_csv(edir / f"scenario_kpi_{env}.csv", index=False, float_format="%.6f")
    analytic["scenario_delta"].to_csv(
        edir / f"scenario_delta_{env}.csv", index=False, float_format="%.6f"
    )
    analytic["scenario_sensitivity"].to_csv(
        edir / f"sensitivity_{env}.csv", index=False, float_format="%.6f"
    )
    pct = lambda v: f"{v:.1%}"  # noqa: E731
    cu = lambda v: f"{v:,.0f}"  # noqa: E731
    lines = [
        f"# SDL Liquidity evaluation ({env})",
        "",
        "Synthetic data. The forecast is an analytical estimate; the stress tests are simulations, not forecasts.",
        "",
    ]
    lines += ["## 13-week forecast backtest (information up to each origin only)", ""]
    lines += _md_table(
        bt,
        {
            "forecast_error": pct,
            "receipts_wape": pct,
            "closing_cash_mae": cu,
            "closing_cash_bias": cu,
            "n": lambda v: f"{int(v):,d}",
        },
    )
    d = info["delay_check"]
    lines += ["", "## Estimated customer delay against the planted truth (evaluation only)", "",
              f"Correlation {d['corr']:.2f}; mean absolute error {d['mae_days']:.1f} days over {d['n_customers']} customers "
              f"({d['mae_stable_days']:.1f} for stable payers, {d['mae_deteriorated_days']:.1f} for the customers whose payment behaviour got worse)."]  # fmt: skip
    pol = info["min_cash"]
    lines += ["", f"## Stress tests of the next 13 weeks ({cfg.raw['scenario']['replications']} paired replications; minimum cash policy {pol:,.0f} CU)", "",
              "Simulations (data_origin = scenario). Shares are simulated frequencies, not validated risk probabilities.", ""]  # fmt: skip
    wide = sk.pivot(index="run_key", columns="kpi_key", values="mean")
    names = analytic["scenario_def"].set_index("run_key")["name"]
    t = wide[
        ["min_cash", "funding_gap", "breach_frequency", "liquidity_at_risk", "end_cash"]
    ].reset_index()
    t.insert(1, "scenario", t["run_key"].map(names))
    lines += _md_table(
        t,
        {
            "min_cash": cu,
            "funding_gap": cu,
            "breach_frequency": pct,
            "liquidity_at_risk": cu,
            "end_cash": cu,
        },
    )
    lines += ["", "## Sensitivity (one parameter at a time)", ""]
    lines += _md_table(
        analytic["scenario_sensitivity"][
            [
                "parameter_label",
                "value",
                "mean_min_cash",
                "p05_min_cash",
                "mean_end_cash",
                "mean_funding_gap",
                "breach_frequency",
            ]
        ],
        {
            "mean_end_cash": cu,
            "mean_min_cash": cu,
            "p05_min_cash": cu,
            "mean_funding_gap": cu,
            "breach_frequency": pct,
        },
    )
    (edir / f"evaluation_{env}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
