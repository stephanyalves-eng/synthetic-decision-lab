"""Explainable weighted supplier risk score (SDL Risk).

Pure and deterministic: the same signals and model always give the same score. Every score is
decomposed into per-dimension contributions that sum exactly to the final score, plus reason
codes. Synthetic scores are not regulatory findings.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DIMENSIONS = ("findings", "due_diligence", "audit_remediation", "operations", "inherent")


def load_model(path: str | Path) -> dict[str, Any]:
    model = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    validate_model(model)
    return model


def validate_model(model: dict[str, Any]) -> None:
    w = model["weights"]
    if set(w) != set(DIMENSIONS):
        raise ValueError(f"weights must cover exactly {DIMENSIONS}")
    if abs(sum(w.values()) - 1.0) > 1e-9:
        raise ValueError(f"weights must sum to 1.0, got {sum(w.values())}")
    for key in ("audit_remediation", "operations", "inherent"):
        if abs(sum(model[key]["mix"].values()) - 1.0) > 1e-9:
            raise ValueError(f"{key}.mix must sum to 1.0")
    b = model["bands"]
    if not b["low"] < b["medium"] < b["high"] < b["critical"]:
        raise ValueError("band bounds must be strictly increasing")
    if float(model.get("band_hysteresis_points", 0)) < 0:
        raise ValueError("band_hysteresis_points must be zero or positive")


@dataclass(frozen=True)
class SupplierSignals:
    """Inputs as of one date. None means 'not known' where stated."""

    open_findings: tuple[tuple[str, int], ...] = ()  # (severity, age_days)
    closed_recent_findings: tuple[str, ...] = ()  # severities closed inside the lookback
    dd_status: str = "never"  # approved|conditional|expired|never
    dd_days_overdue: int = 0
    dd_rating: str | None = None  # low|medium|high
    last_audit_outcome: str | None = None  # pass|minor|major|critical|None (no audit)
    overdue_corrective_actions: int = 0
    otd_pct: float | None = None
    reject_rate: float | None = None
    country_tier: int = 1
    category_tier: int = 1


@dataclass(frozen=True)
class ReasonCode:
    code: str
    dimension: str
    detail: str


@dataclass
class ScoreResult:
    score: float
    band: str
    subscores: dict[str, float]
    contributions: dict[str, float]  # weight x subscore; sums to pre-override score
    override_uplift: float = 0.0
    reasons: list[ReasonCode] = field(default_factory=list)
    model_version: str = ""

    @property
    def override_applied(self) -> bool:
        return self.override_uplift > 0


def _clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))


def _findings(s: SupplierSignals, m: dict[str, Any], reasons: list[ReasonCode]) -> float:
    c = m["findings"]
    total = 0.0
    for severity, age in s.open_findings:
        uplift = 1 + c["age_uplift_max"] * min(age / c["age_full_days"], 1.0)
        total += c["severity_points"][severity] * uplift
    for severity in s.closed_recent_findings:
        total += c["severity_points"][severity] * c["closed_recent_factor"]
    sevs = {sev for sev, _ in s.open_findings}
    for sev, code in (("critical", "FND-CRIT-OPEN"), ("high", "FND-HIGH-OPEN")):
        if sev in sevs:
            n = sum(1 for x, _ in s.open_findings if x == sev)
            reasons.append(ReasonCode(code, "findings", f"{n} open {sev} finding(s)"))
    if any(age >= 90 for _, age in s.open_findings):
        reasons.append(ReasonCode("FND-AGED", "findings", "open finding aged 90 days or more"))
    return _clamp(total)


def _due_diligence(s: SupplierSignals, m: dict[str, Any], reasons: list[ReasonCode]) -> float:
    c = m["due_diligence"]
    status_pts = float(c["status_points"][s.dd_status])
    if s.dd_status == "expired":
        status_pts += c["overdue_extra_max"] * min(s.dd_days_overdue / c["overdue_full_days"], 1.0)
    rating_pts = float(c["rating_points"][s.dd_rating]) if s.dd_rating else 0.0
    codes = {"never": "DD-NEVER", "expired": "DD-EXPIRED", "conditional": "DD-CONDITIONAL"}
    if s.dd_status in codes:
        reasons.append(ReasonCode(codes[s.dd_status], "due_diligence", f"status {s.dd_status}"))
    if s.dd_rating == "high":
        reasons.append(ReasonCode("DD-RATING-HIGH", "due_diligence", "assessment rated high risk"))
    return _clamp(max(status_pts, rating_pts))


def _audit(s: SupplierSignals, m: dict[str, Any], reasons: list[ReasonCode]) -> float:
    c = m["audit_remediation"]
    if s.last_audit_outcome is None:
        outcome = float(c["no_audit_points"])
        reasons.append(ReasonCode("AUD-NONE", "audit_remediation", "no audit in lookback"))
    else:
        outcome = float(c["outcome_points"][s.last_audit_outcome])
        if s.last_audit_outcome in ("major", "critical"):
            code = "AUD-" + s.last_audit_outcome.upper()
            reasons.append(
                ReasonCode(code, "audit_remediation", f"last audit {s.last_audit_outcome}")
            )
    ca = _clamp(c["overdue_action_points"] * s.overdue_corrective_actions)
    if s.overdue_corrective_actions:
        n = s.overdue_corrective_actions
        reasons.append(ReasonCode("CA-OVERDUE", "audit_remediation", f"{n} overdue action(s)"))
    return _clamp(c["mix"]["outcome"] * outcome + c["mix"]["corrective_actions"] * ca)


def _operations(s: SupplierSignals, m: dict[str, Any], reasons: list[ReasonCode]) -> float:
    c = m["operations"]
    if s.otd_pct is None:
        otd = float(c["missing_data_points"])
        reasons.append(ReasonCode("OPS-NO-DATA", "operations", "on-time delivery unknown"))
    else:
        span = c["otd_target_pct"] - c["otd_floor_pct"]
        otd = _clamp((c["otd_target_pct"] - s.otd_pct) / span * 100)
        if s.otd_pct < c["otd_target_pct"]:
            reasons.append(ReasonCode("OPS-OTD-LOW", "operations", f"OTD {s.otd_pct:.1f}%"))
    if s.reject_rate is None:
        quality = float(c["missing_data_points"])
        reasons.append(ReasonCode("OPS-NO-DATA", "operations", "reject rate unknown"))
    else:
        quality = _clamp(s.reject_rate / c["reject_rate_ceiling"] * 100)
        if quality >= 50:
            reasons.append(
                ReasonCode("OPS-QUALITY", "operations", f"reject rate {s.reject_rate:.1%}")
            )
    return _clamp(c["mix"]["otd"] * otd + c["mix"]["quality"] * quality)


def _inherent(s: SupplierSignals, m: dict[str, Any], reasons: list[ReasonCode]) -> float:
    c = m["inherent"]
    country = float(c["tier_points"][s.country_tier])
    category = float(c["tier_points"][s.category_tier])
    if s.country_tier >= 3:
        reasons.append(ReasonCode("INH-COUNTRY-HIGH", "inherent", f"country tier {s.country_tier}"))
    if s.category_tier >= 3:
        reasons.append(
            ReasonCode("INH-CATEGORY-HIGH", "inherent", f"category tier {s.category_tier}")
        )
    return _clamp(c["mix"]["country"] * country + c["mix"]["category"] * category)


def band_for(score: float, model: dict[str, Any]) -> str:
    b = model["bands"]
    for name in ("critical", "high", "medium", "low"):
        if score >= b[name]:
            return name
    return "low"


BAND_ORDER = ("low", "medium", "high", "critical")


def band_with_hysteresis(score: float, previous_band: str | None, model: dict[str, Any]) -> str:
    """Reported band: stays in the previous band until the score is clearly past a cut-off.

    The band moves up when the score is at least `band_hysteresis_points` above the cut-off that
    starts the next band, and moves down when it is more than that many points below the cut-off
    that starts the current band. With no previous band (first month) or a margin of 0 this is the
    plain cut-off band. Uses only the previous month's reported band, so it looks back, never ahead.
    """
    margin = float(model.get("band_hysteresis_points", 0))
    if previous_band is None or margin == 0:
        return band_for(score, model)
    cuts = [model["bands"][n] for n in BAND_ORDER[1:]]  # lower bounds of medium, high, critical
    i = BAND_ORDER.index(previous_band)
    while i < len(cuts) and score >= cuts[i] + margin:
        i += 1
    while i > 0 and score < cuts[i - 1] - margin:
        i -= 1
    return BAND_ORDER[i]


def score_supplier(signals: SupplierSignals, model: dict[str, Any]) -> ScoreResult:
    reasons: list[ReasonCode] = []
    subs = {
        "findings": _findings(signals, model, reasons),
        "due_diligence": _due_diligence(signals, model, reasons),
        "audit_remediation": _audit(signals, model, reasons),
        "operations": _operations(signals, model, reasons),
        "inherent": _inherent(signals, model, reasons),
    }
    contrib = {d: model["weights"][d] * subs[d] for d in DIMENSIONS}
    base = sum(contrib.values())
    uplift = 0.0
    ov = model["override"]
    severe = any(
        sev == "critical" and age > ov["critical_open_age_days"]
        for sev, age in signals.open_findings
    )
    if severe and base < ov["floor_score"]:
        uplift = ov["floor_score"] - base
        reasons.append(
            ReasonCode(
                "RC-OVR-1",
                "override",
                f"critical finding open > {ov['critical_open_age_days']} days",
            )
        )
    final = base + uplift
    return ScoreResult(
        score=final,
        band=band_for(final, model),
        subscores=subs,
        contributions=contrib,
        override_uplift=uplift,
        reasons=reasons,
        model_version=model["version"],
    )
