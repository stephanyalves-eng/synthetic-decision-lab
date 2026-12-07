# SDL Control analytical evaluation (demo)

Synthetic data. The outputs are `analytical_estimate`: model results checked against the simulated truth, not findings about a real supply chain. The rules and thresholds were written by the project author, who also wrote the generator, so agreement with the truth is weaker evidence than agreement with an independent source would be.

## Supplier segmentation

Four hidden profiles against four observed-behaviour segments: accuracy 93.4% over 471 suppliers with enough history (>= 20 closed lines).

| Method | Precision | Recall |
|---|---|---|
| Segmentation (any non-reliable segment) | 0.979 | 0.995 |
| Baseline (on-time rate below 80%) | 0.973 | 0.772 |

Confusion (rows = hidden profile, columns = segment):

| profile | reliable | erratic | chronically_late | short_shipper |
|---|---|---|---|---|
| reliable | 278 | 4 | 0 | 0 |
| erratic | 0 | 47 | 25 | 0 |
| chronically_late | 0 | 1 | 69 | 0 |
| short_shipper | 1 | 0 | 0 | 46 |

## Late-delivery risk of a purchase-order line

Chronological split at 2025-10-06 (train 197,556 lines, test 62,366). Features are known at the order date (supplier history before it).

| model | auc | brier |
|---|---|---|
| logistic (candidate) | 0.784 | 0.131 |
| supplier history (baseline) | 0.783 | 0.130 |
| global prior (baseline) | 0.500 | 0.159 |

A model that does not beat the supplier-history baseline adds nothing to it; read the table that way.

## Exception detection against the injected disruptions

| kind | method | windows | detected | flagged_weeks | flagged_in_window | precision |
|---|---|---|---|---|---|---|
| supplier_outage | rule (candidate) | 3 | 1 | 1 | 1 | 1.000 |
| supplier_outage | simple threshold (baseline) | 3 | 1 | 5 | 1 | 0.200 |
| lane_congestion | rule (candidate) | 2 | 2 | 7 | 4 | 0.571 |
| lane_congestion | simple threshold (baseline) | 2 | 2 | 6 | 3 | 0.500 |
| demand_spike | rule (candidate) | 3 | 3 | 6 | 6 | 1.000 |
| demand_spike | simple threshold (baseline) | 3 | 2 | 3 | 3 | 1.000 |

## Demand forecast

Test period: the last weeks of the window, from week index 40 (config forecast.test_weeks). Smoothing constant tuned per ABC class on the weeks before the test; selected model: **exponential_smoothing** (validation WAPE: naive 0.772, moving_average_4 0.643, exponential_smoothing 0.607).

| model | horizon_weeks | n | wape | bias | accuracy |
|---|---|---|---|---|---|
| exponential_smoothing | 1 | 35970 | 0.624 | 0.023 | 0.376 |
| exponential_smoothing | 2 | 32970 | 0.623 | 0.082 | 0.377 |
| exponential_smoothing | 3 | 29970 | 0.631 | 0.098 | 0.369 |
| exponential_smoothing | 4 | 26970 | 0.635 | 0.102 | 0.365 |
| moving_average_4 | 1 | 35970 | 0.690 | 0.061 | 0.310 |
| moving_average_4 | 2 | 32970 | 0.718 | 0.130 | 0.282 |
| moving_average_4 | 3 | 29970 | 0.738 | 0.158 | 0.262 |
| moving_average_4 | 4 | 26970 | 0.753 | 0.176 | 0.247 |
| naive | 1 | 35970 | 0.784 | 0.048 | 0.216 |
| naive | 2 | 32970 | 0.862 | 0.115 | 0.138 |
| naive | 3 | 29970 | 0.890 | 0.141 | 0.110 |
| naive | 4 | 26970 | 0.904 | 0.157 | 0.096 |

Accuracy = 1 - WAPE; bias > 0 means over-forecasting. Naive and moving average are the baselines.

## Stockout risk (next 14 days)

Origins from week 41 on (test); the calibration was fitted on earlier origins only. AUC is the ranking quality; Brier is lower-is-better; the constant Brier is the event rate used for everyone.

| model | n | event_rate | auc | brier |
|---|---|---|---|---|
| structural (normal demand) | 29982 | 0.094 | 0.794 | 0.098 |
| calibrated | 29982 | 0.094 | 0.836 | 0.063 |
| baseline: low days of supply | 29982 | 0.094 | 0.835 | nan |
| baseline: constant | 29982 | 0.094 | 0.500 | 0.085 |

Calibration of the calibrated risk (deciles of risk):

| decile | mean_risk | observed | n |
|---|---|---|---|
| 0 | 0.003 | 0.014 | 2999 |
| 1 | 0.011 | 0.013 | 2998 |
| 2 | 0.022 | 0.028 | 2998 |
| 3 | 0.034 | 0.025 | 2998 |
| 4 | 0.047 | 0.037 | 2998 |
| 5 | 0.063 | 0.047 | 2998 |
| 6 | 0.082 | 0.064 | 2998 |
| 7 | 0.111 | 0.084 | 2998 |
| 8 | 0.171 | 0.145 | 2998 |
| 9 | 0.490 | 0.485 | 2999 |

The output is a model score checked against simulated outcomes; it is not a validated risk probability for any real operation.
