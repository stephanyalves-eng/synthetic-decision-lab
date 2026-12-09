# SDL Quality: COPQ scenarios for 2026 (dev)

_Synthetic data. 2026 is simulated from parameters estimated on 2025-H2 (window means, sigmas, Phase I limits, attribute event rates and costs), not from the generator's truth. Results compare levers in a synthetic plant and are not forecasts._

200 paired replications (common random numbers). Window annualised x1.984; 70,749 units a year. Top attribute machines (Q5): 2, 4, 1.

## Mean per scenario

| Scenario | Items changed | COPQ (CU) | Dimensional COPQ (CU) | Attribute COPQ (CU) | Dimensional defective units | Dimensional defective PPM | COPQ rate | COPQ 5th to 95th pct |
|---|---|---|---|---|---|---|---|---|
| Q1 Current process | 0 | 14,161 | 7,550 | 6,610 | 915 | 12,934 | 0.86% | 11,434 to 17,138 |
| Q2 Stabilize unstable streams | 8 | 6,768 | 158 | 6,610 | 8 | 111 | 0.41% | 4,287 to 10,157 |
| Q3 Center off-target streams | 0 | 14,161 | 7,550 | 6,610 | 915 | 12,934 | 0.86% | 11,434 to 17,138 |
| Q4 Reduce variation | 1 | 14,041 | 7,431 | 6,610 | 912 | 12,892 | 0.85% | 11,332 to 17,021 |
| Q5 Fix top attribute machines | 3 | 11,348 | 7,550 | 3,798 | 915 | 12,934 | 0.69% | 9,353 to 13,650 |

## Difference to Q1 (paired, 95% interval of the mean)

| Scenario | KPI | Difference | 95% interval | Replications better |
|---|---|---|---|---|
| Q2 Stabilize unstable streams | COPQ (CU) | -7,392 | -7,454 to -7,330 | 100% |
| Q2 Stabilize unstable streams | Dimensional defective units | -907 | -911 to -903 | 100% |
| Q3 Center off-target streams | COPQ (CU) | +0 | +0 to +0 | 0% |
| Q3 Center off-target streams | Dimensional defective units | +0 | +0 to +0 | 0% |
| Q4 Reduce variation | COPQ (CU) | -119 | -126 to -112 | 98% |
| Q4 Reduce variation | Dimensional defective units | -3 | -3 to -3 | 98% |
| Q5 Fix top attribute machines | COPQ (CU) | -2,812 | -2,922 to -2,703 | 100% |
| Q5 Fix top attribute machines | Dimensional defective units | +0 | +0 to +0 | 0% |
