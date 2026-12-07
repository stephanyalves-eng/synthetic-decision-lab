"""Pinned SDL Flow demo aggregates (seed 20260102). Update deliberately, with the CHANGELOG."""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

ROOT = Path(__file__).resolve().parents[2]


def test_sdl_flow_demo_dataset_aggregates_are_stable(tmp_path):
    p = ROOT / "projects/02-sdl-flow/src/generation/build_dataset.py"
    spec = importlib.util.spec_from_file_location("sdl_flow_build_reg", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    _, result, report, _curated = mod.build("demo", out=tmp_path)
    t = result.tables
    assert report.passed
    assert {k: len(v) for k, v in t.items() if k != "dim_calendar"} == {
        "dim_shift": 3,
        "dim_production_line": 3,
        "dim_work_center": 15,
        "dim_machine": 20,
        "dim_routing": 3,
        "dim_routing_step": 13,
        "dim_product": 40,
        "production_order": 6000,
        "production_event": 26915,
        "downtime_event": 59439,
        "maintenance_event": 4817,
        "quality_inspection": 26915,
    }
    d = t["downtime_event"]
    assert d.groupby("category").size().to_dict() == {
        "blocked": 2224,
        "break": 21900,
        "equipment_failure": 4503,
        "minor_stop": 7850,
        "planned_maintenance": 314,
        "starved": 22648,
    }
    e = t["production_event"]
    assert (int(e["qty_in"].sum()), int(e["qty_good"].sum()), int(e["qty_scrap"].sum())) == (
        5188429,
        5095251,
        93178,
    )
    assert float(e["run_minutes"].sum()) == pytest.approx(4682520.5, abs=0.5)
    assert int(t["production_order"]["planned_qty"].sum()) == 1200021
    kp = importlib.util.spec_from_file_location(
        "sdl_flow_kpis_reg", ROOT / "projects/02-sdl-flow/src/analytics/kpis.py"
    )
    k = importlib.util.module_from_spec(kp)
    sys.modules[kp.name] = k
    kp.loader.exec_module(k)
    year = k.compute_all(_curated)
    pinned = {
        "oee": 0.4242, "availability": 0.4780, "performance": 0.9054, "oee_equipment": 0.7642,
        "scrap_rate": 0.0180, "mtbf_hours": 17.3311, "mttr_minutes": 79.5549,
        "first_pass_yield": 0.9224, "lead_time_hours": 30.1749, "on_time_rate": 0.9168,
    }  # fmt: skip
    for key, value in pinned.items():
        assert year[key] == pytest.approx(value, abs=6e-5), key
