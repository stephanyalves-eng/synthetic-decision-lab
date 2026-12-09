# SDL Quality: COPQ scenarios for 2026 (demo)

_Synthetic data. 2026 is simulated from parameters estimated on 2025-H2 (window means, sigmas, Phase I limits, attribute event rates and costs), not from the generator's truth. Results compare levers in a synthetic plant and are not forecasts._

200 paired replications (common random numbers). Window annualised x1.984; 6,070,793 units a year. Top attribute machines (Q5): 8, 11, 10.

## Mean per scenario

| Scenario | Items changed | COPQ (CU) | Dimensional COPQ (CU) | Attribute COPQ (CU) | Dimensional defective units | Dimensional defective PPM | COPQ rate | COPQ 5th to 95th pct |
|---|---|---|---|---|---|---|---|---|
| Q1 Current process | 0 | 959,884 | 217,288 | 742,596 | 19,237 | 3,169 | 0.66% | 920,438 to 1,000,470 |
| Q2 Stabilize unstable streams | 68 | 840,846 | 98,250 | 742,596 | 9,392 | 1,547 | 0.58% | 801,004 to 881,307 |
| Q3 Center off-target streams | 12 | 949,341 | 206,745 | 742,596 | 16,542 | 2,725 | 0.65% | 909,958 to 989,960 |
| Q4 Reduce variation | 39 | 891,799 | 149,203 | 742,596 | 11,993 | 1,976 | 0.62% | 853,333 to 932,589 |
| Q5 Fix top attribute machines | 3 | 939,315 | 217,288 | 722,027 | 19,237 | 3,169 | 0.65% | 899,853 to 979,530 |

## Difference to Q1 (paired, 95% interval of the mean)

| Scenario | KPI | Difference | 95% interval | Replications better |
|---|---|---|---|---|
| Q2 Stabilize unstable streams | COPQ (CU) | -119,038 | -119,233 to -118,843 | 100% |
| Q2 Stabilize unstable streams | Dimensional defective units | -9,845 | -9,857 to -9,832 | 100% |
| Q3 Center off-target streams | COPQ (CU) | -10,543 | -10,561 to -10,524 | 100% |
| Q3 Center off-target streams | Dimensional defective units | -2,695 | -2,698 to -2,691 | 100% |
| Q4 Reduce variation | COPQ (CU) | -68,085 | -68,231 to -67,938 | 100% |
| Q4 Reduce variation | Dimensional defective units | -7,244 | -7,252 to -7,235 | 100% |
| Q5 Fix top attribute machines | COPQ (CU) | -20,569 | -20,889 to -20,249 | 100% |
| Q5 Fix top attribute machines | Dimensional defective units | +0 | +0 to +0 | 0% |
