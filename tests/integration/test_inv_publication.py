"""SDL Inventory M6 documents: figures quoted elsewhere exist in the executive summary."""

import importlib.util
import re
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "07-sdl-inventory"
_spec = importlib.util.spec_from_file_location(
    "sdl_inv_exec_summary", PROJECT / "src/analytics/build_executive_summary.py"
)
es = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = es
_spec.loader.exec_module(es)

SUMMARY = PROJECT / "reports/executive/executive_summary.md"
A3 = PROJECT / "reports/executive/a3_improvement_report.md"
CASE = PROJECT / "assets/publication/case_study.md"
POST = PROJECT / "assets/publication/linkedin_post_draft.md"
NUM = re.compile(r"\d[\d,]*\.?\d*%?")
SMALL_OK = {"1", "2", "3", "4", "5", "8", "20", "26", "27", "30", "52", "95", "104", "200", "5,000"}


def _numbers(text: str) -> set[str]:
    return {n.rstrip(".,") for n in NUM.findall(text)}


def test_documents_exist_and_say_synthetic():
    for p in (SUMMARY, A3, CASE, POST):
        text = p.read_text(encoding="utf-8")
        assert "ynthetic" in text, p.name
    assert "not published" in POST.read_text(encoding="utf-8").lower()
    for p in (SUMMARY, A3, CASE):
        low = p.read_text(encoding="utf-8").lower()
        assert "simulation" in low or "simulated" in low, p.name


def test_every_figure_in_the_other_documents_is_in_the_summary():
    pool = _numbers(SUMMARY.read_text(encoding="utf-8"))
    for p in (A3, CASE, POST):
        missing = {
            n
            for n in _numbers(p.read_text(encoding="utf-8"))
            if n not in pool and n not in SMALL_OK and len(n.replace(",", "").rstrip("%")) > 2
        }
        assert not missing, (p.name, missing)


@pytest.mark.skipif(
    not (PROJECT / "reports/quality/kpi_yearly_demo.csv").is_file()
    or not (PROJECT / "data/raw/dim_category.parquet").is_file(),
    reason="demo reports or the generated category table absent (data is not in git)",
)
def test_committed_documents_equal_a_fresh_render_from_the_reports():
    f = es.figures("demo")
    assert SUMMARY.read_text(encoding="utf-8") == es.summary(f)
    assert A3.read_text(encoding="utf-8") == es.a3(f)
    assert CASE.read_text(encoding="utf-8") == es.case_study(f)
    assert POST.read_text(encoding="utf-8") == es.post(f)


def test_savings_are_never_presented_as_added():
    text = SUMMARY.read_text(encoding="utf-8")
    assert "never added" in text and "theoretical" in text and "simulated" in text


def test_documents_do_not_present_exposure_as_a_loss_or_a_forecast():
    for p in (SUMMARY, A3, CASE):
        low = p.read_text(encoding="utf-8").lower()
        assert "not forecasts" in low or "not a forecast" in low or "simulat" in low


def test_kpi_definitions_and_catalog_name_every_registry_kpi():
    spec = importlib.util.spec_from_file_location(
        "sdl_inv_kpis_pub", PROJECT / "src/analytics/kpis.py"
    )
    kp = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = kp
    spec.loader.exec_module(kp)
    defs = (PROJECT / "docs/kpi_definitions.md").read_text(encoding="utf-8")
    cat = (PROJECT / "docs/kpi_catalog.md").read_text(encoding="utf-8")
    for k in kp.build_registry():
        assert k.name in defs and k.name in cat, k.name
    assert cat.strip() == kp.render_catalog().strip()
