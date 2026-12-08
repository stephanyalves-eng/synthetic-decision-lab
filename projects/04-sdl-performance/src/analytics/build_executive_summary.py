"""Write reports/executive/executive_summary.md from the pipeline outputs.

Usage (repository root, venv active; the demo dataset must exist):
    python projects/04-sdl-performance/src/analytics/build_executive_summary.py --env demo

Every number in the summary is computed here: KPIs from the reference files the build writes
(`reports/quality/kpi_yearly*`), the EBITDA attribution and its drivers from the curated tables,
model results from the evaluation files (`reports/evaluation/`), scenario results from the scenario
CSVs. The A3 report, the case study, the post draft and the README quote these figures, and a test
checks that the quoted figures still match. Synthetic data, analytical estimates and simulated
scenarios only.
"""

# ruff: noqa: E501  (long report strings)
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ROOT = PROJECT.parents[1]

NOTICE = (
    "*Synthetic data for portfolio demonstration. The company is simulated, not a real business; "
    "money is in currency units (CU). Elasticities, the driver forecast and the variance "
    "attribution are analytical estimates (`data_origin = analytical_estimate`); FY2026 results "
    "are simulations (`data_origin = scenario`). None of them is an observed fact or a validated "
    "estimate.*"
)
COMPONENTS = [
    ("volume", "Volume"),
    ("mix", "Mix"),
    ("price", "Price"),
    ("variable_cost", "Variable cost per unit"),
    ("new_lost", "New and lost products"),
    ("fixed_cost", "Fixed costs"),
]
DRIVER_NAMES = dict(COMPONENTS) | {"none": "None adverse"}
SCENARIOS = ["S1", "S2", "S3", "S4", "S5"]
SEGMENTS = {1: "Key Accounts", 2: "Distributors", 3: "Retail", 4: "Online"}


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _m(x: float, d: int = 2, sign: bool = False) -> str:
    """Millions of CU."""
    return f"{x / 1e6:{'+' if sign else ''}.{d}f} M"


def _pct(x: float, d: int = 1, sign: bool = False) -> str:
    return f"{100 * x:{'+' if sign else ''}.{d}f}%"


def compute(env: str = "demo") -> dict:
    """All figures used in the summary and in the documents that quote it."""
    q, e = PROJECT / "reports" / "quality", PROJECT / "reports" / "evaluation"
    cur = PROJECT / "data" / "curated"
    years = pd.read_csv(q / f"kpi_yearly_{env}.csv").set_index("fiscal_year")
    units = pd.read_csv(q / f"kpi_yearly_by_unit_{env}.csv")
    bu = pd.read_parquet(PROJECT / "data" / "raw" / "dim_business_unit.parquet")
    names = bu.set_index("business_unit_id")["business_unit_name"].to_dict()
    units["unit"] = units["business_unit_id"].map(names)

    att = pd.read_parquet(cur / "variance_attribution.parquet")
    company = att[(att["period_type"] == "year") & att["business_unit_id"].isna()]
    total = company[[c for c, _ in COMPONENTS] + ["ebitda_variance"]].sum()
    unit_months = att[(att["period_type"] == "month") & att["business_unit_id"].notna()]
    drivers = unit_months["main_adverse_driver"].value_counts()

    # the hidden planning bias is read only to evaluate, as in the pipeline
    va = _load("sdl_performance_variance_sum", PROJECT / "src/analytics/variance.py")
    bias = va.evaluate_bias(
        att,
        pd.read_parquet(PROJECT / "data" / "ground_truth" / "gt_planning_bias.parquet"),
        pd.read_parquet(cur / "pnl_month.parquet"),
    )

    el = pd.read_csv(e / f"elasticity_eval_{env}.csv")
    fc = pd.read_csv(e / f"forecast_eval_{env}.csv")
    fc = fc[fc["measure"] == "net_revenue"]
    events = pd.read_csv(e / f"event_attribution_eval_{env}.csv")
    delta = pd.read_csv(e / f"scenario_delta_{env}.csv")
    skpi = pd.read_csv(e / f"scenario_kpi_{env}.csv")
    return {
        "years": years,
        "units": units,
        "total": total,
        "drivers": drivers,
        "n_unit_months": len(unit_months),
        "bias": bias,
        "el": el,
        "fc": fc,
        "events": events,
        "delta": delta,
        "baseline": skpi[skpi["scenario_key"] == "A"].set_index("kpi"),
        "replications": int(delta["n"].iloc[0]),
    }


def _wape(fc: pd.DataFrame, grain: str, horizon: str, method: str) -> float:
    r = fc[(fc["grain"] == grain) & (fc["horizon"].astype(str) == horizon)]
    return float(r[r["method"] == method]["wape"].iloc[0])


def _d(delta: pd.DataFrame, key: str, kpi: str) -> pd.Series:
    return delta[(delta["scenario_key"] == key) & (delta["kpi"] == kpi)].iloc[0]


def render(env: str = "demo") -> str:
    d = compute(env)
    y, units, total, ev = d["years"], d["units"], d["total"], d["events"]
    first, last = int(y.index.min()), int(y.index.max())
    fy = [int(i) for i in y.index]

    def row(label: str, col: str, fmt) -> str:
        return f"| {label} | " + " | ".join(fmt(y.loc[i, col]) for i in fy) + " |"

    # the narrative below states these; fail rather than print a sentence the data contradicts
    assert y["net_revenue"].is_monotonic_increasing and (y["ebitda_vs_budget"] < 0).all()
    fixed_growth = y.loc[last, "fixed_costs"] / y.loc[first, "fixed_costs"] - 1
    cm_growth = y.loc[last, "contribution_margin"] / y.loc[first, "contribution_margin"] - 1
    assert fixed_growth > cm_growth
    out = [
        f"# SDL Performance executive summary (demo data, FY{first} to FY{last})",
        "",
        NOTICE,
        "",
        "Generated by `src/analytics/build_executive_summary.py` from the pipeline outputs; "
        "do not edit by hand.",
        "",
        "## Company, by fiscal year",
        "",
        "| KPI | " + " | ".join(f"FY{i}" for i in fy) + " |",
        "|---|" + "---|" * len(fy),
        row("Net revenue (CU)", "net_revenue", _m),
        row("Contribution margin ratio", "contribution_margin_ratio", _pct),
        row("EBITDA (CU)", "ebitda", _m),
        row("EBITDA margin", "ebitda_margin", _pct),
        row("Net revenue vs budget", "net_revenue_vs_budget_pct", lambda v: _pct(v, sign=True)),
        row("EBITDA vs budget (CU)", "ebitda_vs_budget", lambda v: _m(v, sign=True)),
        row("EBITDA vs budget", "ebitda_vs_budget_pct", lambda v: _pct(v, sign=True)),
        row("Break-even revenue (CU)", "break_even_revenue", _m),
        row("Margin of safety", "margin_of_safety", _pct),
        "",
        f"Net revenue grew every year, but EBITDA fell from {_m(y.loc[first, 'ebitda'])} to "
        f"{_m(y.loc[last, 'ebitda'])} and the EBITDA margin from {_pct(y.loc[first, 'ebitda_margin'])} "
        f"to {_pct(y.loc[last, 'ebitda_margin'])}: fixed costs grew {_pct(fixed_growth)} over the two "
        f"years, contribution margin {_pct(cm_growth)}, so break-even revenue rose from {_m(y.loc[first, 'break_even_revenue'])} to "
        f"{_m(y.loc[last, 'break_even_revenue'])}. EBITDA missed the budget in all three years.",
        "",
        "## Where the budget miss came from (estimate)",
        "",
        f"EBITDA against budget over FY{first} to FY{last}, split into drivers. The split is exact "
        "(the components sum to the variance); it is an accounting decomposition, not a causal test.",
        "",
        "| Component | CU | Share of the variance |",
        "|---|---|---|",
    ]
    tv = total["ebitda_variance"]
    for c, name in COMPONENTS:
        out.append(f"| {name} | {_m(total[c], sign=True)} | {_pct(total[c] / tv)} |")
    out += [
        f"| **EBITDA vs budget** | **{_m(tv, sign=True)}** | 100.0% |",
        "",
        f"Volume explains {_pct(total['volume'] / tv)} of the miss: the company sold fewer units than "
        "it planned, at roughly the prices it planned. Across the 15 unit-years, units with more "
        "optimistic plans (a hidden planning bias in the simulation) show larger adverse volume "
        f"effects: Spearman {d['bias']['spearman']:+.2f} (n = {d['bias']['n']}, indicative only). "
        "The budget, not the market, is the first suspect.",
        "",
        f"Main adverse driver of each unit-month ({d['n_unit_months']} unit-months):",
        "",
        "| Driver | Unit-months |",
        "|---|---|",
    ]
    for k, v in d["drivers"].items():
        out.append(f"| {DRIVER_NAMES[k]} | {v} |")
    found = int(ev["separated"].sum())
    out += [
        "",
        f"Checked against the {len(ev)} events injected into the simulation (input-cost shocks, "
        f"price wars, volume losses, one-off expenses), the attribution shows {found} of "
        f"{len(ev)} in their matching component, separated from the unit's other months.",
        "",
        f"## Business units, FY{last}",
        "",
        "| Unit | Net revenue (CU) | Contribution margin ratio | EBITDA margin | EBITDA vs budget (CU) |",
        "|---|---|---|---|---|",
    ]
    u = units[(units["fiscal_year"] == last) & (units["net_revenue"].abs() > 0)]
    for _, r in u.iterrows():
        out.append(
            f"| {r['unit']} | {_m(r['net_revenue'])} | {_pct(r['contribution_margin_ratio'])} | "
            f"{_pct(r['ebitda_margin'])} | {_m(r['ebitda_vs_budget'], sign=True)} |"
        )
    worst = u.loc[u["ebitda_vs_budget"].idxmin()]
    best_m = u.loc[u["ebitda_margin"].idxmax()]
    low_m = u.loc[u["ebitda_margin"].idxmin()]
    out += [
        "",
        f"{worst['unit']} has the largest miss against budget ({_m(worst['ebitda_vs_budget'], sign=True)}). "
        f"Margins differ widely: {best_m['unit']} earns {_pct(best_m['ebitda_margin'])} "
        f"EBITDA margin, {low_m['unit']} {_pct(low_m['ebitda_margin'])}. Corporate costs are not "
        "allocated to units.",
        "",
        "## Models (analytical estimates, checked against the simulated truth)",
        "",
    ]
    el = d["el"]
    iv, ols = el[el["method"] == "iv"], el[el["method"] == "ols"]
    miss = iv[~iv["truth_in_ci"].astype(bool)]
    fc = d["fc"]
    pm1 = {
        m: _wape(fc, "product_month", "1", m)
        for m in ("driver", "company_budget", "seasonal_naive")
    }
    um3 = {m: _wape(fc, "unit_month", "3", m) for m in ("driver", "company_budget")}
    out += [
        "| Model | Result | Baseline |",
        "|---|---|---|",
        f"| Price elasticity by segment, list price as instrument (FY{first} to FY{first + 1}) | "
        f"mean absolute error {iv['error'].abs().mean():.2f}; truth inside the 95% interval in "
        f"{int(iv['truth_in_ci'].astype(bool).sum())} of {len(iv)} segments | least squares on the "
        f"realized price: {ols['error'].abs().mean():.2f} |",
        f"| Driver forecast of net revenue, product x month, 1 month ahead (FY{last}) | WAPE "
        f"{_pct(pm1['driver'])} | company budget {_pct(pm1['company_budget'])}; seasonal naive "
        f"{_pct(pm1['seasonal_naive'])} |",
        f"| Same, business unit x month, 3 months ahead | WAPE {_pct(um3['driver'])} | company "
        f"budget {_pct(um3['company_budget'])} |",
        "",
        f"- Least squares on realized prices understates price sensitivity in "
        f"{int((ols['error'] > 0).sum())} of {len(ols)} segments; the instrument removes most of "
        "that error. "
        + "; ".join(
            f"{SEGMENTS[int(r['segment_id'])]} is the miss ({r['elasticity']:.2f} against "
            f"{r['true_elasticity']:.2f})"
            for _, r in miss.iterrows()
        )
        + ".",
        "- The driver forecast beats the budget and the naive forecast at product level, but at "
        "business unit level three months ahead the budget is better. Use the driver forecast for "
        "product decisions, not to replace the unit budget.",
        "",
        "## FY2026 options (simulated)",
        "",
        f"Paired difference from baseline A over {d['replications']} replications, mean and 95% "
        f"interval of the mean. Baseline A: net revenue {_m(d['baseline'].loc['net_revenue', 'mean'])}, "
        f"EBITDA {_m(d['baseline'].loc['ebitda', 'mean'])}, EBITDA margin "
        f"{_pct(d['baseline'].loc['ebitda_margin', 'mean'])}.",
        "",
        "| Scenario | Net revenue (CU) | EBITDA (CU) | EBITDA margin |",
        "|---|---|---|---|",
    ]
    dl = d["delta"]
    for k in SCENARIOS:
        nr, eb, em = _d(dl, k, "net_revenue"), _d(dl, k, "ebitda"), _d(dl, k, "ebitda_margin")
        out.append(
            f"| {k} {nr['scenario_name']} | {_m(nr['mean_delta'], sign=True)} | "
            f"{_m(eb['mean_delta'], sign=True)} ({_m(eb['ci_low'], sign=True)} to "
            f"{_m(eb['ci_high'], sign=True)}) | {100 * em['mean_delta']:+.2f} pp |"
        )
    s1, s3, s5 = (_d(dl, k, "ebitda") for k in ("S1", "S3", "S5"))
    s3u = _d(dl, "S3", "units")
    out += [
        "",
        f"- A 10% rise in input costs (S1) takes {_m(-s1['mean_delta'])} off EBITDA. Raising prices "
        f"3% in response (S5) recovers {_m(s5['mean_delta'] - s1['mean_delta'])} of it; the loss "
        f"is then {_m(-s5['mean_delta'])}.",
        f"- A 3% price increase alone (S3) adds {_m(s3['mean_delta'], sign=True)} of EBITDA while "
        f"selling {abs(s3u['mean_delta']) / 1e3:.0f} k fewer units, using the estimated elasticities.",
        "- The intervals are narrow because the scenarios share their random draws; they do not "
        "cover the uncertainty in the elasticities or a competitor's reaction.",
        "",
        "## Recommendations",
        "",
        "1. Review how volume is budgeted before cutting costs: volume is most of the miss, and the "
        "units with the most optimistic plans missed most.",
        f"2. Watch fixed costs against contribution margin: break-even revenue rose to "
        f"{_m(y.loc[last, 'break_even_revenue'])} and the margin of safety fell to "
        f"{_pct(y.loc[last, 'margin_of_safety'])}.",
        "3. If input costs rise, test a price response by segment rather than across the board; "
        "the elasticity estimates differ by segment and one of them is off.",
        "4. Keep the unit budget for unit targets and use the driver forecast for product-level "
        "reforecasts.",
        "",
        "## What this does not show",
        "",
        "Synthetic data, not a real company. Estimates were checked against truth from the same "
        "generator, so agreement shows the methods recover the planted structure. The variance "
        "attribution is an accounting split. Scenario sizes are assumptions; there is no capacity "
        "limit or competitor reaction. Fixed costs are not allocated to segments or products. See "
        "`docs/model_card.md`.",
        "",
    ]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="demo")
    args = ap.parse_args()
    target = PROJECT / "reports" / "executive" / "executive_summary.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(args.env), encoding="utf-8", newline="\n")
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
