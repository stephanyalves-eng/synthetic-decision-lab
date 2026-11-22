"""SDL Risk KPIs: hand-computed fixture, registry hygiene, and consistency with the score."""

import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

PROJECT = Path(__file__).resolve().parents[2] / "projects" / "01-sdl-risk"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


k = _load("sdl_risk_kpis_t", PROJECT / "src" / "analytics" / "kpis.py")
bd = _load("sdl_risk_build_k", PROJECT / "src" / "generation" / "build_dataset.py")
D = pd.Timestamp("2024-12-31")


def d(s):
    return pd.Timestamp(s)


def hand():
    tables = {
        "supplier": pd.DataFrame(
            {"supplier_id": [1, 2, 3], "criticality_tier": ["critical", "critical", "standard"]}
        ),
        "due_diligence_assessment": pd.DataFrame(
            {
                "supplier_id": [1, 2, 2],
                "due_date": [d("2024-03-01"), d("2023-11-01"), d("2024-11-01")],
                "completed_date": [d("2024-02-20"), d("2023-11-10"), pd.NaT],
                "expiry_date": [d("2025-02-20"), d("2024-11-10"), pd.NaT],
            }
        ),
        "compliance_finding": pd.DataFrame(
            {
                "severity": ["critical", "critical", "critical", "high", "critical"],
                "identified_date": [
                    d("2024-06-01"),
                    d("2024-05-01"),
                    d("2024-02-01"),
                    d("2024-07-01"),
                    d("2025-02-01"),
                ],
                "closed_date": [pd.NaT, d("2025-01-15"), d("2024-04-01"), pd.NaT, pd.NaT],
            }
        ),
        "corrective_action": pd.DataFrame(
            {
                "opened_date": [
                    d("2024-02-01"),
                    d("2024-03-01"),
                    d("2024-05-01"),
                    d("2023-10-01"),
                    d("2024-06-01"),
                    d("2023-01-01"),
                ],
                "closed_date": [
                    d("2024-02-11"),
                    d("2024-04-01"),
                    d("2025-01-15"),
                    d("2024-01-10"),
                    pd.NaT,
                    d("2023-06-01"),
                ],
            }
        ),
        "supplier_performance": pd.DataFrame(
            {
                "supplier_id": [1, 2, 3, 1],
                "month_start": [d("2024-06-01")] * 3 + [d("2023-12-01")],
                "spend_usd": [1000.0, 3000.0, 6000.0, 99999.0],
            }
        ),
    }
    curated = {
        "risk_assessment": pd.DataFrame(
            {
                "supplier_id": [1, 2, 3, 1, 2, 3],
                "as_of_date": [d("2023-12-31")] * 3 + [D] * 3,
                "score": [5.0, 25.0, 5.0, 30.0, 60.0, 10.0],
                "band": ["low", "medium", "low", "medium", "critical", "low"],
            }
        )
    }
    return tables, curated


# ---- hand-computed values ---------------------------------------------------------------------


def test_each_kpi_matches_its_hand_calculation():
    t, c = hand()
    got = k.compute_all(t, c, D)
    assert got["supplier_risk_score"] == pytest.approx(100 / 3)  # (30 + 60 + 10) / 3
    assert got["high_risk_supplier_pct"] == pytest.approx(1 / 3)  # only supplier 2 is critical
    assert got["dd_completion_rate"] == pytest.approx(0.5)  # 1 of 2 assessments due in window
    assert got["overdue_dd_rate"] == pytest.approx(2 / 3)  # supplier 2 expired, 3 never assessed
    assert got["critical_supplier_coverage"] == pytest.approx(0.5)  # 1 of 2 critical is current
    assert got["open_critical_findings"] == 2  # f1, and f2 closed only after D
    assert got["ca_closure_days"] == pytest.approx((10 + 31 + 101) / 3)
    assert got["risk_weighted_exposure_usd"] == pytest.approx(2700.0)  # 300 + 1800 + 600
    assert got["risk_weighted_exposure_pct"] == pytest.approx(0.27)  # 2700 / 10000
    assert got["risk_migration_up_pct"] == pytest.approx(2 / 3)  # suppliers 1 and 2 worsened


def test_events_after_the_as_of_date_are_ignored():
    t, c = hand()
    base = k.compute_all(t, c, D)
    t["compliance_finding"].loc[4, "severity"] = "low"  # the 2025 finding: irrelevant at D
    t["corrective_action"].loc[2, "closed_date"] = d("2025-06-01")  # closes later: still excluded
    assert k.compute_all(t, c, D) == base


def test_migration_matrix_counts_every_supplier_once():
    t, c = hand()
    m = k.migration_matrix(c, D)
    assert m.to_numpy().sum() == 3
    assert (
        m.loc["low", "medium"] == 1
        and m.loc["medium", "critical"] == 1
        and m.loc["low", "low"] == 1
    )


def test_undefined_values_are_nan_not_zero():
    t, c = hand()
    only_d = {"risk_assessment": c["risk_assessment"][c["risk_assessment"]["as_of_date"] == D]}
    assert math.isnan(k.risk_migration_up_pct(t, only_d, D))  # earlier date not scored
    t["supplier_performance"]["spend_usd"] = 0.0
    assert math.isnan(k.risk_weighted_exposure_pct(t, c, D))
    t["corrective_action"]["closed_date"] = pd.NaT
    assert math.isnan(k.corrective_action_closure_days(t, c, D))
    with pytest.raises(ValueError):
        k.supplier_risk_score(t, c, d("2024-06-30"))  # no scores at that date


def test_month_end_helper_handles_leap_february():
    assert k.month_end(d("2024-02-10")) == d("2024-02-29")
    assert k.month_end(d("2025-02-28") - pd.DateOffset(months=12)) == d("2024-02-29")


# ---- registry hygiene -------------------------------------------------------------------------


def test_registry_is_complete_documented_and_executable():
    reg = k.build_registry()
    assert len(reg) == 10
    assert reg.undocumented() == []
    folders = {x.display_folder for x in reg}
    assert folders <= {
        "Executive KPIs",
        "Operational Performance",
        "Financial Metrics",
        "Risk Metrics",
    }
    for kpi in reg:
        assert kpi.compute is not None and kpi.filters and kpi.behavior, kpi.key
        assert kpi.higher_is_better is not None, kpi.key


def test_blueprint_kpis_are_all_present():
    names = " ".join(x.name.lower() for x in k.build_registry())
    for needed in [
        "risk score",
        "high-risk supplier percentage",
        "due diligence completion",
        "overdue due diligence",
        "critical supplier coverage",
        "open critical findings",
        "corrective action closure",
        "risk-weighted spend exposure",
        "risk migration",
    ]:
        assert needed in names, needed


def test_published_catalog_matches_the_registry():
    doc = (PROJECT / "docs" / "kpi_catalog.md").read_text(encoding="utf-8")
    assert doc == k.render_catalog(), "run: python projects/01-sdl-risk/src/analytics/kpis.py"
    assert "Synthetic data" in doc and "SDL Risk" in doc


# ---- consistency with the generated data and the score ----------------------------------------


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    _, result, _, curated = bd.build("dev", out=tmp_path_factory.mktemp("kpi_dev"))
    return result.tables, curated


def test_kpis_agree_with_the_score_reason_codes(dev):
    t, c = dev
    day = d("2025-12-31")
    n = len(t["supplier"])
    rr = c["risk_reason"]
    at = rr[rr["as_of_date"] == day]
    overdue = at[at["code"].isin(["DD-EXPIRED", "DD-NEVER"])]["supplier_id"].nunique()
    assert k.overdue_dd_rate(t, c, day) == pytest.approx(overdue / n)
    with_crit = at[at["code"] == "FND-CRIT-OPEN"]["supplier_id"].nunique()
    assert k.open_critical_findings(t, c, day) >= with_crit
    assert (k.open_critical_findings(t, c, day) == 0) == (with_crit == 0)
    ra = c["risk_assessment"]
    ra = ra[ra["as_of_date"] == day]
    assert k.high_risk_supplier_pct(t, c, day) == pytest.approx(
        ra["band"].isin(["high", "critical"]).mean()
    )
    assert k.supplier_risk_score(t, c, day) == pytest.approx(ra["score"].mean())


def test_exposure_reconciles_from_supplier_to_portfolio(dev):
    t, c = dev
    day = d("2025-12-31")
    e = k.supplier_exposure(t, c, day)
    assert len(e) == len(t["supplier"])
    assert k.risk_weighted_exposure_usd(t, c, day) == pytest.approx(e["exposure_usd"].sum())
    window = t["supplier_performance"]
    window = window[pd.to_datetime(window["month_start"]) >= d("2025-01-01")]
    assert e["spend_usd"].sum() == pytest.approx(window["spend_usd"].sum())
    assert 0 <= k.risk_weighted_exposure_pct(t, c, day) <= 1


def test_monthly_series_covers_every_month_and_stays_in_range(dev):
    t, c = dev
    m = k.compute_monthly(t, c)
    assert len(m) == 24 and list(m.columns) == [x.key for x in k.build_registry()]
    rates = ["high_risk_supplier_pct", "overdue_dd_rate", "risk_weighted_exposure_pct"]
    assert m[rates].dropna().stack().between(0, 1).all()
    assert (m["open_critical_findings"] >= 0).all()
    assert m["risk_migration_up_pct"].iloc[:12].isna().all()  # needs a scored date 12 months back
    assert m["risk_migration_up_pct"].iloc[12:].notna().all()
    assert np.isfinite(m["supplier_risk_score"]).all()
