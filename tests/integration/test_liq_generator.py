"""SDL Liquidity generator: contracts, reconciliation, determinism and causal sanity (dev scale)."""

import numpy as np
import pandas as pd
import pytest
from _liq_support import build_module, dev_build

pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def liq_dev_build():
    return dev_build()


@pytest.fixture(scope="module")
def liq_build_module():
    return build_module()


def test_quality_report_has_no_errors(liq_dev_build):
    _, _, report, _, _ = liq_dev_build
    assert report.passed, report.failures
    assert len(report.results) >= 100


def test_bank_balances_reconcile_with_the_ledger(liq_dev_build):
    _, result, _, _, _ = liq_dev_build
    t = result.tables
    day = t["cash_transaction"].groupby(["account_id", "txn_date"])["amount"].sum()
    b = t["bank_balance"].set_index(["account_id", "balance_date"])
    flow = (b["closing_balance"] - b["opening_balance"]).round(2)
    both = flow.index.union(day.index)
    assert np.allclose(
        flow.reindex(both, fill_value=0.0), day.reindex(both, fill_value=0.0).round(2), atol=0.01
    )


def test_receipts_trace_to_invoices_and_follow_business_days(liq_dev_build):
    _, result, _, _, _ = liq_dev_build
    t = result.tables
    rec = t["receivable"]
    paid = rec[rec["paid_date"].notna()]
    assert (paid["paid_date"].dt.day_of_week < 5).all()
    assert (paid["paid_date"] >= paid["invoice_date"]).all()
    assert (rec["due_date"] - rec["invoice_date"]).dt.days.eq(rec["terms_days"]).all()
    led = t["cash_transaction"]
    receipts = led[led["flow_type"] == "receipt"]
    assert receipts["source_id"].isin(rec["receivable_id"]).all()


def test_money_is_exact_in_cents(liq_dev_build):
    _, result, _, _, _ = liq_dev_build
    for name, col in [("receivable", "amount"), ("payable", "amount"), ("payroll_run", "amount")]:
        x = result.tables[name][col].to_numpy() * 100
        assert np.allclose(x, np.round(x), atol=1e-6)


def test_same_seed_is_identical_and_another_seed_differs(liq_build_module):
    _, a, _ = liq_build_module.generate("dev", 123)
    _, b, _ = liq_build_module.generate("dev", 123)
    _, c, _ = liq_build_module.generate("dev", 124)
    for name in ("receivable", "cash_transaction", "bank_balance"):
        pd.testing.assert_frame_equal(a.tables[name], b.tables[name])
    assert not a.tables["receivable"]["amount"].equals(c.tables["receivable"]["amount"])


def test_slower_customers_pay_later_and_cash_is_lower(liq_build_module):
    """Causal check: shifting every segment's payment bias later delays receipts and lowers cash."""
    from sdl.synthetic_core import GenerationContext

    base_cfg, base, _ = liq_build_module.generate("dev", 77)
    segs = [dict(s, bias_days=[b + 12 for b in s["bias_days"]]) for s in base_cfg.raw["segments"]]
    cfg = liq_build_module.load_project_config("dev", 77)
    cfg.raw["segments"] = segs
    gen = liq_build_module._load("generator").LiquidityGenerator()
    slow = gen.run(GenerationContext.from_config(cfg))

    def mean_lag(res):
        r = res.tables["receivable"]
        p = r[r["paid_date"].notna() & ~r["carried_in"].astype(bool)]
        return (p["paid_date"] - p["invoice_date"]).dt.days.mean()

    assert mean_lag(slow) > mean_lag(base) + 5

    # later payment lowers the cash collected by mid-window on the invoices issued in the window
    # (carried-in balances differ between the two builds, and the revolver would mask total cash)
    def collected_share(res):
        r = res.tables["receivable"]
        r = r[~r["carried_in"].astype(bool) & (r["invoice_date"] < "2024-05-01")]
        got = r["paid_date"].notna() & (r["paid_date"] < "2024-07-01")
        return float(r["amount"][got].sum() / r["amount"].sum())

    assert collected_share(slow) < collected_share(base)


def test_ground_truth_labels_stay_out_of_the_observable_tables(liq_dev_build):
    _, result, _, _, _ = liq_dev_build
    labels = {"true_delay_days", "true_bias_days", "never_paid", "disputed", "deteriorated"}
    observed = {c for t in result.tables.values() for c in t.columns}
    assert not labels & observed
