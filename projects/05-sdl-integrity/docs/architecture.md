# SDL Integrity: Architecture

Synthetic data only. This page describes how the data moves from the generator to the Power BI report and how to reproduce it.

## Pipeline

```mermaid
flowchart LR
  cfg[config.yaml<br/>configs/environments] --> gen[src/generation<br/>generator.py]
  gen --> raw[(data/raw<br/>synthetic_fact)]
  gen --> gt[(data/ground_truth<br/>gt_scheme, gt_document_label)]
  raw --> sql[src/transformations/curated.py<br/>DuckDB: sql/10 to 40]
  sql --> cur[(data/curated<br/>match, alerts, risk, cases, features)]
  cur --> det[src/analytics/detection.py<br/>rules, Isolation Forest, baselines]
  gt -. scoring only .-> det
  det --> tri[src/simulation/triage.py<br/>T1 to T5]
  det --> est[(data/curated<br/>model_score, model_evaluation, ...<br/>analytical_estimate)]
  tri --> scn[(data/curated<br/>triage_run, scenario_kpi, scenario_delta<br/>scenario)]
  cur --> kpi[src/analytics/kpis.py<br/>21 KPIs]
  kpi --> ref[reports/quality<br/>kpi_*_demo.csv]
  est --> rep[reports/evaluation]
  scn --> rep
  cur --> pbi[powerbi/ PBIP<br/>Power Query reads parquet]
  est --> pbi
  scn --> pbi
  ref --> sum[build_executive_summary.py]
  rep --> sum
```

`src/generation/build_dataset.py` runs everything up to the evaluation and scenario reports in one call; the executive summary is a separate step.

## Stages

| Stage | Code | Output | Origin tag |
|---|---|---|---|
| Generate | `src/generation/generator.py` (SeedFactory streams, seed 20260105) | 13 raw tables: dimensions, POs, approvals, receipts, invoices, vendor bank accounts and changes, payments, investigation cases | `synthetic_fact` |
| Inject schemes | same generator | Scheme documents in the raw tables; labels only in `data/ground_truth` | `synthetic_fact` (labels kept apart) |
| Validate | `sdl` quality checks | `reports/quality/quality_report_<env>.md` (109 checks in demo) | n/a |
| Stage | `sql/10_staging.sql` | Typed views `stg_*`, amounts also in integer cents, the `required_level` macro | n/a |
| Match | `sql/20_curated.sql` | `invoice_match`: three-way match per invoice with cumulative invoiced and received-as-of amounts | `synthetic_fact` |
| Alert | `sql/30_alerts.sql` | `alert` (one row per rule and document, R01 to R12), `invoice_rule_hit`, `invoice_risk`, `po_risk`, `payment_risk`, `case_fact` | `synthetic_fact` |
| Features | `sql/40_features.sql` | `invoice_features`: 20 features from information known at posting time; no label, alert, payment or case | `synthetic_fact` |
| Detect | `src/analytics/detection.py` | `model_score`, `model_evaluation`, `recall_by_class`, `pr_curve`, `rule_precision` | `analytical_estimate` |
| Triage | `src/simulation/triage.py` | `triage_run`, `scenario_kpi`, `scenario_delta` (200 paired replications) | `scenario` |
| KPIs | `src/analytics/kpis.py` | `reports/quality/kpi_{yearly,monthly,window,by_category,models}_<env>.csv` | per KPI |
| Summarize | `src/analytics/build_executive_summary.py` | `reports/executive/executive_summary.md` | n/a |
| Report | `powerbi/build_*.py` | `powerbi/pbip/` (TMDL model, PBIR pages, theme) | n/a |

## Rules that hold across stages

- Randomness only from `SeedFactory` named streams; the same seed gives identical content (tested).
- Ground truth is read only by the evaluation functions. `fit_iforest` calls `assert_no_label_leakage`; the Isolation Forest is fitted on 2024 without labels, its threshold set on 2025-01 to 2025-06 and scored on 2025-07 to 2025-12.
- Every rule and feature uses only information available at its own date (earlier postings, receipts up to the posting date, the vendor master as of the payment date).
- Alerts are suspicions; nothing in the pipeline or the report calls them fraud.

## Storage

```
projects/05-sdl-integrity/data/        (git-ignored except provenance.json)
  raw/            13 parquet tables
  ground_truth/   gt_scheme, gt_document_label
  curated/        16 parquet tables (match, alerts, risk, cases, features, estimates, scenarios)
  provenance.json seed, config fingerprint, row counts and sha256 per table
reports/quality/      quality report and KPI reference CSVs (committed)
reports/evaluation/   evaluation and scenario reports and CSVs (committed)
reports/executive/    executive summary and A3 report (committed)
```

The Power BI model loads curated and estimate tables from `DataRoot` (a Power Query parameter); it never loads `ground_truth`.

## Reproduce (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe projects/05-sdl-integrity/src/generation/build_dataset.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects/05-sdl-integrity/src/analytics/build_executive_summary.py --env demo
```

```powershell
.\.venv\Scripts\python.exe projects\05-sdl-integrity\powerbi\build_tmdl.py --out C:\Claude\SDLIntegrity_pbip_local --data-root "C:\Claude\Synthetic Decision Lab\projects\05-sdl-integrity\data"
```

Open `SDLIntegrity.pbip` in Power BI Desktop, Refresh now, Apply changes, then run the parity queries in `powerbi/validation/` (see [powerbi/README.md](../powerbi/README.md)). `--env dev` builds a 1% sample for fast tests.
