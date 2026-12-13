# SDL Inventory: forecast, lead-time and policy evaluation (demo)

_Synthetic data. Events are injected by the generator and known only to this evaluation. The results show that the methods recover planted patterns, not that they would work on a real network._

## Demand forecast: chronological holdout (train weeks 1 to 78, holdout the next 26)

One-step-ahead rolling forecasts; classes and smoothing constants come from the train weeks only. WAPE = sum of absolute errors / sum of actual demand; bias = sum of errors / sum of actual demand (positive = over-forecast).

| Method | Class | Positions | WAPE | Bias |
|---|---|---|---|---|
| Naive (last week) | all | 5,422 | 40.2% | 0.1% |
| Naive (last week) | intermittent | 1,786 | 108.8% | -0.9% |
| Moving average (13 weeks) | all | 5,422 | 31.1% | -0.1% |
| Moving average (13 weeks) | intermittent | 1,786 | 86.1% | -6.7% |
| SES, alpha 0.2 | all | 5,422 | 31.0% | -0.0% |
| SES, alpha 0.2 | intermittent | 1,786 | 87.0% | -4.7% |
| SES, alpha fitted on train | all | 5,422 | 30.7% | 0.1% |
| SES, alpha fitted on train | intermittent | 1,786 | 86.0% | -6.3% |
| Croston SBA | all | 5,422 | 30.9% | -4.7% |
| Croston SBA | intermittent | 1,786 | 86.7% | -8.8% |
| Planning rule (SBA if intermittent or lumpy, else SES) | all | 5,422 | 30.7% | 0.0% |
| Planning rule (SBA if intermittent or lumpy, else SES) | intermittent | 1,786 | 86.7% | -8.8% |

Planning rule by demand class (holdout):

| Class | Positions | WAPE | Bias |
|---|---|---|---|
| all | 5,422 | 30.7% | 0.0% |
| smooth | 3,222 | 29.3% | 0.3% |
| erratic | 191 | 44.9% | -3.9% |
| intermittent | 1,786 | 86.7% | -8.8% |
| lumpy | 223 | 92.4% | 2.2% |

## Planning forecast against the true 2025 weekly demand (positions with no event)

| Class | Positions | Median forecast / truth | 10th percentile | 90th percentile |
|---|---|---|---|---|
| all | 5,053 | 0.99 | 0.78 | 1.24 |
| smooth | 3,111 | 1.00 | 0.84 | 1.20 |
| erratic | 122 | 1.01 | 0.78 | 1.22 |
| intermittent | 1,639 | 0.97 | 0.70 | 1.32 |
| lumpy | 181 | 0.96 | 0.72 | 1.30 |

A ratio above 1 reflects the growth trend (the truth is the 2025 average, the forecast is for the week after the history).

## Supplier lead-time estimates

| Suppliers | n | Median relative error | Mean absolute relative error |
|---|---|---|---|
| all suppliers | 200 | -0.2% | 6.1% |
| not degraded | 180 | -0.4% | 2.6% |
| degraded | 20 | 32.5% | 37.8% |

Estimates use the last 52 weeks of received orders; degraded suppliers are under-estimated because part of the window is before the degradation.

## Supplier degradation: recent against earlier lead time

13 of 200 assessed suppliers flagged (mean lead time of the last 26 weeks above 1.25 times the earlier mean); 20 were degraded; precision 92.3%, recall 60.0%.

## Obsolescence: do the stock flags find collapsed demand?

| Flag | Collapsed positions | Flagged | True positives | Precision | Recall |
|---|---|---|---|---|---|
| slow-moving flag | 217 | 249 | 138 | 55.4% | 63.6% |
| excess or slow-moving value > 0 | 217 | 406 | 165 | 40.6% | 76.0% |

Precision is low by design of the definition: slow-moving stock also includes SKUs that are slow by nature, not only collapsed ones.

## Safety-stock model: target against simulated fill rate (optimized policy, 2026 simulation)

| Class | Positions | Target fill rate | Simulated, optimized | Gap | Simulated, current policy |
|---|---|---|---|---|---|
| all | 5,198 | 96.4% | 98.5% | +2.1 pt | 99.3% |
| smooth | 3,119 | 96.4% | 98.5% | +2.2 pt | 99.4% |
| erratic | 166 | 96.6% | 97.3% | +0.6 pt | 97.3% |
| intermittent | 1,703 | 96.4% | 97.6% | +1.3 pt | 97.4% |
| lumpy | 210 | 96.3% | 96.5% | +0.2 pt | 96.7% |

The gap is smallest for the irregular classes, where the normal approximation is weakest; the simulation, not the formula, is the check on service (docs/model_card.md).
