"""SDL Control generator building blocks on hand-sized fixtures."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_control_generator_u", ROOT / "projects/03-sdl-control/src/generation/generator.py"
)
gen = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = gen
_spec.loader.exec_module(gen)


def test_exact_counts_always_sum_to_n():
    shares = {"a": 0.6, "b": 0.15, "c": 0.15, "d": 0.10}
    for n in (4, 5, 7, 30, 500):
        counts = dict(gen._exact_counts(shares, n))
        assert sum(counts.values()) == n
        assert all(v >= 0 for v in counts.values())
    assert dict(gen._exact_counts(shares, 500)) == {"a": 300, "b": 75, "c": 75, "d": 50}


def test_backorders_go_to_the_oldest_line_first_and_cancel_last():
    # One SKU, one cohort (day 0) with two lines short by 10 and 6. Stock clears 12 on day 3,
    # the last 4 units are cancelled on day 15. Oldest line first: line 0 is cleared 10, line 1
    # gets 2 cleared and 4 cancelled.
    lines = pd.DataFrame({"sku_idx": [0, 0], "t": [0, 0], "short_qty": [10, 6]})
    sim = {
        "clear": {
            "t": np.array([3]),
            "sku": np.array([0]),
            "cohort": np.array([0]),
            "qty": np.array([12]),
        },
        "cancel": {
            "t": np.array([15]),
            "sku": np.array([0]),
            "cohort": np.array([0]),
            "qty": np.array([4]),
        },
    }
    out = gen.allocate_backorders(None, lines, sim)
    assert out["cleared_qty"].tolist() == [10, 2]
    assert out["cancelled_qty"].tolist() == [0, 4]
    assert out["last_clear_t"].tolist() == [3, 3]
    assert sum(q for _, _, q in out.attrs["pieces"]) == 12


def test_backorder_clearance_split_over_several_days():
    lines = pd.DataFrame({"sku_idx": [0, 0], "t": [0, 0], "short_qty": [5, 5]})
    sim = {
        "clear": {
            "t": np.array([2, 4]),
            "sku": np.array([0, 0]),
            "cohort": np.array([0, 0]),
            "qty": np.array([3, 7]),
        },
        "cancel": {k: np.array([], dtype=int) for k in ("t", "sku", "cohort", "qty")},
    }
    out = gen.allocate_backorders(None, lines, sim)
    assert out["cleared_qty"].tolist() == [5, 5]
    assert out["last_clear_t"].tolist() == [4, 4]
