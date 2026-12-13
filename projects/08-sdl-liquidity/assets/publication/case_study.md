# Case study: cash forecasting and liquidity stress testing (draft)

*Synthetic data for portfolio demonstration. The company, its customers and its bank accounts are simulated; money is in currency units (CU). The forecast and its backtest errors are analytical estimates (`data_origin = analytical_estimate`); every stress-test result is a simulation (`data_origin = scenario`), not a forecast and not a validated risk probability. A funding gap is a shortfall against the minimum cash policy, not a loss.*

## The question

Will cash hold if customers pay later? A synthetic company with 400 customers, 300 suppliers, six bank accounts and two years of daily bank data.

## What was built

A generator with planted late payers (some deteriorate), a curated DuckDB layer, 25 KPIs with a DAX twin checked to 1e-6, a thirteen-week cash forecast from the invoice ledger with an empirical delay distribution and a backtest against two baselines, and a Monte Carlo stress engine with common random numbers: six scenarios and four levers, with paired 95% intervals.

## What it found

- Closing cash 8,219,773 CU, 2.4 weeks of cover, DSO 62.9 days, DPO 46.4 days.
- The forecast backtest error is 4.5%, against 13.3% for a 13-week average and 10.4% for last year's week.
- Customers paying 10 days later take the mean lowest cash from 6,878,355 CU to 1,910,352 CU.
- In the severe scenario the mean funding gap is 9,281,922 CU; all three levers cut it to 4,153,219 CU.
- A revenue shock does not move the lowest cash within 13 weeks (6,878,355 CU): the collection lag delays it.

Published report (Publish to web, synthetic data): https://app.powerbi.com/view?r=eyJrIjoiMjI1MmFmZmYtYjEwNi00NGVhLWFiYTEtMjdkYTM3NmY1MjM3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

## What it does not show

Everything is synthetic and one seed. The stress tests are simulations, not forecasts; breach frequencies and Liquidity-at-Risk are not validated risk probabilities. Minimum cash is over weekly closings, and the funding gap is not capped by the revolver.
