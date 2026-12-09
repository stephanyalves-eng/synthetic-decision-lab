"""SDL Quality generator helpers: exact splits, shifts, season, out-of-spec probabilities."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_quality_generator_u", ROOT / "projects/06-sdl-quality/src/generation/generator.py"
)
g = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = g
_spec.loader.exec_module(g)

pytestmark = pytest.mark.unit


def test_split_counts_sums_and_respects_minimum():
    c = g.split_counts([0.3, 0.3, 0.2, 0.2], 20, minimum=1)
    assert c == [6, 6, 4, 4]
    assert sum(g.split_counts([0.3, 0.3, 0.2, 0.2], 4, minimum=1)) == 4
    with pytest.raises(ValueError):
        g.split_counts([1, 1, 1], 2, minimum=1)


def test_shift_boundaries():
    secs = np.array([0, 6, 13, 14, 21, 22, 23]) * 3600 + 59
    assert list(g.shift_of(secs)) == ["C", "A", "A", "B", "B", "C", "C"]


def test_season_peaks_in_july_and_bottoms_in_january():
    days = np.arange(366)
    s = g.seasonal(days)
    assert 180 <= int(np.argmax(s)) <= 210
    assert s[10] < -0.9


def test_out_of_spec_probability_known_values():
    # normal process centred, Cp = 1: 0.27% outside; one-sided log-normal 3 log-sd below the USL
    p = g.out_of_spec_prob(
        np.array(["normal", "normal", "lognormal"]),
        np.array([10.0, 10.3, np.log(2.0) - 3 * 0.4]),
        np.array([0.1, 0.1, 0.4]),
        np.array([9.7, 9.7, np.nan]),
        np.array([10.3, 10.3, 2.0]),
    )
    assert p[0] == pytest.approx(2 * stats.norm.sf(3), rel=1e-12)
    assert p[1] == pytest.approx(0.5 + stats.norm.cdf(-6), rel=1e-9)
    assert p[2] == pytest.approx(stats.norm.sf(3), rel=1e-12)


def test_remap_orders_by_time_with_random_tie_break():
    import pandas as pd

    df = pd.DataFrame({"k": [10, 11, 12, 13], "t": [3, 1, 2, 1]})
    m = g.remap(df, np.random.default_rng(0), ["t"])
    assert m[12] == 3 and m[10] == 4 and {m[11], m[13]} == {1, 2}
