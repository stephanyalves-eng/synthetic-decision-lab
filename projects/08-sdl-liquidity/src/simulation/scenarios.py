"""Stress scenarios S0 to S5, levers L1 to L4 on S5, and sensitivity sweeps for SDL Liquidity.

Every scenario is a set of overrides of `BASE_PARAMS` (unknown names raise, so a typo cannot pass),
simulated with the same random streams as the baseline (common random numbers), so each difference
to the baseline is paired. Everything produced here carries `data_origin = scenario`: a simulation of
the next 13 weeks under stated assumptions, not a forecast, and the shares are simulated frequencies,
not validated risk probabilities.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from sdl.scenario_engine import (
    DataOrigin,
    Scenario,
    apply_overrides,
    percentile_at_risk,
    replicate,
    summarize,
    tag_origin,
)

HERE = Path(__file__).resolve().parent


def _sibling(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE.parent / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


sim = _sibling("sdl_liquidity_simulator", "simulation/simulator.py")
fc = sim.fc
H = sim.H

KPIS = {
    "min_cash": ("Minimum Cash", "CU"),
    "end_cash": ("Ending Cash", "CU"),
    "funding_gap": ("Funding Gap", "CU"),
    "weeks_below_policy": ("Weeks Below Policy", "weeks"),
    "breach_frequency": ("Breach Frequency", "share"),
    "receipts": ("Receipts (13 weeks)", "CU"),
    "liquidity_at_risk": ("Liquidity-at-Risk (95%)", "CU"),
}
KPI_LABELS = {k: v[0] for k, v in KPIS.items()}
SEED_LABEL = "liquidity"


def scenario_set(cfg) -> list[Scenario]:
    """S0 to S5 from config.yaml (the descriptions) and the parameters of `scenario`."""
    sc = cfg.raw["scenario"]
    d = {k: v["description"] for k, v in cfg.raw["scenarios"].items()}
    n = {k: v["name"] for k, v in cfg.raw["scenarios"].items()}
    ov = {
        "S0": {},
        "S1": {"delay_shift_days": float(sc["delay_shift_days"])},
        "S2": {"top_n_slip": int(sc["top_n_slip"]), "top_slip_days": float(sc["top_n_slip_days"])},
        "S3": {"revenue_shock": float(sc["revenue_shock"])},
        "S4": {"supplier_squeeze_days": float(sc["supplier_squeeze_days"])},
        "S5": {
            "delay_shift_days": float(sc["severe_delay_shift_days"]),
            "top_n_slip": int(sc["top_n_slip"]),
            "top_slip_days": float(sc["top_n_slip_days"]),
            "supplier_squeeze_days": float(sc["supplier_squeeze_days"]),
        },
    }
    return [Scenario(k, n[k], d[k], ov[k], is_baseline=(k == "S0")) for k in ov]


def lever_set(cfg) -> list[Scenario]:
    """Levers applied on top of S5 (their overrides are merged into S5's)."""
    sc = cfg.raw["scenario"]
    lv = cfg.raw["levers"]
    l1 = {
        "collections_speedup": float(sc["lever_collections_speedup"]),
        "collections_discount": float(sc["lever_collections_discount"]),
    }
    l2 = {"defer_capex": float(sc["lever_capex_deferral"])}
    l3 = {"payables_stretch_days": float(sc["lever_payables_stretch_days"])}
    parts = {"L1": l1, "L2": l2, "L3": l3, "L4": {**l1, **l2, **l3}}
    return [Scenario(k, lv[k]["name"], lv[k]["description"], parts[k]) for k in parts]


def run_params(base: dict, scenario: Scenario, lever: Scenario | None = None) -> dict:
    p = apply_overrides(base, scenario)
    return apply_overrides(p, Scenario("lever", "", "", lever.overrides)) if lever else p


def run_one(simulator, params: dict, n: int, seed: int):
    """n replications through `replicate`; returns the minimum cash samples and the cash paths."""
    paths, receipts = [], []

    def run(rng: np.random.Generator) -> float:
        out = simulator.simulate(params, rng)
        paths.append(out["closing"])
        receipts.append(out["receipts"])
        return float(out["closing"].min())

    mins = replicate(run, n, seed, label=SEED_LABEL)
    return mins, np.array(paths), np.array(receipts)


def kpi_samples(mins, paths, receipts, policy: float) -> dict[str, np.ndarray]:
    return {
        "min_cash": mins,
        "end_cash": paths[:, -1],
        "funding_gap": np.maximum(0.0, policy - mins),
        "weeks_below_policy": (paths < policy).sum(axis=1).astype(float),
        "breach_frequency": (mins < policy).astype(float),
        "receipts": receipts,
    }


def _stat_row(run_key, kpi, x, tail) -> dict:
    s = summarize(x)
    return {
        "run_key": run_key, "kpi_key": kpi, "n": s.n, "mean": s.mean, "std": s.std,
        "ci_low": s.ci_low, "ci_high": s.ci_high,
        "p05": float(np.quantile(x, 0.05)), "p50": float(np.quantile(x, 0.5)), "p95": float(np.quantile(x, 0.95)),
    }  # fmt: skip


def run_all(prep, cfg, n: int | None = None) -> dict[str, pd.DataFrame]:
    """All stress scenarios, levers and sweeps from the forward origin (the Monday after the history)."""
    sc = cfg.raw["scenario"]
    n = int(n or sc["replications"])
    seed = int(cfg.seed + sc["seed_step"])
    st = fc.build_state(prep, prep.n_weeks)
    sm = sim.Simulator(st, cfg)
    policy = prep.min_cash
    tail = sc["tail"]
    scenarios, levers = scenario_set(cfg), lever_set(cfg)
    s5 = next(s for s in scenarios if s.key == "S5")
    runs: dict[str, dict] = {}
    for s in scenarios:
        runs[s.key] = {
            "scn": s,
            "base": "S0",
            "type": "stress",
            "params": run_params(sim.BASE_PARAMS, s),
        }
    for lv in levers:
        key = f"S5+{lv.key}"
        runs[key] = {
            "scn": Scenario(key, f"S5 + {lv.name}", lv.description, lv.overrides),
            "base": "S5", "type": "lever", "params": run_params(sim.BASE_PARAMS, s5, lv),
        }  # fmt: skip
    samples: dict[str, dict[str, np.ndarray]] = {}
    path_rows, kpi_rows, def_rows = [], [], []
    week0 = prep.start + pd.Timedelta(days=7 * prep.n_weeks)
    for key, r in runs.items():
        mins, paths, rec = run_one(sm, r["params"], n, seed)
        k = kpi_samples(mins, paths, rec, policy)
        k["liquidity_at_risk"] = np.full(n, mins.mean() - percentile_at_risk(mins, tail))
        samples[key] = k
        for kk, x in k.items():
            row = _stat_row(key, kk, x, tail)
            if kk == "liquidity_at_risk":  # one value per run, no sampling interval
                row.update(
                    std=np.nan, ci_low=np.nan, ci_high=np.nan, p05=np.nan, p50=np.nan, p95=np.nan
                )
            kpi_rows.append(row)
        qs = np.quantile(paths, sc["percentiles"], axis=0)
        for w in range(H):
            path_rows.append(
                {"run_key": key, "week_index": w + 1, "week_start": week0 + pd.Timedelta(days=7 * w),
                 "mean": float(paths[:, w].mean()), "p05": qs[0, w], "p25": qs[1, w], "p50": qs[2, w],
                 "p75": qs[3, w], "p95": qs[4, w]}
            )  # fmt: skip
        def_rows.append(
            {"run_key": key, "name": r["scn"].name, "description": r["scn"].description,
             "run_type": r["type"], "base_key": r["base"]}
        )  # fmt: skip
    delta_rows = []
    for key, r in runs.items():
        if key == "S0":
            continue
        for kk in KPIS:
            if kk == "liquidity_at_risk":
                d = float(samples[key][kk][0] - samples[r["base"]][kk][0])
                delta_rows.append(
                    {
                        "run_key": key,
                        "base_key": r["base"],
                        "kpi_key": kk,
                        "delta": d,
                        "ci_low": np.nan,
                        "ci_high": np.nan,
                    }
                )
                continue
            diff = samples[key][kk] - samples[r["base"]][kk]
            s = summarize(diff)
            delta_rows.append(
                {
                    "run_key": key,
                    "base_key": r["base"],
                    "kpi_key": kk,
                    "delta": s.mean,
                    "ci_low": s.ci_low,
                    "ci_high": s.ci_high,
                }
            )
    # ---- sensitivity: one parameter at a time, fewer replications
    n_sens = max(30, n // 4)
    sens_rows = []
    sweeps = (
        ("delay_shift_days", "Collection delay (days later)", [0, 5, 10, 15, 20, 30]),
        ("supplier_squeeze_days", "Suppliers paid earlier (days)", [0, 5, 10, 15, 20, 30]),
        ("revenue_shock", "Invoicing change", [0.0, -0.05, -0.10, -0.15, -0.20, -0.30]),
    )
    for name, label, values in sweeps:
        for v in values:
            params = {**sim.BASE_PARAMS, name: float(v)}
            mins, paths_s, _ = run_one(sm, params, n_sens, seed)
            sens_rows.append(
                {"parameter": name, "parameter_label": label, "value": float(v), "n": n_sens,
                 "mean_min_cash": float(mins.mean()), "p05_min_cash": percentile_at_risk(mins, tail),
                 "mean_end_cash": float(paths_s[:, -1].mean()),
                 "mean_funding_gap": float(np.maximum(0.0, policy - mins).mean()),
                 "breach_frequency": float((mins < policy).mean())}
            )  # fmt: skip
    out = {
        "scenario_def": pd.DataFrame(def_rows),
        "scenario_kpi": pd.DataFrame(kpi_rows),
        "scenario_delta": pd.DataFrame(delta_rows),
        "scenario_path": pd.DataFrame(path_rows),
        "scenario_sensitivity": pd.DataFrame(sens_rows),
    }
    out["scenario_def"]["policy_min_cash"] = policy
    return {k: tag_origin(v, DataOrigin.SCENARIO) for k, v in out.items()}
