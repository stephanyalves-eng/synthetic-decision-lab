# SDL Liquidity evaluation (demo)

Synthetic data. The forecast is an analytical estimate; the stress tests are simulations, not forecasts.

## 13-week forecast backtest (information up to each origin only)

| method | horizon_group | n | forecast_error | receipts_wape | closing_cash_mae | closing_cash_bias |
|---|---|---|---|---|---|---|
| ledger_model | weeks 1-4 | 160 | 3.7% | 5.2% | 290,192 | 66,957 |
| ledger_model | weeks 5-8 | 160 | 4.3% | 5.1% | 618,185 | -58,766 |
| ledger_model | weeks 9-13 | 200 | 5.3% | 7.6% | 1,397,689 | -598,060 |
| ledger_model | all weeks | 520 | 4.5% | 6.1% | 817,073 | -227,503 |
| naive_average | weeks 1-4 | 160 | 14.2% | 8.0% | 1,015,828 | 1,156 |
| naive_average | weeks 5-8 | 160 | 13.3% | 9.4% | 1,494,962 | -94,284 |
| naive_average | weeks 9-13 | 200 | 12.5% | 10.9% | 2,139,292 | -383,511 |
| naive_average | all weeks | 520 | 13.3% | 9.5% | 1,595,355 | -176,159 |
| seasonal_naive | weeks 1-4 | 160 | 10.5% | 10.3% | 1,130,085 | 7,509 |
| seasonal_naive | weeks 5-8 | 160 | 10.4% | 10.6% | 2,038,554 | -225,245 |
| seasonal_naive | weeks 9-13 | 200 | 10.3% | 10.7% | 2,698,030 | -788,636 |
| seasonal_naive | all weeks | 520 | 10.4% | 10.5% | 2,012,670 | -370,317 |

## Estimated customer delay against the planted truth (evaluation only)

Correlation 0.90; mean absolute error 2.1 days over 400 customers (1.9 for stable payers, 4.4 for the customers whose payment behaviour got worse).

## Stress tests of the next 13 weeks (400 paired replications; minimum cash policy 3,367,930 CU)

Simulations (data_origin = scenario). Shares are simulated frequencies, not validated risk probabilities.

| run_key | scenario | min_cash | funding_gap | breach_frequency | liquidity_at_risk | end_cash |
|---|---|---|---|---|---|---|
| S0 | Baseline | 6,878,355 | 161 | 0.2% | 1,784,064 | 14,004,216 |
| S1 | Delayed collections | 1,910,352 | 1,474,925 | 95.2% | 1,778,027 | 8,122,792 |
| S2 | Top customers slip | 1,785,436 | 1,611,575 | 92.5% | 1,684,093 | 2,918,615 |
| S3 | Revenue shock | 6,878,355 | 161 | 0.2% | 1,784,064 | 11,524,567 |
| S4 | Supplier terms squeeze | 1,963,256 | 1,459,890 | 89.8% | 1,833,341 | 9,540,076 |
| S5 | Severe combined | -5,913,992 | 9,281,922 | 100.0% | 1,767,250 | -5,536,604 |
| S5+L1 | S5 + Accelerate collections | -4,139,449 | 7,507,379 | 100.0% | 1,776,630 | -3,709,587 |
| S5+L2 | S5 + Defer capex | -5,435,668 | 8,803,598 | 100.0% | 1,751,486 | -4,877,864 |
| S5+L3 | S5 + Stretch payables | -3,089,068 | 6,456,998 | 100.0% | 1,787,995 | -2,774,049 |
| S5+L4 | S5 + All three levers | -785,289 | 4,153,219 | 100.0% | 1,674,267 | -288,292 |

## Sensitivity (one parameter at a time)

| parameter_label | value | mean_min_cash | p05_min_cash | mean_end_cash | mean_funding_gap | breach_frequency |
|---|---|---|---|---|---|---|
| Collection delay (days later) | 0.00 | 6,915,891 | 5,184,681 | 13,984,444 | 0 | 0.0% |
| Collection delay (days later) | 5.00 | 4,293,304 | 2,927,818 | 11,040,555 | 80,548 | 21.0% |
| Collection delay (days later) | 10.00 | 1,922,214 | 129,462 | 8,111,481 | 1,472,050 | 92.0% |
| Collection delay (days later) | 15.00 | -723,785 | -2,552,736 | 5,125,321 | 4,091,716 | 100.0% |
| Collection delay (days later) | 20.00 | -3,467,354 | -5,273,914 | 2,142,400 | 6,835,284 | 100.0% |
| Collection delay (days later) | 30.00 | -8,792,564 | -10,656,370 | -3,604,673 | 12,160,494 | 100.0% |
| Suppliers paid earlier (days) | 0.00 | 6,915,891 | 5,184,681 | 13,984,444 | 0 | 0.0% |
| Suppliers paid earlier (days) | 5.00 | 5,382,321 | 3,701,857 | 12,282,709 | 11,375 | 4.0% |
| Suppliers paid earlier (days) | 10.00 | 3,670,613 | 2,029,695 | 10,940,026 | 341,056 | 42.0% |
| Suppliers paid earlier (days) | 15.00 | 2,001,163 | 285,808 | 9,521,868 | 1,454,631 | 88.0% |
| Suppliers paid earlier (days) | 20.00 | 384,240 | -1,366,630 | 7,951,470 | 2,984,771 | 98.0% |
| Suppliers paid earlier (days) | 30.00 | -2,627,549 | -4,399,121 | 5,200,711 | 5,995,479 | 100.0% |
| Invoicing change | 0.00 | 6,915,891 | 5,184,681 | 13,984,444 | 0 | 0.0% |
| Invoicing change | -0.05 | 6,915,891 | 5,184,681 | 13,160,282 | 0 | 0.0% |
| Invoicing change | -0.10 | 6,915,891 | 5,184,681 | 12,336,119 | 0 | 0.0% |
| Invoicing change | -0.15 | 6,915,891 | 5,184,681 | 11,511,957 | 0 | 0.0% |
| Invoicing change | -0.20 | 6,915,891 | 5,184,681 | 10,687,794 | 0 | 0.0% |
| Invoicing change | -0.30 | 6,915,891 | 5,184,681 | 9,039,469 | 0 | 0.0% |
