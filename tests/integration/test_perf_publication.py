"""SDL Performance publication documents: quoted numbers trace to the generated executive summary.

The summary is generated from the pipeline outputs. The A3 report, the case study, the post draft
and the project README quote some of its numbers; this test fails when a quoted number is no longer
in the summary. The summary itself is checked against a fresh render when the (git-ignored) demo
data exists.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "04-sdl-performance"
SUMMARY = PROJECT / "reports" / "executive" / "executive_summary.md"
DOCS = {
    "a3": PROJECT / "reports" / "executive" / "a3_improvement_report.md",
    "case": PROJECT / "assets" / "publication" / "case_study.md",
    "post": PROJECT / "assets" / "publication" / "linkedin_post_draft.md",
    "readme": PROJECT / "README.md",
}
# numbers quoted in the documents, written exactly as they appear in the summary
QUOTED = {
    "a3": [
        "86.75 M",
        "88.89 M",
        "13.09 M",
        "12.33 M",
        "15.1%",
        "13.9%",
        "-12.4%",
        "-9.6%",
        "54.38 M",
        "58.26 M",
        "37.3%",
        "34.5%",
        "-1.86 M",
        "-2.28 M",
        "-1.30 M",
        "6.7%",
        "2.0%",
        "22.0%",
        "7.2%",
        "-5.44 M",
        "-4.82 M",
        "88.6%",
        "-1.22 M",
        "22.4%",
        "-0.38 M",
        "+0.43 M",
        "+0.68 M",
        "-0.14 M",
        "107",
        "216",
        "9 of 9",
        "-0.76",
        "8.4%",
        "10.3%",
        "13.5%",
        "4.0%",
        "3.6%",
        "12.81 M",
        "-3.76 M (-3.77 M to -3.74 M)",
        "+1.15 M (+1.13 M to +1.17 M)",
        "-1.86 M (-1.87 M to -1.85 M)",
        "-2.46 M (-2.48 M to -2.44 M)",
        "-4.05 pp",
        "+1.40 pp",
        "-1.38 pp",
        "-2.53 pp",
        "1.30 M",
        "79 k",
    ],
    "case": [
        "86.75 M",
        "88.89 M",
        "13.09 M",
        "12.33 M",
        "15.1%",
        "13.9%",
        "54.38 M",
        "58.26 M",
        "-5.44 M",
        "88.6%",
        "-0.76",
        "9 of 9",
        "8.4%",
        "10.3%",
        "3.6%",
        "4.0%",
        "-3.76 M",
        "1.30 M",
        "-1.74 against -1.24",
    ],
    "post": ["86.75 M", "88.89 M", "15.1%", "13.9%", "-5.44 M", "88.6%", "8.4%", "10.3%", "1.30 M"],
    "readme": [
        "86.75 M",
        "88.89 M",
        "15.1%",
        "13.9%",
        "-5.44 M",
        "88.6%",
        "-0.76",
        "9 of 9",
        "8.4%",
        "10.3%",
        "-3.76 M (-3.77 M to -3.74 M)",
        "1.30 M",
    ],
}


def _summary() -> str:
    return SUMMARY.read_text(encoding="utf-8")


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_quoted_numbers_are_in_the_executive_summary(doc):
    text, summary = DOCS[doc].read_text(encoding="utf-8"), _summary()
    for q in QUOTED[doc]:
        assert q in summary, f"{q} is not in the executive summary"
        assert q in text, f"{q} is no longer quoted in {doc}"


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_documents_say_the_data_is_synthetic(doc):
    assert "synthetic" in DOCS[doc].read_text(encoding="utf-8").lower()


@pytest.mark.parametrize("doc", ["case", "post"])
def test_publication_drafts_are_marked_as_drafts(doc):
    text = DOCS[doc].read_text(encoding="utf-8")
    assert "DRAFT" in text
    assert "not posted" in text.lower() or "not published" in text.lower()


def test_executive_summary_equals_a_fresh_render():
    if not (PROJECT / "data" / "curated" / "variance_attribution.parquet").exists():
        pytest.skip("demo dataset not generated (generated data is not committed)")
    spec = importlib.util.spec_from_file_location(
        "sdl_performance_summary_test",
        PROJECT / "src" / "analytics" / "build_executive_summary.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sdl_performance_summary_test"] = mod
    spec.loader.exec_module(mod)
    assert mod.render("demo") == _summary()
