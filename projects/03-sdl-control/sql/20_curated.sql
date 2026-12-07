-- Curated layer. data_origin = analytical_estimate (derived from synthetic facts).
-- Grain and flags follow docs/kpi_definitions.md. KPIs are ratios of sums over these tables.

-- One row per PO line. in_scope: attributed (by promised date) to the window. An unreceived line
-- past its promised date is not on time and not in full (received_qty is 0).
CREATE OR REPLACE TABLE po_line_fact AS
SELECT l.po_id, l.line_no, l.sku_id, l.supplier_id, l.warehouse_id, l.category, l.abc_class,
       l.po_date, l.promised_date, l.received_date,
       strftime(l.promised_date, '%Y-%m') AS year_month,
       l.ordered_qty, l.received_qty, l.unit_cost, l.pipeline_at_start,
       (l.promised_date BETWEEN k.window_start AND k.window_end) AS in_scope,
       (l.received_date IS NOT NULL) AS is_received,
       date_diff('day', l.po_date, l.received_date) AS lead_time_days,
       date_diff('day', l.po_date, l.promised_date) AS promised_lead_days,
       date_diff('day', l.po_date, l.received_date) - date_diff('day', l.po_date, l.promised_date) AS lead_gap_days,
       COALESCE(l.received_date <= l.promised_date + CAST(k.on_time_tolerance_days AS INTEGER), FALSE) AS is_on_time,
       (l.received_qty >= l.ordered_qty * (1 - k.in_full_tolerance)) AS is_in_full,
       LEAST(l.received_qty, l.ordered_qty) AS qty_within_order,
       COALESCE(date_diff('day', l.received_date, l.promised_date) > 7, FALSE) AS is_early
FROM stg_po_line l CROSS JOIN kpi_params k;

ALTER TABLE po_line_fact ADD COLUMN is_otif BOOLEAN;
UPDATE po_line_fact SET is_otif = is_on_time AND is_in_full;

-- One row per shipment. Delay = arrival - planned arrival (days); delayed when more than 1.
CREATE OR REPLACE TABLE shipment_fact AS
SELECT s.shipment_id, s.po_id, s.supplier_id, s.warehouse_id, s.carrier_mode,
       s.departure_date, s.planned_arrival_date, s.arrival_date,
       strftime(s.arrival_date, '%Y-%m') AS year_month,
       (s.arrival_date IS NOT NULL) AS is_arrived,
       date_diff('day', s.ready_date, s.departure_date) AS supplier_delay_days,
       date_diff('day', s.planned_arrival_date, s.arrival_date) AS transit_delay_days,
       COALESCE(date_diff('day', s.planned_arrival_date, s.arrival_date) > 1, FALSE) AS is_delayed,
       (s.n_exception > 0) AS has_exception
FROM stg_shipment s;

-- One row per outbound order line.
CREATE OR REPLACE TABLE sales_line_fact AS
SELECT l.sales_order_id, l.line_no, l.sku_id, l.warehouse_id, l.supplier_id, l.category, l.abc_class,
       l.requested_date, strftime(l.requested_date, '%Y-%m') AS year_month,
       l.ordered_qty, l.filled_qty, l.backordered_qty, l.cancelled_qty, l.cleared_qty,
       (l.filled_qty = l.ordered_qty) AS is_line_filled
FROM stg_sales_line l;

-- One row per SKU and week (snapshot at the end of the week, Sunday), dense over all weeks.
-- COGS units = first-pass fills of the week + backorders cleared in the week.
CREATE OR REPLACE TABLE sku_dc_week AS
WITH demand AS (
  SELECT sku_id, week_key, ordered_qty, filled_qty_first_pass, stockout_days
  FROM raw_demand_history
), cleared AS (
  SELECT m.sku_id, c.week_key, SUM(-m.qty) AS cleared_qty
  FROM raw_inventory_ledger m
  JOIN raw_dim_calendar c ON CAST(m.movement_date AS DATE) = CAST(c.date AS DATE)
  WHERE m.movement_type = 'issue_backorder'
  GROUP BY m.sku_id, c.week_key
), base AS (
  SELECT s.*, ROW_NUMBER() OVER (PARTITION BY s.sku_id ORDER BY s.week_key) AS week_no,
         COALESCE(d.ordered_qty, 0) AS ordered_qty,
         COALESCE(d.filled_qty_first_pass, 0) AS filled_qty,
         COALESCE(d.stockout_days, 0) AS stockout_days,
         (d.sku_id IS NOT NULL) AS is_live,
         COALESCE(c.cleared_qty, 0) AS cleared_qty
  FROM stg_snapshot s
  LEFT JOIN demand d USING (sku_id, week_key)
  LEFT JOIN cleared c USING (sku_id, week_key)
)
SELECT sku_id, warehouse_id, supplier_id, category, abc_class, week_key, week_no, snapshot_date,
       strftime(snapshot_date, '%Y-%m') AS year_month,
       on_hand_qty, on_order_qty, backorder_qty, unit_cost,
       on_hand_qty * unit_cost AS on_hand_value,
       ordered_qty, filled_qty, cleared_qty, (filled_qty + cleared_qty) AS cogs_qty,
       (filled_qty + cleared_qty) * unit_cost AS cogs_value,
       stockout_days, is_live,
       SUM(ordered_qty) OVER (PARTITION BY sku_id ORDER BY week_key ROWS BETWEEN 3 PRECEDING AND CURRENT ROW) AS demand_28d,
       (week_no >= 4) AS has_full_trailing
FROM base;
