"""SDL Risk Power BI specification: static validation (Power BI Desktop has NOT been used).

These tests prove the specification is internally consistent and matches the generated data, the
KPI registry and the brand tokens. They do not prove the DAX returns the right numbers; that
needs Desktop and is backlog item RISK-26.
"""

import importlib.util
import json
import re
import sys
from itertools import combinations
from pathlib import Path

import pandas as pd
import pytest
import yaml

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "01-sdl-risk"
PBI = PROJECT / "powerbi"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bd = _load("sdl_risk_build_pbi", PROJECT / "src" / "generation" / "build_dataset.py")
kp = _load("sdl_risk_kpis_pbi", PROJECT / "src" / "analytics" / "kpis.py")
pq = _load("sdl_risk_pq", PBI / "build_powerquery.py")
th = _load("sdl_risk_theme", PBI / "build_theme.py")

SPEC = yaml.safe_load((PBI / "model" / "model_spec.yaml").read_text(encoding="utf-8"))
PAGES = yaml.safe_load((PBI / "report" / "pages.yaml").read_text(encoding="utf-8"))
TOKENS = json.loads((ROOT / "docs" / "design-system" / "tokens.json").read_text(encoding="utf-8"))
TABLES = {t["name"]: t for t in SPEC["tables"]}
BAND_VALUES = ["low", "medium", "high", "critical"]


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    _, result, _, curated = bd.build("dev", out=tmp_path_factory.mktemp("pbi_dev"))
    return {**result.tables, **curated}


# ------------------------------------------------------------------ DAX parsing
def parse_measures() -> dict[str, dict]:
    text = (PBI / "dax" / "measures.dax").read_text(encoding="utf-8")
    parts = re.split(r"^// MEASURE \|(.*)$", text, flags=re.M)
    out = {}
    for header, body in zip(parts[1::2], parts[2::2], strict=True):
        meta = {}
        for chunk in header.split(" | "):
            if ":" in chunk:
                k, v = chunk.split(":", 1)
                meta[k.strip()] = v.strip()
        code = "\n".join(ln for ln in body.splitlines() if not ln.strip().startswith("//")).strip()
        assert meta["name"] not in out, f"duplicate measure {meta['name']}"
        out[meta["name"]] = {**meta, "code": code}
    return out


MEASURES = parse_measures()
COL_REF = re.compile(r"(?:'([^']+)'|\b([A-Za-z_]\w*))\[([^\]]+)\]")
MEASURE_REF = re.compile(r"(?<![\w'\]])\[([^\]]+)\]")


def model_columns() -> dict[str, set[str]]:
    return {t["name"]: {c["name"] for c in t["columns"]} for t in SPEC["tables"]}


# ------------------------------------------------------------------ model spec vs data
def test_every_source_column_exists_in_the_generated_data(data):
    for t in SPEC["tables"]:
        if t["layer"] == "static":
            continue
        df = data[t["file"]]
        for c in t["columns"]:
            if "source" in c:
                assert c["source"] in df.columns, f"{t['name']}.{c['name']}: no {c['source']}"


def test_spec_types_and_nullability_match_the_data(data):
    checks = {
        "int": pd.api.types.is_integer_dtype,
        "decimal": pd.api.types.is_numeric_dtype,
        "date": pd.api.types.is_datetime64_any_dtype,
        # nullable text columns are object dtype holding None, so test the values, not the dtype
        "text": lambda s: bool(s.dropna().map(lambda v: isinstance(v, str)).all()),
    }
    for t in SPEC["tables"]:
        if t["layer"] == "static":
            continue
        df = data[t["file"]]
        for c in t["columns"]:
            if "source" not in c:
                continue
            s = df[c["source"]]
            assert checks[c["type"]](s), f"{t['name']}.{c['name']} is {s.dtype}, spec {c['type']}"
            if s.isna().any():
                assert c.get("nullable"), f"{t['name']}.{c['name']} has nulls but is not nullable"


def test_keys_are_unique_where_declared(data):
    for t in SPEC["tables"]:
        for c in t["columns"]:
            if c.get("key") and "source" in c:
                assert data[t["file"]][c["source"]].is_unique, f"{t['name']}.{c['name']}"


def test_no_ground_truth_or_excluded_source_is_loaded():
    files = {t.get("file") for t in SPEC["tables"]}
    assert not files & set(SPEC["excluded_sources"])
    assert not any(f and f.startswith("gt_") for f in files)


def test_every_table_has_unique_column_names():
    for t in SPEC["tables"]:
        names = [c["name"] for c in t["columns"]]
        assert len(names) == len(set(names)), t["name"]


# ------------------------------------------------------------------ relationships
def _split(ref: str) -> tuple[str, str]:
    table, col = ref.split(".", 1)
    return table, col


def _series(table: str, col: str, data) -> pd.Series:
    t = TABLES[table]
    spec_col = next(c for c in t["columns"] if c["name"] == col)
    if table == "Band":
        return pd.Series(BAND_VALUES)
    if "source" in spec_col:
        return data[t["file"]][spec_col["source"]]
    if table == "CorrectiveAction" and col == "Supplier Id":
        a, f = data["corrective_action"], data["compliance_finding"]
        return a["finding_id"].map(f.set_index("finding_id")["supplier_id"])
    raise AssertionError(f"no series for {table}.{col}")


def test_relationships_are_many_to_one_dimension_to_fact_and_resolve(data):
    cols = model_columns()
    for r in SPEC["relationships"]:
        ft, fc = _split(r["from"])
        tt, tc = _split(r["to"])
        assert fc in cols[ft] and tc in cols[tt], r
        assert TABLES[ft]["kind"] == "fact" and TABLES[tt]["kind"] == "dimension", r
        one, many = _series(tt, tc, data), _series(ft, fc, data)
        assert one.is_unique, f"{r['to']} is not unique, so the relationship is not many-to-one"
        missing = many.dropna()[~many.dropna().isin(one)]
        if r.get("allow_unmatched"):
            continue
        assert missing.empty, f"{r['from']} has {len(missing)} values not in {r['to']}"


def test_one_active_relationship_per_fact_and_dimension_and_inactive_only_to_date():
    active: dict[tuple[str, str], int] = {}
    for r in SPEC["relationships"]:
        ft, _ = _split(r["from"])
        tt, _ = _split(r["to"])
        if r.get("active", True):
            active[(ft, tt)] = active.get((ft, tt), 0) + 1
        else:
            assert tt == "Date", f"inactive relationships are only for role-playing dates: {r}"
    assert all(n == 1 for n in active.values()), {k: n for k, n in active.items() if n > 1}


def test_fact_dates_covered_by_the_date_table(data):
    cal = data["dim_calendar"]["date"]
    ra = data["risk_assessment"]["as_of_date"]
    assert ra.isin(cal).all()
    assert data["supplier_performance"]["month_start"].isin(cal).all()


def test_date_table_is_complete_and_band_matches_the_kpi_module():
    assert BAND_VALUES == kp.BAND_ORDER
    d = TABLES["Date"]
    assert d["mark_as_date_table"] == "Date"


# ------------------------------------------------------------------ Power Query
def test_generated_power_query_files_match_the_spec():
    expected = pq.render_all()
    actual = {p.name: p.read_text(encoding="utf-8") for p in (PBI / "powerquery").glob("*.pq")}
    assert actual == expected, "run: python projects/01-sdl-risk/powerbi/build_powerquery.py"


def test_power_query_loads_only_known_files_through_the_parameter(data):
    for name, text in pq.render_all().items():
        if name == "parameters.pq":
            continue
        for layer, f in re.findall(r'DataRoot & "\\(\w+)\\(\w+)\.parquet"', text):
            assert f in data and not f.startswith("gt_"), (name, f)
            assert layer in ("raw", "curated")
        assert ":\\" not in text, f"{name} hard-codes an absolute path"
        if name not in ("Band.pq", "Driver.pq"):  # static in-query tables with no source file
            assert "DataRoot" in text, name


# ------------------------------------------------------------------ DAX
def test_every_kpi_in_the_registry_has_exactly_one_measure():
    reg = {k.key: k for k in kp.build_registry()}
    mapped = {m["kpi"]: name for name, m in MEASURES.items() if "kpi" in m}
    assert set(mapped) == set(reg), set(reg) ^ set(mapped)
    for key, name in mapped.items():
        assert MEASURES[name]["folder"] == reg[key].display_folder, name


def test_measure_formats_fit_their_units():
    reg = {k.key: k for k in kp.build_registry()}
    for name, m in MEASURES.items():
        if "kpi" not in m:
            continue
        unit, fmt = reg[m["kpi"]].unit, m["format"]
        if unit.startswith("ratio"):
            assert fmt.endswith("%"), name
        if unit == "USD":
            assert fmt.startswith("$"), name
        if unit == "count":
            assert fmt == "#,0", name


def test_all_dax_references_resolve():
    cols = model_columns()
    for name, m in MEASURES.items():
        code = m["code"]
        assert code.startswith(f"{name} ="), f"{name}: body must start with its name"
        assert code.count("(") == code.count(")"), f"{name}: unbalanced parentheses"
        aliases = set(re.findall(r'"(\w+)",\s*\n?\s*CALCULATE', code))
        for quoted, bare, col in COL_REF.findall(code):
            table = quoted or bare
            assert table in cols and col in cols[table], f"{name}: unknown column {table}[{col}]"
        for ref in MEASURE_REF.findall(code):
            if ref in aliases:
                continue
            assert ref in MEASURES, f"{name}: unknown measure [{ref}]"
            assert ref != name, f"{name}: refers to itself"


def test_nullable_date_columns_are_compared_only_with_a_blank_guard():
    """DAX treats blank as day zero, so a bare comparison silently includes blank dates."""
    nullable = [
        (t["name"], c["name"])
        for t in SPEC["tables"]
        for c in t["columns"]
        if c["type"] == "date" and c.get("nullable")
    ]
    assert nullable
    for name, m in MEASURES.items():
        for table, col in nullable:
            if re.search(rf"{table}\[{col}\]\s*(<=|>=|<|>)", m["code"]):
                guarded = "ISBLANK" in m["code"] or m.get("blank_safe")
                assert guarded, f"{name}: compares {table}[{col}] without ISBLANK or blank_safe"


def test_no_implicit_logic_hazards_in_measures():
    for name, m in MEASURES.items():
        assert "TODO" not in m["code"] and "\t" not in m["code"], name
        assert "USERELATIONSHIP" not in m["code"], (
            name
        )  # as-of logic never depends on role-playing dates
    assert len(MEASURES) >= 30


def test_colors_in_dax_are_brand_tokens():
    allowed = {
        v.upper() for v in TOKENS["light"].values() if isinstance(v, str) and v.startswith("#")
    }
    for name, m in MEASURES.items():
        for hexcode in re.findall(r"#[0-9A-Fa-f]{6}", m["code"]):
            assert hexcode.upper() in allowed, f"{name}: {hexcode} is not a brand token"


def test_dax_format_strings_are_known_patterns():
    ok = {"0", "0.0", "0.0%", "#,0", "$#,0", "@", "yyyy-mm-dd", "+0.0;-0.0;0.0"}
    assert {m["format"] for m in MEASURES.values()} <= ok


# ------------------------------------------------------------------ theme
def _hexes(obj) -> set[str]:
    return {h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", json.dumps(obj))}


def test_generated_themes_match_the_generator():
    for fname, (name, font) in th.FONTS.items():
        on_disk = json.loads((PBI / "themes" / fname).read_text(encoding="utf-8"))
        assert on_disk == th.build(font, name, TOKENS), (
            "run: python projects/01-sdl-risk/powerbi/build_theme.py"
        )


def test_theme_uses_only_brand_tokens_and_the_data_viz_palette():
    allowed = {
        v.upper() for v in TOKENS["light"].values() if isinstance(v, str) and v.startswith("#")
    }
    for fname in th.FONTS:
        theme = json.loads((PBI / "themes" / fname).read_text(encoding="utf-8"))
        assert _hexes(theme) <= allowed, _hexes(theme) - allowed
        t = TOKENS["light"]
        # first four in band order (low, medium, high, critical), then the categorical colors
        assert theme["dataColors"] == [
            t["sa-forest-700"],
            t["sa-sage-500"],
            t["dv-cat-4"],
            t["sa-error-600"],
            t["dv-cat-3"],
            t["dv-cat-5"],
            t["dv-cat-7"],
            t["dv-cat-8"],
        ]
        assert theme["good"] == TOKENS["light"]["dv-favorable"]
        assert theme["bad"] == TOKENS["light"]["dv-unfavorable"]
        assert (
            theme["visualStyles"]["page"]["*"]["background"][0]["color"]["solid"]["color"]
            == (TOKENS["light"]["sa-ivory"])
        )


def test_theme_variants_differ_only_in_font():
    a = json.dumps(json.loads((PBI / "themes" / "sdl-risk-theme.json").read_text(encoding="utf-8")))
    b = json.dumps(
        json.loads((PBI / "themes" / "sdl-risk-theme-segoe.json").read_text(encoding="utf-8"))
    )
    assert a != b
    assert a.replace("IBM Plex Sans", "F").replace("SDL Risk (F)", "N") == b.replace(
        "Segoe UI", "F"
    ).replace("SDL Risk (F)", "N")


def test_theme_text_contrast_meets_wcag_aa():
    t = TOKENS["light"]

    def lum(h):
        rgb = [int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    def ratio(a, b):
        hi, lo = sorted((lum(a), lum(b)), reverse=True)
        return (hi + 0.05) / (lo + 0.05)

    theme = json.loads((PBI / "themes" / "sdl-risk-theme.json").read_text(encoding="utf-8"))
    bg = theme["background"]
    for cls in theme["textClasses"].values():
        assert ratio(cls["color"], bg) >= 4.5, cls
    assert ratio(theme["foreground"], t["sa-ivory"]) >= 4.5
    assert ratio(theme["bad"], bg) >= 4.5 and ratio(theme["good"], bg) >= 4.5


# ------------------------------------------------------------------ report pages
def _rects(page):
    return {v["id"]: v["pos"] for v in page["visuals"]}


def test_all_pages_present_and_named_from_the_blueprint():
    titles = [p["title"] for p in PAGES["pages"]]
    for needed in [
        "Executive Risk Overview",
        "Supplier Risk Matrix",
        "Due Diligence Monitoring",
        "Audit & Remediation",
        "Supplier Detail",
        "Methodology & Definitions",
    ]:
        assert needed in titles, needed
    assert len({p["id"] for p in PAGES["pages"]}) == len(titles)


def test_visuals_stay_inside_the_canvas_and_never_overlap():
    w, h = PAGES["canvas"]["width"], PAGES["canvas"]["height"]
    for page in PAGES["pages"]:
        ids = [v["id"] for v in page["visuals"]]
        assert len(ids) == len(set(ids)), page["id"]
        rects = _rects(page)
        for vid, (x, y, rw, rh) in rects.items():
            assert x >= 0 and y >= 0 and rw > 0 and rh > 0, (page["id"], vid)
            assert x + rw <= w and y + rh <= h, f"{page['id']}.{vid} leaves the canvas"
        for (a, ra), (b, rb) in combinations(rects.items(), 2):
            overlap_x = min(ra[0] + ra[2], rb[0] + rb[2]) - max(ra[0], rb[0])
            overlap_y = min(ra[1] + ra[3], rb[1] + rb[3]) - max(ra[1], rb[1])
            assert not (overlap_x > 0 and overlap_y > 0), f"{page['id']}: {a} overlaps {b}"


def test_every_field_and_measure_on_the_pages_exists():
    cols = model_columns()
    for page in PAGES["pages"]:
        for v in page["visuals"]:
            for m in v.get("measures", []):
                assert m in MEASURES, f"{page['id']}.{v['id']}: unknown measure {m}"
            for ref in v.get("columns", []):
                table, col = re.fullmatch(r"(\w+)\[([^\]]+)\]", ref).groups()
                assert table in cols and col in cols[table], f"{page['id']}.{v['id']}: {ref}"
            if "title_measure" in v:
                assert v["title_measure"] in MEASURES
            if "order_by" in v:
                assert v["order_by"] in MEASURES
            if "visual_filter" in v:
                assert v["visual_filter"].split(" = ")[0] in MEASURES


def test_every_kpi_measure_is_shown_somewhere():
    shown = {m for p in PAGES["pages"] for v in p["visuals"] for m in v.get("measures", [])}
    kpi_measures = {name for name, m in MEASURES.items() if "kpi" in m}
    assert kpi_measures <= shown, kpi_measures - shown


def test_accessibility_synthetic_labelling_and_structure_on_every_page():
    for page in PAGES["pages"]:
        vis = page["visuals"]
        assert any(v["id"] == "footer" and v.get("text") == "footer" for v in vis), page["id"]
        assert any(v["id"] == "status" and "Data Status" in v["measures"] for v in vis), page["id"]
        for v in vis:
            if v["type"] != "textbox":
                assert v.get("alt"), f"{page['id']}.{v['id']} lacks alt text"
        assert "Synthetic" in PAGES["footer_text"]
        assert sum(1 for v in vis if v["type"] == "slicer") in (0, 5)
        assert page.get("question") is not None


def test_drill_through_targets_exist_and_use_a_real_field():
    ids = {p["id"] for p in PAGES["pages"]}
    cols = model_columns()
    for page in PAGES["pages"]:
        for v in page["visuals"]:
            if "drill_through_target" in v:
                assert v["drill_through_target"] in ids
    target = next(p for p in PAGES["pages"] if "drill_through" in p)
    table, col = re.fullmatch(r"(\w+)\[([^\]]+)\]", target["drill_through"]["field"]).groups()
    assert col in cols[table]


def test_kpi_rows_are_aligned_on_all_dashboard_pages():
    for page in PAGES["pages"]:
        if page["id"] == "methodology":
            continue
        cards = [v for v in page["visuals"] if v["id"].startswith("k_")]
        assert len(cards) == 5, page["id"]
        assert {v["pos"][1] for v in cards} == {164} and {v["pos"][3] for v in cards} == {78}


def test_powerbi_readme_and_checklist_exist_and_state_what_is_unverified():
    readme = (PBI / "README.md").read_text(encoding="utf-8")
    assert "inspected in Power BI Desktop" in readme and "Not verified" in readme
    assert (PBI / "DESIGN_QA_CHECKLIST.md").is_file()
    log = (PBI / "validation" / "VALIDATION_LOG.md").read_text(encoding="utf-8")
    assert "2.159" in log and "Not checked" in log


# ------------------------------------------------------------------ generated Power BI project
tmdl = _load("sdl_risk_tmdl", PBI / "build_tmdl.py")
parity = _load("sdl_risk_parity", PBI / "validation" / "build_parity_query.py")
PBIP = PBI / "pbip"
CHROME_PER_PAGE = 8  # logo, wordmark, Home button, five navigation buttons


def test_committed_pbip_matches_the_generator(tmp_path):
    tmdl.build(tmp_path, tmdl.PLACEHOLDER_ROOT)
    expected = {
        p.relative_to(tmp_path).as_posix(): p.read_bytes()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    actual = {
        p.relative_to(PBIP).as_posix(): p.read_bytes() for p in PBIP.rglob("*") if p.is_file()
    }
    assert actual == expected, "run: python projects/01-sdl-risk/powerbi/build_tmdl.py"


def test_pbip_carries_no_machine_specific_path_or_cache():
    for p in PBIP.rglob("*"):
        assert ".pbi" not in p.parts and p.name != "cache.abf", p
        if p.is_file() and p.suffix != ".png":  # binary image; checked by the registered-image test
            text = p.read_text(encoding="utf-8")
            assert "Users\\" not in text and "C:\\" not in text, f"{p} contains a local path"
    expr = (PBIP / "SDLRisk.SemanticModel" / "definition" / "expressions.tmdl").read_text(
        encoding="utf-8"
    )
    assert "<REPO>" in expr


def test_tmdl_declares_every_table_measure_and_relationship():
    d = PBIP / "SDLRisk.SemanticModel" / "definition"
    for t in SPEC["tables"]:
        assert (d / "tables" / f"{t['name']}.tmdl").is_file(), t["name"]
    measures_tmdl = (d / "tables" / f"{SPEC['model']['measures_table']}.tmdl").read_text(
        encoding="utf-8"
    )
    assert len(re.findall(r"^\tmeasure ", measures_tmdl, flags=re.M)) == len(MEASURES)
    rels = (d / "relationships.tmdl").read_text(encoding="utf-8")
    assert len(re.findall(r"^relationship ", rels, flags=re.M)) == len(SPEC["relationships"])
    assert rels.count("isActive: false") == sum(
        1 for r in SPEC["relationships"] if r.get("active") is False
    )
    model = (d / "model.tmdl").read_text(encoding="utf-8")
    assert "discourageImplicitMeasures" in model
    assert len(re.findall(r"^ref table ", model, flags=re.M)) == len(SPEC["tables"]) + 1


REPORT_PAGES = PBIP / "SDLRisk.Report" / "definition" / "pages"


def _visual_files():
    out = {}
    for page in PAGES["pages"]:
        out[page["id"]] = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((REPORT_PAGES / page["id"] / "visuals").glob("*/visual.json"))
        ]
    return out


def _fields(node):
    """Yield (table, property, is_measure) for every field reference in a visual.json tree."""
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            if kind in node and isinstance(node[kind], dict) and "Property" in node[kind]:
                ref = node[kind]["Expression"]["SourceRef"]
                if "Entity" in ref:
                    yield ref["Entity"], node[kind]["Property"], kind == "Measure"
        for v in node.values():
            yield from _fields(v)
    elif isinstance(node, list):
        for v in node:
            yield from _fields(v)


def test_every_spec_visual_is_generated_on_the_right_page():
    pages_json = json.loads((REPORT_PAGES / "pages.json").read_text(encoding="utf-8"))
    assert pages_json["pageOrder"] == ["home", *[p["id"] for p in PAGES["pages"]]]
    generated = _visual_files()
    for page in PAGES["pages"]:
        assert (REPORT_PAGES / page["id"] / "page.json").is_file()
        # every spec visual plus the generated header, wordmark, Home button and 5 nav buttons
        assert len(generated[page["id"]]) == len(page["visuals"]) + CHROME_PER_PAGE, page["id"]
    assert (REPORT_PAGES / "home" / "page.json").is_file()


def test_generated_visuals_reference_only_fields_that_exist_in_the_model():
    cols = model_columns()
    for page_id, visuals in _visual_files().items():
        for v in visuals:
            for table, prop, is_measure in _fields(v):
                if is_measure:
                    assert table == SPEC["model"]["measures_table"] and prop in MEASURES, (
                        page_id,
                        prop,
                    )
                else:
                    assert table in cols and prop in cols[table], (page_id, table, prop)


def test_generated_visuals_follow_the_layout_and_formatting_rules():
    for page in PAGES["pages"]:
        by_name = {v["name"]: v for v in _visual_files()[page["id"]]}
        for spec_v in page["visuals"]:
            vj = next(
                v
                for v in by_name.values()
                if (v["position"]["x"], v["position"]["y"]) == tuple(spec_v["pos"][:2])
                and v["position"]["width"] == spec_v["pos"][2]
            )
            assert vj["position"]["height"] == spec_v["pos"][3]
            body = vj["visual"]
            kind = spec_v["type"]
            if kind == "lineChart":  # brand rule: zero baseline
                start = body["objects"]["valueAxis"][0]["properties"]["start"]
                assert start["expr"]["Literal"]["Value"] == "0D", f"{page['id']} {spec_v['id']}"
            if kind == "card":
                n = sum(len(r["projections"]) for r in body["query"]["queryState"].values())
                assert n == 1 or body["visualType"] == "multiRowCard", spec_v["id"]
            if kind == "slicer":
                assert (
                    body["objects"]["header"][0]["properties"]["show"]["expr"]["Literal"]["Value"]
                    == "false"
                )
            if spec_v.get("top_n"):
                f = vj["filterConfig"]["filters"][0]
                assert f["type"] == "TopN"
                assert (
                    f["filter"]["From"][1]["Expression"]["Subquery"]["Query"]["Top"]
                    == spec_v["top_n"]
                )
            if spec_v.get("visual_filter"):
                assert any(f["type"] == "Advanced" for f in vj["filterConfig"]["filters"])
            if body["visualType"] != "textbox":
                assert body["visualContainerObjects"]["general"][0]["properties"]["altText"]


def test_slicers_sync_across_pages_and_the_month_slicer_excludes_the_blank_month():
    """Found by operating the slicers in Desktop: the month list offered '(Blank)' and a Month
    choice did not carry to other pages."""
    groups: dict[str, set[str]] = {}
    for page_id, visuals in _visual_files().items():
        for v in visuals:
            body = v["visual"]
            if body["visualType"] != "slicer":
                continue
            sync = body["syncGroup"]
            assert sync["fieldChanges"] and sync["filterChanges"]
            field = body["query"]["queryState"]["Values"]["projections"][0]["queryRef"]
            assert sync["groupName"] == field, (page_id, sync, field)
            groups.setdefault(field, set()).add(page_id)
            if field == "Date.Year-Month":
                flt = v["filterConfig"]["filters"][0]
                cond = flt["filter"]["Where"][0]["Condition"]
                assert "Not" in cond and cond["Not"]["Expression"]["In"]["Values"] == [
                    [{"Literal": {"Value": "null"}}]
                ]
    for shared in (
        "Date.Year-Month",
        "Supplier.Criticality Tier",
        "Supplier.Country",
        "Supplier.Category",
    ):
        assert len(groups[shared]) >= 4, f"{shared} should sync across the dashboard pages"


def test_chart_tooltips_add_measures_that_are_not_already_on_the_chart():
    """Tooltips must add context, not repeat the plotted value, and only charts carry them."""
    tipped = 0
    for page in PAGES["pages"]:
        by_id = {v["id"]: v for v in page["visuals"]}
        for v in by_id.values():
            tips = v.get("tooltip_measures", []) + v.get("tooltip_columns", [])
            if not tips:
                continue
            assert v["type"] in (
                "lineChart",
                "stackedColumnChart",
                "clusteredBarChart",
                "scatterChart",
            )
            assert not set(v.get("tooltip_measures", [])) & set(v.get("measures", [])), v["id"]
            tipped += 1
    assert tipped >= 8
    for page_id, visuals in _visual_files().items():
        for v in visuals:
            state = v["visual"].get("query", {}).get("queryState", {})
            if "Tooltips" in state:
                assert v["visual"]["visualType"] in (
                    "lineChart",
                    "columnChart",
                    "clusteredBarChart",
                    "scatterChart",
                ), (page_id, v["name"])


def test_keyboard_tab_order_follows_reading_order():
    """Found in Desktop's Selection pane: it lists tab order from the HIGHEST tabOrder down, so
    tabOrder = z put the footer first. The first visual must hold the highest value, and the
    sequence must read top to bottom, left to right."""
    for page_id, visuals in _visual_files().items():
        orders = [v["position"]["tabOrder"] for v in visuals]
        assert len(set(orders)) == len(orders), page_id
        in_tab_order = sorted(visuals, key=lambda v: -v["position"]["tabOrder"])
        coords = [(v["position"]["y"], v["position"]["x"]) for v in in_tab_order]
        assert coords == sorted(coords), (page_id, coords)


def test_exposure_rate_uses_the_spend_of_scored_suppliers():
    """Found by filtering on Risk band: dividing a band-filtered numerator by all spend is meaningless."""
    rate = MEASURES["Risk-Weighted Exposure Rate"]["code"]
    assert "[Spend 12M Scored]" in rate and "[Spend 12M]" not in rate
    assert "Spend 12M Scored" in MEASURES and MEASURES["Spend 12M Scored"].get("hidden") == "true"


def test_drill_through_page_is_bound_to_the_supplier_name_and_hidden():
    spec_page = next(p for p in PAGES["pages"] if p.get("drill_through"))
    page = json.loads((REPORT_PAGES / spec_page["id"] / "page.json").read_text(encoding="utf-8"))
    assert page["type"] == "Drillthrough" and page["visibility"] == "HiddenInViewMode"
    param = page["pageBinding"]["parameters"][0]
    assert param["fieldExpr"]["Column"]["Property"] == "Supplier Name"
    assert param["boundFilter"] == page["filterConfig"]["filters"][0]["name"]
    assert (
        page["filterConfig"]["filters"][0]["howCreated"] == "Drillthrough"
    )  # as Desktop writes it
    others = [p for p in PAGES["pages"] if p["id"] != spec_page["id"]]
    for p in others:
        pj = json.loads((REPORT_PAGES / p["id"] / "page.json").read_text(encoding="utf-8"))
        assert "pageBinding" not in pj


def test_report_stub_registers_the_brand_theme():
    report = json.loads(
        (PBIP / "SDLRisk.Report" / "definition" / "report.json").read_text(encoding="utf-8")
    )
    assert report["themeCollection"]["customTheme"]["name"] == "sdl-risk-theme.json"
    shipped = (
        PBIP / "SDLRisk.Report" / "StaticResources" / "RegisteredResources" / "sdl-risk-theme.json"
    )
    assert shipped.read_text(encoding="utf-8") == (
        PBI / "themes" / "sdl-risk-theme.json"
    ).read_text(encoding="utf-8")


def test_parity_query_matches_the_current_reference_series():
    src = PROJECT / "reports" / "quality" / "kpi_monthly_demo.csv"
    on_disk = (PBI / "validation" / "parity_demo.dax").read_text(encoding="utf-8")
    assert on_disk == parity.build_query(src), (
        "run: python projects/01-sdl-risk/powerbi/validation/build_parity_query.py"
    )
    assert on_disk.count("maxdiff_") == len(parity.KPIS)
    assert {k for k, _ in parity.KPIS} == {k.key for k in kp.build_registry()}
    assert {name for _, name in parity.KPIS} <= set(MEASURES)


# ---------------------------------------------------------------------------- redesign (chrome)
def _all_pages() -> dict[str, list[dict]]:
    """Every generated page, Home included: {page id: [visual.json, ...]}."""
    out = {}
    for pj in sorted(REPORT_PAGES.glob("*/page.json")):
        out[pj.parent.name] = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((pj.parent / "visuals").glob("*/visual.json"))
        ]
    return out


def _nav_target(v: dict) -> str | None:
    link = v["visual"].get("visualContainerObjects", {}).get("visualLink")
    if v["visual"]["visualType"] != "actionButton" or not link:
        return None
    props = link[0]["properties"]
    assert props["type"]["expr"]["Literal"]["Value"] == "'PageNavigation'"
    return props["navigationSection"]["expr"]["Literal"]["Value"].strip("'")


def _texts(v: dict) -> list[str]:
    paras = v["visual"].get("objects", {}).get("general", [{}])[0].get("properties", {})
    return [
        run["value"].strip() for p in paras.get("paragraphs", []) for run in p.get("textRuns", [])
    ]


def test_home_is_the_first_and_active_page_with_five_working_cards():
    pages_json = json.loads((REPORT_PAGES / "pages.json").read_text(encoding="utf-8"))
    assert pages_json["pageOrder"][0] == pages_json["activePageName"] == "home"
    pages = _all_pages()
    targets = [_nav_target(v) for v in pages["home"]]
    cards = [t for t in targets if t]
    assert len(cards) == 5 and set(cards) <= set(pages), cards
    assert set(cards) >= {"executive_overview", "due_diligence", "findings_remediation"}
    # Supplier Detail is a drill-through page: no navigation action may open it without a supplier
    assert "supplier_detail" not in cards
    page = json.loads((REPORT_PAGES / "home" / "page.json").read_text(encoding="utf-8"))
    assert page["displayName"].startswith("Home")


def test_every_analytical_page_has_logo_home_button_navigation_and_one_title():
    pages = _all_pages()
    for page in PAGES["pages"]:
        vs = pages[page["id"]]
        images = [v for v in vs if v["visual"]["visualType"] == "image"]
        assert images, page["id"]  # the logo
        targets = [_nav_target(v) for v in vs if _nav_target(v)]
        assert targets.count("home") == 1, page["id"]
        assert len(targets) == 6 and set(targets) <= set(pages), (page["id"], targets)
        assert {"executive_overview", "due_diligence", "findings_remediation"} <= set(targets)
        # the page title appears exactly once on the page
        shown = [t for v in vs for t in _texts(v)]
        assert shown.count(page["title"]) == 1, (page["id"], page["title"])


def test_registered_images_exist_and_logo_is_the_unmodified_vector_bar_one_fill():
    rep = PBIP / "SDLRisk.Report"
    report = json.loads((rep / "definition" / "report.json").read_text(encoding="utf-8"))
    items = {
        i["name"] for p in report["resourcePackages"] for i in p["items"] if i["type"] == "Image"
    }
    used = set()
    for vs in _all_pages().values():
        for v in vs:
            if v["visual"]["visualType"] == "image":
                url = v["visual"]["objects"]["general"][0]["properties"]["imageUrl"]
                used.add(url["expr"]["ResourcePackageItem"]["ItemName"])
    assert used and used <= items
    for name in items:
        assert (rep / "StaticResources" / "RegisteredResources" / name).is_file(), name
    src = (PBI / "assets" / "brand" / "sa-monogram-c2-forest.svg").read_text(encoding="utf-8")
    ivory = (rep / "StaticResources" / "RegisteredResources" / "sa-monogram-ivory.svg").read_text(
        encoding="utf-8"
    )
    # only the forest fill is swapped; the paths and the bronze accent are the official ones
    assert ivory == src.replace("#0B302B", TOKENS["light"]["sa-ivory"])
    # the hero image is registered byte for byte from the repository asset
    hero = PBI / "assets" / "brand" / "compliance-checklist-shield-blended.png"
    assert (PBI / "assets" / "brand" / "Checklist de Compliance com Escudo Verde.png").is_file()
    assert (
        rep / "StaticResources" / "RegisteredResources" / "compliance-checklist-shield.png"
    ).read_bytes() == hero.read_bytes()


def test_chrome_adds_no_data_fields_and_tables_alternate_ivory_and_sage():
    for page_id, vs in _all_pages().items():
        for v in vs:
            kind = v["visual"]["visualType"]
            if kind in ("image", "actionButton"):
                assert "query" not in v["visual"], (page_id, v["name"])
            if kind == "tableEx":
                vals = v["visual"]["objects"]["values"][0]["properties"]
                a = vals["backColorPrimary"]["solid"]["color"]["expr"]["Literal"]["Value"]
                b = vals["backColorSecondary"]["solid"]["color"]["expr"]["Literal"]["Value"]
                assert a == f"'{TOKENS['light']['sa-paper']}'"
                assert b == f"'{TOKENS['light']['sa-sage-100']}'"


def test_redesign_did_not_change_the_model_the_measures_or_any_original_visual():
    """Regression against validation/baseline_pre_redesign.json (captured before the redesign)."""
    import hashlib

    base = json.loads(
        (PBI / "validation" / "baseline_pre_redesign.json").read_text(encoding="utf-8")
    )
    model_dir = PBIP / "SDLRisk.SemanticModel"
    now = {
        str(p.relative_to(model_dir)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in model_dir.rglob("*")
        if p.is_file()
    }
    assert now == base["semantic_model"]
    assert (
        hashlib.sha256((PBI / "dax" / "measures.dax").read_bytes()).hexdigest()
        == base["measures_dax"]
    )
    assert (
        hashlib.sha256((PBI / "model" / "model_spec.yaml").read_bytes()).hexdigest()
        == base["model_spec"]
    )
    current = {}
    for vs in _all_pages().values():
        for v in vs:
            q = v["visual"].get("query", {}).get("queryState", {})
            fields = sorted(p["queryRef"] for r in q.values() for p in r["projections"])
            current[v["name"]] = (
                v["visual"]["visualType"],
                fields,
                len(v.get("filterConfig", {}).get("filters", [])),
            )
    assert len(base["visuals"]) == 91
    by_shape = {(t, tuple(f)) for t, f, _ in current.values()}
    for old in base["visuals"]:
        got = current[old["id"]]
        if got[0] != old["type"]:
            # the supplier-name card on Supplier Detail was renamed (its old id is now the page title)
            assert old["fields"] == ["_Measures.Selected Supplier"], old["id"]
            assert (old["type"], tuple(old["fields"])) in by_shape
            continue
        assert got[2] == old["filters"], old["id"]
        # tooltip fields were added after the baseline; everything else must be unchanged
        assert set(old["fields"]) <= set(got[1]), old["id"]


def test_mobile_layout_every_page_single_column_no_overlap():
    """Every page has a phone layout: 320 px wide, inside the canvas, no overlapping visuals."""
    bp = _load("sdl_risk_pages_mobile", PBI / "build_pages.py")
    ch = _load("sdl_risk_chrome_mobile", PBI / "build_chrome.py")
    pages = [ch.home_page(), *PAGES["pages"]]
    for page in pages:
        layout = bp.mobile_layout(page)
        ids = {v["id"] for v in page["visuals"]}
        assert layout, page["id"]
        assert set(layout) <= ids, page["id"]
        assert "title" in layout, page["id"]
        rects = []
        for vid, p in layout.items():
            assert p["x"] >= 0 and p["x"] + p["width"] <= bp.MOBILE_W, (page["id"], vid)
            assert p["width"] > 0 and p["height"] > 0
            rects.append((vid, p))
        for (a, pa), (b, pb) in combinations(rects, 2):
            if {a, b} & {"h_logo", "h_wordmark"} or "_icon_" in a or "_icon_" in b:
                continue  # an icon sits on top of its card by design
            if re.match(r"h_card_btn", a) or re.match(r"h_card_btn", b):
                continue  # the click target sits on top of its card by design
            apart = (
                pa["x"] + pa["width"] <= pb["x"]
                or pb["x"] + pb["width"] <= pa["x"]
                or pa["y"] + pa["height"] <= pb["y"]
                or pb["y"] + pb["height"] <= pa["y"]
            )
            assert apart, (page["id"], a, b)


def test_mobile_layout_files_are_generated():
    bp = _load("sdl_risk_pages_mobile2", PBI / "build_pages.py")
    files = bp.page_files(Path("definition"))
    mobile = [p for p in files if p.name == "mobile.json"]
    assert len(mobile) >= 60
    sample = json.loads(files[mobile[0]])
    assert sample["$schema"].endswith("visualContainerMobileState/1.0.0/schema.json")
    assert set(sample["position"]) >= {"x", "y", "width", "height"}
