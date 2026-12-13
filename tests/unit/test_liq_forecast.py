"""SDL Liquidity forecast and simulator building blocks on hand-made inputs."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


gen = _load("sdl_liq_gen_unit", "projects/08-sdl-liquidity/src/generation/generator.py")
fc = _load("sdl_liquidity_forecast", "projects/08-sdl-liquidity/src/analytics/forecast.py")
sim = _load("sdl_liquidity_simulator", "projects/08-sdl-liquidity/src/simulation/simulator.py")


def test_split_counts_sum_and_minimum():
    c = gen.split_counts([0.1, 0.35, 0.55], 20, minimum=1)
    assert sum(c) == 20 and min(c) >= 1
    with pytest.raises(ValueError):
        gen.split_counts([0.5, 0.5], 1, minimum=1)


def test_weekend_moves_to_monday_and_previous_business_day():
    # day 0 is a Monday: 5 = Saturday, 6 = Sunday, 7 = Monday
    assert list(gen.to_business_day(np.array([4, 5, 6, 7]))) == [4, 7, 7, 7]
    assert list(gen.prev_business_day(np.array([7, 8, 11]))) == [4, 7, 10]  # Mon -> Fri, Tue -> Mon


def test_empirical_distribution_and_its_never_paid_mass():
    e = fc.Emp(np.array([1.0, 2.0, 3.0]), n_inf=1)
    assert e.n == 4
    assert e.cdf_lt(2.0) == pytest.approx(0.25)  # only the value 1 is below 2
    assert e.cdf_lt(100.0) == pytest.approx(0.75)  # a quarter of the mass is never paid
    s = e.sample(np.array([0.0, 0.4, 0.99]))
    assert s[0] == 1.0 and s[1] == 2.0 and s[2] >= fc.INF / 2


def test_week_edges_give_weekend_payments_to_the_next_week():
    lat = np.array([0.0])
    lo1, hi1 = fc._week_edges(lat, 1)
    lo2, hi2 = fc._week_edges(lat, 2)
    assert (lo1[0], hi1[0]) == (-2.0, 5.0)  # Saturday before the origin to Friday
    assert lo2[0] == hi1[0] - 0 + 0 or lo2[0] == 5.0  # next week starts at the Saturday
    assert hi2[0] == 12.0


def test_business_week_matches_the_week_edges():
    assert list(sim.business_week(np.array([-3.0, 0.0, 4.9, 5.0, 6.9, 7.0, 11.9, 12.0]))) == [
        0,
        0,
        0,
        1,
        1,
        1,
        1,
        2,
    ]


def test_cohort_matrix_conserves_the_paid_share_and_timing():
    hist = np.zeros(fc.LAG_DAYS)
    hist[30] = 0.6  # 60% paid after 30 days, the rest never within 400 days
    m = fc.cohort_matrix(hist)
    # invoices issued in week 1 (Wednesday) are paid on day 2 + 30 = 32, week 5 (days 28-34, Saturday rule)
    assert m[0].sum() == pytest.approx(0.6) and m[0, 4] == pytest.approx(0.6)
    # a 10 day delay shifts the cash later: 2 + 40 = 42 -> week 7
    later = fc.cohort_matrix(hist, shift_days=10)
    assert later[0, 6] == pytest.approx(0.6) and later[0, 4] == 0.0
    # invoices issued in the last horizon weeks cannot be collected inside the horizon
    assert m[-1].sum() == 0.0


def test_payment_delay_shifts_projected_cash_timing():
    """A later payment moves cash later: the cumulative expected receipts fall, never rise."""
    hist = np.zeros(fc.LAG_DAYS)
    hist[20:40] = 0.05
    base = fc.cohort_matrix(hist).sum(axis=0).cumsum()
    for d in (5, 10, 20):
        late = fc.cohort_matrix(hist, shift_days=d).sum(axis=0).cumsum()
        assert (late <= base + 1e-12).all() and late[-1] < base[-1]
