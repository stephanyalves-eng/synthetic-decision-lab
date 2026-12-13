"""SDL Liquidity KPIs against hand-computed values on a tiny fixture."""

import importlib.util
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_liq_kpis_unit", ROOT / "projects/08-sdl-liquidity/src/analytics/kpis.py"
)
kp = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = kp
_spec.loader.exec_module(kp)

W1, W2 = pd.Timestamp("2024-01-01"), pd.Timestamp("2024-01-08")


def _curated():
    cash = pd.DataFrame(
        {
            "week_start": [W1, W2],
            "period_key": [202401, 202401],
            "opening_cash": [100.0, 120.0],
            "receipts": [50.0, 40.0],
            "total_disbursements": [30.0, 70.0],
            "net_cash_flow": [20.0, -30.0],
            "revolver_net": [0.0, 20.0],
            "closing_cash": [120.0, 110.0],
            "min_daily_cash": [90.0, 60.0],
            "revolver_drawn_end": [0.0, 20.0],
        }
    )
    ar = ["ar_1_30", "ar_31_60", "ar_61_90", "ar_90p"]
    cu = pd.DataFrame(
        [
            # customer, week, invoiced, collected, delay_amount_days, ar_end, ar_1_30, 31_60, 61_90, 90p
            (1, W1, 100.0, 40.0, 80.0, 60.0, 10.0, 0.0, 0.0, 0.0),
            (1, W2, 50.0, 60.0, 300.0, 70.0, 20.0, 5.0, 0.0, 0.0),
            (2, W1, 20.0, 10.0, -20.0, 30.0, 0.0, 0.0, 0.0, 0.0),
            (2, W2, 30.0, 20.0, 0.0, 40.0, 10.0, 0.0, 0.0, 5.0),
        ],
        columns=[
            "customer_id",
            "week_start",
            "invoiced",
            "collected",
            "delay_amount_days",
            "ar_end",
            *ar,
        ],
    )
    cu["period_key"] = 202401
    su = pd.DataFrame(
        [
            (1, W1, 80.0, 60.0, 0.0, 50.0),
            (1, W2, 70.0, 80.0, 160.0, 40.0),
        ],
        columns=["supplier_id", "week_start", "purchases", "paid", "delay_amount_days", "ap_end"],
    )
    su["period_key"] = 202401
    fc = pd.DataFrame(
        {
            "method": ["ledger_model"] * 4 + ["naive_average"],
            "is_backtest": [1, 1, 0, 0, 1],
            "net_cash_flow": [10.0, -5.0, 3.0, -4.0, 0.0],
            "actual_net_cash_flow": [14.0, -1.0, float("nan"), float("nan"), 0.0],
            "actual_receipts": [60.0, 40.0, float("nan"), float("nan"), 50.0],
            "actual_disbursements": [46.0, 41.0, float("nan"), float("nan"), 50.0],
            "forecast_closing_cash": [105.0, 95.0, 40.0, 30.0, 100.0],
            "actual_closing_cash": [100.0, 99.0, float("nan"), float("nan"), 100.0],
        }
    )
    return {
        "cash_week": cash,
        "customer_week": cu,
        "supplier_week": su,
        "dim_customer": pd.DataFrame(
            {
                "customer_id": [1, 2],
                "segment": ["Enterprise", "Small business"],
                "region": ["North", "South"],
            }
        ),
        "dim_supplier": pd.DataFrame({"supplier_id": [1], "category": ["Materials"]}),
        "dim_treasury_policy": pd.DataFrame({"min_cash": [50.0]}),
        "cash_forecast": fc,
    }


@pytest.fixture(scope="module")
def k():
    return kp.compute_all(_curated())


def test_cash_kpis(k):
    assert k["opening_cash"] == 100.0  # first week's opening
    assert k["closing_cash"] == 110.0  # last week's closing
    assert k["net_cash_flow"] == -10.0
    assert k["total_receipts"] == 90.0
    assert k["total_disbursements"] == 100.0
    assert k["revolver_drawn"] == 20.0
    assert k["lowest_daily_cash"] == 60.0
    assert k["weeks_of_cash_cover"] == pytest.approx(110.0 / 50.0)  # 100 / 2 weeks of disbursements


def test_opening_plus_net_plus_revolver_equals_closing(k):
    c = _curated()["cash_week"]
    assert k["opening_cash"] + k["net_cash_flow"] + c["revolver_net"].sum() == k["closing_cash"]


def test_receivables_kpis(k):
    assert k["invoiced"] == 200.0
    assert k["collected"] == 130.0
    assert k["receivables_balance"] == 110.0  # last week: 70 + 40
    assert k["overdue_receivables"] == 20 + 5 + 10 + 5
    assert k["overdue_share"] == pytest.approx(40.0 / 110.0)
    assert k["dso"] == pytest.approx(7 * (60 + 70 + 30 + 40) / 200.0)  # 7.0
    assert k["average_days_late"] == pytest.approx((80 + 300 - 20 + 0) / 130.0)


def test_payables_kpis(k):
    assert k["purchases"] == 150.0
    assert k["supplier_paid"] == 140.0
    assert k["payables_balance"] == 40.0
    assert k["dpo"] == pytest.approx(7 * (50 + 40) / 150.0)
    assert k["average_days_paid_vs_due"] == pytest.approx(160.0 / 140.0)
    assert k["cash_conversion_cycle"] == pytest.approx(k["dso"] - k["dpo"])


def test_forecast_kpis(k):
    # ledger_model backtest rows: |10-14| + |-5-(-1)| = 8 over gross (60+46) + (40+41) = 187
    assert k["forecast_error"] == pytest.approx(8.0 / 187.0)
    assert k["forecast_bias"] == pytest.approx(((105 - 100) + (95 - 99)) / 2)
    assert k["minimum_forecast_cash"] == 30.0  # latest (forward) forecast only
    assert k["funding_gap"] == 20.0  # policy 50 - 30


def test_selection_by_segment_and_region():
    c = _curated()
    ent = kp.compute_all(c, segment="Enterprise")
    assert ent["invoiced"] == 150.0 and ent["receivables_balance"] == 70.0
    assert ent["dso"] == pytest.approx(7 * (60 + 70) / 150.0)
    south = kp.compute_all(c, region="South")
    assert south["invoiced"] == 50.0 and south["collected"] == 30.0
    # cash KPIs ignore the customer filters
    assert ent["closing_cash"] == 110.0


def test_selection_by_month_and_year_partitions_the_whole():
    c = _curated()
    assert kp.compute_all(c, month=202401)["invoiced"] == kp.compute_all(c)["invoiced"]
    assert kp.compute_all(c, year=2024)["net_cash_flow"] == kp.compute_all(c)["net_cash_flow"]
    empty = kp.compute_all(c, month=202402)
    assert (
        empty["invoiced"] == 0.0 and math.isnan(empty["dso"]) and math.isnan(empty["closing_cash"])
    )


def test_ratio_never_divides_by_zero():
    c = _curated()
    c["customer_week"]["invoiced"] = 0.0
    assert math.isnan(kp.compute_all(c)["dso"])


def test_registry_is_documented_and_unique():
    reg = kp.build_registry()
    assert reg.undocumented() == []
    assert len(reg) == len(kp.REGISTRY_KEYS) == len(set(kp.REGISTRY_KEYS)) == 25
    assert all(d.compute is not None for d in reg)


def test_catalog_lists_every_kpi_and_the_scenario_kpis():
    text = kp.render_catalog()
    for d in kp.build_registry():
        assert d.name in text
    assert "Liquidity-at-Risk (95%)" in text and "simulated frequency" in text
