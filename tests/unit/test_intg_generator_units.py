"""SDL Integrity generator helpers: exact splits, calendar, delegation of authority, numbering."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_integrity_generator_u", ROOT / "projects/05-sdl-integrity/src/generation/generator.py"
)
g = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = g
_spec.loader.exec_module(g)

pytestmark = pytest.mark.unit


def test_split_counts_sums_and_respects_minimum():
    c = g.split_counts([0.5, 0.3, 0.2], 10, minimum=2)
    assert sum(c) == 10 and min(c) >= 2
    with pytest.raises(ValueError):
        g.split_counts([1, 1, 1], 5, minimum=2)


def test_split_cents_is_exact_and_positive():
    rng = np.random.default_rng(1)
    totals = np.array([100_000, 5_000, 123_457, 2_001])
    k = np.array([3, 1, 7, 2])
    grp, parts = g.split_cents(rng, totals, k)
    assert np.array_equal(np.bincount(grp, weights=parts).astype(int), totals)
    assert np.array_equal(np.bincount(grp), k)
    assert (parts > 0).all()


def test_weekday_and_next_business_day():
    d = np.array(["2024-01-05", "2024-01-06", "2024-01-07", "2024-01-08"], dtype="datetime64[D]")
    assert list(g.weekday(d)) == [4, 5, 6, 0]  # Friday, Saturday, Sunday, Monday
    assert list(g.next_business_day(d).astype(str)) == [
        "2024-01-05",
        "2024-01-08",
        "2024-01-08",
        "2024-01-08",
    ]


def test_required_level_follows_the_delegation_table():
    limits = [10_000, 50_000, 250_000]
    amounts = [50, 10_000, 10_000.01, 50_000, 250_000.01, 3_000_000]
    assert list(g.required_level(amounts, limits)) == [1, 1, 2, 2, 4, 4]


def test_near_duplicate_number_differs_after_normalization():
    rng = np.random.default_rng(3)

    def norm(s):
        return "".join(ch for ch in s.upper() if ch.isalnum())

    for number in ["INV-001234", "2024/00871", "0004512"]:
        for _ in range(20):
            alt = g.alter_number(rng, number)
            assert norm(alt) != norm(number)


def test_remap_orders_by_time_with_random_tie_break():
    df = pd.DataFrame({"k": [10, 11, 12], "t": [3, 1, 2]})
    m = g.remap(df, np.random.default_rng(0), ["t"])
    assert m == {11: 1, 12: 2, 10: 3}


def test_tokens_are_unique_and_avoid_taken():
    taken = {"ACCT-12345678"}
    out = g.tokens(np.random.default_rng(5), 500, taken)
    assert len(set(out)) == 500 and "ACCT-12345678" not in out
    assert all(t.startswith("ACCT-") and len(t) == 13 for t in out)
