-- Curated: three-way match per invoice (docs/kpi_definitions.md section 3).
-- cum_invoiced: this invoice plus every earlier-posted invoice on the same PO (posted_ts, then
-- invoice_id). received_asof: receipts dated on or before the posting date.

CREATE OR REPLACE TABLE invoice_match AS
WITH cum AS (
  SELECT invoice_id, po_id, posted_date, period_key, amount,
         sum(amount) OVER (PARTITION BY po_id ORDER BY posted_ts, invoice_id
                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) AS cum_invoiced
  FROM stg_invoice
  WHERE has_po
),
rec AS (
  SELECT c.invoice_id, coalesce(sum(r.received_amount), 0) AS received_asof
  FROM cum c
  LEFT JOIN stg_receipt r ON r.po_id = c.po_id AND r.receipt_date <= c.posted_date
  GROUP BY c.invoice_id
),
po_inv AS (
  SELECT c.invoice_id, c.po_id, c.period_key, c.amount,
         round(c.cum_invoiced, 2) AS cum_invoiced,
         round(r.received_asof, 2) AS received_asof,
         round(c.cum_invoiced - r.received_asof, 2) AS excess
  FROM cum c JOIN rec r USING (invoice_id)
)
SELECT invoice_id, po_id, period_key, amount, cum_invoiced, received_asof, excess,
       CASE
         WHEN received_asof = 0 THEN 'no_receipt'
         WHEN excess > (SELECT price_tolerance FROM params) * received_asof
              AND excess >= (SELECT price_tolerance_min_cu FROM params) THEN 'price_variance'
         ELSE 'matched'
       END AS match_status
FROM po_inv
UNION ALL
SELECT invoice_id, NULL, period_key, amount, NULL, NULL, NULL, 'no_po'
FROM stg_invoice
WHERE NOT has_po;
