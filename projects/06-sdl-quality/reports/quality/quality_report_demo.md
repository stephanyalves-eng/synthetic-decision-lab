# Data quality report: 06-sdl-quality

**Status:** PASS  
**Checks:** 110  **Errors:** 0  **Warnings:** 0

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_period | primary_key_unique | primary key unique and complete |
| pass | dim_period | not_null | no nulls |
| pass | dim_period | valid_range | month within [1, 12] |
| pass | dim_period | valid_range | quarter within [1, 4] |
| pass | dim_period | chronological_order | period_start <= period_end |
| pass | dim_process | primary_key_unique | primary key unique and complete |
| pass | dim_process | not_null | no nulls |
| pass | dim_process | valid_range | rate_per_hour within [1, None] |
| pass | dim_family | primary_key_unique | primary key unique and complete |
| pass | dim_family | not_null | no nulls |
| pass | dim_family | foreign_key_valid | process_id fully resolves |
| pass | dim_characteristic | primary_key_unique | primary key unique and complete |
| pass | dim_characteristic | not_null | no nulls |
| pass | dim_characteristic | foreign_key_valid | family_id fully resolves |
| pass | dim_characteristic | valid_range | subgroup_size within [1, 25] |
| pass | dim_characteristic | valid_range | subgroups_per_batch within [1, 5] |
| pass | dim_characteristic | allowed_values | data_type uses allowed values |
| pass | dim_process_parameter | primary_key_unique | primary key unique and complete |
| pass | dim_process_parameter | not_null | no nulls |
| pass | dim_process_parameter | chronological_order | window_low <= window_high |
| pass | dim_machine | primary_key_unique | primary key unique and complete |
| pass | dim_machine | not_null | no nulls |
| pass | dim_machine | foreign_key_valid | process_id fully resolves |
| pass | dim_machine | valid_range | install_year within [1990, 2025] |
| pass | dim_product | primary_key_unique | primary key unique and complete |
| pass | dim_product | not_null | no nulls |
| pass | dim_product | foreign_key_valid | family_id fully resolves |
| pass | dim_product | valid_range | unit_cost within [0.01, None] |
| pass | specification | primary_key_unique | primary key unique and complete |
| pass | specification | not_null | no nulls |
| pass | specification | foreign_key_valid | product_id fully resolves |
| pass | specification | foreign_key_valid | characteristic_id fully resolves |
| pass | specification | valid_range | usl within [0.0, None] |
| pass | production_batch | primary_key_unique | primary key unique and complete |
| pass | production_batch | not_null | no nulls |
| pass | production_batch | foreign_key_valid | product_id fully resolves |
| pass | production_batch | foreign_key_valid | machine_id fully resolves |
| pass | production_batch | valid_range | quantity_produced within [1, 10000] |
| pass | production_batch | chronological_order | start_ts <= end_ts |
| pass | production_batch | allowed_values | shift uses allowed values |
| pass | parameter_reading | primary_key_unique | primary key unique and complete |
| pass | parameter_reading | not_null | no nulls |
| pass | parameter_reading | foreign_key_valid | batch_id fully resolves |
| pass | parameter_reading | foreign_key_valid | parameter_id fully resolves |
| pass | measurement | primary_key_unique | primary key unique and complete |
| pass | measurement | not_null | no nulls |
| pass | measurement | foreign_key_valid | batch_id fully resolves |
| pass | measurement | foreign_key_valid | characteristic_id fully resolves |
| pass | measurement | valid_range | subgroup_no within [1, 5] |
| pass | measurement | valid_range | sample_no within [1, 25] |
| pass | inspection | primary_key_unique | primary key unique and complete |
| pass | inspection | not_null | no nulls |
| pass | inspection | foreign_key_valid | batch_id fully resolves |
| pass | inspection | valid_range | units_defective within [0, None] |
| pass | inspection | valid_range | units_passed within [0, None] |
| pass | inspection | allowed_values | inspection_type uses allowed values |
| pass | defect_event | primary_key_unique | primary key unique and complete |
| pass | defect_event | not_null | no nulls |
| pass | defect_event | foreign_key_valid | batch_id fully resolves |
| pass | defect_event | foreign_key_valid | inspection_id fully resolves |
| pass | defect_event | foreign_key_valid | characteristic_id fully resolves |
| pass | defect_event | valid_range | units_affected within [1, None] |
| pass | defect_event | valid_range | units_scrapped within [0, None] |
| pass | defect_event | valid_range | units_reworked within [0, None] |
| pass | defect_event | valid_range | units_returned within [0, None] |
| pass | defect_event | allowed_values | defect_type uses allowed values |
| pass | defect_event | allowed_values | detected_stage uses allowed values |
| pass | defect_event | allowed_values | root_cause uses allowed values |
| pass | calibration_event | primary_key_unique | primary key unique and complete |
| pass | calibration_event | not_null | no nulls |
| pass | calibration_event | foreign_key_valid | machine_id fully resolves |
| pass | calibration_event | allowed_values | result uses allowed values |
| pass | specification | specification_complete | one specification per product and characteristic of its family; LSL < target < USL, one-sided limits have only a USL |
| pass | production_batch | batch_on_capable_machine | every batch runs on a machine of its product family's process |
| pass | production_batch | batches_do_not_overlap | a machine runs one batch at a time |
| pass | production_batch | batches_in_window | every batch starts and ends inside the window |
| pass | parameter_reading | parameters_per_batch | every batch has one reading per parameter inside its window |
| pass | measurement | measurement_characteristic_of_product | every measurement is of a characteristic of the batch's product |
| pass | measurement | measurement_during_batch | every measurement is taken while its batch runs |
| pass | measurement | measurement_follows_plan | every batch has the planned subgroups of every characteristic, each of the planned size |
| pass | measurement | one_sided_values_non_negative | form errors (one-sided characteristics) are never negative |
| pass | inspection | inspection_per_batch | one final inspection per batch, after the batch, of every unit; passed + defective = inspected |
| pass | defect_event | defect_chain_valid | every defect points to its batch's inspection (final) or none (customer), and the batch to a machine of its product's process |
| pass | defect_event | defect_after_production | every defect is found after its batch ends |
| pass | defect_event | dimensional_defect_has_characteristic | dimensional defects, and only they, name a characteristic of the batch's product |
| pass | defect_event | defect_units_add_up | affected = scrapped + reworked + returned; customer events are returns only |
| pass | inspection | inspection_reconciles_defects | units defective at final inspection = units of the batch's final-inspection defects |
| pass | defect_event | defects_within_batch_size | a batch never has more defective units than it produced |
| pass | calibration_event | calibration_consistent | adjusted exactly when the as-found error exceeds the threshold; each due date follows the previous calibration |
| pass | measurement | measurement_volume | 480,000 rows against a target of 500,000 (tolerance 10%) |
| pass | defect_event | defect_volume | 15,850 rows against a target of 15,000 (tolerance 25%) |
| pass | gt_special_cause | primary_key_unique | primary key unique and complete |
| pass | gt_special_cause | not_null | no nulls |
| pass | gt_special_cause | chronological_order | start_ts <= end_ts |
| pass | gt_special_cause | allowed_values | cause_class uses allowed values |
| pass | gt_batch_truth | primary_key_unique | primary key unique and complete |
| pass | gt_batch_truth | not_null | no nulls |
| pass | gt_batch_truth | valid_range | escaped_units within [0, None] |
| pass | gt_batch_truth | valid_range | unreported_escapes within [0, None] |
| pass | gt_batch_label | labels_point_to_batches | every label names an existing batch and cause |
| pass | gt_special_cause | causes_in_phase_two | special causes start after the Phase I baseline |
| pass | tables | no_label_columns_in_tables | no published table holds a label or truth column |
| pass | batch_quality | batch_quality_reconciles | one row per batch; units and dispositions equal the raw tables; COPQ = scrap + rework + external to the cent |
| pass | control_limit | control_and_spec_limits_apart | control limits hold no specification column and specifications no control-limit column |
| pass | control_limit | control_limits_ordered | two charts per stream with LCL < CL < UCL (dispersion LCL >= 0) |
| pass | spc_stream | chart_follows_decision_table | every stream's chart follows the decision table (n = 1 I-MR, 2 to 9 X-bar R, 10+ X-bar S) |
| pass | spc_point | spc_points_complete | one point per subgroup; signals only on monitored Phase II points |
| pass | spc_signal | signals_match_points | one signal row per fired rule on a point |
| pass | attribute_point | attribute_points_complete | one attribute point per inspected batch |
| pass | batch_features | features_without_labels | association features hold no label or truth column |
