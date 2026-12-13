# SDL Liquidity: data dictionary

Synthetic data. Column lists and types are read from the dev build by `src/analytics/build_docs.py`; the demo and stress builds have the same columns. Money is in currency units (CU), kept in whole cents. `data_origin` separates synthetic facts (`synthetic_fact`), analytical estimates (`analytical_estimate`) and scenarios (`scenario`).

Cash sign convention: in `cash_transaction` an inflow is positive and a payment negative; in `cash_week` and the forecast, payments are positive numbers and the net flow is receipts less disbursements.

## Raw tables (`data/raw`)

### `dim_period`

Month (period_key = year * 100 + month).

| Column | Type | Meaning |
|---|---|---|
| `period_key` | int64 | Month key, year * 100 + month. |
| `year` | int64 | Year. |
| `quarter` | int64 | Quarter. |
| `month` | int64 | Month number. |
| `month_label` | str | Month label. |
| `period_start` | datetime64[us] | First day of the month. |
| `period_end` | datetime64[us] | Last day of the month. |

### `dim_calendar`

Calendar day.

| Column | Type | Meaning |
|---|---|---|
| `date` | datetime64[us] | Calendar date. |
| `date_key` | int64 | Date as yyyymmdd. |
| `year` | int32 | Year. |
| `quarter` | int32 | Quarter. |
| `month` | int32 | Month number. |
| `month_name` | str | Month name. |
| `year_month` | str | Year and month. |
| `iso_week` | int64 | ISO week. |
| `day_of_week` | int32 | Day of week (Monday = 0). |
| `is_weekend` | bool | Saturday or Sunday. |
| `fiscal_month` | int32 | Fiscal month. |
| `fiscal_year` | int64 | Fiscal year. |

### `dim_customer`

Customer with segment, region and contractual terms.

| Column | Type | Meaning |
|---|---|---|
| `customer_id` | int64 | Customer key. |
| `customer_name` | str | Display name. |
| `segment` | str | Enterprise, Mid-market or Small business. |
| `region` | str | North or South. |
| `payment_terms_days` | int64 | Contractual days from invoice to due date. |

### `dim_supplier`

Supplier with category and contractual terms.

| Column | Type | Meaning |
|---|---|---|
| `supplier_id` | int64 | Supplier key. |
| `supplier_name` | str | Display name. |
| `category` | str | Supplier or expense category. |
| `payment_terms_days` | int64 | Contractual days from invoice to due date. |

### `dim_bank_account`

The six bank accounts and their opening balances.

| Column | Type | Meaning |
|---|---|---|
| `account_id` | int64 | Bank account key. |
| `account_name` | str | Display name. |
| `role` | str | Account role (operating, collections, payroll, capex and debt, reserve). |
| `opening_balance` | float64 | Balance at the start of the day (or the account's opening balance). |

### `dim_debt_facility`

Two term loans and one revolving credit facility.

| Column | Type | Meaning |
|---|---|---|
| `facility_id` | int64 | Debt facility key. |
| `facility_name` | str | Display name. |
| `facility_type` | str | term_loan or revolver. |
| `annual_rate` | float64 | Annual interest rate. |
| `amount_limit` | float64 | Facility limit. |
| `maturity_date` | datetime64[us] | Maturity. |

### `dim_treasury_policy`

Minimum cash policy, revolver limit and rate, average weekly outflows.

| Column | Type | Meaning |
|---|---|---|
| `policy_id` | int64 | Policy key. |
| `min_cash` | float64 | Minimum cash policy. |
| `revolver_limit` | float64 | Revolver limit. |
| `revolver_rate` | float64 | Revolver annual rate. |
| `avg_weekly_outflows` | float64 | Average weekly cash outflows used to size the policy. |

### `receivable`

Customer invoice (accounts receivable), including balances carried in from before the window.

| Column | Type | Meaning |
|---|---|---|
| `receivable_id` | int64 | Invoice key. |
| `customer_id` | int64 | Customer key. |
| `invoice_date` | datetime64[us] | Date of the invoice. |
| `due_date` | datetime64[us] | Invoice date plus terms. |
| `terms_days` | int64 | Days from invoice to due date. |
| `amount` | float64 | Amount in currency units (CU), integer cents. |
| `paid_date` | datetime64[us] | Payment date (business day); blank when unpaid at the end of the window. |
| `carried_in` | int64 | True for a balance invoiced before the window and open at its start. |

### `payable`

Supplier invoice (accounts payable), including balances carried in.

| Column | Type | Meaning |
|---|---|---|
| `payable_id` | int64 | Supplier invoice key. |
| `supplier_id` | int64 | Supplier key. |
| `invoice_date` | datetime64[us] | Date of the invoice. |
| `due_date` | datetime64[us] | Invoice date plus terms. |
| `terms_days` | int64 | Days from invoice to due date. |
| `amount` | float64 | Amount in currency units (CU), integer cents. |
| `paid_date` | datetime64[us] | Payment date (business day); blank when unpaid at the end of the window. |
| `carried_in` | int64 | True for a balance invoiced before the window and open at its start. |

### `payroll_run`

Biweekly payroll payment.

| Column | Type | Meaning |
|---|---|---|
| `payroll_id` | int64 | Payroll run key. |
| `pay_date` | datetime64[us] | Payroll payment date (a Friday every 14 days). |
| `amount` | float64 | Amount in currency units (CU), integer cents. |

### `operating_expense`

Operating expense payment by category.

| Column | Type | Meaning |
|---|---|---|
| `expense_id` | int64 | Operating expense key. |
| `expense_date` | datetime64[us] | Payment date. |
| `category` | str | Supplier or expense category. |
| `amount` | float64 | Amount in currency units (CU), integer cents. |

### `capex_payment`

Capital expenditure instalment.

| Column | Type | Meaning |
|---|---|---|
| `capex_id` | int64 | Capex key. |
| `project_id` | int64 | Capital project. |
| `installment` | int64 | Instalment number. |
| `payment_date` | datetime64[us] | Payment date. |
| `amount` | float64 | Amount in currency units (CU), integer cents. |

### `debt_schedule`

Contractual principal and interest of the term loans (extends past the window).

| Column | Type | Meaning |
|---|---|---|
| `schedule_id` | int64 | Schedule line key. |
| `facility_id` | int64 | Debt facility key. |
| `due_date` | datetime64[us] | Invoice date plus terms. |
| `principal_due` | float64 | Principal due. |
| `interest_due` | float64 | Interest due. |
| `balance_after` | float64 | Loan balance after the payment. |

### `cash_transaction`

The cash ledger: every cash movement on a bank account, signed (inflow positive).

| Column | Type | Meaning |
|---|---|---|
| `txn_id` | int64 | Ledger line key. |
| `txn_date` | datetime64[us] | Booking date. |
| `account_id` | int64 | Bank account key. |
| `flow_type` | str | receipt, supplier_payment, payroll, operating_expense, capex, debt_principal, debt_interest, revolver_draw, revolver_repay, transfer_in or transfer_out. |
| `amount` | float64 | Amount in currency units (CU), integer cents. |
| `customer_id` | Int64 | Customer key. |
| `supplier_id` | Int64 | Supplier key. |
| `facility_id` | Int64 | Debt facility key. |
| `source_id` | Int64 | Invoice or schedule line that the movement settles. |

### `bank_balance`

Daily opening, inflows, outflows and closing balance of every account.

| Column | Type | Meaning |
|---|---|---|
| `account_id` | int64 | Bank account key. |
| `balance_date` | datetime64[us] | Day of the balance. |
| `opening_balance` | float64 | Balance at the start of the day (or the account's opening balance). |
| `total_inflows` | float64 | Sum of the day's positive movements. |
| `total_outflows` | float64 | Sum of the day's negative movements, as a positive number. |
| `closing_balance` | float64 | Balance at the end of the day or week. |

## Ground truth (`data/ground_truth`, evaluation only, never a feature)

### `gt_event`

Planted events: customer deterioration and supplier terms squeeze.

| Column | Type | Meaning |
|---|---|---|
| `event_id` | int64 | Event key. |
| `event_type` | str | customer_deterioration or supplier_terms_squeeze. |
| `entity` | str | customer or supplier. |
| `entity_id` | int64 | Affected customer or supplier. |
| `start_week` | int64 | First week. |
| `end_week` | int64 | Last week. |
| `magnitude` | float64 | Days added to the payment delay. |

### `gt_customer_truth`

True payment bias and spread of each customer.

| Column | Type | Meaning |
|---|---|---|
| `customer_id` | int64 | Customer key. |
| `true_bias_days` | float64 | True mean days late of the customer. |
| `true_sd_days` | float64 | True spread of the delay. |
| `deteriorated` | int64 | 1 if a deterioration event hits the customer. |

### `gt_receivable_truth`

True payment delay, dispute and never-paid flag of each invoice.

| Column | Type | Meaning |
|---|---|---|
| `receivable_id` | int64 | Invoice key. |
| `true_delay_days` | int64 | True days between due date and payment. |
| `disputed` | int64 | 1 if the invoice was disputed. |
| `never_paid` | int64 | 1 if it was never paid. |

## Curated and analytical tables (`data/curated`)

### `cash_week`

Consolidated weekly cash: flows by type, opening and closing cash, revolver, minimum daily cash.

| Column | Type | Meaning |
|---|---|---|
| `week_start` | datetime64[us] | Monday of the week; the week belongs to the month of its Monday. |
| `period_key` | int32 | Month key, year * 100 + month. |
| `opening_cash` | float64 | Consolidated cash at the start of the week. |
| `receipts` | float64 | Customer receipts. |
| `supplier_payments` | float64 | Payments to suppliers. |
| `payroll` | float64 | Payroll. |
| `operating_expenses` | float64 | Operating expenses. |
| `capex` | float64 | Capital expenditure. |
| `debt_principal` | float64 | Debt principal repaid. |
| `debt_interest` | float64 | Interest paid, including revolver interest. |
| `total_disbursements` | float64 | All payments of the week. |
| `net_cash_flow` | float64 | Receipts less disbursements. |
| `revolver_draw` | float64 | Revolver drawn in the week. |
| `revolver_repay` | float64 | Revolver repaid in the week. |
| `revolver_net` | float64 | Draws less repayments. |
| `closing_cash` | float64 | Consolidated cash at the end of the week. |
| `min_daily_cash` | float64 | Lowest consolidated daily cash of the week. |
| `revolver_drawn_end` | float64 | Revolver balance at the end of the week. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `customer_week`

Customer by week: invoiced, collected, delay-weighted amounts, collection buckets, receivables and aging at week end.

| Column | Type | Meaning |
|---|---|---|
| `customer_id` | int64 | Customer key. |
| `week_start` | datetime64[us] | Monday of the week; the week belongs to the month of its Monday. |
| `period_key` | int32 | Month key, year * 100 + month. |
| `invoiced` | float64 | Amount invoiced in the week. |
| `invoice_count` | int64 | Invoices issued in the week. |
| `collected` | float64 | Cash received in the week. |
| `delay_amount_days` | float64 | Sum of amount times days paid after due (negative when early); delay is the ratio to the amount. |
| `coll_on_time` | float64 | Collected on or before due. |
| `coll_1_15` | float64 | Collected 1 to 15 days late. |
| `coll_16_30` | float64 | Collected 16 to 30 days late. |
| `coll_31p` | float64 | Collected more than 30 days late. |
| `ar_end` | float64 | Receivables open at the end of the week. |
| `ar_current` | float64 | Not yet due. |
| `ar_1_30` | float64 | 1 to 30 days overdue. |
| `ar_31_60` | float64 | 31 to 60 days overdue. |
| `ar_61_90` | float64 | 61 to 90 days overdue. |
| `ar_90p` | float64 | More than 90 days overdue. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `supplier_week`

Supplier by week: purchases, paid, receivables-like payables and aging at week end.

| Column | Type | Meaning |
|---|---|---|
| `supplier_id` | int64 | Supplier key. |
| `week_start` | datetime64[us] | Monday of the week; the week belongs to the month of its Monday. |
| `period_key` | int32 | Month key, year * 100 + month. |
| `purchases` | float64 | Amount invoiced by the supplier in the week. |
| `invoice_count` | int64 | Invoices issued in the week. |
| `paid` | float64 | Cash paid in the week. |
| `delay_amount_days` | float64 | Sum of amount times days paid after due (negative when early); delay is the ratio to the amount. |
| `ap_end` | float64 | Payables open at the end of the week. |
| `ap_current` | float64 | Not yet due. |
| `ap_1_30` | float64 | 1 to 30 days overdue. |
| `ap_31_60` | float64 | 31 to 60 days overdue. |
| `ap_61_90` | float64 | 61 to 90 days overdue. |
| `ap_90p` | float64 | More than 90 days overdue. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `account_week`

Bank account by week: closing and minimum balance.

| Column | Type | Meaning |
|---|---|---|
| `account_id` | int64 | Bank account key. |
| `week_start` | datetime64[us] | Monday of the week; the week belongs to the month of its Monday. |
| `period_key` | int32 | Month key, year * 100 + month. |
| `closing_balance` | float64 | Balance at the end of the day or week. |
| `min_balance` | float64 | Lowest daily closing balance of the week. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `cash_forecast`

Thirteen-week forecast by origin, method and horizon, with the actuals for backtest origins (analytical estimate).

| Column | Type | Meaning |
|---|---|---|
| `origin_week` | datetime64[us] | Monday on which the forecast was made. |
| `target_week` | datetime64[us] | Monday of the forecast week. |
| `horizon` | int64 | Weeks after the origin (1 to 13). |
| `method` | str | ledger_model, naive_average or seasonal_naive. |
| `receipts` | float64 | Customer receipts. |
| `supplier_payments` | float64 | Payments to suppliers. |
| `payroll` | float64 | Payroll. |
| `operating_expenses` | float64 | Operating expenses. |
| `capex` | float64 | Capital expenditure. |
| `debt_service` | float64 | Principal plus interest of the term loans (forecast). |
| `total_disbursements` | float64 | All payments of the week. |
| `net_cash_flow` | float64 | Receipts less disbursements. |
| `forecast_closing_cash` | float64 | Opening cash at the origin plus the cumulative forecast net flow (before any revolver draw). |
| `actual_receipts` | float64 | Receipts that happened (backtest origins). |
| `actual_disbursements` | float64 | Disbursements that happened. |
| `actual_net_cash_flow` | float64 | Net cash flow that happened. |
| `actual_closing_cash` | float64 | Closing cash that happened, from the origin's opening cash. |
| `opening_cash_at_origin` | float64 | Consolidated cash at the origin. |
| `is_backtest` | int64 | 1 when the 13 weeks are all in the history and the actuals are known. |
| `actual_gross` | float64 | Actual receipts plus disbursements (denominator of the forecast error). |
| `abs_net_error` | float64 | Absolute error of the net cash flow. |
| `closing_error` | float64 | Forecast less actual closing cash. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `forecast_origin`

One row per origin and method: minimum forecast cash, funding gap against the policy (analytical estimate).

| Column | Type | Meaning |
|---|---|---|
| `origin_week` | datetime64[us] | Monday on which the forecast was made. |
| `method` | str | ledger_model, naive_average or seasonal_naive. |
| `min_forecast_cash` | float64 | Lowest forecast weekly closing cash of the horizon. |
| `is_backtest` | int64 | 1 when the 13 weeks are all in the history and the actuals are known. |
| `opening_cash_at_origin` | float64 | Consolidated cash at the origin. |
| `actual_min_cash` | float64 | Lowest actual closing cash over the same weeks. |
| `min_cash_policy` | float64 | Policy minimum. |
| `funding_gap` | float64 | max(0, policy minimum less minimum forecast cash). |
| `actual_funding_gap` | float64 | The same gap from the actual path. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `scenario_def`

The stress scenarios and lever combinations that were simulated.

| Column | Type | Meaning |
|---|---|---|
| `run_key` | str | S0 to S5, or S5+L1 to S5+L4 for a lever on top of S5. |
| `name` | str | Scenario or lever name. |
| `description` | str | What the run changes. |
| `run_type` | str | stress or lever. |
| `base_key` | str | Run the paired difference is taken against. |
| `policy_min_cash` | float64 | Policy minimum used by the run. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `scenario_kpi`

Monte Carlo outcome of each run: mean, interval of the mean and percentiles per KPI (scenario).

| Column | Type | Meaning |
|---|---|---|
| `run_key` | str | S0 to S5, or S5+L1 to S5+L4 for a lever on top of S5. |
| `kpi_key` | str | min_cash, end_cash, funding_gap, weeks_below_policy, breach_frequency, receipts or liquidity_at_risk. |
| `n` | int64 | Replications. |
| `mean` | float64 | Mean over the replications. |
| `std` | float64 | Standard deviation. |
| `ci_low` | float64 | Lower 95% limit of the mean (paired for deltas). |
| `ci_high` | float64 | Upper 95% limit. |
| `p05` | float64 | 5th percentile. |
| `p50` | float64 | Median. |
| `p95` | float64 | 95th percentile. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `scenario_delta`

Paired difference of each run against its base run with a confidence interval (scenario).

| Column | Type | Meaning |
|---|---|---|
| `run_key` | str | S0 to S5, or S5+L1 to S5+L4 for a lever on top of S5. |
| `base_key` | str | Run the paired difference is taken against. |
| `kpi_key` | str | min_cash, end_cash, funding_gap, weeks_below_policy, breach_frequency, receipts or liquidity_at_risk. |
| `delta` | float64 | Mean paired difference against the base run. |
| `ci_low` | float64 | Lower 95% limit of the mean (paired for deltas). |
| `ci_high` | float64 | Upper 95% limit. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `scenario_path`

Weekly closing cash distribution of each run: mean and percentiles (scenario).

| Column | Type | Meaning |
|---|---|---|
| `run_key` | str | S0 to S5, or S5+L1 to S5+L4 for a lever on top of S5. |
| `week_index` | int64 | Horizon week, 1 to 13. |
| `week_start` | datetime64[us] | Monday of the week; the week belongs to the month of its Monday. |
| `mean` | float64 | Mean over the replications. |
| `p05` | float64 | 5th percentile. |
| `p25` | float64 | 25th percentile. |
| `p50` | float64 | Median. |
| `p75` | float64 | 75th percentile. |
| `p95` | float64 | 95th percentile. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |

### `scenario_sensitivity`

One-at-a-time sweeps of delay, supplier squeeze and invoicing change (scenario).

| Column | Type | Meaning |
|---|---|---|
| `parameter` | str | Swept parameter. |
| `parameter_label` | str | Display label. |
| `value` | float64 | Value of the parameter. |
| `n` | int64 | Replications. |
| `mean_min_cash` | float64 | Mean minimum cash. |
| `p05_min_cash` | float64 | 5th percentile of the minimum cash. |
| `mean_end_cash` | float64 | Mean ending cash. |
| `mean_funding_gap` | float64 | Mean funding gap. |
| `breach_frequency` | float64 | Share of replications below the policy minimum. |
| `data_origin` | str | synthetic_fact, analytical_estimate or scenario. |
| `scenario_key` | str | Origin tag column of the shared engine (not a scenario key in this project; see run_key). |
