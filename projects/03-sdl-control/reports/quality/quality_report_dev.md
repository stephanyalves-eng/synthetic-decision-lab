# Data quality report: 03-sdl-control

**Status:** PASS  
**Checks:** 118  **Errors:** 0  **Warnings:** 2

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_calendar | primary_key_unique | primary key unique and complete |
| pass | dim_warehouse | primary_key_unique | primary key unique and complete |
| pass | dim_warehouse | not_null | no nulls |
| pass | dim_supplier | primary_key_unique | primary key unique and complete |
| pass | dim_supplier | not_null | no nulls |
| pass | dim_supplier | valid_range | promised_lead_days within [1, None] |
| pass | dim_supplier | allowed_values | shipping_mode uses allowed values |
| pass | dim_supplier | allowed_values | supplier_size uses allowed values |
| pass | dim_sku | primary_key_unique | primary key unique and complete |
| pass | dim_sku | not_null | no nulls |
| pass | dim_sku | foreign_key_valid | primary_supplier_id fully resolves |
| pass | dim_sku | valid_range | unit_cost within [0.01, None] |
| pass | dim_sku | valid_range | unit_price within [0.01, None] |
| pass | dim_sku | allowed_values | abc_class uses allowed values |
| pass | dim_sku_dc | primary_key_unique | primary key unique and complete |
| pass | dim_sku_dc | foreign_key_valid | sku_id fully resolves |
| pass | dim_sku_dc | foreign_key_valid | warehouse_id fully resolves |
| pass | dim_sku_dc | valid_range | reorder_point_days within [0, None] |
| pass | dim_sku_dc | valid_range | safety_stock_days within [0, None] |
| pass | purchase_order | primary_key_unique | primary key unique and complete |
| pass | purchase_order | not_null | no nulls |
| pass | purchase_order | foreign_key_valid | supplier_id fully resolves |
| pass | purchase_order | foreign_key_valid | warehouse_id fully resolves |
| pass | purchase_order | valid_range | line_count within [1, None] |
| pass | purchase_order | chronological_order | po_date <= promised_date |
| pass | purchase_order | allowed_values | status uses allowed values |
| pass | purchase_order_line | primary_key_unique | primary key unique and complete |
| pass | purchase_order_line | not_null | no nulls |
| pass | purchase_order_line | foreign_key_valid | po_id fully resolves |
| pass | purchase_order_line | foreign_key_valid | sku_id fully resolves |
| pass | purchase_order_line | valid_range | ordered_qty within [1, None] |
| pass | purchase_order_line | valid_range | received_qty within [0, None] |
| pass | shipment | primary_key_unique | primary key unique and complete |
| pass | shipment | not_null | no nulls |
| pass | shipment | foreign_key_valid | po_id fully resolves |
| pass | shipment | valid_range | planned_transit_days within [1, None] |
| pass | shipment | valid_range | dock_lag_days within [0, 1] |
| pass | shipment | chronological_order | ready_date <= departure_date |
| pass | shipment | chronological_order | departure_date <= arrival_date |
| pass | shipment | allowed_values | carrier_mode uses allowed values |
| pass | shipment_event | primary_key_unique | primary key unique and complete |
| pass | shipment_event | not_null | no nulls |
| pass | shipment_event | foreign_key_valid | shipment_id fully resolves |
| pass | shipment_event | allowed_values | event_type uses allowed values |
| pass | sales_order | primary_key_unique | primary key unique and complete |
| pass | sales_order | not_null | no nulls |
| pass | sales_order | foreign_key_valid | warehouse_id fully resolves |
| pass | sales_order | valid_range | line_count within [1, None] |
| pass | sales_order | allowed_values | customer_segment uses allowed values |
| pass | sales_order_line | primary_key_unique | primary key unique and complete |
| pass | sales_order_line | not_null | no nulls |
| pass | sales_order_line | foreign_key_valid | sales_order_id fully resolves |
| pass | sales_order_line | foreign_key_valid | sku_id fully resolves |
| pass | sales_order_line | valid_range | ordered_qty within [1, None] |
| pass | sales_order_line | valid_range | filled_qty_first_pass within [0, None] |
| pass | sales_order_line | valid_range | backordered_qty within [0, None] |
| pass | sales_order_line | valid_range | cancelled_qty within [0, None] |
| pass | sales_order_line | valid_range | cleared_backorder_qty within [0, None] |
| pass | sales_order_line | chronological_order | requested_date <= backorder_cleared_date |
| pass | inventory_ledger | primary_key_unique | primary key unique and complete |
| pass | inventory_ledger | not_null | no nulls |
| pass | inventory_ledger | foreign_key_valid | sku_id fully resolves |
| pass | inventory_ledger | foreign_key_valid | warehouse_id fully resolves |
| pass | inventory_ledger | allowed_values | movement_type uses allowed values |
| pass | inventory_snapshot | primary_key_unique | primary key unique and complete |
| pass | inventory_snapshot | not_null | no nulls |
| pass | inventory_snapshot | foreign_key_valid | sku_id fully resolves |
| pass | inventory_snapshot | valid_range | on_hand_qty within [0, None] |
| pass | inventory_snapshot | valid_range | on_order_qty within [0, None] |
| pass | inventory_snapshot | valid_range | backorder_qty within [0, None] |
| pass | demand_history | primary_key_unique | primary key unique and complete |
| pass | demand_history | not_null | no nulls |
| pass | demand_history | foreign_key_valid | sku_id fully resolves |
| pass | demand_history | valid_range | ordered_qty within [0, None] |
| pass | demand_history | valid_range | stockout_days within [0, 7] |
| pass | purchase_order | po_line_count | line_count equals the number of lines of every PO |
| pass | purchase_order_line | po_line_promised_date | every line carries its PO's promised date |
| pass | sales_order | sales_line_count | line_count equals the number of lines of every sales order |
| pass | purchase_order_line | received_iff_quantity | a line has a received date exactly when it received quantity |
| pass | purchase_order_line | received_after_arrival | received date = arrival date + dock lag |
| pass | purchase_order_line | no_receipt_without_arrival | no line is received before its shipment arrived |
| pass | purchase_order | po_status | PO status follows its lines |
| pass | shipment | planned_arrival | planned arrival = departure + planned transit |
| pass | shipment_event | departed_event | a departed event exists exactly when the shipment departed |
| pass | shipment_event | arrived_event | an arrived event exists exactly when the shipment arrived |
| pass | shipment_event | delay_event_exact | delay events exist exactly for shipments more than 1 day late |
| pass | shipment_event | event_within_transit | exception events fall between departure and arrival |
| pass | sales_order_line | fill_backorder_cancel_identity | filled + backordered + cancelled = ordered on every line |
| pass | sales_order_line | cleared_within_backordered | cleared backorder never exceeds backordered quantity |
| pass | sales_order_line | backorder_clearance_date | a clearance date exists exactly for fully cleared backorders |
| pass | demand_history | demand_history_equals_sales | weekly demand equals the sum of sales order lines |
| pass | inventory_ledger | ledger_receipts | ledger receipts equal received quantities of the PO lines |
| pass | inventory_ledger | ledger_issues_first_pass | first-pass issues equal filled quantities |
| pass | inventory_ledger | ledger_issues_backorder | backorder issues equal cleared backorder quantities |
| pass | inventory_ledger | balance_never_negative | stock on hand never goes below zero |
| pass | inventory_snapshot | snapshot_reconciliation | opening + ledger movements = on-hand balance in every snapshot |
| pass | inventory_snapshot | snapshot_on_order | on-order quantity equals open PO lines at the snapshot date |
| pass | inventory_snapshot | snapshot_backorder | open backorder equals shortfall - cleared - cancelled at the snapshot date |
| pass | purchase_orders | volume_vs_target | 1,879 vs target 2,000 (+6.0%) |
| pass | logistics_events | volume_vs_target | 3,880 vs target 4,000 (+3.0%) |
| pass | demand_observations | volume_vs_target | 1,555 vs target 1,500 (+3.7%) |
| warn | sales_orders | volume_vs_target | 1,762 vs target 1,200, off by 46.8% (tolerance 10%) |
| warn | sales_order_lines | volume_vs_target | 4,723 vs target 4,000, off by 18.1% (tolerance 10%) |
| pass | po_line_fact | curated_reconciles | row counts reconcile (2,933) |
| pass | po_line_fact | curated_reconciles | ordered units reconcile (101,857) |
| pass | po_line_fact | curated_reconciles | received units reconcile (99,106) |
| pass | po_line_fact | curated_reconciles | received lines reconcile (2,854) |
| pass | shipment_fact | curated_reconciles | row counts reconcile (1,925) |
| pass | shipment_fact | curated_reconciles | arrived shipments reconcile (1,876) |
| pass | sales_line_fact | curated_reconciles | row counts reconcile (4,723) |
| pass | sales_line_fact | curated_reconciles | ordered units reconcile (99,049) |
| pass | sales_line_fact | curated_reconciles | filled units reconcile (93,246) |
| pass | sales_line_fact | curated_reconciles | backordered units reconcile (5,803) |
| pass | sales_line_fact | curated_reconciles | cancelled units reconcile (0) |
| pass | sku_dc_week | curated_reconciles | row counts reconcile (1,560) |
| pass | sku_dc_week | curated_reconciles | on-hand units reconcile (202,928) |
| pass | sku_dc_week | curated_reconciles | weekly demand units reconcile (99,049) |
| pass | sku_dc_week | curated_reconciles | COGS units (first-pass fills + cleared backorders) reconcile (99,049) |
