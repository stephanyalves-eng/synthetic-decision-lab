# SDL Control scenario comparison (demo)

Synthetic data and hypothetical scenarios (`data_origin = scenario`). Nothing here is a forecast or an outcome in a real network.

4 replications per scenario on a reduced network, 95% t intervals over replications. Differences are scenario minus baseline A, per replication; **bold** means the interval excludes zero. Pairing is approximate (see the module docstring), so a difference smaller than the interval is not evidence of an effect.

## Scenarios

| Key | Name | What changes |
|---|---|---|
| A | Baseline | No disruption; the planning policy as configured. |
| S1 | Supplier outage | The 5 suppliers with most SKUs cannot ship for 21 days. |
| S2 | Lane congestion | All DCs receive 8 extra transit days on goods departing in a 14-day window. |
| S3 | Demand spike | Demand of two categories is 2.5 times higher for 21 days. |
| S4 | Outage with mitigation | S1 plus 3 extra days of safety stock in the planning policy. |
| S5 | Combined | S1, S2 and S3 together. |

## Baseline A (mean and 95% interval)

| KPI | Mean | 95% interval |
|---|---|---|
| OTIF (line) | 75.71 | 69.40 to 82.02 |
| Fill rate | 95.11 | 92.59 to 97.63 |
| Backorder rate | 4.83 | 2.35 to 7.32 |
| Cancelled rate | 0.05 | 0.02 to 0.09 |
| Stockout rate | 1.49 | 0.90 to 2.07 |
| Days of supply | 17.16 | 16.04 to 18.28 |

## Difference from baseline (mean, 95% interval)

| Scenario | OTIF (line) | Fill rate | Backorder rate | Cancelled rate | Stockout rate | Days of supply |
|---|---|---|---|---|---|---|
| S1 Supplier outage | **-1.72 pp (-2.21 to -1.23)** | **-0.89 pp (-1.14 to -0.64)** | **+0.79 pp (+0.51 to +1.08)** | **+0.10 pp (+0.05 to +0.15)** | **+0.23 pp (+0.13 to +0.33)** | **-0.16 d (-0.20 to -0.13)** |
| S2 Lane congestion | **-3.28 pp (-3.83 to -2.73)** | **-0.80 pp (-0.95 to -0.65)** | **+0.78 pp (+0.63 to +0.94)** | +0.02 pp (-0.00 to +0.04) | **+0.23 pp (+0.19 to +0.26)** | **-0.26 d (-0.31 to -0.20)** |
| S3 Demand spike | -0.31 pp (-0.83 to +0.21) | **-1.44 pp (-2.18 to -0.69)** | **+1.34 pp (+0.56 to +2.13)** | **+0.09 pp (+0.01 to +0.18)** | **+0.33 pp (+0.18 to +0.49)** | **-0.38 d (-0.72 to -0.05)** |
| S4 Outage with mitigation | **-1.48 pp (-2.01 to -0.94)** | **+1.21 pp (+0.48 to +1.94)** | **-1.24 pp (-1.96 to -0.53)** | **+0.04 pp (+0.00 to +0.07)** | **-0.39 pp (-0.59 to -0.19)** | **+2.73 d (+2.61 to +2.86)** |
| S5 Combined | **-4.34 pp (-5.15 to -3.53)** | **-3.27 pp (-3.65 to -2.89)** | **+2.76 pp (+2.32 to +3.21)** | **+0.51 pp (+0.37 to +0.64)** | **+0.79 pp (+0.67 to +0.92)** | **-0.67 d (-0.97 to -0.37)** |
| S4_vs_S1 S4 minus S1 | **+0.24 pp (+0.09 to +0.40)** | **+2.10 pp (+1.56 to +2.64)** | **-2.04 pp (-2.51 to -1.56)** | **-0.06 pp (-0.13 to -0.00)** | **-0.62 pp (-0.73 to -0.51)** | **+2.90 d (+2.76 to +3.04)** |

## Reading

- Outage without mitigation (S1): fill rate -0.89 pp (-1.14 to -0.64).
- Mitigation given the outage (S4 minus S1): fill rate +2.10 pp (+1.56 to +2.64) at +2.90 days of supply; the extra stock is an inventory cost that is not priced here, and S4 also differs from A by the safety-stock rule itself.
- Effect sizes depend on the assumed outage length, the supplier choice and the safety-stock rule, not on observed behaviour.
