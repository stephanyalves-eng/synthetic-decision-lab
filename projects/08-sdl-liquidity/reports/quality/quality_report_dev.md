# Data quality report: 08-sdl-liquidity

**Status:** PASS  
**Checks:** 117  **Errors:** 0  **Warnings:** 1

| Result | Table | Check | Message |
|---|---|---|---|
| pass | dim_period | primary_key_unique | primary key unique and complete |
| pass | dim_period | not_null | no nulls |
| pass | dim_period | valid_range | month within [1, 12] |
| pass | dim_period | valid_range | quarter within [1, 4] |
| pass | dim_period | chronological_order | period_start <= period_end |
| pass | dim_calendar | primary_key_unique | primary key unique and complete |
| pass | dim_calendar | not_null | no nulls |
| pass | dim_customer | primary_key_unique | primary key unique and complete |
| pass | dim_customer | not_null | no nulls |
| pass | dim_customer | valid_range | payment_terms_days within [1, 120] |
| pass | dim_supplier | primary_key_unique | primary key unique and complete |
| pass | dim_supplier | not_null | no nulls |
| pass | dim_supplier | valid_range | payment_terms_days within [1, 120] |
| pass | dim_bank_account | primary_key_unique | primary key unique and complete |
| pass | dim_bank_account | not_null | no nulls |
| pass | dim_bank_account | valid_range | opening_balance within [0.0, None] |
| pass | dim_debt_facility | primary_key_unique | primary key unique and complete |
| pass | dim_debt_facility | not_null | no nulls |
| pass | dim_debt_facility | valid_range | annual_rate within [0.0, 0.5] |
| pass | dim_debt_facility | valid_range | amount_limit within [0.0, None] |
| pass | dim_debt_facility | allowed_values | facility_type uses allowed values |
| pass | dim_treasury_policy | primary_key_unique | primary key unique and complete |
| pass | dim_treasury_policy | not_null | no nulls |
| pass | dim_treasury_policy | valid_range | min_cash within [0.0, None] |
| pass | receivable | primary_key_unique | primary key unique and complete |
| pass | receivable | not_null | no nulls |
| pass | receivable | foreign_key_valid | customer_id fully resolves |
| pass | receivable | valid_range | amount within [0.01, None] |
| pass | receivable | valid_range | terms_days within [1, 120] |
| pass | receivable | chronological_order | invoice_date <= due_date |
| pass | receivable | chronological_order | invoice_date <= paid_date |
| pass | payable | primary_key_unique | primary key unique and complete |
| pass | payable | not_null | no nulls |
| pass | payable | foreign_key_valid | supplier_id fully resolves |
| pass | payable | valid_range | amount within [0.01, None] |
| pass | payable | valid_range | terms_days within [1, 120] |
| pass | payable | chronological_order | invoice_date <= due_date |
| pass | payable | chronological_order | invoice_date <= paid_date |
| pass | payroll_run | primary_key_unique | primary key unique and complete |
| pass | payroll_run | not_null | no nulls |
| pass | payroll_run | valid_range | amount within [0.01, None] |
| pass | operating_expense | primary_key_unique | primary key unique and complete |
| pass | operating_expense | not_null | no nulls |
| pass | operating_expense | valid_range | amount within [0.01, None] |
| pass | capex_payment | primary_key_unique | primary key unique and complete |
| pass | capex_payment | not_null | no nulls |
| pass | capex_payment | valid_range | amount within [0.01, None] |
| pass | debt_schedule | primary_key_unique | primary key unique and complete |
| pass | debt_schedule | not_null | no nulls |
| pass | debt_schedule | foreign_key_valid | facility_id fully resolves |
| pass | debt_schedule | valid_range | principal_due within [0.0, None] |
| pass | debt_schedule | valid_range | interest_due within [0.0, None] |
| pass | debt_schedule | valid_range | balance_after within [0.0, None] |
| pass | cash_transaction | primary_key_unique | primary key unique and complete |
| pass | cash_transaction | not_null | no nulls |
| pass | cash_transaction | foreign_key_valid | account_id fully resolves |
| pass | cash_transaction | foreign_key_valid | customer_id fully resolves |
| pass | cash_transaction | foreign_key_valid | supplier_id fully resolves |
| pass | cash_transaction | foreign_key_valid | facility_id fully resolves |
| pass | cash_transaction | allowed_values | flow_type uses allowed values |
| pass | bank_balance | primary_key_unique | primary key unique and complete |
| pass | bank_balance | not_null | no nulls |
| pass | bank_balance | foreign_key_valid | account_id fully resolves |
| pass | bank_balance | valid_range | total_inflows within [0.0, None] |
| pass | bank_balance | valid_range | total_outflows within [0.0, None] |
| pass | gt_event | primary_key_unique | primary key unique and complete |
| pass | gt_event | not_null | no nulls |
| pass | gt_event | allowed_values | event_type uses allowed values |
| pass | gt_customer_truth | primary_key_unique | primary key unique and complete |
| pass | gt_customer_truth | not_null | no nulls |
| pass | gt_receivable_truth | primary_key_unique | primary key unique and complete |
| pass | gt_receivable_truth | not_null | no nulls |
| pass | bank_balance | opening_plus_flows_equals_closing | opening balance + inflows - outflows = closing balance for every account and day |
| pass | bank_balance | opening_equals_previous_closing | each day opens at the previous close and the first day at the account's opening balance |
| pass | bank_balance | ledger_matches_bank_balance | the day's change in each account equals the sum of its cash transactions |
| pass | bank_balance | bank_balance_covers_every_day | one balance per account and day over the whole history |
| pass | cash_transaction | transactions_inside_history | every cash transaction falls inside the history |
| pass | cash_transaction | transaction_ids_follow_time | transaction ids are assigned in date order |
| pass | cash_transaction | external_flows_on_business_days | no external cash movement on a Saturday or Sunday |
| pass | cash_transaction | receipts_trace_to_receivables | each paid receivable has one receipt of its amount on its paid date (a late payment moves cash later) |
| pass | cash_transaction | payments_trace_to_payables | each paid payable has one payment of its amount on its paid date |
| pass | cash_transaction | payroll_reconciles | payroll cash movements equal the payroll_run rows (dates and total) |
| pass | cash_transaction | operating_expense_reconciles | operating_expense cash movements equal the operating_expense rows (dates and total) |
| pass | cash_transaction | capex_reconciles | capex cash movements equal the capex_payment rows (dates and total) |
| pass | cash_transaction | debt_principal_follows_schedule | debt_principal paid equals the schedule through the end of the history |
| pass | cash_transaction | debt_interest_follows_schedule | debt_interest paid equals the schedule through the end of the history |
| pass | cash_transaction | revolver_interest_follows_draws | revolver interest is only paid after a draw |
| pass | cash_transaction | transfers_net_to_zero | every internal transfer has an equal and opposite leg |
| pass | cash_transaction | revolver_within_limit | the drawn revolver balance stays between zero and the limit |
| pass | bank_balance | total_cash_not_negative | consolidated cash is never negative |
| warn | bank_balance | account_not_overdrawn | account 1 is overdrawn on 14 days |
| pass | receivable | due_date_follows_terms | due date = invoice date + terms |
| pass | receivable | payment_after_invoice | every payment comes after its invoice |
| pass | receivable | payment_on_business_day | payments fall on business days |
| pass | receivable | carried_in_invoices_open_at_start | carried-in invoices were issued before the start and are still open on it |
| pass | payable | due_date_follows_terms | due date = invoice date + terms |
| pass | payable | payment_after_invoice | every payment comes after its invoice |
| pass | payable | payment_on_business_day | payments fall on business days |
| pass | payable | carried_in_invoices_open_at_start | carried-in invoices were issued before the start and are still open on it |
| pass | payroll_run | payroll_every_14_days | payroll runs every second Friday |
| pass | receivable | receivable_volume | 576 rows against a target of 600 (tolerance 10%) |
| pass | payable | payable_volume | 444 rows against a target of 450 (tolerance 10%) |
| pass | gt_event | events_point_to_entities | every event labels an existing customer or supplier |
| pass | gt_event | ground_truth_separate_from_tables | ground truth tables are kept apart from the model-visible tables |
| pass | gt_receivable_truth | receivable_truth_covers_receivables | one truth row per receivable |
| pass | dataset | no_label_columns_in_tables | no published table holds a label or truth column |
| pass | cash_week | cash_week_one_row_per_week | one row per week of the history |
| pass | cash_week | net_cash_flow_matches_ledger | weekly net cash flow sums to the external ledger flows excluding revolver principal |
| pass | cash_week | opening_plus_flows_equals_closing_week | opening cash + net cash flow + net revolver draw = closing cash in every week |
| pass | cash_week | week_opens_at_previous_close | each week opens at the previous week's close |
| pass | cash_week | closing_cash_matches_bank | the last closing cash equals the sum of the bank balances on the last day |
| pass | customer_week | customer_week_ar_reconciles | invoiced amounts equal the receivables issued in the history |
| pass | customer_week | ar_balance_matches_open_invoices | the last receivables balance equals the invoices still open on the last day |
| pass | supplier_week | ap_balance_matches_open_invoices | the last payables balance equals the invoices still open on the last day |
| pass | customer_week | aging_buckets_sum_to_balance | the five aging buckets add up to the receivables balance |
| pass | account_week | account_week_sums_to_closing_cash | account balances add up to the consolidated closing cash |
| pass | cash_week | features_without_labels | the curated facts hold no label or truth column |
