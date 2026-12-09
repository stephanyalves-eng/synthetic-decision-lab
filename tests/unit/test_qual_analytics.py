"""SDL Quality M4 units: AUC, out-of-spec fraction, scenario levers, association scoring."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "06-sdl-quality"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


assoc = _load("sdl_quality_association_u", PROJECT / "src/analytics/association.py")
scen = _load("sdl_quality_scenarios_u", PROJECT / "src/simulation/scenarios.py")


def test_auc_matches_hand_count():
    y = np.array([0, 0, 1, 1, 0, 1])
    s = np.array([0.1, 0.4, 0.35, 0.8, 0.2, 0.9])
    # positive-negative pairs ranked right: 0.35 beats 0.1, 0.2 (not 0.4); 0.8, 0.9 beat all
    assert assoc._auc(y, s) == pytest.approx(8 / 9)
    assert np.isnan(assoc._auc(np.ones(3), np.arange(3.0)))


def test_out_of_spec_two_sided_and_one_sided():
    p = scen.out_of_spec(np.array([0.0, 0.0]), np.array([1.0, 1.0]), np.array([-3.0, np.nan]),
                         np.array([3.0, 3.0]))  # fmt: skip
    assert p[0] == pytest.approx(0.0026998, rel=1e-4)
    assert p[1] == pytest.approx(0.0013499, rel=1e-4)


def _inp():
    streams = pd.DataFrame(
        {
            "mean": [10.0, 10.2, 10.0, 10.0],
            "sigma_within": [0.1, 0.1, 0.1, 0.1],
            "sigma_overall": [0.2, 0.1, 0.1, 0.1],
            "stable": [False, True, True, True],
            "phase1_mean": [10.0, 10.0, 10.0, 10.0],
            "phase1_sigma": [0.1, 0.1, 0.1, 0.1],
            "target_c": [10.0, 10.0, 10.0, np.nan],
            "cpk_unchecked": [1.0, 1.0, 2.0, 1.0],
        }
    )
    rate = pd.DataFrame({"burr": [0.1, 0.5, 0.2], "crack": [0.0, 0.3, 0.1]}, index=[1, 2, 3])
    return {"streams": streams, "rate": rate, "top_machines": [2]}


CFG = SimpleNamespace(
    raw={
        "scenario": {"center_threshold_sigma": 0.5, "variation_reduction": 0.25},
        "capability": {"capable_cpk": 1.33},
    }
)


def test_q1_changes_nothing():
    inp = _inp()
    p, rate, n = scen.scenario_parameters(inp, CFG, "Q1")
    assert n == 0
    assert p["mean"].tolist() == inp["streams"]["mean"].tolist()
    pd.testing.assert_frame_equal(rate, inp["rate"])


def test_q2_puts_unstable_streams_on_phase_one():
    p, _, n = scen.scenario_parameters(_inp(), CFG, "Q2")
    assert n == 1
    assert p.loc[0, "mean"] == 10.0 and p.loc[0, "sigma"] == 0.1


def test_q3_centres_only_stable_streams_off_target():
    p, _, n = scen.scenario_parameters(_inp(), CFG, "Q3")
    assert n == 1
    assert p["mean"].tolist() == [10.0, 10.0, 10.0, 10.0]


def test_q4_cuts_within_sigma_on_stable_streams_below_target_cpk():
    p, _, n = scen.scenario_parameters(_inp(), CFG, "Q4")
    assert n == 2  # streams 1 and 3; stream 2 has Cpk 2.0
    assert p.loc[1, "sigma"] == pytest.approx(0.075)
    assert p.loc[2, "sigma"] == pytest.approx(0.1)


def test_q5_brings_top_machine_rates_down_to_the_median():
    _, rate, n = scen.scenario_parameters(_inp(), CFG, "Q5")
    assert n == 1
    assert rate.loc[2].tolist() == [0.2, 0.1]
    assert rate.loc[1].tolist() == [0.1, 0.0]


def test_score_against_truth_verdicts():
    cfg = SimpleNamespace(
        raw={
            "characteristics": [{"characteristic_id": 1, "one_sided": False, "wear_sign": 1}],
            "process": {"thermal_effect_sigma": 0.02},
            "defect_modes": [
                {"mode": "burr", "wear_factor": 1.4},
                {"mode": "surface_damage"},
                {"mode": "crack", "age_factor": 0.04},
                {"mode": "contamination", "humidity_factor": 0.03},
            ],
            "night_shift_factor": 1.3,
        }
    )
    est = pd.DataFrame(
        {
            "outcome": ["1", "1", "1", "burr"],
            "term": ["tool_wear", "humidity", "coolant_temp", "tool_wear"],
            "coef": [0.5, 0.2, 0.1, -0.3],
            "significant": [True, True, False, True],
        }
    )
    v = assoc.score_against_truth(est, cfg)["verdict"].tolist()
    assert v == ["found", "spurious", "missed", "missed"]


def test_location_model_recovers_a_planted_effect():
    rng = np.random.default_rng(7)
    n = 800
    feats = pd.DataFrame(
        {
            "batch_id": np.arange(n),
            "period_key": np.where(np.arange(n) < 500, 202406, 202506),
            "coolant_temp": rng.normal(20, 1, n),
            "spindle_speed": rng.normal(3, 0.2, n),
            "tool_wear": rng.uniform(0, 100, n),
            "humidity": rng.normal(50, 5, n),
        }
    )
    pts = pd.DataFrame(
        {
            "stream_id": 1,
            "batch_id": feats["batch_id"],
            "characteristic_id": 1,
            "period_key": feats["period_key"],
            "deviation_sigma": 0.02 * feats["tool_wear"] - 1 + rng.normal(0, 0.5, n),
        }
    )
    cfg = SimpleNamespace(raw={"association": {"train_end": "2024-12-31"}})
    out = assoc.location_models({"spc_point": pts, "batch_features": feats}, cfg)
    wear = out[out["term"] == "tool_wear"].iloc[0]
    assert wear["coef"] == pytest.approx(0.02, abs=0.003)
    assert wear["p_value"] < 1e-6
    assert wear["n_train"] == 500
    assert wear["test_rmse"] < wear["test_rmse_baseline"]
