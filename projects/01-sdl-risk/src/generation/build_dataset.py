"""Generate, validate and write the SDL Risk dataset.

Usage (from the repository root, venv active):
    python projects/01-sdl-risk/src/generation/build_dataset.py --env dev
    python projects/01-sdl-risk/src/generation/build_dataset.py --env demo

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


def _load_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _load(name: str):
    return _load_path(f"sdl_risk_{name}", HERE / f"{name}.py")


def build(env: str = "dev", out: Path | None = None, seed: int | None = None):
    from sdl.synthetic_core import GenerationContext, load_config, write_result

    overrides = {"generation": {"seed": seed}} if seed is not None else None
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
        overrides=overrides,
    )
    result = _load("generator").RiskGenerator().run(GenerationContext.from_config(cfg))

    # curated layer: month-end scores and reasons from the approved model (as-of reconstruction)
    scoring = _load_path("sdl_risk_transform", PROJECT / "src/transformations/risk_assessment.py")
    model = scoring.load_scoring().load_model(PROJECT / "risk_model.yaml")
    ra, reasons = scoring.build_risk_assessment(result.tables, model)
    curated = {"risk_assessment": ra, "risk_reason": reasons}
    for name, df in curated.items():
        result.provenance.add_table(name, df)

    report = _load("contracts").validate_risk_dataset({**result.tables, **curated})
    out = out or PROJECT / "data"
    write_result(result, out)
    (out / "curated").mkdir(parents=True, exist_ok=True)
    for name, df in curated.items():
        df.to_parquet(out / "curated" / f"{name}.parquet", index=False)
    qdir = PROJECT / "reports" / "quality" if out == PROJECT / "data" else out / "quality"
    qdir.mkdir(parents=True, exist_ok=True)
    (qdir / f"quality_report_{env}.json").write_text(report.to_json(), encoding="utf-8")
    (qdir / f"quality_report_{env}.md").write_text(report.to_markdown(), encoding="utf-8")
    # KPI reference values: monthly series (later the parity target for DAX) and a final snapshot
    kp = _load_path("sdl_risk_kpis_build", PROJECT / "src/analytics/kpis.py")
    monthly = kp.compute_monthly(result.tables, curated)
    monthly.index.name = "as_of_date"
    monthly.to_csv(qdir / f"kpi_monthly_{env}.csv", float_format="%.6f")
    last = monthly.index.max()
    mig = kp.migration_matrix(curated, last)
    snap = [f"# SDL Risk KPI snapshot ({env}), as of {last.date()}", "", "Synthetic data.", ""]
    snap += ["| KPI | Value |", "|---|---|"]
    snap += [f"| {k.name} | {monthly.loc[last, k.key]:,.4f} |" for k in kp.build_registry()]
    snap += ["", "Band migration over 12 months (rows: earlier band, columns: band now):", ""]
    snap += [
        "| from \\ to | " + " | ".join(mig.columns) + " |",
        "|---" * (len(mig.columns) + 1) + "|",
    ]
    snap += [f"| {i} | " + " | ".join(str(int(v)) for v in row) + " |" for i, row in mig.iterrows()]
    (qdir / f"kpi_snapshot_{env}.md").write_text("\n".join(snap) + "\n", encoding="utf-8")
    cal = _load("calibration")
    enforced, info = cal.report(cal.compute_metrics(result.tables, result.ground_truth, curated))
    (qdir / f"calibration_{env}.md").write_text(
        cal.to_markdown(enforced, info, f"SDL Risk calibration ({env})"), encoding="utf-8"
    )
    return cfg, result, report, curated


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", choices=["dev", "demo", "stress"], default="dev")
    ap.add_argument("--seed", type=int, default=None)
    args = ap.parse_args()
    _, result, report, curated = build(args.env, seed=args.seed)
    for name, df in {**result.tables, **curated, **result.ground_truth}.items():
        print(f"{name:28s} {len(df):>9,d} rows")
    print(
        f"quality: {'PASS' if report.passed else 'FAIL'} ({len(report.results)} checks, "
        f"{len(report.failures)} errors, {len(report.warnings)} warnings)"
    )
    return 0 if report.passed else 1


if __name__ == "__main__":
    sys.exit(main())
