# SDL Performance: data dictionary and entity model

**Status: the 15 raw tables and 4 ground-truth tables are implemented and generated (M2, 2026-12-07; dev and demo pass 147 contract and reconciliation checks). The curated, analytical and scenario tables are still design (M3, M4).** Generator: `src/generation/generator.py`; contracts: `src/generation/contracts.py`; build: `python projects/04-sdl-performance/src/generation/build_dataset.py --env demo`. Counts are demo-mode targets from `config.yaml` and scale through `GenerationConfig.count()`, except business units, segments, cost centers and accounts, which are structural. All data is synthetic. Definitions of every KPI, the sign convention and the chart of accounts are in [kpi_definitions.md](kpi_definitions.md).

Window: FY2023 to FY2025 (2023-01-01 to 2025-12-31, 36 monthly periods; fiscal year = calendar year). The generator also simulates FY2022 so the FY2023 budget has a prior year; FY2022 rows are **not** published. Money is in CU (generic currency unit), quantities in units.

## Layers and origin

| Layer | Tables | `data_origin` |
|---|---|---|
| raw (generated) | dim_period, dim_business_unit, dim_cost_center, dim_account, dim_customer_segment, dim_product, product_price_list, input_cost_index, sales_transaction, cost_transaction, gl_journal_line, budget_sales, budget_fixed_cost, forecast_sales, forecast_fixed_cost | synthetic_fact |
| curated (derived, M3) | pnl_month, product_segment_month, pvm_component | analytical_estimate |
| analytical output (M4) | model_forecast, elasticity_estimate, variance_attribution | analytical_estimate |
| scenario (M4) | scenario_run, scenario_kpi, scenario_delta | scenario |
| ground truth (never a model input) | gt_product_elasticity, gt_planning_bias, gt_injected_event, gt_misclassified_document | synthetic_fact |

Budget and company forecast are `synthetic_fact`: they are the synthetic company's own plans, not our estimates. Our model forecast (M4) is `analytical_estimate` and lives in a separate table.

## Entity relationship diagram

```mermaid
erDiagram
  dim_business_unit ||--o{ dim_product : owns
  dim_business_unit ||--o{ dim_cost_center : "has"
  dim_product ||--o{ product_price_list : "list price per year"
  dim_business_unit ||--o{ input_cost_index : "material cost index"
  dim_product ||--o{ sales_transaction : "sold as"
  dim_customer_segment ||--o{ sales_transaction : "bought by"
  dim_period ||--o{ sales_transaction : invoice_period
  dim_cost_center ||--o{ cost_transaction : "charged to"
  dim_account ||--o{ cost_transaction : "posted to"
  dim_period ||--o{ cost_transaction : posting_period
  dim_account ||--o{ gl_journal_line : classifies
  dim_cost_center ||--o{ gl_journal_line : "charged to"
  dim_period ||--o{ gl_journal_line : period
  sales_transaction }o--|| gl_journal_line : "summarized into"
  cost_transaction }o--|| gl_journal_line : "summarized into"
  dim_product ||--o{ budget_sales : "planned for"
  dim_customer_segment ||--o{ budget_sales : "planned for"
  dim_product ||--o{ forecast_sales : "reforecast for"
  dim_cost_center ||--o{ budget_fixed_cost : "planned for"
  dim_account ||--o{ budget_fixed_cost : "planned on"
  dim_cost_center ||--o{ forecast_fixed_cost : "reforecast for"
  dim_product ||--|| gt_product_elasticity : "hidden truth"
  dim_business_unit ||--|| gt_planning_bias : "hidden truth"
```

The diagram lives here (rendered by GitHub) rather than as a separate file in `assets/diagrams`, as in SDL Control, so there is only one copy to keep in step.

## Tables

Types: `int`, `str`, `date`, `float`, `bool`. Nullable only where stated. Money columns are `float` rounded to 0.01 CU.

### dim_period (FinancialPeriod)
PK `period_key` (year x 100 + month). 36 rows. Columns: period_key, fiscal_year, fiscal_quarter (1 to 4), month (1 to 12), period_start (date), period_end (date), month_label (e.g. "2024-03").

### dim_business_unit
PK `business_unit_id`. 6 rows: the five operating units (1 to 5) and Corporate (9). Columns: business_unit_id, business_unit_name, is_operating, seasonality_peak_month (null for Corporate).

### dim_cost_center
PK `cost_center_id`. FK `business_unit_id`. 19 rows: Manufacturing, Sales and Marketing for each operating unit, and Finance, Human Resources, IT and Executive under Corporate. Columns: cost_center_id, cost_center_name, function (manufacturing, sales, marketing, corporate), business_unit_id.

### dim_account
PK `account_id`. 16 rows, exactly the chart of accounts in `config.yaml` (kpi_definitions.md section 2). Columns: account_id, account_name, pnl_line, pnl_line_order, behavior (variable, fixed), is_above_ebitda, natural_sign (+1 or -1), subledger (sales, cost).

### dim_customer_segment
PK `segment_id`. 4 rows: Key Accounts, Distributors, Retail, Online. Columns: segment_id, segment_name, discount_mean (the policy, not observed discounts). The segment's elasticity factor is ground truth and is **not** here.

### dim_product
PK `product_id`. FK `business_unit_id`. 80 rows in demo (20, 20, 16, 12, 12 per unit), 10 in dev (at least 2 per unit). Columns: product_id, product_name (generic, "Product 001"), business_unit_id, product_family (2 to 4 generic families per unit, e.g. "BU1 Family 2"), launch_period (nullable: sold before the window; launches fall in January to June of 2023 to 2025), discontinue_period (nullable: still sold at the window end; the first month without sales). 6 products launch and 4 are discontinued inside the window in demo (1 and 1 in dev). **No elasticity column**: it is ground truth.

### product_price_list
PK (`product_id`, `fiscal_year`). Columns: product_id, fiscal_year, list_price (CU per unit, valid for the whole year), price_change_pct (against the previous year; null in the first year of the product). One row per year in which the product is alive, FY2022 included (the FY2023 budget uses it): 306 rows in demo.

### input_cost_index
PK (`business_unit_id`, `period_key`). 5 x 36 rows. Columns: business_unit_id, period_key, material_index (1.00 = the unit's FY2022 average). A driver: material unit cost = standard material cost x index. Injected cost shocks show here and in material cost.

### sales_transaction (SalesTransaction)
PK (`invoice_id`, `line_no`). FK `product_id`, `segment_id`, `period_key`. About 100,000 rows. Columns: invoice_id, line_no, invoice_date, period_key, product_id, business_unit_id (of the product, denormalized for the reconciliation checks), segment_id, quantity, list_price, discount_rate, gross_amount, discount_amount, net_amount, unit_material_cost, unit_labor_cost, unit_freight_cost, commission_rate, material_cost, labor_cost, freight_cost, commission_cost. All money columns are positive magnitudes (kpi_definitions.md section 1).
Rules: quantity > 0; `gross_amount = quantity x list_price`; `discount_amount = gross_amount x discount_rate`; `net_amount = gross_amount - discount_amount`; each variable cost = quantity x unit cost, commission = net x rate (identity 1); list_price equals the product's price list for the year; invoice_date inside the period; product sold only between its launch and discontinue periods.

### cost_transaction (CostTransaction)
PK `document_id`. FK `cost_center_id`, `account_id`, `period_key`. About 50,000 rows. Columns: document_id, posting_date, period_key, cost_center_id, business_unit_id (of the cost center), account_id (fixed accounts only: 5200, 6100 to 6900, 7000), document_type (vendor_invoice, payroll, accrual, accrual_reversal, depreciation), amount_abs (positive magnitude), reverses_document_id (nullable; set only on accrual reversals), vendor_code (generic, nullable for payroll and depreciation).
Rules: the account is allowed for the cost center's function (identity 8); an accrual has exactly one reversal in the next period with the same amount (identity 7), except accruals of December 2025, which stay open; depreciation is one document per cost center with assets per month; payroll is one document per cost center per month. `vendor_code` is generic and derived from the vendor's usual cost center and account, so it keeps the true account when a document is misclassified. Posting dates: payroll, depreciation and accruals on the last business day, reversals on the first, vendor invoices spread over the month's business days. Demo: 50,211 documents (48,650 vendor invoices, 684 payroll, 396 depreciation, 244 accruals, 237 reversals).

### gl_journal_line (the ledger)
PK `journal_line_id`. FK `period_key`, `account_id`, `cost_center_id`, `business_unit_id`, nullable `product_id` and `segment_id` (set only for sales-subledger accounts). Columns: journal_line_id, period_key, account_id, cost_center_id, business_unit_id, product_id, segment_id, source (sales, cost), amount (**signed**), source_row_count.
Rules: revenue and discount lines post to the unit's Sales cost center, materials and labor to its Manufacturing cost center, freight and commissions to its Sales cost center; amount = natural sign x the subledger sum of the group (identity 2), and every line follows the natural sign; the ledger never contains budget or forecast rows (identity 9). Demo: 68,523 lines (65,784 from sales, 2,739 from costs).

### budget_sales and forecast_sales (Budget, Forecast)
PK (`plan_version`, `period_key`, `product_id`, `segment_id`). `plan_version` is `budget` in budget_sales and `3+9`, `6+6`, `9+3` in forecast_sales, with `fiscal_year`. Columns: plan_version, fiscal_year, period_key, product_id, segment_id, quantity, list_price, discount_rate, unit_material_cost, unit_labor_cost, unit_freight_cost, commission_rate, then the derived signed amounts gross_revenue, discounts, materials, labor, freight, commissions (same arithmetic as identity 1, with the ledger sign).
Rules: one budget per fiscal year covering its 12 months; a forecast version holds only the months after its cutoff; products appear only in their life, and a product launched in a year has no budget or forecast in that year. Demo: 10,736 budget rows and 16,024 forecast rows.

### budget_fixed_cost and forecast_fixed_cost
PK (`plan_version`, `period_key`, `cost_center_id`, `account_id`). Columns: plan_version, fiscal_year, period_key, cost_center_id, business_unit_id, account_id, amount (signed). Same version rules as the sales plans; one row for each cost center and account with a run-rate (76 pairs). Unplanned one-off expenses have no budget. 2,736 budget rows and 4,104 forecast rows in every mode.

### Curated tables (M3)
`pnl_month` and `product_segment_month` are built by DuckDB from `sql/10_staging.sql` and `sql/20_curated.sql`; `pvm_component` is computed in Python (`src/analytics/pvm.py`) from `product_segment_month`. All are `data_origin = analytical_estimate` and written to `data/curated/`. The build checks them against the raw tables in integer cents (`curated_checks` in `src/generation/contracts.py`; 7 checks in the quality report).
- `pnl_month`: PK (`period_key`, `cost_center_id`, `account_id`). Columns: period_key, fiscal_year, fiscal_quarter, month, business_unit_id, cost_center_id, function, account_id, pnl_line, behavior, is_above_ebitda, actual, budget, forecast, forecast_version. One row for every key that has an actual, a budget or a reference forecast amount (0 on the sides that have none). `forecast` is the reference company forecast of kpi_definitions.md section 5 (the latest version whose cutoff is before the month) and is blank, not 0, in January to March, which have no reference. 3,819 rows in dev and demo.
- `product_segment_month`: PK (`period_key`, `product_id`, `segment_id`). Columns: period_key, fiscal_year, month, business_unit_id, product_id, segment_id, then for actual (`act_`), budget (`bud_`) and reference forecast (`fct_`): quantity, net_revenue, variable_cost (signed, negative) and contribution; plus act_gross_revenue and forecast_version. 1,364 rows in dev, 10,964 in demo.
- `pvm_component`: one row per comparison (`actual_vs_budget` every year and month; `actual_vs_prior_year` for FY2024, FY2025 and their months), period type (year or month), period, business unit (blank for the company) and measure (net_revenue or contribution_margin). Columns: actual, reference, change, volume, mix, price, cost, new_lost; the components sum to change (residual at most 1e-6 CU). 780 rows.

Variances and variance % are not stored: they are the KPIs of `src/analytics/kpis.py` over `pnl_month`, so a variance is always computed from the same rows as its actual. The M1 design had a `plan_variance_month` table; it was dropped (ADR-030).

### Analytical tables (M4)
Written by `build_dataset.py` through `src/analytics/run_analytics.py` to `data/curated/`, tagged `data_origin = analytical_estimate`.
- `elasticity_estimate`: one row per segment and method (`ols` baseline, `iv` used). Columns: segment_id, method, elasticity, std_error, ci_low, ci_high (95%), n_rows, n_cells, first_stage_slope, train_years. Compared with `gt_product_elasticity` only in `reports/evaluation/`.
- `model_forecast`: PK (`origin`, `target`, `product_id`, `segment_id`). Columns: origin, target, horizon (1 to 3), product_id, segment_id, business_unit_id, the actual net revenue and contribution, and net revenue and contribution for `driver`, `seasonal_naive`, `company_budget` and `company_forecast` (the company reforecast available at the origin), plus company_forecast_version. Origin always before target (tested). 10,380 rows in demo.
- `variance_attribution`: PK (`period_type`, `period`, `business_unit_id`; blank unit = company). Columns: ebitda_actual, ebitda_budget, ebitda_variance and its components volume, mix, price, variable_cost, new_lost, fixed_cost (sum to the variance; `residual` at most 1e-6 CU), cm_variance and main_adverse_driver. 273 rows.

### Scenario outputs (M4)
Tagged `data_origin = scenario`, never in a fact table. `scenario_run`: one row per scenario and replication with every scenario KPI (net_revenue, units, contribution_margin, contribution_margin_ratio, fixed_costs, ebitda, ebitda_margin, break_even_revenue); 1,200 rows. `scenario_kpi`: mean, 95% interval of the mean and the 2.5% and 97.5% quantiles per scenario and KPI. `scenario_delta`: the same for the paired difference scenario minus baseline. Reports: `reports/evaluation/scenarios_{env}.md` and CSVs.

### Ground truth (data/ground_truth)
- `gt_product_elasticity`: one row per product and segment: product_id, segment_id, base_elasticity, segment_factor, true_elasticity (= base x factor, negative).
- `gt_planning_bias`: business_unit_id, planning_bias (the hidden optimism of the budget volume), budget_growth_target, true_demand_trend.
- `gt_injected_event`: event_id, kind (input_cost_shock, price_war, volume_loss, one_off_expense, misclassified_posting), business_unit_id, segment_id (nullable), cost_center_id (nullable), start_period, end_period, severity (index jump, extra discount, lost volume share, months of the cost center's run-rate, or number of documents). 13 rows in every mode.
- `gt_misclassified_document`: document_id, posted_account_id, correct_account_id (41 documents in demo).
None of them is a model feature (`sdl.evaluation.assert_no_label_leakage`).

## Volumes (targets)

The generator solves the units per invoice line and the number of vendor invoices per cost center from the targets; the quality report checks the counts as warnings within 10%, as in SDL Control. Demo result, 2026-12-07: 100,069 sales lines on 30,971 invoices and 50,211 cost documents (the spec's 150,000 financial and operational records), 68,523 ledger lines and 33,600 plan rows. At dev scale the counts follow structure rather than scale (10 products, one document at least per cost center, account and month), so dev shows two volume warnings (1,543 sales lines and 3,701 documents against 1,000 and 500).
