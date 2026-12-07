-- Curated layer. data_origin = analytical_estimate (derived from synthetic facts).
-- Every machine-minute is setup, run or a downtime row, so run (operating) time is the residual.

-- Downtime minutes clipped to each day, by category.
CREATE OR REPLACE TABLE tmp_dt_day AS
SELECT d.machine_id, c.date_key, d.category,
       epoch(LEAST(d.end_ts, c.day_end) - GREATEST(d.start_ts, c.day_start)) / 60.0 AS minutes
FROM stg_downtime d
JOIN stg_calendar c ON d.start_ts < c.day_end AND d.end_ts > c.day_start;

CREATE OR REPLACE TABLE tmp_dt_agg AS
SELECT machine_id, date_key,
  SUM(minutes) FILTER (WHERE category = 'break') AS min_break,
  SUM(minutes) FILTER (WHERE category = 'planned_maintenance') AS min_pm,
  SUM(minutes) FILTER (WHERE category = 'equipment_failure') AS min_failure,
  SUM(minutes) FILTER (WHERE category = 'minor_stop') AS min_minor_stop,
  SUM(minutes) FILTER (WHERE category = 'starved') AS min_starved,
  SUM(minutes) FILTER (WHERE category = 'blocked') AS min_blocked
FROM tmp_dt_day GROUP BY ALL;

-- Failures are booked on the day they start, with their full duration (MTBF and MTTR).
CREATE OR REPLACE TABLE tmp_fail AS
SELECT d.machine_id, c.date_key, COUNT(*) AS failure_count, SUM(d.duration_minutes) AS failure_minutes
FROM stg_downtime d JOIN stg_calendar c ON d.start_ts >= c.day_start AND d.start_ts < c.day_end
WHERE d.category = 'equipment_failure' GROUP BY ALL;

-- Quantities are booked on the day a job ends; setup on the day it starts.
CREATE OR REPLACE TABLE tmp_prod_end AS
SELECT e.machine_id, c.date_key,
  SUM(e.qty_good + e.qty_scrap) AS total_count, SUM(e.qty_good) AS good_count,
  SUM(e.qty_scrap) AS scrap_count,
  SUM(e.ideal_cycle_seconds * (e.qty_good + e.qty_scrap)) / 60.0 AS ideal_min,
  SUM(e.ideal_cycle_seconds * e.qty_good) / 60.0 AS ideal_good_min,
  COUNT(*) FILTER (WHERE e.is_complete) AS jobs
FROM stg_event e JOIN stg_calendar c ON e.end_ts >= c.day_start AND e.end_ts < c.day_end
GROUP BY ALL;

CREATE OR REPLACE TABLE tmp_prod_start AS
SELECT e.machine_id, c.date_key, SUM(e.setup_minutes) AS setup_min,
       COUNT(*) FILTER (WHERE e.setup_minutes > 0) AS setup_count
FROM stg_event e JOIN stg_calendar c ON e.start_ts >= c.day_start AND e.start_ts < c.day_end
GROUP BY ALL;

CREATE OR REPLACE TABLE machine_period AS
SELECT m.machine_id, m.line_id, m.station_type, c.date_key, c.year_month,
  1440.0 AS scheduled_min,
  COALESCE(a.min_break, 0) AS min_break, COALESCE(a.min_pm, 0) AS min_pm,
  COALESCE(a.min_failure, 0) AS min_failure, COALESCE(a.min_minor_stop, 0) AS min_minor_stop,
  COALESCE(a.min_starved, 0) AS min_starved, COALESCE(a.min_blocked, 0) AS min_blocked,
  COALESCE(s.setup_min, 0) AS setup_min, COALESCE(s.setup_count, 0) AS setup_count,
  COALESCE(f.failure_count, 0) AS failure_count, COALESCE(f.failure_minutes, 0) AS failure_minutes,
  COALESCE(p.total_count, 0) AS total_count, COALESCE(p.good_count, 0) AS good_count,
  COALESCE(p.scrap_count, 0) AS scrap_count, COALESCE(p.ideal_min, 0) AS ideal_min,
  COALESCE(p.ideal_good_min, 0) AS ideal_good_min, COALESCE(p.jobs, 0) AS jobs
FROM stg_machine m CROSS JOIN stg_calendar c
LEFT JOIN tmp_dt_agg a ON a.machine_id = m.machine_id AND a.date_key = c.date_key
LEFT JOIN tmp_fail f ON f.machine_id = m.machine_id AND f.date_key = c.date_key
LEFT JOIN tmp_prod_end p ON p.machine_id = m.machine_id AND p.date_key = c.date_key
LEFT JOIN tmp_prod_start s ON s.machine_id = m.machine_id AND s.date_key = c.date_key;

ALTER TABLE machine_period ADD COLUMN planned_min DOUBLE;
ALTER TABLE machine_period ADD COLUMN ppt_min DOUBLE;
ALTER TABLE machine_period ADD COLUMN unplanned_min DOUBLE;
ALTER TABLE machine_period ADD COLUMN work_min DOUBLE;
ALTER TABLE machine_period ADD COLUMN operating_min DOUBLE;
UPDATE machine_period SET
  planned_min = min_break + min_pm,
  ppt_min = scheduled_min - (min_break + min_pm),
  unplanned_min = min_failure + min_minor_stop + min_starved + min_blocked,
  -- setup + run time is the residual of the partition; run (operating) time = work - setup.
  -- curated.py moves any setup that does not fit into a day's work to the next day, then sets
  -- operating_min = work_min - setup_min.
  work_min = scheduled_min - (min_break + min_pm)
             - (min_failure + min_minor_stop + min_starved + min_blocked),
  operating_min = 0;

-- One row per order: lead time, queueing, yield and plan attainment.
CREATE OR REPLACE TABLE order_flow AS
WITH steps AS (
  SELECT order_id, COUNT(*) AS steps_done,
         SUM(epoch(start_ts - ready_ts)) / 3600.0 AS queue_wait_hours,
         SUM(epoch(end_ts - start_ts)) / 3600.0 AS in_machine_hours
  FROM stg_event GROUP BY order_id),
last_step AS (
  SELECT order_id, qty_good AS final_good FROM stg_event
  QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY step_seq DESC) = 1)
SELECT o.order_id, o.line_id, o.product_id, o.family_code, o.status,
  o.release_ts, o.due_ts, o.completed_ts, o.planned_qty,
  COALESCE(s.steps_done, 0) AS steps_done, COALESCE(s.queue_wait_hours, 0) AS queue_wait_hours,
  COALESCE(s.in_machine_hours, 0) AS in_machine_hours,
  CASE WHEN o.status = 'completed' THEN epoch(o.completed_ts - o.release_ts) / 3600.0 END AS lead_time_hours,
  CASE WHEN o.status = 'completed' THEN l.final_good ELSE 0 END AS final_good,
  CASE WHEN o.status = 'completed' THEN LEAST(l.final_good, o.planned_qty) ELSE 0 END AS attained_qty,
  (o.status = 'completed' AND o.completed_ts <= o.due_ts) AS on_time
FROM stg_order o LEFT JOIN steps s USING (order_id) LEFT JOIN last_step l USING (order_id);

-- Line x day: work in process at day end and good units leaving the last station.
CREATE OR REPLACE TABLE line_day AS
SELECT l.line_id, c.date_key, c.year_month,
  COALESCE(w.wip_units, 0) AS wip_units, COALESCE(w.orders_in_wip, 0) AS orders_in_wip,
  COALESCE(t.good_units_out, 0) AS good_units_out, COALESCE(t.orders_completed, 0) AS orders_completed
FROM raw_dim_production_line l CROSS JOIN stg_calendar c
LEFT JOIN (
  SELECT o.line_id, c2.date_key, SUM(o.planned_qty) AS wip_units, COUNT(*) AS orders_in_wip
  FROM order_flow o JOIN stg_calendar c2
    ON o.release_ts < c2.day_end AND (o.completed_ts IS NULL OR o.completed_ts >= c2.day_end)
  GROUP BY ALL) w ON w.line_id = l.line_id AND w.date_key = c.date_key
LEFT JOIN (
  SELECT o.line_id, c3.date_key, SUM(o.final_good) AS good_units_out, COUNT(*) AS orders_completed
  FROM order_flow o JOIN stg_calendar c3 ON o.completed_ts >= c3.day_start AND o.completed_ts < c3.day_end
  GROUP BY ALL) t ON t.line_id = l.line_id AND t.date_key = c.date_key;

DROP TABLE IF EXISTS tmp_dt_day; DROP TABLE IF EXISTS tmp_dt_agg; DROP TABLE IF EXISTS tmp_fail;
DROP TABLE IF EXISTS tmp_prod_end; DROP TABLE IF EXISTS tmp_prod_start;
