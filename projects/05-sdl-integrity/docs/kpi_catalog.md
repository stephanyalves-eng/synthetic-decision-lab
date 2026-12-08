# SDL Integrity: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Every KPI is a count, a sum or a ratio of sums over the curated rows of the selection
(`invoice_risk`, `alert`, `po_risk`, `payment_risk`, `case_fact`, `model_evaluation`), so a month,
a category or a supplier is always the sum of its parts. The three-way match, the alert taxonomy and
the evaluation rules are in [kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_intg_kpis.py` (hand-computed fixtures) and `tests/integration/test_intg_curated.py`
(independent pandas rebuild of the rules from the raw tables). An alert is a suspicion, never a
finding, and model KPIs measure agreement with injected synthetic schemes, not with real fraud.

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `invoice_count` | Invoices | count | invoice | Volume |
| `invoice_value` | Invoice Value | CU | invoice | Volume |
| `alert_count` | Alerts | count | alert | Exceptions and alerts |
| `duplicate_invoice_alerts` | Duplicate Invoice Alerts | count | alert | Exceptions and alerts |
| `alerted_invoice_count` | Alerted Invoices | count | invoice | Exceptions and alerts |
| `alerted_invoice_value` | Alerted Invoice Value | CU | invoice | Exceptions and alerts |
| `alert_rate` | Alert Rate | ratio | invoice | Exceptions and alerts |
| `unmatched_invoice_value` | Unmatched Invoice Value | CU | invoice | Exceptions and alerts |
| `unmatched_invoice_rate` | Unmatched Invoice Rate | ratio | invoice | Exceptions and alerts |
| `po_count` | Purchase Orders | count | purchase order | Volume |
| `policy_exception_rate` | Policy Exception Rate | ratio | purchase order | Exceptions and alerts |
| `payment_value` | Payment Value | CU | payment | Volume |
| `high_risk_payment_exposure` | High-Risk Payment Exposure | CU | payment | Exceptions and alerts |
| `cases_opened` | Cases Opened | count | case | Case resolution |
| `exception_resolution_time` | Exception Resolution Time | days | case | Case resolution |
| `investigation_backlog` | Investigation Backlog | count | case | Case resolution |
| `case_finding_rate` | Case Finding Rate | ratio | case | Case resolution |
| `model_precision` | Model Precision | ratio | method x split | Model performance |
| `model_recall` | Model Recall | ratio | method x split | Model performance |
| `false_positive_rate` | False Positive Rate | ratio | method x split | Model performance |
| `exposure_capture` | Exposure Capture | ratio | method x split | Model performance |

### Invoices (`invoice_count`)

- **Definition:** Supplier invoices posted by AP.
- **Formula:** count(invoice)
- **Grain:** invoice. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Volume
- **Filters and scope:** Month or year of AP posting; spend category; supplier.

### Invoice Value (`invoice_value`)

- **Definition:** Amount of the invoices posted.
- **Formula:** sum(invoice.amount)
- **Grain:** invoice. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Volume
- **Filters and scope:** Month or year of AP posting; spend category; supplier.

### Alerts (`alert_count`)

- **Definition:** Rule alerts raised: one per rule and document (invoice, purchase order or payment).
- **Formula:** count(alert)
- **Grain:** alert. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month of the alert date (posting, PO or payment date); category; supplier.
- **Expected behavior:** An alert is a suspicion that deserves a look, never a finding.

### Duplicate Invoice Alerts (`duplicate_invoice_alerts`)

- **Definition:** Alerts of the duplicate rules: exact (R01) and near (R02) duplicates.
- **Formula:** count(alert where rule in R01, R02)
- **Grain:** alert. **Unit:** count. **Direction:** lower is better.
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month of posting; category; supplier.

### Alerted Invoices (`alerted_invoice_count`)

- **Definition:** Invoices with at least one rule hit of their own, of their purchase order or of their payment.
- **Formula:** count(invoice where rule_count > 0)
- **Grain:** invoice. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month or year of AP posting; spend category; supplier.
- **Expected behavior:** Payment rules reach an invoice when it is paid, after posting.

### Alerted Invoice Value (`alerted_invoice_value`)

- **Definition:** Amount of the alerted invoices.
- **Formula:** sum(amount where rule_count > 0)
- **Grain:** invoice. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month or year of AP posting; spend category; supplier.

### Alert Rate (`alert_rate`)

- **Definition:** Share of invoices that are alerted.
- **Formula:** Alerted Invoices / Invoices
- **Grain:** invoice. **Unit:** ratio. **Direction:** neither (context).
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month or year of AP posting; spend category; supplier.
- **Expected behavior:** NaN when there is no invoice in the selection.

### Unmatched Invoice Value (`unmatched_invoice_value`)

- **Definition:** Amount of PO invoices that fail the three-way match: billed above what was received beyond tolerance, or with nothing received.
- **Formula:** sum(amount where match_status in price_variance, no_receipt)
- **Grain:** invoice. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month or year of AP posting; spend category; supplier.
- **Expected behavior:** Non-PO invoices are outside the match (match_status no_po).

### Unmatched Invoice Rate (`unmatched_invoice_rate`)

- **Definition:** Unmatched invoice value as a share of the value of PO invoices.
- **Formula:** Unmatched Invoice Value / sum(amount of PO invoices)
- **Grain:** invoice. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month or year of AP posting; spend category; supplier.

### Purchase Orders (`po_count`)

- **Definition:** Purchase orders raised.
- **Formula:** count(purchase_order)
- **Grain:** purchase order. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Volume
- **Filters and scope:** Month of the PO date; category; supplier.

### Policy Exception Rate (`policy_exception_rate`)

- **Definition:** Share of purchase orders with a policy alert: split below a limit (R03), approved above the approver's limit (R04) or self-approved (R05).
- **Formula:** POs with an R03, R04 or R05 alert / POs
- **Grain:** purchase order. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month of the PO date; category; supplier.
- **Expected behavior:** A policy exception is a breach of the delegation of authority, not a loss.

### Payment Value (`payment_value`)

- **Definition:** Amount paid.
- **Formula:** sum(payment.amount)
- **Grain:** payment. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Volume
- **Filters and scope:** Month of the payment date; category; supplier.

### High-Risk Payment Exposure (`high_risk_payment_exposure`)

- **Definition:** Amount of payments that carry a high-severity rule hit, on the payment itself (R08, R09) or on any invoice it pays (R01, R04, R05).
- **Formula:** sum(payment.amount where is_high_risk)
- **Grain:** payment. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Exceptions and alerts
- **Filters and scope:** Month of the payment date; category; supplier.
- **Expected behavior:** Each payment counts once whatever the number of hits.

### Cases Opened (`cases_opened`)

- **Definition:** Investigation cases opened by the synthetic company (sample audits and hotline tips).
- **Formula:** count(case where opened in the selection)
- **Grain:** case. **Unit:** count. **Direction:** neither (context).
- **Display folder:** Case resolution
- **Filters and scope:** Month of opening; category and supplier of the reviewed invoice.

### Exception Resolution Time (`exception_resolution_time`)

- **Definition:** Mean days from opening to closing, over the cases closed in the selection.
- **Formula:** sum(closed_date - opened_date) / count(closed cases)
- **Grain:** case. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Case resolution
- **Filters and scope:** Month of closing; category; supplier.
- **Expected behavior:** Open cases are excluded (they count in the backlog).

### Investigation Backlog (`investigation_backlog`)

- **Definition:** Cases opened on or before the last day of the selection and not closed by then.
- **Formula:** count(case where opened <= end and (closed is null or closed > end))
- **Grain:** case. **Unit:** count. **Direction:** lower is better.
- **Display folder:** Case resolution
- **Filters and scope:** End = last day of the month, 31 December of the year, or 2025-12-31 for the whole window; category; supplier.

### Case Finding Rate (`case_finding_rate`)

- **Definition:** Share of closed cases whose outcome is not no_issue (error corrected, recovery requested or referred).
- **Formula:** closed cases with outcome <> no_issue / closed cases
- **Grain:** case. **Unit:** ratio. **Direction:** neither (context).
- **Display folder:** Case resolution
- **Filters and scope:** Month of closing; category; supplier.
- **Expected behavior:** Referred means sent to a further review; it is not a fraud finding.

### Model Precision (`model_precision`)

- **Definition:** Share of flagged invoices that belong to an injected scheme.
- **Formula:** TP / (TP + FP)
- **Grain:** method x split. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Model performance
- **Filters and scope:** One method and one split (train, validation, test); NaN with a month, year, category or supplier selected.
- **Expected behavior:** Compare with the prevalence: with about 2% positives, chance precision is about 2%.

### Model Recall (`model_recall`)

- **Definition:** Share of scheme invoices that are flagged.
- **Formula:** TP / (TP + FN)
- **Grain:** method x split. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Model performance
- **Filters and scope:** One method and one split (train, validation, test); NaN with a month, year, category or supplier selected.

### False Positive Rate (`false_positive_rate`)

- **Definition:** Share of clean invoices that are flagged.
- **Formula:** FP / (FP + TN)
- **Grain:** method x split. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Model performance
- **Filters and scope:** One method and one split (train, validation, test); NaN with a month, year, category or supplier selected.

### Exposure Capture (`exposure_capture`)

- **Definition:** Share of the injected money at risk that sits on flagged invoices.
- **Formula:** exposure on flagged scheme invoices / all scheme exposure
- **Grain:** method x split. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Model performance
- **Filters and scope:** One method and one split (train, validation, test); NaN with a month, year, category or supplier selected.
- **Expected behavior:** Policy schemes have no exposure and do not count here.
