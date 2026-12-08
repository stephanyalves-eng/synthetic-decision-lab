"""SDL Performance regression pins: seed-stream aggregates of the dev dataset.

These are aggregates, not byte hashes (ADR-009). A change means the generator or its config
changed: re-pin deliberately and record why in CHANGELOG.md. Demo aggregates are pinned in
tests/integration/test_perf_generator.py.
"""

import importlib.util
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.regression

ROOT = Path(__file__).resolve().parents[2]
_spec = importlib.util.spec_from_file_location(
    "sdl_performance_pinned_build",
    ROOT / "projects/04-sdl-performance/src/generation/build_dataset.py",
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    return bd.build("dev", out=tmp_path_factory.mktemp("perf_pin"))[1].tables


def test_dev_row_counts_are_pinned(dev):
    assert {k: len(v) for k, v in dev.items()} == {
        "dim_period": 36,
        "dim_business_unit": 6,
        "dim_cost_center": 19,
        "dim_account": 16,
        "dim_customer_segment": 4,
        "dim_product": 10,
        "product_price_list": 38,
        "input_cost_index": 180,
        "sales_transaction": 1543,
        "cost_transaction": 3701,
        "gl_journal_line": 10913,
        "budget_sales": 1320,
        "forecast_sales": 1956,
        "budget_fixed_cost": 2736,
        "forecast_fixed_cost": 4104,
    }


def test_dev_money_aggregates_are_pinned(dev):
    s, c = dev["sales_transaction"], dev["cost_transaction"]
    assert int(s["quantity"].sum()) == 643015
    assert round(s["net_amount"].sum(), 2) == 30230674.31
    assert round(c["amount_abs"].sum(), 2) == 9071828.36
    assert round(dev["gl_journal_line"]["amount"].sum(), 2) == 2510800.79  # EBIT of 3 years
    assert int(dev["budget_sales"]["quantity"].sum()) == 641990
    assert round(dev["budget_fixed_cost"]["amount"].sum(), 2) == -8674613.64
