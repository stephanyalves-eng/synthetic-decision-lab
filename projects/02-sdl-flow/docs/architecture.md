# SDL Flow: Architecture

_Synthetic data for portfolio demonstration. The plant is simulated, not a real factory._

One seeded discrete-event simulation of a three-line plant produces the facts; DuckDB SQL builds a curated layer; Python computes the KPIs and the bottleneck analysis; a second set of simulations (scenarios A to F) runs the same engine with changed parameters; Power BI reads the files and reproduces the KPIs in DAX.

## Pipeline

```mermaid
flowchart LR
  C[config.yaml + configs/base.yaml<br/>seed 20260102] --> G[generation<br/>SimPy plant engine]
  G --> R[(data/raw<br/>13 tables, parquet)]
  G --> T[(data/ground_truth<br/>hidden profile and anomalies)]
  R --> Q[contracts and quality checks<br/>90 checks]
  R --> S[(data/staging)]
  S --> U[sql/20_curated.sql<br/>DuckDB]
  U --> K[(data/curated<br/>machine_period, order_flow, line_day)]
  K --> A[analytics<br/>kpis.py, flow_analysis.py]
  A --> Rp[reports/quality and reports/evaluation<br/>reference CSVs, bottleneck evaluation]
  C --> SC[simulation<br/>scenarios A to F, 10 replications]
  SC --> SD[(data/curated<br/>scenario_run, scenario_kpi, scenario_delta)]
  K --> PB[Power BI model<br/>16 tables, 66 measures]
  R --> PB
  SD --> PB
  Rp -. parity check .-> PB
  A --> ES[reports/executive<br/>executive_summary.md]
  SD --> ES
```

| Stage | Code | Output |
|---|---|---|
| Configuration | `config.yaml`, `configs/base.yaml`, `configs/environments/{dev,demo,stress}.yaml` | seed, window, plant topology, scenarios |
| Generation | `src/generation/generator.py`, `src/simulation/plant.py` | 13 raw tables and 2 ground-truth tables |
| Contracts and quality | `src/generation/contracts.py` | `reports/quality/quality_report_{env}.md` (90 checks) |
| Curated layer | `sql/10_staging.sql`, `sql/20_curated.sql`, `src/transformations/curated.py` | `machine_period`, `order_flow`, `line_day` |
| KPIs | `src/analytics/kpis.py` (registry of 17 KPIs) | `kpi_monthly*_{env}.csv`, `kpi_snapshot_{env}.md` |
| Loss and bottleneck analysis | `src/analytics/flow_analysis.py` | `loss_pareto_{env}.csv`, `bottleneck_{env}.md`, `station_flow_{env}.csv` |
| Scenarios | `src/simulation/scenarios.py`, `run_scenarios.py` | `scenario_*_{env}.csv`, `scenarios_{env}.md` |
| Executive summary | `src/analytics/build_executive_summary.py` | `reports/executive/executive_summary.md` |
| Power BI | `powerbi/` (generators, spec, committed PBIP) | model, 8 pages with phone layouts |

## Layers and origin

| Layer | Tables | `DataOrigin` |
|---|---|---|
| Raw | dimensions, `production_order`, `production_event`, `downtime_event`, `maintenance_event`, `quality_inspection` | synthetic fact |
| Ground truth | `gt_machine_profile`, `gt_injected_anomaly` | synthetic fact, never a model input and not loaded in Power BI |
| Curated | `machine_period`, `order_flow`, `line_day` | analytical estimate (derived from synthetic facts) |
| Scenarios | `scenario_run`, `scenario_kpi`, `scenario_delta` | scenario, kept apart from the facts in the model |

All randomness comes from named `SeedFactory` streams. The same seed gives identical content (tested).

## Entity model

The ERD of the raw layer is in [data_dictionary.md](data_dictionary.md). The Power BI star schema (16 tables, 19 relationships) is specified in `powerbi/model/model_spec.yaml`:

```mermaid
erDiagram
  Date ||--o{ MachinePeriod : "date key"
  Date ||--o{ LineDay : "date key"
  Date ||--o{ OrderFlow : "completed date (active), due date (inactive)"
  Date ||--o{ ProductionEvent : "start date"
  Date ||--o{ DowntimeEvent : "start date"
  Date ||--o{ MaintenanceEvent : "date"
  Line ||--o{ Machine : contains
  Line ||--o{ LineDay : "has"
  Line ||--o{ OrderFlow : "runs on"
  Machine ||--o{ MachinePeriod : "has"
  Machine ||--o{ ProductionEvent : processes
  Machine ||--o{ DowntimeEvent : stops
  Machine ||--o{ MaintenanceEvent : serviced
  Product ||--o{ OrderFlow : makes
  Scenario ||--o{ ScenarioKpi : "disconnected from the facts"
  Scenario ||--o{ ScenarioDelta : "disconnected from the facts"
  ScenarioMetric ||--o{ ScenarioKpi : "kpi key"
  ScenarioMetric ||--o{ ScenarioDelta : "kpi key"
```

`Loss` is a small disconnected table that orders the loss categories. The scenario tables relate only to `Scenario` and `ScenarioMetric`, so a slicer on a line or a month cannot filter a scenario by accident.

## Design choices that matter

- **KPIs are ratios of sums**, never averages of ratios. Order and line KPIs are blank at station or machine level because they have no meaning there.
- **Every machine-minute is exactly one of setup, run, or a downtime category** (starved, blocked, failure, minor stop, break, planned maintenance). Setup plus run plus downtime equals scheduled time for every machine; the quality checks test it.
- **Plant OEE counts starved and blocked time against availability**, so it looks low by design. Equipment OEE excludes them and is shown next to it.
- **Scenarios reuse the plant engine** with parameter overrides and paired random draws, so a baseline run reproduces the facts (OEE within 0.3%) and differences have narrow intervals (ADR-019).
- **Ground truth never enters a rule or a measure.** It scores the bottleneck rules and nothing else.
- **Power BI is generated from specs** (`build_powerquery.py`, `build_tmdl.py`, `build_pages.py`, `build_chrome.py`, `build_theme.py`), and tests fail when the committed files drift from what the generators write (ADR-020).

## Reproduce

Windows PowerShell, repository root, Python 3.12 virtual environment (see `CLAUDE.md`).

```powershell
.\.venv\Scripts\python.exe projects/02-sdl-flow/src/generation/build_dataset.py --env demo
```

Builds the raw, curated and ground-truth tables, runs the quality checks and writes the KPI and bottleneck reports.

```powershell
.\.venv\Scripts\python.exe projects/02-sdl-flow/src/simulation/run_scenarios.py --env demo
```

Runs 9 scenarios with 10 replications each (about three minutes) and writes the scenario tables and `scenarios_demo.md`.

```powershell
.\.venv\Scripts\python.exe projects/02-sdl-flow/src/analytics/build_executive_summary.py --env demo
.\.venv\Scripts\python.exe projects/02-sdl-flow/powerbi/build_tmdl.py --out C:/path/to/SDLFlow_pbip --data-root "C:\path\to\projects\02-sdl-flow\data"
```

The first writes the executive summary from those outputs. The second writes a copy of the Power BI project that points at your data folder. Open `SDLFlow.pbip` in Power BI Desktop and use **Refresh now** (twice if a banner says tables are incomplete), then **Apply changes**. A Power BI project stores no data, and generated data is not committed.

Tests: `.\.venv\Scripts\python.exe -m pytest` (353 tests) and `ruff check .`.

## Validation of the Power BI model

`powerbi/validation/` builds DAX queries that compare each measure with the Python reference for the plant, each line, each station, the flow measures and the loss minutes. All five agree to within 5e-7; the log is `powerbi/validation/VALIDATION_LOG.md`.
