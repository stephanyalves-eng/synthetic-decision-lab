# SDL Quality: Production Quality & Statistical Process Control

Part of **SIGNAL & STRUCTURE | Synthetic Decision Lab**.

> **All data in this project is synthetic.** The plant, its machines, products, measurements and defects are simulated; no real plant is described. Money is in currency units (CU). A control-chart signal is a reason to look, not a defect, and control limits are not specification limits. Special causes are injected synthetic patterns used only to score the methods; capability, detection and association results are analytical estimates and the 2026 results are simulations, not forecasts.

**Status: M6 done (2026-12-08); release review 13 of 13 in [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md), CI green.** The generator, curated layer and SPC, 25 KPIs, gated capability, association models, COPQ scenarios, an eight-page Power BI report checked in Power BI Desktop, and the publication documents exist. Open gaps are in [docs/backlog.md](../../docs/backlog.md).

**Live report (public, synthetic data):** [open in Power BI](https://app.powerbi.com/view?r=eyJrIjoiN2U0M2YxNzUtYTljMi00YTg5LTkyM2MtYTYzOTBhOGU2ZmE3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9)

## Result at a glance

![Bar chart of the yearly cost of poor quality removed by three simulated levers, led by stabilizing unstable streams at 119,038 CU, with capable streams, control chart detection and the share of cost from attribute defects.](assets/readme/result-card.png)

**Challenge.** Which processes need stabilizing first? Can the capability report be trusted, which control chart rules find a process change in time, and how much of the cost of poor quality can work on the dimensions reach?

**Solution.** Control charts with a chart selection table, capability indices reported only when data, stability and normality gates pass, a cost of poor quality attribution and lever scenarios with 95% intervals.

![Animated preview of SDL Quality with the main figures highlighted.](../../docs/media/video/gifs/06-sdl-quality-preview.gif)

## Report preview

![Home page](powerbi/screenshots/01-home.jpg)

![Quality Executive Overview](powerbi/screenshots/02-quality-overview.jpg)

| | |
|---|---|
| ![Process Stability](powerbi/screenshots/03-process-stability.jpg) | ![Capability Analysis](powerbi/screenshots/04-capability-analysis.jpg) |
| ![Defect Investigation](powerbi/screenshots/05-defect-investigation.jpg) | ![Cost of Poor Quality](powerbi/screenshots/06-cost-of-poor-quality.jpg) |
| ![Improvement Scenarios](powerbi/screenshots/07-improvement-scenarios.jpg) | ![Methodology](powerbi/screenshots/08-methodology.jpg) |

Screenshots are real captures of the report in Power BI Desktop (demo data). The report follows the SA Design System 2.0 (`docs/design-system/v2/tokens.json`, ADR-032).

## The business question

Which processes need stabilizing first? Can the capability report be trusted, which control-chart rules find a process change in time, and how much of the cost of poor quality can work on the dimensions reach?

## What is in the project

| Part | Where | Notes |
|---|---|---|
| Plant simulation | `src/generation/` | Seeded (20260106); 20 machines, 40 products, 30,000 batches, 480,000 measurements, process parameter readings, calibrations and 15,850 defect events over 2024 and 2025; 116 injected special causes kept in `data/ground_truth` |
| Data quality | `reports/quality/` | 110 checks, 0 errors, 0 warnings |
| Curated layer and SPC | `sql/`, `src/transformations/`, `src/analytics/spc.py` | DuckDB SQL: batch quality, subgroups, chart choice from the sampling plan (I-MR, Xbar-R, Xbar-S, p or Laney p'), Phase I limits, Western Electric rules, gated capability; foreign keys checked from defect to batch to machine |
| KPI registry | `src/analytics/kpis.py`, [docs/kpi_catalog.md](docs/kpi_catalog.md), [docs/kpi_definitions.md](docs/kpi_definitions.md) | 25 KPIs: yield, defects, returns, cost of poor quality, calibration, stability and capability |
| Evaluation and association | `src/analytics/evaluation.py`, `src/analytics/association.py`, `reports/evaluation/evaluation_demo.md`, [docs/model_card.md](docs/model_card.md) | Rules and gates scored against the planted causes; parameter effects fitted on 2024 and checked on 2025 |
| COPQ scenarios | `src/simulation/scenarios.py`, `reports/evaluation/scenarios_demo.md` | Four levers against the current process for 2026, 200 paired replications, 95% intervals |
| Power BI project | [powerbi/](powerbi/README.md) | 23 tables, 77 DAX measures, 8 pages with phone layouts, generated from a spec |
| Executive summary | [reports/executive/executive_summary.md](reports/executive/executive_summary.md) | Generated from the pipeline outputs |
| A3 improvement report | [reports/executive/a3_improvement_report.md](reports/executive/a3_improvement_report.md) | Stabilize before you measure capability |
| Case study and post draft | [assets/publication/](assets/publication) | Drafts, not published |

## Headline numbers (demo data, 2024 and 2025)

These figures come from [reports/executive/executive_summary.md](reports/executive/executive_summary.md). A test fails if this README, the A3 report, the case study or the post draft quote a number that is no longer in the summary.

| Finding | Value |
|---|---|
| Plant quality | First pass yield 98.94%; cost of poor quality 1,926,308 CU, 0.67% of production cost |
| Where the cost is | Attribute defects 79.9%; CNC milling 64.6%; machines M-08, M-10 and M-11 40.0% |
| Capability, 2025-H2 (estimate) | 84 of 180 streams pass every gate, 51 of them capable; 56 unstable |
| Control charts (estimate) | Western Electric rules find 99.0% of planted causes, false alarm rate 3.4%; outside specification 7.7% |
| Levers for 2026 (simulated) | Stabilize -119,038 CU a year (-119,233 to -118,843); reduce variation -68,085; centre -10,543 |

## Quick start (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe projects/06-sdl-quality/src/generation/build_dataset.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/06-sdl-quality/src/analytics/build_executive_summary.py --env demo
```

The build also runs the evaluation, the association models and the scenarios. Then follow "Open it" in [powerbi/README.md](powerbi/README.md). A Power BI project stores no data: after opening it, click **Refresh now**, then **Apply changes**. Generated data is not committed. Details: [docs/architecture.md](docs/architecture.md).

## How it was checked

- Tests across the repository (unit, integration, regression) and ruff; see QUALITY_REPORT.md for the latest counts.
- Batch quality, the Phase I limits and signals and the attribute chart are rebuilt independently in pandas and must match the SQL; the KPIs are tested against hand-computed examples; control limits and specification limits are kept apart in the data and in every chart.
- Every KPI measure in Power BI reproduces the Python reference by year, month, the capability window, machine and stream (counts and money exactly, ratios and Cpk within 5e-7); see [powerbi/validation/VALIDATION_LOG.md](powerbi/validation/VALIDATION_LOG.md).
- Ground truth is used only to score the methods, never as a model input (`assert_no_label_leakage`); the association models are fitted on 2024 and checked on 2025.
- The same seed gives identical content (tested).
- The eight pages were looked at in Power BI Desktop on the desktop and phone layouts; the defects found there were fixed in the generators and checked again.

## Known limitations

- The special causes and the methods have the same author, so detection rates are an upper bound.
- Capability indices are estimates for a synthetic process, not validated capability. The attribute chart also signals on clustered defect events in clean batches.
- The scenarios use a normal approximation and estimated rates and assume a stabilized stream runs at its Phase I sigma; their intervals are narrow because the scenarios share their random draws. Association models show directions, not causes. One seed and one synthetic world.
- Phone layouts were checked in Desktop's mobile view only; charts with 20 machines scroll sideways at phone width; screen-reader use is untested. Checked in Power BI Desktop 2.160.1233.0. The owner has not reviewed the report or the M6 documents yet.

## Documents

[Specification](PROJECT_SPEC.md) · [Architecture](docs/architecture.md) · [Assumptions](docs/assumptions.md) · [Model card](docs/model_card.md) · [Data dictionary](docs/data_dictionary.md) · [KPI catalog](docs/kpi_catalog.md) · [KPI definitions](docs/kpi_definitions.md) · [Configuration](config.yaml)
