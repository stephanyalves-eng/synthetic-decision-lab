"""SDL Liquidity curated layer: independent pandas rebuild of the DuckDB SQL (dev build)."""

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


@pytest.fixture(scope="module")
def parts(liq_dev_build):
    cfg, result, _, derived, _ = liq_dev_build
    return cfg, result.tables, derived


def _week(s: pd.Series) -> pd.Series:
    d = pd.to_datetime(s)
    return (d - pd.to_timedelta(d.dt.day_of_week, unit="D")).dt.normalize()


def test_one_row_per_week_and_period_key(parts):
    cfg, _, cur = parts
    cw = cur["cash_week"]
    assert len(cw) == 104 and cw["week_start"].is_unique
    assert cw["week_start"].dt.day_of_week.eq(0).all()
    assert cw["period_key"].eq(cw["week_start"].dt.year * 100 + cw["week_start"].dt.month).all()


def test_cash_week_flows_match_the_ledger(parts):
    _, t, cur = parts
    led = t["cash_transaction"].assign(week_start=lambda d: _week(d["txn_date"]))
    cw = cur["cash_week"].set_index("week_start")
    by = led.groupby(["week_start", "flow_type"])["amount"].sum().unstack(fill_value=0.0)
    by = by.reindex(cw.index, fill_value=0.0)
    assert np.allclose(cw["receipts"], by["receipt"], atol=0.01)
    assert np.allclose(cw["supplier_payments"], -by["supplier_payment"], atol=0.01)
    assert np.allclose(cw["payroll"], -by["payroll"], atol=0.01)
    assert np.allclose(cw["capex"], -by["capex"], atol=0.01)
    own = cw["total_disbursements"] - (
        cw[
            [
                "supplier_payments",
                "payroll",
                "operating_expenses",
                "capex",
                "debt_principal",
                "debt_interest",
            ]
        ].sum(axis=1)
    )
    assert np.allclose(own, 0.0, atol=0.01)
    assert np.allclose(cw["net_cash_flow"], cw["receipts"] - cw["total_disbursements"], atol=0.01)


def test_cash_chain_and_closing_matches_bank_balance(parts):
    _, t, cur = parts
    cw = cur["cash_week"].sort_values("week_start").reset_index(drop=True)
    assert np.allclose(
        cw["opening_cash"] + cw["net_cash_flow"] + cw["revolver_net"], cw["closing_cash"], atol=0.01
    )
    assert np.allclose(
        cw["opening_cash"].iloc[1:].to_numpy(), cw["closing_cash"].iloc[:-1].to_numpy(), atol=0.01
    )
    bank = t["bank_balance"].groupby("balance_date")["closing_balance"].sum()
    friday_end = bank.reindex(cw["week_start"] + pd.Timedelta(days=6)).to_numpy()
    assert np.allclose(cw["closing_cash"], friday_end, atol=0.01)


def test_receivables_balance_and_aging_rebuild(parts):
    _, t, cur = parts
    cw = cur["customer_week"]
    rec = t["receivable"]
    sample = cw[cw["week_start"].isin(cw["week_start"].drop_duplicates().iloc[[10, 50, 90]])]
    for we, grp in sample.groupby(sample["week_start"] + pd.Timedelta(days=6)):
        open_ = rec[
            (rec["invoice_date"] <= we) & (rec["paid_date"].isna() | (rec["paid_date"] > we))
        ]
        assert grp["ar_end"].sum() == pytest.approx(open_["amount"].sum(), abs=0.01)
        overdue = (we - open_["due_date"]).dt.days
        assert grp["ar_90p"].sum() == pytest.approx(
            open_.loc[overdue > 90, "amount"].sum(), abs=0.01
        )
        assert grp["ar_current"].sum() == pytest.approx(
            open_.loc[overdue <= 0, "amount"].sum(), abs=0.01
        )
    buckets = ["ar_current", "ar_1_30", "ar_31_60", "ar_61_90", "ar_90p"]
    assert np.allclose(cw[buckets].sum(axis=1), cw["ar_end"], atol=0.01)
    pw = cur["supplier_week"]
    assert np.allclose(
        pw[["ap_current", "ap_1_30", "ap_31_60", "ap_61_90", "ap_90p"]].sum(axis=1),
        pw["ap_end"],
        atol=0.01,
    )


def test_invoiced_and_collected_totals(parts):
    _, t, cur = parts
    rec = t["receivable"]
    cw = cur["customer_week"]
    assert cw["invoiced"].sum() == pytest.approx(
        rec.loc[~rec["carried_in"].astype(bool), "amount"].sum(), abs=0.01
    )
    led = t["cash_transaction"]
    assert cw["collected"].sum() == pytest.approx(
        led.loc[led["flow_type"] == "receipt", "amount"].sum(), abs=0.01
    )


def test_account_week_and_origin_tags_and_no_labels(parts):
    _, _, cur = parts
    aw = cur["account_week"]
    assert not aw.duplicated(["account_id", "week_start"]).any()
    assert (aw["min_balance"] <= aw["closing_balance"] + 1e-6).all()
    assert set(cur["cash_week"]["data_origin"]) == {"synthetic_fact"}
    assert set(cur["cash_forecast"]["data_origin"]) == {"analytical_estimate"}
    assert set(cur["scenario_kpi"]["data_origin"]) == {"scenario"}
    labels = {"true_delay_days", "true_bias_days", "never_paid", "disputed", "deteriorated"}
    assert not labels & {c for df in cur.values() for c in df.columns}
