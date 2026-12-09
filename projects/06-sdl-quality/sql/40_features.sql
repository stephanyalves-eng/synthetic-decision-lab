-- Process-variable association features (docs/kpi_definitions.md section 9). One row per batch:
-- recorded parameters, shift and machine age, and the batch's final-inspection outcomes per
-- defect mode. Facts only (data_origin = synthetic_fact): no ground truth, no limit, no signal.

CREATE OR REPLACE TABLE batch_features AS
WITH p AS (
  SELECT batch_id,
         max(value) FILTER (WHERE parameter_id = 1) AS coolant_temp,
         max(value) FILTER (WHERE parameter_id = 2) AS spindle_speed,
         max(value) FILTER (WHERE parameter_id = 3) AS tool_wear,
         max(value) FILTER (WHERE parameter_id = 4) AS humidity
  FROM raw_parameter_reading GROUP BY batch_id
),
d AS (
  SELECT batch_id,
         max(CASE WHEN defect_type = 'dimensional' THEN 1 ELSE 0 END) AS has_dimensional,
         max(CASE WHEN defect_type = 'burr' THEN 1 ELSE 0 END) AS has_burr,
         max(CASE WHEN defect_type = 'surface_damage' THEN 1 ELSE 0 END) AS has_surface_damage,
         max(CASE WHEN defect_type = 'crack' THEN 1 ELSE 0 END) AS has_crack,
         max(CASE WHEN defect_type = 'contamination' THEN 1 ELSE 0 END) AS has_contamination
  FROM raw_defect_event WHERE detected_stage = 'final_inspection' GROUP BY batch_id
)
SELECT b.batch_id, b.period_key, b.period_key // 100 AS year, b.machine_id, b.product_id,
       b.process_id, b.shift, b.shift = 'C' AS night_shift, b.machine_age,
       p.coolant_temp, p.spindle_speed, p.tool_wear, p.humidity,
       b.quantity_produced,
       coalesce(d.has_dimensional, 0) AS has_dimensional,
       coalesce(d.has_burr, 0) AS has_burr,
       coalesce(d.has_surface_damage, 0) AS has_surface_damage,
       coalesce(d.has_crack, 0) AS has_crack,
       coalesce(d.has_contamination, 0) AS has_contamination
FROM stg_batch b
JOIN p USING (batch_id)
LEFT JOIN d USING (batch_id);
