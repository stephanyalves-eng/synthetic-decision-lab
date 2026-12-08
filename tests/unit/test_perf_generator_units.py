"""SDL Performance generator building blocks on hand-sized inputs."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_performance_generator_u", ROOT / "projects/04-sdl-performance/src/generation/generator.py"
)
gen = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = gen
_spec.loader.exec_module(gen)


def test_split_counts_respects_minimum_and_total():
    shares = [0.25, 0.25, 0.20, 0.15, 0.15]
    assert gen.split_counts(shares, 80, 2) == [20, 20, 16, 12, 12]
    assert gen.split_counts(shares, 10, 2) == [2, 2, 2, 2, 2]
    for n in (10, 11, 37, 800):
        c = gen.split_counts(shares, n, 2)
        assert sum(c) == n and min(c) >= 2


def test_split_quantity_and_cents_are_exact_and_positive():
    rng = np.random.default_rng(1)
    for q, k in [(1, 1), (7, 3), (500, 40), (40, 40)]:
        parts = gen.split_quantity(rng, q, k)
        assert len(parts) == k and parts.sum() == q and parts.min() >= 1
    for total, k in [(1, 1), (5, 5), (123457, 7), (100, 30)]:
        parts = gen.split_cents(rng, total, k)
        assert parts.sum() == total and parts.min() >= 1


def test_constant_elasticity_response():
    # doubling the price with elasticity -1.5 multiplies demand by 2 ** -1.5
    m = gen.demand_multiplier(np.array([20.0]), np.array([10.0]), np.array([-1.5]))
    assert np.isclose(m[0], 2**-1.5)
    assert gen.demand_multiplier(np.array([10.0]), np.array([10.0]), np.array([-2.0]))[0] == 1.0


def test_period_key_maps_month_index():
    assert gen.period_key(0) == 202201
    assert gen.period_key(12) == 202301
    assert gen.period_key(47) == 202512
    assert gen.period_key(np.array([11, 23])).tolist() == [202212, 202312]


def _ctx(env="dev"):
    from sdl.synthetic_core import GenerationContext, load_config

    cfg = load_config(
        ROOT / "configs/base.yaml",
        ROOT / f"configs/environments/{env}.yaml",
        ROOT / "projects/04-sdl-performance/config.yaml",
    )
    return GenerationContext.from_config(cfg)


def test_lifecycle_fades_only_discontinued_products():
    # regression: products that are never discontinued must keep full demand to the last month
    w = gen.build_world(_ctx("demo"))
    kept = (w.disc_t == gen.N_MONTHS) & (w.launch_t < 0)
    assert kept.sum() > 60
    assert (w.life[kept] == 1.0).all()
    gone = np.nonzero(w.disc_t < gen.N_MONTHS)[0]
    assert len(gone) == 4
    for p in gone:
        t = w.disc_t[p]
        assert w.life[p, t - 1] < 1.0 and (w.life[p, t:] == 0).all()
    launched = np.nonzero(w.launch_t >= 0)[0]
    assert len(launched) == 6
    for p in launched:
        t = w.launch_t[p]
        assert (w.life[p, :t] == 0).all() and 0 < w.life[p, t] < w.life[p, t + 3] < 1


def test_cost_indices_average_one_in_the_warm_up_year():
    w = gen.build_world(_ctx("dev"))
    assert np.allclose(w.mat_index[:, :12].mean(axis=1), 1.0)
    assert np.isclose(w.fr_index[:12].mean(), 1.0)


def test_invoices_hold_at_most_the_configured_lines_of_one_unit_segment_and_date():
    w = gen.build_world(_ctx("dev"))
    n = 23
    lines = pd.DataFrame(
        {
            "p": np.zeros(n, dtype=int),
            "s": np.r_[np.zeros(15, dtype=int), np.ones(8, dtype=int)],
            "invoice_date": pd.Timestamp("2023-03-01"),
            "shuffle": np.linspace(0, 1, n),
        }
    )
    out = gen.number_invoices(lines, w, 4)
    sizes = out.groupby("invoice_id").size()
    assert sizes.max() == 4
    assert len(sizes) == 4 + 2  # 15 lines -> 4 invoices, 8 lines -> 2
    assert out.groupby("invoice_id")["s"].nunique().max() == 1
    assert sorted(out["line_no"].unique()) == [1, 2, 3, 4]


def test_cost_centers_and_allowed_accounts():
    raw = _ctx().config.raw
    cc = gen.cost_center_table(raw)
    assert len(cc) == 19
    allowed = gen.allowed_accounts(raw)
    assert 5200 in allowed[11] and 5200 not in allowed[12]  # overhead only in manufacturing
    assert all(6700 in a for a in allowed.values())  # one-offs may hit any cost center
    assert gen.cost_center_bu(94) == gen.CORPORATE_ID
