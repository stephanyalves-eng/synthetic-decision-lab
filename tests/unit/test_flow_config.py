"""SDL Flow plant configuration: topology, routings and scaling are internally consistent."""

from pathlib import Path

import pytest

from sdl.synthetic_core import load_config

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "02-sdl-flow"


def _cfg(env: str):
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
    )


@pytest.fixture(scope="module")
def raw():
    return _cfg("demo").raw


def test_window_is_twelve_months_and_seed_is_project_seed(raw):
    assert raw["generation"]["seed"] == 20260102
    assert raw["generation"]["start_date"] == "2025-01-01"
    assert raw["generation"]["end_date"] == "2025-12-31"


def test_topology_matches_demo_entity_counts(raw):
    plant, demo = raw["plant"], raw["entities_demo"]
    stations = len(plant["station_types"])
    assert len(plant["lines"]) == demo["production_lines"]
    assert len(plant["shifts"]) == demo["shifts"]
    assert sum(sum(line["machines_per_station"]) for line in plant["lines"]) == demo["machines"]
    for line in plant["lines"]:
        assert len(line["machines_per_station"]) == stations
        assert all(n >= 1 for n in line["machines_per_station"])


def test_shifts_cover_the_day_without_gap(raw):
    assert sum(s["hours"] for s in raw["plant"]["shifts"]) == 24
    starts = [int(s["start"][:2]) for s in raw["plant"]["shifts"]]
    for i, s in enumerate(raw["plant"]["shifts"]):
        assert (starts[i] + s["hours"]) % 24 == starts[(i + 1) % len(starts)]


def test_every_station_type_has_a_cycle_time(raw):
    plant = raw["plant"]
    assert set(plant["ideal_cycle_seconds"]) == set(plant["station_types"])
    assert all(v > 0 for v in plant["ideal_cycle_seconds"].values())


def test_routings_follow_flow_order_without_going_back(raw):
    order = {t: i for i, t in enumerate(raw["plant"]["station_types"])}
    for name, steps in raw["routings"].items():
        assert steps, name
        assert all(s in order for s in steps), name
        positions = [order[s] for s in steps]
        assert positions == sorted(set(positions)), f"{name} repeats or goes backwards"


def test_families_use_known_routings_and_lines(raw):
    line_ids = {line["line_id"] for line in raw["plant"]["lines"]}
    for fam in raw["product_families"]:
        assert fam["routing"] in raw["routings"]
        assert fam["ideal_ct_multiplier"] > 0
        assert set(fam["eligible_lines"]) <= line_ids and fam["eligible_lines"]


def test_every_line_can_make_some_family_and_every_routing_is_used(raw):
    fams = raw["product_families"]
    for line in raw["plant"]["lines"]:
        assert any(line["line_id"] in f["eligible_lines"] for f in fams)
    assert {f["routing"] for f in fams} == set(raw["routings"])


@pytest.mark.parametrize(
    ("env", "orders", "products"), [("dev", 60, 4), ("demo", 6000, 40), ("stress", 60000, 400)]
)
def test_volume_scales_by_mode_but_topology_does_not(env, orders, products):
    cfg = _cfg(env)
    demo = cfg.raw["entities_demo"]
    assert cfg.count(demo["production_orders"]) == orders
    # the generator needs at least one product per family, so it passes minimum=len(families)
    assert cfg.count(demo["products"], minimum=len(cfg.raw["product_families"])) == products
    assert len(cfg.raw["plant"]["lines"]) == 3
