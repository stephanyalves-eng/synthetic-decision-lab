# SDL Flow: data dictionary and entity model

**Status: the 12 raw tables, 2 ground-truth tables are implemented and generated (dev and demo, 79 contract checks pass). The three curated tables (`machine_period`, `order_flow`, `line_day`) are implemented in M3; scenario tables are still design (M4).** Counts are demo-mode targets from `config.yaml` and scale through `GenerationConfig.count()`, except the plant topology, which is structural and identical in every mode. All data is synthetic. Definitions of every derived KPI are in [kpi_definitions.md](kpi_definitions.md).

Period: 2025-01-01 to 2025-12-31 (12 months). Timestamps are plant-local, minute precision, no time zones. Quantities are units; durations are minutes.

## Layers and origin

| Layer | Tables | `data_origin` |
|---|---|---|
| raw (generated) | dim_calendar, dim_shift, dim_production_line, dim_work_center, dim_machine, dim_product, dim_routing, dim_routing_step, production_order, production_event, downtime_event, maintenance_event, quality_inspection | synthetic_fact |
| curated (derived) | machine_period (PPT, OT, counts per machine x day), order_flow (lead time, queue, yield per order) | analytical_estimate |
| scenario (SimPy) | scenario_run, scenario_kpi | scenario |
| ground truth (never a model input) | gt_machine_profile, gt_injected_anomaly | synthetic_fact |

## Entity relationship diagram

```mermaid
erDiagram
  dim_production_line ||--o{ dim_work_center : contains
  dim_work_center ||--o{ dim_machine : "parallel machines"
  dim_product }o--|| dim_routing : "follows"
  dim_routing ||--o{ dim_routing_step : "ordered steps"
  dim_production_line ||--o{ production_order : "runs on"
  dim_product ||--o{ production_order : "makes"
  production_order ||--o{ production_event : "one per routing step"
  dim_machine ||--o{ production_event : processes
  dim_machine ||--o{ downtime_event : stops
  dim_machine ||--o{ maintenance_event : serviced
  maintenance_event |o--o| downtime_event : "may cause (nullable)"
  production_event ||--o{ quality_inspection : inspected
  dim_calendar ||--o{ production_order : "release_date"
  dim_shift ||--o{ production_event : "start shift"
  dim_machine ||--|| gt_machine_profile : "hidden truth"
```

## Tables

Types: `int`, `str`, `datetime`, `date`, `float`, `bool`. Nullable only where stated.

### dim_calendar
Built by `sdl.synthetic_core.build_calendar`. PK `date_key`. Adds `is_working_day` (all days: the plant runs 24/7). 365 rows.

### dim_shift
PK `shift_id`. 3 rows: shift_id, shift_name, start_time, hours.

### dim_production_line
PK `line_id`. 3 rows: line_id, line_name.

### dim_work_center (station)
PK `work_center_id`. FK `line_id`. One per (line, station type); 15 rows.
Columns: work_center_id, line_id, station_type (CUT, MACHINE, ASSEMBLE, TEST, PACK), flow_position (1 to 5), operators_per_shift (int, headcount used by scenario E), buffer_capacity_jobs (jobs the queue in front of the station holds before upstream machines are blocked).

### dim_machine
PK `machine_id`. FK `work_center_id`. 20 rows.
Columns: machine_id, work_center_id, machine_name, install_date, nominal_cycle_factor (float, machine-specific speed vs the station nominal), preventive_interval_hours (planned PM interval).

### dim_product
PK `product_id`. FK `routing_id`. 40 rows.
Columns: product_id, product_name (generic), family_code (F1 to F4), routing_id, ideal_ct_multiplier, standard_batch_units.

### dim_routing and dim_routing_step
`dim_routing` PK `routing_id` (R1 to R3). `dim_routing_step` PK (`routing_id`, `step_seq`); columns: station_type. Rule: step station types follow the canonical flow order and never go backwards.

### production_order
PK `order_id`. FK `product_id`, `line_id`. About 6,000 rows.
Columns: order_id, product_id, line_id, release_ts, due_ts, planned_qty, status (completed, in_process), completed_ts (nullable: in-process orders). Orders still in process at the end of the window are kept as in-process, not forced to complete.
Rule: the line must be eligible for the product family; due_ts > release_ts.

### production_event
PK `event_id`. FK `order_id`, `machine_id`, `shift_id`. One row per order x routing step (about 6,000 x 4.6).
Columns: event_id, order_id, step_seq, machine_id, ready_ts (previous step ended or order released), start_ts, end_ts, setup_minutes (float, 0 when no family change), run_minutes, interruption_minutes (downtime rows that fall inside the job: breaks, failures, minor stops), qty_in, qty_good, qty_scrap, ideal_cycle_seconds (float, per unit, from the plant and family), prev_family (str, nullable: first job of a machine in the window), is_complete (false only for a job still running at the end of the window: its quantities are 0 and its time so far is counted).
Rules, in the contract tests: ready_ts <= start_ts < end_ts; step N+1 start_ts >= step N end_ts of the same order; qty_good + qty_scrap = qty_in; qty_in of step N+1 = qty_good of step N (station-to-station reconciliation); steps follow the product routing exactly; events on one machine never overlap (including setup); span = setup + run + interruptions; run time is never below the ideal time (performance cannot exceed 1).

### downtime_event
PK `downtime_id`. FK `machine_id`.
Columns: downtime_id, machine_id, start_ts, end_ts, duration_minutes, category (equipment_failure, minor_stop, planned_maintenance, break, starved, blocked), is_planned (true for planned_maintenance and break), cause_code (str, nullable: equipment_failure and minor_stop only).
Rules: end_ts > start_ts; rows of one machine never overlap; `is_planned` agrees with category. Failures, minor stops and breaks can fall inside a job's span (interruptions); starved and blocked rows fill the gaps between jobs. **Time partition:** for every machine, setup + run + the sum of all downtime rows equals the scheduled time of the window exactly (checked). Starved and blocked rows are flow losses and derive from queues, never from equipment (kpi_definitions.md section 1).

### maintenance_event
PK `maintenance_id`. FK `machine_id`, `downtime_id` (nullable).
Columns: maintenance_id, machine_id, type (preventive, corrective), start_ts, end_ts, downtime_id. Every maintenance row links to its downtime row: a corrective event to the failure that caused it and a preventive event to its planned-maintenance stop (checked). A preventive event resets machine wear (see assumptions).

### quality_inspection
PK `inspection_id`. FK `event_id`.
Columns: inspection_id, event_id, inspected_qty, defect_qty, inspection_ts. Rule: defect_qty <= inspected_qty; summed defects relate to the scrap of the event within the contract tolerance. It is a full count at TEST (defects equal the scrap of the job) and a 10% sample elsewhere; it never carries ground-truth labels.

### machine_period (curated)
PK (`machine_id`, `date_key`). Scheduled, planned downtime, PPT, unplanned loss, setup, OT minutes; total, good and scrap counts; ideal-time minutes; failure count and failure minutes. All OEE, MTBF and MTTR KPIs are ratios of sums over this table.

### order_flow (curated)
PK `order_id`. Release, completion, lead time, queue wait per step, rolled yield, on-time flag, plan attainment.

### scenario_run, scenario_kpi and scenario_delta (SimPy, implemented in M4)
`scenario_run`: one row per scenario and replication: scenario_key (A, B, C, D1 to D3, E1, E2, F), replication, seed_stream, the 17 KPIs plus unfinished_order_share, checks_passed (replication 0 only), data_origin. `scenario_kpi`: per scenario and KPI, n, mean, std, ci_low, ci_high (95% t interval). `scenario_delta`: per scenario and KPI, paired difference from A (delta_mean, ci_low, ci_high, excludes_zero, delta_pct). Always `data_origin = scenario`; stored in `data/curated` and `reports/evaluation/scenario_*_{env}.csv`.

### Ground truth (data/ground_truth)
- `gt_machine_profile`: machine_id, wear_rate, base_failure_rate_per_hour, scrap_multiplier, is_problem_machine (two chronically unreliable machines), is_structural_bottleneck (the highest-load station of each line at ideal speed). Used only to evaluate analyses.
- `gt_injected_anomaly`: anomaly_id, kind (failure_burst, scrap_drift, degraded_shift), machine_id (nullable), line_id, shift_id (nullable), start_ts, end_ts, label. 4 failure bursts, 3 scrap drifts and 2 degraded shifts in the demo.
Neither is a model feature (`sdl.evaluation.assert_no_label_leakage`).
