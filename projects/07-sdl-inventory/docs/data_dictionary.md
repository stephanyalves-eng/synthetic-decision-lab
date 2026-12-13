# SDL Inventory: data dictionary

Synthetic data. Column lists are read from the dev build; the demo build has the same columns. Money is in currency units (CU). `data_origin` separates synthetic facts (no column), analytical estimates (`analytical_estimate`) and scenarios (`scenario`).

## Raw tables (`data/raw`)

### `dim_period`

Month.

| Column | Type |
|---|---|
| `period_key` | int64 |
| `year` | int64 |
| `quarter` | int64 |
| `month` | int64 |
| `month_label` | str |
| `period_start` | datetime64[us] |
| `period_end` | datetime64[us] |

### `dim_warehouse`

Warehouse.

| Column | Type |
|---|---|
| `warehouse_id` | int64 |
| `warehouse_name` | str |
| `region` | str |

### `dim_category`

Product category (cost, line size, pack, season and holding-rate assumptions).

| Column | Type |
|---|---|
| `category_id` | int64 |
| `category_name` | str |
| `holding_rate` | float64 |
| `markup` | float64 |

### `dim_service_policy`

Service policy with its fill-rate target.

| Column | Type |
|---|---|
| `policy_id` | int64 |
| `policy_name` | str |
| `target_fill_rate` | float64 |

### `dim_supplier`

Supplier with quoted lead time, order cost and payment terms.

| Column | Type |
|---|---|
| `supplier_id` | int64 |
| `supplier_name` | str |
| `quoted_lead_time_days` | int64 |
| `order_cost` | float64 |
| `payment_terms_days` | int64 |

### `dim_sku`

SKU: category, supplier, service policy, standard cost and price, pack size and MOQ, lifecycle dates.

| Column | Type |
|---|---|
| `sku_id` | int64 |
| `sku_code` | str |
| `sku_name` | str |
| `category_id` | int64 |
| `supplier_id` | int64 |
| `policy_id` | int64 |
| `unit_cost` | float64 |
| `unit_price` | float64 |
| `order_multiple` | int64 |
| `moq_units` | int64 |
| `launch_date` | datetime64[us] |
| `discontinued_date` | datetime64[us] |

### `dim_position`

SKU stocked at a warehouse.

| Column | Type |
|---|---|
| `position_id` | int64 |
| `sku_id` | int64 |
| `warehouse_id` | int64 |
| `stocking_start` | datetime64[us] |

### `policy_parameter`

Legacy reorder point and order quantity in force from a date.

| Column | Type |
|---|---|
| `position_id` | int64 |
| `effective_date` | datetime64[us] |
| `reorder_point` | int64 |
| `order_quantity` | int64 |

### `demand_history`

Position x active week: units demanded and fulfilled (lost sales are not backordered).

| Column | Type |
|---|---|
| `position_id` | int64 |
| `week_start` | datetime64[us] |
| `units_demanded` | int64 |
| `units_fulfilled` | int64 |

### `inventory_position`

Position x active week: on-hand end and average, on-order, units received, stockout days.

| Column | Type |
|---|---|
| `position_id` | int64 |
| `week_start` | datetime64[us] |
| `on_hand_end` | int64 |
| `on_hand_avg` | float64 |
| `on_order_end` | int64 |
| `units_received` | int64 |
| `stockout_days` | int64 |

### `replenishment_order`

One replenishment order: promised and actual dates, quantities, price paid, status.

| Column | Type |
|---|---|
| `order_id` | int64 |
| `position_id` | int64 |
| `supplier_id` | int64 |
| `order_date` | datetime64[us] |
| `promised_date` | datetime64[us] |
| `receipt_date` | datetime64[us] |
| `qty_ordered` | int64 |
| `qty_received` | int64 |
| `unit_cost_paid` | float64 |
| `status` | str |

## Ground truth (`data/ground_truth`, evaluation only, never a feature)

### `gt_event`

Planted events (obsolescence, demand spike, supplier degradation).

| Column | Type |
|---|---|
| `event_id` | int64 |
| `event_type` | str |
| `entity` | str |
| `entity_id` | int64 |
| `start_week` | int64 |
| `end_week` | int64 |
| `magnitude` | float64 |
| `start_date` | datetime64[us] |
| `end_date` | datetime64[us] |

### `gt_position_truth`

True 2025 weekly demand and obsolescence start per position.

| Column | Type |
|---|---|
| `position_id` | int64 |
| `true_weekly_demand_2025` | float64 |
| `true_line_quantity` | float64 |
| `obsolescence_start_week` | int64 |

### `gt_supplier_truth`

True lead-time mean and dispersion per supplier.

| Column | Type |
|---|---|
| `supplier_id` | int64 |
| `true_lead_time_mean` | float64 |
| `true_lead_time_cv` | float64 |
| `true_short_ship_prob` | float64 |
| `degradation_start_week` | int64 |
| `degradation_factor` | float64 |

## Curated and analytical tables (`data/curated`)

### `position_week`

Position x active week with every value the KPIs sum (values at standard cost, excess, slow-moving, carrying cost, segment).

| Column | Type |
|---|---|
| `position_id` | int64 |
| `sku_id` | int64 |
| `warehouse_id` | int64 |
| `category_id` | int64 |
| `supplier_id` | int64 |
| `policy_id` | int64 |
| `week_start` | datetime64[us] |
| `period_key` | int32 |
| `units_demanded` | int64 |
| `units_fulfilled` | int64 |
| `units_lost` | int64 |
| `on_hand_end` | int64 |
| `on_hand_avg` | float64 |
| `on_order_end` | int64 |
| `units_received` | int64 |
| `stockout_days` | int64 |
| `unit_cost` | float64 |
| `end_inventory_value` | float64 |
| `avg_inventory_value` | float64 |
| `consumption_cost` | float64 |
| `lost_margin` | float64 |
| `stockout_week` | int32 |
| `excess_units` | float64 |
| `excess_value` | float64 |
| `slow_moving_flag` | int32 |
| `slow_moving_value` | float64 |
| `carrying_cost` | float64 |
| `abc_class` | str |
| `xyz_class` | str |
| `segment_id` | str |

### `order_fact`

Order with lead time, delay, on-time, in-full and OTIF flags, order cost, spend and price variance.

| Column | Type |
|---|---|
| `order_id` | int64 |
| `position_id` | int64 |
| `sku_id` | int64 |
| `warehouse_id` | int64 |
| `category_id` | int64 |
| `supplier_id` | int64 |
| `policy_id` | int64 |
| `order_date` | datetime64[us] |
| `period_key` | int32 |
| `promised_date` | datetime64[us] |
| `receipt_date` | datetime64[us] |
| `qty_ordered` | int64 |
| `qty_received` | int64 |
| `unit_cost_paid` | float64 |
| `status` | str |
| `received_flag` | int32 |
| `lead_time_days` | Int64 |
| `promised_days` | int64 |
| `delay_days` | Int64 |
| `on_time_flag` | int32 |
| `in_full_flag` | int32 |
| `otif_flag` | int32 |
| `order_cost` | float64 |
| `spend` | float64 |
| `price_variance` | float64 |
| `moq_ok` | int32 |
| `abc_class` | str |
| `xyz_class` | str |
| `segment_id` | str |

### `position_segment`

ABC and XYZ class of each position over the last 52 weeks.

| Column | Type |
|---|---|
| `position_id` | int64 |
| `demand_value` | float64 |
| `demand_units` | float64 |
| `weeks_in_window` | int64 |
| `mean_demand` | float64 |
| `sd_demand` | float64 |
| `cv_demand` | float64 |
| `cum_share_before` | float64 |
| `abc_class` | str |
| `xyz_class` | str |

### `position_dim`

Position labels for Power BI.

| Column | Type |
|---|---|
| `position_id` | int64 |
| `sku_code` | str |
| `sku_name` | str |
| `position_label` | str |

### `demand_forecast`

Planning forecast by position (analytical estimate).

| Column | Type |
|---|---|
| `position_id` | int64 |
| `demand_class` | str |
| `method` | str |
| `alpha` | float64 |
| `adi` | float64 |
| `cv2` | float64 |
| `forecast_weekly` | float64 |
| `error_sd_weekly` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `forecast_evaluation`

Holdout WAPE and bias by method and class (analytical estimate).

| Column | Type |
|---|---|
| `method` | str |
| `demand_class` | str |
| `positions` | int64 |
| `position_weeks` | int64 |
| `wape` | float64 |
| `bias` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `supplier_lead_time`

Supplier lead-time mean, sd and short-shipment estimates from history (analytical estimate).

| Column | Type |
|---|---|
| `supplier_id` | int64 |
| `lead_time_mean_days` | float64 |
| `lead_time_sd_days` | float64 |
| `short_rate` | float64 |
| `short_fill` | float64 |
| `n_orders` | int64 |
| `source` | str |
| `data_origin` | str |
| `scenario_key` | str |

### `policy_recommendation`

Current against optimized reorder point, order quantity and safety stock per position (scenario).

| Column | Type |
|---|---|
| `position_id` | int64 |
| `sku_id` | int64 |
| `warehouse_id` | int64 |
| `category_id` | int64 |
| `supplier_id` | int64 |
| `abc_class` | str |
| `xyz_class` | str |
| `demand_class` | str |
| `target_fill_rate` | float64 |
| `unit_cost` | float64 |
| `forecast_weekly` | float64 |
| `lead_time_mean_days` | float64 |
| `lead_time_sd_days` | float64 |
| `current_rop` | int64 |
| `current_q` | int64 |
| `current_ss_units` | float64 |
| `rec_rop` | int64 |
| `rec_q` | int64 |
| `rec_ss_units` | float64 |
| `ss_delta_units` | float64 |
| `ss_delta_value` | float64 |
| `action` | str |
| `sim_fill_current` | float64 |
| `sim_fill_optimized` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `scenario_policy`

Policy parameters of each scenario (scenario).

| Column | Type |
|---|---|
| `position_id` | int64 |
| `reorder_point` | int64 |
| `order_quantity` | int64 |
| `target_fill_rate` | float64 |
| `scenario` | str |
| `safety_stock_units` | float64 |
| `safety_factor_z` | float64 |
| `sigma_lead_time_units` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `scenario_run`

Replication-level simulation results (scenario).

| Column | Type |
|---|---|
| `scenario` | str |
| `rep` | int64 |
| `segment` | str |
| `total_cost` | float64 |
| `holding_cost` | float64 |
| `ordering_cost` | float64 |
| `lost_margin` | float64 |
| `fill_rate` | float64 |
| `stockout_frequency` | float64 |
| `avg_inventory_value` | float64 |
| `orders` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `scenario_kpi`

Scenario x KPI mean, sd, p5, p95 (scenario).

| Column | Type |
|---|---|
| `scenario` | str |
| `kpi` | str |
| `mean` | float64 |
| `sd` | float64 |
| `p5` | float64 |
| `p95` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `scenario_delta`

Paired change against I1 with 95% interval (scenario).

| Column | Type |
|---|---|
| `scenario` | str |
| `kpi` | str |
| `mean_delta` | float64 |
| `ci_low` | float64 |
| `ci_high` | float64 |
| `share_better` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `scenario_segment`

Scenario x ABC class (scenario).

| Column | Type |
|---|---|
| `scenario` | str |
| `abc_class` | str |
| `avg_inventory_value` | float64 |
| `fill_rate` | float64 |
| `total_cost` | float64 |
| `stockout_frequency` | float64 |
| `holding_cost` | float64 |
| `lost_margin` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `scenario_service`

Scenario x service policy fill rate against target (scenario).

| Column | Type |
|---|---|
| `scenario` | str |
| `policy_id` | int64 |
| `target_fill_rate` | float64 |
| `simulated_fill_rate` | float64 |
| `demand_share_below_target` | float64 |
| `data_origin` | str |
| `scenario_key` | str |

### `scenario_frontier`

Cost against one fill-rate target for every position (scenario).

| Column | Type |
|---|---|
| `point_key` | str |
| `target_fill_rate` | float64 |
| `total_cost` | float64 |
| `holding_cost` | float64 |
| `ordering_cost` | float64 |
| `lost_margin` | float64 |
| `fill_rate` | float64 |
| `stockout_frequency` | float64 |
| `avg_inventory_value` | float64 |
| `orders` | float64 |
| `is_cost_minimum` | bool |
| `data_origin` | str |
| `scenario_key` | str |

### `savings_summary`

Theoretical (analytical estimate) and simulated (scenario) savings side by side.

| Column | Type |
|---|---|
| `scenario` | str |
| `basis` | str |
| `inventory_reduction` | float64 |
| `holding_saving` | float64 |
| `ordering_saving` | float64 |
| `lost_margin_saving` | float64 |
| `net_saving` | float64 |
| `net_ci_low` | float64 |
| `net_ci_high` | float64 |
| `data_origin` | str |
