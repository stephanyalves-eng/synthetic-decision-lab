# SDL Quality: Architecture

Synthetic data only. This page describes how the data moves from the generator to the reports and
how to reproduce it.

## Pipeline

```mermaid
flowchart LR
  cfg[config.yaml<br/>configs/environments] --> gen[src/generation<br/>generator.py]
  gen --> raw[(data/raw<br/>synthetic_fact)]
  gen --> gt[(data/ground_truth<br/>gt_special_cause, gt_stream_truth, ...)]
  raw --> sql[src/transformations/curated.py<br/>DuckDB: sql/10 to 40]
  sql --> cur[(data/curated<br/>batch_quality, defect_fact, SPC layer, features)]
  cur --> cap[src/analytics/spc.py<br/>capability gates]
  cap --> cur
  cur --> ev[src/analytics/evaluation.py<br/>rules and gates vs truth]
  gt -. scoring only .-> ev
  cur --> asc[src/analytics/association.py<br/>OLS and logit, 2024 to 2025]
  gt -. scoring only .-> asc
  cur --> scn[src/simulation/scenarios.py<br/>Q1 to Q5]
  ev --> est[(data/curated<br/>rule_evaluation, association<br/>analytical_estimate)]
  asc --> est
  scn --> sc[(data/curated<br/>scenario_run, scenario_kpi, scenario_delta<br/>scenario)]
  cur --> kpi[src/analytics/kpis.py<br/>25 KPIs]
  kpi --> ref[reports/quality<br/>kpi_*_demo.csv]
  est --> rep[reports/evaluation]
  sc --> rep
```

`src/generation/build_dataset.py` runs everything in one call (demo: about 20 s).

## Stages

| Stage | Code | Output | Origin tag |
|---|---|---|---|
| Generate | `src/generation/generator.py` (SeedFactory streams, seed 20260106) | 14 raw tables | `synthetic_fact` |
| Inject special causes | same generator | Changed measurements, defects and calibrations; labels only in `data/ground_truth` | `synthetic_fact` (labels kept apart) |
| Validate | `src/generation/contracts.py` | `reports/quality/quality_report_<env>.md` (110 checks in demo, including the curated checks) | n/a |
| Stage | `sql/10_staging.sql` | `stg_batch`, `stg_measurement` (ln for one-sided), `stg_subgroup`, `stg_defect` | n/a |
| Quality facts | `sql/20_curated.sql` | `batch_quality`, `defect_fact`, `calibration_fact` | `synthetic_fact` |
| SPC | `sql/30_spc.sql` | chart choice, Phase I limits (3 rounds), Western Electric signals, attribute charts | `analytical_estimate` |
| Features | `sql/40_features.sql` | `batch_features` (parameters, shift, age, final-inspection flags) | `analytical_estimate` |
| Capability | `src/analytics/spc.py` | `capability`, `capability_histogram` | `analytical_estimate` |
| KPIs | `src/analytics/kpis.py` | 25 KPIs; reference CSVs for the DAX parity check | n/a |
| Evaluation and models | `src/analytics/run_analytics.py` | `rule_evaluation`, `association`; `reports/evaluation/evaluation_<env>.md` | `analytical_estimate` |
| Scenarios | `src/simulation/scenarios.py` | `scenario_run`, `scenario_kpi`, `scenario_delta`; `scenarios_<env>.md` | `scenario` |

## Reproduce

```powershell
.\.venv\Scripts\python.exe projects\06-sdl-quality\src\generation\build_dataset.py --env demo
.\.venv\Scripts\python.exe -m pytest tests -k qual
```

Generated data (`data/`) is not committed; the reports under `reports/` are.
