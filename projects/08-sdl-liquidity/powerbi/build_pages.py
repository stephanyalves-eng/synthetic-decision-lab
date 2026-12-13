"""Generate the PBIR report pages (page.json and visual.json files) from report/pages.yaml.

Called by build_tmdl.py. Every visual in the spec becomes one visual container; fields are
resolved to model tables (measures live in `_Measures`). Nothing is edited by hand.

Behaviors worth knowing (each was found by rendering the pages in Power BI Desktop):
- a card holds one field, so a spec card with several measures becomes a multi-row card;
- line charts start their value axis at zero (brand rule: zero baseline), except a location
  control chart marked `axis: data`, which is read against its centre line (ADR-039);
- tables hide the totals row; `top_n` and `visual_filter` in the spec become real visual filters;
- the page with `drill_through` in the spec is a hidden drill-through page bound to that field.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PAGES = HERE / "report" / "pages.yaml"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
MEASURES_TABLE = "_Measures"

# spec type -> (PBIR visualType, column role, measure role)
TYPES = {
    "card": ("card", "Values", "Values"),
    "lineChart": ("lineChart", "Category", "Y"),
    "stackedColumnChart": ("columnChart", "Category", "Y"),
    "clusteredBarChart": ("clusteredBarChart", "Category", "Y"),
    "clusteredColumnChart": ("clusteredColumnChart", "Category", "Y"),
    "scatterChart": ("scatterChart", "Category", "X/Y"),
    "tableEx": ("tableEx", "Values", "Values"),
    "waterfallChart": ("waterfallChart", "Category", "Y"),
    "slicer": ("slicer", "Values", "Values"),
}


# Text cards that sit in a 40 px strip: no title, value only, at this font size.
COMPACT_CARDS = {
    "status": 11,
    "title": 18,
    "a_origin": 12,
}
KPI_FONT: dict[str, int] = {"k_desc": 11, "k_status": 13, "p_spec": 12}  # text KPIs


def _chrome():
    """Load build_chrome.py by path (works run as a script or imported)."""
    import importlib.util
    import sys

    name = "sdl_liquidity_build_chrome"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, HERE / "build_chrome.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name]


CHROME_TYPES = ("rect", "image", "rich", "nav")


def _lit(value) -> dict:
    if isinstance(value, bool):
        return {"expr": {"Literal": {"Value": "true" if value else "false"}}}
    if isinstance(value, (int, float)):
        return {"expr": {"Literal": {"Value": f"{value}D"}}}
    return {"expr": {"Literal": {"Value": "'" + str(value).replace("'", "''") + "'"}}}


def _col(table: str, col: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": table}}, "Property": col}}


def _measure(name: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": MEASURES_TABLE}}, "Property": name}}


def _projection(
    field: dict, table: str, name: str, active: bool = False, display: str | None = None
) -> dict:
    p = {"field": field, "queryRef": f"{table}.{name}", "nativeQueryRef": name}
    if display:  # a shorter header or legend name for this visual only
        p["displayName"] = display
    if active:
        p["active"] = True
    return p


def _hash(*parts: str, n: int = 20) -> str:
    return hashlib.sha1("/".join(("sdl-liquidity", *parts)).encode()).hexdigest()[:n]


def _split(ref: str) -> tuple[str, str]:
    m = re.fullmatch(r"(\w+)\[([^\]]+)\]", ref)
    assert m, ref
    return m.group(1), m.group(2)


def _query(v: dict, kind: str) -> dict:
    _, col_role, meas_role = TYPES[kind]
    state: dict[str, dict] = {}

    def add(role: str, proj: dict) -> None:
        state.setdefault(role, {"projections": []})["projections"].append(proj)

    for i, ref in enumerate(v.get("columns", [])):
        t, c = _split(ref)
        role = col_role
        if (
            kind in ("stackedColumnChart", "clusteredBarChart", "clusteredColumnChart", "lineChart")
            and i > 0
        ):
            role = "Series"  # a second column splits the bars or lines, e.g. one line per method
        active = kind not in ("tableEx", "slicer")
        add(role, _projection(_col(t, c), t, c, active, v.get("display", {}).get(c)))
    for j, m in enumerate(v.get("measures", [])):
        role = meas_role
        if meas_role == "X/Y":
            role = "X" if j == 0 else "Y"
        add(role, _projection(_measure(m), MEASURES_TABLE, m, display=v.get("display", {}).get(m)))
    # Extra fields shown in the hover tooltip only (charts, not tables or cards)
    for ref in v.get("tooltip_columns", []):
        t, c = _split(ref)
        add("Tooltips", _projection(_col(t, c), t, c))
    for m in v.get("tooltip_measures", []):
        add("Tooltips", _projection(_measure(m), MEASURES_TABLE, m))
    q: dict = {"queryState": state}
    if v.get("sort_by_category"):  # e.g. P&L lines in statement order (their sort-by column)
        t, c = _split(v["columns"][0])
        q["sortDefinition"] = {
            "sort": [{"field": _col(t, c), "direction": "Ascending"}],
            "isDefaultSort": True,
        }
    if v.get("order_by"):
        q["sortDefinition"] = {
            "sort": [{"field": _measure(v["order_by"]), "direction": "Descending"}],
            "isDefaultSort": True,
        }
    return q


def _topn_filter(page: str, v: dict) -> dict:
    """Keep the top N values of the visual's first column, ranked by a measure."""
    table, col = _split(v["columns"][0])
    by = v.get("order_by") or v["measures"][0]
    return {
        "name": _hash(page, v["id"], "topn", n=16),
        "field": _col(table, col),
        "type": "TopN",
        "filter": {
            "Version": 2,
            "From": [
                {"Name": "s", "Entity": table, "Type": 0},
                {
                    "Name": "s1",
                    "Expression": {
                        "Subquery": {
                            "Query": {
                                "Version": 2,
                                "From": [
                                    {"Name": "s2", "Entity": table, "Type": 0},
                                    {"Name": "m", "Entity": MEASURES_TABLE, "Type": 0},
                                ],
                                "Select": [
                                    {
                                        "Column": {
                                            "Expression": {"SourceRef": {"Source": "s2"}},
                                            "Property": col,
                                        },
                                        "Name": "field",
                                    }
                                ],
                                "OrderBy": [
                                    {
                                        "Direction": 2,
                                        "Expression": {
                                            "Measure": {
                                                "Expression": {"SourceRef": {"Source": "m"}},
                                                "Property": by,
                                            }
                                        },
                                    }
                                ],
                                "Top": int(v["top_n"]),
                            }
                        }
                    },
                    "Type": 2,
                },
            ],
            "Where": [
                {
                    "Condition": {
                        "In": {
                            "Expressions": [
                                {
                                    "Column": {
                                        "Expression": {"SourceRef": {"Source": "s"}},
                                        "Property": col,
                                    }
                                }
                            ],
                            "Table": {"SourceRef": {"Source": "s1"}},
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }


def _not_blank_filter(page: str, v: dict) -> dict:
    """Exclude the blank member of the visual's first column ('is not blank')."""
    table, col = _split(v["columns"][0])
    return {
        "name": _hash(page, v["id"], "notblank", n=16),
        "field": _col(table, col),
        "type": "Categorical",
        "filter": {
            "Version": 2,
            "From": [{"Name": "d", "Entity": table, "Type": 0}],
            "Where": [
                {
                    "Condition": {
                        "Not": {
                            "Expression": {
                                "In": {
                                    "Expressions": [
                                        {
                                            "Column": {
                                                "Expression": {"SourceRef": {"Source": "d"}},
                                                "Property": col,
                                            }
                                        }
                                    ],
                                    "Values": [[{"Literal": {"Value": "null"}}]],
                                }
                            }
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }


def _measure_equals_filter(page: str, v: dict) -> dict:
    """Visual filter 'measure = value' from spec text such as 'Current DD Flag = 0'."""
    name, value = [s.strip() for s in v["visual_filter"].split("=")]
    return {
        "name": _hash(page, v["id"], "measure", n=16),
        "field": _measure(name),
        "type": "Advanced",
        "filter": {
            "Version": 2,
            "From": [{"Name": "m", "Entity": MEASURES_TABLE, "Type": 0}],
            "Where": [
                {
                    "Condition": {
                        "Comparison": {
                            "ComparisonKind": 0,
                            "Left": {
                                "Measure": {
                                    "Expression": {"SourceRef": {"Source": "m"}},
                                    "Property": name,
                                }
                            },
                            "Right": {"Literal": {"Value": f"{value}L"}},
                        }
                    }
                }
            ],
        },
        "howCreated": "User",
    }


def _textbox(v: dict, footer: str) -> dict:
    text = footer if v["text"] == "footer" else v["text"]
    paras = []
    if v.get("heading"):
        paras.append(
            {
                "textRuns": [
                    {"value": v["heading"], "textStyle": {"fontSize": "16pt", "fontWeight": "bold"}}
                ]
            }
        )
        paras.append({"textRuns": [{"value": " ", "textStyle": {"fontSize": "6pt"}}]})
    size = {"footer": "10pt", "title": "18pt"}.get(v["id"], "13pt")
    weight = "normal"
    style_extra = {}
    if v["id"] == "title":  # sits on the dark header band
        ch = _chrome()
        style_extra = {"fontFamily": ch.SERIF, "color": ch.IVORY}
    for line in text.split("\n"):
        paras.append(
            {
                "textRuns": [
                    {
                        "value": line,
                        "textStyle": {"fontSize": size, "fontWeight": weight, **style_extra},
                    }
                ]
            }
        )
        if v.get("heading"):
            paras.append({"textRuns": [{"value": " ", "textStyle": {"fontSize": "6pt"}}]})
    is_title = v["id"] == "title"
    background = {"show": _lit(False)}
    if is_title:  # the title text box is the full-width Deep Forest header band
        for p in paras:
            p["horizontalTextAlignment"] = "center"
        background = {
            "show": _lit(True),
            "color": {"solid": {"color": _lit(_chrome().FOREST)}},
            "transparency": _lit(0),
        }
    return {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": paras}}]},
        "visualContainerObjects": {
            "background": [{"properties": background}],
            "border": [{"properties": {"show": _lit(False)}}],
            "visualHeader": [{"properties": {"show": _lit(False)}}],
            "title": [{"properties": {"show": _lit(False)}}],  # no empty title row on text boxes
        },
    }


def visual_json(
    page_id: str, v: dict, z: int, footer: str, n_visuals: int, page_ids: dict | None = None
) -> dict:
    x, y, w, h = v["pos"]
    base: dict = {
        "$schema": f"{SCHEMA}/visualContainer/2.0.0/schema.json",
        "name": _hash(page_id, v["id"]),
        # Desktop's Tab order list runs from the HIGHEST tabOrder down (checked in Desktop 2.159:
        # tabOrder = z listed the footer first and the title last), so the first visual in the
        # spec gets the highest value and the keyboard follows the spec order.
        "position": {
            "x": x,
            "y": y,
            # layer: spec order, except a visual marked `below` (the Home cover image) sits under
            # everything so the header band overlaps its edge
            "z": 0 if v.get("below") else z + 1,
            "height": h,
            "width": w,
            "tabOrder": n_visuals - z,
        },
    }
    if v["type"] == "textbox":
        base["visual"] = _textbox(v, footer)
        return base
    if v["type"] in CHROME_TYPES:
        base["visual"] = _chrome().visual(v, page_ids or {})
        return base

    kind = v["type"]
    vtype = TYPES[kind][0]
    measures = v.get("measures", [])
    if kind == "card" and len(measures) > 1:
        vtype = "multiRowCard"  # a plain card cannot hold two fields
    container: dict = {}
    objects: dict = {}
    if kind in ("card", "slicer"):
        # The hover header (focus mode, export icons) of a card overlapped the slicer above it and
        # intercepted clicks on the slicer dropdown in Desktop. Cards and slicers do not need it.
        container["visualHeader"] = [{"properties": {"show": _lit(False)}}]
    show_title = bool(v.get("title")) and v["id"] not in COMPACT_CARDS
    if v.get("title"):
        text = _lit(v["title"])
        if v.get("title_measure"):  # title driven by a measure (e.g. value plus change)
            text = {"expr": {"Measure": _measure(v["title_measure"])["Measure"]}}
        props = {"show": _lit(show_title), "text": text}
        if kind == "slicer":
            props["fontSize"] = _lit(10)
        container["title"] = [{"properties": props}]
    if v.get("alt"):
        container["general"] = [{"properties": {"altText": _lit(v["alt"])}}]
    if kind == "card":
        if vtype == "card":  # a multi-row card needs its row labels
            objects["categoryLabels"] = [{"properties": {"show": _lit(False)}}]
        if v["id"] in COMPACT_CARDS:  # one-line text cards: value only, small font
            objects["labels"] = [{"properties": {"fontSize": _lit(COMPACT_CARDS[v["id"]])}}]
        elif v["id"] in KPI_FONT:  # KPI cards whose value is long text
            objects["labels"] = [{"properties": {"fontSize": _lit(KPI_FONT[v["id"]])}}]
        elif "precision" in v:  # always in millions: 1.93M (not a rounded 2M) and 0.94M filtered
            objects["labels"] = [
                {
                    "properties": {
                        "labelDisplayUnits": _lit(1000000),
                        "labelPrecision": _lit(v["precision"]),
                    }
                }
            ]
    if kind == "slicer":
        objects["header"] = [{"properties": {"show": _lit(False)}}]  # the container title names it
        objects["data"] = [{"properties": {"mode": _lit("Dropdown")}}]
        if "single-select" in v.get("mode", ""):
            # one value is always selected (the first), so charts never show an empty selection
            objects["selection"] = [
                {"properties": {"singleSelect": _lit(True), "strictSingleSelect": _lit(True)}}
            ]
    sync = None
    if kind == "slicer":
        # the same field on different pages is one synced slicer, so a Month or Criticality choice
        # carries to every page (Month sets the as-of date; it must not silently reset per page)
        # a single-select slicer (always one value) gets its own group: synced with the others it
        # would force that value onto the pages that show all of them
        group = v["columns"][0].replace("[", ".").rstrip("]")
        if "single-select" in v.get("mode", ""):
            group += ".single"
        sync = {
            "groupName": group,
            "fieldChanges": True,
            "filterChanges": True,
        }
    if kind == "lineChart" and v.get("axis") != "data":
        objects["valueAxis"] = [{"properties": {"start": _lit(0)}}]
    if kind == "tableEx":
        ch = _chrome()
        objects["total"] = [{"properties": {"totals": _lit(False)}}]
        # owner's request (2026-12-08): the light greens of the palette. Header Muted Sage with
        # Deep Forest text, rows alternate Warm Ivory and Dark Muted (the lightest green)
        objects["values"] = [
            {
                "properties": {
                    "fontColor": {"solid": {"color": _lit(ch.INK)}},
                    "backColorPrimary": {"solid": {"color": _lit(ch.PAPER)}},
                    "backColorSecondary": {"solid": {"color": _lit(ch.TABLE_BAND)}},
                    "fontFamily": _lit(ch.SANS),
                }
            }
        ]
        objects["columnHeaders"] = [
            {
                "properties": {
                    "fontColor": {"solid": {"color": _lit(ch.FOREST)}},
                    "backColor": {"solid": {"color": _lit(ch.SAGE)}},
                    "fontFamily": _lit(ch.SANS),
                    "bold": _lit(True),
                }
            }
        ]
        objects["grid"] = [
            {
                "properties": {
                    "gridVertical": _lit(False),
                    "gridHorizontal": _lit(True),
                    "gridHorizontalColor": {"solid": {"color": _lit(ch.TABLE_BAND)}},
                }
            }
        ]
    if kind == "lineChart":  # axis titles repeat the chart title and were truncated (Desktop check)
        va = objects.setdefault("valueAxis", [{"properties": {}}])[0]["properties"]
        va["showAxisTitle"] = _lit(False)
        ca = objects.setdefault("categoryAxis", [{"properties": {}}])[0]["properties"]
        ca["showAxisTitle"] = _lit(False)
    if kind in ("lineChart", "stackedColumnChart") and v["columns"][0].startswith("Month[Month"):
        # the axis is named by the chart title; fewer, smaller month labels
        # the value-axis title repeats the chart title and takes width the 13 months need
        objects["categoryAxis"] = [
            {"properties": {"showAxisTitle": _lit(False), "fontSize": _lit(9)}}
        ]
        if kind == "lineChart":
            objects["valueAxis"][0]["properties"]["showAxisTitle"] = _lit(False)
    if kind == "waterfallChart":
        ch = _chrome()
        objects["sentimentColors"] = [
            {
                "properties": {
                    "increaseFill": {"solid": {"color": _lit(ch.FOREST)}},
                    "decreaseFill": {"solid": {"color": _lit(ch.tok("mineral-bronze"))}},
                    "totalFill": {"solid": {"color": _lit(ch.SAGE)}},
                }
            }
        ]
        objects["legend"] = [{"properties": {"show": _lit(False)}}]
    if kind in (
        "clusteredBarChart",
        "clusteredColumnChart",
        "waterfallChart",
        "stackedColumnChart",
    ):
        # axis titles repeat the chart title and take the room the bars need (scrollbars appeared)
        objects["categoryAxis"] = [
            {"properties": {"showAxisTitle": _lit(False), "fontSize": _lit(9)}}
        ]
        value_axis = {"showAxisTitle": _lit(False), "fontSize": _lit(9)}
        if v.get("axis_units_none"):  # counts: 4,000 and not "4 Mil"
            value_axis["labelDisplayUnits"] = _lit(1)
        objects["valueAxis"] = [{"properties": value_axis}]
    if kind == "clusteredBarChart":
        # long category names were cut at the default label width (Desktop check, 2026-12-08)
        objects["categoryAxis"][0]["properties"]["maxMarginFactor"] = _lit(40)
    if kind != "slicer" and v.get("columns", [""])[0] == "Month[Month Start]":
        # 36 month labels did not fit a category axis (truncated, with a scrollbar); a
        # continuous date axis spaces its own ticks
        objects["categoryAxis"][0]["properties"]["axisType"] = _lit(
            "Scalar"
        )  # Desktop stores "Continuous" as Scalar
    if v.get("continuous"):  # a numeric axis (e.g. a collection delay in days)
        axis = objects.setdefault("categoryAxis", [{"properties": {}}])[0]["properties"]
        axis["axisType"] = _lit("Scalar")
        if kind != "lineChart":
            axis["showAxisTitle"] = _lit(True)
    visual: dict = {
        "visualType": vtype,
        "query": _query(v, kind),
        "drillFilterOtherVisuals": True,
    }
    if sync:
        visual["syncGroup"] = sync
    if objects:
        visual["objects"] = objects
    if container:
        visual["visualContainerObjects"] = container
    base["visual"] = visual
    filters = []
    if kind == "slicer" and v["columns"][0] == "Month[Month]":
        filters.append(_not_blank_filter(page_id, v))  # warm-up shipments create a blank month
    if v.get("top_n"):
        filters.append(_topn_filter(page_id, v))
    if v.get("exclude_blank") and not (kind == "slicer" and v["columns"][0] == "Month[Month]"):
        filters.append(_not_blank_filter(page_id, v))  # e.g. downtime without a cause code
    if v.get("visual_filter"):
        filters.append(_measure_equals_filter(page_id, v))
    if filters:
        base["filterConfig"] = {"filters": filters}
    return base


def _drillthrough(page_id: str, field_ref: str) -> dict:
    """Drill-through page settings, in the exact shape Power BI Desktop writes itself.

    (A first hand-written version made Desktop fail to load the report; this one was copied
    from a page configured in the Desktop UI and saved.) 'Keep all filters' is Desktop's
    default, so the date slicer selection carries over to the detail page.
    """
    table, col = _split(field_ref)
    fname = _hash(page_id, "drill", n=20)
    return {
        "$schema": f"{SCHEMA}/page/2.1.0/schema.json",
        "filterConfig": {
            "filters": [
                {
                    "name": fname,
                    "field": _col(table, col),
                    "type": "Categorical",
                    "howCreated": "Drillthrough",
                }
            ]
        },
        "pageBinding": {
            "name": _hash(page_id, "binding", n=20),
            "type": "Drillthrough",
            "parameters": [
                {
                    "name": _hash(page_id, "param", n=20),
                    "boundFilter": fname,
                    "asAggregation": False,
                    "qnaSingleSelectRequired": False,
                    "fieldExpr": _col(table, col),
                }
            ],
        },
        "type": "Drillthrough",
        "visibility": "HiddenInViewMode",  # reached by right-click > Drill through, not by tab
    }


MOBILE_W = 320  # phone canvas width in px; the phone layout scrolls vertically
MOBILE_SLICERS = 2  # month plus the first page-specific filter; the rest stay on the desktop layout
MOBILE_SKIP = {
    "footer",
    "status",
}  # footer text is kept on desktop only (Methodology page states the notice)
MOBILE_HOME = (
    "title", "h_hero_title", "h_hero_text", "h_hero_image", "h_origin_0", "h_origin_1",
    "h_origin_2",
    "h_nav_title", "h_nav_sub", "h_meta_0", "h_meta_1", "h_meta_2",
)  # fmt: skip
# the logo, wordmark and project label are ivory marks drawn for the desktop title band: on the
# phone canvas they rendered as a stray arc and an empty bar, so the phone keeps the title bar only
MOBILE_TITLE_H = 88  # the title bar text wraps to two lines at phone width
MOBILE_HOME_HEIGHT = {
    "title": 88, "h_hero_title": 170,  # three lines at phone width
    "h_hero_text": 280, "h_hero_image": 140, "h_origin_0": 90, "h_origin_1": 130,
    "h_origin_2": 90, "h_nav_title": 60, "h_nav_sub": 56,
    "h_meta_0": 96, "h_meta_1": 70,  # the data line wraps to three lines (phone check, 2026-12-08)
    "h_meta_2": 70,
}  # fmt: skip
MOBILE_CARD_H = 130  # two-line card title plus description, no inner scroll
MOBILE_TEXT_HEIGHT = {
    "m_data": 540,
    "m_kpi": 600,
    "m_limits": 640,
    "m_note": 200,
    "m_specnote": 150,
    "p_spec": 96,
}  # long text; titled spec card (phone check)
MOBILE_KPI_H = 92  # tall enough for the large KPI value without clipping
MOBILE_HEIGHT = {"lineChart": 210, "stackedColumnChart": 210, "clusteredBarChart": 210,
                 "clusteredColumnChart": 210, "scatterChart": 240, "tableEx": 240,
                 "textbox": 440, "slicer": 76}  # fmt: skip


def mobile_layout(page: dict) -> dict[str, dict]:
    """Phone layout for one page: {visual id: position}. Single column, one KPI card per row.

    Visuals not listed are hidden on the phone (page chrome, status line, extra slicers, images).
    Heights are fixed per visual type; the layout scrolls, so nothing is squeezed.
    """
    out: dict[str, dict] = {}
    y = 0
    gap = 8
    if page["id"] == "home":
        keep = [v for v in page["visuals"] if v["id"] in MOBILE_HOME]
        cards = [v for v in page["visuals"] if re.fullmatch(r"h_card(_icon|_btn)?_\d", v["id"])]
        for v in keep:
            h = MOBILE_HOME_HEIGHT.get(v["id"], 50)
            if v["id"] == "h_logo":
                out[v["id"]] = {"x": 0, "y": y, "width": 40, "height": 40}
                continue
            if v["id"] == "h_wordmark":
                out[v["id"]] = {"x": 48, "y": y, "width": MOBILE_W - 48, "height": 40}
                y += 40 + gap
                continue
            out[v["id"]] = {"x": 0, "y": y, "width": MOBILE_W, "height": h}
            y += h + gap
            if v["id"] == "h_nav_sub":
                for n in range(7):
                    for v2 in cards:
                        if v2["id"].endswith(f"_{n}"):
                            if "_icon_" in v2["id"]:
                                continue  # decorative icons are desktop only; they clip on a phone
                            else:
                                out[v2["id"]] = {
                                    "x": 0,
                                    "y": y,
                                    "width": MOBILE_W,
                                    "height": MOBILE_CARD_H,
                                }
                    y += MOBILE_CARD_H + gap
        return out
    slicers = 0
    for v in page["visuals"]:
        vid, typ = v["id"], v["type"]
        if vid in MOBILE_SKIP or vid.startswith(("c_", "h_")):
            continue
        if vid == "title":
            out[vid] = {"x": 0, "y": y, "width": MOBILE_W, "height": MOBILE_TITLE_H}
            y += MOBILE_TITLE_H + gap
        elif typ == "slicer":
            if slicers >= MOBILE_SLICERS:
                continue
            slicers += 1
            out[vid] = {"x": 0, "y": y, "width": MOBILE_W, "height": MOBILE_HEIGHT["slicer"]}
            y += MOBILE_HEIGHT["slicer"] + gap
        elif typ == "card" and vid.startswith("k_"):
            # one KPI per row: the values are too wide for two cards side by side
            out[vid] = {"x": 0, "y": y, "width": MOBILE_W, "height": MOBILE_KPI_H}
            y += MOBILE_KPI_H + gap
        else:
            h = MOBILE_HEIGHT.get(typ, 210)
            if typ == "card":  # line detail identity strip
                h = 64
            h = MOBILE_TEXT_HEIGHT.get(vid, h)
            if typ == "clusteredBarChart":
                h = 340  # up to eight categories under a two-line title (phone check, 2026-12-08)
                # a bar chart scrolls when its bars do not fit: grow with the series and the rows
                if v.get("top_n"):
                    h = 30 * v["top_n"] + 70
                elif len(v["columns"]) > 1:
                    h = 420  # one bar per series and station
                elif len(v["measures"]) > 1:
                    h = 340 if "Machine[Machine]" not in v["columns"] else 420
            out[vid] = {"x": 0, "y": y, "width": MOBILE_W, "height": h}
            y += h + gap
    return out


def mobile_json(pos: dict, z: int) -> dict:
    return {
        "$schema": f"{SCHEMA}/visualContainerMobileState/1.0.0/schema.json",
        "position": {**pos, "z": z, "tabOrder": z},
    }


def page_files(report_def: Path) -> dict[Path, str]:
    """Return {path: text} for pages.json, each page.json and every visual.json."""
    spec = yaml.safe_load(PAGES.read_text(encoding="utf-8"))
    footer = spec["footer_text"]
    canvas = spec["canvas"]
    files: dict[Path, str] = {}
    ch = _chrome()
    spec["pages"] = [ch.home_page(), *spec["pages"]]  # Home is the first page and the entry point
    for page in spec["pages"]:
        if page.get("chrome", True):
            own = list(page["visuals"])
            title = [v for v in own if v["id"] == "title"]
            status = [v for v in own if v["id"] == "status"]
            rest = [v for v in own if v["id"] not in ("title", "status")]
            head = ch.header(page["id"])
            page["visuals"] = title + head + status + rest
    order = [p["id"] for p in spec["pages"]]
    page_ids = {pid: pid for pid in order}
    pages_dir = report_def / "pages"
    files[pages_dir / "pages.json"] = (
        json.dumps(
            {
                "$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
                "pageOrder": order,
                "activePageName": order[0],
            },
            indent=2,
        )
        + "\n"
    )
    for page in spec["pages"]:
        pdir = pages_dir / page["id"]
        pj = {
            "$schema": f"{SCHEMA}/page/2.1.0/schema.json",
            "name": page["id"],
            "displayName": page["title"],
            "displayOption": "FitToPage",
            "height": canvas["height"],
            "width": canvas["width"],
            # top-aligned canvas: the title band sits flush with the top edge of the view
            # instead of floating with a gap above it
            "objects": {
                "displayArea": [
                    {"properties": {"verticalAlignment": {"expr": {"Literal": {"Value": "'Top'"}}}}}
                ]
            },
        }
        if page.get("no_interaction"):  # {slicer id: [visual ids it must not filter]}
            pj["visualInteractions"] = [
                {
                    "source": _hash(page["id"], src),
                    "target": _hash(page["id"], tgt),
                    "type": "NoFilter",
                }
                for src, tgts in page["no_interaction"].items()
                for tgt in tgts
            ]
        if page.get("drill_through"):
            pj.update(_drillthrough(page["id"], page["drill_through"]["field"]))
        files[pdir / "page.json"] = json.dumps(pj, indent=2) + "\n"
        mobile = mobile_layout(page)
        for z, v in enumerate(page["visuals"]):
            vj = visual_json(page["id"], v, z, footer, len(page["visuals"]), page_ids)
            files[pdir / "visuals" / vj["name"] / "visual.json"] = json.dumps(vj, indent=2) + "\n"
            if v["id"] in mobile:
                mj = mobile_json(mobile[v["id"]], z)
                files[pdir / "visuals" / vj["name"] / "mobile.json"] = (
                    json.dumps(mj, indent=2) + "\n"
                )
    return files
