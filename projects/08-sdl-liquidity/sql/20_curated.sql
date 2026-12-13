-- SDL Liquidity curated facts (week grain). Every aggregate a KPI uses is a sum or a snapshot.

-- Consolidated cash by week: opening cash, flows by type, net cash flow, revolver, closing cash.
CREATE OR REPLACE TABLE cash_week AS
SELECT w.week_start, w.period_key,
       o.opening AS opening_cash,
       COALESCE(f.receipts, 0) AS receipts,
       COALESCE(f.supplier_payments, 0) AS supplier_payments,
       COALESCE(f.payroll, 0) AS payroll,
       COALESCE(f.operating_expenses, 0) AS operating_expenses,
       COALESCE(f.capex, 0) AS capex,
       COALESCE(f.debt_principal, 0) AS debt_principal,
       COALESCE(f.debt_interest, 0) AS debt_interest,
       COALESCE(f.supplier_payments, 0) + COALESCE(f.payroll, 0) + COALESCE(f.operating_expenses, 0)
         + COALESCE(f.capex, 0) + COALESCE(f.debt_principal, 0) + COALESCE(f.debt_interest, 0) AS total_disbursements,
       COALESCE(f.receipts, 0) - (COALESCE(f.supplier_payments, 0) + COALESCE(f.payroll, 0)
         + COALESCE(f.operating_expenses, 0) + COALESCE(f.capex, 0) + COALESCE(f.debt_principal, 0)
         + COALESCE(f.debt_interest, 0)) AS net_cash_flow,
       COALESCE(f.revolver_draw, 0) AS revolver_draw,
       COALESCE(f.revolver_repay, 0) AS revolver_repay,
       COALESCE(f.revolver_draw, 0) - COALESCE(f.revolver_repay, 0) AS revolver_net,
       c.closing AS closing_cash,
       m.min_daily_cash,
       SUM(COALESCE(f.revolver_draw, 0) - COALESCE(f.revolver_repay, 0)) OVER (ORDER BY w.week_start) AS revolver_drawn_end
FROM stg_week w
LEFT JOIN stg_flow_week f ON f.week_start = w.week_start
JOIN stg_cash_day o ON o.d = w.week_start
JOIN stg_cash_day c ON c.d = w.week_end
JOIN (SELECT w2.week_start, MIN(d.closing) AS min_daily_cash
      FROM stg_week w2 JOIN stg_cash_day d ON d.d BETWEEN w2.week_start AND w2.week_end
      GROUP BY 1) m ON m.week_start = w.week_start;

-- Receivables by customer and week: invoiced, collected (by days late), open balance and aging.
-- Aging is the days past due at the end of the week: current = not yet due.
CREATE OR REPLACE TABLE customer_week AS
WITH grid AS (
    SELECT c.customer_id, w.week_start, w.week_end, w.period_key
    FROM raw_dim_customer c CROSS JOIN stg_week w
), inv AS (
    SELECT customer_id, CAST(date_trunc('week', invoice_date) AS DATE) AS week_start,
           SUM(amount) AS invoiced, COUNT(*) AS invoice_count
    FROM raw_receivable
    WHERE invoice_date >= (SELECT min(week_start) FROM stg_week)
    GROUP BY 1, 2
), col AS (
    SELECT customer_id, CAST(date_trunc('week', paid_date) AS DATE) AS week_start,
           SUM(amount) AS collected,
           SUM(amount * date_diff('day', due_date, paid_date)) AS delay_amount_days,
           SUM(CASE WHEN date_diff('day', due_date, paid_date) <= 0 THEN amount ELSE 0 END) AS coll_on_time,
           SUM(CASE WHEN date_diff('day', due_date, paid_date) BETWEEN 1 AND 15 THEN amount ELSE 0 END) AS coll_1_15,
           SUM(CASE WHEN date_diff('day', due_date, paid_date) BETWEEN 16 AND 30 THEN amount ELSE 0 END) AS coll_16_30,
           SUM(CASE WHEN date_diff('day', due_date, paid_date) > 30 THEN amount ELSE 0 END) AS coll_31p
    FROM raw_receivable
    WHERE paid_date IS NOT NULL
    GROUP BY 1, 2
), opn AS (
    SELECT r.customer_id, w.week_start,
           SUM(r.amount) AS ar_end,
           SUM(CASE WHEN date_diff('day', r.due_date, w.week_end) <= 0 THEN r.amount ELSE 0 END) AS ar_current,
           SUM(CASE WHEN date_diff('day', r.due_date, w.week_end) BETWEEN 1 AND 30 THEN r.amount ELSE 0 END) AS ar_1_30,
           SUM(CASE WHEN date_diff('day', r.due_date, w.week_end) BETWEEN 31 AND 60 THEN r.amount ELSE 0 END) AS ar_31_60,
           SUM(CASE WHEN date_diff('day', r.due_date, w.week_end) BETWEEN 61 AND 90 THEN r.amount ELSE 0 END) AS ar_61_90,
           SUM(CASE WHEN date_diff('day', r.due_date, w.week_end) > 90 THEN r.amount ELSE 0 END) AS ar_90p
    FROM raw_receivable r
    JOIN stg_week w ON r.invoice_date <= w.week_end AND (r.paid_date IS NULL OR r.paid_date > w.week_end)
    GROUP BY 1, 2
)
SELECT g.customer_id, g.week_start, g.period_key,
       COALESCE(inv.invoiced, 0) AS invoiced,
       COALESCE(inv.invoice_count, 0) AS invoice_count,
       COALESCE(col.collected, 0) AS collected,
       COALESCE(col.delay_amount_days, 0) AS delay_amount_days,
       COALESCE(col.coll_on_time, 0) AS coll_on_time,
       COALESCE(col.coll_1_15, 0) AS coll_1_15,
       COALESCE(col.coll_16_30, 0) AS coll_16_30,
       COALESCE(col.coll_31p, 0) AS coll_31p,
       COALESCE(opn.ar_end, 0) AS ar_end,
       COALESCE(opn.ar_current, 0) AS ar_current,
       COALESCE(opn.ar_1_30, 0) AS ar_1_30,
       COALESCE(opn.ar_31_60, 0) AS ar_31_60,
       COALESCE(opn.ar_61_90, 0) AS ar_61_90,
       COALESCE(opn.ar_90p, 0) AS ar_90p
FROM grid g
LEFT JOIN inv ON inv.customer_id = g.customer_id AND inv.week_start = g.week_start
LEFT JOIN col ON col.customer_id = g.customer_id AND col.week_start = g.week_start
LEFT JOIN opn ON opn.customer_id = g.customer_id AND opn.week_start = g.week_start;

-- Payables by supplier and week (the company's own payment behaviour is days paid after the due date).
CREATE OR REPLACE TABLE supplier_week AS
WITH grid AS (
    SELECT s.supplier_id, w.week_start, w.week_end, w.period_key
    FROM raw_dim_supplier s CROSS JOIN stg_week w
), inv AS (
    SELECT supplier_id, CAST(date_trunc('week', invoice_date) AS DATE) AS week_start,
           SUM(amount) AS purchases, COUNT(*) AS invoice_count
    FROM raw_payable
    WHERE invoice_date >= (SELECT min(week_start) FROM stg_week)
    GROUP BY 1, 2
), pd AS (
    SELECT supplier_id, CAST(date_trunc('week', paid_date) AS DATE) AS week_start,
           SUM(amount) AS paid,
           SUM(amount * date_diff('day', due_date, paid_date)) AS delay_amount_days
    FROM raw_payable
    WHERE paid_date IS NOT NULL
    GROUP BY 1, 2
), opn AS (
    SELECT p.supplier_id, w.week_start,
           SUM(p.amount) AS ap_end,
           SUM(CASE WHEN date_diff('day', p.due_date, w.week_end) <= 0 THEN p.amount ELSE 0 END) AS ap_current,
           SUM(CASE WHEN date_diff('day', p.due_date, w.week_end) BETWEEN 1 AND 30 THEN p.amount ELSE 0 END) AS ap_1_30,
           SUM(CASE WHEN date_diff('day', p.due_date, w.week_end) BETWEEN 31 AND 60 THEN p.amount ELSE 0 END) AS ap_31_60,
           SUM(CASE WHEN date_diff('day', p.due_date, w.week_end) BETWEEN 61 AND 90 THEN p.amount ELSE 0 END) AS ap_61_90,
           SUM(CASE WHEN date_diff('day', p.due_date, w.week_end) > 90 THEN p.amount ELSE 0 END) AS ap_90p
    FROM raw_payable p
    JOIN stg_week w ON p.invoice_date <= w.week_end AND (p.paid_date IS NULL OR p.paid_date > w.week_end)
    GROUP BY 1, 2
)
SELECT g.supplier_id, g.week_start, g.period_key,
       COALESCE(inv.purchases, 0) AS purchases,
       COALESCE(inv.invoice_count, 0) AS invoice_count,
       COALESCE(pd.paid, 0) AS paid,
       COALESCE(pd.delay_amount_days, 0) AS delay_amount_days,
       COALESCE(opn.ap_end, 0) AS ap_end,
       COALESCE(opn.ap_current, 0) AS ap_current,
       COALESCE(opn.ap_1_30, 0) AS ap_1_30,
       COALESCE(opn.ap_31_60, 0) AS ap_31_60,
       COALESCE(opn.ap_61_90, 0) AS ap_61_90,
       COALESCE(opn.ap_90p, 0) AS ap_90p
FROM grid g
LEFT JOIN inv ON inv.supplier_id = g.supplier_id AND inv.week_start = g.week_start
LEFT JOIN pd ON pd.supplier_id = g.supplier_id AND pd.week_start = g.week_start
LEFT JOIN opn ON opn.supplier_id = g.supplier_id AND opn.week_start = g.week_start;

-- Closing and lowest balance of each bank account by week.
CREATE OR REPLACE TABLE account_week AS
SELECT b.account_id, w.week_start, w.period_key,
       MAX(CASE WHEN CAST(b.balance_date AS DATE) = w.week_end THEN b.closing_balance END) AS closing_balance,
       MIN(b.closing_balance) AS min_balance
FROM stg_week w
JOIN raw_bank_balance b ON CAST(b.balance_date AS DATE) BETWEEN w.week_start AND w.week_end
GROUP BY 1, 2, 3;
