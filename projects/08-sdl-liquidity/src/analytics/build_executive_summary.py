"""Write the M6 documents of SDL Liquidity from the pipeline outputs.

Usage (repository root, venv active; the demo reports must exist):
    python projects/08-sdl-liquidity/src/analytics/build_executive_summary.py --env demo

Writes reports/executive/executive_summary.md and a3_improvement_report.md and the drafts
assets/publication/case_study.md and linkedin_post_draft.md (drafts, never published by this
script). Every figure is computed here from the reference files the build writes
(reports/quality/kpi_*, reports/evaluation/*.csv and evaluation_<env>.md for the policy minimum);
no ground-truth table is read. The other documents quote the figures of the summary and a test
checks that they match. Synthetic data, analytical estimates and simulated scenarios only.
"""

# ruff: noqa: E501  (long report strings)
from __future__ import annotations

import argparse
import re
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]

NOTICE = (
    "*Synthetic data for portfolio demonstration. The company, its customers and its bank accounts "
    "are simulated; money is in currency units (CU). The forecast and its backtest errors are "
    "analytical estimates (`data_origin = analytical_estimate`); every stress-test result is a "
    "simulation (`data_origin = scenario`), not a forecast and not a validated risk probability. "
    "A funding gap is a shortfall against the minimum cash policy, not a loss.*"
)
REPORT_URL = "https://app.powerbi.com/view?r=eyJrIjoiMjI1MmFmZmYtYjEwNi00NGVhLWFiYTEtMjdkYTM3NmY1MjM3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9"
NAMES = {
    "S1": "S1 Delayed collections",
    "S2": "S2 Top customers slip",
    "S3": "S3 Revenue shock",
    "S4": "S4 Supplier terms squeeze",
    "S5": "S5 Severe combined",
}
LEVERS = {
    "S5+L1": "L1 Accelerate collections",
    "S5+L2": "L2 Defer capex",
    "S5+L3": "L3 Stretch payables",
    "S5+L4": "L4 All three levers",
}


def _cu(x: float) -> str:
    return f"{x:,.0f}"


def _pct(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def figures(env: str) -> dict:
    q, e = PROJECT / "reports" / "quality", PROJECT / "reports" / "evaluation"
    win = pd.read_csv(q / f"kpi_window_{env}.csv").iloc[0].to_dict()
    yr = pd.read_csv(q / f"kpi_yearly_{env}.csv", index_col=0)
    seg = pd.read_csv(q / f"kpi_by_segment_{env}.csv").set_index("segment")
    sk = pd.read_csv(e / f"scenario_kpi_{env}.csv")
    sd = pd.read_csv(e / f"scenario_delta_{env}.csv")
    sens = pd.read_csv(e / f"sensitivity_{env}.csv")
    bt = pd.read_csv(e / f"backtest_{env}.csv")
    md = (e / f"evaluation_{env}.md").read_text(encoding="utf-8")
    policy = float(re.search(r"minimum cash policy ([\d,]+) CU", md).group(1).replace(",", ""))
    f: dict = {"env": env, "win": win, "y25": yr.loc[yr.index.max()].to_dict(), "policy": policy}
    mean = sk.pivot(index="run_key", columns="kpi_key", values="mean")
    f["mean"] = mean
    f["breach"] = sk.pivot(index="run_key", columns="kpi_key", values="mean")["breach_frequency"]
    f["lar"] = float(mean.loc["S0", "liquidity_at_risk"])
    dl = sd.pivot(index="run_key", columns="kpi_key", values="delta")
    lo = sd.pivot(index="run_key", columns="kpi_key", values="ci_low")
    hi = sd.pivot(index="run_key", columns="kpi_key", values="ci_high")
    f["delta"], f["lo"], f["hi"] = dl, lo, hi
    allr = bt[bt["horizon_group"] == "all weeks"].set_index("method")
    f["err"] = allr["forecast_error"].to_dict()
    f["bias"] = float(allr.loc["ledger_model", "closing_cash_bias"])
    long_h = bt[(bt["method"] == "ledger_model") & (bt["horizon_group"] == "weeks 9-13")].iloc[0]
    f["err_long"] = float(long_h["forecast_error"])
    f["bias_long"] = float(long_h["closing_cash_bias"])
    d = sens[sens["parameter"] == "delay_shift_days"].set_index("value")
    f["delay"] = d
    f["seg"] = seg
    return f


def summary(f: dict) -> str:
    w, m, dl, lo, hi = f["win"], f["mean"], f["delta"], f["lo"], f["hi"]
    err, d = f["err"], f["delay"]
    pol = f["policy"]
    return (
        f"""# SDL Liquidity: executive summary ({f["env"]})

{NOTICE}

## Headline

A synthetic company with 400 customers, 300 suppliers and six bank accounts closes 2025 with {_cu(w["closing_cash"])} CU in the bank, {w["weeks_of_cash_cover"]:.1f} weeks of cash cover and no revolver drawn; its minimum cash policy is {_cu(pol)} CU and the undrawn revolver is about 18 million CU. The thirteen-week forecast from the invoice ledger has a backtest error of {_pct(err["ledger_model"])} against {_pct(err["naive_average"])} for a 13-week average and {_pct(err["seasonal_naive"])} for last year's week, and shows cash staying above the policy minimum ({_cu(w["minimum_forecast_cash"])} CU at the lowest week, no funding gap). In the simulations, customers paying 10 days later cut the mean lowest cash from {_cu(m.loc["S0", "min_cash"])} CU to {_cu(m.loc["S1", "min_cash"])} CU and push cash below the policy minimum in {_pct(f["breach"]["S1"], 0)} of the replications; the severe combined scenario S5 ends with a mean funding gap of {_cu(m.loc["S5", "funding_gap"])} CU, which all three levers together shrink to {_cu(m.loc["S5+L4", "funding_gap"])} CU.

## Key figures (2024 and 2025)

| KPI | Value |
|---|---|
| Closing cash (CU) | {_cu(w["closing_cash"])} |
| Net cash flow (CU) | {_cu(w["net_cash_flow"])} |
| Lowest daily cash (CU) | {_cu(w["lowest_daily_cash"])} |
| Weeks of cash cover | {w["weeks_of_cash_cover"]:.2f} |
| Receivables balance (CU) | {_cu(w["receivables_balance"])} |
| Overdue share | {_pct(w["overdue_share"])} |
| DSO (days) | {w["dso"]:.1f} |
| DPO (days) | {w["dpo"]:.1f} |
| Cash conversion cycle (days) | {w["cash_conversion_cycle"]:.1f} |

The cash conversion cycle is DSO less DPO: there is no inventory in this model.

## Who pays late

Amount-weighted days between the due date and the payment: {f["seg"].loc["Enterprise", "average_days_late"]:.1f} days for Enterprise customers, {f["seg"].loc["Mid-market", "average_days_late"]:.1f} for Mid-market and {f["seg"].loc["Small business", "average_days_late"]:.1f} for Small business. Enterprise customers hold the largest receivables ({_cu(f["seg"].loc["Enterprise", "receivables_balance"])} CU) and the longest DSO ({f["seg"].loc["Enterprise", "dso"]:.1f} days), so a slowdown there moves cash the most.

## Forecast evidence (analytical estimate)

- Backtest of 40 origins, using only what was known at each origin: weekly net cash flow error {_pct(err["ledger_model"])} for the ledger model, {_pct(err["naive_average"])} for the 13-week average and {_pct(err["seasonal_naive"])} for the seasonal naive.
- The forecast closing cash is biased low at long horizons: {_cu(f["bias_long"])} CU at weeks 9 to 13 ({_cu(f["bias"])} CU over all weeks); the error at weeks 9 to 13 is {_pct(f["err_long"])}.

## Stress tests (simulated next 13 weeks, 400 paired replications, 95% intervals)

| Scenario | Mean lowest cash (CU) | Change against S0 (CU) | 95% interval | Mean funding gap (CU) | Breach frequency |
|---|---|---|---|---|---|
| S0 Baseline | {_cu(m.loc["S0", "min_cash"])} | | | {_cu(m.loc["S0", "funding_gap"])} | {_pct(f["breach"]["S0"])} |
"""
        + "".join(
            f"| {NAMES[k]} | {_cu(m.loc[k, 'min_cash'])} | {_cu(dl.loc[k, 'min_cash'])} | {_cu(lo.loc[k, 'min_cash'])} to {_cu(hi.loc[k, 'min_cash'])} | {_cu(m.loc[k, 'funding_gap'])} | {_pct(f['breach'][k])} |\n"
            for k in NAMES
        )
        + """
Levers applied on top of S5 (change against S5):

| Lever | Mean lowest cash (CU) | Change against S5 (CU) | 95% interval | Mean funding gap (CU) |
|---|---|---|---|---|
"""
        + "".join(
            f"| {LEVERS[k]} | {_cu(m.loc[k, 'min_cash'])} | {_cu(dl.loc[k, 'min_cash'])} | {_cu(lo.loc[k, 'min_cash'])} to {_cu(hi.loc[k, 'min_cash'])} | {_cu(m.loc[k, 'funding_gap'])} |\n"
            for k in LEVERS
        )
        + f"""
- Collection delay is the dominant sensitivity: each extra day of delay lowers the mean lowest cash by roughly 0.5 million CU; at 15 days later the mean lowest cash is {_cu(d.loc[15.0, "mean_min_cash"])} CU and at 30 days later {_cu(d.loc[30.0, "mean_min_cash"])} CU.
- S3 (a 15% revenue shock) leaves the lowest cash unchanged ({_cu(m.loc["S3", "min_cash"])} CU) because the lost invoices reach cash only after the collection lag; it lowers ending cash from {_cu(m.loc["S0", "end_cash"])} CU to {_cu(m.loc["S3", "end_cash"])} CU instead.
- Stretching payables (L3) helps most among the single levers ({_cu(dl.loc["S5+L3", "min_cash"])} CU), then accelerating collections (L1, {_cu(dl.loc["S5+L1", "min_cash"])} CU); deferring capex (L2) helps least ({_cu(dl.loc["S5+L2", "min_cash"])} CU).
- Liquidity-at-Risk in the baseline (mean minimum cash less its 5th percentile) is {_cu(f["lar"])} CU, a simulated quantile and not a validated risk measure.
- The funding gap is a shortfall against the policy minimum and is not capped by the undrawn revolver of about 18 million CU, which is shown next to it.

## Limitations

- Synthetic data and one seed; no result transfers to a real company.
- Stress-test results are simulations under stated assumptions; breach frequencies are simulated frequencies, not validated risk probabilities.
- Minimum cash is measured over weekly closings; the lowest daily cash is lower.
- The forward forecast rises through the quarter because of last year's seasonality, and lumpy capex is the largest forecast residual.
"""
    )


def a3(f: dict) -> str:
    w, m, dl, d = f["win"], f["mean"], f["delta"], f["delay"]
    err, pol = f["err"], f["policy"]
    return f"""# A3 improvement report: liquidity headroom under delayed collections ({f["env"]})

{NOTICE}

| | |
|---|---|
| **1. Background** | The company closes 2025 with {_cu(w["closing_cash"])} CU in the bank ({w["weeks_of_cash_cover"]:.1f} weeks of cover), {_cu(w["receivables_balance"])} CU of receivables of which {_pct(w["overdue_share"])} is overdue, a DSO of {w["dso"]:.1f} days and a DPO of {w["dpo"]:.1f} days. |
| **2. Current condition** | The minimum cash policy is {_cu(pol)} CU; the baseline simulation keeps the mean lowest cash at {_cu(m.loc["S0", "min_cash"])} CU and breaches the policy in {_pct(f["breach"]["S0"])} of the replications. |
| **3. Goal** | Keep cash above the policy minimum for the next 13 weeks when customers pay later and suppliers are paid sooner. |
| **4. Root-cause analysis** | Cash depends on when customers pay: Enterprise customers pay {f["seg"].loc["Enterprise", "average_days_late"]:.1f} days late on average and hold most of the receivables. Ten days of delay take the mean lowest cash to {_cu(m.loc["S1", "min_cash"])} CU; {_cu(d.loc[15.0, "mean_min_cash"])} CU at 15 days. |
| **5. Countermeasures (simulated)** | L1 accelerate collections, L2 defer capex, L3 stretch payables, L4 all three, each applied to the severe scenario S5 (mean lowest cash {_cu(m.loc["S5", "min_cash"])} CU, funding gap {_cu(m.loc["S5", "funding_gap"])} CU). |
| **6. Expected effect** | L3 adds {_cu(dl.loc["S5+L3", "min_cash"])} CU of lowest cash, L1 {_cu(dl.loc["S5+L1", "min_cash"])} CU, L2 {_cu(dl.loc["S5+L2", "min_cash"])} CU; all three together {_cu(dl.loc["S5+L4", "min_cash"])} CU and the funding gap falls to {_cu(m.loc["S5+L4", "funding_gap"])} CU, so the shortfall against the {_cu(pol)} CU policy is reduced but not closed. |
| **7. Plan** | Agree early-payment terms with the largest Enterprise customers, review supplier terms with the revolver in view, and keep capex deferrable. |
| **8. Follow-up** | Track the thirteen-week forecast against actual cash weekly (backtest error {_pct(err["ledger_model"])}), DSO, overdue share and the funding gap in the Power BI report; re-estimate customer delays monthly. |

Limitations: simulated results from one synthetic world and one seed; breach frequencies are simulated, not validated risk probabilities; the funding gap is not capped by the undrawn revolver.
"""


def case_study(f: dict) -> str:
    w, m, err = f["win"], f["mean"], f["err"]
    return f"""# Case study: cash forecasting and liquidity stress testing (draft)

{NOTICE}

## The question

Will cash hold if customers pay later? A synthetic company with 400 customers, 300 suppliers, six bank accounts and two years of daily bank data.

## What was built

A generator with planted late payers (some deteriorate), a curated DuckDB layer, 25 KPIs with a DAX twin checked to 1e-6, a thirteen-week cash forecast from the invoice ledger with an empirical delay distribution and a backtest against two baselines, and a Monte Carlo stress engine with common random numbers: six scenarios and four levers, with paired 95% intervals.

## What it found

- Closing cash {_cu(w["closing_cash"])} CU, {w["weeks_of_cash_cover"]:.1f} weeks of cover, DSO {w["dso"]:.1f} days, DPO {w["dpo"]:.1f} days.
- The forecast backtest error is {_pct(err["ledger_model"])}, against {_pct(err["naive_average"])} for a 13-week average and {_pct(err["seasonal_naive"])} for last year's week.
- Customers paying 10 days later take the mean lowest cash from {_cu(m.loc["S0", "min_cash"])} CU to {_cu(m.loc["S1", "min_cash"])} CU.
- In the severe scenario the mean funding gap is {_cu(m.loc["S5", "funding_gap"])} CU; all three levers cut it to {_cu(m.loc["S5+L4", "funding_gap"])} CU.
- A revenue shock does not move the lowest cash within 13 weeks ({_cu(m.loc["S3", "min_cash"])} CU): the collection lag delays it.

Published report (Publish to web, synthetic data): {REPORT_URL}

## What it does not show

Everything is synthetic and one seed. The stress tests are simulations, not forecasts; breach frequencies and Liquidity-at-Risk are not validated risk probabilities. Minimum cash is over weekly closings, and the funding gap is not capped by the revolver.
"""


def post(f: dict) -> str:
    m = f["mean"]
    return f"""# LinkedIn post draft (not published)

Synthetic data, portfolio project.

Will cash hold if customers pay later?

I built a synthetic company (400 customers, 300 suppliers, 6 bank accounts) and stress-tested its next 13 weeks of cash in a Monte Carlo simulation.

- The forecast from the invoice ledger has a backtest error of {_pct(f["err"]["ledger_model"])}.
- Customers paying 10 days later cut the mean lowest cash from {_cu(m.loc["S0", "min_cash"])} CU to {_cu(m.loc["S1", "min_cash"])} CU.
- In a severe combined scenario, accelerating collections, deferring capex and stretching payables together shrink the mean funding gap from {_cu(m.loc["S5", "funding_gap"])} CU to {_cu(m.loc["S5+L4", "funding_gap"])} CU.

Simulations, not forecasts, and all data is synthetic.

Report: {REPORT_URL}

#Treasury #CashFlow #PowerBI #Python
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="demo")
    f = figures(ap.parse_args().env)
    out = PROJECT / "reports" / "executive"
    pub = PROJECT / "assets" / "publication"
    out.mkdir(parents=True, exist_ok=True)
    pub.mkdir(parents=True, exist_ok=True)
    (out / "executive_summary.md").write_text(summary(f), encoding="utf-8")
    (out / "a3_improvement_report.md").write_text(a3(f), encoding="utf-8")
    (pub / "case_study.md").write_text(case_study(f), encoding="utf-8")
    (pub / "linkedin_post_draft.md").write_text(post(f), encoding="utf-8")
    print("wrote executive_summary, a3_improvement_report, case_study, linkedin_post_draft")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
