-- Curated quality facts (docs/kpi_definitions.md section 4). One row per batch with its units and
-- failure costs, and one row per defect event with its cost. Every money figure is units x unit
-- cost x a factor from params; nothing here uses ground truth.

CREATE OR REPLACE TABLE defect_fact AS
SELECT d.defect_id, d.batch_id, d.inspection_id, d.characteristic_id, d.defect_type, d.root_cause,
       d.detected_stage, d.detected_ts,
       year(d.detected_ts) * 100 + month(d.detected_ts) AS detected_period_key,
       d.product_id, d.machine_id, d.family_id, d.process_id, d.period_key,
       d.units_affected, d.units_scrapped, d.units_reworked, d.units_returned,
       round(d.units_scrapped * d.unit_cost * (SELECT scrap_factor FROM params), 2) AS scrap_cost,
       round(d.units_reworked * d.unit_cost * (SELECT rework_factor FROM params), 2) AS rework_cost,
       round(d.units_returned * d.unit_cost * (SELECT external_factor FROM params), 2)
         AS external_cost
FROM stg_defect d;

CREATE OR REPLACE TABLE batch_quality AS
WITH d AS (
  SELECT batch_id,
         sum(units_scrapped) AS units_scrapped,
         sum(units_reworked) AS units_reworked,
         sum(units_returned) AS units_returned,
         count(*) FILTER (WHERE detected_stage = 'final_inspection') AS internal_defect_events,
         count(*) FILTER (WHERE detected_stage = 'customer') AS external_defect_events,
         sum(scrap_cost) AS scrap_cost,
         sum(rework_cost) AS rework_cost,
         sum(external_cost) AS external_cost
  FROM defect_fact
  GROUP BY batch_id
)
SELECT b.batch_id, b.product_id, b.machine_id, b.family_id, b.process_id, b.shift,
       b.period_key, b.end_ts,
       b.quantity_produced AS units_produced,
       i.units_inspected, i.units_defective, i.units_passed,
       coalesce(d.units_scrapped, 0) AS units_scrapped,
       coalesce(d.units_reworked, 0) AS units_reworked,
       coalesce(d.units_returned, 0) AS units_returned,
       coalesce(d.internal_defect_events, 0) AS internal_defect_events,
       coalesce(d.external_defect_events, 0) AS external_defect_events,
       round(coalesce(d.scrap_cost, 0), 2) AS scrap_cost,
       round(coalesce(d.rework_cost, 0), 2) AS rework_cost,
       round(coalesce(d.external_cost, 0), 2) AS external_cost,
       round(coalesce(d.scrap_cost, 0) + coalesce(d.rework_cost, 0)
             + coalesce(d.external_cost, 0), 2) AS copq,
       round(i.units_inspected * (SELECT inspection_cost_per_unit FROM params), 2)
         AS inspection_cost,
       round(b.quantity_produced * b.unit_cost, 2) AS production_cost
FROM stg_batch b
JOIN raw_inspection i USING (batch_id)
LEFT JOIN d USING (batch_id);

CREATE OR REPLACE TABLE calibration_fact AS
SELECT c.calibration_id, c.machine_id, m.process_id, c.due_date, c.calibration_date,
       year(c.calibration_date) * 100 + month(c.calibration_date) AS period_key,
       c.calibration_date <= c.due_date AS on_time,
       date_diff('day', c.due_date, c.calibration_date) AS days_late,
       c.as_found_error_pct, c.result,
       (SELECT calibration_cost FROM params) AS calibration_cost
FROM raw_calibration_event c
JOIN raw_dim_machine m USING (machine_id);
