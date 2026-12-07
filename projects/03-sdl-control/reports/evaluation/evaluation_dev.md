# SDL Control analytical evaluation (dev)

Synthetic data. The outputs are `analytical_estimate`: model results checked against the simulated truth, not findings about a real supply chain. The rules and thresholds were written by the project author, who also wrote the generator, so agreement with the truth is weaker evidence than agreement with an independent source would be.

## Supplier segmentation

Four hidden profiles against four observed-behaviour segments: accuracy 100.0% over 3 suppliers with enough history (>= 20 closed lines).

| Method | Precision | Recall |
|---|---|---|
| Segmentation (any non-reliable segment) | 1.000 | 1.000 |
| Baseline (on-time rate below 80%) | 1.000 | 1.000 |

Confusion (rows = hidden profile, columns = segment):

| profile | reliable | erratic | chronically_late | short_shipper |
|---|---|---|---|---|
| reliable | 2 | 0 | 0 | 0 |
| erratic | 0 | 1 | 0 | 0 |
| chronically_late | 0 | 0 | 0 | 0 |
| short_shipper | 0 | 0 | 0 | 0 |

## Late-delivery risk of a purchase-order line

Chronological split at 2025-10-06 (train 2,163 lines, test 679). Features are known at the order date (supplier history before it).

| model | auc | brier |
|---|---|---|
| logistic (candidate) | 0.668 | 0.077 |
| supplier history (baseline) | 0.669 | 0.076 |
| global prior (baseline) | 0.500 | 0.085 |

A model that does not beat the supplier-history baseline adds nothing to it; read the table that way.

## Exception detection against the injected disruptions

| kind | method | windows | detected | flagged_weeks | flagged_in_window | precision |
|---|---|---|---|---|---|---|
| supplier_outage | rule (candidate) | 3 | 0 | 0 | 0 | nan |
| supplier_outage | simple threshold (baseline) | 3 | 2 | 3 | 3 | 1.000 |
| lane_congestion | rule (candidate) | 2 | 2 | 3 | 3 | 1.000 |
| lane_congestion | simple threshold (baseline) | 2 | 2 | 3 | 3 | 1.000 |
| demand_spike | rule (candidate) | 3 | 3 | 79 | 5 | 0.063 |
| demand_spike | simple threshold (baseline) | 3 | 3 | 16 | 4 | 0.250 |

## Demand forecast

Test period: the last 12 weeks (from week index 40). Smoothing constant tuned per ABC class on the weeks before the test; selected model: **exponential_smoothing** (validation WAPE: naive 0.711, moving_average_4 0.569, exponential_smoothing 0.554).

| model | horizon_weeks | n | wape | bias | accuracy |
|---|---|---|---|---|---|
| exponential_smoothing | 1 | 360 | 0.603 | 0.023 | 0.397 |
| exponential_smoothing | 2 | 330 | 0.583 | 0.044 | 0.417 |
| exponential_smoothing | 3 | 300 | 0.581 | 0.065 | 0.419 |
| exponential_smoothing | 4 | 270 | 0.578 | 0.066 | 0.422 |
| moving_average_4 | 1 | 360 | 0.650 | 0.039 | 0.350 |
| moving_average_4 | 2 | 330 | 0.641 | 0.059 | 0.359 |
| moving_average_4 | 3 | 300 | 0.635 | 0.082 | 0.365 |
| moving_average_4 | 4 | 270 | 0.637 | 0.090 | 0.363 |
| naive | 1 | 360 | 0.733 | 0.037 | 0.267 |
| naive | 2 | 330 | 0.782 | 0.028 | 0.218 |
| naive | 3 | 300 | 0.782 | 0.050 | 0.218 |
| naive | 4 | 270 | 0.769 | 0.045 | 0.231 |

Accuracy = 1 - WAPE; bias > 0 means over-forecasting. Naive and moving average are the baselines.

## Stockout risk (next 14 days)

Origins from week 41 on (test); the calibration was fitted on earlier origins only. AUC is the ranking quality; Brier is lower-is-better; the constant Brier is the event rate used for everyone.

| model | n | event_rate | auc | brier |
|---|---|---|---|---|
| structural (normal demand) | 300 | 0.127 | 0.791 | 0.109 |
| calibrated | 300 | 0.127 | 0.828 | 0.090 |
| baseline: low days of supply | 300 | 0.127 | 0.827 | nan |
| baseline: constant | 300 | 0.127 | 0.500 | 0.111 |

Calibration of the calibrated risk (deciles of risk):

| decile | mean_risk | observed | n |
|---|---|---|---|
| 0 | 0.002 | 0.000 | 30 |
| 1 | 0.013 | 0.000 | 30 |
| 2 | 0.026 | 0.033 | 30 |
| 3 | 0.037 | 0.067 | 30 |
| 4 | 0.049 | 0.100 | 30 |
| 5 | 0.062 | 0.033 | 30 |
| 6 | 0.075 | 0.100 | 30 |
| 7 | 0.094 | 0.133 | 30 |
| 8 | 0.132 | 0.300 | 30 |
| 9 | 0.476 | 0.500 | 30 |

The output is a model score checked against simulated outcomes; it is not a validated risk probability for any real operation.
