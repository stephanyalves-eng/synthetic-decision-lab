"""Run scenarios A to F with replications and write tables and the comparison report.

Usage (repository root, venv active):
    python projects/02-sdl-flow/src/simulation/run_scenarios.py --env demo

Output: data/curated/scenario_{run,kpi,delta}.parquet (git-ignored) and
reports/evaluation/scenario_*_{env}.csv and scenarios_{env}.md. Everything is data_origin = scenario.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ROOT = PROJECT.parents[1]


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def baseline_vs_facts(cfg, sc, replicas: pd.DataFrame) -> pd.DataFrame:
    """Scenario A against the synthetic facts (which include injected anomalies)."""
    from sdl.synthetic_core import GenerationContext

    gen_mod, cur_mod, kp, _ = sc._modules()
    facts = gen_mod.FlowGenerator().run(GenerationContext.from_config(cfg)).tables
    fact_kpis = kp.compute_all(cur_mod.build_curated(facts))
    a = replicas[replicas["scenario_key"] == "A"]
    rows = []
    for kpi in sc.KEY_KPIS:
        if kpi in fact_kpis:
            rows.append({"kpi": kpi, "facts": fact_kpis[kpi], "scenario_A_mean": a[kpi].mean(),
                         "scenario_A_std": a[kpi].std(ddof=1)})  # fmt: skip
    out = pd.DataFrame(rows)
    out["difference_pct"] = (out["scenario_A_mean"] / out["facts"] - 1.0) * 100.0
    return out


def _d(deltas, key, kpi):
    r = deltas[(deltas["scenario_key"] == key) & (deltas["kpi"] == kpi)].iloc[0]
    return r["delta_mean"], r["ci_low"], r["ci_high"], bool(r["excludes_zero"])


def _decisions(deltas, names) -> list[str]:
    """Mechanical reading of the paired differences; lead time is the deciding metric because
    plant OEE falls when machines are added (more machines wait), so it cannot rank capacity."""
    out = []
    cap = {k: _d(deltas, k, "lead_time_hours") for k in ("D1", "D2", "D3")}
    best = min(cap, key=lambda k: cap[k][0])
    clear = [k for k in cap if cap[k][3] and cap[k][2] < 0]
    others = [k for k in cap if k != best]
    out.append(
        f"1. **Which station gets capacity.** Largest lead-time reduction: {best} "
        f"({names[best].name}), {cap[best][0]:+.1f} h (95% CI {cap[best][1]:+.1f} to {cap[best][2]:+.1f}). "
        + (
            "The other options "
            + ", ".join(f"{k} ({cap[k][0]:+.1f} h)" for k in others)
            + (
                " are not distinguishable from no change."
                if not any(k in clear for k in others)
                else " also improve lead time."
            )
        )
        + " Plant OEE falls in all three because the added machine waits for work; do not use OEE to rank capacity."
    )
    b, c = _d(deltas, "B", "lead_time_hours"), _d(deltas, "C", "lead_time_hours")
    overlap = not (b[2] < c[1] or c[2] < b[1])
    out.append(
        f"2. **Changeover or reliability.** Lead time: B {b[0]:+.1f} h (CI {b[1]:+.1f} to {b[2]:+.1f}), "
        f"C {c[0]:+.1f} h (CI {c[1]:+.1f} to {c[2]:+.1f}); the intervals "
        + (
            "overlap, so the data do not separate them."
            if overlap
            else "do not overlap, so the larger reduction is distinguishable."
        )
        + " The two interventions are not cost-equalised (halving setup versus halving failures and shortening repairs), so this compares the assumed sizes, not the investments."
    )
    e1, e2 = _d(deltas, "E1", "lead_time_hours"), _d(deltas, "E2", "lead_time_hours")
    out.append(
        f"3. **Operators.** A helper at ASSEMBLE (E1) changes lead time by {e1[0]:+.1f} h (CI {e1[1]:+.1f} to {e1[2]:+.1f}) "
        f"using +3 headcount; moving an operator off MACHINE to fund it (E2) changes it by {e2[0]:+.1f} h, because "
        "one operator cannot run both machines of the MACHINE station. The helper effect rests on an assumed gain per extra operator (helper_gain), not on data."
    )
    return out


def report_markdown(env, reps, scenarios, summary, deltas, calib, runs) -> str:
    names = {s.key: s for s in scenarios}
    key_rows = [
        ("oee", "OEE", "{:+.1f} pp", 100.0),
        ("throughput_per_line_hour", "Throughput (units per line-hour)", "{:+.1f}", 1.0),
        ("lead_time_hours", "Lead time (h)", "{:+.1f}", 1.0),
        ("wip_units", "WIP (units)", "{:+,.0f}", 1.0),
        ("on_time_rate", "On-time rate", "{:+.1f} pp", 100.0),
    ]
    L = [
        f"# SDL Flow scenario comparison ({env})",
        "",
        "Synthetic data and hypothetical scenarios (`data_origin = scenario`). Nothing here is a "
        "forecast or an outcome in a real plant.",
        "",
        f"{reps} replications per scenario, 12-month window, 95% t confidence intervals. "
        "Replication r uses the same demand and random streams in every scenario (paired). "
        "No anomalies are injected in scenario runs. Differences are scenario minus baseline A; "
        "**bold** means the interval excludes zero.",
        "",
        "## Scenarios",
        "",
        "| Key | Name | What changes |",
        "|---|---|---|",
    ]
    L += [f"| {s.key} | {s.name} | {s.description} |" for s in scenarios]
    A = summary[summary["scenario_key"] == "A"].set_index("kpi")
    L += ["", "## Baseline A (mean and 95% CI)", "", "| KPI | Mean | 95% CI |", "|---|---|---|"]
    for kpi, label, _, _ in key_rows:
        r = A.loc[kpi]
        L.append(f"| {label} | {r['mean']:.3f} | {r['ci_low']:.3f} to {r['ci_high']:.3f} |")
    L += ["", "## Difference from baseline (mean, 95% CI)", ""]
    L += ["| Scenario | " + " | ".join(k[1] for k in key_rows) + " | Unfinished orders |",
          "|---|" + "---|" * (len(key_rows) + 1)]  # fmt: skip
    for key in [s.key for s in scenarios if s.key != "A"]:
        d = deltas[deltas["scenario_key"] == key].set_index("kpi")
        cells = []
        for kpi, _, fmt, scale in key_rows:
            r = d.loc[kpi]
            txt = f"{fmt.format(r['delta_mean'] * scale)} ({r['ci_low'] * scale:+.1f} to {r['ci_high'] * scale:+.1f})"
            cells.append(f"**{txt}**" if r["excludes_zero"] else txt)
        u = d.loc["unfinished_order_share"]
        cells.append(f"{u['delta_mean'] * 100:+.1f} pp")
        L.append(f"| {key} {names[key].name} | " + " | ".join(cells) + " |")
    L += ["", "## What the numbers say about the three decisions", ""] + _decisions(deltas, names)
    L += ["", "## Baseline A against the synthetic facts", "",
          "The facts include injected anomalies, scenario A does not, so small differences are expected.",
          "", "| KPI | Facts | Scenario A mean | Difference |", "|---|---|---|---|"]  # fmt: skip
    for r in calib.itertuples():
        L.append(
            f"| {r.kpi} | {r.facts:.4f} | {r.scenario_A_mean:.4f} | {r.difference_pct:+.1f}% |"
        )
    checks = runs[runs["checks_passed"].notna()]
    L += ["", f"Event-log checks (contracts and reconciliation) on replication 0: "
          f"{int(checks['checks_passed'].sum())} of {len(checks)} scenarios pass.", ""]  # fmt: skip
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["dev", "demo", "stress"], default="demo")
    ap.add_argument("--reps", type=int, default=None)
    args = ap.parse_args()
    from sdl.synthetic_core import load_config

    cfg = load_config(
        ROOT / "configs/base.yaml",
        ROOT / f"configs/environments/{args.env}.yaml",
        PROJECT / "config.yaml",
    )
    sc = _load("sdl_flow_scenarios", HERE / "scenarios.py")
    sr = cfg.raw["scenario_runs"]
    reps = args.reps or int(sr["replications"][args.env])
    scenarios = sc.load_scenarios(cfg.raw)
    runs = sc.run_scenarios(cfg, reps)
    summary = sc.summarize_runs(runs, sr["confidence"])
    deltas = sc.paired_deltas(runs, sr["baseline"], sr["confidence"])
    calib = baseline_vs_facts(cfg, sc, runs)
    curated = PROJECT / "data" / "curated"
    curated.mkdir(parents=True, exist_ok=True)
    runs.to_parquet(curated / "scenario_run.parquet", index=False)
    summary.to_parquet(curated / "scenario_kpi.parquet", index=False)
    deltas.to_parquet(curated / "scenario_delta.parquet", index=False)
    edir = PROJECT / "reports" / "evaluation"
    edir.mkdir(parents=True, exist_ok=True)
    summary.to_csv(edir / f"scenario_kpi_{args.env}.csv", index=False, float_format="%.6f")
    deltas.to_csv(edir / f"scenario_delta_{args.env}.csv", index=False, float_format="%.6f")
    runs.drop(columns=["failed_checks"]).to_csv(
        edir / f"scenario_run_{args.env}.csv", index=False, float_format="%.6f"
    )
    (edir / f"scenarios_{args.env}.md").write_text(
        report_markdown(args.env, reps, scenarios, summary, deltas, calib, runs), encoding="utf-8"
    )
    print(f"{len(runs)} runs, {reps} replications, {len(scenarios)} scenarios")
    return 0


if __name__ == "__main__":
    sys.exit(main())
