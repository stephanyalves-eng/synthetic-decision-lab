"""SDL Integrity detection and triage units: labels, budgets, metrics, queue mechanics, leakage guard."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.evaluation import LeakageError, assert_no_label_leakage

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "05-sdl-integrity"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


det = _load("sdl_integrity_detection_u", PROJECT / "src/analytics/detection.py")
tri = _load("sdl_integrity_triage_u", PROJECT / "src/simulation/triage.py")


def test_invoice_labels_assign_exposure_by_class():
    gt = {
        "gt_document_label": pd.DataFrame(
            {
                "document_type": ["invoice", "invoice", "invoice", "po"],
                "document_id": [1, 2, 3, 9],
                "scheme_id": [10, 11, 12, 12],
                "anomaly_class": [
                    "duplicate_exact",
                    "overbilling",
                    "split_purchase",
                    "split_purchase",
                ],
            }
        ),
        "gt_scheme": pd.DataFrame({"scheme_id": [10, 11, 12], "exposure": [100.0, 25.0, 0.0]}),
    }
    out = det.invoice_labels(pd.Series([1, 2, 3, 4]), pd.Series([100.0, 125.0, 80.0, 50.0]), gt)
    assert out["is_labelled"].tolist() == [True, True, True, False]
    assert out["exposure"].tolist() == [100.0, 25.0, 0.0, 0.0]


def test_budget_flags_take_the_top_scores_of_each_split():
    score = np.array([5, 1, 3, 9, 2, 8.0])
    split = np.array(["a", "a", "a", "b", "b", "b"])
    f = det._budget_flags(score, split, {"a": 2, "b": 1}, np.random.default_rng(0))
    assert f.tolist() == [True, False, True, True, False, False]


def test_evaluate_counts_confusion_and_exposure():
    ev = pd.DataFrame(
        {
            "split": "test",
            "is_labelled": [True, True, False, False, False],
            "exposure": [10.0, 30.0, 0, 0, 0],
            "amount": [10.0, 30.0, 5, 5, 5],
            "rule_score": [3, 0, 2, 0, 0],
            "iforest_score": [0.9, 0.8, 0.1, 0.2, 0.3],
            "iforest_flag": [True, True, False, False, False],
            **{f"flag_{m}": [True, False, True, False, False] for m in det.METHODS},
        }
    )
    e = det.evaluate(pd.concat([ev.assign(split=s) for s in det.SPLITS]))
    r = e[(e["method"] == "rules_any") & (e["split"] == "test")].iloc[0]
    assert (r["tp"], r["fp"], r["tn"], r["fn"]) == (1, 1, 2, 1)
    assert (
        r["precision"] == 0.5
        and r["recall"] == 0.5
        and r["false_positive_rate"] == pytest.approx(1 / 3)
    )
    assert r["exposure_capture"] == pytest.approx(0.25)
    i = e[(e["method"] == "iforest") & (e["split"] == "test")].iloc[0]
    assert i["average_precision"] == pytest.approx(1.0)  # both positives score highest


def test_combined_priority_uses_the_best_exposure_yield():
    ms = pd.DataFrame(
        {
            "invoice_id": [1, 2, 3],
            "amount": [100.0, 100.0, 100.0],
            "iforest_flag": [False, True, True],
        }
    )
    hits = pd.DataFrame({"invoice_id": [1, 1, 2], "rule_id": ["R01", "R08", "R08"]})
    prec = pd.DataFrame({"rule_id": ["R01", "R08", "IF"], "exposure_yield": [1.0, 0.1, 0.05]})
    assert det.combined_priority(ms, hits, prec).tolist() == pytest.approx([100.0, 10.0, 5.0])


def test_queue_mechanics_capacity_priority_and_expiry():
    items = pd.DataFrame(
        {
            "invoice_id": [1, 2, 3, 4],
            "week": [0, 0, 0, 3],
            "is_labelled": [True, False, True, True],
            "exposure": [10.0, 0.0, 30.0, 5.0],
        }
    )
    prio = np.array([3.0, 2.0, 1.0, 9.0])
    p = {"find_prob": 0.9, "max_age_weeks": 1}
    u = pd.Series([0.1, 0.1, 0.1, 0.95], index=[1, 2, 3, 4])  # invoice 4 is not found
    totals = {"positives": 3, "exposure": 45.0}
    out = tri.run_policy(items, prio, 4, np.array([1, 1, 1, 1]), u, p, totals)
    # week 0: 1; week 1: 2; week 2: item 3 is 2 weeks old > 1, expires; week 3: 4 (missed)
    assert out["investigated"] == 3 and out["expired"] == 1 and out["backlog_end"] == 0
    assert out["true_hits"] == 1 and out["false_positives"] == 1
    assert out["exposure_found"] == 10.0 and out["exposure_found_share"] == pytest.approx(10 / 45)


def test_features_pass_the_leakage_guard_and_a_label_would_not():
    assert_no_label_leakage(det.FEATURES, det.FORBIDDEN)
    with pytest.raises(LeakageError):
        assert_no_label_leakage([*det.FEATURES, "rule_score"], det.FORBIDDEN)
    with pytest.raises(LeakageError):
        assert_no_label_leakage([*det.FEATURES, "gt_scheme_id"], det.FORBIDDEN)
    sql = (PROJECT / "sql" / "40_features.sql").read_text(encoding="utf-8")
    for f in det.FEATURES:
        assert f" AS {f}" in sql or f"h.{f}" in sql or f"s.{f}" in sql or f"i.{f}" in sql, f
