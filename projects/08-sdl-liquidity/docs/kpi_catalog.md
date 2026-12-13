# SDL Liquidity: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Every KPI is a sum or a ratio of sums over the curated rows of the selection
(`cash_week`, `customer_week`, `supplier_week`), so a month or a segment is always the sum of its
parts. Cash balances are snapshots at the first or last week of the selection; flows add the weeks.
DSO and DPO divide the average weekly balance by the amount invoiced, so a selection of any weeks
gives a consistent value. Forecast KPIs read `cash_forecast` and are analytical estimates; the stress
tests are simulations (scenario KPIs are listed at the end). The verification tests are in
`tests/unit/test_liq_kpis.py` (hand-computed fixtures) and `tests/integration/test_liq_curated.py`
(independent pandas rebuild of the curated layer from the raw tables). Nothing here is a real result.

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `opening_cash` | Opening Cash Balance | CU | week | Cash |
| `closing_cash` | Closing Cash Balance | CU | week | Cash |
| `net_cash_flow` | Net Cash Flow | CU | week | Cash |
| `total_receipts` | Cash Receipts | CU | week | Cash |
| `total_disbursements` | Cash Disbursements | CU | week | Cash |
| `revolver_drawn` | Revolver Drawn | CU | week | Cash |
| `lowest_daily_cash` | Lowest Daily Cash | CU | day | Cash |
| `weeks_of_cash_cover` | Weeks of Cash Cover | weeks | week | Cash |
| `invoiced` | Invoiced Sales | CU | customer-week | Receivables |
| `collected` | Collected | CU | customer-week | Receivables |
| `receivables_balance` | Receivables Balance | CU | customer-week | Receivables |
| `overdue_receivables` | Overdue Receivables | CU | customer-week | Receivables |
| `overdue_share` | Overdue Share | ratio | customer-week | Receivables |
| `dso` | DSO | days | customer-week | Receivables |
| `average_days_late` | Average Days Late | days | customer-week | Receivables |
| `purchases` | Purchases Invoiced | CU | supplier-week | Payables |
| `supplier_paid` | Paid to Suppliers | CU | supplier-week | Payables |
| `payables_balance` | Payables Balance | CU | supplier-week | Payables |
| `dpo` | DPO | days | supplier-week | Payables |
| `average_days_paid_vs_due` | Average Days Paid vs Due | days | supplier-week | Payables |
| `cash_conversion_cycle` | Cash Conversion Cycle | days | week | Payables |
| `forecast_error` | Forecast Error | ratio | origin-week | Forecast |
| `forecast_bias` | Forecast Cash Bias | CU | origin-week | Forecast |
| `minimum_forecast_cash` | Minimum Forecast Cash | CU | week | Forecast |
| `funding_gap` | Funding Gap | CU | week | Forecast |

### Opening Cash Balance (`opening_cash`)

- **Definition:** Cash in all bank accounts at the start of the first week of the selection.
- **Formula:** sum(account opening balances) on the first day of the first week
- **Grain:** week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).
- **Expected behavior:** The first week of the history opens at the sum of the accounts' opening balances.

### Closing Cash Balance (`closing_cash`)

- **Definition:** Cash in all bank accounts at the end of the last week of the selection.
- **Formula:** sum(account closing balances) on the last day of the last week
- **Grain:** week. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).
- **Expected behavior:** Opening + net cash flow + net revolver draw = closing, week by week and for any selection of consecutive weeks.

### Net Cash Flow (`net_cash_flow`)

- **Definition:** Receipts minus disbursements of the selection, before revolver draws and repayments.
- **Formula:** sum(receipts) - sum(supplier payments + payroll + operating expenses + capex + debt service)
- **Grain:** week. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).
- **Expected behavior:** Internal transfers between accounts are not cash flow.

### Cash Receipts (`total_receipts`)

- **Definition:** Cash collected from customers.
- **Formula:** sum(receipts)
- **Grain:** week. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).

### Cash Disbursements (`total_disbursements`)

- **Definition:** Cash paid to suppliers, staff, for operating costs, capex and debt service (principal and interest).
- **Formula:** sum(supplier payments + payroll + operating expenses + capex + principal + interest)
- **Grain:** week. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).

### Revolver Drawn (`revolver_drawn`)

- **Definition:** Drawn balance of the revolving credit facility at the end of the selection.
- **Formula:** cumulative draws - repayments at the last week
- **Grain:** week. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).

### Lowest Daily Cash (`lowest_daily_cash`)

- **Definition:** Lowest end-of-day consolidated cash in the selection.
- **Formula:** min(daily closing cash)
- **Grain:** day. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).

### Weeks of Cash Cover (`weeks_of_cash_cover`)

- **Definition:** How many average weeks of disbursements the closing cash covers.
- **Formula:** closing cash / (sum(disbursements) / number of weeks)
- **Grain:** week. **Unit:** weeks. **Direction:** higher is better.
- **Display folder:** Cash
- **Filters and scope:** Month and year; customer, supplier and bank-account filters do not apply (consolidated cash).

### Invoiced Sales (`invoiced`)

- **Definition:** Customer invoices issued in the selection.
- **Formula:** sum(invoice amounts by invoice date)
- **Grain:** customer-week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Receivables
- **Filters and scope:** Month and year; customer segment and region.

### Collected (`collected`)

- **Definition:** Customer invoices paid in the selection.
- **Formula:** sum(invoice amounts by payment date)
- **Grain:** customer-week. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Receivables
- **Filters and scope:** Month and year; customer segment and region.

### Receivables Balance (`receivables_balance`)

- **Definition:** Customer invoices issued and not yet paid at the end of the selection.
- **Formula:** sum(open invoice amounts) at the last week
- **Grain:** customer-week. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Receivables
- **Filters and scope:** Month and year; customer segment and region.

### Overdue Receivables (`overdue_receivables`)

- **Definition:** Open invoices past their due date at the end of the selection.
- **Formula:** sum(open invoices with days past due >= 1) at the last week
- **Grain:** customer-week. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Receivables
- **Filters and scope:** Month and year; customer segment and region.

### Overdue Share (`overdue_share`)

- **Definition:** Share of the receivables balance that is past due.
- **Formula:** Overdue Receivables / Receivables Balance
- **Grain:** customer-week. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Receivables
- **Filters and scope:** Month and year; customer segment and region.

### DSO (`dso`)

- **Definition:** Days sales outstanding: how many days of invoicing the average receivables balance represents.
- **Formula:** 7 x sum(weekly receivables balance) / sum(invoiced)
- **Grain:** customer-week. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Receivables
- **Filters and scope:** Month and year; customer segment and region.
- **Expected behavior:** Average-balance method over the weeks of the selection; the balance includes disputed and never-paid invoices.

### Average Days Late (`average_days_late`)

- **Definition:** Amount-weighted days between the due date and the payment date of the invoices collected in the selection.
- **Formula:** sum(amount x (paid date - due date)) / sum(collected)
- **Grain:** customer-week. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Receivables
- **Filters and scope:** Month and year; customer segment and region.
- **Expected behavior:** Negative means paid early. A causal driver of the cash timing: a later payment moves cash later.

### Purchases Invoiced (`purchases`)

- **Definition:** Supplier invoices received in the selection.
- **Formula:** sum(supplier invoice amounts by invoice date)
- **Grain:** supplier-week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Payables
- **Filters and scope:** Month and year; supplier category.

### Paid to Suppliers (`supplier_paid`)

- **Definition:** Supplier invoices paid in the selection.
- **Formula:** sum(supplier invoice amounts by payment date)
- **Grain:** supplier-week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Payables
- **Filters and scope:** Month and year; supplier category.

### Payables Balance (`payables_balance`)

- **Definition:** Supplier invoices received and not yet paid at the end of the selection.
- **Formula:** sum(open supplier invoices) at the last week
- **Grain:** supplier-week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Payables
- **Filters and scope:** Month and year; supplier category.

### DPO (`dpo`)

- **Definition:** Days payable outstanding: how many days of purchases the average payables balance represents.
- **Formula:** 7 x sum(weekly payables balance) / sum(purchases invoiced)
- **Grain:** supplier-week. **Unit:** days. **Direction:** neither (context).
- **Display folder:** Payables
- **Filters and scope:** Month and year; supplier category.
- **Expected behavior:** Purchases invoiced are the base, since there is no cost-of-goods ledger; higher is more supplier financing.

### Average Days Paid vs Due (`average_days_paid_vs_due`)

- **Definition:** Amount-weighted days between the due date and the date the company paid its suppliers.
- **Formula:** sum(amount x (paid date - due date)) / sum(paid)
- **Grain:** supplier-week. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Payables
- **Filters and scope:** Month and year; supplier category.

### Cash Conversion Cycle (`cash_conversion_cycle`)

- **Definition:** Days between paying suppliers and collecting from customers, with no inventory: DSO - DPO.
- **Formula:** DSO - DPO
- **Grain:** week. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Payables
- **Filters and scope:** Month and year only.
- **Expected behavior:** There is no inventory in this model (days of inventory = 0); compare with SDL Inventory for that term.

### Forecast Error (`forecast_error`)

- **Definition:** Absolute error of the 13-week weekly net cash flow forecast of the ledger model, relative to the actual gross cash flows.
- **Formula:** sum(|forecast net - actual net|) / sum(actual receipts + actual disbursements), backtest origins
- **Grain:** origin-week. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Forecast
- **Filters and scope:** Backtest origins of the ledger model; the baselines are in the evaluation report.
- **Expected behavior:** An analytical estimate. Net flow is near zero, so the error is scaled by gross flows.

### Forecast Cash Bias (`forecast_bias`)

- **Definition:** Mean difference between the forecast and the actual closing cash before revolver draws; positive is optimistic.
- **Formula:** mean(forecast closing cash - actual closing cash before revolver)
- **Grain:** origin-week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Forecast
- **Filters and scope:** Backtest origins of the ledger model.

### Minimum Forecast Cash (`minimum_forecast_cash`)

- **Definition:** Lowest weekly closing cash of the latest 13-week forecast, before any revolver draw.
- **Formula:** min(forecast closing cash) over weeks 1 to 13 after the last week
- **Grain:** week. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Forecast
- **Filters and scope:** Latest origin, ledger model.
- **Expected behavior:** An analytical estimate, not a prediction of a shortfall.

### Funding Gap (`funding_gap`)

- **Definition:** Cash needed to keep the minimum cash policy in the forecast: the shortfall of the lowest forecast cash against the policy.
- **Formula:** max(0, minimum cash policy - Minimum Forecast Cash)
- **Grain:** week. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Forecast
- **Filters and scope:** Latest origin, ledger model.
- **Expected behavior:** Zero means the forecast stays above the policy. It is not borrowing capacity: compare with the undrawn revolver.

## Scenario KPIs (data_origin = scenario)

Computed over the Monte Carlo replications of each stress test (`src/simulation/scenarios.py`); the
table `scenario_kpi` holds the mean, the 95% confidence interval of the mean and the 5th, 50th and 95th
percentiles of every replication outcome. They are simulations of the next 13 weeks under stated
assumptions (`docs/assumptions.md`), not forecasts, and the shares are simulated frequencies, not
validated risk probabilities.

| KPI | Definition |
|---|---|
| Minimum Cash | Lowest weekly closing cash of the 13 weeks, before any revolver draw |
| Ending Cash | Closing cash of week 13 |
| Funding Gap | max(0, minimum cash policy - Minimum Cash) |
| Weeks Below Policy | Weeks of the 13 whose closing cash is under the minimum cash policy |
| Breach Frequency | Share of replications with Minimum Cash under the policy (a simulated frequency) |
| Liquidity-at-Risk (95%) | Mean Minimum Cash - its 5th percentile: the extra cash cushion the worst 5% of replications consume |
| Receipts (13 weeks) | Total simulated collections |
