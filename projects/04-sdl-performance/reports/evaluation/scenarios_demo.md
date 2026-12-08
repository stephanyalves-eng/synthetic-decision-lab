# SDL Performance scenarios (demo), FY2026

_Synthetic data. Scenarios are simulations under stated assumptions (`data_origin = scenario`), not forecasts of real events or validated estimates._

200 paired replications per scenario (common random numbers: every scenario uses the same draws). Money in million CU. Mean with a 95% t interval of the mean; the 2.5% to 97.5% range of the replications is the spread of outcomes. Fixed costs are not random. Noise spreads from the FY2025 forecast errors: cell 0.211, unit x month 0.063 (log scale).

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
| A | 92.83 M | 2,007 k | 37.13 M | 40.00% | -24.32 M | 12.81 M | 13.80% | 60.86 M |
| S1 | 92.83 M | 2,007 k | 33.38 M | 35.96% | -24.32 M | 9.06 M | 9.76% | 67.74 M |
| S2 | 92.83 M | 2,007 k | 36.48 M | 39.30% | -24.32 M | 12.16 M | 13.10% | 61.96 M |
| S3 | 91.86 M | 1,928 k | 38.28 M | 41.67% | -24.32 M | 13.96 M | 15.20% | 58.41 M |
| S4 | 88.19 M | 1,906 k | 35.28 M | 40.00% | -24.32 M | 10.96 M | 12.42% | 60.86 M |
| S5 | 91.86 M | 1,928 k | 34.67 M | 37.75% | -24.32 M | 10.35 M | 11.27% | 64.52 M |

## Paired differences against the baseline

| Scenario | KPI | Mean difference | 95% interval of the mean | 2.5% to 97.5% of replications |
|---|---|---|---|---|
| S1 Input cost +10% | net_revenue | +0.00 M | +0.00 M to +0.00 M | +0.00 M to +0.00 M |
| S1 Input cost +10% | units | +0 k | +0 k to +0 k | +0 k to +0 k |
| S1 Input cost +10% | contribution_margin | -3.76 M | -3.77 M to -3.74 M | -4.00 M to -3.52 M |
| S1 Input cost +10% | ebitda | -3.76 M | -3.77 M to -3.74 M | -4.00 M to -3.52 M |
| S1 Input cost +10% | ebitda_margin | -4.05 pp | -4.06 pp to -4.03 pp | -4.30 pp to -3.81 pp |
| S2 Freight +20% | net_revenue | +0.00 M | +0.00 M to +0.00 M | +0.00 M to +0.00 M |
| S2 Freight +20% | units | +0 k | +0 k to +0 k | +0 k to +0 k |
| S2 Freight +20% | contribution_margin | -0.65 M | -0.65 M to -0.65 M | -0.67 M to -0.64 M |
| S2 Freight +20% | ebitda | -0.65 M | -0.65 M to -0.65 M | -0.67 M to -0.64 M |
| S2 Freight +20% | ebitda_margin | -0.70 pp | -0.70 pp to -0.70 pp | -0.71 pp to -0.70 pp |
| S3 Price +3% | net_revenue | -0.97 M | -1.01 M to -0.93 M | -1.59 M to -0.37 M |
| S3 Price +3% | units | -79 k | -80 k to -78 k | -91 k to -67 k |
| S3 Price +3% | contribution_margin | +1.15 M | +1.13 M to +1.17 M | +0.89 M to +1.42 M |
| S3 Price +3% | ebitda | +1.15 M | +1.13 M to +1.17 M | +0.89 M to +1.42 M |
| S3 Price +3% | ebitda_margin | +1.39 pp | +1.38 pp to +1.41 pp | +1.22 pp to +1.58 pp |
| S4 Volume -5% | net_revenue | -4.64 M | -4.65 M to -4.63 M | -4.73 M to -4.55 M |
| S4 Volume -5% | units | -100 k | -100 k to -100 k | -102 k to -98 k |
| S4 Volume -5% | contribution_margin | -1.86 M | -1.87 M to -1.85 M | -1.97 M to -1.74 M |
| S4 Volume -5% | ebitda | -1.86 M | -1.87 M to -1.85 M | -1.97 M to -1.74 M |
| S4 Volume -5% | ebitda_margin | -1.38 pp | -1.38 pp to -1.38 pp | -1.41 pp to -1.35 pp |
| S5 Cost shock with price response | net_revenue | -0.97 M | -1.01 M to -0.93 M | -1.59 M to -0.37 M |
| S5 Cost shock with price response | units | -79 k | -80 k to -78 k | -91 k to -67 k |
| S5 Cost shock with price response | contribution_margin | -2.46 M | -2.48 M to -2.44 M | -2.72 M to -2.25 M |
| S5 Cost shock with price response | ebitda | -2.46 M | -2.48 M to -2.44 M | -2.72 M to -2.25 M |
| S5 Cost shock with price response | ebitda_margin | -2.53 pp | -2.55 pp to -2.52 pp | -2.79 pp to -2.33 pp |

## Reading the results

- The intervals cover the simulation noise and, for the price scenarios, the uncertainty of the estimated elasticities. They do not cover model error: the FY2026 drivers are extrapolated from FY2025 and the elasticities are constant by segment.
- Fixed costs carry FY2025 over with each account's last change, one-off expenses included.
