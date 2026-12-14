"""The README result images (scripts/build_result_images.py) quote only figures that the projects generated.

Two checks per project: every figure the card is built on appears in the project's executive summary or
KPI snapshot, and every number written in the card's statement, lead and tiles is one of those figures
(or a documented rounding of one). The images themselves must exist at 1600 x 900 and be used by the README.
"""

from __future__ import annotations

import importlib.util
import re
import struct
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "build_result_images", REPO / "scripts" / "build_result_images.py"
)
brx = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(brx)

# Rounded forms used on a card, with the exact figure they come from.
ROUNDED = {
    "08": {
        "8.22": "8,219,773",
        "6.88": "6,878,355",
        "1.91": "1,910,352",
        "9.28": "9,281,922",
        "4.15": "4,153,219",
    },
}
# Plain counts and periods that are not results (thirteen weeks, ten days, project numbers, years).
NOT_RESULTS = {
    "01",
    "02",
    "03",
    "04",
    "05",
    "06",
    "07",
    "08",
    "10",
    "12",
    "13",
    "2023",
    "2024",
    "2025",
    "2026",
}


def source_text(directory: str) -> str:
    base = REPO / "projects" / directory / "reports"
    files = [base / "executive" / "executive_summary.md", base / "quality" / "kpi_snapshot_demo.md"]
    return "\n".join(f.read_text(encoding="utf-8") for f in files if f.exists())


def numbers(text: str) -> set[str]:
    return {t.rstrip(".,") for t in re.findall(r"\d[\d,]*\.?\d*", text)}


@pytest.mark.parametrize("key", sorted(brx.CARDS))
def test_every_fact_is_in_the_project_summary(key):
    card = brx.CARDS[key]
    text = source_text(card["dir"])
    missing = [f for f in card["facts"] if f not in text]
    assert not missing, f"{card['dir']}: not in the generated summary: {missing}"


@pytest.mark.parametrize("key", sorted(brx.CARDS))
def test_every_number_on_the_card_is_a_fact(key):
    card = brx.CARDS[key]
    shown = " ".join(
        [card["statement"], card["lead"]] + [f"{v} {label}" for v, label in card["tiles"]]
    )
    facts = " ".join(card["facts"])
    rounded = ROUNDED.get(key, {})
    text = source_text(card["dir"])
    for token, exact in rounded.items():
        assert exact in text, f"{key}: {exact} not in the summary"
        assert f"{float(exact.replace(',', '')) / 1e6:.2f}" == token
    unknown = [
        n for n in numbers(shown) if n not in NOT_RESULTS and n not in rounded and n not in facts
    ]
    assert not unknown, f"{card['dir']}: numbers on the card that are not facts: {unknown}"


@pytest.mark.parametrize("key", sorted(brx.CARDS))
def test_no_dashes_in_card_text(key):
    card = brx.CARDS[key]
    text = " ".join(
        [card["statement"], card["lead"], card["chart_title"], card["foot"]]
        + [f"{v} {s}" for v, s in card["tiles"]]
    )
    assert "—" not in text and "–" not in text


def test_inventory_chart_is_baseline_minus_saving():
    items = brx.CARDS["07"]["chart"]["items"]
    assert items[0]["value"] - items[1]["value"] == 413100


def test_liquidity_chart_comes_from_the_scenario_csv():
    items = brx.scenario_bars()
    by_label = {i["label"].split(" ")[0]: i for i in items}
    assert by_label["S0"]["text"] == "6.88 M"
    assert by_label["S1"]["text"] == "1.91 M"
    assert by_label["S5"]["value"] < 0


@pytest.mark.parametrize("key", sorted(brx.CARDS))
def test_image_exists_and_the_readme_uses_it(key):
    card = brx.CARDS[key]
    png = brx.out_path(key)
    assert png.exists(), f"run python scripts/build_result_images.py ({png})"
    header = png.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", header[16:24]) == (1600, 900)
    readme = (REPO / "projects" / card["dir"] / "README.md").read_text(encoding="utf-8")
    assert "assets/readme/result-card.png" in readme
