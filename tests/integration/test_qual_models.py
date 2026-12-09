"""SDL Quality M4 on the demo build: chronology, no labels, tags, paired scenarios, calibration."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "06-sdl-quality"


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


assoc = _load("sdl_quality_association_m", PROJECT / "src/analytics/association.py")
scen = _load("sdl_quality_scenarios_m", PROJECT / "src/simulation/scenarios.py")


@pytest.fixture(scope="module")
def demo(qual_demo_build):
    cfg, result, report, curated, _ = qual_demo_build
    return cfg, result, curated


def test_association_coefficients_ignore_the_test_year(demo):
    cfg, _, curated = demo
    c2 = dict(curated)
    pts = curated["spc_point"].copy()
    late = pts["period_key"] > 202412
    pts.loc[late, "deviation_sigma"] = pts.loc[late, "deviation_sigma"] * -3 + 1
    c2["spc_point"] = pts
    a1, a2 = assoc.location_models(curated, cfg), assoc.location_models(c2, cfg)
    cols = ["coef", "std_error", "p_value", "n_train"]
    pd.testing.assert_frame_equal(a1[cols], a2[cols])
    assert not np.allclose(a1["test_rmse"], a2["test_rmse"])


def test_association_finds_most_true_location_effects(demo):
    cfg, _, curated = demo
    s = assoc.score_against_truth(curated["association"], cfg)
    loc = s[s["model"] == "location_ols"]
    true = loc[loc["true_sign"] != 0]
    assert (true["verdict"] == "found").mean() >= 0.8
    nulls = loc[loc["true_sign"] == 0]
    assert (nulls["verdict"] == "spurious").mean() <= 0.15


def test_outputs_carry_their_origin_and_no_labels(demo):
    _, result, curated = demo
    for name in ("association", "rule_evaluation"):
        assert set(curated[name]["data_origin"]) == {"analytical_estimate"}
    for name in ("scenario_run", "scenario_kpi", "scenario_delta"):
        assert set(curated[name]["data_origin"]) == {"scenario"}
    gt_cols = {c for df in result.ground_truth.values() for c in df.columns} - {
        "batch_id", "stream_id", "machine_id", "product_id", "characteristic_id"
    }  # fmt: skip
    assert not gt_cols & set(curated["batch_features"].columns)


def test_scenarios_are_reproducible_and_paired(demo):
    cfg, result, curated = demo
    r1, _ = scen.run_scenarios(result.tables, curated, cfg)
    pd.testing.assert_frame_equal(r1, curated["scenario_run"])
    q1 = r1[r1["scenario_key"] == "Q1"].set_index("replication")
    q5 = r1[r1["scenario_key"] == "Q5"].set_index("replication")
    # Q5 changes only attribute rates: the dimensional draws are shared exactly
    assert (q1["dimensional_cost"] == q5["dimensional_cost"]).all()
    assert (q5["attribute_cost"] <= q1["attribute_cost"]).all()


def test_scenario_levers_lower_copq_and_baseline_matches_the_window(demo):
    cfg, _, curated = demo
    d = curated["scenario_delta"].query("kpi == 'copq'").set_index("scenario_key")
    assert (d["ci_high"] < 0).all()
    k = curated["scenario_kpi"].query("kpi == 'copq' and scenario_key == 'Q1'")["mean"].iloc[0]
    bq = curated["batch_quality"]
    observed = bq.loc[bq["period_key"] >= 202507, "copq"].sum() * 365 / 184
    assert k == pytest.approx(observed, rel=0.15)


def test_scenarios_never_read_ground_truth(demo):
    cfg, result, curated = demo
    gt_names = set(result.ground_truth)
    assert not gt_names & set(result.tables)
    inp = scen.estimate_inputs(result.tables, curated, cfg)
    cols = set(inp["streams"].columns)
    assert not {c for c in cols if c.startswith(("true_", "gt_"))}
