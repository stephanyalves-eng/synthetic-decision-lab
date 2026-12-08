"""SDL Integrity publication documents: quoted numbers trace to the generated executive summary.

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
PROJECT = ROOT / "projects" / "05-sdl-integrity"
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
        "423.09 M",
        "505.45 M",
        "5.5%",
        "5.3%",
        "37.79 M",
        "45.31 M",
        "47.97 M",
        "81.45 M",
        "| 513 | 681 |",
        "15.9",
        "17.3",
        "22.3%",
        "19.7%",
        "13,562",
        "252,129",
        "5.4%",
        "83.10 M",
        "928.54 M",
        "57.6%",
        "16.8%",
        "1,194",
        "71.1% of cases (197 cases)",
        "10.5% (967 cases)",
        "76,634",
        "1.5%",
        "23.3%",
        "87.3%",
        "1.9%",
        "848 validation invoices",
        "34.8%",
        "0.2%",
        "100.0%",
        "58.8%",
        "28.1%",
        "60 investigations a week",
        "78.2%",
        "61.5%",
        "83.4%",
        "81.4%",
        "-16.7 pp (-16.9 to -16.6)",
        "+0.0 pp (+0.0 to +0.0)",
        "+5.2 pp (+5.1 to +5.3)",
        "+3.2 pp (+3.1 to +3.2)",
        "334 fewer scheme invoices",
        "(760)",
    ],
    "case": [
        "13,562",
        "252,129",
        "5.4%",
        "83.10 M",
        "928.54 M",
        "16.8%",
        "71.1%",
        "10.5%",
        "23.3%",
        "87.3%",
        "53.8%",
        "1.9%",
        "100.0%",
        "58.8%",
        "28.1%",
        "78.2%",
        "61.5%",
        "81.4%",
        "83.4%",
    ],
    "post": [
        "252,129",
        "5.4%",
        "16.8%",
        "71.1%",
        "10.5%",
        "23.3%",
        "87.3%",
        "100.0%",
        "58.8%",
        "78.2%",
        "61.5%",
    ],
    "readme": [
        "13,562",
        "252,129",
        "5.4%",
        "83.10 M",
        "928.54 M",
        "16.8%",
        "71.1%",
        "10.5%",
        "23.3%",
        "87.3%",
        "53.8%",
        "1.9%",
        "100.0%",
        "58.8%",
        "78.2%",
        "61.5%",
        "-16.7 pp (-16.9 to -16.6)",
        "81.4%",
    ],
}
# percentages and CU amounts in the documents that do not come from the summary
NOT_FROM_SUMMARY = {"a3": {"30%"}, "case": set(), "post": set(), "readme": set()}  # 30%: target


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
    tokens = set(re.findall(r"[+-]?\d[\d,.]*(?:%| M\b)", text))
    stray = sorted(t for t in tokens - NOT_FROM_SUMMARY[doc] if t not in summary)
    assert not stray, f"{doc} quotes numbers that are not in the executive summary: {stray}"


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_documents_say_the_data_is_synthetic(doc):
    assert "synthetic" in DOCS[doc].read_text(encoding="utf-8").lower()


@pytest.mark.parametrize("doc", sorted(DOCS))
def test_documents_do_not_call_an_alert_fraud(doc):
    text = DOCS[doc].read_text(encoding="utf-8").lower()
    for phrase in ("confirmed fraud", "fraudulent invoice", "fraud was found", "fraud found"):
        assert phrase not in text, f"{doc} says {phrase!r}"
    assert (
        "not a finding of fraud" in text or "not fraud" in text or "none of this is fraud" in text
    )


@pytest.mark.parametrize("doc", ["case", "post"])
def test_publication_drafts_are_marked_as_drafts(doc):
    text = DOCS[doc].read_text(encoding="utf-8")
    assert "DRAFT" in text
    assert "not posted" in text.lower() or "not published" in text.lower()


def test_executive_summary_equals_a_fresh_render():
    if not (PROJECT / "data" / "curated" / "case_fact.parquet").exists():
        pytest.skip("demo dataset not generated (generated data is not committed)")
    spec = importlib.util.spec_from_file_location(
        "sdl_integrity_summary_test",
        PROJECT / "src" / "analytics" / "build_executive_summary.py",
    )
    mod = importlib.util.module_from_spec(spec)
    sys.modules["sdl_integrity_summary_test"] = mod
    spec.loader.exec_module(mod)
    assert mod.render("demo") == _summary()
