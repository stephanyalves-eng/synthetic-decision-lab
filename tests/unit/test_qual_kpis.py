"""SDL Quality KPIs and SPC helpers against hand-computed fixtures (kpi_definitions.md)."""

import importlib.util
import math
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "06-sdl-quality"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, PROJECT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


kp = _load("sdl_quality_kpis_u", "src/analytics/kpis.py")
spc = _load("sdl_quality_spc_u", "src/analytics/spc.py")
cur = _load("sdl_quality_curated_u", "src/transformations/curated.py")


@pytest.fixture
def curated():
    """Three batches on two machines in two months, five defects, four SPC points, two streams."""
    bq = pd.DataFrame(
        {
            "batch_id": [1, 2, 3],
            "product_id": [10, 10, 20],
            "machine_id": [1, 1, 2],
            "family_id": [1, 1, 2],
            "process_id": [1, 1, 2],
            "period_key": [202401, 202402, 202402],
            "units_produced": [100, 200, 400],
            "units_inspected": [100, 200, 400],
            "units_defective": [10, 0, 20],
            "units_passed": [90, 200, 380],
            "units_scrapped": [4, 0, 5],
            "units_reworked": [6, 0, 15],
            "units_returned": [0, 2, 1],
            "scrap_cost": [36.0, 0.0, 45.0],
            "rework_cost": [21.0, 0.0, 52.5],
            "external_cost": [0.0, 80.0, 40.0],
            "copq": [57.0, 80.0, 137.5],
            "inspection_cost": [2.0, 4.0, 8.0],
            "production_cost": [1000.0, 2000.0, 4000.0],
        }
    )
    defects = pd.DataFrame(
        {
            "defect_id": [1, 2, 3, 4, 5],
            "batch_id": [1, 1, 2, 3, 3],
            "machine_id": [1, 1, 1, 2, 2],
            "product_id": [10, 10, 10, 20, 20],
            "family_id": [1, 1, 1, 2, 2],
            "process_id": [1, 1, 1, 2, 2],
            "period_key": [202401, 202401, 202402, 202402, 202402],
        }
    )
    cal = pd.DataFrame(
        {
            "calibration_id": [1, 2, 3],
            "machine_id": [1, 1, 2],
            "period_key": [202401, 202402, 202402],
            "on_time": [True, False, True],
        }  # fmt: skip
    )
    stream = pd.DataFrame(
        {
            "stream_id": [1, 2],
            "product_id": [10, 20],
            "characteristic_id": [1, 4],
            "machine_id": [1, 2],
            "family_id": [1, 2],
            "process_id": [1, 2],
        }  # fmt: skip
    )
    pts = pd.DataFrame(
        {
            "stream_id": [1, 1, 1, 2],
            "batch_id": [1, 1, 2, 3],
            "characteristic_id": [1, 1, 1, 4],
            "period_key": [202401, 202401, 202402, 202402],
            "monitored": [False, True, True, True],
            "any_signal": [False, True, False, True],
        }
    )
    att = pd.DataFrame({"machine_id": [1, 1, 2], "batch_id": [1, 2, 3], "period_key": [202401, 202402, 202402],
                        "signal": [True, False, True]})  # fmt: skip
    cap = pd.DataFrame(
        {
            "stream_id": [1, 2],
            "product_id": [10, 20],
            "characteristic_id": [1, 4],
            "machine_id": [1, 2],
            "status": ["capable", "provisional_unstable"],
            "cpk": [1.5, np.nan],
            "ppk": [1.4, 0.9],
        }  # fmt: skip
    )
    return {
        "batch_quality": bq,
        "defect_fact": defects,
        "calibration_fact": cal,
        "spc_stream": stream,
        "spc_point": pts,
        "attribute_point": att,
        "capability": cap,
    }


def test_window_values_are_the_hand_computed_ratios_of_sums(curated):
    v = kp.compute_all(curated)
    assert v["batches"] == 3 and v["units_produced"] == 700
    assert v["first_pass_yield"] == pytest.approx(670 / 700)
    assert v["defect_rate"] == pytest.approx(30 / 700)
    assert v["scrap_rate"] == pytest.approx(9 / 700)
    assert v["rework_rate"] == pytest.approx(21 / 700)
    assert v["customer_return_ppm"] == pytest.approx(3 / 700 * 1e6)
    assert v["defect_events"] == 5
    assert v["copq"] == pytest.approx(274.5)
    assert v["copq"] == pytest.approx(
        v["scrap_cost"] + v["rework_cost"] + v["external_failure_cost"]
    )
    assert v["copq_rate"] == pytest.approx(274.5 / 7000)
    assert v["appraisal_cost"] == pytest.approx(14.0)
    assert v["calibration_on_time_rate"] == pytest.approx(2 / 3)
    assert v["subgroups_monitored"] == 3 and v["stability_alerts"] == 2
    assert v["stability_alert_rate"] == pytest.approx(2 / 3)
    assert v["attribute_alerts"] == 2
    assert (v["streams_assessed"], v["streams_capable"], v["streams_provisional"]) == (1, 1, 1)
    assert v["capable_share"] == 1.0
    assert math.isnan(v["stream_cpk"])  # two streams selected


def test_month_machine_and_stream_selections(curated):
    feb = kp.compute_all(curated, month=202402)
    assert feb["units_produced"] == 600 and feb["first_pass_yield"] == pytest.approx(580 / 600)
    assert math.isnan(feb["streams_capable"])  # capability ignores time selections
    m2 = kp.compute_all(curated, machine=2)
    assert m2["copq"] == pytest.approx(137.5) and m2["calibration_on_time_rate"] == 1.0
    s1 = kp.compute_all(curated, stream=1)
    assert s1["stream_cpk"] == 1.5 and s1["stream_ppk"] == 1.4
    assert s1["units_produced"] == 700  # batch KPIs ignore the stream selection
    s2 = kp.compute_all(curated, stream=2)
    assert math.isnan(s2["stream_cpk"]) and s2["stream_ppk"] == 0.9  # provisional: Ppk only
    assert kp.compute_all(curated, characteristic=4)["stability_alerts"] == 1


def test_month_parts_add_up_to_the_window(curated):
    monthly = kp.compute_monthly(curated)
    whole = kp.compute_all(curated)
    for k in ("units_produced", "copq", "defect_events", "stability_alerts", "attribute_alerts"):
        assert monthly[k].sum() == pytest.approx(whole[k])


def test_empty_selection_gives_nan_ratios_not_errors(curated):
    v = kp.compute_all(curated, month=202312)
    assert (
        v["batches"] == 0
        and math.isnan(v["first_pass_yield"])
        and math.isnan(v["stability_alert_rate"])
    )


def test_registry_is_documented_and_the_catalog_is_current():
    reg = kp.build_registry()
    assert len(reg) == 25 and not reg.undocumented()
    committed = (PROJECT / "docs" / "kpi_catalog.md").read_text(encoding="utf-8")
    assert committed == kp.render_catalog()


@pytest.mark.parametrize(
    ("args", "kw", "chart"),
    [
        (("variable", 1), {}, "I-MR"),
        (("variable", 5), {}, "Xbar-R"),
        (("variable", 9), {}, "Xbar-R"),
        (("variable", 10), {}, "Xbar-S"),
        (("attribute",), {"kind": "defectives", "constant_size": True}, "np"),
        (("attribute",), {"kind": "defectives", "constant_size": False, "sigma_z": 1.0}, "p"),
        (("attribute",), {"kind": "defectives", "constant_size": False, "sigma_z": 1.5}, "p'"),
        (("attribute",), {"kind": "defects", "constant_size": True}, "c"),
        (("attribute",), {"kind": "defects", "constant_size": False}, "u"),
    ],
)
def test_chart_selection_decision_table(args, kw, chart):
    assert spc.chart_for(*args, **kw) == chart


def test_chart_selection_rejects_unknown_input():
    with pytest.raises(ValueError):
        spc.chart_for("variable", 0)
    with pytest.raises(ValueError):
        spc.chart_for("attribute", kind="other")


def test_anderson_darling_matches_scipy_and_rejects_skewed_data():
    rng = np.random.default_rng(3)
    x = rng.normal(10, 2, 400)
    a2, p = spc.anderson_darling(x)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        ref = stats.anderson(x).statistic
    assert a2 == pytest.approx(ref, rel=1e-9)
    assert p > 0.05
    _, p_skew = spc.anderson_darling(rng.lognormal(0, 0.6, 400))
    assert p_skew < 0.001


def test_capability_indices_hand_computed():
    cp, cpk, pp, ppk = spc.indices(10.1, 0.1, 0.2, 9.7, 10.3)
    assert cp == pytest.approx(1.0) and cpk == pytest.approx(0.2 / 0.3)
    assert pp == pytest.approx(0.5) and ppk == pytest.approx(0.2 / 0.6)
    cp1, cpu, pp1, ppu = spc.indices(1.0, 0.2, 0.25, float("nan"), 2.2)
    assert math.isnan(cp1) and math.isnan(pp1)
    assert cpu == pytest.approx(2.0) and ppu == pytest.approx(1.6)


def test_gates_apply_in_order():
    cfg = {"min_subgroups": 25, "min_values": 100, "stability_max_signal_share": 0.05,
           "normality_alpha": 0.05, "capable_cpk": 1.33}  # fmt: skip
    assert spc.gate_status(False, 100, 500, 0.0, 0.5, 2.0, cfg) == "insufficient_data"
    assert spc.gate_status(True, 24, 500, 0.0, 0.5, 2.0, cfg) == "insufficient_data"
    assert spc.gate_status(True, 100, 99, 0.0, 0.5, 2.0, cfg) == "insufficient_data"
    assert spc.gate_status(True, 100, 500, 0.06, 0.001, 2.0, cfg) == "provisional_unstable"
    assert spc.gate_status(True, 100, 500, 0.05, 0.001, 2.0, cfg) == "provisional_non_normal"
    assert spc.gate_status(True, 100, 500, 0.0, 0.05, 1.33, cfg) == "capable"
    assert spc.gate_status(True, 100, 500, 0.0, 0.5, 1.2, cfg) == "not_capable"


def test_control_chart_constants():
    k = cur.spc_constants().set_index("n")
    assert k.loc[5, "d2"] == 2.326 and k.loc[2, "d3"] == 0.853
    assert k.loc[10, "c4"] == pytest.approx(0.9727, abs=1e-4)
    assert k.loc[2, "c4"] == pytest.approx(math.sqrt(2 / math.pi), rel=1e-12)
    # A2 for n = 5 and D4 for n = 5 from the published tables
    assert 3 / (k.loc[5, "d2"] * math.sqrt(5)) == pytest.approx(0.577, abs=5e-4)
    assert 1 + 3 * k.loc[5, "d3"] / k.loc[5, "d2"] == pytest.approx(2.114, abs=5e-4)
