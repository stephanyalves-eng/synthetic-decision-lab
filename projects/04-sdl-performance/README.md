# SDL Performance: Financial Performance & Profitability Intelligence

Part of **SIGNAL & STRUCTURE | Synthetic Decision Lab**.

> **All data in this project is synthetic.** The company, its business units, products, customers and ledger are simulated; no real company is described. Money is in currency units (CU). Elasticities, the driver forecast and the variance attribution are analytical estimates. FY2026 results are simulations, not forecasts. The truth used to score the analytics comes from the same generator that made the data.

**Status: M6 done (2026-12-08); release review 13 of 13 in [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md), CI green.** The generator, curated layer, 27 KPIs, analytics, FY2026 scenarios, an eight-page Power BI report checked in Power BI Desktop, and the publication documents exist. Open gaps are in [docs/backlog.md](../../docs/backlog.md).

**Live report (public, synthetic data):** [open in Power BI](https://app.powerbi.com/view?r=eyJrIjoiZmI3NDA5N2EtMDk3Yy00M2JjLThhZGUtNjI1OWQ1NjI1NWM1IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9)

## Result at a glance

![Bar chart of the EBITDA variance against budget by driver in million CU, led by volume at minus 4.82, with the EBITDA margin trend and the simulated FY2026 input cost shock and price recovery.](assets/readme/result-card.png)

**Challenge.** Why does EBITDA miss the budget every year while revenue grows: price, volume, cost, or the budget itself? What would an input cost rise do to FY2026, and how much of it could a price increase recover?

**Solution.** A ledger that reconciles to invoices, cost documents and plans in integer cents, 27 KPIs, price elasticity by segment, an exact EBITDA variance split checked against nine planted events, and FY2026 scenarios with 200 paired replications.

![Animated preview of SDL Performance with the main figures highlighted.](../../docs/media/video/gifs/04-sdl-performance-preview.gif)

## Report preview

![Home page](powerbi/screenshots/01-home.jpg)

![Executive Financial Overview](powerbi/screenshots/02-executive-overview.jpg)

| | |
|---|---|
| ![P&L Analysis](powerbi/screenshots/03-pnl-analysis.jpg) | ![Profitability Drivers](powerbi/screenshots/04-profitability-drivers.jpg) |
| ![Budget & Forecast Variance](powerbi/screenshots/05-budget-forecast-variance.jpg) | ![Product and Business Unit Performance](powerbi/screenshots/06-unit-product-performance.jpg) |
| ![Scenario Planning](powerbi/screenshots/07-scenario-planning.jpg) | ![Methodology](powerbi/screenshots/08-methodology.jpg) |

Screenshots are real captures of the report in Power BI Desktop (demo data). The report follows the SA Design System 2.0 (`docs/design-system/v2/tokens.json`, ADR-032).

## The business question

Why does EBITDA miss the budget every year while revenue grows: price, volume, cost, or the budget itself? What would an input-cost rise do to FY2026, and how much of it could a price increase recover?

## What is in the project

| Part | Where | Notes |
|---|---|---|
| Company simulation | `src/generation/` | Seeded (20260104); 5 business units and a corporate center, 80 products, 4 segments, 16 accounts, FY2023 to FY2025 by month; hidden elasticities, planning bias and planted events kept in `data/ground_truth` |
| Data quality | `reports/quality/` | 154 checks, 0 errors, 0 warnings; the ledger reconciles to invoices, cost documents and plans in integer cents |
| Curated layer | `sql/`, `src/transformations/` | DuckDB SQL from raw to the P&L by cost center and month and the product x segment x month table |
| KPI registry | `src/analytics/kpis.py`, [docs/kpi_catalog.md](docs/kpi_catalog.md), [docs/kpi_definitions.md](docs/kpi_definitions.md) | 27 KPIs: P&L to EBIT, contribution margin, break-even, margin of safety, operating leverage, budget and forecast variances, price-volume-mix |
| Analytics | `src/analytics/`, `reports/evaluation/evaluation_demo.md`, [docs/model_card.md](docs/model_card.md) | Price elasticity by segment, driver forecast, EBITDA variance attribution; each against a baseline, the forecast on a chronological split |
| Scenarios | `src/simulation/scenarios.py`, `reports/evaluation/scenarios_demo.md` | FY2026 baseline and five shocks, 200 paired replications, 95% intervals |
| Power BI project | [powerbi/](powerbi/README.md) | 15 tables, 75 DAX measures, 8 pages with phone layouts, generated from a spec |
| Executive summary | [reports/executive/executive_summary.md](reports/executive/executive_summary.md) | Generated from the pipeline outputs |
| A3 improvement report | [reports/executive/a3_improvement_report.md](reports/executive/a3_improvement_report.md) | A budget that misses every year |
| Case study and post draft | [assets/publication/](assets/publication) | Drafts, not published |

## Headline numbers (demo data, FY2023 to FY2025)

These figures come from [reports/executive/executive_summary.md](reports/executive/executive_summary.md). A test fails if this README, the A3 report, the case study or the post draft quote a number that is no longer in the summary.

| Finding | Value |
|---|---|
| Trend | Net revenue 86.75 M to 88.89 M; EBITDA margin 15.1% to 13.9% |
| EBITDA against budget, three years | -5.44 M; volume explains 88.6% (an estimate: exact accounting split) |
| Budget optimism and volume misses | Spearman -0.76 across 15 unit-years (indicative) |
| Attribution against planted events | 9 of 9 found in their matching component |
| Driver forecast, product x month, 1 month ahead | WAPE 8.4% against 10.3% for the company budget; the budget wins at unit level 3 months ahead |
| FY2026, input cost +10% (simulated) | EBITDA -3.76 M (-3.77 M to -3.74 M); a 3% price increase on top recovers 1.30 M |

## Quick start (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe projects/04-sdl-performance/src/generation/build_dataset.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/04-sdl-performance/src/analytics/build_executive_summary.py --env demo
```

The build also runs the analytics and the scenarios. Then follow "Open it" in [powerbi/README.md](powerbi/README.md). A Power BI project stores no data: after opening it, click **Refresh now** (twice if a banner says tables are incomplete), then **Apply changes**. Generated data is not committed. Details: [docs/architecture.md](docs/architecture.md).

## How it was checked

- Tests across the repository (unit, integration, regression) and ruff; see QUALITY_REPORT.md for the latest counts.
- Every KPI measure in Power BI reproduces the Python reference by year, month, business unit and segment, and the forecast-error measures by horizon (largest difference 5e-7); see [powerbi/validation/VALIDATION_LOG.md](powerbi/validation/VALIDATION_LOG.md).
- Ground truth is used only to score the analytics, never as a feature (`assert_no_label_leakage`); the forecast is scored on a later year than it was fitted on.
- The same seed gives identical content (tested).
- The eight pages were looked at in Power BI Desktop, and the phone layouts in its mobile view; six layout defects found there were fixed and checked again.

## Known limitations

- Estimates are checked against truth from the same generator, so agreement shows the methods recover planted structure, not that they would work on a real company.
- The variance attribution is an accounting split, not a causal test; the planning-bias link rests on 15 points.
- One of four segment elasticities misses the truth (Distributors), and the price scenarios depend on these estimates.
- Scenario sizes are assumptions; there is no capacity limit or competitor reaction. Scenario intervals are narrow because the scenarios share their random draws.
- Fixed costs are not allocated to segments or products, so P&L KPIs are blank under a segment or product filter.
- Phone layouts were checked in Desktop's mobile view only; screen-reader use is untested. Checked in Power BI Desktop 2.160.1233.0. The owner has not reviewed the DS 2.0 chart palette mapping yet.

## Documents

[Specification](PROJECT_SPEC.md) · [Architecture](docs/architecture.md) · [Assumptions](docs/assumptions.md) · [Model card](docs/model_card.md) · [Data dictionary](docs/data_dictionary.md) · [KPI catalog](docs/kpi_catalog.md) · [KPI definitions](docs/kpi_definitions.md) · [Configuration](config.yaml)
