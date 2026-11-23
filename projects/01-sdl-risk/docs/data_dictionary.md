# SDL Risk: data dictionary and entity model

**Status: the 11 raw tables, 2 ground-truth tables and the 2 curated tables (`risk_assessment` 48,000 rows, `risk_reason` about 162,000 rows at demo scale) are implemented and generated (dev and demo scale, 68 contract checks pass). `history_months` was added to `risk_assessment` after the original design.** Counts are demo-mode targets from the blueprint and scale through `GenerationConfig.count()`; demo output matches them exactly (supplier_location, corrective_action and gt_injected_anomaly are derived, not targeted). Not implemented from the design below: contextual anomalies, exceptional events and the optional raw data-quality-error variant. All data is synthetic.

Period: 2024-01-01 to 2025-12-31 (24 months, from `configs/base.yaml`). Currency: USD. Dates are calendar dates, no time zones.

## Layers and origin

| Layer | Tables | `data_origin` |
|---|---|---|
| raw (generated) | dim_calendar, dim_country_risk, dim_category_risk, supplier, supplier_location, due_diligence_assessment, audit_event, compliance_finding, corrective_action, purchase_order, supplier_performance | synthetic_fact |
| curated (derived) | risk_assessment, risk_reason | analytical_estimate (score model v1.2; see `model_version` column) |
| ground truth (never a model input) | gt_supplier_profile, gt_injected_anomaly | synthetic_fact |

## Entity relationship diagram

```mermaid
erDiagram
  dim_country_risk ||--o{ supplier : "country_code"
  dim_category_risk ||--o{ supplier : "category_code"
  dim_country_risk ||--o{ supplier_location : "country_code"
  supplier ||--o{ supplier_location : has
  supplier ||--o{ due_diligence_assessment : assessed
  supplier ||--o{ audit_event : audited
  supplier ||--o{ compliance_finding : has
  audit_event |o--o{ compliance_finding : "audit_id (nullable)"
  compliance_finding ||--o{ corrective_action : remediated_by
  supplier ||--o{ purchase_order : receives
  supplier ||--o{ supplier_performance : "monthly"
  supplier ||--o{ risk_assessment : "month-end score"
  risk_assessment ||--o{ risk_reason : explained_by
  dim_calendar ||--o{ risk_assessment : "as_of_date"
  dim_calendar ||--o{ purchase_order : "order_date"
```

## Tables

Types: `int`, `str`, `date`, `float`, `bool`. "nullable" means the value is empty by design (see rules).

### dim_calendar
Built by `sdl.synthetic_core.build_calendar`. PK `date_key`. Columns: date_key, date, year, quarter, month, month_name, year_month, iso_week, day_of_week, is_weekend, fiscal_month, fiscal_year. ~731 rows.

### dim_country_risk
PK `country_code`. Columns: country_code (str), country_name (str, fictional or generic), risk_tier (int 1 to 4). Tier tables are synthetic and are not real country ratings.

### dim_category_risk
PK `category_code`. Columns: category_code (str), category_name (str), risk_tier (int 1 to 4). Synthetic.

### supplier
PK `supplier_id`. FK country_code, category_code. 2,000 rows.
Columns: supplier_id (int), supplier_name (str, Faker, fictional), country_code, category_code, criticality_tier (str: critical, important, standard), onboarded_date (date), status (str: active, inactive).

### supplier_location
PK `location_id`. FK supplier_id, country_code. About 1.6 per supplier.
Columns: location_id (int), supplier_id, country_code, city (str), location_type (str: headquarters, plant, warehouse).

### due_diligence_assessment
PK `assessment_id`. FK supplier_id. 15,000 rows (several cycles per supplier).
Columns: assessment_id (int), supplier_id, due_date (date), completed_date (date, nullable: not yet done), expiry_date (date, nullable: only when completed), outcome (str, nullable: approved, conditional), risk_rating (str, nullable: low, medium, high).
Rules: expiry_date > completed_date (completion may be before or after due_date; late completion is what makes an assessment overdue); outcome, risk_rating and expiry_date are null exactly when completed_date is null. "Expired" and "never assessed" are derived at an as-of date, not stored.

### audit_event
PK `audit_id`. FK supplier_id. 5,000 rows.
Columns: audit_id (int), supplier_id, audit_date (date), audit_type (str: onsite, remote, certification), outcome (str: pass, minor, major, critical).

### compliance_finding
PK `finding_id`. FK supplier_id, audit_id (nullable). 8,000 rows.
Columns: finding_id (int), supplier_id, audit_id (int, nullable), source (str: audit, due_diligence, monitoring), severity (str: critical, high, medium, low), finding_category (str: labor, environmental, anti_corruption, data_protection, quality_system, safety), identified_date (date), due_date (date), closed_date (date, nullable).
Rules: due_date >= identified_date; closed_date >= identified_date; audit_id is not null exactly when source = audit, and then identified_date equals that audit's date. Open/closed is derived from closed_date at an as-of date.

### corrective_action
PK `action_id`. FK finding_id. Every finding has at least one corrective action.
Columns: action_id (int), finding_id, opened_date (date), due_date (date), closed_date (date, nullable).
Rules: opened_date >= the finding's identified_date; due_date >= opened_date; closed_date >= opened_date.

### purchase_order
PK `po_id`. FK supplier_id. 100,000 rows.
Columns: po_id (int), supplier_id, order_date (date), due_date (date), delivered_date (date, nullable: not delivered or cancelled before the end), amount_usd (float, > 0).
Rules: due_date >= order_date; delivered_date >= order_date. A PO is on time when delivered_date <= due_date.

### supplier_performance
PK (`supplier_id`, `month_start`). FK supplier_id. 48,000 rows: every supplier for every month, including months with no PO.
Columns: supplier_id, month_start (date, first day of month), spend_usd (float), po_count (int), delivered_po_count (int), on_time_po_count (int), otd_pct (float, nullable when nothing was delivered), reject_rate (float 0 to 1).
Rules: spend_usd = sum of amount_usd of POs ordered in that month; po_count likewise. Delivered and on-time counts use delivered_date in that month. otd_pct = on_time / delivered x 100. on_time <= delivered; delivered_po_count does not require equality with po_count.

### risk_assessment (curated)
PK (`supplier_id`, `as_of_date`). FK supplier_id, as_of_date (a month-end in dim_calendar). 48,000 rows.
Columns: supplier_id, as_of_date, model_version, score (float 0 to 100), band (str: low, medium, high, critical; the reported band, with hysteresis from model v1.2), band_raw (str; the plain cut-off band of the same score), findings_contribution, due_diligence_contribution, audit_remediation_contribution, operations_contribution, inherent_contribution, override_uplift (all float, rounded to 4 decimals), history_months (int 0 to 12: months of operational history inside the trailing 12-month window; below 12 means the data window has just started).
Rules: the five contributions plus override_uplift equal score within 0.01; band_raw matches score under the model version named in `model_version` (currently 1.2: low below 20, medium 20 to under 40, high 40 to under 60, critical 60 and above). Computed only from information dated on or before as_of_date (no look-ahead).

### risk_reason (curated)
PK (`supplier_id`, `as_of_date`, `code`, `detail`). FK to risk_assessment.
Columns: supplier_id, as_of_date, code (str, from the reason-code list in assumptions.md), dimension (str), detail (str).

### gt_supplier_profile (ground truth)
PK `supplier_id`. Columns: supplier_id, latent_risk_propensity (float 0 to 1), risk_profile (str: reliable, average, weak, troubled, deteriorating). The hidden driver used by the generator; never an input to scoring or models.

### gt_injected_anomaly (ground truth)
Columns: table_name (str), row_key (str), anomaly_kind (str, from `AnomalyKind`), note (str). Labels injected anomalies (for example abnormal delivery or reject months, finding bursts) so the optional Isolation Forest can be evaluated.

## Burn-in

`audit_event`, `compliance_finding` and `corrective_action` include rows dated up to 12 months before the 2024-01-01 window (`generation.burn_in_months`). Demo counts: audit_event 7,500 and compliance_finding 12,000 in total, of which 5,000 and 8,000 fall in the window. All other tables, and the calendar, cover only the window. Do not use burn-in rows for window-period KPI counts without filtering by date.

## Causal structure used by the generator (design)

1. Each supplier gets a latent propensity, correlated with country and category tier but not determined by them.
2. Propensity drives finding rate and severity mix, due diligence outcome and rating, audit outcome, reject rate and on-time delivery.
3. Findings create corrective actions. Higher propensity means slower closure and more overdue actions.
4. "Deteriorating" suppliers worsen gradually over the 24 months (the gradual-deterioration anomaly class), which feeds Supplier Risk Migration.
5. Spend per supplier follows a skewed distribution with mild seasonality; criticality is assigned independently of risk.
6. Raw data-quality errors (duplicates, impossible dates) are injected only in an optional variant of raw, labelled in gt_injected_anomaly, never in the default dataset.

## Reconciliations to test

- supplier_performance.spend_usd summed by supplier and month equals purchase_order.amount_usd summed by supplier and order month.
- Supplier-level risk_weighted_exposure summed equals portfolio total.
- Risk contributions plus override_uplift equal score.
- Every corrective_action.finding_id resolves to a finding; every finding with source = audit resolves to an audit of the same supplier.
