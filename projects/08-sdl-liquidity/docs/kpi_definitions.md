# SDL Liquidity: KPI definitions

Synthetic data. The Python reference is `src/analytics/kpis.py`; the DAX twin is `powerbi/dax/measures.dax`; parity is checked in `powerbi/validation/VALIDATION_LOG.md`. A test compares the names with the registry.

## Rules

- Every aggregate is a sum or a ratio of sums over the rows of the selection, never an average of ratios.
- 104 Monday-start weeks (2024-01-01 to 2025-12-28); a week belongs to the month of its Monday.
- Flows add the weeks of the selection; balances are snapshots at the last week (opening cash at the first).
- DSO = 7 x average weekly receivables / invoiced per week; DPO the same for payables; the cash conversion cycle is DSO less DPO (there is no inventory in this project).
- Forecast KPIs use the ledger model and ignore the month and year selection; they follow the origin and method slicers.
- Undefined values are blank, not zero.

## KPIs

| KPI | Definition | Formula | Unit |
|---|---|---|---|
| Opening Cash Balance | Cash in all bank accounts at the start of the first week of the selection. | `sum(account opening balances) on the first day of the first week` | CU |
| Closing Cash Balance | Cash in all bank accounts at the end of the last week of the selection. | `sum(account closing balances) on the last day of the last week` | CU |
| Net Cash Flow | Receipts minus disbursements of the selection, before revolver draws and repayments. | `sum(receipts) - sum(supplier payments + payroll + operating expenses + capex + debt service)` | CU |
| Cash Receipts | Cash collected from customers. | `sum(receipts)` | CU |
| Cash Disbursements | Cash paid to suppliers, staff, for operating costs, capex and debt service (principal and interest). | `sum(supplier payments + payroll + operating expenses + capex + principal + interest)` | CU |
| Revolver Drawn | Drawn balance of the revolving credit facility at the end of the selection. | `cumulative draws - repayments at the last week` | CU |
| Lowest Daily Cash | Lowest end-of-day consolidated cash in the selection. | `min(daily closing cash)` | CU |
| Weeks of Cash Cover | How many average weeks of disbursements the closing cash covers. | `closing cash / (sum(disbursements) / number of weeks)` | weeks |
| Invoiced Sales | Customer invoices issued in the selection. | `sum(invoice amounts by invoice date)` | CU |
| Collected | Customer invoices paid in the selection. | `sum(invoice amounts by payment date)` | CU |
| Receivables Balance | Customer invoices issued and not yet paid at the end of the selection. | `sum(open invoice amounts) at the last week` | CU |
| Overdue Receivables | Open invoices past their due date at the end of the selection. | `sum(open invoices with days past due >= 1) at the last week` | CU |
| Overdue Share | Share of the receivables balance that is past due. | `Overdue Receivables / Receivables Balance` | ratio |
| DSO | Days sales outstanding: how many days of invoicing the average receivables balance represents. | `7 x sum(weekly receivables balance) / sum(invoiced)` | days |
| Average Days Late | Amount-weighted days between the due date and the payment date of the invoices collected in the selection. | `sum(amount x (paid date - due date)) / sum(collected)` | days |
| Purchases Invoiced | Supplier invoices received in the selection. | `sum(supplier invoice amounts by invoice date)` | CU |
| Paid to Suppliers | Supplier invoices paid in the selection. | `sum(supplier invoice amounts by payment date)` | CU |
| Payables Balance | Supplier invoices received and not yet paid at the end of the selection. | `sum(open supplier invoices) at the last week` | CU |
| DPO | Days payable outstanding: how many days of purchases the average payables balance represents. | `7 x sum(weekly payables balance) / sum(purchases invoiced)` | days |
| Average Days Paid vs Due | Amount-weighted days between the due date and the date the company paid its suppliers. | `sum(amount x (paid date - due date)) / sum(paid)` | days |
| Cash Conversion Cycle | Days between paying suppliers and collecting from customers, with no inventory: DSO - DPO. | `DSO - DPO` | days |
| Forecast Error | Absolute error of the 13-week weekly net cash flow forecast of the ledger model, relative to the actual gross cash flows. | `sum(|forecast net - actual net|) / sum(actual receipts + actual disbursements), backtest origins` | ratio |
| Forecast Cash Bias | Mean difference between the forecast and the actual closing cash before revolver draws; positive is optimistic. | `mean(forecast closing cash - actual closing cash before revolver)` | CU |
| Minimum Forecast Cash | Lowest weekly closing cash of the latest 13-week forecast, before any revolver draw. | `min(forecast closing cash) over weeks 1 to 13 after the last week` | CU |
| Funding Gap | Cash needed to keep the minimum cash policy in the forecast: the shortfall of the lowest forecast cash against the policy. | `max(0, minimum cash policy - Minimum Forecast Cash)` | CU |
