-- Statistical process control (docs/kpi_definitions.md section 5). Control limits are computed
-- from each stream's own Phase I subgroups and stored in control_limit; specification limits stay
-- in the raw specification table and are never read here (QUAL-17).

-- Streams and their chart from the decision table (QUAL-15). center_factor turns the mean
-- dispersion statistic into sigma_within (d2 for R and MR, c4 for S); spread_factor is the sd of
-- the dispersion statistic in sigma units (d3 for R and MR, sqrt(1 - c4^2) for S).
CREATE OR REPLACE TABLE spc_stream AS
WITH s AS (
  SELECT DISTINCT g.product_id, g.characteristic_id, g.machine_id, c.subgroup_size, c.one_sided,
         p.family_id, m.process_id,
         p.product_code || ' | ' || c.characteristic_name || ' | ' || m.machine_code AS stream_label
  FROM stg_subgroup g
  JOIN raw_dim_characteristic c USING (characteristic_id)
  JOIN raw_dim_product p USING (product_id)
  JOIN raw_dim_machine m USING (machine_id)
)
SELECT dense_rank() OVER (ORDER BY product_id, characteristic_id, machine_id) AS stream_id,
       product_id, characteristic_id, machine_id, family_id, process_id, stream_label,
       subgroup_size, one_sided,
       CASE WHEN one_sided THEN 'ln' ELSE 'linear' END AS scale,
       CASE WHEN subgroup_size = 1 THEN 'I-MR'
            WHEN subgroup_size <= 9 THEN 'Xbar-R'
            ELSE 'Xbar-S' END AS chart_type,
       CASE WHEN subgroup_size = 1 THEN 'individual' ELSE 'mean' END AS location_statistic,
       CASE WHEN subgroup_size = 1 THEN 'moving_range'
            WHEN subgroup_size <= 9 THEN 'range' ELSE 'sd' END AS dispersion_statistic,
       CASE WHEN subgroup_size > 9 THEN k.c4 ELSE k.d2 END AS center_factor,
       CASE WHEN subgroup_size > 9 THEN sqrt(1 - k.c4 * k.c4) ELSE k.d3 END AS spread_factor
FROM s
JOIN spc_constants k ON k.n = greatest(s.subgroup_size, 2);

CREATE OR REPLACE TABLE spc_point_base AS
WITH g AS (
  SELECT s.stream_id, s.chart_type, g.batch_id, g.characteristic_id, g.subgroup_no,
         g.subgroup_ts, g.n, g.mean, g.range, g.sd,
         row_number() OVER (PARTITION BY s.stream_id
                            ORDER BY g.subgroup_ts, g.batch_id, g.subgroup_no) AS seq
  FROM stg_subgroup g
  JOIN spc_stream s USING (product_id, characteristic_id, machine_id)
)
SELECT stream_id, batch_id, characteristic_id, subgroup_no, subgroup_ts, seq, n,
       year(subgroup_ts) * 100 + month(subgroup_ts) AS period_key,
       mean AS location_value,
       CASE chart_type
         WHEN 'Xbar-R' THEN range
         WHEN 'Xbar-S' THEN sd
         ELSE abs(mean - lag(mean) OVER (PARTITION BY stream_id ORDER BY seq))
       END AS dispersion_value
FROM g;

-- Phase I: subgroups up to phase1_end, at least phase1_min_subgroups; streams with fewer
-- subgroups in total get no limits.
CREATE OR REPLACE TABLE spc_phase1_size AS
SELECT stream_id,
       count(*) AS total_subgroups,
       CASE WHEN count(*) < (SELECT phase1_min_subgroups FROM params) THEN NULL
            ELSE greatest(count(*) FILTER (
                   WHERE subgroup_ts < (SELECT phase1_end FROM params) + INTERVAL 1 DAY),
                 (SELECT phase1_min_subgroups FROM params)) END AS phase1_subgroups
FROM spc_point_base
GROUP BY stream_id;

-- drop_round: NULL while kept; k + 1 when the round-k limits exclude the point.
CREATE OR REPLACE TABLE spc_phase1 AS
SELECT p.stream_id, p.seq, p.location_value AS x, p.dispersion_value AS r,
       CAST(NULL AS INTEGER) AS drop_round
FROM spc_point_base p JOIN spc_phase1_size z USING (stream_id)
WHERE z.phase1_subgroups IS NOT NULL AND p.seq <= z.phase1_subgroups;

CREATE OR REPLACE MACRO spc_limits_at(k) AS TABLE
WITH a AS (
  SELECT p.stream_id, count(*) AS kept_subgroups, avg(p.x) AS cl_location, avg(p.r) AS cl_dispersion
  FROM spc_phase1 p
  WHERE p.drop_round IS NULL OR p.drop_round > k
  GROUP BY p.stream_id
)
SELECT a.stream_id, a.kept_subgroups, a.cl_location, a.cl_dispersion,
       a.cl_dispersion / s.center_factor AS sigma_within,
       3 * a.cl_dispersion / s.center_factor / sqrt(s.subgroup_size) AS location_halfwidth,
       greatest(0, a.cl_dispersion - 3 * s.spread_factor * a.cl_dispersion / s.center_factor)
         AS lcl_dispersion,
       a.cl_dispersion + 3 * s.spread_factor * a.cl_dispersion / s.center_factor AS ucl_dispersion
FROM a JOIN spc_stream s USING (stream_id);

CREATE OR REPLACE MACRO spc_outside(x, r, l_cl, l_hw, l_lcl, l_ucl) AS
  abs(x - l_cl) > l_hw OR (r IS NOT NULL AND (r > l_ucl OR (l_lcl > 0 AND r < l_lcl)));

CREATE OR REPLACE TABLE spc_limits_round AS SELECT * FROM spc_limits_at(0);
UPDATE spc_phase1 SET drop_round = 1 FROM spc_limits_round l
WHERE spc_phase1.stream_id = l.stream_id AND spc_phase1.drop_round IS NULL
  AND spc_outside(spc_phase1.x, spc_phase1.r, l.cl_location, l.location_halfwidth,
                  l.lcl_dispersion, l.ucl_dispersion);
CREATE OR REPLACE TABLE spc_limits_round AS SELECT * FROM spc_limits_at(1);
UPDATE spc_phase1 SET drop_round = 2 FROM spc_limits_round l
WHERE spc_phase1.stream_id = l.stream_id AND spc_phase1.drop_round IS NULL
  AND spc_outside(spc_phase1.x, spc_phase1.r, l.cl_location, l.location_halfwidth,
                  l.lcl_dispersion, l.ucl_dispersion);
CREATE OR REPLACE TABLE spc_limits_round AS SELECT * FROM spc_limits_at(2);
UPDATE spc_phase1 SET drop_round = 3 FROM spc_limits_round l
WHERE spc_phase1.stream_id = l.stream_id AND spc_phase1.drop_round IS NULL
  AND spc_outside(spc_phase1.x, spc_phase1.r, l.cl_location, l.location_halfwidth,
                  l.lcl_dispersion, l.ucl_dispersion);
CREATE OR REPLACE TABLE spc_limits_final AS SELECT * FROM spc_limits_at(3);

-- Control limits: the process's voice. Two rows per stream (location and dispersion chart).
CREATE OR REPLACE TABLE control_limit AS
WITH f AS (
  SELECT l.*, z.phase1_subgroups,
         z.phase1_subgroups - l.kept_subgroups AS phase1_excluded
  FROM spc_limits_final l JOIN spc_phase1_size z USING (stream_id)
)
SELECT f.stream_id, 'location' AS chart, s.location_statistic AS statistic,
       f.cl_location AS center_line,
       f.cl_location - f.location_halfwidth AS lcl,
       f.cl_location + f.location_halfwidth AS ucl,
       f.phase1_subgroups, f.phase1_excluded, 'analytical_estimate' AS data_origin
FROM f JOIN spc_stream s USING (stream_id)
UNION ALL
SELECT f.stream_id, 'dispersion', s.dispersion_statistic,
       f.cl_dispersion, f.lcl_dispersion, f.ucl_dispersion,
       f.phase1_subgroups, f.phase1_excluded, 'analytical_estimate'
FROM f JOIN spc_stream s USING (stream_id);

-- Points with zones and Western Electric rules over the whole sequence; signals count in Phase II.
CREATE OR REPLACE TABLE spc_point AS
WITH z AS (
  SELECT p.*, sz.phase1_subgroups, l.sigma_within, l.cl_location,
         l.lcl_dispersion, l.ucl_dispersion,
         (p.location_value - l.cl_location) / (l.location_halfwidth / 3) AS z
  FROM spc_point_base p
  JOIN spc_phase1_size sz USING (stream_id)
  LEFT JOIN spc_limits_final l USING (stream_id)
),
w AS (
  SELECT *,
         sum(CASE WHEN z > 2 THEN 1 ELSE 0 END) OVER w3 AS a2,
         sum(CASE WHEN z < -2 THEN 1 ELSE 0 END) OVER w3 AS b2,
         sum(CASE WHEN z > 1 THEN 1 ELSE 0 END) OVER w5 AS a1,
         sum(CASE WHEN z < -1 THEN 1 ELSE 0 END) OVER w5 AS b1,
         sum(CASE WHEN z > 0 THEN 1 ELSE 0 END) OVER w8 AS a0,
         sum(CASE WHEN z < 0 THEN 1 ELSE 0 END) OVER w8 AS b0
  FROM z
  WINDOW w3 AS (PARTITION BY stream_id ORDER BY seq ROWS BETWEEN 2 PRECEDING AND CURRENT ROW),
         w5 AS (PARTITION BY stream_id ORDER BY seq ROWS BETWEEN 4 PRECEDING AND CURRENT ROW),
         w8 AS (PARTITION BY stream_id ORDER BY seq ROWS BETWEEN 7 PRECEDING AND CURRENT ROW)
),
r AS (
  SELECT *,
         phase1_subgroups IS NOT NULL AND seq > phase1_subgroups AS monitored,
         coalesce(abs(z) > 3, FALSE) AS we1,
         coalesce((z > 2 AND a2 >= 2) OR (z < -2 AND b2 >= 2), FALSE) AS we2,
         coalesce((z > 1 AND a1 >= 4) OR (z < -1 AND b1 >= 4), FALSE) AS we3,
         coalesce(a0 = 8 OR b0 = 8, FALSE) AS we4,
         coalesce(dispersion_value > ucl_dispersion
                  OR (lcl_dispersion > 0 AND dispersion_value < lcl_dispersion), FALSE)
           AS disp_we1
  FROM w
)
SELECT stream_id, batch_id, characteristic_id, subgroup_no, subgroup_ts, period_key, seq, n,
       CASE WHEN phase1_subgroups IS NULL THEN 'none'
            WHEN seq <= phase1_subgroups THEN 'I' ELSE 'II' END AS phase,
       monitored,
       subgroup_ts >= (SELECT window_start FROM params)
         AND subgroup_ts < (SELECT window_end FROM params) + INTERVAL 1 DAY AS in_window,
       location_value, dispersion_value, z AS z_location,
       (location_value - cl_location) / sigma_within AS deviation_sigma,
       monitored AND we1 AS we1, monitored AND we2 AS we2, monitored AND we3 AS we3,
       monitored AND we4 AS we4,
       monitored AND (we1 OR we2 OR we3 OR we4) AS location_signal,
       monitored AND disp_we1 AS dispersion_signal,
       monitored AND (we1 OR we2 OR we3 OR we4 OR disp_we1) AS any_signal
FROM r;

-- One row per signal: the alert taxonomy (chart x rule).
CREATE OR REPLACE TABLE spc_signal AS
SELECT stream_id, batch_id, characteristic_id, subgroup_no, subgroup_ts, period_key,
       'location' AS chart, rule
FROM (
  SELECT *, unnest(['WE1', 'WE2', 'WE3', 'WE4']) AS rule,
         unnest([we1, we2, we3, we4]) AS fired
  FROM spc_point
)
WHERE fired
UNION ALL
SELECT stream_id, batch_id, characteristic_id, subgroup_no, subgroup_ts, period_key,
       'dispersion', 'WE1'
FROM spc_point
WHERE dispersion_signal;

-- Attribute chart per machine: p or Laney p' of final-inspection defectives by batch.
CREATE OR REPLACE TABLE attribute_point_base AS
SELECT b.machine_id, b.batch_id, b.end_ts, b.period_key,
       i.units_inspected AS n, i.units_defective AS defectives,
       i.units_defective / i.units_inspected AS p,
       row_number() OVER (PARTITION BY b.machine_id ORDER BY b.end_ts, b.batch_id) AS seq,
       b.end_ts < (SELECT phase1_end FROM params) + INTERVAL 1 DAY AS phase1
FROM stg_batch b JOIN raw_inspection i USING (batch_id);

CREATE OR REPLACE TABLE attribute_chart AS
WITH pb AS (
  SELECT machine_id, sum(defectives) / sum(n) AS p_bar, count(*) AS phase1_batches
  FROM attribute_point_base WHERE phase1 GROUP BY machine_id
),
z AS (
  SELECT a.machine_id, a.seq, a.phase1,
         (a.p - pb.p_bar) / nullif(sqrt(pb.p_bar * (1 - pb.p_bar) / a.n), 0) AS z
  FROM attribute_point_base a JOIN pb USING (machine_id)
),
mr AS (
  SELECT machine_id,
         abs(z - lag(z) OVER (PARTITION BY machine_id ORDER BY seq)) AS mr, phase1,
         lag(phase1) OVER (PARTITION BY machine_id ORDER BY seq) AS prev_phase1
  FROM z
),
sz AS (
  SELECT machine_id, avg(mr) / 1.128 AS sigma_z
  FROM mr WHERE phase1 AND prev_phase1 GROUP BY machine_id
)
SELECT pb.machine_id, pb.p_bar, pb.phase1_batches, sz.sigma_z,
       CASE WHEN sz.sigma_z > (SELECT laney_threshold FROM params) THEN 'p''' ELSE 'p' END
         AS chart_type,
       CASE WHEN sz.sigma_z > (SELECT laney_threshold FROM params) THEN sz.sigma_z ELSE 1.0 END
         AS sigma_factor,
       'analytical_estimate' AS data_origin
FROM pb JOIN sz USING (machine_id);

CREATE OR REPLACE TABLE attribute_point AS
SELECT a.machine_id, a.batch_id, a.end_ts, a.period_key, a.seq, a.n, a.defectives, a.p,
       CASE WHEN a.phase1 THEN 'I' ELSE 'II' END AS phase,
       c.p_bar AS center_line,
       greatest(0, c.p_bar - 3 * c.sigma_factor * sqrt(c.p_bar * (1 - c.p_bar) / a.n)) AS lcl,
       c.p_bar + 3 * c.sigma_factor * sqrt(c.p_bar * (1 - c.p_bar) / a.n) AS ucl,
       NOT a.phase1 AND (a.p > c.p_bar + 3 * c.sigma_factor * sqrt(c.p_bar * (1 - c.p_bar) / a.n)
         OR a.p < c.p_bar - 3 * c.sigma_factor * sqrt(c.p_bar * (1 - c.p_bar) / a.n))
         AS signal
FROM attribute_point_base a JOIN attribute_chart c USING (machine_id);
