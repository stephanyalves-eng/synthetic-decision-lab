-- Alerts: the rule taxonomy R01 to R12 (docs/kpi_definitions.md section 4; config.yaml
-- detection.rules). One row per (rule, document). Every rule uses only information available at
-- its alert date: earlier postings and receipts up to the posting date for invoice rules, the
-- vendor master as of the payment date for payment rules. Alerts are suspicions, not findings.

CREATE OR REPLACE TABLE alert_raw AS
WITH
inv AS (SELECT * FROM stg_invoice),
-- R01: same supplier, normalized number, amount and invoice date as an earlier posting
r01 AS (
  SELECT invoice_id FROM (
    SELECT invoice_id,
           row_number() OVER (PARTITION BY supplier_id, norm_number, amount_cents, invoice_date
                              ORDER BY posted_ts, invoice_id) AS rn
    FROM inv) WHERE rn > 1
),
-- R02: not R01; same supplier and amount, invoice dates at most N days apart, another number,
-- posted earlier
r02 AS (
  SELECT DISTINCT i.invoice_id
  FROM inv i
  JOIN inv j ON j.supplier_id = i.supplier_id AND j.amount_cents = i.amount_cents
            AND j.norm_number <> i.norm_number
            AND abs(datediff('day', j.invoice_date, i.invoice_date))
                <= (SELECT duplicate_window_days FROM params)
            AND (j.posted_ts < i.posted_ts OR (j.posted_ts = i.posted_ts AND j.invoice_id < i.invoice_id))
  WHERE i.invoice_id NOT IN (SELECT invoice_id FROM r01)
),
-- R03: PO in [min share, 1) of a level limit and another PO of the same requester and supplier in
-- the same band within N days
band AS (
  SELECT p.po_id, p.requester_id, p.supplier_id, p.po_date, l.level AS band_level
  FROM stg_po p
  JOIN approval_levels l
    ON l.max_amount IS NOT NULL
   AND p.po_amount >= (SELECT split_min_share_of_limit FROM params) * l.max_amount
   AND p.po_amount < l.max_amount
),
r03 AS (
  SELECT DISTINCT a.po_id
  FROM band a JOIN band b
    ON a.requester_id = b.requester_id AND a.supplier_id = b.supplier_id
   AND a.band_level = b.band_level AND a.po_id <> b.po_id
   AND abs(datediff('day', a.po_date, b.po_date)) <= (SELECT split_window_days FROM params)
),
-- R08: the paid account became valid at most N days before the payment, after an earlier account
r08 AS (
  SELECT p.payment_id FROM stg_payment p
  WHERE p.account_valid_from >= p.payment_date - to_days(CAST((SELECT bank_change_window_days FROM params) AS INTEGER))
    AND EXISTS (SELECT 1 FROM stg_bank_account b
                WHERE b.supplier_id = p.supplier_id AND b.valid_from < p.account_valid_from)
),
-- R09: the paid account number also belongs to another supplier or to an employee
r09 AS (
  SELECT p.payment_id FROM stg_payment p
  WHERE EXISTS (SELECT 1 FROM stg_bank_account b
                WHERE b.account_number = p.account_number AND b.supplier_id <> p.supplier_id)
     OR p.account_number IN (SELECT payroll_account FROM raw_dim_employee)
)
SELECT 'R01' AS rule_id, 'invoice' AS document_type, invoice_id AS document_id FROM r01
UNION ALL SELECT 'R02', 'invoice', invoice_id FROM r02
UNION ALL SELECT 'R03', 'po', po_id FROM r03
UNION ALL SELECT 'R04', 'po', po_id FROM stg_po WHERE approver_level < required_level
UNION ALL SELECT 'R05', 'po', po_id FROM stg_po WHERE approver_id = requester_id
UNION ALL SELECT 'R06', 'invoice', invoice_id FROM invoice_match WHERE match_status = 'price_variance'
UNION ALL SELECT 'R07', 'invoice', invoice_id FROM invoice_match WHERE match_status = 'no_receipt'
UNION ALL SELECT 'R08', 'payment', payment_id FROM r08
UNION ALL SELECT 'R09', 'payment', payment_id FROM r09
UNION ALL SELECT 'R10', 'invoice', invoice_id FROM inv
  WHERE NOT has_po AND posted_date < onboarding_date + to_days(CAST((SELECT new_vendor_days FROM params) AS INTEGER))
UNION ALL SELECT 'R11', 'invoice', invoice_id FROM inv
  WHERE NOT has_po AND (posting_hour >= (SELECT off_hours_start FROM params)
                        OR posting_hour < (SELECT off_hours_end FROM params)
                        OR posting_isodow >= 6)
UNION ALL SELECT 'R12', 'invoice', invoice_id FROM inv
  WHERE NOT has_po
    AND amount >= (SELECT threshold_low FROM params) * (SELECT max_amount FROM approval_levels WHERE level = 1)
    AND amount < (SELECT threshold_high FROM params) * (SELECT max_amount FROM approval_levels WHERE level = 1);

-- Documents of every level in one shape: date, month, supplier, category, amount.
CREATE OR REPLACE VIEW stg_document AS
SELECT 'invoice' AS document_type, invoice_id AS document_id, posted_date AS document_date,
       period_key, supplier_id, category_id, amount FROM stg_invoice
UNION ALL
SELECT 'po', po_id, po_date, period_key, supplier_id, category_id, po_amount FROM stg_po
UNION ALL
SELECT 'payment', payment_id, payment_date, period_key, supplier_id, category_id, amount FROM stg_payment;

CREATE OR REPLACE TABLE alert AS
SELECT row_number() OVER (ORDER BY d.document_date, a.rule_id, a.document_type, a.document_id) AS alert_id,
       a.rule_id, r.code AS rule_code, r.family, r.severity,
       a.document_type, a.document_id, d.document_date AS alert_date, d.period_key,
       d.supplier_id, d.category_id, d.amount
FROM alert_raw a
JOIN rules r USING (rule_id)
JOIN stg_document d USING (document_type, document_id);

-- Every invoice inherits the alerts of its PO and of its payment.
CREATE OR REPLACE TABLE invoice_rule_hit AS
SELECT DISTINCT invoice_id, rule_id FROM (
  SELECT document_id AS invoice_id, rule_id FROM alert_raw WHERE document_type = 'invoice'
  UNION ALL
  SELECT i.invoice_id, a.rule_id FROM alert_raw a JOIN stg_invoice i
    ON a.document_type = 'po' AND i.po_id = a.document_id
  UNION ALL
  SELECT i.invoice_id, a.rule_id FROM alert_raw a JOIN stg_invoice i
    ON a.document_type = 'payment' AND i.payment_id = a.document_id
);

CREATE OR REPLACE TABLE invoice_risk AS
WITH hits AS (
  SELECT h.invoice_id, count(*) AS rule_count,
         sum(w.weight) AS rule_score,
         max(CASE r.severity WHEN 'high' THEN 3 WHEN 'medium' THEN 2 ELSE 1 END) AS tier_rank,
         string_agg(h.rule_id, ' ' ORDER BY h.rule_id) AS rule_ids
  FROM invoice_rule_hit h JOIN rules r USING (rule_id)
  JOIN severity_weights w ON w.severity = r.severity
  GROUP BY h.invoice_id
)
SELECT i.invoice_id, i.period_key, i.posted_date, i.supplier_id, i.category_id,
       coalesce(p.department_id, c.department_id) AS department_id,
       i.po_id, i.has_po, i.payment_id, i.amount, m.match_status,
       coalesce(h.rule_count, 0) AS rule_count, coalesce(h.rule_score, 0) AS rule_score,
       CASE h.tier_rank WHEN 3 THEN 'high' WHEN 2 THEN 'medium' WHEN 1 THEN 'low' ELSE 'none' END AS risk_tier,
       coalesce(h.rule_ids, '') AS rule_ids
FROM stg_invoice i
JOIN invoice_match m USING (invoice_id)
LEFT JOIN hits h USING (invoice_id)
LEFT JOIN stg_po p ON p.po_id = i.po_id
JOIN raw_dim_category c ON c.category_id = i.category_id;

CREATE OR REPLACE TABLE po_risk AS
SELECT p.po_id, p.period_key, p.po_date, p.supplier_id, p.category_id, p.department_id,
       p.requester_id, p.approver_id, p.po_amount, p.required_level, p.approver_level,
       EXISTS (SELECT 1 FROM alert_raw a WHERE a.document_type = 'po' AND a.document_id = p.po_id
               AND a.rule_id IN ('R03', 'R04', 'R05')) AS has_policy_exception
FROM stg_po p;

CREATE OR REPLACE TABLE payment_risk AS
SELECT p.payment_id, p.period_key, p.payment_date, p.supplier_id, p.category_id, p.amount,
       p.invoice_count,
       EXISTS (SELECT 1 FROM stg_invoice i JOIN invoice_rule_hit h USING (invoice_id)
               JOIN rules r USING (rule_id)
               WHERE i.payment_id = p.payment_id AND r.severity = 'high') AS is_high_risk
FROM stg_payment p;

-- The company's case log with the reviewed invoice's month, supplier and category.
CREATE OR REPLACE TABLE case_fact AS
SELECT c.case_id, c.document_id AS invoice_id, i.supplier_id, i.category_id, c.source,
       CAST(c.opened_date AS DATE) AS opened_date, CAST(c.closed_date AS DATE) AS closed_date,
       year(c.opened_date) * 100 + month(c.opened_date) AS opened_period_key,
       CASE WHEN c.closed_date IS NULL THEN NULL
            ELSE year(c.closed_date) * 100 + month(c.closed_date) END AS closed_period_key,
       datediff('day', CAST(c.opened_date AS DATE), CAST(c.closed_date AS DATE)) AS resolution_days,
       c.outcome
FROM raw_investigation_case c JOIN stg_invoice i ON i.invoice_id = c.document_id;
