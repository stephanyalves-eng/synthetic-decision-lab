"""SDL Risk generator: integrity, reproducibility, causality and leakage guards (small scale)."""

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "01-sdl-risk"
_spec = importlib.util.spec_from_file_location(
    "sdl_risk_build", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("risk_dev")
    cfg, result, report, _ = bd.build("dev", out=out)
    return cfg, result, report, out


def test_dev_dataset_passes_all_contracts(dev):
    _, _, report, _ = dev
    assert report.passed, report.to_markdown()
    assert len(report.results) >= 55


def test_counts_follow_configuration(dev):
    cfg, result, _, _ = dev
    t = result.tables
    ent = cfg.raw["entities_demo"]
    assert len(t["supplier"]) == cfg.count(ent["suppliers"])
    assert len(t["purchase_order"]) == cfg.count(ent["purchase_orders"])
    assert len(t["due_diligence_assessment"]) == cfg.count(ent["due_diligence_assessments"])
    start = pd.Timestamp(cfg.start_date)
    # targets apply to the observation window; burn-in rows come on top
    assert (t["audit_event"]["audit_date"] >= start).sum() == cfg.count(ent["audit_events"])
    in_window = t["compliance_finding"]["identified_date"] >= start
    assert in_window.sum() == cfg.count(ent["compliance_findings"])
    months = 24
    assert len(t["supplier_performance"]) == len(t["supplier"]) * months


def test_burn_in_adds_history_before_the_window_for_events_only(dev):
    cfg, result, _, _ = dev
    t = result.tables
    start = pd.Timestamp(cfg.start_date)
    burn_start = start - pd.DateOffset(months=cfg.raw["generation"]["burn_in_months"])
    for table, col in {
        "audit_event": "audit_date",
        "compliance_finding": "identified_date",
        "corrective_action": "opened_date",
    }.items():
        before = t[table][col] < start
        assert before.sum() > 0, f"{table} has no burn-in rows"
        assert (t[table][col] >= burn_start).all(), f"{table} starts before the burn-in"
    assert (t["purchase_order"]["order_date"] >= start).all()
    assert (t["supplier_performance"]["month_start"] >= start).all()


def test_suppliers_are_onboarded_before_their_first_event(dev):
    t = dev[1].tables
    onboarded = t["supplier"].set_index("supplier_id")["onboarded_date"]
    for table, col in {
        "purchase_order": "order_date",
        "audit_event": "audit_date",
        "compliance_finding": "identified_date",
    }.items():
        first = t[table].groupby("supplier_id")[col].min()
        assert (first >= onboarded.reindex(first.index)).all(), f"{table} predates onboarding"


def _generate(scale: float, burn: int):
    from sdl.synthetic_core import GenerationContext

    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        PROJECT / "config.yaml",
        overrides={"generation": {"scale": scale, "mode": "dev", "burn_in_months": burn}},
    )
    return bd._load("generator").RiskGenerator().run(GenerationContext.from_config(cfg))


def test_burn_in_off_means_no_events_before_the_window():
    t = _generate(0.05, 0).tables
    start = pd.Timestamp("2024-01-01")
    assert (t["audit_event"]["audit_date"] >= start).all()
    assert (t["compliance_finding"]["identified_date"] >= start).all()


def test_burn_in_removes_most_of_the_start_up_drift_in_scores():
    """Score level in the first month vs the last, for suppliers that do not deteriorate."""
    tf = bd._load_path(
        "sdl_risk_transform_drift", PROJECT / "src" / "transformations" / "risk_assessment.py"
    )
    model = tf.load_scoring().load_model(PROJECT / "risk_model.yaml")
    drift, first = {}, {}
    for burn in (0, 12):
        r = _generate(0.25, burn)
        ra, _ = tf.build_risk_assessment(r.tables, model)
        stable = r.ground_truth["gt_supplier_profile"].query("risk_profile != 'deteriorating'")
        ra = ra[ra["supplier_id"].isin(stable["supplier_id"])]
        by = ra.groupby("as_of_date")["score"].mean()
        first[burn], drift[burn] = by.iloc[0], by.iloc[-1] - by.iloc[0]
    assert first[12] > first[0] + 2.0  # start-up level is realistic, not artificially low
    assert drift[12] < 0.5 * drift[0]  # and the upward drift is at least halved


def test_same_seed_is_reproducible_and_other_seed_differs(dev, tmp_path):
    _, first, _, _ = dev
    _, again, _, _ = bd.build("dev", out=tmp_path / "a")
    _, other, _, _ = bd.build("dev", out=tmp_path / "b", seed=7)
    assert first.provenance.content_hash() == again.provenance.content_hash()
    assert first.provenance.content_hash() != other.provenance.content_hash()


def test_no_event_is_dated_after_the_observation_window(dev):
    cfg, result, _, _ = dev
    end = pd.Timestamp(cfg.end_date)
    t = result.tables
    for table, cols in {
        "purchase_order": ["order_date", "delivered_date"],
        "compliance_finding": ["identified_date", "closed_date"],
        "corrective_action": ["opened_date", "closed_date"],
        "audit_event": ["audit_date"],
        "due_diligence_assessment": ["completed_date"],
    }.items():
        for c in cols:
            assert (t[table][c].dropna() <= end).all(), f"{table}.{c} beyond window"


def test_nulls_follow_documented_rules(dev):
    t = dev[1].tables
    dd = t["due_diligence_assessment"]
    open_ = dd["completed_date"].isna()
    assert (dd.loc[open_, ["expiry_date", "outcome", "risk_rating"]].isna()).all().all()
    assert (dd.loc[~open_, ["expiry_date", "outcome", "risk_rating"]].notna()).all().all()
    f = t["compliance_finding"]
    assert (f["audit_id"].notna() == (f["source"] == "audit")).all()


def test_ground_truth_is_separate_and_never_in_model_tables(dev):
    _, result, _, out = dev
    assert set(result.ground_truth) == {"gt_supplier_profile", "gt_injected_anomaly"}
    for name, df in result.tables.items():
        banned = {"latent_risk_propensity", "risk_profile", "anomaly_kind", "is_anomaly"}
        assert not banned & set(df.columns), name
    assert (out / "ground_truth" / "gt_supplier_profile.parquet").exists()
    assert (out / "provenance.json").exists()
    assert not (out / "raw" / "gt_supplier_profile.parquet").exists()


def test_provenance_labels_data_as_synthetic(dev):
    prov = dev[1].provenance
    assert "Synthetic" in prov.synthetic_notice and prov.project == "01-sdl-risk"


def test_riskier_suppliers_show_worse_outcomes():
    """Causal check at a scale large enough for stable correlations (200 suppliers)."""
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        PROJECT / "config.yaml",
        overrides={"generation": {"scale": 0.1, "mode": "dev"}},
    )
    gen = bd._load("generator").RiskGenerator()
    from sdl.synthetic_core import GenerationContext

    r = gen.run(GenerationContext.from_config(cfg))
    prof = r.ground_truth["gt_supplier_profile"].set_index("supplier_id")["latent_risk_propensity"]
    po = r.tables["purchase_order"].dropna(subset=["delivered_date"])
    otd = (po["delivered_date"] <= po["due_date"]).groupby(po["supplier_id"]).mean()
    rej = r.tables["supplier_performance"].groupby("supplier_id")["reject_rate"].mean()
    nf = (
        r.tables["compliance_finding"]
        .groupby("supplier_id")
        .size()
        .reindex(prof.index, fill_value=0)
    )
    assert prof.corr(otd.reindex(prof.index)) < -0.2
    assert prof.corr(rej) > 0.5
    assert prof.corr(nf) > 0.25


def test_deteriorating_suppliers_get_worse_over_time():
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        PROJECT / "config.yaml",
        overrides={"generation": {"scale": 0.2, "mode": "dev"}},
    )
    from sdl.synthetic_core import GenerationContext

    r = bd._load("generator").RiskGenerator().run(GenerationContext.from_config(cfg))
    det = r.ground_truth["gt_supplier_profile"].query("risk_profile == 'deteriorating'")[
        "supplier_id"
    ]
    perf = r.tables["supplier_performance"]
    d = perf[perf["supplier_id"].isin(det)]
    first, last = d[d["month_start"] < "2024-07-01"], d[d["month_start"] >= "2025-07-01"]
    assert len(det) >= 1 and last["reject_rate"].mean() > 1.5 * first["reject_rate"].mean()
