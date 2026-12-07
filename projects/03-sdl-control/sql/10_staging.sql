-- Staging: typed, joined views over the raw tables registered as raw_<table>.
-- Synthetic data only. Dates are calendar days, no time zones. kpi_params is a one-row table with
-- the business-rule parameters from config.yaml (tolerances and the window).

CREATE OR REPLACE VIEW stg_po_line AS
SELECT l.po_id, l.line_no, l.sku_id, p.supplier_id, p.warehouse_id, k.category, k.abc_class,
       CAST(p.po_date AS DATE) AS po_date,
       CAST(l.promised_date AS DATE) AS promised_date,
       CAST(l.received_date AS DATE) AS received_date,
       CAST(l.ordered_qty AS BIGINT) AS ordered_qty,
       CAST(l.received_qty AS BIGINT) AS received_qty,
       l.unit_cost, p.pipeline_at_start
FROM raw_purchase_order_line l
JOIN raw_purchase_order p USING (po_id)
JOIN raw_dim_sku k USING (sku_id);

CREATE OR REPLACE VIEW stg_shipment AS
SELECT s.shipment_id, s.po_id, p.supplier_id, p.warehouse_id, s.carrier_mode,
       CAST(s.ready_date AS DATE) AS ready_date,
       CAST(s.departure_date AS DATE) AS departure_date,
       CAST(s.planned_arrival_date AS DATE) AS planned_arrival_date,
       CAST(s.arrival_date AS DATE) AS arrival_date,
       s.planned_transit_days, s.dock_lag_days,
       COALESCE(e.n_delay, 0) AS n_delay,
       COALESCE(e.n_exception, 0) AS n_exception
FROM raw_shipment s
JOIN raw_purchase_order p USING (po_id)
LEFT JOIN (
  SELECT shipment_id,
         COUNT(*) FILTER (WHERE event_type = 'delay') AS n_delay,
         COUNT(*) FILTER (WHERE event_type IN ('delay', 'customs_hold', 'damage', 'reroute')) AS n_exception
  FROM raw_shipment_event GROUP BY shipment_id
) e USING (shipment_id);

CREATE OR REPLACE VIEW stg_sales_line AS
SELECT l.sales_order_id, l.line_no, l.sku_id, o.warehouse_id, k.category, k.abc_class,
       k.primary_supplier_id AS supplier_id, k.unit_cost,
       CAST(l.requested_date AS DATE) AS requested_date,
       CAST(l.ordered_qty AS BIGINT) AS ordered_qty,
       CAST(l.filled_qty_first_pass AS BIGINT) AS filled_qty,
       CAST(l.backordered_qty AS BIGINT) AS backordered_qty,
       CAST(l.cancelled_qty AS BIGINT) AS cancelled_qty,
       CAST(l.cleared_backorder_qty AS BIGINT) AS cleared_qty
FROM raw_sales_order_line l
JOIN raw_sales_order o USING (sales_order_id)
JOIN raw_dim_sku k USING (sku_id);

CREATE OR REPLACE VIEW stg_snapshot AS
SELECT s.sku_id, s.warehouse_id, s.week_key, CAST(s.snapshot_date AS DATE) AS snapshot_date,
       CAST(s.on_hand_qty AS BIGINT) AS on_hand_qty, CAST(s.on_order_qty AS BIGINT) AS on_order_qty,
       CAST(s.backorder_qty AS BIGINT) AS backorder_qty, s.unit_cost,
       k.category, k.abc_class, k.primary_supplier_id AS supplier_id
FROM raw_inventory_snapshot s JOIN raw_dim_sku k USING (sku_id);

CREATE OR REPLACE VIEW stg_week AS
SELECT DISTINCT week_key, week_start FROM raw_dim_calendar;
