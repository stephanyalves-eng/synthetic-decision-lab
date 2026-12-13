-- ABC/XYZ segmentation of every position over the planning window (the last `window_weeks` weeks).
-- ABC: cumulative share of demand value (units demanded x unit cost); an item is A when the share
-- before it is under the first cut-off, B under the second, else C. XYZ: coefficient of variation
-- of weekly demand (population sd / mean): X below the first cut-off, Y below the second, else Z;
-- N when the position has fewer than `min_xyz_weeks` weeks in the window (too new to classify).
CREATE OR REPLACE TABLE position_segment AS
WITH win AS (
    SELECT w.position_id, w.units_demanded, w.unit_cost
    FROM pw_core w
    WHERE w.week_start > (SELECT MAX(week_start) FROM pw_core) - INTERVAL (7 * (SELECT window_weeks FROM params)) DAY
), agg AS (
    SELECT position_id, SUM(units_demanded * unit_cost) AS demand_value, SUM(units_demanded) AS demand_units,
           COUNT(*) AS weeks_in_window, AVG(units_demanded) AS mean_demand, STDDEV_POP(units_demanded) AS sd_demand
    FROM win GROUP BY position_id
), ranked AS (
    SELECT *, SUM(demand_value) OVER (ORDER BY demand_value DESC, position_id) - demand_value AS cum_before,
           SUM(demand_value) OVER () AS total_value
    FROM agg
)
SELECT p.position_id, COALESCE(r.demand_value, 0.0) AS demand_value, COALESCE(r.demand_units, 0) AS demand_units,
       COALESCE(r.weeks_in_window, 0) AS weeks_in_window, r.mean_demand, r.sd_demand,
       CASE WHEN r.mean_demand > 0 THEN r.sd_demand / r.mean_demand END AS cv_demand,
       r.cum_before / NULLIF(r.total_value, 0) AS cum_share_before,
       CASE WHEN r.position_id IS NULL THEN 'C'
            WHEN r.cum_before < (SELECT abc_a FROM params) * r.total_value THEN 'A'
            WHEN r.cum_before < (SELECT abc_b FROM params) * r.total_value THEN 'B' ELSE 'C' END AS abc_class,
       CASE WHEN r.position_id IS NULL OR r.weeks_in_window < (SELECT min_xyz_weeks FROM params) THEN 'N'
            WHEN r.mean_demand = 0 THEN 'Z'
            WHEN r.sd_demand / r.mean_demand < (SELECT xyz_x FROM params) THEN 'X'
            WHEN r.sd_demand / r.mean_demand < (SELECT xyz_y FROM params) THEN 'Y' ELSE 'Z' END AS xyz_class
FROM stg_position p LEFT JOIN ranked r ON r.position_id = p.position_id;

-- the segment travels with every fact row, so a slicer on ABC or XYZ filters facts directly
CREATE OR REPLACE TABLE position_week AS
SELECT c.*, s.abc_class, s.xyz_class, s.abc_class || s.xyz_class AS segment_id
FROM pw_core c JOIN position_segment s ON s.position_id = c.position_id;

CREATE OR REPLACE TABLE order_fact AS
SELECT c.*, s.abc_class, s.xyz_class, s.abc_class || s.xyz_class AS segment_id
FROM of_core c LEFT JOIN position_segment s ON s.position_id = c.position_id;

-- position_dim: labels for the Power BI Position dimension (SKU and warehouse in one string)
CREATE OR REPLACE TABLE position_dim AS
SELECT p.position_id, s.sku_code, s.sku_name, s.sku_code || ' | ' || w.warehouse_name AS position_label
FROM raw_dim_position p
JOIN raw_dim_sku s ON s.sku_id = p.sku_id
JOIN raw_dim_warehouse w ON w.warehouse_id = p.warehouse_id;
