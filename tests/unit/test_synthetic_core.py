import numpy as np
import pandas as pd
import pytest

from sdl.synthetic_core import (
    SeedFactory,
    build_calendar,
    dataframe_fingerprint,
    inject_collective,
    inject_contextual,
    inject_point,
    linear_trend,
    load_config,
    seasonal_index,
)
from sdl.synthetic_core.config import deep_merge


def test_seed_streams_are_deterministic_and_independent():
    a = SeedFactory(7).rng("x").random(5)
    b = SeedFactory(7).rng("x").random(5)
    c = SeedFactory(7).rng("y").random(5)
    d = SeedFactory(8).rng("x").random(5)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
    assert not np.array_equal(a, d)


def test_deep_merge_nested_override_keeps_siblings():
    merged = deep_merge({"a": {"b": 1, "c": 2}}, {"a": {"b": 9}})
    assert merged == {"a": {"b": 9, "c": 2}}


def test_load_config_layers_yaml_files(tmp_path):
    base = tmp_path / "base.yaml"
    env = tmp_path / "env.yaml"
    base.write_text(
        "generation: {seed: 1, mode: dev, scale: 1.0, start_date: '2024-01-01', end_date: '2024-02-01'}"
    )
    env.write_text("generation: {scale: 0.5}")
    cfg = load_config(base, env)
    assert cfg.seed == 1 and cfg.scale == 0.5
    assert cfg.count(100) == 50 and cfg.count(1, minimum=3) == 3


@pytest.mark.parametrize(
    "patch",
    [{"mode": "huge"}, {"scale": 0}, {"start_date": "2025-01-01", "end_date": "2024-01-01"}],
)
def test_invalid_config_rejected(patch):
    gen = {
        "seed": 1,
        "mode": "dev",
        "scale": 1.0,
        "start_date": "2024-01-01",
        "end_date": "2024-02-01",
    }
    gen.update(patch)
    with pytest.raises(ValueError):
        load_config(overrides={"generation": gen})


def test_repo_configs_load():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2] / "configs"
    for env in ("dev", "demo", "stress"):
        cfg = load_config(root / "base.yaml", root / "environments" / f"{env}.yaml")
        assert cfg.mode == env


def test_calendar_is_complete_and_unique():
    cal = build_calendar("2024-01-01", "2024-12-31")
    assert len(cal) == 366 and cal["date_key"].is_unique
    assert cal.loc[cal["date"] == "2024-01-06", "is_weekend"].item()  # Saturday


def test_calendar_fiscal_year_rolls_over():
    cal = build_calendar("2024-06-01", "2024-08-01", fiscal_year_start_month=7)
    june = cal[cal["month"] == 6].iloc[0]
    july = cal[cal["month"] == 7].iloc[0]
    assert (june["fiscal_year"], june["fiscal_month"]) == (2024, 12)
    assert (july["fiscal_year"], july["fiscal_month"]) == (2025, 1)


def test_trend_and_seasonality_shapes():
    t = linear_trend(5, 0.4)
    assert t[0] == 1.0 and t[-1] == pytest.approx(1.4)
    dates = pd.Series(pd.date_range("2024-01-01", periods=12, freq="MS"))
    s = seasonal_index(dates, amplitude=0.2, peak_month=12)
    assert s.argmax() == 11 and s.mean() == pytest.approx(1.0)


def test_point_anomalies_labelled_and_applied():
    rng = np.random.default_rng(0)
    base = np.full(5000, 100.0)
    out, labels = inject_point(base, rate=0.02, magnitude=2.0, rng=rng)
    flagged = labels["is_anomaly"].to_numpy()
    assert 0.01 < flagged.mean() < 0.03
    assert np.all(out[~flagged] == 100.0) and np.all(out[flagged] != 100.0)


def test_point_anomalies_never_flip_sign_of_non_negative_quantities():
    out, labels = inject_point(
        np.full(2000, 50.0), rate=0.3, magnitude=3.0, rng=np.random.default_rng(4)
    )
    assert (out >= 0).all() and labels["is_anomaly"].sum() > 0
    signed, _ = inject_point(
        np.full(2000, 50.0),
        rate=0.3,
        magnitude=3.0,
        rng=np.random.default_rng(4),
        non_negative=False,
    )
    assert (signed < 0).any()


def test_contextual_anomalies_only_in_context():
    mask = np.zeros(1000, bool)
    mask[:200] = True
    out, labels = inject_contextual(
        np.ones(1000), mask, rate=1.0, magnitude=1.0, rng=np.random.default_rng(1)
    )
    assert labels["is_anomaly"].sum() == 200 and not labels["is_anomaly"].iloc[200:].any()
    assert (out[:200] == 2.0).all()


def test_collective_anomalies_are_contiguous_windows():
    out, labels = inject_collective(
        np.ones(500), n_events=3, length=10, magnitude=1.0, rng=np.random.default_rng(2)
    )
    assert labels["is_anomaly"].sum() == 30
    assert (out[labels["is_anomaly"].to_numpy()] == 2.0).all()


def test_fingerprint_detects_value_and_order_changes():
    df = pd.DataFrame({"a": [1, 2, 3], "b": ["x", "y", "z"]})
    assert dataframe_fingerprint(df) == dataframe_fingerprint(df.copy())
    changed = df.copy()
    changed.loc[1, "a"] = 99
    assert dataframe_fingerprint(df) != dataframe_fingerprint(changed)
    assert dataframe_fingerprint(df) != dataframe_fingerprint(df.iloc[::-1].reset_index(drop=True))
