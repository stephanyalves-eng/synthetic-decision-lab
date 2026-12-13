"""SDL Liquidity pinned aggregates (dev build, seed 20260108): counts exact, sums within 1e-6.

A change that moves these numbers is a change in the generator or the models; update the pins only
deliberately, with a CHANGELOG entry.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def liq_dev_build(tmp_path_factory):
    name = "sdl_liquidity_build_session"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(
            name, ROOT / "projects/08-sdl-liquidity/src/generation/build_dataset.py"
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    out = tmp_path_factory.mktemp("liq_dev_pinned")
    cfg, result, report, derived = sys.modules[name].build("dev", out=out)
    return cfg, result, report, derived, out


DEV_ROWS = {
    "dim_customer": 20,
    "dim_supplier": 15,
    "receivable": 627,
    "payable": 471,
    "payroll_run": 52,
    "debt_schedule": 78,
    "cash_transaction": 2339,
    "bank_balance": 4368,
}


def test_dev_row_counts_are_pinned(liq_dev_build):
    _, result, _, _, _ = liq_dev_build
    assert {n: len(result.tables[n]) for n in DEV_ROWS} == DEV_ROWS
    assert {n: len(df) for n, df in result.ground_truth.items()} == {
        "gt_event": 2, "gt_customer_truth": 20, "gt_receivable_truth": 627,
    }  # fmt: skip


def test_dev_sums_are_pinned(liq_dev_build):
    _, result, report, derived, _ = liq_dev_build
    t = result.tables
    assert len(report.results) == 117
    assert t["receivable"]["amount"].sum() == pytest.approx(5_742_400.04, rel=1e-6)
    assert t["payable"]["amount"].sum() == pytest.approx(3_130_745.12, rel=1e-6)
    cw = derived["cash_week"]
    assert cw["receipts"].sum() == pytest.approx(5_088_391.45, rel=1e-6)
    assert cw["closing_cash"].iloc[-1] == pytest.approx(57_405.77, rel=1e-6)
    assert cw["closing_cash"].min() == pytest.approx(35_993.24, rel=1e-6)


def test_dev_forecast_and_scenarios_are_pinned(liq_dev_build):
    derived = liq_dev_build[3]
    f = derived["cash_forecast"]
    assert len(f) == 1599
    assert f.loc[f["method"] == "ledger_model", "receipts"].sum() == pytest.approx(
        31_663_361.92, rel=1e-6
    )
    k = derived["scenario_kpi"]
    mc = k[k["kpi_key"] == "min_cash"].set_index("run_key")["mean"]
    assert mc["S0"] == pytest.approx(5224.29, abs=0.01)
    assert mc["S5"] == pytest.approx(-301_334.45, abs=0.01)
