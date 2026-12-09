-- Staging: typed views over the raw tables registered as raw_<table>.
-- Synthetic data only. Parameter tables registered by src/transformations/curated.py from
-- config.yaml: params (one row: SPC phases, capability window, cost factors) and spc_constants
-- (n, d2, d3, c4 for subgroup sizes 2 to 25; docs/kpi_definitions.md section 5).

CREATE OR REPLACE VIEW stg_batch AS
SELECT b.batch_id, b.product_id, b.machine_id, p.family_id, f.process_id, b.shift,
       b.start_ts, b.end_ts,
       year(b.end_ts) * 100 + month(b.end_ts) AS period_key,
       b.quantity_produced, p.unit_cost,
       (SELECT max(install_year) FROM raw_dim_machine) - m.install_year AS machine_age
FROM raw_production_batch b
JOIN raw_dim_product p USING (product_id)
JOIN raw_dim_family f USING (family_id)
JOIN raw_dim_machine m USING (machine_id);

-- Charted value: the measurement, or its natural log for one-sided form errors (bounded at zero
-- and right-skewed; chart selection, docs/kpi_definitions.md section 5). A value of 0 (below the
-- gauge resolution) is charted as half the resolution.
CREATE OR REPLACE VIEW stg_measurement AS
SELECT m.measurement_id, m.batch_id, m.characteristic_id, m.subgroup_no, m.sample_no,
       m.measured_ts, m.value, b.product_id, b.machine_id, c.one_sided,
       CASE WHEN c.one_sided THEN ln(greatest(m.value, 0.5 * pow(10, -c.decimals)))
            ELSE m.value END AS charted_value
FROM raw_measurement m
JOIN raw_production_batch b USING (batch_id)
JOIN raw_dim_characteristic c USING (characteristic_id);

CREATE OR REPLACE VIEW stg_subgroup AS
SELECT batch_id, characteristic_id, subgroup_no, product_id, machine_id,
       min(measured_ts) AS subgroup_ts,
       count(*) AS n,
       avg(charted_value) AS mean,
       max(charted_value) - min(charted_value) AS range,
       stddev_samp(charted_value) AS sd
FROM stg_measurement
GROUP BY ALL;

CREATE OR REPLACE VIEW stg_defect AS
SELECT d.*, b.product_id, b.machine_id, b.family_id, b.process_id, b.period_key, b.unit_cost
FROM raw_defect_event d
JOIN stg_batch b USING (batch_id);
