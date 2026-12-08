# SDL Performance: Financial Performance & Profitability Intelligence

| Field | Value |
|---|---|
| Domain | Finance & FP&A |
| Priority | P1 |
| Implementation phase | 5 |
| Namespace | `sdl` |
| Seed | 20260104 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started** when this specification was written (Phase 1); it records the original scope. M1 and M2 are done (2026-12-07), M3 and M4 on 2026-12-08: sign convention, chart of accounts and KPI definitions ([docs/kpi_definitions.md](docs/kpi_definitions.md)), entity model and ERD ([docs/data_dictionary.md](docs/data_dictionary.md)), assumptions, configuration, the generator, contracts, the DuckDB curated layer, 27 KPIs ([docs/kpi_catalog.md](docs/kpi_catalog.md)) and price-volume-mix; the demo dataset passes 154 checks; elasticity, driver forecast, variance attribution and FY2026 scenarios are evaluated against baselines ([docs/model_card.md](docs/model_card.md)). M5 on 2026-12-08: the Power BI report is built from specs, refreshed in Desktop and matches the Python KPIs (DAX parity to 5e-7); see [powerbi/README.md](powerbi/README.md).

## Business objective

Analyze financial performance, profitability drivers, budget deviations and operating scenarios.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- 5 business units
- 80 products
- 3 fiscal years (monthly)
- At least 150,000 financial and operational records

## Main entities

BusinessUnit, CostCenter, Account, Product, CustomerSegment, SalesTransaction, CostTransaction, Budget, Forecast, FinancialPeriod

## Key metrics

- Net Revenue
- Gross Profit
- Gross Margin
- EBITDA
- EBITDA Margin
- Contribution Margin
- Actual vs Budget
- Actual vs Forecast
- Price-Volume-Mix Variance
- Break-Even Point
- Operating Leverage

## Analytical methods

- Budget variance analysis
- Price-volume-mix decomposition
- Profitability segmentation
- Driver-based forecasting
- Sensitivity analysis
- Scenario comparison

## Power BI pages

1. Executive Financial Overview
2. P&L Analysis
3. Profitability Drivers
4. Budget & Forecast Variance
5. Product and Business Unit Performance
6. Scenario Planning

## Simulated business decisions

- Where to defend price vs volume
- Which business units miss budget and why
- Impact of cost scenarios on EBITDA

## Engineering rules

- Pricing changes affect revenue and contribution margin; product demand drives revenue (causal).
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [ ] Financial statements reconcile.
- [ ] Account classifications are consistent.
- [ ] Revenue and cost signs follow documented conventions.
- [ ] Actual, budget and forecast stay separate scenarios.
- [ ] All price-volume-mix components reconcile.
- [ ] Forecast outputs include assumptions and evaluation results.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Performance). Project-specific items:

- [ ] Sign convention and chart-of-accounts classification document
- [ ] Reusable financial reconciliation utilities (add to data-quality or analytics-core only when needed)
- [ ] PVM decomposition with exact reconciliation test
- [ ] Actual/budget/forecast scenario separation in the model
- [ ] Driver-based forecast with baseline and evaluation
