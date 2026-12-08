"""Generate, validate and write the SDL Performance dataset.

Usage (from the repository root, venv active):
    python projects/04-sdl-performance/src/generation/build_dataset.py --env dev
    python projects/04-sdl-performance/src/generation/build_dataset.py --env demo

Exits non-zero if any error-level data-quality check fails. Output goes to the project's
git-ignored data/ folders; quality reports go to reports/quality/.
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ROOT = PROJECT.parents[1]


def _load(name: str):
    mod_name = f"sdl_performance_{name}"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def load_project_config(env: str = "dev", seed: int | None = None):
    from sdl.synthetic_core import load_config

    overrides = {"generation": {"seed": seed}} if seed is not None else None
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
        overrides=overrides,
    )


def _load_path(mod_name: str, path: Path):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def build_curated_layer(tables, cfg) -> dict:
    """pnl_month and product_segment_month (DuckDB) plus pvm_component (Python)."""
    curated = _load_path(
        "sdl_performance_curated", PROJECT / "src/transformations/curated.py"
    ).build_curated(tables, cfg)
    pvm = _load_path("sdl_performance_pvm", PROJECT / "src/analytics/pvm.py")
    curated["pvm_component"] = pvm.pvm_table(curated["product_segment_month"])
    return curated


def _write_analysis(env: str, qdir: Path, curated) -> None:
    """KPI reference values (the DAX parity target) and a whole-window snapshot."""
    import pandas as pd

    kp = _load_path("sdl_performance_kpis_build", PROJECT / "src/analytics/kpis.py")
    kp.compute_monthly(curated).to_csv(qdir / f"kpi_monthly_{env}.csv", float_format="%.6f")
    yearly = kp.compute_yearly(curated)
    yearly.to_csv(qdir / f"kpi_yearly_{env}.csv", float_format="%.6f")
    kp.compute_by_unit(curated).to_csv(
        qdir / f"kpi_yearly_by_unit_{env}.csv", index=False, float_format="%.6f"
    )
    seg = [
        {
            "segment_id": int(s),
            "fiscal_year": int(y),
            **kp.compute_all(curated, year=int(y), segment=int(s)),
        }
        for s in sorted(curated["product_segment_month"]["segment_id"].unique())
        for y in yearly.index
    ]
    pd.DataFrame(seg).to_csv(
        qdir / f"kpi_yearly_by_segment_{env}.csv", index=False, float_format="%.6f"
    )
    snap = [f"# SDL Performance KPI snapshot ({env}), by fiscal year", "", "Synthetic data.", ""]
    snap += ["| KPI | " + " | ".join(f"FY{y}" for y in yearly.index) + " |"]
    snap += ["|---|" + "---|" * len(yearly.index)]
    snap += [
        f"| {k.name} | " + " | ".join(f"{yearly.loc[y, k.key]:,.4f}" for y in yearly.index) + " |"
        for k in kp.build_registry()
    ]
    (qdir / f"kpi_snapshot_{env}.md").write_text("\n".join(snap) + "\n", encoding="utf-8")


def _write_evaluation(env: str, out: Path, cfg, ra, ev: dict) -> None:
    """Evaluation report and CSVs (reports/evaluation), and the scenario report."""
    sc = sys.modules["sdl_performance_scenarios"]
    edir = PROJECT / "reports" / "evaluation" if out == PROJECT / "data" else out / "evaluation"
    edir.mkdir(parents=True, exist_ok=True)
    (edir / f"evaluation_{env}.md").write_text(
        ra.evaluation_markdown(env, cfg, ev), encoding="utf-8"
    )
    ev["forecast"].to_csv(edir / f"forecast_eval_{env}.csv", index=False, float_format="%.6f")
    ev["elasticity"].to_csv(edir / f"elasticity_eval_{env}.csv", index=False, float_format="%.6f")
    ev["events"].to_csv(
        edir / f"event_attribution_eval_{env}.csv", index=False, float_format="%.6f"
    )
    s = ev["scenarios"]
    s["summary"].to_csv(edir / f"scenario_kpi_{env}.csv", index=False, float_format="%.6f")
    s["deltas"].to_csv(edir / f"scenario_delta_{env}.csv", index=False, float_format="%.6f")
    md = sc.report_markdown(env, cfg.raw, s["base"], s["summary"], s["deltas"])
    (edir / f"scenarios_{env}.md").write_text(md, encoding="utf-8")


def build(env: str = "dev", out: Path | None = None, seed: int | None = None):
    from sdl.synthetic_core import GenerationContext, write_result

    cfg = load_project_config(env, seed)
    result = _load("generator").PerformanceGenerator().run(GenerationContext.from_config(cfg))
    curated = build_curated_layer(result.tables, cfg)
    for name, df in curated.items():
        result.provenance.add_table(name, df)
    ra = _load_path("sdl_performance_run_analytics", PROJECT / "src/analytics/run_analytics.py")
    analytic, ev = ra.run_analytics(cfg, result.tables, curated, result.ground_truth)
    for name, df in analytic.items():
        result.provenance.add_table(name, df)
    contracts = _load("contracts")
    report = contracts.validate_performance_dataset(result.tables, cfg)
    report.extend(contracts.curated_checks(result.tables, curated, cfg))
    out = out or PROJECT / "data"
    write_result(result, out)
    (out / "curated").mkdir(parents=True, exist_ok=True)
    for name, df in {**curated, **analytic}.items():
        df.to_parquet(out / "curated" / f"{name}.parquet", index=False)
    _write_evaluation(env, out, cfg, ra, ev)
    qdir = PROJECT / "reports" / "quality" if out == PROJECT / "data" else out / "quality"
    qdir.mkdir(parents=True, exist_ok=True)
    (qdir / f"quality_report_{env}.json").write_text(report.to_json(), encoding="utf-8")
    (qdir / f"quality_report_{env}.md").write_text(report.to_markdown(), encoding="utf-8")
    _write_analysis(env, qdir, curated)
    return cfg, result, report, {**curated, **analytic}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["dev", "demo", "stress"], default="dev")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()
    _, result, report, curated = build(args.env, seed=args.seed)
    for name, df in {**result.tables, **curated, **result.ground_truth}.items():
        print(f"{name:26s} {len(df):>9,d} rows")
    print(
        f"quality: {'PASS' if report.passed else 'FAIL'} ({len(report.results)} checks, "
        f"{len(report.failures)} errors, {len(report.warnings)} warnings)"
    )
    for f in report.failures + report.warnings:
        print("  FAIL" if f in report.failures else "  WARN", f.table, f.name, f.message)
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
