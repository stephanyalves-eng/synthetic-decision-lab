"""SDL Flow publication documents: quoted numbers trace to the generated executive summary.

The summary is generated from the pipeline outputs. The A3 report, the case study and the post
draft quote some of its numbers; this test fails when a quoted number is no longer in the summary.
The summary itself is checked against a fresh render when the (git-ignored) demo data exists.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "02-sdl-flow"
SUMMARY = PROJECT / "reports" / "executive" / "executive_summary.md"
DOCS = {
    "a3": PROJECT / "reports" / "executive" / "a3_improvement_report.md",
    "case": PROJECT / "assets" / "publication" / "case_study.md",
    "post": PROJECT / "assets" / "publication" / "linkedin_post_draft.md",
}
# numbers quoted in the documents, as they appear in the summary
QUOTED = {
    "a3": [
        "50.1%",
        "44.0%",
        "31.6%",
        "46.6",
        "52.5",
        "27.3",
        "27.7",
        "22.3",
        "47.0",
        "98.0%",
        "97.4%",
        "72.3%",
        "40.7%",
        "77.6%",
        "15.2%",
        "24.7%",
        "71.0%",
        "76.4%",
        "-7.8",
        "-9.1 to -6.5",
        "-5.2",
        "-6.1 to -4.2",
        "-3.0",
        "-4.0 to -2.1",
        "-2.5",
        "-3.0 to -2.0",
        "7.3 points",
    ],
    "case": ["42.4%", "76.4%", "40.7%", "31.6%", "47.0", "72.3%", "98.0%", "97.4%", "77.6%"],
    "post": ["42.4%", "76.4%", "31.6%"],
}


def _summary() -> str:
    return SUMMARY.read_text(encoding="utf-8")


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_quoted_numbers_are_in_the_executive_summary(doc):
    text, summary = DOCS[doc].read_text(encoding="utf-8"), _summary()
    for q in QUOTED[doc]:
        # "7.3 points" is quoted in prose; the summary writes it as "+7.3 points"
        assert q.replace(" points", "") in summary, f"{q} is not in the executive summary"
        assert q in text, f"{q} is no longer quoted in {doc}"


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_documents_say_the_data_is_synthetic(doc):
    assert "synthetic" in DOCS[doc].read_text(encoding="utf-8").lower()


def test_executive_summary_equals_a_fresh_render():
    if not (PROJECT / "data" / "curated" / "machine_period.parquet").exists():
        pytest.skip("demo dataset not generated (generated data is not committed)")
    spec = importlib.util.spec_from_file_location(
        "sdl_flow_summary_test", PROJECT / "src" / "analytics" / "build_executive_summary.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sdl_flow_summary_test"] = mod
    spec.loader.exec_module(mod)
    assert mod.render("demo") == _summary()
