"""SDL Risk generator calibration: enforced targets hold at demo scale across seeds."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import GenerationContext, load_config

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "01-sdl-risk"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


cal = _load("sdl_risk_calibration_t", PROJECT / "src" / "generation" / "calibration.py")
gen = _load("sdl_risk_generator_t", PROJECT / "src" / "generation" / "generator.py")


def _demo(seed: int):
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / "demo.yaml",
        PROJECT / "config.yaml",
        overrides={"generation": {"seed": seed}},
    )
    return gen.RiskGenerator().run(GenerationContext.from_config(cfg))


@pytest.mark.parametrize("seed", [20260101, 1, 2])
def test_enforced_calibration_targets_hold_at_demo_scale(seed):
    r = _demo(seed)
    enforced, _ = cal.report(cal.compute_metrics(r.tables, r.ground_truth))
    out = [(n, round(v, 4), lo, hi) for n, v, lo, hi, ok in enforced if not ok]
    assert not out, f"seed {seed}: out of range {out}"
    assert len(enforced) >= 18


def test_model_v1_1_band_shares_fall_inside_the_reported_ranges():
    """Guards the combination of model cut-offs (20/40/60) and generator calibration.

    The band ranges are informational targets; this test pins that the issued model meets them
    at 500-supplier scale, which is the reason v1.1 was issued.
    """
    tf = _load("sdl_risk_transform_cal", PROJECT / "src" / "transformations" / "risk_assessment.py")
    model = tf.load_scoring().load_model(PROJECT / "risk_model.yaml")
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        PROJECT / "config.yaml",
        overrides={"generation": {"scale": 0.25, "mode": "dev"}},
    )
    r = gen.RiskGenerator().run(GenerationContext.from_config(cfg))
    ra, _ = tf.build_risk_assessment(r.tables, model)
    assert ra["model_version"].eq("1.1").all()
    metrics = cal.compute_metrics(r.tables, r.ground_truth, {"risk_assessment": ra})
    _, info = cal.report(metrics)
    out = [(n, round(v, 4), lo, hi) for n, v, lo, hi, ok in info if not ok]
    assert len(info) == 4 and not out, f"band shares outside reported ranges: {out}"


def test_targets_file_is_well_formed():
    enforced = cal.load_targets()
    info = cal.load_targets(section="informational_targets")
    assert not set(enforced) & set(info)
    for lo, hi in {**enforced, **info}.values():
        assert 0 <= lo < hi
    assert {"band_low", "band_critical"} <= set(info)  # outputs are reported, never enforced


def test_metrics_are_computed_correctly_on_a_tiny_dataset():
    d = pd.Timestamp
    tables = {
        "supplier_performance": pd.DataFrame(
            {
                "supplier_id": [1, 1, 2, 2],
                "month_start": [d("2024-01-01"), d("2024-02-01")] * 2,
                "delivered_po_count": [10, 10, 10, 10],
                "on_time_po_count": [10, 10, 5, 5],
                "reject_rate": [0.01, 0.01, 0.03, 0.03],
            }
        ),
        "due_diligence_assessment": pd.DataFrame(
            {
                "completed_date": [d("2023-05-01")] * 4 + [pd.NaT],
                "risk_rating": ["low", "low", "medium", "high", None],
                "outcome": ["approved", "approved", "approved", "conditional", None],
            }
        ),
        "audit_event": pd.DataFrame(
            {
                "audit_date": [d("2023-06-01"), d("2024-01-15"), d("2024-01-20")],
                "outcome": ["critical", "pass", "major"],  # the 2023 audit is burn-in, excluded
            }
        ),
        "compliance_finding": pd.DataFrame(
            {
                "severity": ["high", "low", "low", "medium"],
                "identified_date": [
                    d("2023-06-01"),
                    d("2023-07-01"),
                    d("2024-01-20"),
                    d("2024-02-01"),
                ],
                "closed_date": [pd.NaT, d("2023-08-01"), d("2024-02-01"), pd.NaT],
            }
        ),
        "purchase_order": pd.DataFrame(
            {
                "delivered_date": [d("2024-01-10"), d("2024-01-20"), pd.NaT],
                "due_date": [d("2024-01-15"), d("2024-01-15"), d("2024-01-15")],
            }
        ),
    }
    gt = {
        "gt_supplier_profile": pd.DataFrame(
            {"supplier_id": [1, 2], "latent_risk_propensity": [0.1, 0.5]}
        ),
        "gt_injected_anomaly": pd.DataFrame({"anomaly_kind": ["point"]}),
    }
    m = cal.compute_metrics(tables, gt)
    assert m["dd_rating_low"] == 0.5 and m["dd_rating_high"] == 0.25
    assert m["dd_conditional_share"] == 0.25
    assert m["audit_pass"] == 0.5 and m["audit_major"] == 0.5 and m["audit_critical"] == 0
    assert m["finding_low"] == 0.5 and m["finding_critical"] == 0
    assert m["finding_never_closed_share"] == 0.5  # 1 of the 2 pre-window findings is still open
    assert m["portfolio_otd_pct"] == 50.0  # undelivered PO excluded
    assert m["suppliers_below_otd_target_share"] == 0.5  # supplier 2 is at 50%
    assert m["reject_rate_mean"] == pytest.approx(0.02)
    assert m["reject_corr_with_latent"] == pytest.approx(1.0)
    assert m["point_anomaly_prevalence"] == 0.25
