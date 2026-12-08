"""SDL Performance curated layer and KPIs against an independent pandas rebuild from the raw tables."""

import importlib.util
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "04-sdl-performance"
_spec = importlib.util.spec_from_file_location(
    "sdl_performance_build_c", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
kp = bd._load_path("sdl_performance_kpis_c", PROJECT / "src" / "analytics" / "kpis.py")
pvm = bd._load_path("sdl_performance_pvm_c", PROJECT / "src" / "analytics" / "pvm.py")

ITEMS = {"gross_revenue": 4000, "discounts": 4100, "materials": 5000, "labor": 5100}
ITEMS |= {"freight": 6000, "commissions": 6050}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("perf_cur")
    cfg, result, report, curated = bd.build("dev", out=out)
    return cfg, result.tables, report, curated, out


def _cents(s: pd.Series) -> pd.Series:
    return (s.fillna(0.0) * 100).round().astype("int64")


def _gap(a: pd.Series, b: pd.Series) -> int:
    """Largest difference in cents, a key missing on one side counting as zero."""
    j = pd.concat([_cents(a).rename("a"), _cents(b).rename("b")], axis=1).fillna(0)
    return int((j["a"] - j["b"]).abs().max())


def test_curated_checks_pass(built):
    _, _, report, _, _ = built
    names = {r.name for r in report.results}
    assert {"curated_reconciles", "curated_tables_agree", "pvm_reconciles"} <= names
    assert {"forecast_reference_months"} <= names
    assert report.passed, [f.message for f in report.failures]


def test_curated_checks_catch_a_broken_curated_layer(built):
    cfg, t, _, curated, _ = built
    contracts = bd._load("contracts")
    broken = dict(curated)
    pnl = curated["pnl_month"].copy()
    pnl.loc[pnl.index[0], "actual"] += 0.01
    broken["pnl_month"] = pnl
    failed = [r for r in contracts.curated_checks(t, broken, cfg) if not r.passed]
    assert any(r.name == "curated_reconciles" for r in failed)


def test_actuals_and_budget_by_account_match_an_independent_rebuild(built):
    _, t, _, cur, _ = built
    pnl = cur["pnl_month"]
    gl = t["gl_journal_line"]
    k = ["period_key", "account_id"]
    assert _gap(gl.groupby(k)["amount"].sum(), pnl.groupby(k)["actual"].sum()) == 0
    bs = t["budget_sales"]
    long = bs.melt(["period_key"], list(ITEMS), "item", "amount")
    long["account_id"] = long["item"].map(ITEMS)
    plan = pd.concat([long[[*k, "amount"]], t["budget_fixed_cost"][[*k, "amount"]]])
    # pnl_month rounds each month x cost center x account to the cent: at most a few cents apart
    assert _gap(plan.groupby(k)["amount"].sum(), pnl.groupby(k)["budget"].sum()) <= 10


def test_forecast_uses_the_latest_version_before_each_month(built):
    _, t, _, cur, _ = built
    pnl = cur["pnl_month"]
    ref = pnl.drop_duplicates("period_key").set_index("period_key")["forecast_version"]
    for period, version in ref.items():
        m = period % 100
        expected = None if m <= 3 else "3+9" if m <= 6 else "6+6" if m <= 9 else "9+3"
        assert (None if pd.isna(version) else version) == expected, period
    fs = t["forecast_sales"]
    may = fs[(fs["period_key"] == 202405) & (fs["plan_version"] == "3+9")]
    nr = (may["gross_revenue"] + may["discounts"]).sum()
    got = pnl[(pnl["period_key"] == 202405) & pnl["account_id"].isin([4000, 4100])][
        "forecast"
    ].sum()
    assert got == pytest.approx(nr, abs=0.05)


def test_yearly_kpis_match_an_independent_rebuild(built):
    _, t, _, cur, _ = built
    gl = t["gl_journal_line"].merge(t["dim_account"], on="account_id")
    gl["year"] = gl["period_key"] // 100
    st = t["sales_transaction"]
    yearly = kp.compute_yearly(cur)
    for year, row in yearly.iterrows():
        g = gl[gl["year"] == year]
        nr = st.loc[st["period_key"] // 100 == year, "net_amount"].sum()
        ebitda = g.loc[g["is_above_ebitda"], "amount"].sum()
        variable = g.loc[g["behavior"] == "variable", "amount"].sum()  # includes revenue
        assert row["net_revenue"] == pytest.approx(nr, abs=0.01)
        assert row["ebitda"] == pytest.approx(ebitda, abs=0.01)
        assert row["ebit"] == pytest.approx(g["amount"].sum(), abs=0.01)
        assert row["contribution_margin"] == pytest.approx(variable, abs=0.01)
        assert row["ebitda_margin"] == pytest.approx(ebitda / nr)
        assert row["fixed_costs"] == pytest.approx(ebitda - variable, abs=0.01)


def test_units_sum_to_the_company(built):
    _, _, _, cur, out = built
    by_unit = kp.compute_by_unit(cur)
    company = kp.compute_yearly(cur)
    for col in ("net_revenue", "ebitda", "contribution_margin", "ebitda_vs_budget"):
        summed = by_unit.groupby("fiscal_year")[col].sum()
        assert summed.to_numpy() == pytest.approx(company[col].to_numpy(), abs=0.05), col


def test_pvm_table_matches_a_rebuild_from_the_invoice_lines(built):
    _, t, _, cur, _ = built
    pv = cur["pvm_component"]
    st = t["sales_transaction"].assign(year=lambda d: d["period_key"] // 100)
    bs = t["budget_sales"]
    year = int(pv["period"][pv["period_type"] == "year"].max())
    sa = st[st["year"] == year]
    a = pd.DataFrame(
        {
            "q": sa.groupby("product_id")["quantity"].sum().astype(float),
            "r": sa.groupby("product_id")["net_amount"].sum(),
            "v": -sa.groupby("product_id")[
                ["material_cost", "labor_cost", "freight_cost", "commission_cost"]
            ]
            .sum()
            .sum(axis=1),
        }
    )
    b_ = bs[bs["fiscal_year"] == year]
    b = pd.DataFrame(
        {
            "q": b_.groupby("product_id")["quantity"].sum().astype(float),
            "r": (b_["gross_revenue"] + b_["discounts"]).groupby(b_["product_id"]).sum(),
            "v": b_[["materials", "labor", "freight", "commissions"]]
            .sum(axis=1)
            .groupby(b_["product_id"])
            .sum(),
        }
    )
    d = pvm.decompose(a, b)
    row = pv[
        (pv["comparison"] == "actual_vs_budget")
        & (pv["period_type"] == "year")
        & (pv["period"] == year)
        & pv["business_unit_id"].isna()
    ].set_index("measure")
    for measure, prefix in (("net_revenue", "rev"), ("contribution_margin", "cm")):
        for c in ("change", *pvm.COMPONENTS):
            assert row.loc[measure, c] == pytest.approx(d[f"{prefix}_{c}"], abs=1.0), (measure, c)
    assert len(pv[pv["comparison"] == "actual_vs_prior_year"]) > 0
    assert (
        not (pv["period_type"].eq("year") & pv["comparison"].eq("actual_vs_prior_year"))
        .groupby(pv["period"])
        .sum()
        .get(2023, 0)
    )


def test_kpi_reference_files_are_written(built):
    _, _, _, cur, out = built
    q = out / "quality"
    monthly = pd.read_csv(q / "kpi_monthly_dev.csv")
    assert len(monthly) == cur["pnl_month"]["period_key"].nunique()
    assert set(kp.REGISTRY_KEYS) <= set(monthly.columns)
    jan = monthly[monthly["period_key"] % 100 == 1]
    assert jan["net_revenue_vs_forecast"].isna().all()
    assert not math.isnan(monthly["net_revenue"].sum())
