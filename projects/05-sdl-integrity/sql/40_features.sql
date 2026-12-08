-- Model features per invoice (docs/model_card.md). Only information known when the invoice is
-- posted: the invoice itself, earlier invoices of the supplier, receipts and the PO approval up to
-- the posting date, and the vendor master as of that date. No label, no alert, no payment, no case.

CREATE OR REPLACE TABLE invoice_features AS
WITH
inv AS (SELECT * FROM stg_invoice),
hist AS (
  SELECT invoice_id,
         count(*) OVER w_all - 1 AS supplier_prior_invoices,
         (sum(ln(amount)) OVER w_all - ln(amount)) / nullif(count(*) OVER w_all - 1, 0) AS supplier_mean_log_amount,
         count(*) OVER (PARTITION BY supplier_id, amount_cents ORDER BY posted_ts, invoice_id
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) - 1 AS same_amount_prior,
         count(*) OVER (PARTITION BY supplier_id, norm_number ORDER BY posted_ts, invoice_id
                        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) - 1 AS same_number_prior
  FROM inv
  WINDOW w_all AS (PARTITION BY supplier_id ORDER BY posted_ts, invoice_id
                   ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
),
same30 AS (
  SELECT i.invoice_id, count(j.invoice_id) AS same_amount_30d
  FROM inv i
  LEFT JOIN inv j ON j.supplier_id = i.supplier_id AND j.amount_cents = i.amount_cents
                 AND (j.posted_ts < i.posted_ts OR (j.posted_ts = i.posted_ts AND j.invoice_id < i.invoice_id))
                 AND j.posted_date >= i.posted_date - INTERVAL 30 DAY
  GROUP BY i.invoice_id
),
bank AS (
  SELECT i.invoice_id, max(b.valid_from) AS account_since
  FROM inv i JOIN stg_bank_account b
    ON b.supplier_id = i.supplier_id AND b.valid_from <= i.posted_date
  GROUP BY i.invoice_id
)
SELECT i.invoice_id, i.period_key, i.posted_date,
       ln(i.amount) AS log_amount,
       CAST(i.has_po AS INTEGER) AS has_po,
       coalesce(ln(i.amount) - h.supplier_mean_log_amount, 0) AS amount_vs_supplier,
       ln(1 + h.supplier_prior_invoices) AS log_supplier_prior_invoices,
       datediff('day', i.onboarding_date, i.posted_date) AS supplier_age_days,
       coalesce(datediff('day', b.account_since, i.posted_date), 9999) AS days_since_bank_change,
       CAST(i.posting_isodow >= 6 AS INTEGER) AS is_weekend,
       i.posting_hour,
       CAST(i.amount_cents % 10000 = 0 AS INTEGER) AS is_round_100,
       i.amount / (SELECT max_amount FROM approval_levels WHERE level = 1) AS amount_vs_level1,
       datediff('day', i.invoice_date, i.posted_date) AS days_invoice_to_post,
       coalesce(datediff('day', p.po_date, i.invoice_date), -1) AS days_po_to_invoice,
       coalesce(m.cum_invoiced / p.po_amount, 0) AS invoiced_vs_po,
       coalesce(m.excess / nullif(m.received_asof, 0), CASE WHEN i.has_po THEN 1 ELSE 0 END) AS excess_vs_received,
       CAST(m.match_status = 'no_receipt' AS INTEGER) AS no_receipt,
       h.same_amount_prior, s.same_amount_30d, h.same_number_prior,
       coalesce(greatest(p.required_level - p.approver_level, 0), 0) AS approval_gap,
       coalesce(CAST(p.approver_id = p.requester_id AS INTEGER), 0) AS self_approved
FROM inv i
JOIN hist h USING (invoice_id)
JOIN same30 s USING (invoice_id)
JOIN invoice_match m USING (invoice_id)
LEFT JOIN bank b USING (invoice_id)
LEFT JOIN stg_po p ON p.po_id = i.po_id;
