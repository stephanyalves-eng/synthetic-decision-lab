# SDL Quality: data dictionary and entity model

**Status: implemented (M1 to M4, 2026-12-08).** Generator: `src/generation/generator.py`; contracts:
`src/generation/contracts.py`; build: `python projects/06-sdl-quality/src/generation/build_dataset.py --env demo`.
Counts are demo-mode targets from `config.yaml` and scale through `GenerationConfig.count()`, except
processes, families, characteristics and parameters, which are structural. All data is synthetic.
Definitions, the SPC decision table, the capability gates and the evaluation rules are in
[kpi_definitions.md](kpi_definitions.md).

Window: 2024-01-01 to 2025-12-31. Money in CU (generic currency unit), two decimals. Dimensions in
mm, angles in degrees, hardness in HRC, roughness in micrometres.

## Layers and origin

| Layer | Tables | `data_origin` |
|---|---|---|
| raw (generated) | dim_period, dim_process, dim_family, dim_characteristic, dim_process_parameter, dim_machine, dim_product, specification, production_batch, parameter_reading, measurement, inspection, defect_event, calibration_event | synthetic_fact |
| curated facts (DuckDB, M2) | batch_quality, defect_fact, calibration_fact | synthetic_fact |
| SPC and capability (M2 to M3) | spc_stream, control_limit, spc_point, spc_signal, attribute_chart, attribute_point, batch_features, capability, capability_histogram | analytical_estimate |
| analytical output (M4) | rule_evaluation, association | analytical_estimate |
| scenario (M4) | scenario_run, scenario_kpi, scenario_delta | scenario |
| ground truth (never an input) | gt_special_cause, gt_batch_label, gt_stream_truth, gt_batch_truth, gt_parameter_effect | synthetic_fact |

Control limits, signals and capability are `analytical_estimate`: this project's methods applied to
the synthetic facts. Specification limits are facts of the synthetic plant (engineering's numbers).

## Entity relationship diagram

```mermaid
erDiagram
  dim_process ||--o{ dim_family : "made by"
  dim_process ||--o{ dim_machine : "runs"
  dim_family ||--o{ dim_product : "groups"
  dim_family ||--o{ dim_characteristic : "measured on"
  dim_product ||--o{ specification : "spec per characteristic"
  dim_characteristic ||--o{ specification : "limits"
  dim_product ||--o{ production_batch : "made as"
  dim_machine ||--o{ production_batch : "made on"
  production_batch ||--o{ parameter_reading : "process data"
  dim_process_parameter ||--o{ parameter_reading : "parameter"
  production_batch ||--o{ measurement : "sampled"
  dim_characteristic ||--o{ measurement : "of"
  production_batch ||--|| inspection : "final inspection"
  inspection ||--o{ defect_event : "finds"
  production_batch ||--o{ defect_event : "defects (final or customer)"
  dim_machine ||--o{ calibration_event : "gauge calibrated"
  dim_period ||--o{ production_batch : "month of end_ts"
  gt_special_cause ||--o{ gt_batch_label : "touches"
```

Foreign-key contracts run defect → inspection → batch → product and machine (QUAL-18): every
defect points to its batch's inspection, every batch to a machine of the product family's process.

## Raw tables

| Table | Grain | Key columns |
|---|---|---|
| dim_period | month | period_key (yyyymm), year, quarter, month, month_label, period_start, period_end |
| dim_process | process (4) | process_id, process_name, rate_per_hour |
| dim_family | product family (4) | family_id, family_name, process_id |
| dim_characteristic | characteristic (12, 3 per family) | characteristic_id, family_id, characteristic_name, unit, subgroup_size, subgroups_per_batch, one_sided, decimals, data_type |
| dim_process_parameter | parameter (4) | parameter_id, parameter_name, unit, setpoint, window_low, window_high |
| dim_machine | machine (20) | machine_id, machine_code, process_id, line, install_year |
| dim_product | product (40) | product_id, product_code, family_id, product_name, unit_cost |
| specification | product × characteristic | spec_id, product_id, characteristic_id, target, lsl (null when one-sided), usl, revision, effective_from |
| production_batch | batch | batch_id, product_id, machine_id, shift (A, B, C night), start_ts, end_ts, quantity_produced |
| parameter_reading | batch × parameter | batch_id, parameter_id, value (coolant_temp, spindle_speed, tool_wear, humidity) |
| measurement | one measured part | measurement_id, batch_id, characteristic_id, subgroup_no, sample_no, measured_ts, value |
| inspection | final inspection of a batch | inspection_id, batch_id, inspection_type, inspection_ts, units_inspected, units_defective, units_passed |
| defect_event | a defect found at final inspection or reported by a customer | defect_id, batch_id, inspection_id, characteristic_id (dimensional only), defect_type, root_cause (6M), detected_stage, detected_ts, units_affected, units_scrapped, units_reworked, units_returned |
| calibration_event | a gauge calibration | calibration_id, machine_id, due_date, calibration_date, as_found_error_pct, result |

## Curated and analytical tables

| Table | Grain | Key columns |
|---|---|---|
| batch_quality | batch | units_produced, units_defective, units_scrapped, units_reworked, units_returned, scrap_cost, rework_cost, external_cost, copq, inspection_cost, production_cost, period_key |
| defect_fact | defect | defect_event columns plus product, machine, family, process, period_key, costs |
| calibration_fact | calibration | on_time, days_late, calibration_cost, period_key |
| spc_stream | stream (product × characteristic × machine) | stream_id, subgroup_size, one_sided, scale (linear or ln), chart_type, location_statistic, dispersion_statistic, center_factor, spread_factor |
| control_limit | stream × chart (location, dispersion) | center_line, lcl, ucl, phase1_subgroups, phase1_excluded |
| spc_point | subgroup | seq, n, phase (I or II), monitored, in_window, location_value, dispersion_value, z_location, deviation_sigma, we1 to we4, location_signal, dispersion_signal, any_signal |
| spc_signal | subgroup × rule fired | stream_id, batch_id, chart, rule |
| attribute_chart | machine | p_bar, phase1_batches, sigma_z, chart_type (p or p'), sigma_factor |
| attribute_point | batch | n, defectives, p, phase, center_line, lcl, ucl, signal |
| batch_features | batch | four parameters, night_shift, machine_age, quantity_produced, has_<mode> final-inspection flags (no ground truth) |
| capability | stream (2025-H2 window) | window_subgroups, window_values, mean, sigma_within, sigma_overall, signal_share, stable, ad_statistic, ad_p_value, normal, status, cp, cpk (assessed only), pp, ppk, cpk_unchecked |
| capability_histogram | stream × bin (20) | bin_low, bin_high, bin_mid, value_count (natural units; spec limits joined from `specification` in the report) |
| rule_evaluation | method × cause class | causes, detection_rate, median_delay, signal_share |
| association | model × outcome × term | coef, std_error, p_value, ci_low, ci_high, n_train, test_rmse, test_rmse_baseline, test_auc, significant |
| scenario_run | scenario × replication | items_changed, dimensional_cost, attribute_cost, copq, defective_units, attribute_events, defect_ppm, copq_rate |
| scenario_kpi | scenario × KPI | mean, ci_low, ci_high, p05, p95 |
| scenario_delta | scenario × KPI (against Q1) | baseline_mean, delta_mean, ci_low, ci_high, share_better |

## Ground truth (scoring only)

| Table | Grain | Columns |
|---|---|---|
| gt_special_cause | injected cause | cause_id, cause_class, machine_id, product_id, characteristic_id, start_ts, end_ts, magnitude, affects |
| gt_batch_label | batch × subgroup touched by a cause | batch_id, characteristic_id, subgroup_no, cause_id, cause_class |
| gt_stream_truth | stream | distribution, true_mean, true_sigma, true_cp, true_cpk (in control) |
| gt_batch_truth | batch | true_defective_units, escaped_units, unreported_escapes |
| gt_parameter_effect | parameter × outcome | parameter_id, outcome, unit, effect |
