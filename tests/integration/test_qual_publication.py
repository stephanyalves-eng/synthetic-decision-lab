"""SDL Quality publication documents: quoted numbers trace to the generated executive summary.

The summary is generated from the pipeline outputs. The A3 report, the case study, the post draft
and the project README quote some of its numbers; this test fails when a quoted number is no longer
in the summary. The summary itself is checked against a fresh render when the (git-ignored) demo
data exists.
"""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "06-sdl-quality"
SUMMARY = PROJECT / "reports" / "executive" / "executive_summary.md"
DOCS = {
    "a3": PROJECT / "reports" / "executive" / "a3_improvement_report.md",
    "case": PROJECT / "assets" / "publication" / "case_study.md",
    "post": PROJECT / "assets" / "publication" / "linkedin_post_draft.md",
    "readme": PROJECT / "README.md",
}
# key figures each document must keep quoting, written exactly as they appear in the summary
QUOTED = {
    "a3": [
        "982,982",
        "943,326",
        "1,926,308",
        "79.9%",
        "64.6%",
        "40.0%",
        "M-08, M-10, M-11",
        "0.064",
        "0.134",
        "93.5%",
        "99.0%",
        "7.7%",
        "-119,038",
        "-119,233 to -118,843",
        "-68,085",
        "-10,543",
        "-20,569",
        "742,596",
        "12.4%",
    ],
    "case": [
        "1,926,308",
        "0.67%",
        "79.9%",
        "0.064",
        "0.134",
        "99.0%",
        "3.4%",
        "7.7%",
        "119,038",
        "12.4%",
        "116 injected special causes",
    ],
    "post": ["99.0%", "7.7%", "119,038", "79.9%"],
    "readme": ["98.94%", "1,926,308", "0.67%", "79.9%", "99.0%", "3.4%", "-119,038"],
}
# percentages and amounts with a thousands separator, the figures a reader would quote
NUMBER = re.compile(r"[+-]?\d[\d,.]*%|[+-]?\d{1,3}(?:,\d{3})+")
NOT_FROM_SUMMARY: dict[str, set[str]] = {doc: set() for doc in DOCS}


def _summary() -> str:
    return SUMMARY.read_text(encoding="utf-8")


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_quoted_numbers_are_in_the_executive_summary(doc):
    text, summary = DOCS[doc].read_text(encoding="utf-8"), _summary()
    for q in QUOTED[doc]:
        assert q in summary, f"{q} is not in the executive summary"
        assert q in text, f"{q} is no longer quoted in {doc}"


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_every_percentage_and_amount_comes_from_the_summary(doc):
    text, summary = DOCS[doc].read_text(encoding="utf-8"), _summary()
    tokens = set(NUMBER.findall(text))
    stray = sorted(t for t in tokens - NOT_FROM_SUMMARY[doc] if t not in summary)
    assert not stray, f"{doc} quotes numbers that are not in the executive summary: {stray}"


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_documents_say_the_data_is_synthetic(doc):
    assert "synthetic" in DOCS[doc].read_text(encoding="utf-8").lower()


@pytest.mark.parametrize("doc", [*sorted(DOCS), "summary"])
def test_documents_do_not_present_a_signal_as_a_defect(doc):
    path = SUMMARY if doc == "summary" else DOCS[doc]
    text = path.read_text(encoding="utf-8").lower()
    for phrase in ("signal is a defect", "signals are defects", "validated capability of"):
        assert phrase not in text, f"{doc} says {phrase!r}"
    if doc != "post":  # the post is short; the summary, A3, case study and README state it
        assert "not a defect" in text or "a reason to look" in text


@pytest.mark.parametrize("doc", ["case", "post"])
def test_publication_drafts_are_marked_as_drafts(doc):
    text = DOCS[doc].read_text(encoding="utf-8")
    assert "DRAFT" in text
    assert "not posted" in text.lower() or "not published" in text.lower()


def test_executive_summary_equals_a_fresh_render():
    if not (PROJECT / "data" / "curated" / "capability.parquet").exists():
        pytest.skip("demo dataset not generated (generated data is not committed)")
    spec = importlib.util.spec_from_file_location(
        "sdl_quality_summary_test",
        PROJECT / "src" / "analytics" / "build_executive_summary.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sdl_quality_summary_test"] = mod
    spec.loader.exec_module(mod)
    assert mod.render("demo") == _summary()
