"""SDL Performance generator: contracts, reproducibility, causality, events and leakage guards."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.evaluation import assert_no_label_leakage

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "04-sdl-performance"
_spec = importlib.util.spec_from_file_location(
    "sdl_performance_build_t", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
contracts = bd._load("contracts")


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("perf_dev")
    cfg, result, report, _ = bd.build("dev", out=out)
    return cfg, result, report, out


@pytest.fixture(scope="module")
def demo(tmp_path_factory):
    out = tmp_path_factory.mktemp("perf_demo")
    cfg, result, report, _ = bd.build("demo", out=out)
    return cfg, result, report, out


def test_dev_passes_every_contract_and_reconciliation(dev):
    _, _, report, _ = dev
    assert report.passed, [f.message for f in report.failures]
    assert len(report.results) >= 140


def test_demo_passes_every_contract_reconciliation_and_volume_target(demo):
    _, result, report, _ = demo
    assert report.passed, [f.message for f in report.failures]
    assert not report.warnings, [w.message for w in report.warnings]
    t = result.tables
    # the spec's 150,000 financial and operational records
    assert len(t["sales_transaction"]) + len(t["cost_transaction"]) >= 150_000


def test_entity_counts_follow_the_mode(dev, demo):
    t_dev, t_demo = dev[1].tables, demo[1].tables
    assert len(t_dev["dim_product"]) == 10 and len(t_demo["dim_product"]) == 80
    for t in (t_dev, t_demo):  # structure is the same in every mode
        assert len(t["dim_business_unit"]) == 6
        assert len(t["dim_customer_segment"]) == 4
        assert len(t["dim_cost_center"]) == 19
        assert len(t["dim_account"]) == 16
        assert len(t["dim_period"]) == 36
    assert t_demo["dim_product"]["launch_period"].notna().sum() == 6
    assert t_demo["dim_product"]["discontinue_period"].notna().sum() == 4


def test_files_are_written_with_ground_truth_in_its_own_folder(dev):
    out = dev[3]
    assert (out / "raw" / "sales_transaction.parquet").is_file()
    assert (out / "ground_truth" / "gt_product_elasticity.parquet").is_file()
    assert not (out / "raw" / "gt_product_elasticity.parquet").exists()
    assert (out / "provenance.json").is_file()


def test_ground_truth_never_reaches_the_tables(dev):
    _, result, _, _ = dev
    assert not set(result.tables) & set(result.ground_truth)
    label_cols = {
        "true_elasticity",
        "base_elasticity",
        "segment_factor",
        "elasticity_factor",
        "planning_bias",
        "true_demand_trend",
        "budget_growth_target",
        "severity",
        "kind",
        "event_id",
        "correct_account_id",
        "posted_account_id",
    }
    table_cols = [c for df in result.tables.values() for c in df.columns]
    assert_no_label_leakage(table_cols, label_cols)
    assert not any(c.startswith("gt_") for c in table_cols)


def test_published_window_excludes_the_warm_up_year(dev):
    t = dev[1].tables
    for name in ("sales_transaction", "cost_transaction", "gl_journal_line", "budget_sales"):
        assert t[name]["period_key"].min() == 202301
        assert t[name]["period_key"].max() == 202512


def test_same_seed_gives_identical_content_and_other_seed_differs(tmp_path):
    _, a, _, _ = bd.build("dev", out=tmp_path / "a")
    _, b, _, _ = bd.build("dev", out=tmp_path / "b")
    _, c, _, _ = bd.build("dev", out=tmp_path / "c", seed=7)
    for name in a.tables:
        pd.testing.assert_frame_equal(a.tables[name], b.tables[name])
    for name in a.ground_truth:
        pd.testing.assert_frame_equal(a.ground_truth[name], b.ground_truth[name])
    assert a.provenance.content_hash() == b.provenance.content_hash()
    assert not a.tables["sales_transaction"].equals(c.tables["sales_transaction"])


def test_checks_catch_corrupted_data(dev):
    cfg, result, _, _ = dev
    t = {k: v.copy() for k, v in result.tables.items()}
    s = t["sales_transaction"]
    s.loc[s.index[3], "net_amount"] += 1.0
    s.loc[s.index[5], "list_price"] += 0.5
    gl = t["gl_journal_line"]
    gl.loc[gl.index[gl["source"] == "cost"][0], "amount"] -= 10.0
    c = t["cost_transaction"]
    acc = c.index[c["document_type"] == "accrual"]
    rev = c.index[c["document_type"] == "accrual_reversal"]
    c.loc[rev[0], "amount_abs"] += 1.0
    c.loc[c.index[c["cost_center_id"] == 12][0], "account_id"] = 5200  # overhead in sales
    b = t["budget_sales"]
    b.loc[b.index[0], "materials"] -= 1.0
    f = t["forecast_sales"]
    f.loc[f.index[f["plan_version"] == "9+3"][0], "period_key"] = 202301
    failed = {x.name for x in contracts.validate_performance_dataset(t, cfg).failures}
    assert len(acc) > 0
    for name in (
        "sales_net",
        "sales_gross",
        "sales_list_price",
        "ledger_cost_postings",
        "statement_reconciles",
        "accrual_reversal_matches",
        "cost_account_allowed",
        "plan_amounts_match_drivers",
        "plan_months_in_version",
    ):
        assert name in failed, name


def test_pnl_identities_hold_on_demo(demo):
    t = demo[1].tables
    gl = t["gl_journal_line"].merge(t["dim_account"], on="account_id")
    c = gl.assign(c=np.rint(gl["amount"] * 100).astype("int64"))
    by = c.groupby(["period_key", "pnl_line"])["c"].sum().unstack()
    nr = by["gross_revenue"] + by["deductions"]
    ebitda = c[c["is_above_ebitda"]].groupby("period_key")["c"].sum()
    cm = (
        nr
        + c[(c["behavior"] == "variable") & ~c["account_id"].isin([4000, 4100])]
        .groupby("period_key")["c"]
        .sum()
    )
    fixed = c[(c["behavior"] == "fixed") & c["is_above_ebitda"]].groupby("period_key")["c"].sum()
    assert (ebitda == cm + fixed).all()  # EBITDA = contribution margin + fixed costs
    assert (ebitda == nr + by["cogs"] + by["selling_expense"] + by["operating_expense"]).all()
    units = c.groupby(["period_key", "business_unit_id"])["c"].sum().groupby(level=0).sum()
    assert (units == c.groupby("period_key")["c"].sum()).all()  # units add up to the company


def _cell(t):
    s = t["sales_transaction"]
    return s.groupby(["product_id", "segment_id", "period_key"]).agg(
        q=("quantity", "sum"), net=("net_amount", "sum")
    )


def test_higher_price_lowers_volume(demo):
    # year-on-year change of volume against change of net price, same product, segment and month
    q = _cell(demo[1].tables).reset_index()
    q["price"] = q["net"] / q["q"]
    q["year"], q["m"] = q["period_key"] // 100, q["period_key"] % 100
    a = q.merge(q.assign(year=q["year"] + 1), on=["product_id", "segment_id", "year", "m"])
    dlq = np.log(a["q_x"] / a["q_y"])
    dlp = np.log(a["price_x"] / a["price_y"])
    slope = np.polyfit(dlp, dlq, 1)[0]
    assert slope < -0.5  # true elasticities are -0.4 to -2.8; line noise attenuates the slope


def test_injected_events_are_visible_in_the_data(demo):
    t, gt = demo[1].tables, demo[1].ground_truth
    ev = gt["gt_injected_event"]
    s, idx, c = t["sales_transaction"], t["input_cost_index"], t["cost_transaction"]
    assert ev["kind"].value_counts().to_dict() == {
        "misclassified_posting": 4,
        "one_off_expense": 3,
        "input_cost_shock": 2,
        "price_war": 2,
        "volume_loss": 2,
    }
    q = s.groupby(["business_unit_id", "segment_id", "period_key"])["quantity"].sum()
    sales_ev = ev[ev["kind"].isin(["volume_loss", "price_war"])]
    for e in ev.itertuples():

        def inside(x, e=e):
            return (x >= e.start_period) & (x <= e.end_period)

        if e.kind == "input_cost_shock":
            i = idx[idx["business_unit_id"] == e.business_unit_id]
            rise = (
                i.loc[inside(i["period_key"]), "material_index"].mean()
                / i.loc[~inside(i["period_key"]), "material_index"].mean()
                - 1
            )
            assert rise > e.severity / 2
        elif e.kind == "price_war":
            x = s[(s["business_unit_id"] == e.business_unit_id) & (s["segment_id"] == e.segment_id)]
            rate = x.groupby(inside(x["period_key"]))[["discount_amount", "gross_amount"]].sum()
            gap = rate["discount_amount"] / rate["gross_amount"]
            assert gap[True] - gap[False] > e.severity / 2
        elif e.kind == "volume_loss":
            months = sorted(p for p in s["period_key"].unique() if inside(p))
            adj = [p + 100 for p in months]
            if max(adj) > 202512:
                adj = [p - 100 for p in months]
            hit = set(
                sales_ev.loc[sales_ev["business_unit_id"] == e.business_unit_id, "segment_id"]
            )
            refs = [g for g in (1, 2, 3, 4) if g not in hit]

            def ratio(g, e=e, months=months, adj=adj):
                num = sum(q.get((e.business_unit_id, g, p), 0) for p in months)
                return num / sum(q.get((e.business_unit_id, g, p), 0) for p in adj)

            drop = ratio(e.segment_id) / np.mean([ratio(g) for g in refs]) - 1
            assert drop < -e.severity / 2
        elif e.kind == "one_off_expense":
            m = c[(c["cost_center_id"] == e.cost_center_id) & (c["period_key"] == e.start_period)]
            run = c[
                (c["cost_center_id"] == e.cost_center_id) & ~(c["period_key"] == e.start_period)
            ]
            monthly = run["amount_abs"].sum() / run["period_key"].nunique()
            assert m.loc[m["account_id"] == 6700, "amount_abs"].sum() > 0.4 * monthly
    mis = gt["gt_misclassified_document"].merge(c, on="document_id")
    assert len(mis) >= 4 * 5
    assert (mis["account_id"] == mis["posted_account_id"]).all()
    assert (mis["posted_account_id"] != mis["correct_account_id"]).all()
    # the vendor keeps its true account in its code, which makes the error detectable
    assert (mis["vendor_code"].str[-3:].astype(int) == mis["correct_account_id"] % 1000).all()


def test_cost_shock_lowers_contribution_margin(demo):
    t, ev = demo[1].tables, demo[1].ground_truth["gt_injected_event"]
    s = t["sales_transaction"]
    var = s[["material_cost", "labor_cost", "freight_cost", "commission_cost"]].sum(axis=1)
    s = s.assign(cm=s["net_amount"] - var)
    for e in ev[ev["kind"] == "input_cost_shock"].itertuples():
        x = s[s["business_unit_id"] == e.business_unit_id]
        inside = x["period_key"].between(e.start_period, e.end_period)
        ratio = x.groupby(inside)[["cm", "net_amount"]].sum()
        cm = ratio["cm"] / ratio["net_amount"]
        assert cm[True] < cm[False] - 0.03


def test_company_reforecast_reacts_to_a_volume_loss(demo):
    t, ev = demo[1].tables, demo[1].ground_truth["gt_injected_event"]
    prod = t["dim_product"][["product_id", "business_unit_id"]]
    f = t["forecast_sales"].merge(prod, on="product_id")
    b = t["budget_sales"].merge(prod, on="product_id")
    for e in ev[ev["kind"] == "volume_loss"].itertuples():
        year, cut = e.start_period // 100, e.start_period % 100
        v = {3: "3+9", 6: "6+6", 9: "9+3"}
        later = [v[c] for c in (3, 6, 9) if c >= cut]
        assert later
        ff = f[
            (f["plan_version"] == later[-1])
            & (f["fiscal_year"] == year)
            & (f["business_unit_id"] == e.business_unit_id)
            & (f["segment_id"] == e.segment_id)
        ]
        bb = b[
            b["period_key"].isin(ff["period_key"])
            & (b["business_unit_id"] == e.business_unit_id)
            & (b["segment_id"] == e.segment_id)
        ]
        assert ff["quantity"].sum() < (1 - e.severity / 3) * bb["quantity"].sum()


def test_actual_budget_and_forecast_stay_apart(demo):
    t = demo[1].tables
    assert set(t["gl_journal_line"]["source"]) == {"sales", "cost"}
    assert set(t["budget_sales"]["plan_version"]) == {"budget"}
    assert set(t["forecast_sales"]["plan_version"]) == {"3+9", "6+6", "9+3"}
    # every month of the window has a budget; January to March have no company forecast
    assert t["budget_sales"]["period_key"].nunique() == 36
    assert not (t["forecast_sales"]["period_key"] % 100 <= 3).any()


def test_demo_aggregates_are_pinned(demo):
    t = demo[1].tables
    s, c = t["sales_transaction"], t["cost_transaction"]
    assert {k: len(t[k]) for k in ("sales_transaction", "cost_transaction", "gl_journal_line")} == {
        "sales_transaction": PIN_DEMO["sales_rows"],
        "cost_transaction": PIN_DEMO["cost_rows"],
        "gl_journal_line": PIN_DEMO["gl_rows"],
    }
    assert int(s["quantity"].sum()) == PIN_DEMO["units"]
    # counts are exact; money sums to 1e-6 relative: CI's Python 3.11 job installs numpy 2.4
    # (requirements.txt ranges) and its float rounding moved the demo net revenue by 98 CU in
    # 263 M against the 3.12 lockfile build (numpy 2.5), with identical rows and units
    assert s["net_amount"].sum() == pytest.approx(PIN_DEMO["net_revenue"], rel=1e-6)
    assert c["amount_abs"].sum() == pytest.approx(PIN_DEMO["cost_abs"], rel=1e-6)


PIN_DEMO = {
    "sales_rows": 100069,
    "cost_rows": 50211,
    "gl_rows": 68523,
    "units": 6252567,
    "net_revenue": 263447337.21,
    "cost_abs": 82424496.47,
}
