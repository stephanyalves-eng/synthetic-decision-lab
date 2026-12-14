# SIGNAL & STRUCTURE | Synthetic Decision Lab

A portfolio of eight independent but technically connected analytics and business intelligence projects. Each one designs a realistic business scenario, generates synthetic relational data, engineers analytical datasets, models the decision problem, and prepares Power BI assets with traceable KPIs.

> **All data in this repository is synthetic.** Findings are simulated and are not outcomes from any real organization. Risk labels, fraud suspicions and financial scenarios are illustrative only.

Project namespace: `sdl`.

## Status

Phases 0 and 1 (environment, shared foundation, tests, CI) are done. All eight projects are built end to end: seeded synthetic data generator, curated layer, KPIs, analytics, scenarios and a Power BI report, with a public view of the report on synthetic data linked from each project README. Release status per project (details in [RELEASE_CHECKLIST.md](RELEASE_CHECKLIST.md)):

| Project | Release checklist | Date | Open items |
|---|---|---|---|
| 01 SDL Risk | Passed (13 of 13) | 2026-11-22 | Screen-reader testing ([backlog](docs/backlog.md)) |
| 02 SDL Flow | Passed (13 of 13) | 2026-12-07 | None recorded as blocking |
| 03 SDL Control | Passed (13 of 13) | 2026-12-07 | None recorded as blocking |
| 04 SDL Performance | Passed (13 of 13) | 2026-12-08 | None recorded as blocking |
| 05 SDL Integrity | Passed (13 of 13) | 2026-12-08 | None recorded as blocking |
| 06 SDL Quality | Passed (13 of 13) | 2026-12-08 | None recorded as blocking |
| 07 SDL Inventory | Not passed (11 of 13) | 2026-12-12 | Seven pages inspected on the published report, not in Power BI Desktop; phone layouts and clean-environment run not done |
| 08 SDL Liquidity | Not passed (12 of 13) | 2026-12-13 | Clean-environment run, phone layouts and hand-used slicers not verified |

CI is green on Python 3.11 and 3.12. Every project README states its own limits; findings are simulated and not outcomes of any real organization.

## Projects

| # | Project | Domain | Priority | Dashboard |
|---|---|---|---|---|
| 01 | [SDL Risk](projects/01-sdl-risk/PROJECT_SPEC.md): Supplier Risk & Compliance Intelligence | Risk & Compliance | P1 | [Open](https://app.powerbi.com/view?r=eyJrIjoiNGZiNjc0MDktMDI1NS00NTU5LWE3OGYtZjUyYjI5ZDBhODc3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |
| 02 | [SDL Flow](projects/02-sdl-flow/PROJECT_SPEC.md): Manufacturing Performance & Bottleneck Analytics | Manufacturing | P1 | [Open](https://app.powerbi.com/view?r=eyJrIjoiMjY4Y2M1MjktZDFmNy00MjZmLWEzZjgtNTM2ZWUwYTYxNTY4IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |
| 03 | [SDL Control](projects/03-sdl-control/PROJECT_SPEC.md): Supply Chain Control Tower | Supply Chain | P1 | [Open](https://app.powerbi.com/view?r=eyJrIjoiNjQ1NzI3OTUtMzk3MS00MjNmLWFiMTMtMjUzYjAzMDI5OWJlIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |
| 04 | [SDL Performance](projects/04-sdl-performance/PROJECT_SPEC.md): Financial Performance & Profitability | Finance & FP&A | P1 | [Open](https://app.powerbi.com/view?r=eyJrIjoiZmI3NDA5N2EtMDk3Yy00M2JjLThhZGUtNjI1OWQ1NjI1NWM1IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |
| 05 | [SDL Integrity](projects/05-sdl-integrity/PROJECT_SPEC.md): Procure-to-Pay Fraud & Anomaly Detection | Risk & Compliance | P2 | [Open](https://app.powerbi.com/view?r=eyJrIjoiNzIzYjJiMGMtZDc5Ny00YmM4LThmOGEtYjkyYmU5YTJkYWUwIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |
| 06 | [SDL Quality](projects/06-sdl-quality/PROJECT_SPEC.md): Production Quality & SPC | Manufacturing | P2 | [Open](https://app.powerbi.com/view?r=eyJrIjoiN2U0M2YxNzUtYTljMi00YTg5LTkyM2MtYTYzOTBhOGU2ZmE3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |
| 07 | [SDL Inventory](projects/07-sdl-inventory/PROJECT_SPEC.md): Inventory Optimization & Working Capital | Supply Chain | P2 | [Open](https://app.powerbi.com/view?r=eyJrIjoiYmM0MzMyOWMtYWE5Ni00NDM3LWE2OTItYjMzNzQxYTcyMzg2IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |
| 08 | [SDL Liquidity](projects/08-sdl-liquidity/PROJECT_SPEC.md): Cash Flow & Liquidity Stress Testing | Finance & FP&A | P2 | [Open](https://app.powerbi.com/view?r=eyJrIjoiMjI1MmFmZmYtYjEwNi00NGVhLWFiYTEtMjdkYTM3NmY1MjM3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) |

The dashboards are public Power BI views on synthetic data (Publish to web: anyone with the link can view them).

## Results at a glance

One image per project with its main result. Each project README adds the challenge and the solution. All figures are synthetic and come from the generated executive summaries; simulations are not forecasts.

| | |
|---|---|
| [![SDL Risk main result](projects/01-sdl-risk/assets/readme/result-card.png)](projects/01-sdl-risk/README.md) | [![SDL Flow main result](projects/02-sdl-flow/assets/readme/result-card.png)](projects/02-sdl-flow/README.md) |
| [![SDL Control main result](projects/03-sdl-control/assets/readme/result-card.png)](projects/03-sdl-control/README.md) | [![SDL Performance main result](projects/04-sdl-performance/assets/readme/result-card.png)](projects/04-sdl-performance/README.md) |
| [![SDL Integrity main result](projects/05-sdl-integrity/assets/readme/result-card.png)](projects/05-sdl-integrity/README.md) | [![SDL Quality main result](projects/06-sdl-quality/assets/readme/result-card.png)](projects/06-sdl-quality/README.md) |
| [![SDL Inventory main result](projects/07-sdl-inventory/assets/readme/result-card.png)](projects/07-sdl-inventory/README.md) | [![SDL Liquidity main result](projects/08-sdl-liquidity/assets/readme/result-card.png)](projects/08-sdl-liquidity/README.md) |

The images are built by `python scripts/build_result_images.py` (needs Playwright with Chromium, which is not in `requirements.txt`) from the SA Design System 2.0 tokens; `tests/integration/test_readme_result_images.py` checks every figure against the summaries.

### Animated previews

A short animated preview of each project, with the main figures highlighted (synthetic data).

| | |
|---|---|
| [![Animated preview of SDL Risk](docs/media/video/gifs/01-sdl-risk-preview.gif)](projects/01-sdl-risk/README.md) | [![Animated preview of SDL Flow](docs/media/video/gifs/02-sdl-flow-preview.gif)](projects/02-sdl-flow/README.md) |
| [![Animated preview of SDL Control](docs/media/video/gifs/03-sdl-control-preview.gif)](projects/03-sdl-control/README.md) | [![Animated preview of SDL Performance](docs/media/video/gifs/04-sdl-performance-preview.gif)](projects/04-sdl-performance/README.md) |
| [![Animated preview of SDL Integrity](docs/media/video/gifs/05-sdl-integrity-preview.gif)](projects/05-sdl-integrity/README.md) | [![Animated preview of SDL Quality](docs/media/video/gifs/06-sdl-quality-preview.gif)](projects/06-sdl-quality/README.md) |
| [![Animated preview of SDL Inventory](docs/media/video/gifs/07-sdl-inventory-preview.gif)](projects/07-sdl-inventory/README.md) | [![Animated preview of SDL Liquidity](docs/media/video/gifs/08-sdl-liquidity-preview.gif)](projects/08-sdl-liquidity/README.md) |

## Shared packages

All packages install into one `sdl` namespace (`packages/<name>/src/sdl/<module>`).

| Package | Import | Purpose |
|---|---|---|
| synthetic-core | `sdl.synthetic_core` | Seeded streams, layered config, calendar, patterns, anomaly injection, provenance |
| data-quality | `sdl.data_quality` | Table contracts, checks, JSON and Markdown quality reports |
| analytics-core | `sdl.analytics_core` | KPI registry, safe division, chronological splits |
| scenario-engine | `sdl.scenario_engine` | Scenario tagging, overrides, replicated Monte Carlo with confidence intervals |
| reporting-utils | `sdl.reporting_utils` | KPI catalog rendering, synthetic-data banner |
| evaluation | `sdl.evaluation` | Precision/recall/FPR, WAPE, baselines, leakage guards |

## Quick start (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install -e . --no-deps
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
```

`make test` and `make lint` wrap the same commands where `make` is available.

## Documentation

[CLAUDE.md](CLAUDE.md) · [Roadmap](docs/roadmap.md) · [Backlog](docs/backlog.md) · [Decisions](DECISIONS.md) · [Data governance](DATA_GOVERNANCE.md) · [Release checklist](RELEASE_CHECKLIST.md) · [Changelog](CHANGELOG.md)
