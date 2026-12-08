"""SDL Performance configuration: window, structure, chart of accounts and mode scaling agree."""

from pathlib import Path

import pandas as pd
import pytest

from sdl.synthetic_core import load_config

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "04-sdl-performance"


def _cfg(env: str):
    return load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
    )


@pytest.fixture(scope="module")
def raw():
    return _cfg("demo").raw


def test_window_is_three_whole_calendar_fiscal_years_and_seed_is_project_seed(raw):
    gen = raw["generation"]
    assert gen["seed"] == 20260104
    start, end = pd.Timestamp(gen["start_date"]), pd.Timestamp(gen["end_date"])
    assert (start.month, start.day) == (1, 1) and (end.month, end.day) == (12, 31)
    assert end.year - start.year + 1 == 3
    assert gen["pre_window_months"] == 12


def test_operating_units_match_count_and_shares_sum_to_one(raw):
    bus = raw["business_units"]
    assert len(bus) == raw["entities_demo"]["business_units"] == 5
    assert [b["business_unit_id"] for b in bus] == [1, 2, 3, 4, 5]
    assert sum(b["product_share"] for b in bus) == pytest.approx(1.0)
    assert all(1 <= b["seasonality_peak_month"] <= 12 for b in bus)
    assert raw["corporate_unit"]["business_unit_id"] not in {b["business_unit_id"] for b in bus}


def test_segments_match_count_and_shares_sum_to_one(raw):
    segs = raw["customer_segments"]
    assert len(segs) == raw["entities_demo"]["customer_segments"] == 4
    assert sum(s["volume_share"] for s in segs) == pytest.approx(1.0)
    assert all(0 <= s["discount_mean"] < 0.5 and s["elasticity_factor"] > 0 for s in segs)


def test_cost_center_count_is_three_per_unit_plus_corporate(raw):
    cc = raw["cost_centers"]
    n = len(cc["per_business_unit"]) * len(raw["business_units"]) + len(cc["corporate"])
    assert n == raw["entities_demo"]["cost_centers"] == 19


def test_chart_of_accounts_is_consistent_with_the_sign_convention(raw):
    accounts = raw["accounts"]
    assert len(accounts) == raw["entities_demo"]["accounts"] == 16
    ids = [a["account_id"] for a in accounts]
    assert ids == sorted(ids) and len(set(ids)) == len(ids)
    lines = set(raw["pnl_lines"])
    for a in accounts:
        assert a["pnl_line"] in lines
        assert a["behavior"] in {"variable", "fixed"}
        # Revenue is the only positive account; everything else reduces profit.
        assert a["natural_sign"] == (1 if a["pnl_line"] == "gross_revenue" else -1)
        # Revenue accounts are 4xxx, cost of goods 5xxx, expenses 6xxx, D&A 7xxx.
        first = str(a["account_id"])[0]
        expected = {
            "gross_revenue": "4",
            "deductions": "4",
            "cogs": "5",
            "selling_expense": "6",
            "operating_expense": "6",
            "depreciation_amortization": "7",
        }[a["pnl_line"]]
        assert first == expected
        # Only D&A sits below the EBITDA line.
        assert a["ebitda"] is (a["pnl_line"] != "depreciation_amortization")


def test_every_pnl_line_has_an_account_and_both_behaviors_exist(raw):
    used = {a["pnl_line"] for a in raw["accounts"]}
    assert used == set(raw["pnl_lines"])
    cogs = {a["behavior"] for a in raw["accounts"] if a["pnl_line"] == "cogs"}
    # Gross profit and contribution margin differ only if COGS holds a fixed part.
    assert cogs == {"variable", "fixed"}


def test_company_forecast_versions_are_quarterly_reforecasts(raw):
    versions = raw["company_forecast"]["versions"]
    assert [v["cutoff_month"] for v in versions] == [3, 6, 9]
    assert [v["version"] for v in versions] == ["3+9", "6+6", "9+3"]


def test_forecast_split_is_chronological(raw):
    fc = raw["forecast"]
    start = pd.Timestamp(raw["generation"]["start_date"]).year
    end = pd.Timestamp(raw["generation"]["end_date"]).year
    assert fc["train_years"] == list(range(start, fc["test_year"]))
    assert fc["test_year"] == end
    assert 1 <= fc["horizon_months"] <= 12


def test_anomaly_ranges_and_planning_bias_are_sane(raw):
    for spec in raw["performance_anomalies"].values():
        assert spec["count"] > 0
        for value in spec.values():
            if isinstance(value, list):
                lo, hi = value
                assert 0 < lo <= hi
    bias = raw["planning_bias"]
    assert -0.2 < bias["min"] < bias["max"] < 0.3


def test_lifecycle_and_kpi_parameters_are_sane(raw):
    life = raw["product_lifecycle"]
    assert 0 < life["launch_share"] < 0.2 and 0 < life["discontinue_share"] < 0.2
    k = raw["kpi"]
    assert k["variance_pct_min_base"] > 0
    assert 0 < k["dol_arc_min_revenue_change"] < 0.1
    assert k["pvm_mix_level"] == "product"
    assert k["break_even_basis"] == "ebitda"


def test_scenarios_have_a_baseline_and_paired_replications(raw):
    runs = raw["scenario_runs"]
    assert runs["baseline"] in raw["scenarios"]
    assert runs["replications"] >= 30
    assert runs["horizon_year"] == pd.Timestamp(raw["generation"]["end_date"]).year + 1


@pytest.mark.parametrize(
    ("env", "products", "sales", "costs"),
    [("dev", 10, 1000, 500), ("demo", 80, 100000, 50000), ("stress", 800, 1000000, 500000)],
)
def test_volume_scales_by_mode_but_structure_does_not(env, products, sales, costs):
    cfg = _cfg(env)
    raw = cfg.raw
    demo = raw["entities_demo"]
    min_products = raw["min_products_per_bu"] * len(raw["business_units"])
    assert cfg.count(demo["products"], minimum=min_products) == products
    assert cfg.count(demo["sales_transactions"]) == sales
    assert cfg.count(demo["cost_transactions"]) == costs
    assert len(raw["business_units"]) == 5
    assert len(raw["customer_segments"]) == 4
    assert len(raw["accounts"]) == 16


def test_demo_transactions_reach_the_spec_minimum_of_150000_records(raw):
    demo = raw["entities_demo"]
    assert demo["sales_transactions"] + demo["cost_transactions"] >= 150_000
