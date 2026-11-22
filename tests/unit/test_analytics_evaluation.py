import math

import pandas as pd
import pytest

from sdl.analytics_core import KpiDefinition, KpiRegistry, chronological_split, safe_divide
from sdl.evaluation import (
    LeakageError,
    assert_chronological_order,
    assert_no_label_leakage,
    bias,
    confusion,
    mae,
    naive_forecast,
    seasonal_naive_forecast,
    wape,
)


def test_safe_divide_scalar_and_series():
    assert math.isnan(safe_divide(1, 0))
    assert safe_divide(6, 3) == 2
    out = safe_divide(pd.Series([1.0, 2.0]), pd.Series([0.0, 4.0]))
    assert math.isnan(out.iloc[0]) and out.iloc[1] == 0.5


def test_kpi_registry_rejects_duplicates_and_flags_undocumented():
    reg = KpiRegistry()
    reg.register(
        KpiDefinition(
            "otd",
            "On-Time Delivery",
            "Share delivered by promise date",
            "on_time / delivered",
            "order line",
            "%",
        )
    )
    reg.register(KpiDefinition("bad", "Bad", "", "", "", "%"))
    with pytest.raises(ValueError):
        reg.register(KpiDefinition("otd", "dup", "d", "f", "g", "%"))
    assert reg.undocumented() == ["bad"] and len(reg) == 2


def test_chronological_split_has_no_overlap_and_keeps_all_rows():
    df = pd.DataFrame({"t": pd.date_range("2024-01-01", periods=100).repeat(2), "v": range(200)})
    tr, va, te = chronological_split(df, "t", train=0.6, validation=0.2)
    assert len(tr) + len(va) + len(te) == len(df)
    assert tr["t"].max() < va["t"].min() and va["t"].max() < te["t"].min()
    assert len(te) > 0
    assert_chronological_order(tr, te, "t")


def test_chronological_split_rejects_bad_fractions():
    df = pd.DataFrame({"t": pd.date_range("2024-01-01", periods=10), "v": range(10)})
    with pytest.raises(ValueError):
        chronological_split(df, "t", train=0.9, validation=0.2)


def test_confusion_metrics_include_false_positive_rate():
    m = confusion([1, 1, 0, 0, 0, 0], [1, 0, 1, 0, 0, 0])
    assert (m.tp, m.fp, m.tn, m.fn) == (1, 1, 3, 1)
    assert m.precision == 0.5 and m.recall == 0.5 and m.false_positive_rate == 0.25


def test_forecast_metrics_and_baselines():
    a, f = [100, 100], [110, 90]
    assert mae(a, f) == 10 and wape(a, f) == 0.1 and bias(a, f) == 0.0
    assert list(naive_forecast([1, 2, 3], 2)) == [3, 3]
    assert list(seasonal_naive_forecast([1, 2, 3, 4], 5, 2)) == [3, 4, 3, 4, 3]


def test_leakage_guards():
    assert_no_label_leakage(["amount", "age"], forbidden=["is_fraud"])
    with pytest.raises(LeakageError):
        assert_no_label_leakage(["amount", "is_fraud"], forbidden=["is_fraud"])
    with pytest.raises(LeakageError):
        assert_no_label_leakage(["gt_label"], forbidden=[])
    train = pd.DataFrame({"t": [1, 2, 3]})
    with pytest.raises(LeakageError):
        assert_chronological_order(train, pd.DataFrame({"t": [3, 4]}), "t")
