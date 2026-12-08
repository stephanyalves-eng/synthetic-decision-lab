"""SDL Integrity models on the demo build: chronology, no future information, budgets, tags, CRN."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.synthetic_core import SeedFactory

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "05-sdl-integrity"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bd = _load("sdl_integrity_build_m", PROJECT / "src/generation/build_dataset.py")
cur = _load("sdl_integrity_curated_m", PROJECT / "src/transformations/curated.py")
det = _load("sdl_integrity_detection_m", PROJECT / "src/analytics/detection.py")


@pytest.fixture(scope="module")
def demo(intg_demo_build):
    cfg, result, report, curated, _ = intg_demo_build
    return cfg, result, curated


def test_features_ignore_every_later_invoice(demo):
    cfg, result, curated = demo
    t = {k: v.copy() for k, v in result.tables.items()}
    cut = pd.Timestamp("2025-03-31 23:59:59")
    late = t["invoice"]["posted_ts"] > cut
    t["invoice"].loc[late, "amount"] = t["invoice"].loc[late, "amount"] * 3 + 7
    f2 = cur.build_curated(t, cfg)["invoice_features"]
    f1 = curated["invoice_features"]
    early = f1["invoice_id"].isin(t["invoice"].loc[~late, "invoice_id"])
    pd.testing.assert_frame_equal(
        f1[early].reset_index(drop=True), f2[early.to_numpy()].reset_index(drop=True)
    )


def test_isolation_forest_sees_only_training_rows(demo):
    cfg, _, curated = demo
    feats = curated["invoice_features"].sort_values("invoice_id").reset_index(drop=True)
    split = det.split_of(feats["posted_date"], cfg)
    s1 = det.fit_iforest(feats, split, cfg, SeedFactory(cfg.seed))
    changed = feats.copy()
    changed.loc[split != "train", "log_amount"] += 5
    s2 = det.fit_iforest(changed, split, cfg, SeedFactory(cfg.seed))
    tr = (split == "train").to_numpy()
    assert np.array_equal(s1[tr], s2[tr])
    assert not np.array_equal(s1[~tr], s2[~tr])


def test_split_is_chronological_and_the_budget_matches_the_rules_on_validation(demo):
    _, _, curated = demo
    ms, ev = curated["model_score"], curated["model_evaluation"]
    d = pd.to_datetime(ms["posted_date"])
    assert d[ms["split"] == "train"].max() < d[ms["split"] == "validation"].min()
    assert d[ms["split"] == "validation"].max() < d[ms["split"] == "test"].min()
    v = ev[ev["split"] == "validation"].set_index("method")["flagged"]
    assert v["iforest"] == v["rules_any"] == v["random"] == v["top_amount"]
    for s in ("train", "validation", "test"):
        e = ev[ev["split"] == s].set_index("method")
        assert e.loc["random", "flagged"] == e.loc["rules_any", "flagged"]
        assert (e["tp"] + e["fp"] + e["tn"] + e["fn"] == e["invoices"]).all()


def test_outputs_carry_their_origin_and_no_labels(demo):
    _, _, curated = demo
    for name in (
        "model_score",
        "model_evaluation",
        "recall_by_class",
        "pr_curve",
        "rule_precision",
    ):
        assert (curated[name]["data_origin"] == "analytical_estimate").all(), name
    for name in ("triage_run", "scenario_kpi", "scenario_delta"):
        assert (curated[name]["data_origin"] == "scenario").all(), name
        assert curated[name]["scenario_key"].str.match(r"T\d").all(), name
    cols = set(curated["model_score"].columns)
    assert not cols & {"is_labelled", "anomaly_class", "exposure", "scheme_id"}


def test_models_beat_the_baselines_on_test(demo):
    _, _, curated = demo
    e = curated["model_evaluation"].query("split == 'test'").set_index("method")
    for m in ("rules_any", "iforest", "combined"):
        assert e.loc[m, "precision"] > 3 * e.loc["random", "precision"]
        assert e.loc[m, "recall"] > e.loc["top_amount", "recall"]
    assert e.loc["combined", "recall"] >= e.loc["rules_any", "recall"]


def test_scenarios_share_random_numbers(demo):
    _, _, curated = demo
    r = curated["triage_run"].pivot(
        index="replication", columns="scenario_key", values="investigated"
    )
    assert (r["T1"] == r["T2"]).all() and (r["T1"] == r["T3"]).all()  # same capacity draws
    assert (r["T5"] >= r["T1"]).all() and (r["T4"] == r["T5"]).all()
