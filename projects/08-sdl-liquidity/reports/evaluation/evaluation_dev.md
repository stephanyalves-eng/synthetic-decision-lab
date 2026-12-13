# SDL Liquidity evaluation (dev)

Synthetic data. The forecast is an analytical estimate; the stress tests are simulations, not forecasts.

## 13-week forecast backtest (information up to each origin only)

| method | horizon_group | n | forecast_error | receipts_wape | closing_cash_mae | closing_cash_bias |
|---|---|---|---|---|---|---|
| ledger_model | weeks 1-4 | 160 | 32.4% | 53.2% | 47,563 | 36,185 |
| ledger_model | weeks 5-8 | 160 | 31.6% | 49.7% | 71,422 | 65,180 |
| ledger_model | weeks 9-13 | 200 | 30.1% | 47.0% | 101,104 | 91,030 |
| ledger_model | all weeks | 520 | 31.3% | 49.8% | 75,497 | 66,201 |
| naive_average | weeks 1-4 | 160 | 31.6% | 49.5% | 62,742 | -7,103 |
| naive_average | weeks 5-8 | 160 | 30.0% | 48.1% | 111,339 | -11,876 |
| naive_average | weeks 9-13 | 200 | 29.3% | 44.7% | 148,512 | -24,037 |
| naive_average | all weeks | 520 | 30.2% | 47.2% | 110,683 | -15,085 |
| seasonal_naive | weeks 1-4 | 160 | 43.5% | 67.1% | 67,497 | 7,972 |
| seasonal_naive | weeks 5-8 | 160 | 44.7% | 66.0% | 92,097 | 30,902 |
| seasonal_naive | weeks 9-13 | 200 | 42.8% | 59.7% | 90,225 | 35,355 |
| seasonal_naive | all weeks | 520 | 43.6% | 63.9% | 83,808 | 25,559 |

## Estimated customer delay against the planted truth (evaluation only)

Correlation 0.90; mean absolute error 2.5 days over 20 customers (2.6 for stable payers, 1.5 for the customers whose payment behaviour got worse).

## Stress tests of the next 13 weeks (400 paired replications; minimum cash policy 49,601 CU)

Simulations (data_origin = scenario). Shares are simulated frequencies, not validated risk probabilities.

| run_key | scenario | min_cash | funding_gap | breach_frequency | liquidity_at_risk | end_cash |
|---|---|---|---|---|---|---|
| S0 | Baseline | 5,224 | 46,146 | 87.8% | 70,498 | 107,592 |
| S1 | Delayed collections | -68,026 | 117,627 | 100.0% | 63,626 | 47,556 |
| S2 | Top customers slip | -200,412 | 250,013 | 100.0% | 59,101 | -110,651 |
| S3 | Revenue shock | 5,082 | 46,243 | 88.0% | 70,356 | 93,767 |
| S4 | Supplier terms squeeze | -50,030 | 99,631 | 100.0% | 63,174 | 57,917 |
| S5 | Severe combined | -301,334 | 350,935 | 100.0% | 69,733 | -213,072 |
| S5+L1 | S5 + Accelerate collections | -225,060 | 274,661 | 100.0% | 58,665 | -134,344 |
| S5+L2 | S5 + Defer capex | -279,096 | 328,696 | 100.0% | 61,128 | -172,714 |
| S5+L3 | S5 + Stretch payables | -266,327 | 315,928 | 100.0% | 63,630 | -181,077 |
| S5+L4 | S5 + All three levers | -167,045 | 216,646 | 100.0% | 58,557 | -61,991 |

## Sensitivity (one parameter at a time)

| parameter_label | value | mean_min_cash | p05_min_cash | mean_end_cash | mean_funding_gap | breach_frequency |
|---|---|---|---|---|---|---|
| Collection delay (days later) | 0.00 | 9,042 | -55,684 | 103,621 | 41,850 | 87.0% |
| Collection delay (days later) | 5.00 | -32,257 | -91,545 | 74,817 | 81,858 | 100.0% |
| Collection delay (days later) | 10.00 | -64,622 | -129,171 | 44,169 | 114,223 | 100.0% |
| Collection delay (days later) | 15.00 | -98,673 | -173,378 | 7,814 | 148,274 | 100.0% |
| Collection delay (days later) | 20.00 | -138,362 | -187,163 | -29,871 | 187,963 | 100.0% |
| Collection delay (days later) | 30.00 | -196,541 | -265,292 | -92,138 | 246,142 | 100.0% |
| Suppliers paid earlier (days) | 0.00 | 9,042 | -55,684 | 103,621 | 41,850 | 87.0% |
| Suppliers paid earlier (days) | 5.00 | -8,948 | -72,710 | 85,905 | 58,796 | 97.0% |
| Suppliers paid earlier (days) | 10.00 | -27,777 | -91,304 | 70,660 | 77,378 | 100.0% |
| Suppliers paid earlier (days) | 15.00 | -46,321 | -105,762 | 53,795 | 95,922 | 100.0% |
| Suppliers paid earlier (days) | 20.00 | -61,069 | -129,617 | 37,598 | 110,670 | 100.0% |
| Suppliers paid earlier (days) | 30.00 | -95,059 | -165,084 | 835 | 144,660 | 100.0% |
| Invoicing change | 0.00 | 9,042 | -55,684 | 103,621 | 41,850 | 87.0% |
| Invoicing change | -0.05 | 9,010 | -55,701 | 99,040 | 41,880 | 87.0% |
| Invoicing change | -0.10 | 8,978 | -55,719 | 94,458 | 41,911 | 87.0% |
| Invoicing change | -0.15 | 8,946 | -55,736 | 89,877 | 41,941 | 87.0% |
| Invoicing change | -0.20 | 8,901 | -55,753 | 85,296 | 41,971 | 87.0% |
| Invoicing change | -0.30 | 8,768 | -55,788 | 76,133 | 42,080 | 90.0% |
