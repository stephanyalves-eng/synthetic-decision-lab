# ruff: noqa: E501
"""Run the SDL Inventory analytics: forecast, lead-time statistics, safety stock, scenarios.

Ground truth is passed only to the evaluation functions, never to the forecast, the policy or the
simulation. Output tables: demand_forecast, supplier_lead_time, forecast_evaluation, policy_recommendation
(analytical_estimate) and scenario_run, scenario_kpi, scenario_delta, scenario_segment,
scenario_frontier, scenario_service, scenario_policy (scenario); savings_summary carries its own origin per row.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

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


fcm = _load("sdl_inventory_forecast", HERE / "forecast.py")
pol = _load("sdl_inventory_policy", HERE / "policy.py")
ev = _load("sdl_inventory_evaluation", HERE / "evaluation.py")
scn = _load("sdl_inventory_scenarios", PROJECT / "src/simulation/scenarios.py")


def forecast_tables(tables: dict, cfg):
    """Demand matrix, holdout evaluation and the planning forecast from the full history."""
    pos_ids = tables["dim_position"]["position_id"].to_numpy()
    weeks = pd.DatetimeIndex(sorted(tables["demand_history"]["week_start"].unique()))
    D = fcm.demand_matrix(tables["demand_history"], pos_ids, weeks)
    evaluation = fcm.evaluate(D, cfg)
    plan = fcm.planning_forecast(D, D.shape[0], cfg)
    sd = fcm.error_sd(D, plan["F"], int(cfg.raw["forecast"]["error_window_weeks"]))
    nxt = np.maximum(plan["next"], 0.0)
    sd = np.where(
        np.isnan(sd), np.sqrt(np.maximum(nxt, 0.01)), sd
    )  # too few weeks: Poisson-like spread
    c = plan["class"]
    fc = pd.DataFrame(
        {
            "position_id": pos_ids, "demand_class": c["demand_class"].to_numpy(), "method": c["method"].to_numpy(),
            "alpha": c["alpha"].to_numpy(), "adi": np.where(np.isinf(c["adi"].to_numpy()), np.nan, c["adi"].to_numpy()),
            "cv2": c["cv2"].to_numpy(), "forecast_weekly": nxt, "error_sd_weekly": sd,
        }
    )  # fmt: skip
    return fc, evaluation, D


def run_analytics(cfg, tables: dict, curated: dict, gt: dict):
    fc, evaluation, _ = forecast_tables(tables, cfg)
    lt = pol.lead_time_stats(curated["order_fact"], tables["dim_supplier"], cfg)
    df = pol.position_inputs(curated, tables, fc.drop(columns=["adi", "cv2"]), lt, cfg)
    runs, per_pos, policies, frontier = scn.run_scenarios(df, curated["order_fact"], cfg)
    summary, deltas = scn.summarize(runs), scn.paired_deltas(runs, cfg)
    seg = scn.segment_summary(runs)
    sav = scn.savings(df, policies, runs, cfg)
    # one row per position: current policy, recommendation and the simulated service of both
    opt = policies["I2"].set_index("position_id").loc[df["position_id"]]
    mu_l = df["forecast_weekly"].to_numpy() * df["lead_time_mean_days"].to_numpy() / 7.0
    rec = df[
        [
            "position_id",
            "sku_id",
            "warehouse_id",
            "category_id",
            "supplier_id",
            "abc_class",
            "xyz_class",
            "demand_class",
            "target_fill_rate",
            "unit_cost",
            "forecast_weekly",
            "lead_time_mean_days",
            "lead_time_sd_days",
            "current_rop",
            "current_q",
        ]
    ].copy()
    rec["current_ss_units"] = df["current_rop"].to_numpy() - mu_l
    rec["rec_rop"] = opt["reorder_point"].to_numpy()
    rec["rec_q"] = opt["order_quantity"].to_numpy()
    rec["rec_ss_units"] = opt["safety_stock_units"].to_numpy()
    rec["ss_delta_units"] = rec["rec_ss_units"] - rec["current_ss_units"]
    rec["ss_delta_value"] = rec["ss_delta_units"] * rec["unit_cost"]
    tol, mn = (
        cfg.raw["safety_stock"]["action_tolerance"],
        cfg.raw["safety_stock"]["action_min_units"],
    )
    big = rec["ss_delta_units"].abs() > np.maximum(tol * rec["current_ss_units"].abs(), mn)
    rec["action"] = np.where(
        ~big,
        "keep",
        np.where(rec["ss_delta_units"] > 0, "increase safety stock", "reduce safety stock"),
    )
    for tag, key in (("current", "I1"), ("optimized", "I2")):
        p = per_pos[key].set_index("position_id").loc[df["position_id"]]
        rec[f"sim_demand_{tag}"] = p["sim_demand"].to_numpy()
        rec[f"sim_fulfilled_{tag}"] = p["sim_fulfilled"].to_numpy()
        rec[f"sim_fill_{tag}"] = np.where(
            p["sim_demand"] > 0,
            p["sim_fulfilled"] / p["sim_demand"].where(p["sim_demand"] > 0),
            np.nan,
        )
    rec = rec.sort_values("position_id", ignore_index=True)
    evaluation_res = ev.evaluation_summary(tables, curated, gt, fc, lt, rec)
    pol_rows = pd.concat([p.assign(scenario=k) for k, p in policies.items()], ignore_index=True)
    est, scen = DataOrigin.ANALYTICAL_ESTIMATE, DataOrigin.SCENARIO
    sav = sav.assign(data_origin=np.where(sav["basis"] == "theoretical", est.value, scen.value))
    analytic = {
        "demand_forecast": tag_origin(fc, est),
        "forecast_evaluation": tag_origin(evaluation, est),
        "supplier_lead_time": tag_origin(lt, est),
        "policy_recommendation": tag_origin(
            rec.drop(
                columns=[
                    "sim_demand_current",
                    "sim_fulfilled_current",
                    "sim_demand_optimized",
                    "sim_fulfilled_optimized",
                ]
            ),
            scen,
        ),
        "scenario_policy": tag_origin(pol_rows, scen),
        "scenario_run": tag_origin(runs, scen),
        "scenario_kpi": tag_origin(summary, scen),
        "scenario_delta": tag_origin(deltas, scen),
        "scenario_segment": tag_origin(seg, scen),
        "scenario_service": tag_origin(scn.service_by_policy(df, per_pos), scen),
        "scenario_frontier": tag_origin(frontier, scen),
        "savings_summary": sav,
    }
    info = {
        **evaluation_res,
        "forecast": evaluation,
        "summary": summary,
        "deltas": deltas,
        "frontier": frontier,
        "savings": sav,
        "segment": seg,
        "rec": rec,
        "fc": fc,
        "lt": lt,
        "inputs": df,
    }
    return analytic, info


def _pct(x, digits: int = 1) -> str:
    return "n/a" if pd.isna(x) else f"{x:.{digits}%}"


def _money(x) -> str:
    return "n/a" if pd.isna(x) else f"{x:,.0f}"


def evaluation_markdown(env: str, cfg, info: dict) -> str:
    fcfg = cfg.raw["forecast"]
    lines = [
        f"# SDL Inventory: forecast, lead-time and policy evaluation ({env})",
        "",
        "_Synthetic data. Events are injected by the generator and known only to this evaluation. The results show that the methods recover planted patterns, not that they would work on a real network._",
        "",
        f"## Demand forecast: chronological holdout (train weeks 1 to {fcfg['train_weeks']}, holdout the next {fcfg['holdout_weeks']})",
        "",
        "One-step-ahead rolling forecasts; classes and smoothing constants come from the train weeks only. WAPE = sum of absolute errors / sum of actual demand; bias = sum of errors / sum of actual demand (positive = over-forecast).",
        "",
        "| Method | Class | Positions | WAPE | Bias |",
        "|---|---|---|---|---|",
    ]
    f = info["forecast"]
    for _, r in f[f["demand_class"].isin(["all", "intermittent"])].iterrows():
        lines.append(
            f"| {r['method']} | {r['demand_class']} | {int(r['positions']):,d} | {_pct(r['wape'])} | {_pct(r['bias'])} |"
        )
    lines += [
        "",
        "Planning rule by demand class (holdout):",
        "",
        "| Class | Positions | WAPE | Bias |",
        "|---|---|---|---|",
    ]
    pr = f[f["method"].str.startswith("Planning")]
    for _, r in pr.iterrows():
        lines.append(
            f"| {r['demand_class']} | {int(r['positions']):,d} | {_pct(r['wape'])} | {_pct(r['bias'])} |"
        )
    lines += [
        "",
        "## Planning forecast against the true 2025 weekly demand (positions with no event)",
        "",
        "| Class | Positions | Median forecast / truth | 10th percentile | 90th percentile |",
        "|---|---|---|---|---|",
    ]
    for _, r in info["forecast_truth"].iterrows():
        lines.append(
            f"| {r['demand_class']} | {int(r['positions']):,d} | {r['median_ratio']:.2f} | {r['p10']:.2f} | {r['p90']:.2f} |"
        )
    lines += [
        "",
        "A ratio above 1 reflects the growth trend (the truth is the 2025 average, the forecast is for the week after the history).",
        "",
        "## Supplier lead-time estimates",
        "",
        "| Suppliers | n | Median relative error | Mean absolute relative error |",
        "|---|---|---|---|",
    ]
    for _, r in info["lead_time_error"].iterrows():
        lines.append(
            f"| {r['suppliers']} | {int(r['n'])} | {_pct(r['median_relative_error'])} | {_pct(r['mean_abs_relative_error'])} |"
        )
    s = info["supplier_degradation"].iloc[0]
    lines += [
        "",
        "Estimates use the last 52 weeks of received orders; degraded suppliers are under-estimated because part of the window is before the degradation.",
        "",
        "## Supplier degradation: recent against earlier lead time",
        "",
        f"{int(s['flagged'])} of {int(s['suppliers_assessed'])} assessed suppliers flagged (mean lead time of the last 26 weeks above 1.25 times the earlier mean); {int(s['degraded'])} were degraded; precision {_pct(s['precision'])}, recall {_pct(s['recall'])}.",
    ]
    lines += [
        "",
        "## Obsolescence: do the stock flags find collapsed demand?",
        "",
        "| Flag | Collapsed positions | Flagged | True positives | Precision | Recall |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in info["obsolescence"].iterrows():
        lines.append(
            f"| {r['flag']} | {int(r['collapsed_positions'])} | {int(r['flagged'])} | {int(r['true_positive'])} | {_pct(r['precision'])} | {_pct(r['recall'])} |"
        )
    lines += [
        "",
        "Precision is low by design of the definition: slow-moving stock also includes SKUs that are slow by nature, not only collapsed ones.",
        "",
        "## Safety-stock model: target against simulated fill rate (optimized policy, 2026 simulation)",
        "",
        "| Class | Positions | Target fill rate | Simulated, optimized | Gap | Simulated, current policy |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in info["calibration"].iterrows():
        lines.append(
            f"| {r['demand_class']} | {int(r['positions']):,d} | {_pct(r['target_fill_rate'])} | {_pct(r['simulated_fill_optimized'])} | {r['gap'] * 100:+.1f} pt | {_pct(r['simulated_fill_current'])} |"
        )
    lines += [
        "",
        "The gap is smallest for the irregular classes, where the normal approximation is weakest; the simulation, not the formula, is the check on service (docs/model_card.md).",
    ]
    return "\n".join(lines) + "\n"


def scenarios_markdown(env: str, cfg, info: dict) -> str:
    sc = cfg.raw["scenario"]
    names = {k: v["name"] for k, v in cfg.raw["scenarios"].items()}
    summ, deltas, sav, fr = info["summary"], info["deltas"], info["savings"], info["frontier"]
    lines = [
        f"# SDL Inventory: 2026 policy scenarios ({env})",
        "",
        "_Simulations (data_origin = scenario), not forecasts. Parameters are estimated from the history; demand and lead times are drawn; "
        f"{sc['replications']} paired replications share random streams. Costs in CU._",
        "",
        "| Scenario | Total cost | Holding | Ordering | Lost margin | Fill rate | Stockout frequency | Avg inventory value |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for key in names:
        g = summ[summ["scenario"] == key].set_index("kpi")["mean"]
        lines.append(
            f"| {key} {names[key]} | {_money(g['total_cost'])} | {_money(g['holding_cost'])} | {_money(g['ordering_cost'])} | {_money(g['lost_margin'])} | {_pct(g['fill_rate'])} | {_pct(g['stockout_frequency'])} | {_money(g['avg_inventory_value'])} |"
        )
    lines += [
        "",
        f"## Change against {sc['baseline']} (paired, 95% interval)",
        "",
        "| Scenario | KPI | Mean change | 95% interval | Replications better |",
        "|---|---|---|---|---|",
    ]
    for _, r in deltas[
        deltas["kpi"].isin(["total_cost", "avg_inventory_value", "fill_rate", "lost_margin"])
    ].iterrows():
        f = _pct if r["kpi"] == "fill_rate" else _money
        lines.append(
            f"| {r['scenario']} | {scn.KPI_LABELS[r['kpi']]} | {f(r['mean_delta'])} | {f(r['ci_low'])} to {f(r['ci_high'])} | {_pct(r['share_better'], 0)} |"
        )
    lines += [
        "",
        "## Savings: theoretical against simulated (positive = saving)",
        "",
        "The theoretical column is the textbook estimate (holding cost on cycle plus safety stock and ordering cost, no stockout cost); the simulated column is the paired change in simulated total cost including lost margin. They are different quantities and are never added.",
        "",
        "| Scenario | Basis | Inventory reduction | Holding | Ordering | Lost margin | Net |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, r in sav.iterrows():
        lines.append(
            f"| {r['scenario']} | {r['basis']} | {_money(r['inventory_reduction'])} | {_money(r['holding_saving'])} | {_money(r['ordering_saving'])} | {_money(r['lost_margin_saving'])} | {_money(r['net_saving'])} |"
        )
    lines += [
        "",
        "## Cost against service (one fill-rate target for every position)",
        "",
        "| Point | Target | Fill rate | Avg inventory value | Holding | Ordering | Lost margin | Total cost |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, r in fr.iterrows():
        mark = " (lowest cost)" if r["is_cost_minimum"] else ""
        lines.append(
            f"| {r['point_key']}{mark} | {_pct(r['target_fill_rate'])} | {_pct(r['fill_rate'])} | {_money(r['avg_inventory_value'])} | {_money(r['holding_cost'])} | {_money(r['ordering_cost'])} | {_money(r['lost_margin'])} | {_money(r['total_cost'])} |"
        )
    return "\n".join(lines) + "\n"


def write_reports(env: str, edir: Path, cfg, info: dict) -> None:
    edir.mkdir(parents=True, exist_ok=True)
    (edir / f"evaluation_{env}.md").write_text(
        evaluation_markdown(env, cfg, info), encoding="utf-8"
    )
    (edir / f"scenarios_{env}.md").write_text(scenarios_markdown(env, cfg, info), encoding="utf-8")
    info["forecast"].to_csv(
        edir / f"forecast_evaluation_{env}.csv", index=False, float_format="%.6f"
    )
    info["summary"].to_csv(edir / f"scenario_kpi_{env}.csv", index=False, float_format="%.4f")
    info["deltas"].to_csv(edir / f"scenario_delta_{env}.csv", index=False, float_format="%.4f")
    info["savings"].to_csv(edir / f"savings_{env}.csv", index=False, float_format="%.2f")
    info["frontier"].to_csv(edir / f"frontier_{env}.csv", index=False, float_format="%.4f")
    info["calibration"].to_csv(
        edir / f"policy_calibration_{env}.csv", index=False, float_format="%.6f"
    )
