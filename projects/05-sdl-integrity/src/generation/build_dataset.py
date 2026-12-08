"""Generate, validate and write the SDL Integrity dataset.

Usage (from the repository root, venv active):
    python projects/05-sdl-integrity/src/generation/build_dataset.py --env dev
    python projects/05-sdl-integrity/src/generation/build_dataset.py --env demo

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


def _load_path(mod_name: str, path: Path):
    if mod_name in sys.modules:
        return sys.modules[mod_name]
    spec = importlib.util.spec_from_file_location(mod_name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load(name: str):
    return _load_path(f"sdl_integrity_{name}", HERE / f"{name}.py")


def load_project_config(env: str = "dev", seed: int | None = None):
    from sdl.synthetic_core import load_config

    overrides = {"generation": {"seed": seed}} if seed is not None else None
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
        overrides=overrides,
    )


def build_curated_layer(tables, cfg) -> dict:
    """Staging, three-way match, alerts R01 to R12 and their roll-ups, model features (DuckDB)."""
    cur = _load_path("sdl_integrity_curated", PROJECT / "src/transformations/curated.py")
    return cur.build_curated(tables, cfg)


def _write_analysis(env: str, qdir: Path, curated) -> None:
    """KPI reference values (the DAX parity target) and a snapshot by year."""
    kp = _load_path("sdl_integrity_kpis_build", PROJECT / "src/analytics/kpis.py")
    kp.compute_monthly(curated).to_csv(qdir / f"kpi_monthly_{env}.csv", float_format="%.6f")
    yearly = kp.compute_yearly(curated)
    yearly.to_csv(qdir / f"kpi_yearly_{env}.csv", float_format="%.6f")
    whole = kp.compute_all(curated)
    import pandas as pd

    pd.DataFrame([whole]).to_csv(qdir / f"kpi_window_{env}.csv", index=False, float_format="%.6f")
    kp.compute_by_category(curated).to_csv(
        qdir / f"kpi_by_category_{env}.csv", index=False, float_format="%.6f"
    )
    if "model_evaluation" in curated:
        kp.compute_models(curated).to_csv(
            qdir / f"kpi_models_{env}.csv", index=False, float_format="%.6f"
        )
    snap = [f"# SDL Integrity KPI snapshot ({env}), by year", "", "Synthetic data.", ""]
    snap += ["| KPI | " + " | ".join(str(y) for y in yearly.index) + " | Window |"]
    snap += ["|---|" + "---|" * (len(yearly.index) + 1)]
    snap += [
        f"| {k.name} | "
        + " | ".join(f"{yearly.loc[y, k.key]:,.4f}" for y in yearly.index)
        + f" | {whole[k.key]:,.4f} |"
        for k in kp.build_registry()
    ]
    (qdir / f"kpi_snapshot_{env}.md").write_text("\n".join(snap) + "\n", encoding="utf-8")


def _write_evaluation(env: str, out: Path, cfg, ra, info: dict) -> None:
    """Evaluation and scenario reports and CSVs (reports/evaluation)."""
    edir = PROJECT / "reports" / "evaluation" if out == PROJECT / "data" else out / "evaluation"
    edir.mkdir(parents=True, exist_ok=True)
    (edir / f"evaluation_{env}.md").write_text(
        ra.evaluation_markdown(env, cfg, info), encoding="utf-8"
    )
    info["evaluation"].to_csv(
        edir / f"model_evaluation_{env}.csv", index=False, float_format="%.6f"
    )
    info["rbc"].to_csv(edir / f"recall_by_class_{env}.csv", index=False, float_format="%.6f")
    info["prec"].to_csv(edir / f"rule_precision_{env}.csv", index=False, float_format="%.6f")
    info["summary"].to_csv(edir / f"scenario_kpi_{env}.csv", index=False, float_format="%.6f")
    info["deltas"].to_csv(edir / f"scenario_delta_{env}.csv", index=False, float_format="%.6f")
    md = ra.tri.report_markdown(env, cfg, info["summary"], info["deltas"])
    (edir / f"scenarios_{env}.md").write_text(md, encoding="utf-8")


def build(env: str = "dev", out: Path | None = None, seed: int | None = None):
    from sdl.synthetic_core import GenerationContext, write_result

    cfg = load_project_config(env, seed)
    result = _load("generator").IntegrityGenerator().run(GenerationContext.from_config(cfg))
    contracts = _load("contracts")
    report = contracts.validate_integrity_dataset(result.tables, result.ground_truth, cfg)
    curated = build_curated_layer(result.tables, cfg)
    report.extend(contracts.curated_checks(result.tables, curated, cfg))
    ra = _load_path("sdl_integrity_run_analytics", PROJECT / "src/analytics/run_analytics.py")
    analytic, info = ra.run_analytics(cfg, result.tables, curated, result.ground_truth)
    curated = {**curated, **analytic}
    for name, df in curated.items():
        result.provenance.add_table(name, df)
    out = out or PROJECT / "data"
    write_result(result, out)
    (out / "curated").mkdir(parents=True, exist_ok=True)
    for name, df in curated.items():
        df.to_parquet(out / "curated" / f"{name}.parquet", index=False)
    _write_evaluation(env, out, cfg, ra, info)
    qdir = PROJECT / "reports" / "quality" if out == PROJECT / "data" else out / "quality"
    qdir.mkdir(parents=True, exist_ok=True)
    (qdir / f"quality_report_{env}.json").write_text(report.to_json(), encoding="utf-8")
    (qdir / f"quality_report_{env}.md").write_text(report.to_markdown(), encoding="utf-8")
    _write_analysis(env, qdir, curated)
    return cfg, result, report, curated


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["dev", "demo", "stress"], default="dev")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()
    _, result, report, derived = build(args.env, seed=args.seed)
    for name, df in {**result.tables, **derived, **result.ground_truth}.items():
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
