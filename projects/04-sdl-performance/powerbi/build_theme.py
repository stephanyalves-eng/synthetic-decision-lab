"""Generate the Power BI theme files for SDL Performance from the Design System 2.0 tokens.

    python projects/04-sdl-performance/powerbi/build_theme.py

Every color is looked up in docs/design-system/v2/tokens.json (SA Design System 2.0, light
roles and the chart mapping recorded there); none is typed here, so no new palette value can
enter. Two files are written: IBM Plex Sans (brand font) and Segoe UI (portable fallback).
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TOKENS = ROOT / "docs" / "design-system" / "v2" / "tokens.json"
OUT = HERE / "themes"

FONTS = {
    "sdl-performance-theme.json": ("SDL Performance (IBM Plex Sans)", "IBM Plex Sans"),
    "sdl-performance-theme-segoe.json": ("SDL Performance (Segoe UI)", "Segoe UI"),
}


def _solid(color: str) -> dict:
    return {"solid": {"color": color}}


def build(font: str, name: str, tokens: dict) -> dict:
    def c(n: str) -> str:
        return tokens["primitives"].get(n) or tokens["derived"][n]

    dv = tokens["dataviz_mapping_for_power_bi"]
    ink, muted, grid = c("graphite"), c("text-muted"), c(dv["gridline"])
    card, border, page = c("warm-ivory"), c("stone"), c("ivory-2")
    seq = dv["sequential"]
    return {
        "name": name,
        "dataColors": [c(n) for n in dv["categorical"]],
        "background": card,
        "foreground": ink,
        "tableAccent": c("deep-forest"),
        "good": c(dv["favorable"]),
        "neutral": c(dv["neutral"]),
        "bad": c(dv["unfavorable"]),
        "minimum": c(seq[0]),
        "center": c(seq[len(seq) // 2]),
        "maximum": c(seq[-1]),
        "null": c(dv["baseline"]),
        "textClasses": {
            "callout": {"fontSize": 28, "fontFace": font, "color": c("deep-forest")},
            "title": {"fontSize": 12, "fontFace": font, "color": ink},
            "header": {"fontSize": 12, "fontFace": font, "color": ink},
            "label": {"fontSize": 10, "fontFace": font, "color": muted},
        },
        "visualStyles": {
            "page": {
                "*": {
                    "background": [{"color": _solid(page), "transparency": 0}],
                    # the area around the page (Desktop's margin, the service's letterbox) is Deep
                    # Forest so it reads as an extension of the header band instead of a cream gap
                    "outspace": [{"color": _solid(c("deep-forest"))}],
                }
            },
            "*": {
                "*": {
                    "background": [{"color": _solid(card), "transparency": 0}],
                    "border": [{"show": True, "color": _solid(border), "radius": 6}],
                    "dropShadow": [{"show": False}],
                    "title": [
                        {
                            "show": True,
                            "fontColor": _solid(ink),
                            "fontSize": 12,
                            "fontFamily": font,
                            "alignment": "left",
                        }
                    ],
                    "categoryAxis": [
                        {
                            "gridlineShow": False,
                            "labelColor": _solid(muted),
                            "fontFamily": font,
                            "fontSize": 10,
                        }
                    ],
                    "valueAxis": [
                        {
                            "gridlineShow": True,
                            "gridlineColor": _solid(grid),
                            "labelColor": _solid(muted),
                            "fontFamily": font,
                            "fontSize": 10,
                        }
                    ],
                    "legend": [{"labelColor": _solid(muted), "fontFamily": font, "fontSize": 10}],
                }
            },
        },
    }


def main() -> None:
    tokens = json.loads(TOKENS.read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    for fname, (name, font) in FONTS.items():
        (OUT / fname).write_text(
            json.dumps(build(font, name, tokens), indent=2) + "\n", encoding="utf-8"
        )
    print(f"wrote {len(FONTS)} themes to {OUT}")


if __name__ == "__main__":
    main()
