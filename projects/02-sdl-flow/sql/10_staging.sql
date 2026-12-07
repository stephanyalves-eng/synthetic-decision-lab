-- Staging: typed, renamed views over the raw tables registered as raw_<table>.
-- Synthetic data only. Timestamps are plant-local, no time zones.
CREATE OR REPLACE VIEW stg_calendar AS
SELECT date_key, CAST(date AS TIMESTAMP) AS day_start,
       CAST(date AS TIMESTAMP) + INTERVAL 1 DAY AS day_end,
       year_month
FROM raw_dim_calendar;

CREATE OR REPLACE VIEW stg_machine AS
SELECT m.machine_id, m.machine_name, w.line_id, w.station_type, w.flow_position
FROM raw_dim_machine m JOIN raw_dim_work_center w USING (work_center_id);

CREATE OR REPLACE VIEW stg_order AS
SELECT o.order_id, o.line_id, o.product_id, p.family_code,
       CAST(o.release_ts AS TIMESTAMP) AS release_ts, CAST(o.due_ts AS TIMESTAMP) AS due_ts,
       CAST(o.completed_ts AS TIMESTAMP) AS completed_ts,
       CAST(o.planned_qty AS BIGINT) AS planned_qty, o.status
FROM raw_production_order o JOIN raw_dim_product p USING (product_id);

CREATE OR REPLACE VIEW stg_event AS
SELECT event_id, order_id, step_seq, machine_id, shift_id,
       CAST(ready_ts AS TIMESTAMP) AS ready_ts, CAST(start_ts AS TIMESTAMP) AS start_ts,
       CAST(end_ts AS TIMESTAMP) AS end_ts,
       setup_minutes, run_minutes, interruption_minutes,
       CAST(qty_in AS BIGINT) AS qty_in, CAST(qty_good AS BIGINT) AS qty_good,
       CAST(qty_scrap AS BIGINT) AS qty_scrap, ideal_cycle_seconds, is_complete
FROM raw_production_event;

CREATE OR REPLACE VIEW stg_downtime AS
SELECT downtime_id, machine_id, CAST(start_ts AS TIMESTAMP) AS start_ts,
       CAST(end_ts AS TIMESTAMP) AS end_ts, duration_minutes, category, is_planned
FROM raw_downtime_event;
