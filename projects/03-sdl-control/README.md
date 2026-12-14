# SDL Control: Supply Chain Control Tower

Part of **SIGNAL & STRUCTURE | Synthetic Decision Lab**.

> **All data in this project is synthetic.** The suppliers, SKUs, distribution centres and orders are simulated; no real company is described. Segments, flags, forecasts and stockout risk are analytical estimates. Scenario results are simulations, not forecasts. The truth used to score the analytics comes from the same generator that made the data.

**Status: release checklist passed (13 of 13), 2026-12-07; evidence in [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md).** The generator, curated layer, 21 KPIs, analytics, disruption scenarios, an eight-page Power BI report checked in Power BI Desktop and published, and the publication documents exist. Open gaps are in [docs/backlog.md](../../docs/backlog.md).

**Live report (public, synthetic data):** [open in Power BI](https://app.powerbi.com/view?r=eyJrIjoiNjQ1NzI3OTUtMzk3MS00MjNmLWFiMTMtMjUzYjAzMDI5OWJlIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9). Published by the owner with Publish to web on 2026-12-07, so anyone with the link can view it. In a phone browser the web viewer shows the desktop layout scaled down; the phone layouts are for the Power BI mobile app.

## Result at a glance

![Bar chart of the share of received lines (31.6%) and of late lines (68.0%) that come from chronically late and erratic suppliers, with order OTIF, the weakest distribution centre and the simulated safety stock effect.](assets/readme/result-card.png)

**Challenge.** Why are supplier OTIF and customer fill rate low: a few suppliers, one distribution centre or the whole network? Which disruptions would hurt service most, and what would extra safety stock buy?

**Solution.** A supply simulation with planted disruptions, 21 KPIs, supplier segments, a late delivery model tested against a baseline (no gain, so not recommended), a demand forecast, and disruption scenarios that size what safety stock buys.

![Animated preview of SDL Control with the main figures highlighted.](../../docs/media/video/gifs/03-sdl-control-preview.gif)

## Report preview

![Home page](powerbi/screenshots/01-home.jpg)

![Global Control Tower](powerbi/screenshots/02-control-tower.jpg)

| | |
|---|---|
| ![Supplier Delivery Performance](powerbi/screenshots/03-suppliers.jpg) | ![Logistics Exceptions](powerbi/screenshots/04-logistics.jpg) |
| ![Inventory Health](powerbi/screenshots/05-inventory.jpg) | ![Demand Forecasting](powerbi/screenshots/06-forecasting.jpg) |
| ![Supply Disruption Scenarios](powerbi/screenshots/07-scenarios.jpg) | ![Methodology](powerbi/screenshots/08-methodology.jpg) |

Screenshots are real captures of the report in Power BI Desktop (demo data). No phone screenshots are kept; the phone layouts were reviewed in Desktop's mobile preview.

## The business question

Why are supplier OTIF and customer fill rate low: a few suppliers, one distribution centre or the whole network? Which disruptions would hurt service most, and what would extra safety stock buy?

## What is in the project

| Part | Where | Notes |
|---|---|---|
| Supply simulation | `src/generation/` | Seeded (20260103); 500 suppliers, 3,000 SKUs, 4 DCs, 52 weeks; four hidden supplier profiles and eight planted disruptions, kept in `data/ground_truth` |
| Data quality | `reports/quality/` | 118 checks, 0 errors, 0 warnings; the inventory ledger rebuilds every weekly snapshot |
| Curated layer | `sql/`, `src/transformations/` | DuckDB SQL from raw to curated, reconciled with raw |
| KPI registry | `src/analytics/kpis.py`, [docs/kpi_catalog.md](docs/kpi_catalog.md), [docs/kpi_definitions.md](docs/kpi_definitions.md) | 21 KPIs (OTIF line and order, on-time, in-full, lead time, fill rate, backorders, days of supply, turnover, stockout rate, forecast accuracy, stockout risk and others) |
| Analytics | `src/analytics/`, `reports/evaluation/evaluation_demo.md`, [docs/model_card.md](docs/model_card.md) | Supplier segments, late-delivery model, exception rule, demand forecast, stockout risk; each against a baseline, on a chronological split where time matters |
| Scenarios | `src/simulation/scenarios.py`, `reports/evaluation/scenarios_demo.md` | Baseline and five disruptions, 4 paired replications each, 95% intervals |
| Power BI project | [powerbi/](powerbi/README.md) | 17 tables, 60 DAX measures, 8 pages with phone layouts, generated from a spec |
| Executive summary | [reports/executive/executive_summary.md](reports/executive/executive_summary.md) | Generated from the pipeline outputs |
| A3 improvement report | [reports/executive/a3_improvement_report.md](reports/executive/a3_improvement_report.md) | Late supplier deliveries and service protection |
| Case study and post draft | [assets/publication/](assets/publication) | Drafts, not published |

## Headline numbers (demo data, 52 weeks)

These figures come from [reports/executive/executive_summary.md](reports/executive/executive_summary.md). A test fails if this README, the A3 report, the case study or the post draft quote a number that is no longer in the summary.

| Finding | Value |
|---|---|
| Purchase-order OTIF | 74.0% (on-time 79.2%, in-full 93.4%) |
| Where late lines come from | Chronically late and erratic suppliers (an estimated segment): 31.6% of lines, 68.0% of late lines |
| Weakest distribution centre | DC South, 72.6% OTIF; the four DCs are within 3.4 points |
| Weakest category | Category 8, 76.4% fill rate with normal supplier OTIF; all demand-spike flags are in it |
| Late-delivery model | AUC 0.784, against 0.783 for supplier history alone: no gain, not recommended |
| Safety stock under a supplier outage (simulated) | Three extra days: fill rate +2.10 pp (+1.56 to +2.64) at +2.90 d of supply |

## Quick start (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe projects/03-sdl-control/src/generation/build_dataset.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/03-sdl-control/src/simulation/scenarios.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/03-sdl-control/src/analytics/build_executive_summary.py --env demo
```

Then follow "Open it" in [powerbi/README.md](powerbi/README.md). A Power BI project stores no data: after opening it, click **Refresh now** (twice if a banner says tables are incomplete), then **Apply changes**. Generated data is not committed. Details: [docs/architecture.md](docs/architecture.md).

## How it was checked

- Tests across the repository (unit, integration, regression) and ruff; see QUALITY_REPORT.md for the latest counts.
- Every KPI measure in Power BI reproduces the Python reference for the network, each month, each DC, each category and a sample of suppliers (largest difference 5e-7); see [powerbi/validation/VALIDATION_LOG.md](powerbi/validation/VALIDATION_LOG.md).
- Ground truth is used only to score the analytics, never as a feature (`assert_no_label_leakage`); forecasts and risk are scored on later weeks than they were fitted on.
- The same seed gives identical content (tested).
- The eight pages were looked at in Power BI Desktop, and the phone layouts in its mobile preview.

## Known limitations

- Segments, flags and model scores are checked against truth from the same generator, so agreement shows the methods recover planted structure, not that they would work on a real supplier base.
- The late-delivery model does not beat supplier history. The stockout risk ranks no better than days of supply; its gain is calibration.
- No cost or financial result is modelled; safety stock is shown in days, not money.
- Scenario sizes (outage length, supplier choice, congestion days, spike size, safety-stock rule) are assumptions. Scenarios run on a reduced network with 4 replications.
- Phone layouts were reviewed in Desktop's preview only, and month line charts scroll sideways at phone width. A cause was not found for a "cyclic reference" error on the first Desktop refresh; later refreshes loaded cleanly.
- The owner has not reviewed the report yet. Checked in Power BI Desktop 2.160.1233.0; screen-reader use is untested.

## Documents

[Specification](PROJECT_SPEC.md) · [Architecture](docs/architecture.md) · [Assumptions](docs/assumptions.md) · [Model card](docs/model_card.md) · [Data dictionary](docs/data_dictionary.md) · [KPI catalog](docs/kpi_catalog.md) · [KPI definitions](docs/kpi_definitions.md) · [Configuration](config.yaml)
