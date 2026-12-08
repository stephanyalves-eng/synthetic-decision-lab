-- Staging: typed views over the raw tables registered as raw_<table>.
-- Synthetic data only. Parameter tables registered by src/transformations/curated.py from
-- config.yaml: params (one row: detection parameters), rules (the alert taxonomy) and
-- approval_levels (level, max_amount; null = no limit). Money is also carried in integer cents so
-- equality tests (duplicates) are exact.

CREATE OR REPLACE VIEW stg_supplier AS
SELECT supplier_id, category_id, region, CAST(onboarding_date AS DATE) AS onboarding_date,
       payment_terms_days
FROM raw_dim_supplier;

-- Required approval level of an amount: the smallest level whose limit covers it.
CREATE OR REPLACE MACRO required_level(a) AS (
  SELECT min(level) FROM approval_levels WHERE max_amount IS NULL OR max_amount >= a
);

CREATE OR REPLACE VIEW stg_invoice AS
SELECT i.invoice_id, i.supplier_id, i.po_id, i.po_id IS NOT NULL AS has_po,
       i.invoice_number,
       regexp_replace(upper(i.invoice_number), '[^A-Z0-9]', '', 'g') AS norm_number,
       CAST(i.invoice_date AS DATE) AS invoice_date,
       i.posted_ts, CAST(i.posted_ts AS DATE) AS posted_date,
       year(i.posted_ts) * 100 + month(i.posted_ts) AS period_key,
       hour(i.posted_ts) AS posting_hour, isodow(i.posted_ts) AS posting_isodow,
       CAST(i.due_date AS DATE) AS due_date,
       i.amount, CAST(round(i.amount * 100) AS BIGINT) AS amount_cents,
       i.posted_by, i.payment_id, s.category_id, s.onboarding_date
FROM raw_invoice i JOIN stg_supplier s USING (supplier_id);

CREATE OR REPLACE VIEW stg_po AS
SELECT p.po_id, p.supplier_id, p.requester_id, p.buyer_id, p.department_id, p.category_id,
       CAST(p.po_date AS DATE) AS po_date,
       year(p.po_date) * 100 + month(p.po_date) AS period_key,
       p.po_amount, required_level(p.po_amount) AS required_level,
       a.approver_id, coalesce(e.approval_level, 0) AS approver_level
FROM raw_purchase_order p
JOIN raw_approval a ON a.document_type = 'po' AND a.document_id = p.po_id
LEFT JOIN raw_dim_employee e ON e.employee_id = a.approver_id;

CREATE OR REPLACE VIEW stg_receipt AS
SELECT receipt_id, po_id, CAST(receipt_date AS DATE) AS receipt_date, received_amount
FROM raw_goods_receipt;

CREATE OR REPLACE VIEW stg_payment AS
SELECT p.payment_id, p.supplier_id, s.category_id, p.bank_account_id,
       CAST(p.payment_date AS DATE) AS payment_date,
       year(p.payment_date) * 100 + month(p.payment_date) AS period_key,
       p.amount, p.invoice_count,
       b.account_number, CAST(b.valid_from AS DATE) AS account_valid_from
FROM raw_payment p
JOIN raw_vendor_bank_account b USING (bank_account_id)
JOIN stg_supplier s ON s.supplier_id = p.supplier_id;

CREATE OR REPLACE VIEW stg_bank_account AS
SELECT bank_account_id, supplier_id, account_number, CAST(valid_from AS DATE) AS valid_from,
       CAST(valid_to AS DATE) AS valid_to
FROM raw_vendor_bank_account;
