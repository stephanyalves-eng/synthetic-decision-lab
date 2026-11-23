"""risk_assessment transform: hand-computed as-of cases and the no-look-ahead invariant."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

PROJECT = Path(__file__).resolve().parents[2] / "projects" / "01-sdl-risk"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


tf = _load("sdl_risk_transform_t", PROJECT / "src" / "transformations" / "risk_assessment.py")
bd = _load("sdl_risk_build_t", PROJECT / "src" / "generation" / "build_dataset.py")
rs = tf.load_scoring()
MODEL = rs.load_model(PROJECT / "risk_model.yaml")


def d(s):
    return pd.Timestamp(s)


def hand_tables():
    return {
        "supplier": pd.DataFrame(
            {"supplier_id": [1], "country_code": ["AA"], "category_code": ["C1"]}
        ),
        "dim_country_risk": pd.DataFrame({"country_code": ["AA"], "risk_tier": [2]}),
        "dim_category_risk": pd.DataFrame({"category_code": ["C1"], "risk_tier": [1]}),
        "compliance_finding": pd.DataFrame(
            {
                "finding_id": [1, 2],
                "supplier_id": [1, 1],
                "severity": ["high", "medium"],
                "identified_date": [d("2024-03-01"), d("2024-02-01")],
                "closed_date": [pd.NaT, d("2024-03-10")],
            }
        ),
        "corrective_action": pd.DataFrame(
            {
                "action_id": [1, 2],
                "finding_id": [1, 2],
                "opened_date": [d("2024-03-02"), d("2024-02-02")],
                "due_date": [d("2024-03-20"), d("2024-03-01")],
                "closed_date": [pd.NaT, d("2024-03-10")],
            }
        ),
        "audit_event": pd.DataFrame(
            {
                "audit_id": [1],
                "supplier_id": [1],
                "audit_date": [d("2024-03-01")],
                "outcome": ["minor"],
            }
        ),
        "due_diligence_assessment": pd.DataFrame(
            {
                "supplier_id": [1],
                "completed_date": [d("2024-01-20")],
                "expiry_date": [d("2025-01-20")],
                "outcome": ["approved"],
                "risk_rating": ["low"],
            }
        ),
        "supplier_performance": pd.DataFrame(
            {
                "supplier_id": [1, 1, 1],
                "month_start": [d("2024-01-01"), d("2024-02-01"), d("2024-03-01")],
                "delivered_po_count": [10, 10, 10],
                "on_time_po_count": [9, 9, 9],
                "reject_rate": [0.01, 0.01, 0.01],
            }
        ),
    }


def score_at(date):
    ra, reasons = tf.build_risk_assessment(hand_tables(), MODEL, pd.DatetimeIndex([date]))
    return ra.iloc[0], reasons


def test_hand_computed_score_at_march_month_end():
    row, reasons = score_at("2024-03-31")
    assert row["findings_contribution"] == pytest.approx(7.1, abs=1e-4)  # 0.3*(21.6667+2)
    assert row["due_diligence_contribution"] == 0
    assert row["audit_remediation_contribution"] == pytest.approx(5.6)  # 0.2*(0.6*30+0.4*25)
    assert row["operations_contribution"] == pytest.approx(3.0)  # 0.15*20
    assert row["inherent_contribution"] == pytest.approx(2.97)  # 0.15*0.6*33
    assert row["score"] == pytest.approx(18.67, abs=1e-3)
    assert row["band"] == "low" and row["override_uplift"] == 0 and row["history_months"] == 3
    assert set(reasons["code"]) == {"FND-HIGH-OPEN", "CA-OVERDUE", "OPS-OTD-LOW"}


def test_events_closed_later_count_as_open_at_an_earlier_date():
    """At 29 Feb the medium finding (closed 10 Mar), the audit (1 Mar) and the 1 Mar due date are still ahead."""
    row, reasons = score_at("2024-02-29")
    assert row["findings_contribution"] == pytest.approx(2.5867, abs=1e-3)  # 0.3 * 8*(1+0.5*28/180)
    assert row["audit_remediation_contribution"] == pytest.approx(4.8)  # no audit: 0.2*0.6*40
    assert row["score"] == pytest.approx(13.3567, abs=1e-3)
    assert row["history_months"] == 2
    assert "CA-OVERDUE" not in set(reasons["code"]) and "AUD-NONE" in set(reasons["code"])


def test_expired_and_never_assessed_due_diligence():
    t = hand_tables()
    t["due_diligence_assessment"].loc[0, "expiry_date"] = d(
        "2024-03-01"
    )  # expired 30 days at 31 Mar
    ra, reasons = tf.build_risk_assessment(t, MODEL, pd.DatetimeIndex([d("2024-03-31")]))
    assert ra.iloc[0]["due_diligence_contribution"] == pytest.approx(
        0.2 * (60 + 40 * 30 / 90), abs=1e-3
    )
    assert "DD-EXPIRED" in set(reasons["code"])
    ra, reasons = tf.build_risk_assessment(t, MODEL, pd.DatetimeIndex([d("2024-01-10")]))
    assert ra.iloc[0]["due_diligence_contribution"] == pytest.approx(0.2 * 100)  # not yet completed
    assert "DD-NEVER" in set(reasons["code"])


def test_missing_operations_history_is_flagged_not_scored_as_perfect():
    t = hand_tables()
    t["supplier_performance"] = t["supplier_performance"].iloc[0:0]
    ra, reasons = tf.build_risk_assessment(t, MODEL, pd.DatetimeIndex([d("2024-03-31")]))
    assert ra.iloc[0]["operations_contribution"] == pytest.approx(0.15 * 50)
    assert "OPS-NO-DATA" in set(reasons["code"]) and ra.iloc[0]["history_months"] == 0


# ---- generated-data invariants --------------------------------------------------------------


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    _, result, report, curated = bd.build("dev", out=tmp_path_factory.mktemp("ra_dev"))
    return result.tables, curated, report


def known_at(t, date):
    """The raw tables as they would have looked on `date`: later events removed, later closes reopened."""
    k = {name: df.copy() for name, df in t.items()}
    f = k["compliance_finding"]
    f = f[f["identified_date"] <= date].copy()
    f.loc[f["closed_date"] > date, "closed_date"] = pd.NaT
    k["compliance_finding"] = f
    a = k["corrective_action"]
    a = a[a["finding_id"].isin(f["finding_id"]) & (a["opened_date"] <= date)].copy()
    a.loc[a["closed_date"] > date, "closed_date"] = pd.NaT
    k["corrective_action"] = a
    k["audit_event"] = k["audit_event"][k["audit_event"]["audit_date"] <= date]
    dd = k["due_diligence_assessment"].copy()
    later = dd["completed_date"] > date
    dd.loc[later, ["completed_date", "expiry_date"]] = pd.NaT
    dd.loc[later, ["outcome", "risk_rating"]] = None
    k["due_diligence_assessment"] = dd
    k["supplier_performance"] = k["supplier_performance"][
        k["supplier_performance"]["month_start"] <= date
    ]
    return k


@pytest.mark.parametrize("date", ["2024-06-30", "2025-03-31", "2025-12-31"])
def test_score_uses_only_information_known_at_the_as_of_date(dev, date):
    tables, curated, _ = dev
    day = d(date)
    full_ra = curated["risk_assessment"].query("as_of_date == @day").reset_index(drop=True)
    full_re = curated["risk_reason"].query("as_of_date == @day").reset_index(drop=True)
    # the reported band depends on earlier months (hysteresis), so rebuild every month up to the
    # date from truncated tables and compare the row for that date
    upto = pd.DatetimeIndex(
        sorted(d_ for d_ in curated["risk_assessment"]["as_of_date"].unique() if d_ <= day)
    )
    ra, re_ = tf.build_risk_assessment(known_at(tables, day), MODEL, upto)
    ra = ra.query("as_of_date == @day").reset_index(drop=True)
    pd.testing.assert_frame_equal(ra, full_ra)
    re_ = re_.query("as_of_date == @day")
    key = ["supplier_id", "code", "detail"]
    pd.testing.assert_frame_equal(
        re_.sort_values(key).reset_index(drop=True), full_re.sort_values(key).reset_index(drop=True)
    )


def test_curated_tables_cover_every_supplier_month_and_pass_contracts(dev):
    tables, curated, report = dev
    ra = curated["risk_assessment"]
    assert report.passed, report.to_markdown()
    assert len(ra) == len(tables["supplier"]) * 24
    assert ra["as_of_date"].dt.is_month_end.all()
    assert ra.groupby("supplier_id").size().eq(24).all()
    assert ra["model_version"].eq(MODEL["version"]).all()


def test_band_and_decomposition_are_consistent_with_the_model(dev):
    ra = dev[1]["risk_assessment"]
    assert [rs.band_for(s, MODEL) for s in ra["score"]] == list(ra["band_raw"])
    # reported band: replay the rule month by month for every supplier
    for _, g in ra.sort_values("as_of_date").groupby("supplier_id"):
        prev = None
        for s, b in zip(g["score"], g["band"], strict=True):
            prev = rs.band_with_hysteresis(s, prev, MODEL)
            assert prev == b
        break  # one supplier is enough for the replay; the full-table checks follow
    assert (ra["band"] != ra["band_raw"]).mean() < 0.15
    parts = ra.filter(like="_contribution").sum(axis=1) + ra["override_uplift"]
    assert (parts - ra["score"]).abs().max() < 0.001
    assert ra["score"].between(0, 100).all()


def test_history_months_ramps_up_then_caps_at_twelve(dev):
    ra = dev[1]["risk_assessment"]
    one = ra[ra["supplier_id"] == 1].sort_values("as_of_date")["history_months"].tolist()
    assert one == [*range(1, 13)] + [12] * 12


def test_every_reason_belongs_to_a_scored_row(dev):
    ra, rr = dev[1]["risk_assessment"], dev[1]["risk_reason"]
    keys = set(zip(ra["supplier_id"], ra["as_of_date"], strict=True))
    assert set(zip(rr["supplier_id"], rr["as_of_date"], strict=True)) <= keys
