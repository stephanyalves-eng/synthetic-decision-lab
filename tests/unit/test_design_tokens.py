"""Guards the imported brand tokens: structure, hex validity and WCAG contrast of key pairs."""

import json
import re
from pathlib import Path

import pytest

DS = Path(__file__).resolve().parents[2] / "docs" / "design-system"
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


@pytest.fixture(scope="module")
def light():
    return json.loads((DS / "tokens.json").read_text(encoding="utf-8"))["light"]


def _lum(hex_color: str) -> float:
    rgb = [int(hex_color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_token_file_has_version_and_both_themes():
    data = json.loads((DS / "tokens.json").read_text(encoding="utf-8"))
    assert data["version"] == "1.0.0" and {"light", "dark"} <= set(data)


def test_all_raw_color_tokens_are_valid_hex(light):
    raw = {k: v for k, v in light.items() if k.startswith(("sa-", "dv-")) and "px" not in v}
    assert len(raw) > 60
    bad = {k: v for k, v in raw.items() if not HEX.match(v)}
    assert not bad, bad


def test_categorical_palette_is_complete_and_unique(light):
    cats = [light[f"dv-cat-{i}"] for i in range(1, 9)]
    assert len(set(cats)) == 8


@pytest.mark.parametrize(
    ("fg", "bg", "minimum"),
    [
        ("sa-near-black", "sa-ivory", 4.5),  # body text on page
        ("sa-ivory", "sa-forest-900", 4.5),  # inverse text
        ("sa-signal-700", "sa-white", 4.5),  # signal text on cards (Ivory is 4.495, see below)
        ("sa-signal-700", "sa-paper", 4.5),
        ("dv-favorable", "sa-white", 4.5),
        ("dv-unfavorable", "sa-white", 4.5),
        ("dv-axis", "sa-white", 4.5),
    ],
)
def test_documented_contrast_pairs_meet_wcag_aa(light, fg, bg, minimum):
    assert contrast(light.get(fg) or light[f"sa-{fg}"], light[bg]) >= minimum


def test_signal_700_on_ivory_is_borderline_not_aa_body_text(light):
    """Measured 4.495:1; the brand docs round this to 4.5:1. Use on White/Paper cards, or large text."""
    ratio = contrast(light["sa-signal-700"], light["sa-ivory"])
    assert 4.49 < ratio < 4.5


def test_signal_500_is_not_valid_text_on_light(light):
    """The brand rule 'Signal 500 only on dark' is backed by a real contrast failure."""
    assert contrast(light["sa-signal-500"], light["sa-ivory"]) < 3.0
