"""SDL Integrity Power BI specification: static validation (no Power BI Desktop needed).

These tests prove the specification is internally consistent and matches the generated data, the KPI
registry and the Design System 2.0 tokens, and that the committed PBIP equals what the generators
write. They do not prove the DAX returns the right numbers; that is the parity run recorded in
powerbi/validation/VALIDATION_LOG.md.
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
PROJECT = ROOT / "projects" / "05-sdl-integrity"
PBI = PROJECT / "powerbi"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


bd = _load("sdl_intg_build_pbi", PROJECT / "src" / "generation" / "build_dataset.py")
kp = _load("sdl_intg_kpis_pbi", PROJECT / "src" / "analytics" / "kpis.py")
tri = _load("sdl_intg_triage_pbi", PROJECT / "src" / "simulation" / "triage.py")
det = _load("sdl_intg_detection_pbi", PROJECT / "src" / "analytics" / "detection.py")
pq = _load("sdl_intg_pq", PBI / "build_powerquery.py")
th = _load("sdl_intg_theme", PBI / "build_theme.py")
tmdl = _load("sdl_intg_tmdl", PBI / "build_tmdl.py")
chrome = _load("sdl_intg_chrome_t", PBI / "build_chrome.py")
parity = _load("sdl_intg_parity", PBI / "validation" / "build_parity_query.py")

SPEC = yaml.safe_load((PBI / "model" / "model_spec.yaml").read_text(encoding="utf-8"))
PAGES = yaml.safe_load((PBI / "report" / "pages.yaml").read_text(encoding="utf-8"))
DS = json.loads(
    (ROOT / "docs" / "design-system" / "v2" / "tokens.json").read_text(encoding="utf-8")
)
DS_HEX = {v.upper() for v in {**DS["primitives"], **DS["derived"]}.values()}
TABLES = {t["name"]: t for t in SPEC["tables"]}


def tok(name: str) -> str:
    return DS["primitives"].get(name) or DS["derived"][name]


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    _, result, _, tables = bd.build("dev", out=tmp_path_factory.mktemp("intg_pbi_dev"))
    return {**result.tables, **tables}


def _rows(t: dict, df: pd.DataFrame) -> pd.DataFrame:
    """The rows the Power Query keeps (row_filter or the M condition of RulePrecision)."""
    if t.get("row_filter"):
        return df[df[t["row_filter"]]]
    if t.get("row_filter_m"):
        assert t["row_filter_m"] == '[rule_id] <> "IF"'
        return df[df["rule_id"] != "IF"]
    return df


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
        "bool": pd.api.types.is_bool_dtype,
        "text": lambda s: bool(s.dropna().map(lambda v: isinstance(v, str)).all()),
    }
    for t in SPEC["tables"]:
        if t["layer"] == "static":
            continue
        df = _rows(t, data[t["file"]])
        for c in t["columns"]:
            if "source" not in c:
                continue
            s = df[c["source"]]
            assert checks[c["type"]](s), f"{t['name']}.{c['name']} is {s.dtype}, spec {c['type']}"
            if s.isna().any():
                assert c.get("nullable"), f"{t['name']}.{c['name']} has nulls but is not nullable"
            if c["type"] == "decimal":  # Power BI cannot load an infinite value
                assert not s.isin([float("inf"), float("-inf")]).any(), f"{t['name']}.{c['name']}"


def test_keys_are_unique_where_declared(data):
    for t in SPEC["tables"]:
        for c in t["columns"]:
            if c.get("key") and "source" in c:
                assert data[t["file"]][c["source"]].is_unique, f"{t['name']}.{c['name']}"


def test_no_ground_truth_or_excluded_source_is_loaded():
    files = {t.get("file") for t in SPEC["tables"]}
    assert not files & set(SPEC["excluded_sources"])
    assert not any(f and f.startswith("gt_") for f in files)
    for name, text in pq.render_all().items():
        assert "gt_" not in text, name


def test_every_table_has_unique_column_names_and_a_sort_target():
    for t in SPEC["tables"]:
        names = [c["name"] for c in t["columns"]]
        assert len(names) == len(set(names)), t["name"]
        for c in t["columns"]:
            if c.get("sort_by"):
                assert c["sort_by"] in names, (t["name"], c["name"])


def test_sort_columns_map_one_to_one_or_many_to_one(data):
    """Power BI refuses a sort-by column with more than one value per value of the sorted column."""
    for t in SPEC["tables"]:
        if t["layer"] == "static":
            continue
        df = data[t["file"]]
        src = {c["name"]: c.get("source") for c in t["columns"]}
        by_name = {c["name"]: c for c in t["columns"]}
        for c in t["columns"]:
            if not c.get("sort_by"):
                continue
            target = by_name[c["sort_by"]]
            if "rank_of" in target:  # an order column built in Power Query from the labels
                assert target["rank_of"] == c["name"] and c.get("labels"), (t["name"], c["name"])
                assert set(df[c["source"]].dropna().unique()) <= set(c["labels"]), t["name"]
                continue
            per = df.groupby(c["source"])[src[c["sort_by"]]].nunique()
            assert (per == 1).all(), (t["name"], c["name"])


def test_scenario_tables_are_kept_apart_from_the_observed_facts():
    """Simulated results relate only to Scenario and ScenarioMetric, never to Month or the rest."""
    for r in SPEC["relationships"]:
        ft, _ = r["from"].split(".", 1)
        tt, _ = r["to"].split(".", 1)
        if ft.startswith("Scenario"):
            assert tt in ("Scenario", "ScenarioMetric"), r
        else:
            assert tt not in ("Scenario", "ScenarioMetric"), r
    for name in ("ScenarioKpi", "ScenarioDelta"):
        assert any(c["name"] == "Data Origin" for c in TABLES[name]["columns"])


def test_analytical_and_scenario_tables_carry_their_origin_in_the_data(data):
    for name in ("ModelScore", "ModelEvaluation", "RecallByClass", "PrCurve", "RulePrecision"):
        assert any(c["name"] == "Data Origin" for c in TABLES[name]["columns"]), name
        assert (data[TABLES[name]["file"]]["data_origin"] == "analytical_estimate").all(), name
    for name in ("ScenarioKpi", "ScenarioDelta"):
        assert (data[TABLES[name]["file"]]["data_origin"] == "scenario").all(), name


def test_filter_paths_are_unambiguous():
    """Supplier is not related to Category; ModelScore reaches the dimensions only through
    Invoice; Case has no relationship to Month (its measures read the Month selection)."""
    pairs = {(r["from"].split(".")[0], r["to"].split(".")[0]) for r in SPEC["relationships"]}
    assert ("Supplier", "Category") not in pairs and ("Category", "Supplier") not in pairs
    assert all(TABLES[a]["kind"] == "fact" for a, _ in pairs)
    assert {b for a, b in pairs if a == "ModelScore"} == {"Invoice"}
    assert {b for a, b in pairs if a == "Case"} == {"Category", "Supplier"}
    assert not {a for a, b in pairs if b == "Invoice"} - {"ModelScore"}


# ------------------------------------------------------------------ relationships
def _split(ref: str) -> tuple[str, str]:
    table, col = ref.split(".", 1)
    return table, col


def _series(table: str, col: str, data) -> pd.Series:
    t = TABLES[table]
    static = {
        "Scenario": lambda: [k for k, _, _ in pq.scenarios()],
        "ScenarioMetric": lambda: [k for k, _, _ in pq.metrics()],
        "Rule": lambda: [x["rule_id"] for x in pq.rules()],
        "Method": lambda: [k for k, _, _ in pq.methods()],
        "Split": lambda: [k for k, _ in pq.splits()],
    }
    if table in static:
        return pd.Series(static[table]())
    spec_col = next(c for c in t["columns"] if c["name"] == col)
    return _rows(t, data[t["file"]])[spec_col["source"]]


def test_relationships_are_many_to_one_and_resolve(data):
    cols = model_columns()
    for r in SPEC["relationships"]:
        ft, fc = _split(r["from"])
        tt, tc = _split(r["to"])
        assert fc in cols[ft] and tc in cols[tt], r
        assert TABLES[ft]["kind"] == "fact", r
        assert TABLES[tt]["kind"] == "dimension" or (ft, tt) == ("ModelScore", "Invoice"), r
        one, many = _series(tt, tc, data), _series(ft, fc, data)
        assert one.is_unique, f"{r['to']} is not unique, so the relationship is not many-to-one"
        missing = many.dropna()[~many.dropna().isin(one)]
        assert missing.empty, f"{r['from']} has {len(missing)} values not in {r['to']}"


def test_every_relationship_is_active_and_unique_per_table_pair():
    pairs = [(_split(r["from"])[0], _split(r["to"])[0]) for r in SPEC["relationships"]]
    assert len(pairs) == len(set(pairs))
    assert all(r.get("active", True) for r in SPEC["relationships"])


def test_python_kpis_filter_by_the_same_columns_the_model_relates():
    """kpis.select filters the curated tables by period_key, category_id and supplier_id: the
    model reaches them through those columns (and the department and rule keys)."""
    src = {(t["name"], c["name"]): c.get("source") for t in SPEC["tables"] for c in t["columns"]}
    for r in SPEC["relationships"]:
        ft, fc = _split(r["from"])
        if ft in ("Invoice", "Alert", "PurchaseOrder", "Payment", "Case"):
            assert src[(ft, fc)] in (
                "period_key",
                "category_id",
                "supplier_id",
                "department_id",
                "rule_id",
            ), r
    assert src[("Month", "Year")] == "year"


# ------------------------------------------------------------------ Power Query
def test_generated_power_query_files_match_the_spec():
    expected = pq.render_all()
    actual = {p.name: p.read_text(encoding="utf-8") for p in (PBI / "powerquery").glob("*.pq")}
    assert actual == expected, "run: python projects/05-sdl-integrity/powerbi/build_powerquery.py"


def test_power_query_loads_only_known_files_through_the_parameter(data):
    for name, text in pq.render_all().items():
        if name == "parameters.pq":
            continue
        for layer, f in re.findall(r'DataRoot & "\\(\w+)\\(\w+)\.parquet"', text):
            assert f in data and not f.startswith("gt_"), (name, f)
            assert layer in ("raw", "curated")
        assert ":\\" not in text, f"{name} hard-codes an absolute path"
        if TABLES[name.removesuffix(".pq")]["layer"] != "static":
            assert "DataRoot" in text, name


def test_static_tables_follow_the_config_detection_and_triage():
    cfg = yaml.safe_load((PROJECT / "config.yaml").read_text(encoding="utf-8"))
    assert [k for k, _, _ in pq.scenarios()] == list(cfg["scenarios"])
    assert [k for k, _, _ in pq.metrics()] == list(tri.KPIS)
    for k, n, _ in pq.metrics():
        assert n == tri.KPI_LABELS[k].replace(" (CU)", ""), k
    assert pq.rules() == cfg["detection"]["rules"]
    assert [k for k, _, _ in pq.methods()] == list(det.METHODS)
    assert [k for k, _ in pq.splits()] == ["test", "validation", "train"]
    labels = dict(pq.splits())
    assert labels["train"] == "Train 2024-01 to 2024-12"
    assert labels["test"] == "Test 2025-07 to 2025-12"


def test_scenario_keys_in_the_data_are_all_known(data):
    known = {k for k, _, _ in pq.metrics()}
    keys = {k for k, _, _ in pq.scenarios()}
    for name in ("scenario_kpi", "scenario_delta"):
        assert set(data[name]["kpi"]) <= known, name
        assert set(data[name]["scenario_key"]) <= keys, name
    assert "T1" not in set(data["scenario_delta"]["scenario_key"])  # the baseline has no delta


# ------------------------------------------------------------------ DAX
def test_every_kpi_in_the_registry_has_exactly_one_measure_with_its_name():
    reg = {k.key: k for k in kp.build_registry()}
    mapped = {m["kpi"]: name for name, m in MEASURES.items() if "kpi" in m}
    assert set(mapped) == set(reg), set(reg) ^ set(mapped)
    for key, name in mapped.items():
        assert name == reg[key].name, (key, name)


def test_measure_formats_fit_their_units():
    reg = {k.key: k for k in kp.build_registry()}
    for name, m in MEASURES.items():
        if "kpi" not in m:
            continue
        unit = reg[m["kpi"]].unit
        if unit == "ratio" and "leverage" not in m["kpi"]:
            assert m["format"].endswith("%"), name
        if unit == "CU":
            assert "#,0" in m["format"], name


def test_dax_format_strings_are_known_patterns():
    ok = {
        "0",
        "0.00",
        "0.0%",
        "0.00%",
        "0.000",
        "#,0",
        "#,0.0",
        "#,0.###",
        "+#,0;-#,0;0",
        "+0.0%;-0.0%;0.0%",
        "+#,0.###;-#,0.###;0",
        "@",
    }
    assert {m["format"] for m in MEASURES.values()} <= ok


def test_all_dax_references_resolve():
    cols = model_columns()
    for name, m in MEASURES.items():
        code = m["code"]
        assert code.startswith(f"{name} ="), f"{name}: body must start with its name"
        assert code.count("(") == code.count(")"), f"{name}: unbalanced parentheses"
        aliases = set(re.findall(r'"(@?\w+)"\s*,', code))
        for quoted, bare, col in COL_REF.findall(code):
            table = quoted or bare
            assert table in cols and col in cols[table], f"{name}: unknown column {table}[{col}]"
        for ref in MEASURE_REF.findall(code):
            if ref in aliases:
                continue
            assert ref in MEASURES, f"{name}: unknown measure [{ref}]"
            assert ref != name, f"{name}: refers to itself"


def test_case_measures_read_the_month_selection_like_kpis_select():
    """Case is not related to Month: opened and closed cases follow the selected period keys, the
    backlog is taken at the last selected month end, and without a Month filter every case counts."""
    for name in ("Cases Opened", "Cases Closed", "_Closed Case Days", "_Closed Cases With Finding"):
        code = MEASURES[name]["code"]
        assert "ISFILTERED ( Month )" in code and "TREATAS ( VALUES ( Month[Period Key] )" in code
    assert "'Case'[Opened Period Key]" in MEASURES["Cases Opened"]["code"]
    assert "'Case'[Closed Period Key]" in MEASURES["Cases Closed"]["code"]
    back = MEASURES["Investigation Backlog"]["code"]
    assert "MAX ( Month[Month End] )" in back and "'Case'[Closed Date] > AsOf" in back
    assert '<> "No issue"' in MEASURES["_Closed Cases With Finding"]["code"]


def test_model_measures_follow_the_evaluation_protocol():
    """One method and one split (test by default); blank under a period, category or supplier."""
    ctx = MEASURES["_Model Context"]["code"]
    for f in ("ISFILTERED ( Month )", "ISFILTERED ( Category )", "ISFILTERED ( Supplier )"):
        assert f in ctx
    assert "HASONEVALUE ( Method[Method Key] )" in ctx
    for name in ("Model Precision", "Model Recall", "False Positive Rate", "Exposure Capture"):
        assert "[_Model Context] = 1" in MEASURES[name]["code"], name
    for name in [n for n in MEASURES if n.startswith("_Eval ")]:
        assert 'Split[Split Key] = "test"' in MEASURES[name]["code"], name


def test_measures_use_the_labels_and_rules_the_power_query_writes():
    labels = {
        c["name"]: c["labels"]
        for t in SPEC["tables"]
        for c in t["columns"]
        if c.get("labels") and t["name"] in ("Invoice", "Case")
    }
    um = MEASURES["Unmatched Invoice Value"]["code"]
    for code in ("price_variance", "no_receipt"):
        assert f'"{labels["Match Status"][code]}"' in um, code
    assert f'"{labels["Risk Tier"]["high"]}"' in MEASURES["High-Tier Invoices"]["code"]
    assert labels["Outcome"]["no_issue"] == "No issue"
    dup = [r["rule_id"] for r in pq.rules() if r["family"] == "duplicate"]
    assert (
        dup == ["R01", "R02"] and '{ "R01", "R02" }' in MEASURES["Duplicate Invoice Alerts"]["code"]
    )


def test_no_userelationship_and_no_hard_coded_colors():
    for name, m in MEASURES.items():
        assert "USERELATIONSHIP" not in m["code"], name
        for hexcode in re.findall(r"#[0-9A-Fa-f]{6}", m["code"]):
            assert hexcode.upper() in DS_HEX, f"{name}: {hexcode} is not a DS 2.0 token"


def test_no_hazards_and_enough_measures():
    for name, m in MEASURES.items():
        assert "TODO" not in m["code"] and "\t" not in m["code"], name
    assert len(MEASURES) >= 50


# ------------------------------------------------------------------ theme (Design System 2.0)
def _hexes(obj) -> set[str]:
    return {h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", json.dumps(obj))}


def test_generated_themes_match_the_generator():
    for fname, (name, font) in th.FONTS.items():
        on_disk = json.loads((PBI / "themes" / fname).read_text(encoding="utf-8"))
        assert on_disk == th.build(font, name, DS), (
            "run: python projects/05-sdl-integrity/powerbi/build_theme.py"
        )


def test_theme_uses_only_design_system_2_colors_and_its_chart_mapping():
    dv = DS["dataviz_mapping_for_power_bi"]
    for fname in th.FONTS:
        theme = json.loads((PBI / "themes" / fname).read_text(encoding="utf-8"))
        assert _hexes(theme) <= DS_HEX, _hexes(theme) - DS_HEX
        assert theme["dataColors"] == [tok(n) for n in dv["categorical"]]
        assert theme["good"] == tok("success") and theme["bad"] == tok("error")
        bg = theme["visualStyles"]["page"]["*"]["background"][0]["color"]["solid"]["color"]
        assert bg == tok("ivory-2")


def test_design_system_2_restrictions_hold_in_the_theme():
    """Bronze, Muted Sage and Mist are never text on light surfaces; Stone is never text."""
    banned = {tok(n).upper() for n in ("mineral-bronze", "muted-sage", "mist", "stone")}
    for fname in th.FONTS:
        theme = json.loads((PBI / "themes" / fname).read_text(encoding="utf-8"))
        text_colors = {c["color"].upper() for c in theme["textClasses"].values()}
        text_colors |= _hexes(
            [
                theme["visualStyles"]["*"]["*"][k][0][f]
                for k, f in (
                    ("title", "fontColor"),
                    ("categoryAxis", "labelColor"),
                    ("valueAxis", "labelColor"),
                    ("legend", "labelColor"),
                )
            ]
        )
        assert not text_colors & banned, text_colors & banned


def test_chrome_uses_only_design_system_2_colors():
    used = _hexes(chrome.home_page()) | _hexes(chrome.header("fraud_risk_overview"))
    for res, text in chrome.resources().items():
        # the official monogram is placed unmodified (DS 2.0: logo SVGs are not edited), except
        # that its forest fill is swapped for the ivory token on the dark band
        if res.endswith(".svg") and not res.startswith("sa-monogram"):
            used |= {h.upper() for h in re.findall(r"#[0-9A-Fa-f]{6}\b", text)}
    assert used <= DS_HEX, used - DS_HEX


def test_theme_variants_differ_only_in_font():
    a = (PBI / "themes" / "sdl-integrity-theme.json").read_text(encoding="utf-8")
    b = (PBI / "themes" / "sdl-integrity-theme-segoe.json").read_text(encoding="utf-8")
    assert a != b
    assert a.replace("IBM Plex Sans", "F") == b.replace("Segoe UI", "F")


def _contrast(a: str, b: str) -> float:
    def lum(h):
        rgb = [int(h[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
        return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]

    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def test_theme_and_chrome_text_contrast_meets_wcag_aa():
    theme = json.loads((PBI / "themes" / "sdl-integrity-theme.json").read_text(encoding="utf-8"))
    for cls in theme["textClasses"].values():
        assert _contrast(cls["color"], theme["background"]) >= 4.5, cls
        assert _contrast(cls["color"], tok("ivory-2")) >= 4.5, cls
    for fg, bg in (
        (chrome.IVORY, chrome.FOREST),  # title band, Home cards
        (chrome.SAGE_LIGHT, chrome.FOREST),  # secondary text on the band and cards
        (chrome.INK, chrome.PAPER),  # tabs, data-origin boxes
        (chrome.MUTED, chrome.PAGE),  # Home subtitle
        (chrome.FOREST, chrome.IVORY),  # Home button on the band
    ):
        assert _contrast(fg, bg) >= 4.5, (fg, bg)


def test_design_system_2_token_file_is_the_pdf_palette():
    assert DS["version"].startswith("2.0.0")
    assert DS["primitives"] == {
        "deep-forest": "#06402B",
        "muted-sage": "#8FAF9E",
        "warm-ivory": "#F6F3E8",
        "mineral-bronze": "#C97A3A",
        "ivory-2": "#FBF9F4",
        "stone": "#E7E2D9",
        "graphite": "#2B2F2E",
        "mist": "#A6B0A9",
    }
    dv = DS["dataviz_mapping_for_power_bi"]
    names = {*DS["primitives"], *DS["derived"]}
    assert set(dv["categorical"]) <= names and set(dv["sequential"]) <= names
    assert len(set(dv["categorical"])) == len(dv["categorical"])


# ------------------------------------------------------------------ report pages
EXPECTED_PAGES = [  # PROJECT_SPEC.md, "Power BI pages", plus triage and methodology
    "Fraud Risk Overview",
    "Exception Monitoring",
    "Transaction Investigation",
    "Model Performance",
    "Case Resolution",
    "Investigation Triage",
    "Methodology & Definitions",
]


def test_all_pages_present_and_named_from_the_blueprint():
    titles = [p["title"] for p in PAGES["pages"]]
    assert titles == EXPECTED_PAGES
    assert len({p["id"] for p in PAGES["pages"]}) == len(titles)


def test_visuals_stay_inside_the_canvas_and_never_overlap():
    w, h = PAGES["canvas"]["width"], PAGES["canvas"]["height"]
    pages = [*PAGES["pages"], {**chrome.home_page(), "home": True}]
    for page in pages:
        pid = page["id"]
        vis = [*page["visuals"], *([] if page.get("home") else chrome.header(pid))]
        rects = {v["id"]: v["pos"] for v in vis}
        assert len(rects) == len(vis), f"{pid}: duplicate ids"
        for vid, (x, y, rw, rh) in rects.items():
            assert x >= 0 and y >= 0 and rw > 0 and rh > 0, (pid, vid)
            assert x + rw <= w and y + rh <= h, f"{pid}.{vid} leaves the canvas"
        for (a, ra), (b, rb) in combinations(rects.items(), 2):
            if "title" in (a, b):  # the title text box is the full-width band behind the header
                continue
            if page.get("home") and re.sub(r"_(btn|icon)_", "_", a) == re.sub(
                r"_(btn|icon)_", "_", b
            ):
                continue  # a Home card, its icon and its transparent button share one box
            ox = min(ra[0] + ra[2], rb[0] + rb[2]) - max(ra[0], rb[0])
            oy = min(ra[1] + ra[3], rb[1] + rb[3]) - max(ra[1], rb[1])
            assert not (ox > 0 and oy > 0), f"{pid}: {a} overlaps {b}"


def test_every_field_and_measure_on_the_pages_exists():
    cols = model_columns()
    for page in PAGES["pages"]:
        for v in page["visuals"]:
            for m in [*v.get("measures", []), *v.get("tooltip_measures", [])]:
                assert m in MEASURES, f"{page['id']}.{v['id']}: unknown measure {m}"
            for ref in [*v.get("columns", []), *v.get("tooltip_columns", [])]:
                table, col = re.fullmatch(r"(\w+)\[([^\]]+)\]", ref).groups()
                assert table in cols and col in cols[table], f"{page['id']}.{v['id']}: {ref}"
            for key in ("title_measure", "order_by"):
                if key in v:
                    assert v[key] in MEASURES, (page["id"], v["id"], key)


def test_every_kpi_measure_is_shown_somewhere():
    shown = {
        m
        for p in PAGES["pages"]
        for v in p["visuals"]
        for m in [*v.get("measures", []), *v.get("tooltip_measures", [])]
    }
    kpi_measures = {name for name, m in MEASURES.items() if "kpi" in m}
    assert kpi_measures <= shown, kpi_measures - shown


def test_accessibility_synthetic_labelling_and_structure_on_every_page():
    footer = PAGES["footer_text"]
    assert "Synthetic" in footer and "suspicion" in footer and "not a finding" in footer
    assert "estimates" in footer and "simulations" in footer
    for page in PAGES["pages"]:
        vis = page["visuals"]
        assert any(v["id"] == "footer" and v.get("text") == "footer" for v in vis), page["id"]
        assert any(v["id"] == "status" and "Data Status" in v["measures"] for v in vis), page["id"]
        for v in vis:
            if v["type"] != "textbox":
                assert v.get("alt"), f"{page['id']}.{v['id']} lacks alt text"
        assert page.get("question")


def test_suspicion_is_never_presented_as_confirmed_fraud():
    """PROJECT_SPEC acceptance: no text in the report or its measures calls an alert fraud."""
    texts = [json.dumps(PAGES), json.dumps(chrome.home_page())]
    texts += [m["code"] for m in MEASURES.values()]
    joined = " ".join(texts).lower()
    for phrase in ("confirmed fraud", "fraud detected", "fraudulent", "fraudster", "is fraud"):
        assert phrase not in joined, phrase
    assert "suspicion" in joined and "not a finding" in joined


def test_estimates_are_labelled_where_they_are_shown():
    estimate_folders = {"Model performance", "Investigation"}
    for page in PAGES["pages"]:
        for v in page["visuals"]:
            folders = {MEASURES[m]["folder"] for m in v.get("measures", [])}
            if folders & estimate_folders:
                text = (v.get("title", "") + " " + v.get("alt", "")).lower()
                assert "estimate" in text, (page["id"], v["id"])


def test_scenario_page_states_that_results_are_simulated_and_uses_only_scenario_fields():
    page = next(p for p in PAGES["pages"] if p["id"] == "investigation_triage")
    text = " ".join(v.get("text", "") for v in page["visuals"]).lower()
    assert "simulations" in text and "data_origin = scenario" in text
    for v in page["visuals"]:
        for ref in v.get("columns", []):
            assert ref.split("[")[0] in ("Scenario", "ScenarioMetric"), (v["id"], ref)
        for m in v.get("measures", []):
            assert MEASURES[m]["folder"] in ("Scenarios", "Helpers"), (v["id"], m)


def test_kpi_rows_are_aligned_on_all_dashboard_pages():
    for page in PAGES["pages"]:
        if page["id"] == "methodology":
            continue
        cards = [v for v in page["visuals"] if v["id"].startswith("k_")]
        assert len(cards) == 5, page["id"]
        assert {v["pos"][1] for v in cards} == {164} and {v["pos"][3] for v in cards} == {78}


def test_navigation_lists_every_page_and_the_home_cards_open_them():
    ids = {p["id"] for p in PAGES["pages"]}
    assert {t for t, _ in chrome.NAV} == ids
    home = chrome.home_page()
    targets = {v["target"] for v in home["visuals"] if v["type"] == "nav"}
    assert targets == ids


def test_home_explains_the_data_origins_and_uses_only_an_owner_supplied_picture():
    res = chrome.resources()
    pictures = [n for n in res if n.endswith((".png", ".jpg"))]
    assert pictures == ([chrome.HERO_RES] if chrome.HERO_SRC.exists() else [])
    assert set(res) >= {"sa-monogram-ivory.svg", "sa-monogram-forest.svg"}
    home = chrome.home_page()
    text = json.dumps(home)
    for word in ("Synthetic facts", "Analytical estimates", "Scenarios"):
        assert word in text


def test_powerbi_readme_and_checklist_exist_and_state_what_is_unverified():
    readme = (PBI / "README.md").read_text(encoding="utf-8")
    assert "Not verified" in readme or "Verified" in readme
    assert (PBI / "DESIGN_QA_CHECKLIST.md").is_file()
    assert (PBI / "validation" / "VALIDATION_LOG.md").is_file()


# ------------------------------------------------------------------ parity queries
def test_parity_queries_match_the_committed_files_and_cover_every_kpi():
    q = PROJECT / "reports" / "quality"
    if not (q / "kpi_yearly_demo.csv").is_file():
        pytest.skip("demo reference files not generated")
    for name, text in parity.groups("demo").items():
        path = PBI / "validation" / f"parity_{name}_demo.dax"
        assert path.read_text(encoding="utf-8") == text, (
            "run: python projects/05-sdl-integrity/powerbi/validation/build_parity_query.py"
        )
    assert [k for k, _ in parity.KPIS] == [k.key for k in kp.build_registry()]
    for _, measure in parity.KPIS:
        assert measure in MEASURES, measure


# ------------------------------------------------------------------ generated Power BI project
PBIP = PBI / "pbip"
CHROME_PER_PAGE = 2 + 1 + len(chrome.NAV)  # logo, wordmark, Home button and the navigation row
REPORT_PAGES = PBIP / "SDLIntegrity.Report" / "definition" / "pages"


def test_committed_pbip_matches_the_generator(tmp_path):
    tmdl.build(tmp_path, tmdl.PLACEHOLDER_ROOT)
    expected = {
        p.relative_to(tmp_path).as_posix(): p.read_bytes()
        for p in tmp_path.rglob("*")
        if p.is_file()
    }
    actual = {
        p.relative_to(PBIP).as_posix(): p.read_bytes()
        for p in PBIP.rglob("*")
        if p.is_file() and ".pbi" not in p.relative_to(PBIP).parts
    }
    assert actual == expected, "run: python projects/05-sdl-integrity/powerbi/build_tmdl.py"


def test_pbip_carries_no_machine_specific_path_or_cache():
    for p in PBIP.rglob("*"):
        if ".pbi" in p.relative_to(PBIP).parts:
            continue  # Desktop's local cache folder is git-ignored, never committed
        if p.is_file() and p.suffix != ".png":
            text = p.read_text(encoding="utf-8")
            assert "Users\\" not in text and "C:\\" not in text, f"{p} contains a local path"
    expr = (PBIP / "SDLIntegrity.SemanticModel" / "definition" / "expressions.tmdl").read_text(
        encoding="utf-8"
    )
    assert "<REPO>" in expr


def test_tmdl_declares_every_table_measure_and_relationship():
    d = PBIP / "SDLIntegrity.SemanticModel" / "definition"
    for t in SPEC["tables"]:
        assert (d / "tables" / f"{t['name']}.tmdl").is_file(), t["name"]
    measures_tmdl = (d / "tables" / f"{SPEC['model']['measures_table']}.tmdl").read_text(
        encoding="utf-8"
    )
    assert len(re.findall(r"^\tmeasure ", measures_tmdl, flags=re.M)) == len(MEASURES)
    rels = (d / "relationships.tmdl").read_text(encoding="utf-8")
    assert len(re.findall(r"^relationship ", rels, flags=re.M)) == len(SPEC["relationships"])
    assert "isActive: false" not in rels
    model = (d / "model.tmdl").read_text(encoding="utf-8")
    assert "discourageImplicitMeasures" in model
    assert len(re.findall(r"^ref table ", model, flags=re.M)) == len(SPEC["tables"]) + 1


def _visual_files():
    out = {}
    for page in PAGES["pages"]:
        out[page["id"]] = [
            json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((REPORT_PAGES / page["id"] / "visuals").glob("*/visual.json"))
        ]
    return out


def _fields(node):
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
        files = _visual_files()[page["id"]]
        for spec_v in page["visuals"]:
            vj = next(
                v
                for v in files
                if (v["position"]["x"], v["position"]["y"]) == tuple(spec_v["pos"][:2])
                and v["position"]["width"] == spec_v["pos"][2]
                and v["position"]["height"] == spec_v["pos"][3]
            )
            body = vj["visual"]
            kind = spec_v["type"]
            if kind == "lineChart":  # brand rule: zero baseline
                start = body["objects"]["valueAxis"][0]["properties"]["start"]
                assert start["expr"]["Literal"]["Value"] == "0D", f"{page['id']} {spec_v['id']}"
            if kind == "card":
                n = sum(len(r["projections"]) for r in body["query"]["queryState"].values())
                assert n == 1 or body["visualType"] == "multiRowCard", spec_v["id"]
            if kind == "slicer":
                header = body["objects"]["header"][0]["properties"]["show"]["expr"]["Literal"]
                assert header["Value"] == "false"
                single = "single-select" in spec_v.get("mode", "")
                assert ("selection" in body["objects"]) == single, spec_v["id"]
            if spec_v.get("top_n"):
                f = vj["filterConfig"]["filters"][0]
                assert f["type"] == "TopN"
                sub = f["filter"]["From"][1]["Expression"]["Subquery"]["Query"]
                assert sub["Top"] == spec_v["top_n"]
            if body["visualType"] != "textbox":
                assert body["visualContainerObjects"]["general"][0]["properties"]["altText"]


def test_slicers_sync_across_pages():
    groups: dict[str, set[str]] = {}
    for page_id, visuals in _visual_files().items():
        for v in visuals:
            body = v["visual"]
            if body["visualType"] != "slicer":
                continue
            sync = body["syncGroup"]
            field = body["query"]["queryState"]["Values"]["projections"][0]["queryRef"]
            single = "selection" in body["objects"]
            expected = field + ".single" if single else field
            assert sync["groupName"] == expected and sync["fieldChanges"] and sync["filterChanges"]
            groups.setdefault(expected, set()).add(page_id)
    assert len(groups["Month.Year"]) == 4
    assert len(groups["Category.Category"]) == 4
    assert groups["ScenarioMetric.KPI.single"] == {"investigation_triage"}
    assert groups["Split.Split.single"] == {"model_performance"}


def test_chart_tooltips_add_measures_that_are_not_already_on_the_chart():
    tipped = 0
    for page in PAGES["pages"]:
        for v in page["visuals"]:
            tips = v.get("tooltip_measures", [])
            if not tips:
                continue
            assert v["type"] in (
                "lineChart",
                "clusteredBarChart",
                "clusteredColumnChart",
                "waterfallChart",
            )
            assert not set(tips) & set(v.get("measures", [])), v["id"]
            tipped += 1
    assert tipped >= 10


def test_keyboard_tab_order_follows_reading_order():
    for page_id, visuals in _visual_files().items():
        orders = [v["position"]["tabOrder"] for v in visuals]
        assert len(set(orders)) == len(orders), page_id
        in_tab_order = sorted(visuals, key=lambda v: -v["position"]["tabOrder"])
        coords = [(v["position"]["y"], v["position"]["x"]) for v in in_tab_order]
        assert coords == sorted(coords), (page_id, coords)


def test_every_page_has_a_phone_layout_in_one_column():
    for page in [*PAGES["pages"], {"id": "home"}]:
        files = sorted((REPORT_PAGES / page["id"] / "visuals").glob("*/mobile.json"))
        assert files, page["id"]
        pos = [json.loads(p.read_text(encoding="utf-8"))["position"] for p in files]
        assert all(p["width"] <= 320 and p["x"] + p["width"] <= 320 for p in pos), page["id"]
        spans = sorted(
            {(p["y"], p["y"] + p["height"]) for p in pos if p["x"] == 0}
            if page["id"] == "home"
            else [(p["y"], p["y"] + p["height"]) for p in pos if p["x"] == 0]
        )
        for (_, end), (start, _) in zip(spans, spans[1:], strict=False):
            assert start >= end, f"{page['id']}: phone visuals overlap"


def test_phone_title_bar_fits_the_longest_page_title():
    longest = max(len(p["title"]) for p in PAGES["pages"])
    build_pages = _load("sdl_intg_pages_t", PBI / "build_pages.py")
    # 18 pt serif at 320 px wraps at about 28 characters per line; the bar must hold every line
    lines = -(-longest // 28)
    assert build_pages.MOBILE_TITLE_H >= 40 + 24 * (lines - 1)


def test_report_registers_the_brand_theme():
    report = json.loads(
        (PBIP / "SDLIntegrity.Report" / "definition" / "report.json").read_text(encoding="utf-8")
    )
    assert report["themeCollection"]["customTheme"]["name"] == "sdl-integrity-theme.json"
    shipped = (
        PBIP
        / "SDLIntegrity.Report"
        / "StaticResources"
        / "RegisteredResources"
        / "sdl-integrity-theme.json"
    )
    assert shipped.read_text(encoding="utf-8") == (
        PBI / "themes" / "sdl-integrity-theme.json"
    ).read_text(encoding="utf-8")


def test_tables_hold_detail_data_and_use_the_light_greens():
    """Owner's request (2026-12-08): small tables became charts; the tables that stay are
    detail tables (many rows) in the light greens: Muted Sage header, Dark Muted bands."""
    tables = []
    for vj in REPORT_PAGES.glob("*/visuals/*/visual.json"):
        v = json.loads(vj.read_text(encoding="utf-8"))["visual"]
        if v.get("visualType") != "tableEx":
            continue
        tables.append(vj)
        o = v["objects"]
        head = o["columnHeaders"][0]["properties"]
        rows = o["values"][0]["properties"]

        def col(p):
            return p["solid"]["color"]["expr"]["Literal"]["Value"].strip("'")

        assert col(head["backColor"]) == tok("muted-sage")
        assert col(rows["backColorSecondary"]) == tok("dark-muted")
        assert _contrast(col(head["fontColor"]), col(head["backColor"])) >= 4.5
        assert _contrast(col(rows["fontColor"]), col(rows["backColorSecondary"])) >= 4.5
    assert len(tables) == 1  # the top 25 invoices to review
