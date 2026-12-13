"""Inventory scenarios for 2026 (hypothetical, data_origin = scenario).

Each scenario is a set of reorder points and order quantities for every position (policy.py),
simulated by simulator.py from parameters estimated on the history (forecast, supplier lead-time
statistics). Scenarios share random streams, so differences against the baseline are paired.
The cost-versus-service frontier sweeps one fill-rate target for all positions. Theoretical
savings (analytical, no simulation) are computed apart from the simulated impact.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from sdl.synthetic_core import SeedFactory

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def _load(name: str, path: Path):
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


sim = _load("sdl_inventory_simulator", HERE / "simulator.py")
pol = _load("sdl_inventory_policy", PROJECT / "src/analytics/policy.py")

KPIS = (
    "total_cost",
    "holding_cost",
    "ordering_cost",
    "lost_margin",
    "fill_rate",
    "stockout_frequency",
    "avg_inventory_value",
    "orders",
)
KPI_LABELS = {
    "total_cost": "Total cost (CU)",
    "holding_cost": "Holding cost (CU)",
    "ordering_cost": "Ordering cost (CU)",
    "lost_margin": "Lost margin (CU)",
    "fill_rate": "Fill rate",
    "stockout_frequency": "Stockout frequency",
    "avg_inventory_value": "Average inventory value (CU)",
    "orders": "Orders placed",
}
HIGHER_IS_BETTER = {"fill_rate": True}
SEGMENTS = ("all", "A", "B", "C")


def simulation_inputs(df: pd.DataFrame, order_fact: pd.DataFrame, cfg) -> dict:
    """Per-position arrays for the simulator from the position input frame (estimates only)."""
    last_day = order_fact["order_date"].max().normalize() + pd.Timedelta(days=0)
    open_ = order_fact[order_fact["status"] == "open"]
    pidx = pd.Index(df["position_id"]).get_indexer(open_["position_id"])
    keep = pidx >= 0
    # an open order arrives on its promised date (a planner's expectation), at least tomorrow
    day = np.maximum(1, (open_["promised_date"] - last_day).dt.days.to_numpy())
    pipeline = list(
        zip(
            day[keep].tolist(),
            pidx[keep].tolist(),
            open_["qty_ordered"].to_numpy()[keep].tolist(),
            strict=True,
        )
    )
    return {
        "mu_week": df["forecast_weekly"].to_numpy(dtype=float),
        "sd_week": df["error_sd_weekly"].to_numpy(dtype=float),
        "lt_mean": df["lead_time_mean_days"].to_numpy(dtype=float),
        "lt_sd": df["lead_time_sd_days"].to_numpy(dtype=float),
        "short_rate": df["short_rate"].to_numpy(dtype=float),
        "short_fill": df["short_fill"].to_numpy(dtype=float),
        "on_hand0": df["on_hand_end"].to_numpy(dtype=np.int64),
        "pipeline": pipeline,
    }


def kpi_rows(run: dict, df: pd.DataFrame, cfg) -> pd.DataFrame:
    """KPIs per replication for the whole portfolio and each ABC class (per-rep sums over positions)."""
    cost = df["unit_cost"].to_numpy(dtype=float)
    margin = (df["unit_price"] - df["unit_cost"]).to_numpy(dtype=float)
    h = df["holding_rate_total"].to_numpy(dtype=float)
    S = df["order_cost"].to_numpy(dtype=float)
    years = run["days"] / 364.0
    abc = df["abc_class"].to_numpy()
    weeks = run["days"] // 7
    rows = []
    for seg in SEGMENTS:
        m = np.ones(len(df), dtype=bool) if seg == "all" else abc == seg
        dem, ful = run["demand"][:, m].sum(1), run["fulfilled"][:, m].sum(1)
        inv = (run["inv_days"][:, m] * cost[m]).sum(1)
        hold = (run["inv_days"][:, m] * cost[m] * h[m]).sum(1) * years
        order = (run["orders"][:, m] * S[m]).sum(1)
        lost = ((run["demand"][:, m] - run["fulfilled"][:, m]) * margin[m]).sum(1)
        for rep in range(dem.shape[0]):
            rows.append(
                {
                    "rep": rep, "segment": seg,
                    "total_cost": hold[rep] + order[rep] + lost[rep], "holding_cost": hold[rep],
                    "ordering_cost": order[rep], "lost_margin": lost[rep],
                    "fill_rate": ful[rep] / dem[rep] if dem[rep] > 0 else np.nan,
                    "stockout_frequency": run["stockout_weeks"][rep, m].sum() / (m.sum() * weeks),
                    "avg_inventory_value": inv[rep], "orders": float(run["orders"][rep, m].sum()),
                }
            )  # fmt: skip
    return pd.DataFrame(rows)


def run_policy(df, inp, policies, key: str, cfg, seed: int, reps: int, lt_mult: float = 1.0):
    """Simulate one policy; the stream name is shared by all scenarios (common random numbers)."""
    sc = cfg.raw["scenario"]
    pdf = policies.set_index("position_id").loc[df["position_id"]]
    rng = SeedFactory(seed).rng("scenario_simulation")
    run = sim.simulate(
        inp,
        pdf["reorder_point"].to_numpy(),
        pdf["order_quantity"].to_numpy(),
        rng,
        reps,
        sc["horizon_days"],
        lt_mult,
    )
    # the non-negative stock and constraint invariants are the contract of the simulator
    assert run["min_on_hand"] >= 0
    assert (pdf["order_quantity"].to_numpy() >= df["moq_units"].to_numpy()).all()
    assert (pdf["order_quantity"].to_numpy() % df["order_multiple"].to_numpy() == 0).all()
    return run


def run_scenarios(df: pd.DataFrame, order_fact: pd.DataFrame, cfg):
    """All scenarios and the frontier: (runs, per-position means, policies, frontier)."""
    sc = cfg.raw["scenario"]
    seed = cfg.seed + int(sc["seed_step"])
    inp = simulation_inputs(df, order_fact, cfg)
    policies = pol.scenario_policies(df, cfg)
    runs, per_pos = [], {}
    for key, pdf in policies.items():
        lt_mult = 1.0 - sc["lead_time_reduction"] if key == "I5" else 1.0
        run = run_policy(df, inp, pdf, key, cfg, seed, sc["replications"], lt_mult)
        k = kpi_rows(run, df, cfg)
        k.insert(0, "scenario", key)
        runs.append(k)
        per_pos[key] = pd.DataFrame(
            {
                "position_id": df["position_id"].to_numpy(),
                "sim_demand": run["demand"].mean(0),
                "sim_fulfilled": run["fulfilled"].mean(0),
                "sim_avg_on_hand": run["inv_days"].mean(0),
            }
        )
    front = []
    f_reps = sc["frontier_replications"]
    points = [(f"T{round(t * 1000)}", t) for t in sc["frontier_targets"]]
    for key, t in [*points, ("CUR", None)]:
        pdf = policies["I1"] if t is None else pol.optimize(df, target=t)
        run = run_policy(df, inp, pdf, key, cfg, seed, f_reps)
        k = kpi_rows(run, df, cfg)
        k = k[k["segment"] == "all"].drop(columns=["segment", "rep"]).mean().to_frame().T
        k.insert(0, "target_fill_rate", np.nan if t is None else t)
        k.insert(0, "point_key", key)
        front.append(k)
    frontier = pd.concat(front, ignore_index=True)
    frontier["is_cost_minimum"] = (
        frontier["total_cost"] == frontier.loc[frontier["point_key"] != "CUR", "total_cost"].min()
    )
    return pd.concat(runs, ignore_index=True), per_pos, policies, frontier


def summarize(runs: pd.DataFrame) -> pd.DataFrame:
    """Mean, sd and 5th/95th percentile per scenario and KPI over the replications (whole portfolio)."""
    a = runs[runs["segment"] == "all"]
    rows = []
    for key, g in a.groupby("scenario"):
        for k in KPIS:
            x = g[k].to_numpy(dtype=float)
            rows.append(
                {
                    "scenario": key,
                    "kpi": k,
                    "mean": x.mean(),
                    "sd": x.std(ddof=1),
                    "p5": np.percentile(x, 5),
                    "p95": np.percentile(x, 95),
                }
            )
    return pd.DataFrame(rows)


def segment_summary(runs: pd.DataFrame) -> pd.DataFrame:
    """Mean KPIs per scenario and ABC class (where stock falls and where service moves)."""
    a = runs[runs["segment"] != "all"]
    cols = [
        "avg_inventory_value",
        "fill_rate",
        "total_cost",
        "stockout_frequency",
        "holding_cost",
        "lost_margin",
    ]
    return (
        a.groupby(["scenario", "segment"])[cols]
        .mean()
        .reset_index()
        .rename(columns={"segment": "abc_class"})
    )


def paired_deltas(runs: pd.DataFrame, cfg) -> pd.DataFrame:
    """Scenario minus baseline per replication: mean, 95% interval and share of replications better."""
    base = cfg.raw["scenario"]["baseline"]
    a = runs[runs["segment"] == "all"].set_index(["scenario", "rep"])
    rows = []
    for key in sorted(set(a.index.get_level_values(0)) - {base}):
        for k in KPIS:
            d = (a.loc[key, k] - a.loc[base, k]).to_numpy(dtype=float)
            n = len(d)
            se = d.std(ddof=1) / np.sqrt(n)
            t = stats.t.ppf(0.975, n - 1)
            better = (d > 0) if HIGHER_IS_BETTER.get(k) else (d < 0)
            rows.append(
                {
                    "scenario": key,
                    "kpi": k,
                    "mean_delta": d.mean(),
                    "ci_low": d.mean() - t * se,
                    "ci_high": d.mean() + t * se,
                    "share_better": better.mean(),
                }
            )
    return pd.DataFrame(rows)


def savings(df, policies, runs, cfg) -> pd.DataFrame:
    """Theoretical (analytical) savings and simulated impact against the baseline, kept apart.

    Positive = saving. Theoretical: average stock and holding cost from the textbook formulas, plus
    ordering cost D/Q x S; no stockout cost. Simulated: the paired change in simulated cost
    components; lost margin is part of the net."""
    base = cfg.raw["scenario"]["baseline"]
    sc = cfg.raw["scenario"]
    t0 = pol.theoretical_inventory(df, policies[base])
    rows = []
    for key, pdf in policies.items():
        if key == base:
            continue
        lt_mult = 1.0 - sc["lead_time_reduction"] if key == "I5" else 1.0
        t1 = pol.theoretical_inventory(df, pdf, lt_mult)
        rows.append(
            {
                "scenario": key, "basis": "theoretical", "inventory_reduction": t0["avg_inventory_value"].sum() - t1["avg_inventory_value"].sum(),
                "holding_saving": t0["holding_cost"].sum() - t1["holding_cost"].sum(), "ordering_saving": t0["ordering_cost"].sum() - t1["ordering_cost"].sum(),
                "lost_margin_saving": np.nan, "net_saving": np.nan, "net_ci_low": np.nan, "net_ci_high": np.nan,
            }
        )  # fmt: skip
        rows[-1]["net_saving"] = rows[-1]["holding_saving"] + rows[-1]["ordering_saving"]
    a = runs[runs["segment"] == "all"].set_index(["scenario", "rep"])
    for key in policies:
        if key == base:
            continue

        def delta(k, key=key):
            return (a.loc[base, k] - a.loc[key, k]).to_numpy(dtype=float)

        net = delta("total_cost")
        n = len(net)
        se = net.std(ddof=1) / np.sqrt(n)
        t = stats.t.ppf(0.975, n - 1)
        rows.append(
            {
                "scenario": key, "basis": "simulated", "inventory_reduction": delta("avg_inventory_value").mean(),
                "holding_saving": delta("holding_cost").mean(), "ordering_saving": delta("ordering_cost").mean(),
                "lost_margin_saving": delta("lost_margin").mean(), "net_saving": net.mean(),
                "net_ci_low": net.mean() - t * se, "net_ci_high": net.mean() + t * se,
            }
        )  # fmt: skip
    return pd.DataFrame(rows)


def service_by_policy(df: pd.DataFrame, per_pos: dict) -> pd.DataFrame:
    """Simulated fill rate against the business target, per scenario and service policy (demand-weighted),
    and the share of demand sitting in positions that miss their target."""
    rows = []
    for key, p in per_pos.items():
        m = df[["position_id", "policy_id", "target_fill_rate"]].merge(p, on="position_id")
        m = m[m["sim_demand"] > 0]
        fill = m["sim_fulfilled"] / m["sim_demand"]
        m = m.assign(below=(fill < m["target_fill_rate"]).astype(float) * m["sim_demand"])
        for pid, g in m.groupby("policy_id"):
            rows.append(
                {
                    "scenario": key, "policy_id": int(pid), "target_fill_rate": float(g["target_fill_rate"].iloc[0]),
                    "simulated_fill_rate": float(g["sim_fulfilled"].sum() / g["sim_demand"].sum()),
                    "demand_share_below_target": float(g["below"].sum() / g["sim_demand"].sum()),
                }
            )  # fmt: skip
    return pd.DataFrame(rows)
