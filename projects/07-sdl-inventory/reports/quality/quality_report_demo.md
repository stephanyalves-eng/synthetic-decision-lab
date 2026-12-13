# Data quality report: 07-sdl-inventory

**Status:** PASS  
**Checks:** 87  **Errors:** 0  **Warnings:** 0

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_period | primary_key_unique | primary key unique and complete |
| pass | dim_period | not_null | no nulls |
| pass | dim_period | valid_range | month within [1, 12] |
| pass | dim_period | valid_range | quarter within [1, 4] |
| pass | dim_period | chronological_order | period_start <= period_end |
| pass | dim_warehouse | primary_key_unique | primary key unique and complete |
| pass | dim_warehouse | not_null | no nulls |
| pass | dim_category | primary_key_unique | primary key unique and complete |
| pass | dim_category | not_null | no nulls |
| pass | dim_category | valid_range | holding_rate within [0.0, 1.0] |
| pass | dim_category | valid_range | markup within [0.0, 5.0] |
| pass | dim_service_policy | primary_key_unique | primary key unique and complete |
| pass | dim_service_policy | not_null | no nulls |
| pass | dim_service_policy | valid_range | target_fill_rate within [0.5, 1.0] |
| pass | dim_supplier | primary_key_unique | primary key unique and complete |
| pass | dim_supplier | not_null | no nulls |
| pass | dim_supplier | valid_range | quoted_lead_time_days within [1, 120] |
| pass | dim_supplier | valid_range | order_cost within [0.0, None] |
| pass | dim_sku | primary_key_unique | primary key unique and complete |
| pass | dim_sku | not_null | no nulls |
| pass | dim_sku | foreign_key_valid | category_id fully resolves |
| pass | dim_sku | foreign_key_valid | supplier_id fully resolves |
| pass | dim_sku | foreign_key_valid | policy_id fully resolves |
| pass | dim_sku | valid_range | unit_cost within [0.01, None] |
| pass | dim_sku | valid_range | order_multiple within [1, None] |
| pass | dim_sku | valid_range | moq_units within [1, None] |
| pass | dim_sku | chronological_order | launch_date <= discontinued_date |
| pass | dim_position | primary_key_unique | primary key unique and complete |
| pass | dim_position | not_null | no nulls |
| pass | dim_position | foreign_key_valid | sku_id fully resolves |
| pass | dim_position | foreign_key_valid | warehouse_id fully resolves |
| pass | policy_parameter | primary_key_unique | primary key unique and complete |
| pass | policy_parameter | not_null | no nulls |
| pass | policy_parameter | foreign_key_valid | position_id fully resolves |
| pass | policy_parameter | valid_range | reorder_point within [0, None] |
| pass | policy_parameter | valid_range | order_quantity within [1, None] |
| pass | demand_history | primary_key_unique | primary key unique and complete |
| pass | demand_history | not_null | no nulls |
| pass | demand_history | foreign_key_valid | position_id fully resolves |
| pass | demand_history | valid_range | units_demanded within [0, None] |
| pass | demand_history | valid_range | units_fulfilled within [0, None] |
| pass | inventory_position | primary_key_unique | primary key unique and complete |
| pass | inventory_position | not_null | no nulls |
| pass | inventory_position | foreign_key_valid | position_id fully resolves |
| pass | inventory_position | valid_range | on_hand_end within [0, None] |
| pass | inventory_position | valid_range | on_hand_avg within [0, None] |
| pass | inventory_position | valid_range | on_order_end within [0, None] |
| pass | inventory_position | valid_range | stockout_days within [0, 7] |
| pass | replenishment_order | primary_key_unique | primary key unique and complete |
| pass | replenishment_order | not_null | no nulls |
| pass | replenishment_order | foreign_key_valid | position_id fully resolves |
| pass | replenishment_order | foreign_key_valid | supplier_id fully resolves |
| pass | replenishment_order | valid_range | qty_ordered within [1, None] |
| pass | replenishment_order | valid_range | qty_received within [0, None] |
| pass | replenishment_order | valid_range | unit_cost_paid within [0.0, None] |
| pass | replenishment_order | chronological_order | order_date <= promised_date |
| pass | replenishment_order | chronological_order | order_date <= receipt_date |
| pass | replenishment_order | allowed_values | status uses allowed values |
| pass | gt_event | primary_key_unique | primary key unique and complete |
| pass | gt_event | not_null | no nulls |
| pass | gt_event | allowed_values | event_type uses allowed values |
| pass | gt_position_truth | primary_key_unique | primary key unique and complete |
| pass | gt_position_truth | not_null | no nulls |
| pass | gt_supplier_truth | primary_key_unique | primary key unique and complete |
| pass | gt_supplier_truth | not_null | no nulls |
| pass | inventory_position | demand_and_stock_same_weeks | demand and stock snapshots cover the same position-weeks |
| pass | demand_history | fulfilled_within_demand | no more units fulfilled than demanded |
| pass | inventory_position | stock_never_negative | on-hand and on-order are never negative (lost sales are not backordered) |
| pass | inventory_position | stock_balance_week_to_week | closing stock = opening stock + received - fulfilled in every week |
| pass | replenishment_order | receipts_reconcile_with_orders | units received in the stock snapshots equal the received order quantities (positions stocked from week 1) |
| pass | replenishment_order | orders_respect_moq | every order is at least the SKU's MOQ |
| pass | replenishment_order | orders_respect_pack_size | every order is a multiple of the SKU's pack size |
| pass | dim_sku | moq_is_multiple_of_pack | every MOQ is a multiple of its pack size |
| pass | policy_parameter | policy_quantity_respects_moq | the legacy order quantity is never below the MOQ |
| pass | replenishment_order | order_status_consistent | only received orders have a receipt date and quantity, never above the ordered quantity |
| pass | demand_history | history_starts_at_launch | a position's history starts in its stocking_start week |
| pass | demand_history | demand_observation_target | 539,705 rows against a target of 500,000 (tolerance 25%) |
| pass | dim_sku | sku_target | 5,000 rows against a target of 5,000 (tolerance 0%) |
| pass | ground_truth | no_label_in_published_tables | no published table has a label or truth column |
| pass | ground_truth | tables_and_truth_disjoint | published tables and ground-truth tables share no name |
| pass | gt_event | events_present | every event class has at least one labelled event |
| pass | gt_supplier_truth | true_lead_times_finite | true lead-time means are finite |
| pass | position_week | position_week_reconciles | position_week has the rows and unit totals of demand_history and inventory_position |
| pass | order_fact | order_fact_reconciles | order_fact has the rows and quantities of replenishment_order |
| pass | position_segment | segment_covers_every_position | every position has exactly one ABC and one XYZ class |
| pass | position_week | exposure_within_inventory | excess plus slow-moving value never exceeds the inventory value of the row |
| pass | position_week | features_without_labels | the curated fact holds no label or truth column |
