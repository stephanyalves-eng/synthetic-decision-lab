"""SDL Quality configuration: window, structure, sampling plans, special causes and SPC settings agree."""

from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "06-sdl-quality"
DEFS = (PROJECT / "docs" / "kpi_definitions.md").read_text(encoding="utf-8")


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
    assert gen["seed"] == 20260106
    assert (pd.Timestamp(gen["start_date"]), pd.Timestamp(gen["end_date"])) == (
        pd.Timestamp("2024-01-01"),
        pd.Timestamp("2025-12-31"),
    )


def test_demo_counts_are_the_spec_counts_and_scale_by_mode(raw):
    e = raw["entities_demo"]
    assert (e["measurements"], e["inspections"], e["defect_events"]) == (500_000, 30_000, 15_000)
    assert _cfg("dev").count(e["inspections"]) == 300
    assert _cfg("stress").count(e["machines"]) == 200


def test_processes_families_and_characteristics_are_consistent(raw):
    procs = {p["process_id"] for p in raw["processes"]}
    fams = {f["family_id"]: f for f in raw["families"]}
    assert sum(p["machine_share"] for p in raw["processes"]) == pytest.approx(1.0)
    assert sum(f["product_share"] for f in raw["families"]) == pytest.approx(1.0)
    assert {f["process_id"] for f in fams.values()} == procs
    chars = raw["characteristics"]
    assert [c["characteristic_id"] for c in chars] == list(range(1, 13))
    for f in fams:  # three characteristics per family
        assert sum(c["family_id"] == f for c in chars) == 3
    for c in chars:
        assert c["family_id"] in fams
        # one-sided form errors are the log-normal ones and are measured one part at a time
        assert c["one_sided"] == (c["distribution"] == "lognormal")
        assert c["subgroup_size"] >= 1 and c["subgroups_per_batch"] >= 1
        assert c["target"][0] < c["target"][1] and c["tolerance"][0] < c["tolerance"][1]


def test_sampling_plans_give_about_the_measurement_target(raw):
    per_batch = {}
    for c in raw["characteristics"]:
        per_batch[c["family_id"]] = per_batch.get(c["family_id"], 0) + (
            c["subgroup_size"] * c["subgroups_per_batch"]
        )
    target = raw["entities_demo"]["measurements"] / raw["entities_demo"]["inspections"]
    assert all(abs(v - target) / target < 0.10 for v in per_batch.values())


def test_every_chart_type_used_is_in_the_decision_table(raw):
    sizes = {c["subgroup_size"] for c in raw["characteristics"]}
    assert 1 in sizes and any(2 <= n <= 9 for n in sizes) and any(n >= 10 for n in sizes)
    for row in ("| Variable | n = 1 |", "| Variable | 2 to 9 |", "| Variable | 10 or more |"):
        assert row in DEFS


def test_special_causes_are_documented_and_start_after_phase_one(raw):
    sc = raw["special_causes"]
    for cls in (
        "mean_shift",
        "drift",
        "variance_increase",
        "gauge_bias",
        "attribute_spike",
        "recording_error",
    ):
        assert f"| {cls} |" in DEFS
        assert sc[cls]["count"] > 0
    assert pd.Timestamp(sc["start_after"]) > pd.Timestamp(raw["spc"]["phase1_end"])


def test_spc_phases_and_capability_window_are_ordered(raw):
    start = pd.Timestamp(raw["generation"]["start_date"])
    end = pd.Timestamp(raw["generation"]["end_date"])
    p1 = pd.Timestamp(raw["spc"]["phase1_end"])
    w0, w1 = (
        pd.Timestamp(raw["capability"]["window_start"]),
        pd.Timestamp(raw["capability"]["window_end"]),
    )
    assert start < p1 < w0 < w1 <= end
    assert start < pd.Timestamp(raw["association"]["train_end"]) < end
    assert raw["spc"]["rules"] == ["WE1", "WE2", "WE3", "WE4"]
    assert 0 < raw["capability"]["stability_max_signal_share"] < 0.1


def test_root_cause_probabilities_sum_to_one(raw):
    modes = {m["mode"] for m in raw["defect_modes"]}
    assert set(raw["root_cause_probabilities"]) == modes
    for p in raw["root_cause_probabilities"].values():
        assert len(p) == len(raw["root_causes"]) and sum(p) == pytest.approx(1.0)


def test_scenarios_have_a_baseline(raw):
    assert raw["scenario"]["baseline"] in raw["scenarios"]
    assert list(raw["scenarios"]) == ["Q1", "Q2", "Q3", "Q4", "Q5"]
