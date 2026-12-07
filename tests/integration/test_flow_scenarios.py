"""SDL Flow scenario runs: definitions, replication, reproducibility, uncertainty, origin tags."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.synthetic_core import load_config

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "02-sdl-flow"
_spec = importlib.util.spec_from_file_location(
    "sdl_flow_scen_t", PROJECT / "src/simulation/scenarios.py"
)
sc = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = sc
_spec.loader.exec_module(sc)


def cfg(env):
    return load_config(
        ROOT / "configs/base.yaml",
        ROOT / f"configs/environments/{env}.yaml",
        PROJECT / "config.yaml",
    )


@pytest.fixture(scope="module")
def dev_runs():
    return sc.run_scenarios(cfg("dev"), 3, ["A", "D1", "F"])


@pytest.fixture(scope="module")
def demo_runs():
    return sc.run_scenarios(cfg("demo"), 3, ["A", "D1", "E2"])


def test_scenario_definitions_are_complete_and_refer_to_real_things():
    c = cfg("demo")
    scenarios = sc.load_scenarios(c.raw)
    assert [s.key for s in scenarios] == ["A", "B", "C", "D1", "D2", "D3", "E1", "E2", "F"]
    assert [s.key for s in scenarios if s.is_baseline] == ["A"]
    plant = c.raw["plant"]
    stations = {f"{ln['line_id']}:{t}" for ln in plant["lines"] for t in plant["station_types"]}
    for s in scenarios:
        assert s.description
        for line, stype in s.overrides.get("add_machines", []):
            assert f"{line}:{stype}" in stations
        assert set(s.overrides.get("operators", {})) <= stations
        for section, values in s.overrides.get("process", {}).items():
            assert section in c.raw["process"], f"{s.key}: unknown process parameter {section}"
            if isinstance(values, dict):
                assert set(values) <= set(c.raw["process"][section])


def test_runs_are_tagged_as_scenarios_and_pass_the_event_log_checks(dev_runs):
    assert (dev_runs["data_origin"] == "scenario").all()
    assert len(dev_runs) == 9
    first = dev_runs[dev_runs["replication"] == 0]
    assert first["checks_passed"].all(), first["failed_checks"].tolist()


def test_same_seed_reproduces_and_replications_differ(dev_runs):
    again = sc.run_scenarios(cfg("dev"), 3, ["A", "D1", "F"])
    cols = [c for c in dev_runs.columns if c not in ("checks_passed", "failed_checks")]
    pd.testing.assert_frame_equal(dev_runs[cols], again[cols])
    a = dev_runs[dev_runs["scenario_key"] == "A"]["oee"]
    assert a.nunique() == 3  # replications are genuinely different draws


def test_summary_reports_variability_and_a_confidence_interval(dev_runs):
    s = sc.summarize_runs(dev_runs)
    assert (s["n"] == 3).all() and (s["data_origin"] == "scenario").all()
    ok = s.dropna(subset=["std"])
    assert ((ok["ci_low"] <= ok["mean"]) & (ok["mean"] <= ok["ci_high"])).all()
    assert (ok["std"] > 0).any() and (ok["ci_high"] - ok["ci_low"] > 0).any()
    x = dev_runs[dev_runs["scenario_key"] == "A"]["oee"].to_numpy()
    row = s[(s["scenario_key"] == "A") & (s["kpi"] == "oee")].iloc[0]
    from scipy import stats

    half = stats.t.ppf(0.975, 2) * x.std(ddof=1) / np.sqrt(3)
    assert row["ci_high"] - row["mean"] == pytest.approx(half)


def test_paired_deltas_use_the_same_replications(dev_runs):
    d = sc.paired_deltas(dev_runs, "A")
    assert set(d["scenario_key"]) == {"D1", "F"}
    row = d[(d["scenario_key"] == "F") & (d["kpi"] == "oee")].iloc[0]
    a = dev_runs[dev_runs["scenario_key"] == "A"].set_index("replication")["oee"]
    f = dev_runs[dev_runs["scenario_key"] == "F"].set_index("replication")["oee"]
    assert row["delta_mean"] == pytest.approx((f - a).mean())
    assert row["n"] == 3


def test_baseline_matches_the_facts_closely(demo_runs):
    from sdl.synthetic_core import GenerationContext

    gen = sc._modules()[0].FlowGenerator().run(GenerationContext.from_config(cfg("demo")))
    kp = sc._modules()[2]
    facts = kp.compute_all(sc._modules()[1].build_curated(gen.tables))
    a = demo_runs[demo_runs["scenario_key"] == "A"]
    for kpi in ("oee", "availability", "performance"):
        assert a[kpi].mean() == pytest.approx(facts[kpi], rel=0.08), kpi


def test_more_assembly_capacity_helps_and_starving_the_machine_station_hurts(demo_runs):
    d = sc.paired_deltas(demo_runs, "A").set_index(["scenario_key", "kpi"])
    assert d.loc[("D1", "lead_time_hours"), "delta_mean"] < 0
    assert d.loc[("D1", "on_time_rate"), "delta_mean"] > 0
    assert d.loc[("E2", "unfinished_order_share"), "delta_mean"] > 0
    assert d.loc[("E2", "on_time_rate"), "delta_mean"] < 0
    assert demo_runs["checks_passed"].dropna().all()
