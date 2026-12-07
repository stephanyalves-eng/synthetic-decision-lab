"""Generate, validate and write the SDL Flow dataset.

Usage (from the repository root, venv active):
    python projects/02-sdl-flow/src/generation/build_dataset.py --env dev
    python projects/02-sdl-flow/src/generation/build_dataset.py --env demo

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
    mod_name = f"sdl_flow_{name}"
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, HERE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _write_analysis(env, out, qdir, result, curated) -> None:
    """KPI reference values (the DAX parity target) and the bottleneck evaluation."""
    kp = _load_path("sdl_flow_kpis_build", PROJECT / "src/analytics/kpis.py")
    fa = _load_path("sdl_flow_analysis_build", PROJECT / "src/analytics/flow_analysis.py")
    monthly = kp.compute_monthly(curated)
    monthly.index.name = "year_month"
    monthly.to_csv(qdir / f"kpi_monthly_{env}.csv", float_format="%.6f")
    kp.compute_by(curated, "line").to_csv(
        qdir / f"kpi_monthly_by_line_{env}.csv", index=False, float_format="%.6f"
    )
    kp.compute_by(curated, "station").to_csv(
        qdir / f"kpi_monthly_by_station_{env}.csv", index=False, float_format="%.6f"
    )
    year = kp.compute_all(curated)
    snap = [f"# SDL Flow KPI snapshot ({env}), whole window", "", "Synthetic data.", ""]
    snap += ["| KPI | Value |", "|---|---|"]
    snap += [f"| {k.name} | {year[k.key]:,.4f} |" for k in kp.build_registry()]
    (qdir / f"kpi_snapshot_{env}.md").write_text("\n".join(snap) + "\n", encoding="utf-8")
    edir = PROJECT / "reports" / "evaluation" if out == PROJECT / "data" else out / "evaluation"
    edir.mkdir(parents=True, exist_ok=True)
    pareto = fa.loss_pareto(curated["machine_period"])
    pareto.to_csv(edir / f"loss_pareto_{env}.csv", float_format="%.6f")
    fa.station_flow_reference(curated, result.tables).to_csv(
        qdir / f"station_flow_{env}.csv", index=False, float_format="%.6f"
    )
    ev = fa.evaluate(curated, result.tables, result.ground_truth["gt_machine_profile"])
    (edir / f"bottleneck_{env}.md").write_text(fa.evaluation_markdown(ev, env), encoding="utf-8")


def build(env: str = "dev", out: Path | None = None, seed: int | None = None):
    from sdl.synthetic_core import GenerationContext, load_config, write_result

    overrides = {"generation": {"seed": seed}} if seed is not None else None
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
        overrides=overrides,
    )
    result = _load("generator").FlowGenerator().run(GenerationContext.from_config(cfg))
    curated = _load_path(
        "sdl_flow_curated", PROJECT / "src/transformations/curated.py"
    ).build_curated(result.tables)
    for name, df in curated.items():
        result.provenance.add_table(name, df)
    report = _load("contracts").validate_flow_dataset(result.tables, curated)
    out = out or PROJECT / "data"
    write_result(result, out)
    (out / "curated").mkdir(parents=True, exist_ok=True)
    for name, df in curated.items():
        df.to_parquet(out / "curated" / f"{name}.parquet", index=False)
    qdir = PROJECT / "reports" / "quality" if out == PROJECT / "data" else out / "quality"
    qdir.mkdir(parents=True, exist_ok=True)
    (qdir / f"quality_report_{env}.json").write_text(report.to_json(), encoding="utf-8")
    (qdir / f"quality_report_{env}.md").write_text(report.to_markdown(), encoding="utf-8")
    _write_analysis(env, out, qdir, result, curated)
    return cfg, result, report, curated


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["dev", "demo", "stress"], default="dev")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()
    _, result, report, curated = build(args.env, seed=args.seed)
    for name, df in {**result.tables, **curated, **result.ground_truth}.items():
        print(f"{name:24s} {len(df):>9,d} rows")
    print(
        f"quality: {'PASS' if report.passed else 'FAIL'} ({len(report.results)} checks, "
        f"{len(report.failures)} errors, {len(report.warnings)} warnings)"
    )
    for f in report.failures:
        print("  FAIL", f.table, f.name, f.message)
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
