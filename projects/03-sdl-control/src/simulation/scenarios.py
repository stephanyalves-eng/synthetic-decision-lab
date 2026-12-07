"""SDL Control scenarios: disruptions and a mitigation, run as replicated simulations.

Each run regenerates the network with the injected anomalies switched off and only the scenario's
disruptions on, then computes the KPIs of the whole window. Replication r uses the seed
`base + r * seed_step` for every scenario. Because the order streams diverge after the first
different draw, pairing is approximate, so differences are reported as the mean of the paired
differences with a t interval over the replications (not as exact common random numbers).
Everything here is `data_origin = scenario`: a hypothetical, not a forecast or an outcome.
"""

# ruff: noqa: E501  (long report strings and formulas)
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd

from sdl.scenario_engine import DataOrigin, Scenario, summarize, tag_origin

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ROOT = PROJECT.parents[1]

KEY_KPIS = [
    "otif_line",
    "on_time_rate",
    "supplier_fill_qty",
    "lead_time_days",
    "fill_rate_unit",
    "backorder_rate",
    "cancelled_rate",
    "stockout_rate",
    "days_of_supply",
    "inventory_turnover",
]


def _tag(df: pd.DataFrame) -> pd.DataFrame:
    """Tag as scenario output, keeping the scenario_key column the rows already carry."""
    keys = df["scenario_key"].copy()
    out = tag_origin(df, DataOrigin.SCENARIO)
    out["scenario_key"] = keys.to_numpy()
    return out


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
        _load("sdl_control_generator_sc", PROJECT / "src/generation/generator.py"),
        _load("sdl_control_curated_sc", PROJECT / "src/transformations/curated.py"),
        _load("sdl_control_kpis_sc", PROJECT / "src/analytics/kpis.py"),
    )


def base_config(env: str = "dev", overrides: dict | None = None):
    from sdl.synthetic_core import load_config

    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
        overrides=overrides,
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


def scenario_overrides(raw: dict, sc: Scenario, replication: int) -> dict:
    """Config overrides for one run: scale, seed, anomalies off, the scenario's disruptions."""
    runs = raw["scenario_runs"]
    start = int(runs["disruption_start_day"])
    disruptions = [{**d, "start_day": start} for d in sc.overrides.get("disruptions", [])]
    quiet = {k: {**v, "count": 0} for k, v in raw["control_anomalies"].items()}
    out = {
        "generation": {
            "scale": float(runs["scale"]),
            "seed": int(raw["generation"]["seed"]) + replication * int(runs["seed_step"]),
        },
        "control_anomalies": quiet,
        "scenario_disruptions": disruptions,
    }
    if "replenishment" in sc.overrides:
        out["replenishment"] = {**raw["replenishment"], **sc.overrides["replenishment"]}
    return out


def run_one(env: str, sc: Scenario, replication: int, raw: dict | None = None) -> dict:
    from sdl.synthetic_core import GenerationContext

    raw = raw or base_config(env).raw
    gen_mod, cur_mod, kp = _modules()
    cfg = base_config(env, scenario_overrides(raw, sc, replication))
    tables = gen_mod.ControlGenerator().run(GenerationContext.from_config(cfg)).tables
    curated = cur_mod.build_curated(tables, cfg)
    row = {
        "scenario_key": sc.key,
        "replication": replication,
        "seed": cfg.raw["generation"]["seed"],
    }
    row.update(kp.compute_all(curated))
    row["n_po_lines"] = int(len(tables["purchase_order_line"]))
    row["n_disruptions"] = int(len(sc.overrides.get("disruptions", [])))
    return row


def run_scenarios(
    env: str, replications: int | None = None, keys: list[str] | None = None
) -> pd.DataFrame:
    raw = base_config(env).raw
    reps = replications or int(raw["scenario_runs"]["replications"])
    rows = [
        run_one(env, sc, r, raw)
        for r in range(reps)
        for sc in load_scenarios(raw)
        if keys is None or sc.key in keys
    ]
    return _tag(pd.DataFrame(rows))


def summarize_runs(runs: pd.DataFrame, kpis: list[str] | None = None) -> pd.DataFrame:
    kpis = kpis or [k for k in KEY_KPIS if k in runs.columns]
    rows = []
    for key, g in runs.groupby("scenario_key"):
        for k in kpis:
            s = summarize(g[k].to_numpy(float))
            rows.append({"scenario_key": key, "kpi": k, "n": s.n, "mean": s.mean, "std": s.std,
                         "ci_low": s.ci_low, "ci_high": s.ci_high})  # fmt: skip
    return _tag(pd.DataFrame(rows))


def _pair(
    runs: pd.DataFrame, key: str, ref: str, kpis: list[str], label: str | None = None
) -> list[dict]:
    a = runs[runs["scenario_key"] == key].set_index("replication")
    b = runs[runs["scenario_key"] == ref].set_index("replication")
    common = a.index.intersection(b.index)
    rows = []
    for k in kpis:
        s = summarize((a.loc[common, k] - b.loc[common, k]).to_numpy(float))
        rows.append(
            {"scenario_key": label or key, "kpi": k, "n": s.n, "delta_mean": s.mean, "ci_low": s.ci_low,
             "ci_high": s.ci_high, "excludes_zero": bool(s.ci_low > 0 or s.ci_high < 0)}
        )  # fmt: skip
    return rows


def paired_deltas(
    runs: pd.DataFrame, baseline: str = "A", kpis: list[str] | None = None
) -> pd.DataFrame:
    """Scenario minus baseline per replication, then mean and t interval over replications.
    Also S4 minus S1 (key `S4_vs_S1`): the effect of the mitigation given the outage."""
    kpis = kpis or [k for k in KEY_KPIS if k in runs.columns]
    keys = sorted(set(runs["scenario_key"]) - {baseline})
    rows = [r for key in keys for r in _pair(runs, key, baseline, kpis)]
    if {"S1", "S4"} <= set(runs["scenario_key"]):
        rows += _pair(runs, "S4", "S1", kpis, "S4_vs_S1")
    out = pd.DataFrame(rows)
    base = runs[runs["scenario_key"] == baseline][kpis].mean()
    out["baseline_mean"] = out["kpi"].map(base).astype(float)
    return _tag(out)


def report_markdown(env: str, reps: int, scenarios, summary, deltas) -> str:
    names = {s.key: s for s in scenarios}
    cols = [("otif_line", "OTIF (line)", 100.0, "pp"), ("fill_rate_unit", "Fill rate", 100.0, "pp"),
            ("backorder_rate", "Backorder rate", 100.0, "pp"), ("cancelled_rate", "Cancelled rate", 100.0, "pp"),
            ("stockout_rate", "Stockout rate", 100.0, "pp"), ("days_of_supply", "Days of supply", 1.0, "d")]  # fmt: skip
    L = [
        f"# SDL Control scenario comparison ({env})",
        "",
        "Synthetic data and hypothetical scenarios (`data_origin = scenario`). Nothing here is a "
        "forecast or an outcome in a real network.",
        "",
        f"{reps} replications per scenario on a reduced network, 95% t intervals over replications. "
        "Differences are scenario minus baseline A, per replication; **bold** means the interval "
        "excludes zero. Pairing is approximate (see the module docstring), so a difference smaller "
        "than the interval is not evidence of an effect.",
        "",
        "## Scenarios",
        "",
        "| Key | Name | What changes |",
        "|---|---|---|",
    ]
    L += [f"| {s.key} | {s.name} | {s.description} |" for s in scenarios]
    a = summary[summary["scenario_key"] == "A"].set_index("kpi")
    L += [
        "",
        "## Baseline A (mean and 95% interval)",
        "",
        "| KPI | Mean | 95% interval |",
        "|---|---|---|",
    ]
    for k, label, scale, _ in cols:
        r = a.loc[k]
        L.append(
            f"| {label} | {r['mean'] * scale:.2f} | {r['ci_low'] * scale:.2f} to {r['ci_high'] * scale:.2f} |"
        )
    L += ["", "## Difference from baseline (mean, 95% interval)", ""]
    L += ["| Scenario | " + " | ".join(c[1] for c in cols) + " |", "|---|" + "---|" * len(cols)]
    names["S4_vs_S1"] = Scenario("S4_vs_S1", "S4 minus S1", "")
    order = [s.key for s in scenarios if not s.is_baseline] + (
        ["S4_vs_S1"] if "S4_vs_S1" in set(deltas["scenario_key"]) else []
    )
    for key in order:
        d = deltas[deltas["scenario_key"] == key].set_index("kpi")
        cells = []
        for k, _, scale, unit in cols:
            r = d.loc[k]
            txt = f"{r['delta_mean'] * scale:+.2f} {unit} ({r['ci_low'] * scale:+.2f} to {r['ci_high'] * scale:+.2f})"
            cells.append(f"**{txt}**" if r["excludes_zero"] else txt)
        L.append(f"| {key} {names[key].name} | " + " | ".join(cells) + " |")
    if {"S1", "S4"} <= set(deltas["scenario_key"]):
        f1 = deltas[(deltas["scenario_key"] == "S1") & (deltas["kpi"] == "fill_rate_unit")].iloc[0]
        f4 = deltas[
            (deltas["scenario_key"] == "S4_vs_S1") & (deltas["kpi"] == "fill_rate_unit")
        ].iloc[0]
        d4 = deltas[
            (deltas["scenario_key"] == "S4_vs_S1") & (deltas["kpi"] == "days_of_supply")
        ].iloc[0]
        L += [
            "",
            "## Reading",
            "",
            f"- Outage without mitigation (S1): fill rate {f1['delta_mean'] * 100:+.2f} pp "
            f"({f1['ci_low'] * 100:+.2f} to {f1['ci_high'] * 100:+.2f}).",
            f"- Mitigation given the outage (S4 minus S1): fill rate {f4['delta_mean'] * 100:+.2f} pp "
            f"({f4['ci_low'] * 100:+.2f} to {f4['ci_high'] * 100:+.2f}) at {d4['delta_mean']:+.2f} days of "
            "supply; the extra stock is an inventory cost that is not priced here, and S4 also differs "
            "from A by the safety-stock rule itself.",
            "- Effect sizes depend on the assumed outage length, the supplier choice and the safety-stock "
            "rule, not on observed behaviour.",
        ]
    return "\n".join(L) + "\n"


def write_outputs(env: str, runs, summary, deltas, out: Path | None = None) -> Path:
    out = out or PROJECT / "reports" / "evaluation"
    out.mkdir(parents=True, exist_ok=True)
    runs.to_csv(out / f"scenario_run_{env}.csv", index=False, float_format="%.6f")
    if out == PROJECT / "reports" / "evaluation":  # the Power BI model reads the parquet copies
        cur = PROJECT / "data" / "curated"
        cur.mkdir(parents=True, exist_ok=True)
        summary.to_parquet(cur / "scenario_kpi.parquet", index=False)
        deltas.to_parquet(cur / "scenario_delta.parquet", index=False)
    summary.to_csv(out / f"scenario_kpi_{env}.csv", index=False, float_format="%.6f")
    deltas.to_csv(out / f"scenario_delta_{env}.csv", index=False, float_format="%.6f")
    raw = base_config(env).raw
    reps = int(runs["replication"].nunique())
    md = report_markdown(env, reps, load_scenarios(raw), summary, deltas)
    (out / f"scenarios_{env}.md").write_text(md, encoding="utf-8")
    return out


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["dev", "demo"], default="demo")
    ap.add_argument("--replications", type=int, default=None)
    args = ap.parse_args()
    runs = run_scenarios(args.env, args.replications)
    summary = summarize_runs(runs)
    deltas = paired_deltas(runs)
    out = write_outputs(args.env, runs, summary, deltas)
    print(f"wrote scenario outputs to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
