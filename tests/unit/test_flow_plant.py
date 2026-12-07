"""SDL Flow plant engine: exact behaviour on tiny plants where the right answer is known."""

import copy
import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest
import yaml

from sdl.synthetic_core import SeedFactory

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "02-sdl-flow"
_spec = importlib.util.spec_from_file_location(
    "sdl_flow_plant_t", PROJECT / "src/simulation/plant.py"
)
plant = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = plant
_spec.loader.exec_module(plant)

RAW = yaml.safe_load((PROJECT / "config.yaml").read_text(encoding="utf-8"))


def quiet_params(**over):
    """Process parameters with every random loss switched off."""
    p = copy.deepcopy(RAW["process"])
    p["break_minutes"] = 0.0
    p["minor_stop"]["rate_per_hour"] = 0.0
    p["cycle_noise_sigma"] = 0.0
    p["wear"]["cycle_gain"] = 0.0
    p["scrap_base"] = dict.fromkeys(p["scrap_base"], 0.0)
    p["shift_cycle_factor"] = [1.0, 1.0, 1.0]
    p["_family_order"] = ["F1", "F2"]
    p.update(over)
    return p


def machine(mid, stype, line=1, **over):
    spec = {"machine_id": mid, "line_id": line, "station_type": stype, "cycle_factor": 1.0,
            "wear_rate": 1.0, "base_fail": 0.0, "scrap_mult": 1.0}  # fmt: skip
    return {**spec, **over}


def order(oid, release, qty, route, family="F1"):
    return {"order_id": oid, "line_id": 1, "release_min": release, "qty": qty, "family": family,
            "ct_mult": 1.0, "route": route}  # fmt: skip


IDEAL = {"CUT": 60.0, "MACHINE": 60.0, "ASSEMBLE": 60.0, "TEST": 60.0, "PACK": 60.0}


def run(p, machines, orders, horizon, ideal=IDEAL, anomalies=()):
    return plant.Plant(p, ideal, machines, orders, list(anomalies), SeedFactory(1), horizon).run()


def test_single_job_takes_exactly_quantity_times_ideal_cycle():
    log = run(quiet_params(), [machine(1, "CUT")], [order(1, 10.0, 100, ["CUT"])], 1000.0)
    (ev,) = log["production"]
    assert ev["start_min"] == 10.0 and ev["end_min"] == pytest.approx(110.0)
    assert ev["run_minutes"] == pytest.approx(100.0)
    assert ev["qty_good"] == 100 and ev["qty_scrap"] == 0 and ev["is_complete"]
    assert log["order_done"][1] == pytest.approx(110.0)


def test_idle_time_before_first_order_and_after_last_is_starved():
    log = run(quiet_params(), [machine(1, "CUT")], [order(1, 10.0, 100, ["CUT"])], 1000.0)
    starved = sorted(
        (d["start_min"], d["end_min"]) for d in log["downtime"] if d["category"] == "starved"
    )
    assert (
        starved[0][0] == 0.0 and starved[-1][1] == 1000.0
    )  # idle windows split at (zero-length) breaks
    assert sum(b - a for a, b in starved) == pytest.approx(1000.0 - 100.0)
    assert not any(a < 110.0 - 1e-6 and b > 10.0 + 1e-6 for a, b in starved)  # none during the job
    assert all(not d["is_planned"] for d in log["downtime"])


def test_machine_time_is_fully_partitioned():
    p = quiet_params()
    p["minor_stop"]["rate_per_hour"] = 0.5
    p["break_minutes"] = 30.0
    m = [machine(1, "CUT", base_fail=0.3)]
    orders = [order(i, 50.0 * i, 80, ["CUT"]) for i in range(1, 40)]
    log = run(p, m, orders, 6000.0)
    work = sum(e["setup_minutes"] + e["run_minutes"] for e in log["production"])
    down = sum(d["end_min"] - d["start_min"] for d in log["downtime"])
    assert work + down == pytest.approx(6000.0, abs=1e-6)
    cats = {d["category"] for d in log["downtime"]}
    assert {"break", "equipment_failure", "minor_stop", "starved"} <= cats


def test_full_buffer_blocks_the_upstream_machine():
    p = quiet_params(buffer_jobs=1)
    ideal = {**IDEAL, "MACHINE": 600.0}  # downstream is ten times slower
    orders = [order(i, 0.0, 10, ["CUT", "MACHINE"]) for i in range(1, 6)]
    log = run(p, [machine(1, "CUT"), machine(2, "MACHINE")], orders, 5000.0, ideal)
    blocked = [d for d in log["downtime"] if d["category"] == "blocked" and d["machine_id"] == 1]
    assert blocked and sum(d["end_min"] - d["start_min"] for d in blocked) > 100.0
    # the buffer never holds more than its capacity: step 2 waits are bounded by service time
    waits = [e["start_min"] - e["ready_min"] for e in log["production"] if e["step_seq"] == 2]
    assert max(waits) <= 600.0 * 10 / 60.0 * 2 + 1e-6


def test_family_change_adds_a_setup_but_the_first_job_does_not():
    log = run(
        quiet_params(),
        [machine(1, "CUT")],
        [
            order(1, 0.0, 10, ["CUT"], "F1"),
            order(2, 1.0, 10, ["CUT"], "F1"),
            order(3, 2.0, 10, ["CUT"], "F2"),
        ],
        2000.0,
    )
    by_order = {e["order_id"]: e for e in log["production"]}
    assert by_order[1]["setup_minutes"] == 0.0 and by_order[2]["setup_minutes"] == 0.0
    assert by_order[3]["setup_minutes"] > 0.0
    assert by_order[3]["prev_family"] == "F1"


def test_wear_raises_cycle_time_failure_hazard_and_scrap_and_pm_resets_it():
    p = quiet_params()
    p["wear"]["cycle_gain"] = 0.2
    p["scrap_base"]["CUT"] = 0.01
    sim = plant.Plant(p, IDEAL, [machine(1, "CUT", base_fail=0.02)], [], [], SeedFactory(1), 100.0)
    m = sim.machines[0]
    job = {"family": "F1"}
    fresh = (
        sim._cycle_factor(m, 1, 0.0),
        sim._fail_rate_per_min(m, 0.0),
        sim._scrap_prob(m, job, 1, 0.0),
    )
    m.run_since_pm = 0.9 * p["pm_interval_run_hours"] * 60.0
    worn = (
        sim._cycle_factor(m, 1, 0.0),
        sim._fail_rate_per_min(m, 0.0),
        sim._scrap_prob(m, job, 1, 0.0),
    )
    assert all(w > f for w, f in zip(worn, fresh, strict=True))
    assert fresh[0] == pytest.approx(1.0)  # never faster than ideal
    # preventive maintenance fires after the interval and resets wear
    p2 = quiet_params(pm_interval_run_hours=1.0)
    log = run(p2, [machine(1, "CUT")], [order(i, 0.0, 100, ["CUT"]) for i in range(1, 6)], 2000.0)
    pm = [d for d in log["downtime"] if d["category"] == "planned_maintenance"]
    assert pm and all(d["is_planned"] for d in pm)
    assert any(x["type"] == "preventive" for x in log["maintenance"])


def test_failure_burst_anomaly_raises_failures_inside_its_window():
    p = quiet_params()
    m = [machine(1, "CUT", base_fail=0.01)]
    orders = [order(i, 20.0 * i, 100, ["CUT"]) for i in range(1, 400)]
    burst = {"kind": "failure_burst", "machine_id": 1, "line_id": 1, "shift_id": None,
             "start_min": 2000.0, "end_min": 4000.0, "magnitude": 20.0}  # fmt: skip
    log = run(p, m, orders, 8000.0, anomalies=[burst])
    fails = [d["start_min"] for d in log["downtime"] if d["category"] == "equipment_failure"]
    inside = sum(2000.0 <= t < 4000.0 for t in fails) / 2000.0
    outside = sum(t < 2000.0 or t >= 4000.0 for t in fails) / 6000.0
    assert inside > 5 * outside


def test_same_seed_same_log_and_different_seed_differs():
    p = quiet_params()
    p["minor_stop"]["rate_per_hour"] = 0.3
    orders = [order(i, 30.0 * i, 60, ["CUT"]) for i in range(1, 30)]
    a = run(p, [machine(1, "CUT", base_fail=0.02)], orders, 3000.0)
    b = run(p, [machine(1, "CUT", base_fail=0.02)], orders, 3000.0)
    assert pd.DataFrame(a["downtime"]).equals(pd.DataFrame(b["downtime"]))
    c = plant.Plant(
        p, IDEAL, [machine(1, "CUT", base_fail=0.02)], orders, [], SeedFactory(2), 3000.0
    ).run()
    assert not pd.DataFrame(a["downtime"]).equals(pd.DataFrame(c["downtime"]))


def test_fewer_operators_than_machines_serialises_the_station_and_keeps_the_time_partition():
    p = quiet_params(operators={"1:CUT": 1})
    machines = [machine(1, "CUT"), machine(2, "CUT")]
    orders = [order(1, 0.0, 100, ["CUT"]), order(2, 0.0, 100, ["CUT"])]
    log = run(p, machines, orders, 1000.0)
    ev = sorted(log["production"], key=lambda e: e["start_min"])
    assert ev[0]["end_min"] <= ev[1]["start_min"] + 1e-9  # one operator: never two jobs at once
    waiting = [
        d
        for d in log["downtime"]
        if d["category"] == "starved" and d["machine_id"] == ev[1]["machine_id"]
    ]
    assert sum(d["end_min"] - d["start_min"] for d in waiting) >= 100.0 - 1e-6
    for mid in (1, 2):  # setup + run + downtime still equals the horizon
        work = sum(
            e["setup_minutes"] + e["run_minutes"]
            for e in log["production"]
            if e["machine_id"] == mid
        )
        down = sum(d["end_min"] - d["start_min"] for d in log["downtime"] if d["machine_id"] == mid)
        assert work + down == pytest.approx(1000.0, abs=1e-6)
    both = run(quiet_params(), machines, orders, 1000.0)  # default: one operator per machine
    assert max(e["end_min"] for e in both["production"]) == pytest.approx(100.0)


def test_helper_operator_speeds_a_slow_machine_but_never_beyond_ideal():
    slow = machine(1, "CUT", cycle_factor=1.2)
    base = run(quiet_params(helper_gain=0.1), [slow], [order(1, 0.0, 100, ["CUT"])], 1000.0)
    helped = run(
        quiet_params(helper_gain=0.1, operators={"1:CUT": 2}),
        [slow],
        [order(1, 0.0, 100, ["CUT"])],
        1000.0,
    )
    assert base["production"][0]["run_minutes"] == pytest.approx(120.0)
    assert helped["production"][0]["run_minutes"] == pytest.approx(100.0 * 1.2 * 0.9)
    fast = machine(1, "CUT", cycle_factor=1.0)
    capped = run(
        quiet_params(helper_gain=0.5, operators={"1:CUT": 3}),
        [fast],
        [order(1, 0.0, 100, ["CUT"])],
        1000.0,
    )
    assert capped["production"][0]["run_minutes"] == pytest.approx(100.0)  # clamped at ideal
