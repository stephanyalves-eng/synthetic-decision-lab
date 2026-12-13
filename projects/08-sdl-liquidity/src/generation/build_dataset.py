"""Generate, validate and write the SDL Liquidity dataset.

Usage (from the repository root, venv active):
    python projects/08-sdl-liquidity/src/generation/build_dataset.py --env dev
    python projects/08-sdl-liquidity/src/generation/build_dataset.py --env demo

Exits non-zero if any error-level data-quality check fails. Output goes to the project's
git-ignored data/ folders; quality and evaluation reports go to reports/.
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
    return _load_path(f"sdl_liquidity_{name}", HERE / f"{name}.py")


def load_project_config(env: str = "dev", seed: int | None = None):
    from sdl.synthetic_core import load_config

    overrides = {"generation": {"seed": seed}} if seed is not None else None
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
        overrides=overrides,
    )


def generate(env: str = "dev", seed: int | None = None):
    """Config, generation result and quality report (no curated layer, nothing written)."""
    from sdl.synthetic_core import GenerationContext

    cfg = load_project_config(env, seed)
    result = _load("generator").LiquidityGenerator().run(GenerationContext.from_config(cfg))
    report = _load("contracts").validate_liquidity_dataset(result.tables, result.ground_truth, cfg)
    return cfg, result, report


def build_curated_layer(tables, cfg) -> dict:
    cur = _load_path("sdl_liquidity_curated", PROJECT / "src/transformations/curated.py")
    return cur.build_curated(tables, cfg)


def kpi_input(tables, curated, analytic) -> dict:
    """Curated facts plus the dimensions and forecast the KPI reference reads."""
    return {
        **curated,
        "dim_customer": tables["dim_customer"],
        "dim_supplier": tables["dim_supplier"],
        "dim_treasury_policy": tables["dim_treasury_policy"],
        "cash_forecast": analytic["cash_forecast"],
    }


def _write_analysis(env: str, qdir: Path, kin: dict) -> None:
    """KPI reference values (the DAX parity target) and a snapshot by year."""
    import pandas as pd

    kp = _load_path("sdl_liquidity_kpis_build", PROJECT / "src/analytics/kpis.py")
    kp.compute_monthly(kin).to_csv(qdir / f"kpi_monthly_{env}.csv", float_format="%.6f")
    yearly = kp.compute_yearly(kin)
    yearly.to_csv(qdir / f"kpi_yearly_{env}.csv", float_format="%.6f")
    whole = kp.compute_all(kin)
    pd.DataFrame([whole]).to_csv(qdir / f"kpi_window_{env}.csv", index=False, float_format="%.6f")
    for dim in ("segment", "region", "category"):
        kp.compute_by(kin, dim).to_csv(
            qdir / f"kpi_by_{dim}_{env}.csv", index=False, float_format="%.6f"
        )
    snap = [f"# SDL Liquidity KPI snapshot ({env}), by year", "", "Synthetic data.", ""]
    snap += ["| KPI | " + " | ".join(str(y) for y in yearly.index) + " | Whole history |"]
    snap += ["|---|" + "---|" * (len(yearly.index) + 1)]
    snap += [
        f"| {k.name} | "
        + " | ".join(f"{yearly.loc[y, k.key]:,.4f}" for y in yearly.index)
        + f" | {whole[k.key]:,.4f} |"
        for k in kp.build_registry()
    ]
    (qdir / f"kpi_snapshot_{env}.md").write_text("\n".join(snap) + "\n", encoding="utf-8")


def build(env: str = "dev", out: Path | None = None, seed: int | None = None):
    from sdl.scenario_engine import DataOrigin, tag_origin
    from sdl.synthetic_core import write_result

    cfg, result, report = generate(env, seed)
    curated = build_curated_layer(result.tables, cfg)
    report.extend(_load("contracts").curated_checks(result.tables, curated, cfg))
    ra = _load_path("sdl_liquidity_run_analytics", PROJECT / "src/analytics/run_analytics.py")
    analytic, info = ra.run_analytics(cfg, result.tables, curated, result.ground_truth)
    curated = {n: tag_origin(df, DataOrigin.SYNTHETIC_FACT) for n, df in curated.items()}
    kin = kpi_input(result.tables, curated, analytic)
    derived = {**curated, **analytic}
    for name, df in derived.items():
        result.provenance.add_table(name, df)
    out = out or PROJECT / "data"
    write_result(result, out)
    (out / "curated").mkdir(parents=True, exist_ok=True)
    for name, df in derived.items():
        df.to_parquet(out / "curated" / f"{name}.parquet", index=False)
    qdir = PROJECT / "reports" / "quality" if out == PROJECT / "data" else out / "quality"
    qdir.mkdir(parents=True, exist_ok=True)
    (qdir / f"quality_report_{env}.json").write_text(report.to_json(), encoding="utf-8")
    (qdir / f"quality_report_{env}.md").write_text(report.to_markdown(), encoding="utf-8")
    _write_analysis(env, qdir, kin)
    edir = PROJECT / "reports" / "evaluation" if out == PROJECT / "data" else out / "evaluation"
    ra.write_reports(env, edir, cfg, info, analytic)
    return cfg, result, report, derived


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
