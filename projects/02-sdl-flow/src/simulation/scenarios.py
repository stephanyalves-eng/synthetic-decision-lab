"""SDL Flow scenario runs: what-if comparisons on the SimPy plant engine.

Each scenario is run for N replications. Replication r draws demand, failures, scrap and noise on
its own seed streams and is shared across scenarios (common random numbers), so a scenario is
compared with the baseline on the same demand draw. The plant itself (machine traits) is fixed.
Results are hypotheticals: `data_origin = scenario`, never mixed with the synthetic facts.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd

from sdl.scenario_engine import DataOrigin, Scenario, summarize, tag_origin

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
KEY_KPIS = (
    "unfinished_order_share",
    "oee", "availability", "throughput_per_line_hour", "lead_time_hours", "wip_units",
    "on_time_rate", "plan_adherence", "mtbf_hours", "avg_setup_minutes", "scrap_rate",
)  # fmt: skip


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _modules():
    return (
        _load("sdl_flow_generator_sc", PROJECT / "src/generation/generator.py"),
        _load("sdl_flow_curated_sc", PROJECT / "src/transformations/curated.py"),
        _load("sdl_flow_kpis_sc", PROJECT / "src/analytics/kpis.py"),
        _load("sdl_flow_contracts_sc", PROJECT / "src/generation/contracts.py"),
    )


def load_scenarios(raw: dict) -> list[Scenario]:
    base = raw["scenario_runs"]["baseline"]
    return [
        Scenario(
            key=k,
            name=v["name"],
            description=v["description"],
            overrides={x: y for x, y in v.items() if x not in ("name", "description")},
            is_baseline=(k == base),
        )
        for k, v in raw["scenarios"].items()
    ]


def run_one(cfg, scenario: Scenario, replication: int, validate: bool = False) -> dict:
    """KPIs of one scenario run (whole 12-month window). Optionally validates the event log."""
    gen_mod, cur_mod, kp, contracts = _modules()
    tables = gen_mod.FlowGenerator().simulate(cfg, replication, scenario.overrides)
    curated = cur_mod.build_curated(tables)
    row = {
        "scenario_key": scenario.key,
        "replication": replication,
        "seed_stream": f"replication:{replication}",
        **kp.compute_all(curated),
        # lead time only covers finished orders, so also report how many never finished
        "unfinished_order_share": float((curated["order_flow"]["status"] != "completed").mean()),
    }
    if validate:
        # scenario runs skip quality sampling; an empty table keeps every contract runnable
        tables.setdefault(
            "quality_inspection",
            pd.DataFrame(
                {
                    c: pd.Series(dtype="int64")
                    for c in ("inspection_id", "event_id", "inspected_qty", "defect_qty")
                }
            ),
        )
        report = contracts.validate_flow_dataset(tables, curated)
        row["checks_passed"] = bool(report.passed)
        row["failed_checks"] = "; ".join(f"{f.name}" for f in report.failures)
    return row


def run_scenarios(cfg, replications: int, keys: list[str] | None = None) -> pd.DataFrame:
    scenarios = [s for s in load_scenarios(cfg.raw) if keys is None or s.key in keys]
    rows = []
    for rep in range(replications):
        for sc in scenarios:
            rows.append(run_one(cfg, sc, rep, validate=(rep == 0)))
    runs = pd.DataFrame(rows)
    return (
        tag_origin(runs, DataOrigin.SCENARIO)
        .drop(columns="scenario_key")
        .assign(scenario_key=runs["scenario_key"])
    )


def _kpi_columns(runs: pd.DataFrame) -> list[str]:
    meta = {
        "scenario_key",
        "replication",
        "seed_stream",
        "checks_passed",
        "failed_checks",
        "data_origin",
    }
    return [c for c in runs.columns if c not in meta]


def summarize_runs(runs: pd.DataFrame, confidence: float = 0.95) -> pd.DataFrame:
    """Mean, standard deviation and t confidence interval per scenario and KPI."""
    rows = []
    for key, g in runs.groupby("scenario_key", sort=False):
        for kpi in _kpi_columns(runs):
            x = g[kpi].dropna().to_numpy(float)
            if len(x) < 2:
                continue
            s = summarize(x, confidence)
            rows.append(
                {"scenario_key": key, "kpi": kpi, "n": s.n, "mean": s.mean, "std": s.std,
                 "ci_low": s.ci_low, "ci_high": s.ci_high}
            )  # fmt: skip
    return (
        tag_origin(pd.DataFrame(rows), DataOrigin.SCENARIO)
        .drop(columns="scenario_key")
        .assign(scenario_key=lambda d: d.index.map(lambda i: rows[i]["scenario_key"]))
    )


def paired_deltas(
    runs: pd.DataFrame, baseline: str = "A", confidence: float = 0.95
) -> pd.DataFrame:
    """Scenario minus baseline on the same replication, with a CI of the mean difference."""
    base = runs[runs["scenario_key"] == baseline].set_index("replication")
    rows = []
    for key, g in runs[runs["scenario_key"] != baseline].groupby("scenario_key", sort=False):
        g = g.set_index("replication")
        common = g.index.intersection(base.index)
        for kpi in _kpi_columns(runs):
            d = (g.loc[common, kpi] - base.loc[common, kpi]).dropna().to_numpy(float)
            if len(d) < 2:
                continue
            s = summarize(d, confidence)
            rows.append(
                {"scenario_key": key, "kpi": kpi, "n": s.n, "delta_mean": s.mean,
                 "ci_low": s.ci_low, "ci_high": s.ci_high,
                 "excludes_zero": bool(s.ci_low > 0 or s.ci_high < 0),
                 "baseline_mean": float(base.loc[common, kpi].mean())}
            )  # fmt: skip
    out = pd.DataFrame(rows)
    out["delta_pct"] = out["delta_mean"] / out["baseline_mean"].abs() * 100.0
    return (
        tag_origin(out, DataOrigin.SCENARIO)
        .drop(columns="scenario_key")
        .assign(scenario_key=out["scenario_key"])
    )
