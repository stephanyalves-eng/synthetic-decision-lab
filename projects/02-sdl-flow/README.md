# SDL Flow: Manufacturing Performance & Bottleneck Analytics

Part of **SIGNAL & STRUCTURE | Synthetic Decision Lab**.

> **All data in this project is synthetic.** The plant, its lines, machines and orders are simulated; no real factory is described. Scenario results are simulations, not forecasts, and the bottleneck reference comes from the same generator that made the data.

**Status: release checklist passed (13 of 13), 2026-12-07; evidence in [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md).** The simulation, curated layer, 17 KPIs, bottleneck analysis, scenario runs and an eight-page Power BI report exist and were opened in Power BI Desktop. Open gaps are in [docs/backlog.md](../../docs/backlog.md).

**Live report (public, synthetic data):** [open in Power BI](https://app.powerbi.com/view?r=eyJrIjoiMjY4Y2M1MjktZDFmNy00MjZmLWEzZjgtNTM2ZWUwYTYxNTY4IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9). Published with Publish to web, so anyone with the link can view it. In a phone browser the web viewer shows the desktop layout scaled down; the phone layouts are for the Power BI mobile app. The owner republished the report on 2026-12-07 after the last layout changes (reported by the owner; the published copy was not re-inspected here).

## Result at a glance

![Bar chart of OEE by line: plant 42.4%, Line 1 50.1%, Line 2 44.0% and Line 3 31.6%, with Line 3 on time orders, ASSEMBLE utilization and the simulated lead time gain from one more machine.](assets/readme/result-card.png)

**Challenge.** Where does a three line plant lose its time, which station holds each line back, and what would more capacity or fewer stops change in lead time and on time delivery?

**Solution.** A seeded plant simulation, 17 KPIs, a bottleneck analysis scored against the generator's structure, and nine paired scenarios with 95% intervals. One more machine at ASSEMBLE is the most effective simulated change.

![Animated preview of SDL Flow with the main figures highlighted.](../../docs/media/video/gifs/02-sdl-flow-preview.gif)

## Report preview

![Home page](powerbi/screenshots/01-home.jpg)

![Executive Overview](powerbi/screenshots/02-executive-overview.jpg)

| | |
|---|---|
| ![OEE and Losses](powerbi/screenshots/03-oee-and-losses.jpg) | ![Bottleneck Investigation](powerbi/screenshots/04-bottleneck-investigation.jpg) |
| ![Downtime and Maintenance](powerbi/screenshots/05-downtime-and-maintenance.jpg) | ![Capacity Simulation](powerbi/screenshots/06-capacity-simulation.jpg) |
| ![Production Line Detail](powerbi/screenshots/07-production-line-detail.jpg) | ![Methodology](powerbi/screenshots/08-methodology.jpg) |

Screenshots are real captures of the report in Power BI Desktop (demo data). No phone screenshots are kept; the phone layouts were reviewed in Desktop's mobile preview.

## The business question

Where does a three-line plant lose its time, which station holds each line back, and what would more capacity or fewer stops change in lead time and on-time delivery?

## What is in the project

| Part | Where | Notes |
|---|---|---|
| Plant simulation | `src/simulation/plant.py`, `src/generation/` | Seeded (20260102); 3 lines, 15 stations, 20 machines, 40 products, 6,000 orders over 365 days; 26,915 production events, 59,439 downtime events |
| Data quality | `reports/quality/` | 90 checks, 0 errors, 0 warnings; every machine-minute is setup, run or one downtime category |
| KPI registry | `src/analytics/kpis.py`, [docs/kpi_catalog.md](docs/kpi_catalog.md), [docs/kpi_definitions.md](docs/kpi_definitions.md) | 17 KPIs (OEE, equipment OEE, MTBF, MTTR, throughput, lead time, on-time and others) |
| Bottleneck analysis | `src/analytics/flow_analysis.py`, `reports/evaluation/bottleneck_demo.md` | Utilization rule against a blocking-and-starvation rule, scored against the generator's structure |
| Scenarios | `src/simulation/scenarios.py`, `reports/evaluation/scenarios_demo.md` | Nine scenarios, 10 paired replications each, 95% intervals |
| Power BI project | [powerbi/](powerbi/README.md) | 16 tables, 19 relationships, 66 DAX measures, 8 pages with phone layouts, generated from a spec |
| Executive summary | [reports/executive/executive_summary.md](reports/executive/executive_summary.md) | Generated from the pipeline outputs |
| A3 improvement report | [reports/executive/a3_improvement_report.md](reports/executive/a3_improvement_report.md) | Line 3 lead time and late orders |
| Case study and post draft | [assets/publication/](assets/publication) | Drafts, not published |

## Headline numbers (demo data, whole 12-month window)

Read from [reports/executive/executive_summary.md](reports/executive/executive_summary.md); a test fails if the A3 report, the case study or the post draft quote a number that is no longer in it.

| Finding | Value |
|---|---|
| Plant OEE | 42.4%; equipment OEE (starved and blocked time left out) 76.4% |
| Largest loss | Starved time, 40.7% of planned production time |
| OEE by line | Line 1 50.1%, Line 2 44.0%, Line 3 31.6% |
| Line 3 lead time and on-time orders | 47.0 h and 72.3% (Lines 1 and 2: 98.0% and 97.4% on time) |
| Constraint on Line 3 | ASSEMBLE, 77.6% utilization, one machine (the other lines have two) |
| Most effective simulated change | One more machine at ASSEMBLE: lead time -7.8 h (95% interval -9.1 to -6.5), on-time orders +7.3 points |

The utilization rule and the flow rule pick the same station (ASSEMBLE) on every line, so the flow view adds explanation, not a better answer, on this dataset.

## Quick start (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe projects/02-sdl-flow/src/generation/build_dataset.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/02-sdl-flow/src/simulation/run_scenarios.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/02-sdl-flow/src/analytics/build_executive_summary.py --env demo
```

Then follow "Open the project" in [powerbi/README.md](powerbi/README.md). A Power BI project stores no data: after opening it, click **Refresh now** (twice if a banner says tables are incomplete). Generated data is not committed. Details: [docs/architecture.md](docs/architecture.md).

## How it was checked

- Tests across the repository (unit, integration, regression) and ruff; see QUALITY_REPORT.md for the latest counts.
- Every KPI measure in Power BI reproduces the Python reference for the plant, each line, each station, the flow measures and the loss minutes (largest difference 5e-7); see [powerbi/validation/VALIDATION_LOG.md](powerbi/validation/VALIDATION_LOG.md).
- Ground truth is used only to score the bottleneck rules, never as a rule or measure input.
- The same seed gives identical content (tested); a baseline scenario reproduces the facts (OEE within 0.3%).
- The eight pages were looked at in Power BI Desktop, and the owner reviewed them.

## Known limitations

- The bottleneck reference comes from the same generator, so agreement shows the rules recover planted structure, not that they would find a bottleneck in a real plant. There is no case with a busy station that is not the bottleneck.
- No cost or financial result is modelled; scenario options are not compared per unit of money.
- Scenario sizes (halved setup, halved failures, helper gain) are assumptions. Every scenario changes all three lines at once.
- Operators are constant across shifts; there is no absence or skill model.
- Phone layouts were reviewed in Desktop's preview only. The published copy may lag the repository until the owner republishes.
- Power BI Desktop's version was not recorded; screen-reader use is untested.

## Documents

[Specification](PROJECT_SPEC.md) · [Architecture](docs/architecture.md) · [Assumptions](docs/assumptions.md) · [Model card](docs/model_card.md) · [Data dictionary](docs/data_dictionary.md) · [KPI catalog](docs/kpi_catalog.md) · [KPI definitions](docs/kpi_definitions.md) · [Configuration](config.yaml)
