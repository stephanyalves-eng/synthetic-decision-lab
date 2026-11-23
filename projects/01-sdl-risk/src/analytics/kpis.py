"""SDL Risk KPI registry: definitions and reference implementations.

Every KPI is computed AS OF a month-end date D using only information known on D, with the same
conventions as the risk_assessment transform (see docs/assumptions.md). The Python implementations
are the reference that the future DAX measures must reproduce (backlog: DAX parity).

Rates are fractions between 0 and 1 (format as % in reports). Scope: all suppliers in the
`supplier` table, because supplier status has no history and cannot be reconstructed as of D.
Synthetic data only; a risk band is not a regulatory finding.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry
from sdl.reporting_utils import kpi_catalog_markdown

BAND_ORDER = ["low", "medium", "high", "critical"]
HIGH_RISK_BANDS = ("high", "critical")
NAN = float("nan")


# --------------------------------------------------------------------------- helpers
def month_end(ts) -> pd.Timestamp:
    return pd.Timestamp(ts) + pd.offsets.MonthEnd(0)


def _scored(curated: dict[str, pd.DataFrame], d: pd.Timestamp) -> pd.DataFrame:
    ra = curated["risk_assessment"]
    out = ra[ra["as_of_date"] == d]
    if out.empty:
        raise ValueError(f"no risk_assessment rows for as-of date {d.date()}")
    return out


def dd_status(tables: dict[str, pd.DataFrame], d: pd.Timestamp) -> pd.Series:
    """Per supplier at D: 'current', 'expired' or 'never' (latest assessment completed by D)."""
    sup = tables["supplier"]["supplier_id"]
    dd = tables["due_diligence_assessment"]
    done = dd[dd["completed_date"].notna() & (dd["completed_date"] <= d)]
    last = done.sort_values("completed_date", kind="stable").groupby("supplier_id").tail(1)
    status = pd.Series("never", index=pd.Index(sup, name="supplier_id"), dtype=object)
    status.loc[last["supplier_id"].to_numpy()] = np.where(
        last["expiry_date"].to_numpy() >= np.datetime64(d), "current", "expired"
    )
    return status


def supplier_exposure(
    tables: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], d: pd.Timestamp
) -> pd.DataFrame:
    """Supplier-level trailing-12-month spend, score and risk-weighted exposure at D."""
    perf = tables["supplier_performance"]
    m_end = d.to_period("M").to_timestamp()
    m_start = m_end - pd.DateOffset(months=11)
    month = pd.to_datetime(perf["month_start"])
    spend = perf[(month >= m_start) & (month <= m_end)].groupby("supplier_id")["spend_usd"].sum()
    sc = _scored(curated, d).set_index("supplier_id")["score"]
    out = pd.DataFrame({"score": sc})
    out["spend_usd"] = spend.reindex(out.index).fillna(0.0)
    out["exposure_usd"] = out["spend_usd"] * out["score"] / 100.0
    return out


def migration_matrix(
    curated: dict[str, pd.DataFrame], d: pd.Timestamp, lookback_months: int = 12
) -> pd.DataFrame:
    """Counts of suppliers by band at the earlier date (rows) and at D (columns)."""
    d0 = month_end(d - pd.DateOffset(months=lookback_months))
    ra = curated["risk_assessment"]
    a = ra[ra["as_of_date"] == d0].set_index("supplier_id")["band"]
    b = ra[ra["as_of_date"] == d].set_index("supplier_id")["band"]
    both = a.index.intersection(b.index)
    mat = pd.crosstab(a.loc[both], b.loc[both])
    return mat.reindex(index=BAND_ORDER, columns=BAND_ORDER, fill_value=0)


# --------------------------------------------------------------------------- KPIs
def supplier_risk_score(tables, curated, d) -> float:
    return float(_scored(curated, d)["score"].mean())


def high_risk_supplier_pct(tables, curated, d) -> float:
    return float(_scored(curated, d)["band"].isin(HIGH_RISK_BANDS).mean())


def dd_completion_rate(tables, curated, d) -> float:
    dd = tables["due_diligence_assessment"]
    due = dd[(dd["due_date"] > d - pd.DateOffset(months=12)) & (dd["due_date"] <= d)]
    if due.empty:
        return NAN
    done = due["completed_date"].notna() & (due["completed_date"] <= d)
    return float(done.mean())


def overdue_dd_rate(tables, curated, d) -> float:
    return float((dd_status(tables, d) != "current").mean())


def critical_supplier_coverage(tables, curated, d) -> float:
    sup = tables["supplier"].set_index("supplier_id")
    critical = sup.index[sup["criticality_tier"] == "critical"]
    if len(critical) == 0:
        return NAN
    return float((dd_status(tables, d).reindex(critical) == "current").mean())


def open_critical_findings(tables, curated, d) -> float:
    f = tables["compliance_finding"]
    crit = (f["severity"] == "critical") & (f["identified_date"] <= d)
    still_open = f["closed_date"].isna() | (f["closed_date"] > d)
    return float((crit & still_open).sum())


def corrective_action_closure_days(tables, curated, d) -> float:
    a = tables["corrective_action"]
    closed = a[a["closed_date"].notna() & (a["closed_date"] <= d)]
    closed = closed[closed["closed_date"] > d - pd.DateOffset(months=12)]
    if closed.empty:
        return NAN
    return float((closed["closed_date"] - closed["opened_date"]).dt.days.mean())


def risk_weighted_exposure_usd(tables, curated, d) -> float:
    return float(supplier_exposure(tables, curated, d)["exposure_usd"].sum())


def risk_weighted_exposure_pct(tables, curated, d) -> float:
    e = supplier_exposure(tables, curated, d)
    total = e["spend_usd"].sum()
    return float(e["exposure_usd"].sum() / total) if total > 0 else NAN


def risk_migration_up_pct(tables, curated, d) -> float:
    d0 = month_end(d - pd.DateOffset(months=12))
    ra = curated["risk_assessment"]
    if not (ra["as_of_date"] == d0).any():
        return NAN
    a = ra[ra["as_of_date"] == d0].set_index("supplier_id")["band"].map(BAND_ORDER.index)
    b = ra[ra["as_of_date"] == d].set_index("supplier_id")["band"].map(BAND_ORDER.index)
    both = a.index.intersection(b.index)
    return float((b.loc[both] > a.loc[both]).mean())


def build_registry() -> KpiRegistry:
    r = KpiRegistry()
    add = r.register
    add(
        KpiDefinition(
            "supplier_risk_score",
            "Supplier Risk Score (average)",
            "Mean supplier risk score on the 0 to 100 scale (higher is riskier) from the approved "
            "weighted model, across all suppliers.",
            "mean(risk_assessment.score at D)",
            "supplier x month-end (portfolio value is the mean)",
            "score points",
            False,
            "Executive KPIs",
            "All suppliers scored at D. Early 2024 rows have partial operations history "
            "(history_months < 12); prefer 2025 for trends.",
            "Moves slowly; a supplier-level score is explained by five contributions and reason "
            "codes. Not spend-weighted (see risk_weighted_exposure_pct).",
            supplier_risk_score,
        )
    )
    add(
        KpiDefinition(
            "high_risk_supplier_pct",
            "High-Risk Supplier Percentage",
            "Share of suppliers whose band at D is High or Critical.",
            "count(band in {high, critical}) / count(scored suppliers)",
            "supplier x month-end",
            "ratio (0 to 1)",
            False,
            "Executive KPIs",
            "All suppliers scored at D, regardless of spend or criticality.",
            "Depends on the model's band cut-offs (v1.2: 40 and 60, with a 2-point hysteresis "
            "on the reported band); changes with a model version change. About 10% of "
            "suppliers on the demo data.",
            high_risk_supplier_pct,
        )
    )
    add(
        KpiDefinition(
            "dd_completion_rate",
            "Due Diligence Completion Rate",
            "Share of due diligence assessments that fell due in the 12 months to D and were "
            "completed on or before D.",
            "count(due_date in (D-12m, D] and completed_date <= D) / count(due_date in (D-12m, D])",
            "assessment",
            "ratio (0 to 1)",
            True,
            "Operational Performance",
            "Assessments by due date, trailing 12 months. Completion may be late.",
            "Counts late completions as complete. NaN when nothing fell due. Assessments due near "
            "D are naturally not yet complete.",
            dd_completion_rate,
        )
    )
    add(
        KpiDefinition(
            "overdue_dd_rate",
            "Overdue Due Diligence Rate",
            "Share of suppliers with no current due diligence at D: the latest completed "
            "assessment has expired, or none was ever completed.",
            "count(status in {expired, never}) / count(suppliers)",
            "supplier x month-end",
            "ratio (0 to 1)",
            False,
            "Operational Performance",
            "All suppliers. Current means latest assessment completed by D with expiry_date >= D.",
            "Matches the DD-EXPIRED and DD-NEVER reason codes exactly (tested). Includes suppliers "
            "never assessed.",
            overdue_dd_rate,
        )
    )
    add(
        KpiDefinition(
            "critical_supplier_coverage",
            "Critical Supplier Coverage",
            "Share of suppliers with criticality tier 'critical' that have a current due diligence "
            "at D.",
            "count(critical suppliers with status current) / count(critical suppliers)",
            "supplier x month-end",
            "ratio (0 to 1)",
            True,
            "Operational Performance",
            "Criticality tier is a supplier attribute, independent of risk score. Current as for "
            "overdue_dd_rate.",
            "Complement view of overdue_dd_rate restricted to critical suppliers. NaN if there are "
            "no critical suppliers.",
            critical_supplier_coverage,
        )
    )
    add(
        KpiDefinition(
            "open_critical_findings",
            "Open Critical Findings",
            "Number of findings of critical severity identified by D and not closed on or "
            "before D.",
            "count(severity = critical and identified <= D and (closed is null or closed > D))",
            "finding x month-end",
            "count",
            False,
            "Risk Metrics",
            "All suppliers. Findings closed after D count as open at D (as-of reconstruction).",
            "A count of findings, not suppliers; one supplier can hold several. Includes findings "
            "from burn-in months before 2024.",
            open_critical_findings,
        )
    )
    add(
        KpiDefinition(
            "ca_closure_days",
            "Corrective Action Closure Time",
            "Mean days from opening to closing for corrective actions closed in the 12 months "
            "to D.",
            "mean(closed_date - opened_date) for closed_date in (D-12m, D]",
            "corrective action",
            "days",
            False,
            "Operational Performance",
            "Only actions closed by D, trailing 12 months, by close date.",
            "Right-censored: actions still open are excluded, so it understates true time when a "
            "backlog is growing. NaN if none closed.",
            corrective_action_closure_days,
        )
    )
    add(
        KpiDefinition(
            "risk_weighted_exposure_usd",
            "Risk-Weighted Spend Exposure (USD)",
            "Trailing-12-month spend with each supplier multiplied by its risk score divided by "
            "100, summed over suppliers.",
            "sum(spend_12m x score / 100)",
            "supplier x month-end (portfolio value is the sum)",
            "USD",
            False,
            "Financial Metrics",
            "Spend from supplier_performance for the 12 months ending in D's month; fewer months "
            "early in the data.",
            "Supplier-level values add up to the portfolio value exactly (tested). It is a ranking "
            "measure, not an estimate of loss.",
            risk_weighted_exposure_usd,
        )
    )
    add(
        KpiDefinition(
            "risk_weighted_exposure_pct",
            "Risk-Weighted Exposure Rate",
            "Risk-weighted spend exposure divided by total trailing-12-month spend: the "
            "spend-weighted average score divided by 100.",
            "sum(spend_12m x score / 100) / sum(spend_12m)",
            "supplier x month-end (portfolio ratio)",
            "ratio (0 to 1)",
            False,
            "Financial Metrics",
            "As risk_weighted_exposure_usd.",
            "Lower than the simple average score when big suppliers are safer; higher when "
            "spend is concentrated in risky suppliers.",
            risk_weighted_exposure_pct,
        )
    )
    add(
        KpiDefinition(
            "risk_migration_up_pct",
            "Supplier Risk Migration (worsened)",
            "Share of suppliers whose band at D is higher than their band 12 months earlier.",
            "count(rank(band at D) > rank(band at D-12m)) / count(suppliers scored at both dates)",
            "supplier x month-end pair",
            "ratio (0 to 1)",
            False,
            "Risk Metrics",
            "Suppliers scored at both dates. The full transition matrix is migration_matrix().",
            "NaN when the earlier date is not scored (2024 as-of dates). Rises with band churn "
            "near "
            "cut-offs, so read it with the matrix.",
            risk_migration_up_pct,
        )
    )
    return r


def compute_all(tables, curated, d) -> dict[str, float]:
    d = month_end(d)
    return {k.key: k.compute(tables, curated, d) for k in build_registry()}


def compute_monthly(tables, curated) -> pd.DataFrame:
    """All KPIs for every scored month-end (rows = as-of dates)."""
    dates = sorted(curated["risk_assessment"]["as_of_date"].unique())
    return pd.DataFrame({pd.Timestamp(d): compute_all(tables, curated, d) for d in dates}).T


CATALOG_INTRO = (
    "Reference implementations are in `src/analytics/kpis.py` and are tested against "
    "hand-computed fixtures. All KPIs are as of a month-end date D and use only information "
    "known on D. Rates are fractions (0 to 1). Scope is all suppliers. The score model is v1.1 "
    "(see assumptions.md)."
)


def render_catalog() -> str:
    return kpi_catalog_markdown(build_registry(), "SDL Risk: KPI catalog", CATALOG_INTRO)


if (
    __name__ == "__main__"
):  # regenerate docs/kpi_catalog.md (a test fails if it drifts from the registry)
    from pathlib import Path

    out = Path(__file__).resolve().parents[2] / "docs" / "kpi_catalog.md"
    out.write_text(render_catalog(), encoding="utf-8")
    print(f"wrote {out}")
