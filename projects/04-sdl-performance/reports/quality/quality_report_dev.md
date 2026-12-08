# Data quality report: 04-sdl-performance

**Status:** PASS  
**Checks:** 154  **Errors:** 0  **Warnings:** 2

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_period | primary_key_unique | primary key unique and complete |
| pass | dim_period | not_null | no nulls |
| pass | dim_period | valid_range | month within [1, 12] |
| pass | dim_period | valid_range | fiscal_quarter within [1, 4] |
| pass | dim_period | chronological_order | period_start <= period_end |
| pass | dim_business_unit | primary_key_unique | primary key unique and complete |
| pass | dim_business_unit | not_null | no nulls |
| pass | dim_cost_center | primary_key_unique | primary key unique and complete |
| pass | dim_cost_center | not_null | no nulls |
| pass | dim_cost_center | foreign_key_valid | business_unit_id fully resolves |
| pass | dim_cost_center | allowed_values | function uses allowed values |
| pass | dim_account | primary_key_unique | primary key unique and complete |
| pass | dim_account | not_null | no nulls |
| pass | dim_account | allowed_values | pnl_line uses allowed values |
| pass | dim_account | allowed_values | behavior uses allowed values |
| pass | dim_account | allowed_values | natural_sign uses allowed values |
| pass | dim_account | allowed_values | subledger uses allowed values |
| pass | dim_customer_segment | primary_key_unique | primary key unique and complete |
| pass | dim_customer_segment | not_null | no nulls |
| pass | dim_product | primary_key_unique | primary key unique and complete |
| pass | dim_product | not_null | no nulls |
| pass | dim_product | foreign_key_valid | business_unit_id fully resolves |
| pass | dim_product | foreign_key_valid | launch_period fully resolves |
| pass | dim_product | foreign_key_valid | discontinue_period fully resolves |
| pass | product_price_list | primary_key_unique | primary key unique and complete |
| pass | product_price_list | not_null | no nulls |
| pass | product_price_list | foreign_key_valid | product_id fully resolves |
| pass | product_price_list | valid_range | list_price within [0.01, None] |
| pass | product_price_list | valid_range | fiscal_year within [2022, 2025] |
| pass | input_cost_index | primary_key_unique | primary key unique and complete |
| pass | input_cost_index | not_null | no nulls |
| pass | input_cost_index | foreign_key_valid | business_unit_id fully resolves |
| pass | input_cost_index | foreign_key_valid | period_key fully resolves |
| pass | input_cost_index | valid_range | material_index within [0.5, 2.0] |
| pass | sales_transaction | primary_key_unique | primary key unique and complete |
| pass | sales_transaction | not_null | no nulls |
| pass | sales_transaction | foreign_key_valid | period_key fully resolves |
| pass | sales_transaction | foreign_key_valid | product_id fully resolves |
| pass | sales_transaction | foreign_key_valid | segment_id fully resolves |
| pass | sales_transaction | foreign_key_valid | business_unit_id fully resolves |
| pass | sales_transaction | valid_range | quantity within [1, None] |
| pass | sales_transaction | valid_range | list_price within [0.01, None] |
| pass | sales_transaction | valid_range | discount_rate within [0.0, 0.5] |
| pass | sales_transaction | valid_range | gross_amount within [0.01, None] |
| pass | sales_transaction | valid_range | discount_amount within [0, None] |
| pass | sales_transaction | valid_range | net_amount within [0, None] |
| pass | sales_transaction | valid_range | material_cost within [0, None] |
| pass | sales_transaction | valid_range | labor_cost within [0, None] |
| pass | sales_transaction | valid_range | freight_cost within [0, None] |
| pass | sales_transaction | valid_range | commission_cost within [0, None] |
| pass | sales_transaction | valid_range | commission_rate within [0.0, 0.2] |
| pass | cost_transaction | primary_key_unique | primary key unique and complete |
| pass | cost_transaction | not_null | no nulls |
| pass | cost_transaction | foreign_key_valid | period_key fully resolves |
| pass | cost_transaction | foreign_key_valid | cost_center_id fully resolves |
| pass | cost_transaction | foreign_key_valid | account_id fully resolves |
| pass | cost_transaction | foreign_key_valid | reverses_document_id fully resolves |
| pass | cost_transaction | valid_range | amount_abs within [0.01, None] |
| pass | cost_transaction | allowed_values | document_type uses allowed values |
| pass | gl_journal_line | primary_key_unique | primary key unique and complete |
| pass | gl_journal_line | not_null | no nulls |
| pass | gl_journal_line | foreign_key_valid | period_key fully resolves |
| pass | gl_journal_line | foreign_key_valid | account_id fully resolves |
| pass | gl_journal_line | foreign_key_valid | cost_center_id fully resolves |
| pass | gl_journal_line | foreign_key_valid | business_unit_id fully resolves |
| pass | gl_journal_line | foreign_key_valid | product_id fully resolves |
| pass | gl_journal_line | foreign_key_valid | segment_id fully resolves |
| pass | gl_journal_line | valid_range | source_row_count within [1, None] |
| pass | gl_journal_line | allowed_values | source uses allowed values |
| pass | budget_sales | primary_key_unique | primary key unique and complete |
| pass | budget_sales | not_null | no nulls |
| pass | budget_sales | foreign_key_valid | period_key fully resolves |
| pass | budget_sales | foreign_key_valid | product_id fully resolves |
| pass | budget_sales | foreign_key_valid | segment_id fully resolves |
| pass | budget_sales | valid_range | quantity within [0, None] |
| pass | budget_sales | valid_range | list_price within [0.01, None] |
| pass | budget_sales | valid_range | discount_rate within [0.0, 0.5] |
| pass | budget_sales | valid_range | gross_revenue within [0, None] |
| pass | budget_sales | valid_range | discounts within [None, 0] |
| pass | budget_sales | valid_range | materials within [None, 0] |
| pass | budget_sales | valid_range | labor within [None, 0] |
| pass | budget_sales | valid_range | freight within [None, 0] |
| pass | budget_sales | valid_range | commissions within [None, 0] |
| pass | budget_sales | allowed_values | plan_version uses allowed values |
| pass | forecast_sales | primary_key_unique | primary key unique and complete |
| pass | forecast_sales | not_null | no nulls |
| pass | forecast_sales | foreign_key_valid | period_key fully resolves |
| pass | forecast_sales | foreign_key_valid | product_id fully resolves |
| pass | forecast_sales | foreign_key_valid | segment_id fully resolves |
| pass | forecast_sales | valid_range | quantity within [0, None] |
| pass | forecast_sales | valid_range | list_price within [0.01, None] |
| pass | forecast_sales | valid_range | discount_rate within [0.0, 0.5] |
| pass | forecast_sales | valid_range | gross_revenue within [0, None] |
| pass | forecast_sales | valid_range | discounts within [None, 0] |
| pass | forecast_sales | valid_range | materials within [None, 0] |
| pass | forecast_sales | valid_range | labor within [None, 0] |
| pass | forecast_sales | valid_range | freight within [None, 0] |
| pass | forecast_sales | valid_range | commissions within [None, 0] |
| pass | forecast_sales | allowed_values | plan_version uses allowed values |
| pass | budget_fixed_cost | primary_key_unique | primary key unique and complete |
| pass | budget_fixed_cost | not_null | no nulls |
| pass | budget_fixed_cost | foreign_key_valid | period_key fully resolves |
| pass | budget_fixed_cost | foreign_key_valid | cost_center_id fully resolves |
| pass | budget_fixed_cost | foreign_key_valid | account_id fully resolves |
| pass | budget_fixed_cost | valid_range | amount within [None, 0] |
| pass | budget_fixed_cost | allowed_values | plan_version uses allowed values |
| pass | forecast_fixed_cost | primary_key_unique | primary key unique and complete |
| pass | forecast_fixed_cost | not_null | no nulls |
| pass | forecast_fixed_cost | foreign_key_valid | period_key fully resolves |
| pass | forecast_fixed_cost | foreign_key_valid | cost_center_id fully resolves |
| pass | forecast_fixed_cost | foreign_key_valid | account_id fully resolves |
| pass | forecast_fixed_cost | valid_range | amount within [None, 0] |
| pass | forecast_fixed_cost | allowed_values | plan_version uses allowed values |
| pass | sales_transaction | sales_gross | holds on every line |
| pass | sales_transaction | sales_discount | holds on every line |
| pass | sales_transaction | sales_net | holds on every line |
| pass | sales_transaction | sales_variable_costs | holds on every line |
| pass | sales_transaction | sales_commission | holds on every line |
| pass | sales_transaction | sales_list_price | every line uses the product's list price for its year |
| pass | sales_transaction | sales_period_matches_date | period_key is the invoice date's month |
| pass | sales_transaction | sales_within_product_life | products are sold only between launch and discontinuation |
| pass | sales_transaction | sales_business_unit | business_unit_id is the product's unit |
| pass | gl_journal_line | ledger_sales_postings | the ledger equals the sales subledger by period, product, segment and account |
| pass | gl_journal_line | ledger_cost_postings | the ledger equals the cost subledger by period, cost center and account |
| pass | gl_journal_line | statement_reconciles | the P&L from the ledger equals the P&L from the subledgers, every line and month |
| pass | gl_journal_line | ledger_units_consistent | each ledger line carries the unit of its cost center and product, so units add up |
| pass | gl_journal_line | ledger_sales_cost_centers | sales accounts come only from sales, on the unit's sales or manufacturing center |
| pass | cost_transaction | cost_account_allowed | every cost document uses an account allowed for its cost center |
| pass | cost_transaction | cost_fixed_accounts_only | cost documents carry fixed accounts only (variable costs come from invoice lines) |
| pass | gl_journal_line | ledger_sign_convention | revenue lines are positive and every other line negative |
| pass | dim_account | chart_of_accounts | dim_account equals the configured chart of accounts |
| pass | cost_transaction | accrual_reversed_once | every accrual has one reversal (none for accruals of the last month, left open) |
| pass | cost_transaction | accrual_reversal_matches | each reversal is in the next period with the accrual's amount, center and account |
| pass | cost_transaction | reversal_link_only_on_reversals | only reversals point to another document |
| pass | budget_sales | plan_amounts_match_drivers | every plan amount equals its drivers (same arithmetic as invoice lines) |
| pass | budget_sales | plan_list_price | plans use the price list of their year |
| pass | forecast_sales | plan_amounts_match_drivers | every plan amount equals its drivers (same arithmetic as invoice lines) |
| pass | forecast_sales | plan_list_price | plans use the price list of their year |
| pass | budget_sales | plan_months_in_version | rows lie in their fiscal year and, for a forecast, after its cutoff month |
| pass | budget_fixed_cost | plan_months_in_version | rows lie in their fiscal year and, for a forecast, after its cutoff month |
| pass | forecast_sales | plan_months_in_version | rows lie in their fiscal year and, for a forecast, after its cutoff month |
| pass | forecast_fixed_cost | plan_months_in_version | rows lie in their fiscal year and, for a forecast, after its cutoff month |
| pass | budget_fixed_cost | fixed_budget_full_year | each planned cost center x account has 12 budget months per year |
| pass | budget_sales | plan_within_product_life | products are planned only inside their life |
| pass | forecast_sales | plan_within_product_life | products are planned only inside their life |
| warn | sales_transactions | volume_vs_target | 1,543 vs target 1,000, off by 54.3% (tolerance 10%) |
| warn | cost_transactions | volume_vs_target | 3,701 vs target 500, off by 640.2% (tolerance 10%) |
| pass | pnl_month | curated_reconciles | month x cost center x account actuals reconcile with the ledger |
| pass | pnl_month | curated_reconciles | fixed-cost budget reconciles with budget_fixed_cost |
| pass | pnl_month | curated_reconciles | fixed-cost forecast reconciles with forecast_fixed_cost |
| pass | product_segment_month | curated_reconciles | net revenue and units reconcile with the invoice lines and the budget |
| pass | pnl_month | curated_tables_agree | monthly net revenue and variable costs agree between pnl_month and product_segment_month (max gap 0 cents) |
| pass | pnl_month | forecast_reference_months | only January to March have no reference forecast, and their forecast is blank |
| pass | pvm_component | pvm_reconciles | every price-volume-mix row sums to its change (780 rows) |
