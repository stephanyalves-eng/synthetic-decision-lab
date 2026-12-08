# SDL Integrity: data dictionary and entity model

**Status: implemented (M1 to M4, 2026-12-08).** Generator: `src/generation/generator.py`; contracts:
`src/generation/contracts.py`; build: `python projects/05-sdl-integrity/src/generation/build_dataset.py --env demo`.
Counts are demo-mode targets from `config.yaml` and scale through `GenerationConfig.count()`, except
categories, departments, approval levels and employees, which are structural. All data is synthetic.
Definitions, the three-way match, the alert taxonomy and the evaluation rules are in
[kpi_definitions.md](kpi_definitions.md).

Window: 2024-01-01 to 2025-12-31. Money in CU (generic currency unit), `float` rounded to 0.01.
Account numbers are synthetic tokens (`ACCT-` plus 8 digits); there are no real bank details.

## Layers and origin

| Layer | Tables | `data_origin` |
|---|---|---|
| raw (generated) | dim_period, dim_category, dim_department, dim_employee, dim_supplier, vendor_bank_account, vendor_change_event, purchase_order, approval, goods_receipt, invoice, payment, investigation_case | synthetic_fact |
| curated (DuckDB, M3) | invoice_match, invoice_features, alert, invoice_rule_hit, invoice_risk, po_risk, payment_risk, case_fact | analytical_estimate (case_fact: synthetic_fact) |
| analytical output (M4) | model_score, model_evaluation, pr_curve, recall_by_class, rule_precision | analytical_estimate |
| scenario (M4) | triage_run, scenario_kpi, scenario_delta | scenario |
| ground truth (never a model input) | gt_scheme, gt_document_label | synthetic_fact |

Alerts are `analytical_estimate`: they are this project's rules applied to the synthetic facts, not
facts of the synthetic company. The company's own case log (`investigation_case`) is a fact.

## Entity relationship diagram

```mermaid
erDiagram
  dim_category ||--o{ dim_supplier : "primary category"
  dim_supplier ||--o{ vendor_bank_account : "paid to"
  dim_supplier ||--o{ vendor_change_event : "master data changes"
  dim_employee ||--o{ vendor_change_event : "changed_by / approved_by"
  dim_department ||--o{ dim_employee : employs
  dim_department ||--o{ purchase_order : "raised by"
  dim_category ||--o{ purchase_order : "spend category"
  dim_supplier ||--o{ purchase_order : "ordered from"
  dim_employee ||--o{ purchase_order : "requester / buyer"
  purchase_order ||--o{ approval : "approved by"
  dim_employee ||--o{ approval : approver
  purchase_order ||--o{ goods_receipt : "received as"
  purchase_order |o--o{ invoice : "billed as (null = non-PO)"
  dim_supplier ||--o{ invoice : "bills"
  payment |o--o{ invoice : "pays (null = open)"
  dim_supplier ||--o{ payment : "paid"
  vendor_bank_account ||--o{ payment : "to account"
  invoice ||--o{ investigation_case : "may be reviewed"
  dim_period ||--o{ invoice : "posting month"
  gt_scheme ||--o{ gt_document_label : "touches"
```

The diagram lives here (rendered by GitHub) rather than as a file in `assets/diagrams`, as in SDL
Control and SDL Performance, so there is one copy to keep in step.

## Raw tables

Types: `int`, `str`, `date`, `timestamp`, `float`, `bool`. Nullable only where stated.

### dim_period
PK `period_key` (year x 100 + month). 24 rows. period_key, year, quarter, month, month_label
("2024-03"), period_start, period_end.

### dim_category
PK `category_id`. 8 rows (structural). category_id, category_name, is_goods (bool), po_share,
recurring (`none`, `fixed`, `variable`), department_id (the department that usually buys it).

### dim_department
PK `department_id`. 6 rows. department_id, department_name.

### dim_employee
PK `employee_id`. Structural (about 100 rows). employee_id, employee_name ("Employee 001"), role
(`requester`, `buyer`, `approver`, `ap_clerk`), department_id (FK), approval_level (0 to 4; 0 for
everyone who is not an approver), payroll_account (synthetic token, used only by rule R09).

### dim_supplier
PK `supplier_id`. 2,000 demo. supplier_id, supplier_name ("Supplier 00001"), category_id (FK),
region, onboarding_date (before the window for most; in the window for about 10% and for ghost
vendors), payment_terms_days (30, 45, 60).

### vendor_bank_account
PK `bank_account_id`. One per supplier at onboarding plus one per bank change. bank_account_id,
supplier_id (FK), account_number (token), valid_from (date), valid_to (date, nullable = still
valid). Validity intervals of a supplier do not overlap (identity 6).

### vendor_change_event
PK `change_id`. change_id, supplier_id (FK), change_type (`bank_account`, `address`, `contact`,
`payment_terms`), change_ts, changed_by (FK employee), approved_by (FK employee, nullable),
new_bank_account_id (FK, only for bank changes).

### purchase_order
PK `po_id`. 80,000 demo before schemes. po_id, supplier_id, requester_id, buyer_id, department_id,
category_id, po_date (date), po_amount (> 0).

### approval
PK `approval_id`. One per PO and per non-PO invoice. approval_id, document_type (`po`, `invoice`),
document_id, approver_id (FK employee), approval_ts (timestamp).

### goods_receipt
PK `receipt_id`. One or two per PO (none for some scheme POs). receipt_id, po_id (FK), receipt_date,
received_amount (> 0).

### invoice
PK `invoice_id`. 250,000 demo before schemes. invoice_id, supplier_id (FK), po_id (FK, nullable =
non-PO), invoice_number (the supplier's own reference, text), invoice_date, posted_ts (timestamp),
due_date, amount (> 0), posted_by (FK employee, an AP clerk), payment_id (FK, nullable = unpaid at
the end of the window).

### payment
PK `payment_id`. About 25,000 demo (a consequence of the payment runs). payment_id, supplier_id,
bank_account_id (FK), payment_date, amount (= sum of its invoices), invoice_count, released_by (FK
employee).

### investigation_case
PK `case_id`. 1,200 demo. case_id, document_type (`invoice`), document_id, source (`audit_sample`,
`hotline`), opened_date, closed_date (nullable = open), outcome (nullable while open:
`no_issue`, `error_corrected`, `recovery_requested`, `referred`), analyst_id (FK employee).

## Ground truth (data/ground_truth; never loaded by a model or by Power BI)

### gt_scheme
PK `scheme_id`. scheme_id, anomaly_class (section 6 of kpi_definitions.md), supplier_id,
start_date, exposure (CU).

### gt_document_label
PK (`document_type`, `document_id`, `scheme_id`). document_type (`invoice`, `po`, `payment`,
`supplier`, `vendor_change`, `receipt`), document_id, scheme_id, anomaly_class.

## Curated, analytical and scenario tables

Written to `data/curated/*.parquet` by `build_dataset.py`. Curated tables come from `sql/10_staging.sql`
to `sql/40_features.sql` (DuckDB); analytical and scenario tables from `src/analytics/run_analytics.py`.
Tables written by M4 carry `data_origin` and `scenario_key` (empty outside scenarios).

| Table | Grain | Columns |
|---|---|---|
| `invoice_match` | invoice | invoice_id, po_id, period_key, amount, cum_invoiced, received_asof, excess, match_status (`matched`, `price_variance`, `no_receipt`, `no_po`) |
| `invoice_features` | invoice | invoice_id, period_key, posted_date and the 20 model features (model card); only documents posted before the invoice are read |
| `alert` | rule x document | alert_id, rule_id, rule_code, family, severity, document_type (`invoice`, `po`, `payment`, `supplier`), document_id, alert_date, period_key, supplier_id, category_id, amount |
| `invoice_rule_hit` | invoice x rule | invoice_id, rule_id: the invoice's own hits and those of its PO, supplier and payment |
| `invoice_risk` | invoice | invoice_id, period_key, posted_date, supplier_id, category_id, department_id, po_id, has_po, payment_id, amount, match_status, rule_count, rule_score, risk_tier (`none`, `low`, `medium`, `high`), rule_ids |
| `po_risk` | purchase order | po_id, period_key, po_date, supplier_id, category_id, department_id, requester_id, approver_id, po_amount, required_level, approver_level, has_policy_exception |
| `payment_risk` | payment | payment_id, period_key, payment_date, supplier_id, category_id, amount, invoice_count, is_high_risk |
| `case_fact` | case | case_id, invoice_id, supplier_id, category_id, source, opened_date, closed_date, opened_period_key, closed_period_key, resolution_days, outcome |
| `model_score` | invoice | invoice_id, period_key, posted_date, split, amount, rule_score, iforest_score, iforest_flag, rules_flag, combined_flag, priority (expected exposure, CU) |
| `model_evaluation` | method x split | invoices, positives, prevalence, flagged, tp, fp, tn, fn, precision, recall, false_positive_rate, f1, exposure_flagged, exposure_total, exposure_capture, average_precision |
| `recall_by_class` | method x split x class | anomaly_class, labelled, flagged, recall |
| `pr_curve` | method x split x point | recall, precision (up to 50 points) |
| `rule_precision` | rule (and `IF`) | hits, precision, exposure_yield on validation |
| `triage_run` | scenario x replication | investigated, true_hits, false_positives, exposure_found, expired, backlog_end, hit_rate, exposure_found_share, scheme_invoices_found_share |
| `scenario_kpi` | scenario x KPI | scenario_name, kpi, kpi_label, mean, ci_low, ci_high, p05, p95 |
| `scenario_delta` | scenario x KPI | difference to T1, paired: baseline_mean, delta_mean, ci_low, ci_high |

`model_score` holds no label: labels, classes and exposure stay in memory inside the evaluation and
reach disk only as the aggregates above.
