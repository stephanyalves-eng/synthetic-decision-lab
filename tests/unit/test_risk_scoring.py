"""SDL Risk score: hand-computed fixtures prove the model is reproducible and explainable."""

import importlib.util
import sys
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[2] / "projects" / "01-sdl-risk"
_spec = importlib.util.spec_from_file_location(
    "sdl_risk_scoring", PROJECT / "src" / "analytics" / "risk_scoring.py"
)
rs = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = rs  # dataclasses resolves the defining module through sys.modules
_spec.loader.exec_module(rs)

CLEAN = {
    "dd_status": "approved",
    "dd_rating": "low",
    "last_audit_outcome": "pass",
    "otd_pct": 96.0,
    "reject_rate": 0.0,
}


@pytest.fixture(scope="module")
def model():
    return rs.load_model(PROJECT / "risk_model.yaml")


def codes(result):
    return {r.code for r in result.reasons}


def test_model_file_is_valid(model):
    assert sum(model["weights"].values()) == pytest.approx(1.0)
    assert model["version"] == "1.2"
    assert model["band_hysteresis_points"] == 2
    assert model["bands"] == {"low": 0, "medium": 20, "high": 40, "critical": 60}


def test_v1_1_differs_from_archived_v1_0_only_in_bands_and_version():
    """v1.1 is a band-cut-off change only; weights, sub-score rules and the override are untouched."""
    model = rs.load_model(PROJECT / "model_history" / "risk_model_v1.1.yaml")
    assert model["version"] == "1.1"
    old = rs.load_model(PROJECT / "model_history" / "risk_model_v1.0.yaml")
    assert old["version"] == "1.0"
    assert old["bands"] == {"low": 0, "medium": 25, "high": 50, "critical": 75}
    same = {k for k in model if k not in ("version", "bands")}
    assert same == {k for k in old if k not in ("version", "bands")}
    assert all(model[k] == old[k] for k in same)


def test_v1_2_adds_only_band_hysteresis_to_v1_1(model):
    old = rs.load_model(PROJECT / "model_history" / "risk_model_v1.1.yaml")
    assert set(model) - set(old) == {"band_hysteresis_points"}
    same = {k for k in old if k != "version"}
    assert all(model[k] == old[k] for k in same)


@pytest.mark.parametrize(
    ("score", "previous", "expected"),
    [
        (41.0, "medium", "medium"),  # just over the 40 cut-off: not enough to move up
        (42.0, "medium", "high"),  # margin reached (cut-off + 2)
        (39.0, "high", "high"),  # just under 40: stays
        (37.9, "high", "medium"),  # more than 2 below 40: moves down
        (38.0, "high", "high"),  # exactly 2 below: stays
        (30.0, None, "medium"),  # first month: plain cut-off
        (75.0, "low", "critical"),  # a big jump moves several bands at once
        (5.0, "critical", "low"),
        (59.5, "high", "high"),
        (62.0, "high", "critical"),
        (19.0, "low", "low"),
        (21.5, "low", "low"),
        (22.0, "low", "medium"),
    ],
)
def test_band_hysteresis_rule(model, score, previous, expected):
    assert rs.band_with_hysteresis(score, previous, model) == expected


def test_hysteresis_off_equals_plain_bands(model):
    plain = {**model, "band_hysteresis_points": 0}
    for score in (0, 19.9, 20, 39.9, 40, 59.9, 60, 100):
        for prev in (None, "low", "medium", "high", "critical"):
            assert rs.band_with_hysteresis(score, prev, plain) == rs.band_for(score, plain)


def test_negative_hysteresis_is_rejected(model):
    with pytest.raises(ValueError, match="hysteresis"):
        rs.validate_model({**model, "band_hysteresis_points": -1})


def test_invalid_models_are_rejected(model):
    bad = {**model, "weights": {**model["weights"], "findings": 0.5}}
    with pytest.raises(ValueError):
        rs.validate_model(bad)
    bad_bands = {**model, "bands": {"low": 0, "medium": 60, "high": 50, "critical": 75}}
    with pytest.raises(ValueError):
        rs.validate_model(bad_bands)


def test_mixed_exposure_supplier_matches_hand_calculation(model):
    s = rs.SupplierSignals(
        open_findings=(("critical", 120), ("high", 30)),
        closed_recent_findings=("medium",),
        dd_status="expired",
        dd_days_overdue=45,
        dd_rating="medium",
        last_audit_outcome="major",
        overdue_corrective_actions=2,
        otd_pct=85.0,
        reject_rate=0.02,
        country_tier=3,
        category_tier=2,
    )
    r = rs.score_supplier(s, model)
    # findings: 40*(1+0.5*120/180) + 20*(1+0.5*30/180) + 8*0.25 = 53.333+21.667+2 = 77
    assert r.subscores["findings"] == pytest.approx(77.0)
    assert r.subscores["due_diligence"] == pytest.approx(80.0)  # 60 + 40*45/90
    assert r.subscores["audit_remediation"] == pytest.approx(62.0)  # 0.6*70 + 0.4*50
    assert r.subscores["operations"] == pytest.approx(40.0)  # 0.6*40 + 0.4*40
    assert r.subscores["inherent"] == pytest.approx(53.4)  # 0.6*67 + 0.4*33
    assert r.score == pytest.approx(65.51)
    assert r.band == "critical" and not r.override_applied  # 65.51 is Critical under 20/40/60
    assert sum(r.contributions.values()) == pytest.approx(r.score)
    assert {
        "FND-CRIT-OPEN",
        "FND-HIGH-OPEN",
        "FND-AGED",
        "DD-EXPIRED",
        "AUD-MAJOR",
        "CA-OVERDUE",
        "OPS-OTD-LOW",
        "INH-COUNTRY-HIGH",
    } <= codes(r)


def test_clean_supplier_scores_low(model):
    r = rs.score_supplier(
        rs.SupplierSignals(**{**CLEAN, "otd_pct": 97.0, "reject_rate": 0.01}), model
    )
    assert r.score == pytest.approx(1.2)  # only 0.15 * (0.4 * 20)
    assert r.band == "low" and not r.reasons


def test_override_floors_single_severe_finding_and_is_explained(model):
    s = rs.SupplierSignals(open_findings=(("critical", 100),), **CLEAN)
    r = rs.score_supplier(s, model)
    assert sum(r.contributions.values()) == pytest.approx(15.3333, abs=1e-3)
    assert r.score == pytest.approx(50.0) and r.band == "high" and r.override_applied
    assert "RC-OVR-1" in codes(r)
    assert sum(r.contributions.values()) + r.override_uplift == pytest.approx(r.score)


def test_override_not_triggered_for_young_critical_finding(model):
    r = rs.score_supplier(rs.SupplierSignals(open_findings=(("critical", 60),), **CLEAN), model)
    assert not r.override_applied and r.score < 50


def test_unknown_data_is_penalised_and_flagged_not_ignored(model):
    s = rs.SupplierSignals(
        dd_status="never", last_audit_outcome=None, otd_pct=None, reject_rate=None
    )
    r = rs.score_supplier(s, model)
    assert r.score == pytest.approx(32.3)  # 0.2*100 + 0.2*24 + 0.15*50
    assert r.band == "medium"
    assert {"DD-NEVER", "AUD-NONE", "OPS-NO-DATA"} <= codes(r)


def test_scoring_is_deterministic(model):
    s = rs.SupplierSignals(open_findings=(("high", 10),), **CLEAN)
    assert rs.score_supplier(s, model) == rs.score_supplier(s, model)


def test_adding_risk_never_lowers_the_score(model):
    base = rs.SupplierSignals(**CLEAN)
    previous = rs.score_supplier(base, model).score
    for sev in ("low", "medium", "high", "critical"):
        more = rs.SupplierSignals(open_findings=(("low", 10), (sev, 10)), **CLEAN)
        assert rs.score_supplier(more, model).score >= previous
    worse_ops = rs.SupplierSignals(**{**CLEAN, "otd_pct": 80.0})
    assert rs.score_supplier(worse_ops, model).score > previous


def test_scores_stay_within_scale(model):
    extreme = rs.SupplierSignals(
        open_findings=tuple(("critical", 400) for _ in range(20)),
        dd_status="expired",
        dd_days_overdue=999,
        dd_rating="high",
        last_audit_outcome="critical",
        overdue_corrective_actions=50,
        otd_pct=10.0,
        reject_rate=0.9,
        country_tier=4,
        category_tier=4,
    )
    r = rs.score_supplier(extreme, model)
    assert r.score == pytest.approx(100.0) and r.band == "critical"


@pytest.mark.parametrize(
    ("score", "band"),
    [
        (0, "low"),
        (19.99, "low"),
        (20, "medium"),
        (39.99, "medium"),
        (40, "high"),
        (59.99, "high"),
        (60, "critical"),
    ],
)
def test_band_boundaries(model, score, band):
    assert rs.band_for(score, model) == band
