-- Curated layer. data_origin = analytical_estimate (derived from synthetic facts).
-- Actual, budget and forecast sit in separate columns of one row and are never added together.

-- pnl_month: one row per month x cost center x account. forecast is NULL in months without a
-- reference forecast (January to March), 0 where the reference version has no amount.
CREATE OR REPLACE TABLE pnl_month AS
WITH act AS (
  SELECT period_key, cost_center_id, account_id, ROUND(SUM(amount), 2) AS amount
  FROM raw_gl_journal_line GROUP BY ALL
),
bud AS (
  SELECT period_key, cost_center_id, account_id, ROUND(SUM(amount), 2) AS amount
  FROM stg_plan_account WHERE scenario = 'budget' GROUP BY ALL
),
fct AS (
  SELECT period_key, cost_center_id, account_id, ROUND(SUM(amount), 2) AS amount
  FROM stg_plan_account WHERE scenario = 'forecast' GROUP BY ALL
),
k AS (
  SELECT period_key, cost_center_id, account_id FROM act
  UNION SELECT period_key, cost_center_id, account_id FROM bud
  UNION SELECT period_key, cost_center_id, account_id FROM fct
)
SELECT k.period_key, p.fiscal_year, p.fiscal_quarter, p.month,
       cc.business_unit_id, k.cost_center_id, cc.function, k.account_id,
       a.pnl_line, a.behavior, a.is_above_ebitda,
       COALESCE(act.amount, 0.0) AS actual,
       COALESCE(bud.amount, 0.0) AS budget,
       CASE WHEN r.forecast_version IS NULL THEN NULL ELSE COALESCE(fct.amount, 0.0) END AS forecast,
       r.forecast_version
FROM k
JOIN raw_dim_period p USING (period_key)
JOIN raw_dim_cost_center cc USING (cost_center_id)
JOIN raw_dim_account a USING (account_id)
LEFT JOIN act USING (period_key, cost_center_id, account_id)
LEFT JOIN bud USING (period_key, cost_center_id, account_id)
LEFT JOIN fct USING (period_key, cost_center_id, account_id)
LEFT JOIN stg_forecast_ref r USING (period_key);

-- product_segment_month: one row per month x product x segment with quantities, net revenue,
-- variable costs and contribution margin for actual (act_), budget (bud_) and the reference
-- forecast (fct_). The input of price-volume-mix (section 6).
CREATE OR REPLACE TABLE product_segment_month AS
WITH bud AS (SELECT * FROM stg_sales_plan WHERE scenario = 'budget'),
fct AS (SELECT * FROM stg_sales_plan WHERE scenario = 'forecast'),
k AS (
  SELECT period_key, product_id, segment_id FROM stg_sales_actual
  UNION SELECT period_key, product_id, segment_id FROM bud
  UNION SELECT period_key, product_id, segment_id FROM fct
)
SELECT k.period_key, p.fiscal_year, p.month, pr.business_unit_id, k.product_id, k.segment_id,
       COALESCE(a.quantity, 0) AS act_quantity,
       ROUND(COALESCE(a.gross_revenue, 0), 2) AS act_gross_revenue,
       ROUND(COALESCE(a.gross_revenue + a.discounts, 0), 2) AS act_net_revenue,
       ROUND(COALESCE(a.materials + a.labor + a.freight + a.commissions, 0), 2) AS act_variable_cost,
       ROUND(COALESCE(a.gross_revenue + a.discounts + a.materials + a.labor + a.freight + a.commissions, 0), 2) AS act_contribution,
       COALESCE(b.quantity, 0) AS bud_quantity,
       ROUND(COALESCE(b.gross_revenue + b.discounts, 0), 2) AS bud_net_revenue,
       ROUND(COALESCE(b.materials + b.labor + b.freight + b.commissions, 0), 2) AS bud_variable_cost,
       ROUND(COALESCE(b.gross_revenue + b.discounts + b.materials + b.labor + b.freight + b.commissions, 0), 2) AS bud_contribution,
       CASE WHEN r.forecast_version IS NULL THEN NULL ELSE COALESCE(f.quantity, 0) END AS fct_quantity,
       CASE WHEN r.forecast_version IS NULL THEN NULL
            ELSE ROUND(COALESCE(f.gross_revenue + f.discounts, 0), 2) END AS fct_net_revenue,
       CASE WHEN r.forecast_version IS NULL THEN NULL
            ELSE ROUND(COALESCE(f.materials + f.labor + f.freight + f.commissions, 0), 2) END AS fct_variable_cost,
       CASE WHEN r.forecast_version IS NULL THEN NULL
            ELSE ROUND(COALESCE(f.gross_revenue + f.discounts + f.materials + f.labor + f.freight + f.commissions, 0), 2) END AS fct_contribution,
       r.forecast_version
FROM k
JOIN raw_dim_period p USING (period_key)
JOIN raw_dim_product pr USING (product_id)
LEFT JOIN stg_sales_actual a USING (period_key, product_id, segment_id)
LEFT JOIN bud b USING (period_key, product_id, segment_id)
LEFT JOIN fct f USING (period_key, product_id, segment_id)
LEFT JOIN stg_forecast_ref r USING (period_key);
