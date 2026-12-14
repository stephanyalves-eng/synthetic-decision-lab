# SDL Risk: Supplier Risk & Compliance Intelligence

Part of **SIGNAL & STRUCTURE | Synthetic Decision Lab**.

> **All data in this project is synthetic.** No real company, supplier or person is described. Risk bands are outputs of a documented scoring model, not regulatory findings. A high score is a reason to look closer, not proof of misconduct.

**Status: release checklist passed (13 of 13), 2026-11-22.** The data generator, the risk score, ten KPIs, the Power BI model and a seven-page report exist and were opened in Power BI Desktop. Evidence is in [RELEASE_CHECKLIST.md](../../RELEASE_CHECKLIST.md). Known gaps (screen-reader testing) are in [docs/backlog.md](../../docs/backlog.md).

**Live report (public, synthetic data):** [open in Power BI](https://app.powerbi.com/view?r=eyJrIjoiNGZiNjc0MDktMDI1NS00NTU5LWE3OGYtZjUyYjI5ZDBhODc3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9). Published with Publish to web, so anyone with the link can view it. In a phone browser the web viewer shows the desktop layout scaled down; the phone layouts are for the Power BI mobile app.

## Result at a glance

![Bar chart of open critical findings, 25 in January 2024 and 59 in December 2025, with the average risk score, the share of High and Critical suppliers and the risk weighted spend exposure.](assets/readme/result-card.png)

**Challenge.** Which suppliers carry the most compliance risk, is that risk getting better or worse, and what should the team review first?

**Solution.** An explainable risk score (five weighted dimensions, reason codes, bands with hysteresis) over a seeded synthetic supplier base, ten KPIs and a seven page Power BI report. A high score is a reason to look closer, not proof of misconduct.

![Animated preview of SDL Risk with the main figures highlighted.](../../docs/media/video/gifs/01-sdl-risk-preview.gif)

## Report preview

Screen captures from Power BI Desktop, demo data, model v1.2 (not exports from the service). Click the live report above to use the filters.

![Home page](powerbi/screenshots/01-home.jpg)

![Executive Risk Overview](powerbi/screenshots/02-executive-risk-overview.jpg)

| | |
|---|---|
| ![Supplier Risk Matrix](powerbi/screenshots/03-supplier-risk-matrix.jpg) | ![Due Diligence Monitoring](powerbi/screenshots/04-due-diligence-monitoring.jpg) |
| ![Audit and Remediation](powerbi/screenshots/05-audit-and-remediation.jpg) | ![Supplier Detail (drill-through)](powerbi/screenshots/06-supplier-detail-drillthrough.jpg) |

![Methodology and Definitions](powerbi/screenshots/07-methodology.jpg)

### Phone layout

Captured from Power BI Desktop's Mobile layout view (generated layouts, demo data). The Power BI web viewer shows the desktop layout; these apply in the Power BI mobile app. The owner opened the published report in the app on 2026-12-06: it opened without problems and the Home title shows both lines (reported by the owner, not captured). Known rough edge: tables scroll sideways.

| Home | Executive: KPIs | Executive: charts | Risk Matrix: scatter | Risk Matrix: table |
|---|---|---|---|---|
| ![Home on a phone](powerbi/screenshots/mobile/m1-home.jpg) | ![KPIs on a phone](powerbi/screenshots/mobile/m2-executive-kpis.jpg) | ![Charts on a phone](powerbi/screenshots/mobile/m3-executive-charts.jpg) | ![Scatter on a phone](powerbi/screenshots/mobile/m4-risk-matrix-scatter.jpg) | ![Table on a phone](powerbi/screenshots/mobile/m5-risk-matrix-table.jpg) |

## The business question

Which suppliers carry the most compliance risk, is that risk getting better or worse, and what should the team look at first (due diligence, audits, corrective actions)?

## What is in the project

| Part | Where | Notes |
|---|---|---|
| Synthetic data generator | `src/generation/` | Seeded (20260101); 2,000 suppliers, 100,000 purchase orders, 12,000 findings (includes a 12-month burn-in), 7,500 audits at demo scale; 24 month-ends, 2024-01 to 2025-12 |
| Explainable risk score | `src/analytics/risk_scoring.py`, `risk_model.yaml` | Five weighted dimensions, reason codes, an override for old critical findings; model v1.2 (bands 20 / 40 / 60, 2-point hysteresis) |
| KPI registry | `src/analytics/kpis.py`, [docs/kpi_catalog.md](docs/kpi_catalog.md) | 10 KPIs, tested against hand-computed fixtures |
| Data quality and calibration | `reports/quality/` | 69 checks, 0 errors; 18 of 18 calibration targets in range (the targets are assistant-proposed plausibility ranges, not benchmarks) |
| Power BI project | [powerbi/](powerbi/README.md) | Star schema, 38 DAX measures, Power Query, theme, 7-page report generated from a spec |
| Executive summary | [reports/executive/executive_summary.md](reports/executive/executive_summary.md) | Findings and recommendations from the demo data |
| Case study and post draft | [assets/publication/](assets/publication) | Drafts, not published |

## Headline numbers (demo data, as of 31 Dec 2025)

Read from `reports/quality/kpi_snapshot_demo.md` and checked against the report in Desktop.

| KPI | Value |
|---|---|
| Average risk score (0 to 100, higher is riskier) | 23.1 (22.1 in Jan 2024) |
| Suppliers in High or Critical | 11.2% |
| Overdue due diligence | 9.6% |
| Open critical findings | 59 (25 in Jan 2024) |
| Risk-weighted spend exposure | USD 65.4 M, 22.9% of trailing-12-month spend |

## Quick start (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe projects/01-sdl-risk/src/generation/build_dataset.py --env demo
.\.venv\Scripts\python.exe -m pytest
```

Then follow "Open the project" in [powerbi/README.md](powerbi/README.md). A Power BI project stores no data: after opening it, click **Refresh now** (twice if a banner says tables are incomplete), or every visual shows (Blank). Generated data is not committed.

## How it was checked

- 224 tests pass across the repository (unit, integration, regression), plus ruff.
- Every KPI measure in Power BI reproduces the Python reference for 24 months (largest difference 6e-7).
- Ground-truth labels are kept out of model inputs; the hidden supplier profile is used only to check that scores track it.
- The report was inspected in Desktop and its keyboard and Tab order in the Power BI service; see [powerbi/validation/VALIDATION_LOG.md](powerbi/validation/VALIDATION_LOG.md).

## Known limitations

- The weights and band cut-offs are judgment, not fitted to outcomes; the data was generated so the score is self-consistent, which is not external validation.
- 8.5% of suppliers still change band from one month to the next after the 2-point hysteresis (12.5% without it); much of that is real score movement (RISK-22, ADR-016).
- About 4% of findings never close by construction, so open critical findings keep climbing (RISK-25).
- Phone layouts exist for all pages (inspected in Desktop's phone view; the owner opened the published report in the Power BI mobile app and confirmed the Home title, other pages not reported; tables scroll sideways); screen-reader reading and other browsers untested.
- There is no machine-learning model, only the rule-based score; its model card, with a weight-sensitivity run, is [docs/model_card.md](docs/model_card.md).

## Documents

[Specification](PROJECT_SPEC.md) · [Assumptions and score design](docs/assumptions.md) · [Data dictionary](docs/data_dictionary.md) · [Architecture](docs/architecture.md) · [KPI catalog](docs/kpi_catalog.md) · [Configuration](config.yaml)
