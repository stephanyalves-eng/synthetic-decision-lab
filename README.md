# SIGNAL & STRUCTURE | Synthetic Decision Lab

A portfolio of eight independent but technically connected analytics and business intelligence projects. Each one designs a realistic business scenario, generates synthetic relational data, engineers analytical datasets, models the decision problem, and prepares Power BI assets with traceable KPIs.

> **All data in this repository is synthetic.** Findings are simulated and are not outcomes from any real organization. Risk labels, fraud suspicions and financial scenarios are illustrative only.

Project namespace: `sdl`.

## Status

| Phase | Scope | Status |
|---|---|---|
| 0 | Environment assessment | Done ([report](docs/architecture/phase-0-environment-report.md)) |
| 1 | Shared foundation, tests, CI, specs, backlog | Done ([results](QUALITY_REPORT.md)) |
| 2 | SDL Risk | In progress: score model approved, raw data generators built and validated; curated scores, SQL, KPIs and Power BI not started |
| 3-6 | Remaining projects | Not started |

Only the SDL Risk raw dataset can be generated so far (`python projects/01-sdl-risk/src/generation/build_dataset.py --env demo`). No Power BI report exists yet.

## Projects

| # | Project | Domain | Priority |
|---|---|---|---|
| 01 | [SDL Risk](projects/01-sdl-risk/PROJECT_SPEC.md): Supplier Risk & Compliance Intelligence | Risk & Compliance | P1 |
| 02 | [SDL Flow](projects/02-sdl-flow/PROJECT_SPEC.md): Manufacturing Performance & Bottleneck Analytics | Manufacturing | P1 |
| 03 | [SDL Control](projects/03-sdl-control/PROJECT_SPEC.md): Supply Chain Control Tower | Supply Chain | P1 |
| 04 | [SDL Performance](projects/04-sdl-performance/PROJECT_SPEC.md): Financial Performance & Profitability | Finance & FP&A | P1 |
| 05 | [SDL Integrity](projects/05-sdl-integrity/PROJECT_SPEC.md): Procure-to-Pay Fraud & Anomaly Detection | Risk & Compliance | P2 |
| 06 | [SDL Quality](projects/06-sdl-quality/PROJECT_SPEC.md): Production Quality & SPC | Manufacturing | P2 |
| 07 | [SDL Inventory](projects/07-sdl-inventory/PROJECT_SPEC.md): Inventory Optimization & Working Capital | Supply Chain | P2 |
| 08 | [SDL Liquidity](projects/08-sdl-liquidity/PROJECT_SPEC.md): Cash Flow & Liquidity Stress Testing | Finance & FP&A | P2 |

## Results at a glance

One image per project with its main result. Each project README adds the challenge and the solution. All figures are synthetic and come from the generated executive summaries; simulations are not forecasts.

| | |
|---|---|
| [![SDL Risk main result](projects/01-sdl-risk/assets/readme/result-card.png)](projects/01-sdl-risk/README.md) | [![SDL Flow main result](projects/02-sdl-flow/assets/readme/result-card.png)](projects/02-sdl-flow/README.md) |
| [![SDL Control main result](projects/03-sdl-control/assets/readme/result-card.png)](projects/03-sdl-control/README.md) | [![SDL Performance main result](projects/04-sdl-performance/assets/readme/result-card.png)](projects/04-sdl-performance/README.md) |
| [![SDL Integrity main result](projects/05-sdl-integrity/assets/readme/result-card.png)](projects/05-sdl-integrity/README.md) | [![SDL Quality main result](projects/06-sdl-quality/assets/readme/result-card.png)](projects/06-sdl-quality/README.md) |
| [![SDL Inventory main result](projects/07-sdl-inventory/assets/readme/result-card.png)](projects/07-sdl-inventory/README.md) | [![SDL Liquidity main result](projects/08-sdl-liquidity/assets/readme/result-card.png)](projects/08-sdl-liquidity/README.md) |

The images are built by `python scripts/build_result_images.py` (needs Playwright with Chromium, which is not in `requirements.txt`) from the SA Design System 2.0 tokens; `tests/integration/test_readme_result_images.py` checks every figure against the summaries.

### Narrated walkthroughs

Each project has a 77 to 91 second narrated video with English subtitles, a GIF preview and a thumbnail in [docs/media/video](docs/media/video/README.md), for example [SDL Liquidity](docs/media/video/mp4/08-sdl-liquidity-walkthrough.mp4).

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
