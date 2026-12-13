# SDL Liquidity: executive summary (demo)

*Synthetic data for portfolio demonstration. The company, its customers and its bank accounts are simulated; money is in currency units (CU). The forecast and its backtest errors are analytical estimates (`data_origin = analytical_estimate`); every stress-test result is a simulation (`data_origin = scenario`), not a forecast and not a validated risk probability. A funding gap is a shortfall against the minimum cash policy, not a loss.*

## Headline

A synthetic company with 400 customers, 300 suppliers and six bank accounts closes 2025 with 8,219,773 CU in the bank, 2.4 weeks of cash cover and no revolver drawn; its minimum cash policy is 3,367,930 CU and the undrawn revolver is about 18 million CU. The thirteen-week forecast from the invoice ledger has a backtest error of 4.5% against 13.3% for a 13-week average and 10.4% for last year's week, and shows cash staying above the policy minimum (6,962,009 CU at the lowest week, no funding gap). In the simulations, customers paying 10 days later cut the mean lowest cash from 6,878,355 CU to 1,910,352 CU and push cash below the policy minimum in 95% of the replications; the severe combined scenario S5 ends with a mean funding gap of 9,281,922 CU, which all three levers together shrink to 4,153,219 CU.

## Key figures (2024 and 2025)

| KPI | Value |
|---|---|
| Closing cash (CU) | 8,219,773 |
| Net cash flow (CU) | 3,482,770 |
| Lowest daily cash (CU) | 3,409,521 |
| Weeks of cash cover | 2.44 |
| Receivables balance (CU) | 37,279,412 |
| Overdue share | 21.0% |
| DSO (days) | 62.9 |
| DPO (days) | 46.4 |
| Cash conversion cycle (days) | 16.5 |

The cash conversion cycle is DSO less DPO: there is no inventory in this model.

## Who pays late

Amount-weighted days between the due date and the payment: 14.4 days for Enterprise customers, 9.7 for Mid-market and 4.6 for Small business. Enterprise customers hold the largest receivables (24,539,021 CU) and the longest DSO (69.4 days), so a slowdown there moves cash the most.

## Forecast evidence (analytical estimate)

- Backtest of 40 origins, using only what was known at each origin: weekly net cash flow error 4.5% for the ledger model, 13.3% for the 13-week average and 10.4% for the seasonal naive.
- The forecast closing cash is biased low at long horizons: -598,060 CU at weeks 9 to 13 (-227,503 CU over all weeks); the error at weeks 9 to 13 is 5.3%.

## Stress tests (simulated next 13 weeks, 400 paired replications, 95% intervals)

| Scenario | Mean lowest cash (CU) | Change against S0 (CU) | 95% interval | Mean funding gap (CU) | Breach frequency |
|---|---|---|---|---|---|
| S0 Baseline | 6,878,355 | | | 161 | 0.2% |
| S1 Delayed collections | 1,910,352 | -4,968,003 | -4,994,800 to -4,941,206 | 1,474,925 | 95.2% |
| S2 Top customers slip | 1,785,436 | -5,092,919 | -5,145,375 to -5,040,462 | 1,611,575 | 92.5% |
| S3 Revenue shock | 6,878,355 | 0 | 0 to 0 | 161 | 0.2% |
| S4 Supplier terms squeeze | 1,963,256 | -4,915,099 | -4,924,063 to -4,906,135 | 1,459,890 | 89.8% |
| S5 Severe combined | -5,913,992 | -12,792,346 | -12,843,269 to -12,741,423 | 9,281,922 | 100.0% |

Levers applied on top of S5 (change against S5):

| Lever | Mean lowest cash (CU) | Change against S5 (CU) | 95% interval | Mean funding gap (CU) |
|---|---|---|---|---|
| L1 Accelerate collections | -4,139,449 | 1,774,543 | 1,754,942 to 1,794,143 | 7,507,379 |
| L2 Defer capex | -5,435,668 | 478,324 | 462,666 to 493,982 | 8,803,598 |
| L3 Stretch payables | -3,089,068 | 2,824,924 | 2,814,592 to 2,835,255 | 6,456,998 |
| L4 All three levers | -785,289 | 5,128,703 | 5,105,839 to 5,151,566 | 4,153,219 |

- Collection delay is the dominant sensitivity: each extra day of delay lowers the mean lowest cash by roughly 0.5 million CU; at 15 days later the mean lowest cash is -723,785 CU and at 30 days later -8,792,564 CU.
- S3 (a 15% revenue shock) leaves the lowest cash unchanged (6,878,355 CU) because the lost invoices reach cash only after the collection lag; it lowers ending cash from 14,004,216 CU to 11,524,567 CU instead.
- Stretching payables (L3) helps most among the single levers (2,824,924 CU), then accelerating collections (L1, 1,774,543 CU); deferring capex (L2) helps least (478,324 CU).
- Liquidity-at-Risk in the baseline (mean minimum cash less its 5th percentile) is 1,784,064 CU, a simulated quantile and not a validated risk measure.
- The funding gap is a shortfall against the policy minimum and is not capped by the undrawn revolver of about 18 million CU, which is shown next to it.

## Limitations

- Synthetic data and one seed; no result transfers to a real company.
- Stress-test results are simulations under stated assumptions; breach frequencies are simulated frequencies, not validated risk probabilities.
- Minimum cash is measured over weekly closings; the lowest daily cash is lower.
- The forward forecast rises through the quarter because of last year's seasonality, and lumpy capex is the largest forecast residual.
