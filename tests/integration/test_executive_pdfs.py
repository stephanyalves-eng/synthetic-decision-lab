"""The executive summary and A3 PDFs (scripts/build_executive_pdfs.py)."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO / "scripts"))

import build_executive_pdfs as bep  # noqa: E402

KEYS = sorted(bep.PROJECTS)


def _exec_dir(key: str) -> Path:
    return REPO / "projects" / bep.PROJECTS[key][0] / "reports" / "executive"


def test_parse_reads_headings_tables_and_lists():
    blocks = bep.parse("# T\n\n> note\n\n## A\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n- x\n- y\n")
    kinds = [b[0] for b in blocks]
    assert kinds == ["h1", "note", "h2", "table", "ul"]
    assert blocks[3][2] == [["1", "2"]]


@pytest.mark.parametrize("key", KEYS)
def test_summary_html_carries_the_markdown_text(key):
    md = (_exec_dir(key) / "executive_summary.md").read_text(encoding="utf-8")
    html = bep.build_summary(key, md, "src")
    # every number of the first table must be on the page; nothing is typed in the script
    numbers = re.findall(r"\d[\d,.]*\d%?", md)[:40]
    for n in numbers:
        assert n in html
    assert "Synthetic data" in html


@pytest.mark.parametrize("key", KEYS)
def test_pdfs_exist_and_have_the_right_page_size(key):
    summary = _exec_dir(key) / "executive_summary.pdf"
    if not summary.exists():
        pytest.skip("PDFs not built: python scripts/build_executive_pdfs.py")
    assert summary.read_bytes().startswith(b"%PDF")
    assert len(re.findall(rb"/Type /Page[^s]", summary.read_bytes())) == 1
    assert b"/MediaBox [0 0 594" in summary.read_bytes()
    a3 = _exec_dir(key) / "a3_improvement_report.pdf"
    if (_exec_dir(key) / "a3_improvement_report.md").exists():
        assert a3.read_bytes().startswith(b"%PDF")
        assert b"/MediaBox [0 0 1191" in a3.read_bytes()
    else:
        assert not a3.exists()
