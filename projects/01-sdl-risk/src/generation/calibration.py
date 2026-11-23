"""Calibration metrics and checks against calibration_targets.yaml (SDL Risk).

Plausibility checks for synthetic data, not statistical validation: they confirm the generator
produces a believable supplier base, and they make retuning an explicit, testable decision.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import yaml

TARGETS_PATH = Path(__file__).resolve().parents[2] / "calibration_targets.yaml"
OTD_TARGET_PCT = 95.0


def load_targets(
    path: str | Path = TARGETS_PATH, section: str = "targets"
) -> dict[str, tuple[float, float]]:
    """Enforced targets by default; section='informational_targets' for reported-only ones."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")).get(section, {})
    return {k: (float(v["min"]), float(v["max"])) for k, v in raw.items()}


def _shares(s: pd.Series, prefix: str, keys) -> dict[str, float]:
    vc = s.value_counts(normalize=True)
    return {f"{prefix}_{k}": float(vc.get(k, 0.0)) for k in keys}


def compute_metrics(
    tables: dict[str, pd.DataFrame],
    ground_truth: dict[str, pd.DataFrame],
    curated: dict[str, pd.DataFrame] | None = None,
) -> dict[str, float]:
    perf = tables["supplier_performance"]
    start = pd.to_datetime(perf["month_start"]).min()
    end_year_start = pd.to_datetime(perf["month_start"]).max() - pd.DateOffset(months=11)
    m: dict[str, float] = {}

    dd = tables["due_diligence_assessment"]
    done = dd[dd["completed_date"].notna()]
    m.update(_shares(done["risk_rating"], "dd_rating", ["low", "medium", "high"]))
    m["dd_conditional_share"] = float((done["outcome"] == "conditional").mean())

    au = tables["audit_event"]
    au = au[au["audit_date"] >= start]
    m.update(_shares(au["outcome"], "audit", ["pass", "minor", "major", "critical"]))

    f = tables["compliance_finding"]
    m.update(_shares(f["severity"], "finding", ["critical", "high", "medium", "low"]))
    old = f[f["identified_date"] < start]
    m["finding_never_closed_share"] = float(old["closed_date"].isna().mean()) if len(old) else 0.0

    po = tables["purchase_order"]
    delivered = po[po["delivered_date"].notna()]
    on_time = delivered["delivered_date"] <= delivered["due_date"]
    m["portfolio_otd_pct"] = float(on_time.mean() * 100)
    last12 = perf[pd.to_datetime(perf["month_start"]) >= end_year_start]
    agg = last12.groupby("supplier_id")[["on_time_po_count", "delivered_po_count"]].sum()
    agg = agg[agg["delivered_po_count"] > 0]
    otd = agg["on_time_po_count"] / agg["delivered_po_count"] * 100
    m["suppliers_below_otd_target_share"] = float((otd < OTD_TARGET_PCT).mean())

    m["reject_rate_mean"] = float(perf["reject_rate"].mean())
    latent = ground_truth["gt_supplier_profile"].set_index("supplier_id")["latent_risk_propensity"]
    sup_rej = perf.groupby("supplier_id")["reject_rate"].mean()
    m["reject_corr_with_latent"] = float(latent.corr(sup_rej.reindex(latent.index)))

    gta = ground_truth["gt_injected_anomaly"]
    m["point_anomaly_prevalence"] = float(
        (gta["anomaly_kind"] == "point").sum() / max(len(perf), 1)
    )

    if curated is not None and "risk_assessment" in curated:
        ra = curated["risk_assessment"]
        mature = ra[ra["history_months"] >= 12]
        # the targets describe the score against the cut-offs, so use the plain cut-off band; the
        # reported band (hysteresis, model v1.2) lags it and is path-dependent
        m.update(
            _shares(
                mature["band_raw" if "band_raw" in mature else "band"],
                "band",
                ["low", "medium", "high", "critical"],
            )
        )
    return m


def evaluate(metrics: dict[str, float], targets: dict[str, tuple[float, float]]):
    rows = []
    for name, (lo, hi) in targets.items():
        if name not in metrics:
            continue
        v = metrics[name]
        rows.append((name, v, lo, hi, bool(np.isfinite(v) and lo <= v <= hi)))
    return rows


def report(metrics: dict[str, float], path: str | Path = TARGETS_PATH):
    """(enforced rows, informational rows) for one set of metrics."""
    return (
        evaluate(metrics, load_targets(path, "targets")),
        evaluate(metrics, load_targets(path, "informational_targets")),
    )


def to_markdown(enforced, informational=(), title: str = "Calibration report") -> str:
    ok = all(r[4] for r in enforced)
    lines = [
        f"# {title}",
        "",
        f"**Status:** {'PASS' if ok else 'OUT OF RANGE'}  "
        f"({sum(r[4] for r in enforced)}/{len(enforced)} enforced targets in range)",
        "",
        "Targets are proposed plausibility ranges, not empirical benchmarks.",
        "",
        "| Metric | Value | Target min | Target max | In range |",
        "|---|---|---|---|---|",
    ]
    for name, v, lo, hi, good in enforced:
        lines.append(f"| {name} | {v:.4f} | {lo} | {hi} | {'yes' if good else 'NO'} |")
    if informational:
        lines += [
            "",
            "## Reported only (outputs of the score model, not enforced)",
            "",
            "| Metric | Value | Range | Within |",
            "|---|---|---|---|",
        ]
        for name, v, lo, hi, good in informational:
            lines.append(f"| {name} | {v:.4f} | {lo} to {hi} | {'yes' if good else 'no'} |")
    return "\n".join(lines) + "\n"
