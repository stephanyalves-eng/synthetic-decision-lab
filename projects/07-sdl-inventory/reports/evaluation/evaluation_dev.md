# SDL Inventory: forecast, lead-time and policy evaluation (dev)

_Synthetic data. Events are injected by the generator and known only to this evaluation. The results show that the methods recover planted patterns, not that they would work on a real network._

## Demand forecast: chronological holdout (train weeks 1 to 78, holdout the next 26)

One-step-ahead rolling forecasts; classes and smoothing constants come from the train weeks only. WAPE = sum of absolute errors / sum of actual demand; bias = sum of errors / sum of actual demand (positive = over-forecast).

| Method | Class | Positions | WAPE | Bias |
|---|---|---|---|---|
| Naive (last week) | all | 55 | 42.5% | -0.4% |
| Naive (last week) | intermittent | 21 | 112.7% | 1.3% |
| Moving average (13 weeks) | all | 55 | 31.9% | -0.7% |
| Moving average (13 weeks) | intermittent | 21 | 90.0% | -3.6% |
| SES, alpha 0.2 | all | 55 | 32.5% | -0.7% |
| SES, alpha 0.2 | intermittent | 21 | 90.6% | -2.4% |
| SES, alpha fitted on train | all | 55 | 32.7% | -0.8% |
| SES, alpha fitted on train | intermittent | 21 | 90.1% | -3.2% |
| Croston SBA | all | 55 | 32.4% | -5.8% |
| Croston SBA | intermittent | 21 | 89.1% | -7.2% |
| Planning rule (SBA if intermittent or lumpy, else SES) | all | 55 | 32.7% | -0.9% |
| Planning rule (SBA if intermittent or lumpy, else SES) | intermittent | 21 | 89.1% | -7.2% |

Planning rule by demand class (holdout):

| Class | Positions | WAPE | Bias |
|---|---|---|---|
| all | 55 | 32.7% | -0.9% |
| smooth | 29 | 30.9% | -0.8% |
| erratic | 2 | 28.9% | 3.8% |
| intermittent | 21 | 89.1% | -7.2% |
| lumpy | 3 | 110.1% | -13.5% |

## Planning forecast against the true 2025 weekly demand (positions with no event)

| Class | Positions | Median forecast / truth | 10th percentile | 90th percentile |
|---|---|---|---|---|
| all | 51 | 0.99 | 0.77 | 1.15 |
| smooth | 26 | 1.04 | 0.89 | 1.13 |
| erratic | 1 | 1.13 | 1.13 | 1.13 |
| intermittent | 20 | 0.89 | 0.76 | 1.32 |
| lumpy | 4 | 0.78 | 0.57 | 0.83 |

A ratio above 1 reflects the growth trend (the truth is the 2025 average, the forecast is for the week after the history).

## Supplier lead-time estimates

| Suppliers | n | Median relative error | Mean absolute relative error |
|---|---|---|---|
| all suppliers | 5 | 5.9% | 7.8% |
| not degraded | 4 | 1.0% | 7.7% |
| degraded | 1 | 8.1% | 8.1% |

Estimates use the last 52 weeks of received orders; degraded suppliers are under-estimated because part of the window is before the degradation.

## Supplier degradation: recent against earlier lead time

0 of 5 assessed suppliers flagged (mean lead time of the last 26 weeks above 1.25 times the earlier mean); 1 were degraded; precision 0.0%, recall 0.0%.

## Obsolescence: do the stock flags find collapsed demand?

| Flag | Collapsed positions | Flagged | True positives | Precision | Recall |
|---|---|---|---|---|---|
| slow-moving flag | 2 | 2 | 2 | 100.0% | 100.0% |
| excess or slow-moving value > 0 | 2 | 2 | 2 | 100.0% | 100.0% |

Precision is low by design of the definition: slow-moving stock also includes SKUs that are slow by nature, not only collapsed ones.

## Safety-stock model: target against simulated fill rate (optimized policy, 2026 simulation)

| Class | Positions | Target fill rate | Simulated, optimized | Gap | Simulated, current policy |
|---|---|---|---|---|---|
| all | 53 | 97.0% | 98.7% | +1.6 pt | 99.2% |
| smooth | 27 | 97.1% | 98.7% | +1.6 pt | 99.2% |
| erratic | 2 | 94.1% | 98.0% | +3.8 pt | 99.7% |
| intermittent | 20 | 96.8% | 97.4% | +0.7 pt | 98.2% |
| lumpy | 4 | 96.3% | 97.8% | +1.6 pt | 97.1% |

The normal approximation under-delivers on intermittent and lumpy demand; the simulation, not the formula, is the check on service (docs/model_card.md).
