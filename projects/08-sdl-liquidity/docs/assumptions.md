# SDL Liquidity: assumptions

Synthetic data; every item is an assumption of the synthetic world or of the models, not a benchmark and not a real organisation's behaviour.

## The synthetic company

- Two years of daily bank data (2024-01-01 to 2025-12-28) analysed in 104 Monday-start weeks; a week belongs to the month of its Monday. One currency (CU), no FX.
- Demo scale: 400 customers, 300 suppliers, about 60,000 customer invoices (plus the balances carried in from before 2024) and 45,000 supplier invoices, six bank accounts. Dev is 1% and stress 10x.
- Customers fall in three segments (Enterprise 10%, Mid-market 35%, Small business 55%) with their own terms (30 to 60 days), invoice size and payment behaviour. Seasonality peaks in November (10% amplitude) and invoicing grows 6% a year.
- Payments happen Monday to Friday; a payment that falls on a weekend moves to the Monday. Collection accounts sweep to the operating account the next business day; payroll and capex and debt accounts are funded the business day before.
- The company pays suppliers close to the due date (mean half a day late). Supplier invoices are 56% of customer invoices, purchased three weeks ahead of sales.
- Payroll is paid every second Friday (22.5% of average weekly revenue, 3.5% raise each January); operating expenses follow monthly, quarterly and weekly cadences; capex comes in nine projects with one to three instalments; two term loans and a revolving credit facility service debt.
- Treasury policy: minimum operating cash of one week of outflows; the revolver draws to 1.25 times the minimum when cash falls below it and repays above twice the minimum.
- Planted events (ground truth only): 6% of customers deteriorate by 10 to 25 days from week 45 to 85; 5% of suppliers cut terms by 15 days.

## Payment-delay distribution assumptions

- A customer's days paid after the due date are drawn from a right-skewed distribution around the customer's mean (segment bias: Enterprise 8 to 20 days late, Mid-market 3 to 12, Small business -2 to 8), spread 4 to 14 days, bounded between 10 days early and 150 days late.
- 1.5% of invoices are disputed (30 to 90 extra days) and 12% of those are never paid (bad debt).
- Delays are independent between invoices of a customer except for the planted deterioration; there is no macroeconomic cycle.
- Because invoices are amount-weighted in cash, large Enterprise invoices have longer lags than the count-weighted average; the forecast uses amount-weighted lags.

## Forecast model (analytical estimate)

- The model sees only what was known before the origin: invoices issued and payments made before it. Origins are the Mondays of weeks 53 to 92 (chronological backtest) and the Monday after the history (forward forecast).
- Open receivables are collected with the segment's empirical residual-delay distribution (conditional on not yet paid), shifted by the customer's recent mean delay shrunk toward the segment (8 observations). Invoices past any observed delay are treated as never paid.
- Future invoicing is the trailing 13-week run-rate times last year's seasonal factor, collected through the amount-weighted invoice-to-payment lag histogram; payables use the same method. Payroll, operating expenses (cadence inferred), the debt schedule and revolver interest are known; capex is the 26-week average.
- Baselines: `naive_average` (13-week mean of every flow) and `seasonal_naive` (same week last year). The forecast closing cash is before any revolver draw.

## Monte Carlo assumptions (stress tests, `data_origin = scenario`)

- 400 replications from the Monday after the history, 13 weeks. Common random numbers: every run draws the same numbers in the same count, so a scenario's difference from its base is paired and its interval is tight.
- Shocks in every run (S0 included): a common collection-speed shock (normal, SD 2 days), each of the 40 largest customers by open receivables turns slow with probability 3% (10 to 25 days), invoicing noise (SD 8%), operating-expense noise (SD 4%), a capex surprise with probability 4% a week of three weeks of capex.
- Scenarios: S1 collections 10 days later; S2 the 10 largest customers 30 days later; S3 invoicing -15% from week 1; S4 suppliers paid 15 days earlier; S5 collections 7 days later, top 10 customers 30 days later and suppliers 15 days earlier. Levers on S5: L1 collect 30% faster at a 1% discount, L2 defer all capex, L3 stretch payables 10 days, L4 all three.
- Minimum cash is the lowest weekly closing cash before any revolver draw; intra-week dips are not captured. The funding gap is the shortfall against the policy minimum and is not capped by the undrawn revolver, which is reported next to it.
- Liquidity-at-Risk (95%) is the mean minimum cash less its 5th percentile. It is a simulated quantile under these assumptions, not a validated risk probability, a forecast or a regulatory measure.

## Simplifications

- No inventory (the cash conversion cycle is DSO less DPO), no taxes, no intercompany flows, no FX, no early-payment programme in the history, no covenant tests.
- Revenue changes after the origin reach cash only after the collection lag, so a revenue shock barely moves the minimum cash inside 13 weeks; its effect shows in the ending cash.
- One seed and one synthetic world.
