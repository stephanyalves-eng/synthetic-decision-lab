-- SDL Inventory staging: typed, joined views of the raw tables. Ground truth is never registered.
CREATE OR REPLACE VIEW stg_position AS
SELECT p.position_id, p.sku_id, p.warehouse_id, p.stocking_start,
       s.category_id, s.supplier_id, s.policy_id, s.unit_cost, s.unit_price, s.moq_units,
       s.order_multiple, c.holding_rate
FROM raw_dim_position p
JOIN raw_dim_sku s ON s.sku_id = p.sku_id
JOIN raw_dim_category c ON c.category_id = s.category_id;

CREATE OR REPLACE VIEW stg_week AS
SELECT d.position_id, d.week_start,
       CAST(strftime(d.week_start, '%Y%m') AS INTEGER) AS period_key,
       d.units_demanded, d.units_fulfilled, d.units_demanded - d.units_fulfilled AS units_lost,
       i.on_hand_end, i.on_hand_avg, i.on_order_end, i.units_received, i.stockout_days
FROM raw_demand_history d
JOIN raw_inventory_position i ON i.position_id = d.position_id AND i.week_start = d.week_start;
