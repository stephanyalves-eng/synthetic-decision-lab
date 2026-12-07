"""Generate, validate and write the SDL Control dataset.

Usage (from the repository root, venv active):
    python projects/03-sdl-control/src/generation/build_dataset.py --env dev
    python projects/03-sdl-control/src/generation/build_dataset.py --env demo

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
    mod_name = f"sdl_control_{name}"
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


def _compute_analytics(cfg, result, curated):
    """M4 analytical tables (tagged analytical_estimate) with their evaluation results."""
    ra = _load_path("sdl_control_run_analytics", PROJECT / "src/analytics/run_analytics.py")
    tables, ev = ra.run_analytics(cfg, result.tables, curated, result.ground_truth)
    for name, df in tables.items():
        result.provenance.add_table(name, df)
    return ra, tables, ev


def _write_analytics(env: str, out: Path, ra, tables: dict, ev: dict) -> None:
    for name, df in tables.items():
        df.to_parquet(out / "curated" / f"{name}.parquet", index=False)
    edir = PROJECT / "reports" / "evaluation" if out == PROJECT / "data" else out / "evaluation"
    edir.mkdir(parents=True, exist_ok=True)
    (edir / f"evaluation_{env}.md").write_text(ra.evaluation_markdown(env, ev), encoding="utf-8")
    ev["forecast"].to_csv(edir / f"forecast_eval_{env}.csv", index=False, float_format="%.6f")


def _write_analysis(env: str, out: Path, qdir: Path, curated) -> None:
    """KPI reference values (the DAX parity target) and the generated catalog."""
    kp = _load_path("sdl_control_kpis_build", PROJECT / "src/analytics/kpis.py")
    monthly = kp.compute_monthly(curated)
    monthly.index.name = "year_month"
    monthly.to_csv(qdir / f"kpi_monthly_{env}.csv", float_format="%.6f")
    for dim in ("warehouse", "category"):
        kp.compute_by(curated, dim).to_csv(
            qdir / f"kpi_monthly_by_{dim}_{env}.csv", index=False, float_format="%.6f"
        )
    year = kp.compute_all(curated)
    # whole-window values and a supplier sample (ids 1 to 20): more DAX parity targets
    import pandas as pd

    pd.DataFrame([year]).to_csv(qdir / f"kpi_whole_{env}.csv", index=False, float_format="%.6f")
    sups = sorted(curated["po_line_fact"]["supplier_id"].unique())[:20]
    pd.DataFrame(
        [{"supplier_id": int(s), **kp.compute_all(curated, supplier=int(s))} for s in sups]
    ).to_csv(qdir / f"kpi_by_supplier_sample_{env}.csv", index=False, float_format="%.6f")
    snap = [f"# SDL Control KPI snapshot ({env}), whole window", "", "Synthetic data.", ""]
    snap += ["| KPI | Value |", "|---|---|"]
    snap += [f"| {k.name} | {year[k.key]:,.4f} |" for k in kp.build_registry()]
    (qdir / f"kpi_snapshot_{env}.md").write_text("\n".join(snap) + "\n", encoding="utf-8")


def build(env: str = "dev", out: Path | None = None, seed: int | None = None):
    from sdl.synthetic_core import GenerationContext, load_config, write_result

    overrides = {"generation": {"seed": seed}} if seed is not None else None
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
        overrides=overrides,
    )
    result = _load("generator").ControlGenerator().run(GenerationContext.from_config(cfg))
    curated = _load_path(
        "sdl_control_curated", PROJECT / "src/transformations/curated.py"
    ).build_curated(result.tables, cfg)
    for name, df in curated.items():
        result.provenance.add_table(name, df)
    ra, analytic, ev = _compute_analytics(cfg, result, curated)
    contracts = _load("contracts")
    report = contracts.validate_control_dataset(result.tables, cfg)
    report.extend(contracts.curated_checks(result.tables, curated))
    out = out or PROJECT / "data"
    write_result(result, out)
    (out / "curated").mkdir(parents=True, exist_ok=True)
    for name, df in curated.items():
        df.to_parquet(out / "curated" / f"{name}.parquet", index=False)
    qdir = PROJECT / "reports" / "quality" if out == PROJECT / "data" else out / "quality"
    qdir.mkdir(parents=True, exist_ok=True)
    (qdir / f"quality_report_{env}.json").write_text(report.to_json(), encoding="utf-8")
    (qdir / f"quality_report_{env}.md").write_text(report.to_markdown(), encoding="utf-8")
    _write_analytics(env, out, ra, analytic, ev)
    _write_analysis(env, out, qdir, {**curated, **analytic})
    return cfg, result, report, {**curated, **analytic}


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
    for f in report.failures + report.warnings:
        print("  FAIL" if f in report.failures else "  WARN", f.table, f.name, f.message)
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
