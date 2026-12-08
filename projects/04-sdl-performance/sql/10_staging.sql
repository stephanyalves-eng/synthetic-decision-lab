-- Staging: typed views over the raw tables registered as raw_<table>.
-- Synthetic data only. Money is signed as in the ledger (revenue positive, every cost negative;
-- docs/kpi_definitions.md section 1). plan_versions holds the company forecast versions and their
-- cutoff months from config.yaml (company_forecast).

-- The reference forecast of a month is the latest version whose cutoff is before the month
-- (kpi_definitions.md section 5). January to March have none.
CREATE OR REPLACE VIEW stg_forecast_ref AS
SELECT p.period_key, arg_max(v.version, v.cutoff_month) AS forecast_version
FROM raw_dim_period p
JOIN plan_versions v ON v.cutoff_month < p.month
GROUP BY p.period_key;

-- Sales plans (budget, and the reference forecast of each month) with the posting cost center.
CREATE OR REPLACE VIEW stg_sales_plan AS
WITH plans AS (
  SELECT 'budget' AS scenario, plan_version, period_key, product_id, segment_id,
         CAST(quantity AS BIGINT) AS quantity,
         gross_revenue, discounts, materials, labor, freight, commissions
  FROM raw_budget_sales
  UNION ALL
  SELECT 'forecast' AS scenario, f.plan_version, f.period_key, f.product_id, f.segment_id,
         CAST(f.quantity AS BIGINT),
         f.gross_revenue, f.discounts, f.materials, f.labor, f.freight, f.commissions
  FROM raw_forecast_sales f
  JOIN stg_forecast_ref r ON r.period_key = f.period_key AND r.forecast_version = f.plan_version
)
SELECT plans.*, p.business_unit_id
FROM plans JOIN raw_dim_product p USING (product_id);

CREATE OR REPLACE VIEW stg_sales_plan_account AS
WITH items(item, account_id, cc_function) AS (
  VALUES ('gross_revenue', 4000, 2), ('discounts', 4100, 2), ('materials', 5000, 1),
         ('labor', 5100, 1), ('freight', 6000, 2), ('commissions', 6050, 2)
),
long AS (
  UNPIVOT stg_sales_plan
  ON gross_revenue, discounts, materials, labor, freight, commissions
  INTO NAME item VALUE amount
)
SELECT l.scenario, l.period_key, l.business_unit_id * 10 + i.cc_function AS cost_center_id,
       i.account_id, l.amount
FROM long l JOIN items i USING (item);

CREATE OR REPLACE VIEW stg_fixed_plan AS
SELECT 'budget' AS scenario, period_key, cost_center_id, account_id, amount
FROM raw_budget_fixed_cost
UNION ALL
SELECT 'forecast', f.period_key, f.cost_center_id, f.account_id, f.amount
FROM raw_forecast_fixed_cost f
JOIN stg_forecast_ref r ON r.period_key = f.period_key AND r.forecast_version = f.plan_version;

CREATE OR REPLACE VIEW stg_plan_account AS
SELECT scenario, period_key, cost_center_id, account_id, amount FROM stg_sales_plan_account
UNION ALL
SELECT scenario, period_key, cost_center_id, account_id, amount FROM stg_fixed_plan;

-- Actual sales by product, segment and month with signed amounts.
CREATE OR REPLACE VIEW stg_sales_actual AS
SELECT period_key, product_id, segment_id,
       CAST(SUM(quantity) AS BIGINT) AS quantity,
       SUM(gross_amount) AS gross_revenue,
       -SUM(discount_amount) AS discounts,
       -SUM(material_cost) AS materials,
       -SUM(labor_cost) AS labor,
       -SUM(freight_cost) AS freight,
       -SUM(commission_cost) AS commissions
FROM raw_sales_transaction
GROUP BY period_key, product_id, segment_id;
