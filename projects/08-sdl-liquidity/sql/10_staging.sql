-- SDL Liquidity staging: typed weekly skeleton and weekly flows. Ground truth is never registered.
-- Weeks start on Monday; a week belongs to the month of its Monday (period_key).
CREATE OR REPLACE VIEW stg_week AS
SELECT CAST(w AS DATE) AS week_start,
       CAST(w AS DATE) + 6 AS week_end,
       CAST(strftime(CAST(w AS DATE), '%Y%m') AS INTEGER) AS period_key
FROM (
    SELECT unnest(range(
        (SELECT min(date) FROM raw_dim_calendar),
        (SELECT max(date) FROM raw_dim_calendar) + INTERVAL 1 DAY,
        INTERVAL 7 DAY)) AS w
);

-- External cash movements by week (internal transfers between accounts are not cash flow).
CREATE OR REPLACE VIEW stg_flow_week AS
SELECT CAST(date_trunc('week', txn_date) AS DATE) AS week_start,
       SUM(CASE WHEN flow_type = 'receipt' THEN amount ELSE 0 END) AS receipts,
       0.0 - SUM(CASE WHEN flow_type = 'supplier_payment' THEN amount ELSE 0 END) AS supplier_payments,
       0.0 - SUM(CASE WHEN flow_type = 'payroll' THEN amount ELSE 0 END) AS payroll,
       0.0 - SUM(CASE WHEN flow_type = 'operating_expense' THEN amount ELSE 0 END) AS operating_expenses,
       0.0 - SUM(CASE WHEN flow_type = 'capex' THEN amount ELSE 0 END) AS capex,
       0.0 - SUM(CASE WHEN flow_type = 'debt_principal' THEN amount ELSE 0 END) AS debt_principal,
       0.0 - SUM(CASE WHEN flow_type = 'debt_interest' THEN amount ELSE 0 END) AS debt_interest,
       SUM(CASE WHEN flow_type = 'revolver_draw' THEN amount ELSE 0 END) AS revolver_draw,
       0.0 - SUM(CASE WHEN flow_type = 'revolver_repay' THEN amount ELSE 0 END) AS revolver_repay
FROM raw_cash_transaction
WHERE flow_type NOT IN ('transfer_in', 'transfer_out')
GROUP BY 1;

-- Consolidated cash by day (all bank accounts).
CREATE OR REPLACE VIEW stg_cash_day AS
SELECT CAST(balance_date AS DATE) AS d, SUM(opening_balance) AS opening, SUM(closing_balance) AS closing
FROM raw_bank_balance
GROUP BY 1;
