# SDL Performance scenarios (dev), FY2026

_Synthetic data. Scenarios are simulations under stated assumptions (`data_origin = scenario`), not forecasts of real events or validated estimates._

200 paired replications per scenario (common random numbers: every scenario uses the same draws). Money in million CU. Mean with a 95% t interval of the mean; the 2.5% to 97.5% range of the replications is the spread of outcomes. Fixed costs are not random. Noise spreads from the FY2025 forecast errors: cell 0.199, unit x month 0.093 (log scale).

## Scenario definitions

| Key | Scenario | Definition |
|---|---|---|
| A | Baseline | FY2026 driven by the FY2025 drivers, no shock. |
| S1 | Input cost +10% | Material cost index 10% higher all year. |
| S2 | Freight +20% | Outbound freight per unit 20% higher. |
| S3 | Price +3% | List prices 3% higher; volume reacts through the elasticities estimated in M4, never the hidden true ones. |
| S4 | Volume -5% | Demand 5% lower in every segment. |
| S5 | Cost shock with price response | S1 plus a 3% price increase. |

## KPI levels

| Scenario | net_revenue | units | contribution_margin | contribution_margin_ratio | fixed_costs | ebitda | ebitda_margin | break_even_revenue |
|---|---|---|---|---|---|---|---|---|
| A | 10.32 M | 227 k | 3.90 M | 37.76% | -2.72 M | 1.18 M | 11.45% | 7.20 M |
| S1 | 10.32 M | 227 k | 3.44 M | 33.36% | -2.72 M | 0.73 M | 7.05% | 8.16 M |
| S2 | 10.32 M | 227 k | 3.82 M | 36.99% | -2.72 M | 1.10 M | 10.68% | 7.35 M |
| S3 | 10.30 M | 220 k | 4.07 M | 39.52% | -2.72 M | 1.36 M | 13.14% | 6.88 M |
| S4 | 9.81 M | 216 k | 3.70 M | 37.76% | -2.72 M | 0.99 M | 10.06% | 7.20 M |
| S5 | 10.30 M | 220 k | 3.63 M | 35.25% | -2.72 M | 0.92 M | 8.87% | 7.72 M |

## Paired differences against the baseline

| Scenario | KPI | Mean difference | 95% interval of the mean | 2.5% to 97.5% of replications |
|---|---|---|---|---|
| S1 Input cost +10% | net_revenue | +0.00 M | +0.00 M to +0.00 M | +0.00 M to +0.00 M |
| S1 Input cost +10% | units | +0 k | +0 k to +0 k | +0 k to +0 k |
| S1 Input cost +10% | contribution_margin | -0.45 M | -0.46 M to -0.45 M | -0.50 M to -0.42 M |
| S1 Input cost +10% | ebitda | -0.45 M | -0.46 M to -0.45 M | -0.50 M to -0.42 M |
| S1 Input cost +10% | ebitda_margin | -4.40 pp | -4.42 pp to -4.38 pp | -4.69 pp to -4.12 pp |
| S2 Freight +20% | net_revenue | +0.00 M | +0.00 M to +0.00 M | +0.00 M to +0.00 M |
| S2 Freight +20% | units | +0 k | +0 k to +0 k | +0 k to +0 k |
| S2 Freight +20% | contribution_margin | -0.08 M | -0.08 M to -0.08 M | -0.08 M to -0.08 M |
| S2 Freight +20% | ebitda | -0.08 M | -0.08 M to -0.08 M | -0.08 M to -0.08 M |
| S2 Freight +20% | ebitda_margin | -0.77 pp | -0.77 pp to -0.77 pp | -0.77 pp to -0.77 pp |
| S3 Price +3% | net_revenue | -0.02 M | -0.04 M to -0.00 M | -0.30 M to +0.24 M |
| S3 Price +3% | units | -7 k | -8 k to -7 k | -13 k to -2 k |
| S3 Price +3% | contribution_margin | +0.17 M | +0.17 M to +0.18 M | +0.06 M to +0.28 M |
| S3 Price +3% | ebitda | +0.17 M | +0.17 M to +0.18 M | +0.06 M to +0.28 M |
| S3 Price +3% | ebitda_margin | +1.69 pp | +1.64 pp to +1.74 pp | +0.91 pp to +2.32 pp |
| S4 Volume -5% | net_revenue | -0.52 M | -0.52 M to -0.51 M | -0.54 M to -0.50 M |
| S4 Volume -5% | units | -11 k | -11 k to -11 k | -12 k to -11 k |
| S4 Volume -5% | contribution_margin | -0.19 M | -0.20 M to -0.19 M | -0.21 M to -0.18 M |
| S4 Volume -5% | ebitda | -0.19 M | -0.20 M to -0.19 M | -0.21 M to -0.18 M |
| S4 Volume -5% | ebitda_margin | -1.38 pp | -1.39 pp to -1.38 pp | -1.44 pp to -1.33 pp |
| S5 Cost shock with price response | net_revenue | -0.02 M | -0.04 M to -0.00 M | -0.30 M to +0.24 M |
| S5 Cost shock with price response | units | -7 k | -8 k to -7 k | -13 k to -2 k |
| S5 Cost shock with price response | contribution_margin | -0.27 M | -0.27 M to -0.26 M | -0.35 M to -0.18 M |
| S5 Cost shock with price response | ebitda | -0.27 M | -0.27 M to -0.26 M | -0.35 M to -0.18 M |
| S5 Cost shock with price response | ebitda_margin | -2.58 pp | -2.63 pp to -2.53 pp | -3.40 pp to -1.97 pp |

## Reading the results

- The intervals cover the simulation noise and, for the price scenarios, the uncertainty of the estimated elasticities. They do not cover model error: the FY2026 drivers are extrapolated from FY2025 and the elasticities are constant by segment.
- Fixed costs carry FY2025 over with each account's last change, one-off expenses included.
