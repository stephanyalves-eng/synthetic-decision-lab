# SDL Liquidity: Cash Flow & Liquidity Stress Testing

| Field | Value |
|---|---|
| Domain | Finance & FP&A |
| Priority | P2 |
| Implementation phase | 6 |
| Namespace | `sdl` |
| Seed | 20260108 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started.** Only the scaffold and this specification exist (Phase 1). No dataset has been generated, no KPI has been verified and no Power BI asset exists.

**Delivered 2026-12-13 (M1 to M6, after the Phase 1 line above):** generator with data contracts (116 data checks, no errors, on the demo build), curated DuckDB layer, 25 KPIs verified against hand-computed fixtures, a 13-week ledger forecast with a chronological backtest against two baselines, a Monte Carlo stress engine (scenarios S0 to S5, levers L1 to L4, sensitivities, common random numbers), a generated Power BI project with DAX parity on all 25 KPIs checked in Desktop and all seven pages inspected on the desktop layout, generated executive summary, A3 report, case study and post draft (drafts, not published). Not verified: phone layouts beyond one screen, slicer dropdowns and tooltips by hand, CI. See [README.md](README.md), RELEASE_CHECKLIST.md and docs/backlog.md (LIQD-01 to LIQD-18).

## Business objective

Forecast short-term liquidity and evaluate the effect of adverse operating conditions.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- Accounts receivable and payable
- Bank balances
- Debt schedules
- Payroll and operating expenses
- Capital expenditures
- Customer and supplier payment terms

## Main entities

Customer, Supplier, Receivable, Payable, BankAccount, CashTransaction, DebtSchedule, OperatingExpense, CashForecast, Calendar

## Key metrics

- Opening Cash Balance
- Closing Cash Balance
- Net Cash Flow
- Cash Conversion Cycle
- DSO
- DPO
- Minimum Forecast Cash
- Forecast Error
- Funding Gap
- Liquidity-at-Risk Scenarios

## Analytical methods

- Thirteen-week cash forecasting
- Collections and payments modeling
- Monte Carlo simulation (sdl.scenario_engine)
- Liquidity stress testing
- Scenario sensitivity analysis

## Power BI pages

1. Treasury Overview
2. Thirteen-Week Cash Forecast
3. Receivables & Payables
4. Liquidity Stress Testing
5. Scenario Comparison

## Simulated business decisions

- When a funding gap opens under delayed collections
- Which levers reduce minimum-cash risk

## Engineering rules

- Late customer payments reduce cash balances (causal).
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [ ] Beginning and ending balances reconcile.
- [ ] Cash movements are chronologically consistent.
- [ ] Payment delays shift projected cash timing.
- [ ] Monte Carlo assumptions are documented.
- [ ] Simulation probabilities are not presented as externally validated financial risk probabilities.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Liquidity). Project-specific items:

- [ ] Opening + flows = closing reconciliation contract
- [ ] Payment-delay distribution assumptions document
- [ ] 13-week forecast vs actual backtest with baseline
- [ ] Monte Carlo with replicate()/summarize() and percentile-at-risk labelled as simulated
