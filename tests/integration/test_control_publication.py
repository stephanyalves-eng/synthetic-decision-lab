"""SDL Control publication documents: quoted numbers trace to the generated executive summary.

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
PROJECT = ROOT / "projects" / "03-sdl-control"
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
        "74.0%",
        "79.2%",
        "93.4%",
        "92.2%",
        "7.2%",
        "16.7",
        "72.6%",
        "7.9%",
        "3.4 points",
        "76.4%",
        "4.8%",
        "94.4% to 95.8%",
        "74.8%",
        "31.6%",
        "68.0%",
        "58.2%",
        "27.3%",
        "99.5%",
        "77.2%",
        "22.8%",
        "27.1%",
        "0.784",
        "0.783",
        "-0.89 pp (-1.14 to -0.64)",
        "-1.72 pp (-2.21 to -1.23)",
        "-0.80 pp (-0.95 to -0.65)",
        "-3.28 pp (-3.83 to -2.73)",
        "-3.27 pp (-3.65 to -2.89)",
        "-4.34 pp (-5.15 to -3.53)",
        "+2.10 pp (+1.56 to +2.64)",
        "+0.24 pp (+0.09 to +0.40)",
        "+2.90 d",
    ],
    "case": [
        "74.0%",
        "79.2%",
        "93.4%",
        "31.6%",
        "68.0%",
        "3.4 points",
        "76.4%",
        "94.4% to 95.8%",
        "0.89 points",
        "+2.10 pp",
        "+1.56 to +2.64",
        "+2.90 d",
        "0.784",
        "0.783",
    ],
    "post": ["0.784", "0.783", "74.0%", "79.2%", "93.4%", "31.6%", "68.0%", "76.4%", "+2.10 pp"],
    "readme": [
        "74.0%",
        "79.2%",
        "93.4%",
        "31.6%",
        "68.0%",
        "72.6%",
        "76.4%",
        "0.784",
        "0.783",
        "+2.10 pp (+1.56 to +2.64)",
        "+2.90 d",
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
    if not (PROJECT / "data" / "curated" / "po_line_fact.parquet").exists():
        pytest.skip("demo dataset not generated (generated data is not committed)")
    spec = importlib.util.spec_from_file_location(
        "sdl_control_summary_test", PROJECT / "src" / "analytics" / "build_executive_summary.py"
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sdl_control_summary_test"] = mod
    spec.loader.exec_module(mod)
    assert mod.render("demo") == _summary()
