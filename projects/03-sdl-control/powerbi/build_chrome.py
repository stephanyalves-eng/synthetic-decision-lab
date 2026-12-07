"""Report chrome for SDL Control: header, navigation row, Home page and the line icons they use.

Imported by build_pages.py (page layout) and build_tmdl.py (registered resources). Pure layout and
styling: no data fields and no measures are touched here, so the semantic model is unaffected.

Colors are looked up in docs/design-system/tokens.json; none is typed here. The logo is the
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
T = json.loads((ROOT / "docs" / "design-system" / "tokens.json").read_text(encoding="utf-8"))[
    "light"
]

FOREST, FOREST_HOVER = T["sa-forest-900"], T["sa-forest-700"]
IVORY, PAPER, WHITE = T["sa-ivory"], T["sa-paper"], T["sa-white"]
SAGE_LIGHT, SAGE, SAGE_ALT = T["sa-sage-200"], T["sa-sage-500"], T["sa-sage-100"]
BORDER, INK, MUTED = T["sa-gray-200"], T["sa-near-black"], T["sa-gray-600"]
SERIF, SANS, MONO = "Newsreader", "IBM Plex Sans", "IBM Plex Mono"
SCHEMA_VISUAL = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

LOGO_SRC = HERE / "assets" / "brand" / "sa-monogram-c2-forest.svg"
# Home cover image supplied by the project owner; build_cover.py crops its empty margins and blends
# its edges into the Ivory page (assets/brand/control-hero-original.png is kept as received).
HERO_SRC = HERE / "assets" / "brand" / "control-hero-blended.png"
HERO_RES = "control-hero.png"
LOGO_FOREST_FILL = "#0B302B"  # the fill inside the official SVG that is swapped on dark backgrounds

NAV = [  # (page id, label)
    ("control_tower", "Control Tower"),
    ("supplier_performance", "Suppliers"),
    ("logistics_exceptions", "Logistics"),
    ("inventory_health", "Inventory"),
    ("demand_forecasting", "Forecasting"),
    ("disruption_scenarios", "Scenarios"),
    ("methodology", "Methodology"),
]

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
                [20 + i * 124, 58, 118, 30],
                target=target,
                label=label,
                style="tab_on" if target == page_id else "tab",
                alt=f"Go to {label}",
            )
        )
    return v


def meta() -> dict:
    cfg = yaml.safe_load((PROJECT / "config.yaml").read_text(encoding="utf-8"))["generation"]
    start, end = str(cfg["start_date"]), str(cfg["end_date"])
    return {
        "coverage": f"{start} to {end} (52 ISO weeks)",
        "model": "Daily replenishment simulation v1 (500 suppliers, 3,000 SKUs, 4 DCs)",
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
    v: list[dict] = []
    # the page title text box is the full-width Deep Forest band; logo and wordmark sit on it
    v.append(
        _spec(
            "title",
            "rich",
            [0, 0, 1280, 56],
            fill=FOREST,
            align="center",
            paras=[[_t("Supply Chain Control Tower", SERIF, "18pt", IVORY)]],
        )
    )
    brand = header("home")[:2]  # logo, wordmark: same as every page
    v += [{**b, "id": "h_" + b["id"][2:]} for b in brand]
    v.append(
        _spec(
            "h_label",
            "rich",
            [20, 72, 280, 34],
            fill=FOREST,
            radius=6,
            paras=[[_t("  SDL CONTROL  |  PROJECT 03", MONO, "9pt", IVORY)]],
        )
    )
    v.append(
        _spec(
            "h_hero_title",
            "rich",
            [20, 112, 660, 64],
            paras=[[_t("Supply Chain Control Tower", SERIF, "30pt", FOREST)]],
        )
    )
    v.append(
        _spec(
            "h_hero_text",
            "rich",
            [20, 180, 660, 88],
            paras=[
                [
                    _t(
                        "A synthetic network of 500 suppliers, 3,000 SKUs and 4 distribution "
                        "centers, simulated day by day, to show which suppliers need attention, "
                        "where stockout risk is rising and how a disruption reaches fill rate.",
                        SANS,
                        "11pt",
                        INK,
                    )
                ]
            ],
        )
    )
    v.append(
        _spec(
            "h_hero_image",
            "image",
            [700, 60, 580, 243],  # 1672 x 700 after the crop, scaled to the column
            res=HERO_RES,
            alt="Isometric supply network: three factories ship by truck to a central distribution "
            "center, which feeds three regional warehouses and their stores; one lane is marked "
            "amber with an alert, and small charts float above the hub",
        )
    )
    origins = [
        ("Synthetic facts", "Generated observations: orders, shipments, stock and sales."),
        (
            "Analytical estimates",
            "Model outputs checked against a baseline: supplier segments, exception flags, "
            "demand forecasts, stockout risk.",
        ),
        ("Scenarios", "Hypothetical re-simulations of disruptions, with 95% intervals."),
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
        ("control_tower", "chart", "Global Control\nTower", "Service, stock and risk at a glance."),
        ("supplier_performance", "users", "Supplier\nPerformance", "OTIF, lead time and segments."),
        ("logistics_exceptions", "alert", "Logistics\nExceptions", "Delays, exceptions, flags."),
        ("inventory_health", "layers", "Inventory\nHealth", "Cover, turnover, stockout risk."),
        ("demand_forecasting", "calendar", "Demand\nForecasting", "Accuracy against baselines."),
        (
            "disruption_scenarios",
            "grid",
            "Disruption\nScenarios",
            "Simulated, 95% intervals. Not observed.",
        ),
        ("methodology", "info", "Methodology &\nDefinitions", "KPI definitions, data and limits."),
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
        ("Data", "100% synthetic (portfolio demonstration)"),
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
        "title": "Home | Supply Chain Control Tower",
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
        "header": (FOREST_HOVER, IVORY, None),
        "tab_on": (FOREST, IVORY, None),
        "tab": (PAPER, INK, BORDER),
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
