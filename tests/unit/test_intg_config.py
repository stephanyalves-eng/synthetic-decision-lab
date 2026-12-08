"""SDL Integrity configuration: window, structure, rule taxonomy and mode scaling agree."""

from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "05-sdl-integrity"


def _cfg(env: str):
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
    )


@pytest.fixture(scope="module")
def raw():
    return _cfg("demo").raw


def test_window_is_two_calendar_years_and_seed_is_project_seed(raw):
    gen = raw["generation"]
    assert gen["seed"] == 20260105
    start, end = pd.Timestamp(gen["start_date"]), pd.Timestamp(gen["end_date"])
    assert (start, end) == (pd.Timestamp("2024-01-01"), pd.Timestamp("2025-12-31"))


def test_demo_counts_are_the_spec_counts_and_scale_by_mode(raw):
    e = raw["entities_demo"]
    assert (e["suppliers"], e["purchase_orders"], e["invoices"], e["payments"]) == (
        2000,
        80000,
        250000,
        25000,
    )
    assert _cfg("dev").count(e["invoices"]) == 2500
    assert _cfg("stress").count(e["suppliers"]) == 20000


def test_categories_shares_sum_to_one_and_departments_exist(raw):
    cats = raw["categories"]
    assert [c["category_id"] for c in cats] == list(range(1, 9))
    assert sum(c["supplier_share"] for c in cats) == pytest.approx(1.0)
    assert sum(c["spend_weight"] for c in cats) == pytest.approx(1.0)
    depts = {d["name"] for d in raw["departments"]}
    assert all(c["department"] in depts for c in cats)
    assert all(
        0 <= c["po_share"] <= 1 and c["recurring"] in {"none", "fixed", "variable"} for c in cats
    )
    # recurring categories are non-PO
    assert all(c["po_share"] == 0 for c in cats if c["recurring"] != "none")


def test_approval_levels_increase_and_the_last_is_unlimited(raw):
    lv = raw["approval_levels"]
    assert [x["level"] for x in lv] == [1, 2, 3, 4]
    limits = [x["max_amount"] for x in lv[:-1]]
    assert limits == sorted(limits) and lv[-1]["max_amount"] is None


def test_rule_taxonomy_is_complete_and_unique(raw):
    rules = raw["detection"]["rules"]
    ids = [r["rule_id"] for r in rules]
    assert ids == [f"R{i:02d}" for i in range(1, 13)]
    assert len({r["code"] for r in rules}) == 12
    assert {r["severity"] for r in rules} <= set(raw["detection"]["severity_weight"])
    assert {r["level"] for r in rules} == {"invoice", "po", "payment"}
    text = (PROJECT / "docs" / "kpi_definitions.md").read_text(encoding="utf-8")
    for r in rules:  # every rule is documented with its code and severity
        assert (
            f"| {r['rule_id']} | {r['code']} | {r['level'].replace('po', 'PO')} | {r['severity']} |"
            in text
        )


def test_anomaly_classes_are_documented(raw):
    text = (PROJECT / "docs" / "kpi_definitions.md").read_text(encoding="utf-8")
    for cls, spec in raw["integrity_anomalies"].items():
        assert f"| {cls} |" in text
        assert spec["count"] > 0


def test_model_split_is_chronological_and_inside_the_window(raw):
    m = raw["model"]
    start, end = (
        pd.Timestamp(raw["generation"]["start_date"]),
        pd.Timestamp(raw["generation"]["end_date"]),
    )
    assert start < pd.Timestamp(m["train_end"]) < pd.Timestamp(m["validation_end"]) < end


def test_scenarios_have_a_baseline_and_known_policies(raw):
    sc = raw["scenarios"]
    assert raw["triage"]["baseline"] in sc
    assert {s["policy"] for s in sc.values()} <= {"rules", "model", "combined"}
