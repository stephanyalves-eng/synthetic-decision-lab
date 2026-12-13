-- SDL Inventory curated facts. `params` holds the cost and window parameters of config.yaml.
-- pw_core (becomes position_week in 30_segment.sql): one row per position and active week, with the values and flags the KPIs sum.
CREATE OR REPLACE TABLE pw_core AS
WITH win AS (
    SELECT w.*, p.sku_id, p.warehouse_id, p.category_id, p.supplier_id, p.policy_id,
           p.unit_cost, p.unit_price, p.moq_units, p.holding_rate,
           AVG(w.units_demanded) OVER (PARTITION BY w.position_id ORDER BY w.week_start
               ROWS BETWEEN 12 PRECEDING AND CURRENT ROW) AS avg_demand_13w,
           SUM(w.units_fulfilled) OVER (PARTITION BY w.position_id ORDER BY w.week_start
               ROWS BETWEEN 25 PRECEDING AND CURRENT ROW) AS fulfilled_26w,
           COUNT(*) OVER (PARTITION BY w.position_id ORDER BY w.week_start
               ROWS BETWEEN 25 PRECEDING AND CURRENT ROW) AS weeks_26w
    FROM stg_week w JOIN stg_position p ON p.position_id = w.position_id
), flagged AS (
    SELECT win.*,
           GREATEST(0.0, win.on_hand_end - GREATEST((SELECT excess_cover_weeks FROM params) * win.avg_demand_13w,
                                                    CAST(win.moq_units AS DOUBLE))) AS excess_units,
           (win.weeks_26w = (SELECT slow_window_weeks FROM params) AND win.on_hand_end > 0
            AND win.fulfilled_26w * (52.0 / (SELECT slow_window_weeks FROM params))
                < (SELECT slow_turnover_threshold FROM params) * win.on_hand_end) AS is_slow
    FROM win
)
SELECT position_id, sku_id, warehouse_id, category_id, supplier_id, policy_id,
       week_start, period_key, units_demanded, units_fulfilled, units_lost,
       on_hand_end, on_hand_avg, on_order_end, units_received, stockout_days,
       unit_cost, on_hand_end * unit_cost AS end_inventory_value,
       on_hand_avg * unit_cost AS avg_inventory_value,
       units_fulfilled * unit_cost AS consumption_cost,
       units_lost * (unit_price - unit_cost) AS lost_margin,
       CASE WHEN units_lost > 0 THEN 1 ELSE 0 END AS stockout_week,
       excess_units, excess_units * unit_cost AS excess_value,
       CASE WHEN is_slow THEN 1 ELSE 0 END AS slow_moving_flag,
       CASE WHEN is_slow THEN on_hand_end * unit_cost - excess_units * unit_cost ELSE 0.0 END AS slow_moving_value,
       on_hand_avg * unit_cost * (holding_rate + (SELECT capital_rate FROM params)) / 52.0 AS carrying_cost
FROM flagged;

-- order_fact: one row per replenishment order with its service flags and costs.
CREATE OR REPLACE TABLE of_core AS
SELECT o.order_id, o.position_id, p.sku_id, p.warehouse_id, p.category_id, o.supplier_id, p.policy_id,
       o.order_date, CAST(strftime(o.order_date, '%Y%m') AS INTEGER) AS period_key,
       o.promised_date, o.receipt_date, o.qty_ordered, o.qty_received, o.unit_cost_paid, o.status,
       CASE WHEN o.status = 'received' THEN 1 ELSE 0 END AS received_flag,
       CASE WHEN o.status = 'received' THEN DATE_DIFF('day', o.order_date, o.receipt_date) END AS lead_time_days,
       DATE_DIFF('day', o.order_date, o.promised_date) AS promised_days,
       CASE WHEN o.status = 'received' THEN DATE_DIFF('day', o.promised_date, o.receipt_date) END AS delay_days,
       CASE WHEN o.status = 'received' AND o.receipt_date <= o.promised_date THEN 1 ELSE 0 END AS on_time_flag,
       CASE WHEN o.status = 'received' AND o.qty_received >= o.qty_ordered THEN 1 ELSE 0 END AS in_full_flag,
       CASE WHEN o.status = 'received' AND o.receipt_date <= o.promised_date
                 AND o.qty_received >= o.qty_ordered THEN 1 ELSE 0 END AS otif_flag,
       s.order_cost,
       o.qty_received * o.unit_cost_paid AS spend,
       o.qty_received * (o.unit_cost_paid - p.unit_cost) AS price_variance,
       CASE WHEN o.qty_ordered >= p.moq_units AND o.qty_ordered % p.order_multiple = 0 THEN 1 ELSE 0 END AS moq_ok
FROM raw_replenishment_order o
JOIN stg_position p ON p.position_id = o.position_id
JOIN raw_dim_supplier s ON s.supplier_id = o.supplier_id;
