"""Report chrome for SDL Quality: header, navigation row, Home page and the line icons they use.

Imported by build_pages.py (page layout) and build_tmdl.py (registered resources). Pure layout and
styling: no data fields and no measures are touched here, so the semantic model is unaffected.

Colors are looked up in docs/design-system/v2/tokens.json (Design System 2.0); none is typed here. The logo is the
project's own vector (assets/brand/sa-monogram-c2-forest.svg, used as is); on the dark header only its
forest fill is swapped for the ivory token. Icons are simple 24 px line icons drawn for this report.
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROJECT = HERE.parent
DS = json.loads(
    (ROOT / "docs" / "design-system" / "v2" / "tokens.json").read_text(encoding="utf-8")
)


def tok(name: str) -> str:
    """A Design System 2.0 color by name (primitive or derived); no hex is typed in this repo."""
    return DS["primitives"].get(name) or DS["derived"][name]


FOREST = tok("deep-forest")  # action, title band, active tab
PAGE, PAPER = tok("ivory-2"), tok("warm-ivory")  # canvas, surface (cards)
IVORY = tok("warm-ivory")  # text and icons on Deep Forest
SAGE_LIGHT = tok("dark-muted")  # secondary text on Deep Forest
SAGE_ALT = tok("stone")  # decorative fills
SAGE = tok("muted-sage")  # table header fill (light green; text stays Deep Forest)
TABLE_BAND = tok("dark-muted")  # alternate table rows (lightest green of the palette)
BORDER = tok("stone")  # decorative frames and gridlines
CONTROL_BORDER = tok("border-strong")  # outlines of buttons and tabs
INK, MUTED = tok("graphite"), tok("text-muted")
SERIF, SANS, MONO = "Newsreader", "IBM Plex Sans", "IBM Plex Mono"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

LOGO_SRC = HERE / "assets" / "brand" / "sa-monogram-c2-forest.svg"
# Home cover image: supplied by the project owner, blended by build_cover.py into the canvas. Until
# it exists the Home page is laid out without it (hero text across the full width).
HERO_SRC = HERE / "assets" / "brand" / "quality-hero-blended.png"
HERO_RES = "quality-hero.png"
LOGO_FOREST_FILL = "#0B302B"  # the fill inside the official SVG that is swapped on dark backgrounds

NAV = [  # (page id, label)
    ("quality_overview", "Overview"),
    ("process_stability", "Stability"),
    ("capability_analysis", "Capability"),
    ("defect_investigation", "Defects"),
    ("cost_of_poor_quality", "COPQ"),
    ("improvement_scenarios", "Scenarios"),
    ("methodology", "Methodology"),
]
NAV_STEP, NAV_W = 124, 118

ICONS = {
    "home": "M3 11l9-8 9 8M5 10v10h14V10M10 20v-6h4v6",
    "arrow": "M5 12h14M13 6l6 6-6 6",
    "chart": "M4 20V10M10 20V4M16 20v-8M22 20H2",
    "grid": "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
    "docsearch": "M6 3h8l4 4v5M6 3v18h6M14 3v4h4M17 20a3 3 0 100-6 3 3 0 000 6M19.2 18.2L22 21",
    "clipboard": "M9 4h6v3H9zM7 5H5v16h14V5h-2M9 14l2 2 4-4",
    "users": "M9 11a3 3 0 100-6 3 3 0 000 6M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6M16 5.2a3 3 0 010 5.6M17 14.2c2.4.6 4 2.8 4 5.8",
    "shield": "M12 3l8 3v6c0 4.5-3.3 7.8-8 9-4.7-1.2-8-4.5-8-9V6zM8.5 12l2.5 2.5 4.5-5",
    "alert": "M12 4l9 16H3zM12 10v4M12 17.2v.1",
    "info": "M12 21a9 9 0 100-18 9 9 0 000 18M12 11v5M12 8v.1",
    "calendar": "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
    "layers": "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5",
}
ICON_COLORS = {"ivory": IVORY, "forest": FOREST, "sage": SAGE_LIGHT}


def icon_svg(name: str, color: str) -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
        f'stroke="{color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">'
        f'<path d="{ICONS[name]}"/></svg>\n'
    )


def resources() -> dict[str, str | bytes]:
    """Registered image resources: {file name: svg text or png bytes}."""
    logo = LOGO_SRC.read_text(encoding="utf-8")
    assert LOGO_FOREST_FILL in logo
    files = {
        "sa-monogram-ivory.svg": logo.replace(LOGO_FOREST_FILL, IVORY),
        "sa-monogram-forest.svg": logo,
    }
    for name in ICONS:
        for cname, color in ICON_COLORS.items():
            files[f"icon-{name}-{cname}.svg"] = icon_svg(name, color)
    if HERO_SRC.exists():
        files[HERO_RES] = HERO_SRC.read_bytes()
    return files


# ---------------------------------------------------------------------------------- spec helpers
def _lit(v) -> dict:
    if isinstance(v, bool):
        return {"expr": {"Literal": {"Value": "true" if v else "false"}}}
    if isinstance(v, (int, float)):
        return {"expr": {"Literal": {"Value": f"{v}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(v).replace("'", "''") + "'"}}}


def _fill(color: str) -> dict:
    return {"solid": {"color": _lit(color)}}


def _spec(vid: str, kind: str, pos: list[int], **kw) -> dict:
    return {"id": vid, "type": kind, "pos": pos, **kw}


def header(page_id: str) -> list[dict]:
    """Header band, logo, wordmark, Home button and the navigation row for one page."""
    v = [
        _spec(
            "c_logo",
            "image",
            [20, 4, 48, 48],
            res="sa-monogram-ivory.svg",
            alt="Stephany Alves monogram",
        ),
        _spec(
            "c_wordmark",
            "rich",
            [76, 4, 244, 48],
            paras=[
                [("Stephany Alves", {"fontFamily": SERIF, "fontSize": "13pt", "color": IVORY})],
                [
                    (
                        "SIGNAL & STRUCTURE",
                        {"fontFamily": SANS, "fontSize": "7pt", "color": SAGE_LIGHT},
                    )
                ],
            ],
        ),
        _spec(
            "c_home",
            "nav",
            [1136, 12, 124, 32],
            target="home",
            label="Home",
            style="header",
            alt="Go to the Home page",
        ),
    ]
    for i, (target, label) in enumerate(NAV):
        v.append(
            _spec(
                f"c_nav_{target}",
                "nav",
                [20 + i * NAV_STEP, 58, NAV_W, 30],
                target=target,
                label=label,
                style="tab_on" if target == page_id else "tab",
                alt=f"Go to {label}",
            )
        )
    return v


def meta() -> dict:
    cfg = yaml.safe_load((PROJECT / "config.yaml").read_text(encoding="utf-8"))
    g, e = cfg["generation"], cfg["entities_demo"]
    start, end = str(g["start_date"])[:7], str(g["end_date"])[:7]
    return {
        "coverage": f"{start} to {end}, monthly",
        # measurements are in the hero text; the meta box holds one line (Desktop check, 2026-12-08)
        "model": f"{e['machines']} machines, {e['products']} products, {e['inspections']:,} batches",
    }


def _find(d, key):
    if isinstance(d, dict):
        if key in d:
            return d[key]
        for v in d.values():
            r = _find(v, key)
            if r is not None:
                return r
    return None


def _t(text: str, family: str, size: str, color: str, weight: str | None = None) -> tuple:
    st = {"fontFamily": family, "fontSize": size, "color": color}
    if weight:
        st["fontWeight"] = weight
    return (text, st)


def home_page() -> dict:
    """The Home page. Text boxes are sized with room for Desktop's inner padding (about 14 px)."""
    m = meta()
    hero = HERO_SRC.exists()
    text_w = 660 if hero else 1240
    v: list[dict] = []
    # the page title text box is the full-width Deep Forest band; logo and wordmark sit on it
    v.append(
        _spec(
            "title",
            "rich",
            [0, 0, 1280, 56],
            fill=FOREST,
            align="center",
            paras=[[_t("Production Quality & SPC", SERIF, "18pt", IVORY)]],
        )
    )
    brand = header("home")[:2]  # logo, wordmark: same as every page
    v += [{**b, "id": "h_" + b["id"][2:]} for b in brand]
    v.append(
        _spec(
            "h_label",
            "rich",
            [20, 72, 300, 34],
            fill=FOREST,
            radius=6,
            paras=[[_t("  SDL QUALITY  |  PROJECT 06", MONO, "9pt", IVORY)]],
        )
    )
    v.append(
        _spec(
            "h_hero_title",
            "rich",
            [20, 112, text_w, 64],
            # one line next to the cover image: 28pt wrapped and clipped at 660 px
            paras=[
                [
                    _t(
                        "Which processes need stabilizing first?",
                        SERIF,
                        "24pt" if hero else "28pt",
                        FOREST,
                    )
                ]
            ],
        )
    )
    v.append(
        _spec(
            "h_hero_text",
            "rich",
            [20, 180, text_w, 88],
            paras=[
                [
                    _t(
                        "A synthetic machining plant over 2024 and 2025: 20 machines, 40 "
                        "products, 30,000 batches and 480,000 measurements, with planted special "
                        "causes. Control charts chosen from each sampling plan flag process "
                        "changes, capability is reported only where the process is stable and "
                        "normal, and the cost of poor quality shows where improvement pays. A "
                        "signal is a reason to look, not a defect.",
                        SANS,
                        "11pt",
                        INK,
                    )
                ]
            ],
        )
    )
    if hero:
        v.append(
            _spec(
                "h_hero_image",
                "image",
                [740, 60, 530, 244],  # the image aspect (1032 x 475, build_cover.py)
                res=HERO_RES,
                alt="Cover illustration supplied by the project owner",
            )
        )
    origins = [
        (
            "Synthetic facts",
            "Generated batches, measurements, inspections, defects, calibrations and specs.",
        ),
        (
            "Analytical estimates",
            "Control limits, signals and gated capability, checked against planted special causes.",
        ),
        ("Scenarios", "Simulated 2026 cost of poor quality for four levers, with 95% intervals."),
    ]
    for i, (head, desc) in enumerate(origins):
        v.append(
            _spec(
                f"h_origin_{i}",
                "rich",
                [20 + i * 420, 308, 400, 86],
                fill=PAPER,
                radius=6,
                paras=[
                    [_t(head, SANS, "10pt", FOREST, "bold")],
                    [_t(desc, SANS, "9pt", INK)],
                ],
            )
        )
    v.append(
        _spec(
            "h_nav_title",
            "rich",
            [20, 400, 600, 42],
            paras=[[_t("Navigate the solution", SERIF, "18pt", FOREST)]],
        )
    )
    v.append(
        _spec(
            "h_nav_sub",
            "rich",
            [20, 442, 600, 32],
            paras=[
                [_t("Select a page to explore the analyses and insights.", SANS, "10pt", MUTED)]
            ],
        )
    )
    cards = [
        ("quality_overview", "grid", "Quality Executive\nOverview", "Yield, defects, trends."),
        ("process_stability", "chart", "Process\nStability", "Control charts, signals."),
        ("capability_analysis", "shield", "Capability\nAnalysis", "Gated Cp, Cpk, Ppk."),
        ("defect_investigation", "docsearch", "Defect\nInvestigation", "Pareto, causes, machines."),
        ("cost_of_poor_quality", "clipboard", "Cost of Poor\nQuality", "Scrap, rework, returns."),
        ("improvement_scenarios", "layers", "Improvement\nScenarios", "Simulated 2026 levers."),
        ("methodology", "info", "Methodology &\nDefinitions", "Charts, gates, KPIs, limits."),
    ]
    top = 480
    for i, (target, ic, title, desc) in enumerate(cards):
        x = 20 + i * 178
        flat = title.replace("\n", " ")
        # three visuals per card: one filled, rounded text box (title and description, with a spacer
        # line where the icon sits), the icon, and a transparent button on top that makes the whole
        # card clickable (a filled button on top would hide the text and the icon)
        v.append(
            _spec(
                f"h_card_{i}",
                "rich",
                [x, top, 170, 150],
                fill=FOREST,
                radius=6,
                paras=[[_t(" ", SANS, "20pt", IVORY)]]
                + [[_t(line, SANS, "11pt", IVORY, "bold")] for line in title.split("\n")]
                + [[_t(desc, SANS, "9pt", SAGE_LIGHT)]],
            )
        )
        v.append(
            _spec(
                f"h_card_icon_{i}",
                "image",
                [x + 6, top + 10, 28, 28],
                res=f"icon-{ic}-ivory.svg",
                alt=flat,
            )
        )
        v.append(
            _spec(
                f"h_card_btn_{i}",
                "nav",
                [x, top, 170, 150],
                target=target,
                label="",
                style="ghost",
                alt=f"Open {flat}",
            )
        )
    items = [
        ("Data", "100% synthetic (portfolio demonstration), currency unit CU"),
        ("Coverage", m["coverage"]),
        ("Model", m["model"]),
    ]
    for i, (head, text) in enumerate(items):
        x = 20 + i * 420
        v.append(
            _spec(
                f"h_meta_{i}",
                "rich",
                [x, 636, 400, 50],
                paras=[[_t(head, SANS, "9pt", FOREST, "bold")], [_t(text, SANS, "9pt", INK)]],
            )
        )
    v.append(_spec("footer", "textbox", [20, 686, 1240, 32], text="footer"))
    return {
        "id": "home",
        "title": "Home | Production Quality & SPC",
        "question": "Where do I start, and which page answers my question?",
        "decisions": [],
        "chrome": False,
        "visuals": v,
    }


# ------------------------------------------------------------------------------ visual rendering
def _container(
    alt: str | None, bg: str | None = None, border: str | None = None, radius: int = 0
) -> dict:
    c: dict = {
        "visualHeader": [{"properties": {"show": _lit(False)}}],
        # the theme turns visual titles on for every visual; on a text box that adds an empty
        # title row (about 28 px) above the content, which pushed the header band down
        "title": [{"properties": {"show": _lit(False)}}],
    }
    if bg:
        c["background"] = [
            {"properties": {"show": _lit(True), "color": _fill(bg), "transparency": _lit(0)}}
        ]
    else:
        c["background"] = [{"properties": {"show": _lit(False)}}]
    if border:
        c["border"] = [
            {
                "properties": {
                    "show": _lit(True),
                    "color": _fill(border),
                    "radius": _lit(radius),
                    "width": _lit(1),
                }
            }
        ]
    else:
        c["border"] = [{"properties": {"show": _lit(False)}}]
    if alt:
        c["general"] = [{"properties": {"altText": _lit(alt)}}]
    return c


def _runs(paras, align: str | None = None) -> list[dict]:
    out = []
    for runs in paras:
        p: dict = {"textRuns": []}
        for text, st in runs:
            style = {k: v for k, v in st.items()}
            p["textRuns"].append({"value": text, "textStyle": style})
        if align:
            p["horizontalTextAlignment"] = align
        out.append(p)
    return out


def visual(v: dict, page_ids: dict[str, str]) -> dict:
    """Render a chrome spec visual ('rect', 'image', 'rich' or 'nav') as a PBIR visual body."""
    kind = v["type"]
    if kind == "rect":  # an empty text box: its container background and border draw the rectangle
        return {
            "visualType": "textbox",
            "objects": {
                "general": [{"properties": {"paragraphs": [{"textRuns": [{"value": " "}]}]}}]
            },
            "visualContainerObjects": _container(None, v["fill"], None, v.get("radius", 0)),
        }
    if kind == "rich":
        return {
            "visualType": "textbox",
            "objects": {
                "general": [{"properties": {"paragraphs": _runs(v["paras"], v.get("align"))}}]
            },
            # a text box can carry its own filled, rounded background (no separate rectangle)
            "visualContainerObjects": _container(
                None,
                v.get("fill"),
                v["fill"] if v.get("fill") and v.get("radius") else None,
                v.get("radius", 0),
            ),
        }
    if kind == "image":
        return {
            "visualType": "image",
            "objects": {
                "general": [
                    {
                        "properties": {
                            "imageUrl": {
                                "expr": {
                                    "ResourcePackageItem": {
                                        "PackageName": "RegisteredResources",
                                        "PackageType": 1,
                                        "ItemName": v["res"],
                                    }
                                }
                            }
                        }
                    }
                ],
                # fill the box edge to edge (the default fit left a margin around the picture)
                "imageScaling": [{"properties": {"imageScalingType": _lit("Fill")}}],
            },
            "visualContainerObjects": {
                **_container(v.get("alt")),
                "padding": [
                    {
                        "properties": {
                            "top": _lit(0),
                            "bottom": _lit(0),
                            "left": _lit(0),
                            "right": _lit(0),
                        }
                    }
                ],
            },
        }
    assert kind == "nav", kind
    style = v["style"]
    fill, text_color, outline = {
        "header": (IVORY, FOREST, None),
        "tab_on": (FOREST, IVORY, None),
        "tab": (PAPER, INK, CONTROL_BORDER),
        "ghost": (None, IVORY, None),  # transparent: sits over a Home card to make it clickable
    }[style]
    objects: dict = {
        "icon": [{"properties": {"shapeType": _lit("blank")}}],
        "text": [
            {
                "properties": {
                    "show": _lit(bool(v["label"])),
                    "text": _lit(v["label"]),
                    "fontColor": _fill(text_color),
                    "fontSize": _lit(11),
                    "fontFamily": _lit(SANS),
                    "bold": _lit(style == "tab_on"),
                    "horizontalAlignment": _lit("center"),
                }
            }
        ],
        "fill": [
            {
                "properties": {
                    "show": _lit(fill is not None),
                    **({"fillColor": _fill(fill), "transparency": _lit(0)} if fill else {}),
                }
            }
        ],
        "outline": [
            {
                "properties": {
                    "show": _lit(outline is not None),
                    **({"lineColor": _fill(outline), "weight": _lit(1)} if outline else {}),
                }
            }
        ],
        "shape": [{"properties": {"roundEdge": _lit(6)}}],
    }
    # Desktop writes `show` in an entry without a selector and the state's properties (text,
    # colors, font) in a second entry under the default state; icon is only the default state.
    objects["icon"][0]["selector"] = {"id": "default"}
    for name in ("text", "fill", "outline"):
        props = objects[name][0]["properties"]
        show = {"show": props.pop("show")}
        objects[name] = [{"properties": show}]
        if props:
            objects[name].append({"properties": props, "selector": {"id": "default"}})
    container = _container(v.get("alt"))
    container["visualLink"] = [
        {
            "properties": {
                "show": _lit(True),
                "type": _lit("PageNavigation"),
                "navigationSection": _lit(page_ids[v["target"]]),
            }
        }
    ]
    return {"visualType": "actionButton", "objects": objects, "visualContainerObjects": container}
