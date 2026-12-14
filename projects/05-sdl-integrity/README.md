# SDL Integrity: Procure-to-Pay Fraud & Anomaly Detection

Part of **SIGNAL & STRUCTURE | Synthetic Decision Lab**.

> **All data in this project is synthetic.** The company, its suppliers, documents, schemes and investigation cases are simulated; no real company is described. Money is in currency units (CU). An alert is a suspicion that deserves a look, not a finding of fraud. Scheme labels are injected synthetic patterns used only to score the methods; detection results are analytical estimates and triage results are simulations. None of them is an audit or regulatory finding.

**Status: M6 done (2026-12-08); release review 13 of 13 in [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md), CI green.** The generator, curated layer and rules, 21 KPIs, detection models, triage scenarios, an eight-page Power BI report checked in Power BI Desktop, and the publication documents exist. Open gaps are in [docs/backlog.md](../../docs/backlog.md).

**Live report (public, synthetic data):** [open in Power BI](https://app.powerbi.com/view?r=eyJrIjoiNzIzYjJiMGMtZDc5Ny00YmM4LThmOGEtYjkyYmU5YTJkYWUwIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9)

## Result at a glance

![Grouped bar chart of recall, precision and ghost vendor detection for rules and an Isolation Forest, with the alert rate, the share of alerted cases that end with a finding and the simulated triage result.](assets/readme/result-card.png)

**Challenge.** Which purchasing and payment patterns deserve an investigation? Do the rule alerts point at real problems, does an anomaly model find what the rules miss, and with a fixed team which queue finds the most money at risk?

**Solution.** Rule alerts and an Isolation Forest scored against planted patterns on chronological test months, a triage simulation with a fixed team, and a report that keeps suspicion separate from fraud. The model is proposed as a second queue for ghost vendors, not as a replacement for the rules.

![Animated preview of SDL Integrity with the main figures highlighted.](../../docs/media/video/gifs/05-sdl-integrity-preview.gif)

## Report preview

![Home page](powerbi/screenshots/01-home.jpg)

![Fraud Risk Overview](powerbi/screenshots/02-fraud-risk-overview.jpg)

| | |
|---|---|
| ![Exception Monitoring](powerbi/screenshots/03-exception-monitoring.jpg) | ![Transaction Investigation](powerbi/screenshots/04-transaction-investigation.jpg) |
| ![Model Performance](powerbi/screenshots/05-model-performance.jpg) | ![Case Resolution](powerbi/screenshots/06-case-resolution.jpg) |
| ![Investigation Triage](powerbi/screenshots/07-investigation-triage.jpg) | ![Methodology](powerbi/screenshots/08-methodology.jpg) |

Screenshots are real captures of the report in Power BI Desktop (demo data). The report follows the SA Design System 2.0 (`docs/design-system/v2/tokens.json`, ADR-032).

## The business question

Which purchasing and payment patterns deserve an investigation? Do the rule alerts point at real problems, does an anomaly model find what the rules miss, and with a fixed team which queue finds the most money at risk?

## What is in the project

| Part | Where | Notes |
|---|---|---|
| Process simulation | `src/generation/` | Seeded (20260105); 2,015 suppliers, 80,437 POs, 252,129 invoices, receipts, approvals, vendor bank changes, 25,916 payment runs and 1,194 cases over 2024 and 2025; 2,404 injected schemes in 9 classes kept in `data/ground_truth` |
| Data quality | `reports/quality/` | 109 checks, 0 errors, 0 warnings |
| Curated layer and rules | `sql/`, `src/transformations/` | DuckDB SQL: staging, three-way match, alerts R01 to R12, model features; every rule and feature uses only earlier information |
| KPI registry | `src/analytics/kpis.py`, [docs/kpi_catalog.md](docs/kpi_catalog.md), [docs/kpi_definitions.md](docs/kpi_definitions.md) | 21 KPIs: alerts, matching, policy exceptions, payment exposure, cases, model precision, recall and false positive rate |
| Detection | `src/analytics/detection.py`, `reports/evaluation/evaluation_demo.md`, [docs/model_card.md](docs/model_card.md) | Rules against an Isolation Forest, random and largest-amount baselines on a chronological split |
| Triage scenarios | `src/simulation/triage.py`, `reports/evaluation/scenarios_demo.md` | Five investigation queues on the test months, 200 paired replications, 95% intervals |
| Power BI project | [powerbi/](powerbi/README.md) | 21 tables, 66 DAX measures, 8 pages with phone layouts, generated from a spec |
| Executive summary | [reports/executive/executive_summary.md](reports/executive/executive_summary.md) | Generated from the pipeline outputs |
| A3 improvement report | [reports/executive/a3_improvement_report.md](reports/executive/a3_improvement_report.md) | Investigations that start in the wrong place |
| Case study and post draft | [assets/publication/](assets/publication) | Drafts, not published |

## Headline numbers (demo data, 2024 and 2025)

These figures come from [reports/executive/executive_summary.md](reports/executive/executive_summary.md). A test fails if this README, the A3 report, the case study or the post draft quote a number that is no longer in the summary.

| Finding | Value |
|---|---|
| Alerts | 13,562 of 252,129 invoices (5.4%), worth 83.10 M of 928.54 M |
| Cases on alerted invoices | 16.8% of cases; they end with a finding in 71.1% of cases, the others in 10.5% |
| Detection, test months (estimate) | Rules precision 23.3%, recall 87.3%; Isolation Forest 16.8% and 53.8%; random 1.9% precision |
| What the model adds (estimate) | Ghost-vendor invoices: model 100.0%, rules 58.8% |
| Triage, share of test exposure found (simulated) | Rules by severity 78.2%; model alone 61.5%, -16.7 pp (-16.9 to -16.6); rules with +50% capacity 81.4% |

## Quick start (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe projects/05-sdl-integrity/src/generation/build_dataset.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/05-sdl-integrity/src/analytics/build_executive_summary.py --env demo
```

The build also runs the detection and the triage scenarios. Then follow "Open it" in [powerbi/README.md](powerbi/README.md). A Power BI project stores no data: after opening it, click **Refresh now**, then **Apply changes**. Generated data is not committed. Details: [docs/architecture.md](docs/architecture.md).

## How it was checked

- Tests across the repository (unit, integration, regression) and ruff; see QUALITY_REPORT.md for the latest counts.
- Every rule is rebuilt independently in Python and must give the same alerts; the KPIs are tested against hand-computed examples.
- Every KPI measure in Power BI reproduces the Python reference by year, month, the test window, spend category and method (counts and money exactly, ratios within 5e-7); see [powerbi/validation/VALIDATION_LOG.md](powerbi/validation/VALIDATION_LOG.md).
- Ground truth is used only to score the methods, never as a feature (`assert_no_label_leakage`, tested with a planted label); the model is fitted on 2024 and scored on later months.
- The same seed gives identical content (tested).
- The eight pages were looked at in Power BI Desktop, and four phone layouts in its mobile view; the defects found there were fixed in the generators and checked again.

## Known limitations

- The schemes and the rules have the same author, so rule recall is an upper bound; real schemes adapt to controls.
- Labels are known only because they were injected; on a real ledger the evaluation would need case outcomes.
- The Isolation Forest score is not a probability. Overbilling is found poorly by every method.
- The triage simulation ignores case effort, linked cases and partial recovery; its intervals are narrow because the scenarios share their random draws. One seed and one synthetic world.
- Phone layouts were checked in Desktop's mobile view only, and on Model Performance the column charts shorten their axis labels at phone width; screen-reader use is untested. Checked in Power BI Desktop 2.160.1233.0. The owner has not reviewed the report or the M6 documents yet.

## Documents

[Specification](PROJECT_SPEC.md) · [Architecture](docs/architecture.md) · [Assumptions](docs/assumptions.md) · [Model card](docs/model_card.md) · [Data dictionary](docs/data_dictionary.md) · [KPI catalog](docs/kpi_catalog.md) · [KPI definitions](docs/kpi_definitions.md) · [Configuration](config.yaml)
