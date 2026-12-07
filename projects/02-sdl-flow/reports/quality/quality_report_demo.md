# Data quality report: 02-sdl-flow

**Status:** PASS  
**Checks:** 90  **Errors:** 0  **Warnings:** 0

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_calendar | primary_key_unique | primary key unique and complete |
| pass | dim_shift | primary_key_unique | primary key unique and complete |
| pass | dim_shift | not_null | no nulls |
| pass | dim_production_line | primary_key_unique | primary key unique and complete |
| pass | dim_production_line | not_null | no nulls |
| pass | dim_work_center | primary_key_unique | primary key unique and complete |
| pass | dim_work_center | not_null | no nulls |
| pass | dim_work_center | foreign_key_valid | line_id fully resolves |
| pass | dim_work_center | valid_range | operators_per_shift within [1, None] |
| pass | dim_work_center | valid_range | buffer_capacity_jobs within [1, None] |
| pass | dim_work_center | allowed_values | station_type uses allowed values |
| pass | dim_machine | primary_key_unique | primary key unique and complete |
| pass | dim_machine | not_null | no nulls |
| pass | dim_machine | foreign_key_valid | work_center_id fully resolves |
| pass | dim_machine | valid_range | nominal_cycle_factor within [1.0, None] |
| pass | dim_routing | primary_key_unique | primary key unique and complete |
| pass | dim_routing | not_null | no nulls |
| pass | dim_routing_step | primary_key_unique | primary key unique and complete |
| pass | dim_routing_step | not_null | no nulls |
| pass | dim_routing_step | foreign_key_valid | routing_id fully resolves |
| pass | dim_routing_step | allowed_values | station_type uses allowed values |
| pass | dim_product | primary_key_unique | primary key unique and complete |
| pass | dim_product | not_null | no nulls |
| pass | dim_product | foreign_key_valid | routing_id fully resolves |
| pass | dim_product | valid_range | ideal_ct_multiplier within [0.01, None] |
| pass | production_order | primary_key_unique | primary key unique and complete |
| pass | production_order | not_null | no nulls |
| pass | production_order | foreign_key_valid | product_id fully resolves |
| pass | production_order | foreign_key_valid | line_id fully resolves |
| pass | production_order | valid_range | planned_qty within [1, None] |
| pass | production_order | chronological_order | release_ts <= due_ts |
| pass | production_order | chronological_order | release_ts <= completed_ts |
| pass | production_order | allowed_values | status uses allowed values |
| pass | production_event | primary_key_unique | primary key unique and complete |
| pass | production_event | not_null | no nulls |
| pass | production_event | foreign_key_valid | order_id fully resolves |
| pass | production_event | foreign_key_valid | machine_id fully resolves |
| pass | production_event | foreign_key_valid | shift_id fully resolves |
| pass | production_event | valid_range | qty_in within [1, None] |
| pass | production_event | valid_range | qty_good within [0, None] |
| pass | production_event | valid_range | qty_scrap within [0, None] |
| pass | production_event | valid_range | setup_minutes within [0, None] |
| pass | production_event | valid_range | run_minutes within [0, None] |
| pass | production_event | valid_range | interruption_minutes within [0, None] |
| pass | production_event | chronological_order | ready_ts <= start_ts |
| pass | production_event | chronological_order | start_ts <= end_ts |
| pass | downtime_event | primary_key_unique | primary key unique and complete |
| pass | downtime_event | not_null | no nulls |
| pass | downtime_event | foreign_key_valid | machine_id fully resolves |
| pass | downtime_event | valid_range | duration_minutes within [0, None] |
| pass | downtime_event | chronological_order | start_ts <= end_ts |
| pass | downtime_event | allowed_values | category uses allowed values |
| pass | maintenance_event | primary_key_unique | primary key unique and complete |
| pass | maintenance_event | not_null | no nulls |
| pass | maintenance_event | foreign_key_valid | machine_id fully resolves |
| pass | maintenance_event | foreign_key_valid | downtime_id fully resolves |
| pass | maintenance_event | chronological_order | start_ts <= end_ts |
| pass | maintenance_event | allowed_values | type uses allowed values |
| pass | quality_inspection | primary_key_unique | primary key unique and complete |
| pass | quality_inspection | not_null | no nulls |
| pass | quality_inspection | foreign_key_valid | event_id fully resolves |
| pass | quality_inspection | valid_range | inspected_qty within [1, None] |
| pass | quality_inspection | valid_range | defect_qty within [0, None] |
| pass | production_event | qty_balance | good + scrap = quantity in |
| pass | production_event | station_reconciliation | quantity in of each step equals good quantity of the previous step |
| pass | production_event | release_quantity | first step receives the planned quantity |
| pass | production_event | routing_valid | every order follows its routing in order |
| pass | production_event | machine_on_order_line | events run on machines of the order's line |
| pass | production_event | step_chronology | a step never starts before the previous step ends |
| pass | production_event | machine_no_overlap | no machine runs two jobs at once |
| pass | production_event | job_time_partition | job span = setup + run + interruptions |
| pass | production_event | performance_not_above_one | no job runs faster than its ideal cycle time |
| pass | quality_inspection | defects_within_inspected | defects never exceed inspected quantity |
| pass | downtime_event | planned_flag | is_planned agrees with category |
| pass | downtime_event | flow_loss_has_no_equipment_cause | starved and blocked rows carry no equipment cause code |
| pass | downtime_event | downtime_no_overlap | downtime rows of a machine never overlap |
| pass | downtime_event | machine_time_partition | setup + run + downtime = scheduled time for every machine |
| pass | maintenance_event | maintenance_links_downtime | preventive events link to planned maintenance and corrective ones to failures |
| pass | maintenance_event | reconciliation | corrective maintenance vs failures reconciles |
| pass | machine_period | reconciliation | run minutes vs production events reconciles |
| pass | machine_period | reconciliation | setup minutes vs production events reconciles |
| pass | machine_period | reconciliation | good units vs production events reconciles |
| pass | machine_period | reconciliation | scrap units vs production events reconciles |
| pass | machine_period | reconciliation | failures vs downtime rows reconciles |
| pass | machine_period | reconciliation | scheduled minutes vs calendar reconciles |
| pass | order_flow | reconciliation | orders vs production_order reconciles |
| pass | line_day | reconciliation | units out vs order_flow reconciles |
| pass | machine_period | operating_time_not_negative | no machine-day has negative run time |
| pass | machine_period | planned_time_positive | planned production time is positive everywhere |
| pass | line_day | wip_not_negative | work in process is never negative |
