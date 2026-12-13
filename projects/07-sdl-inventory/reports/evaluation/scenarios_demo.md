# SDL Inventory: 2026 policy scenarios (demo)

_Simulations (data_origin = scenario), not forecasts. Parameters are estimated from the history; demand and lead times are drawn; 30 paired replications share random streams. Costs in CU._

| Scenario | Total cost | Holding | Ordering | Lost margin | Fill rate | Stockout frequency | Avg inventory value |
|---|---|---|---|---|---|---|---|
| I1 Current policy | 4,347,158 | 2,563,235 | 1,505,687 | 278,236 | 99.3% | 1.2% | 14,344,268 |
| I2 Optimized policy | 3,934,058 | 2,499,703 | 909,772 | 524,583 | 98.5% | 2.2% | 14,029,389 |
| I3 Reduce stock only | 4,363,694 | 2,242,253 | 1,434,893 | 686,548 | 97.9% | 3.4% | 12,560,074 |
| I4 Higher service targets | 3,901,063 | 2,624,544 | 927,290 | 349,229 | 99.0% | 1.5% | 14,724,315 |
| I5 Faster suppliers | 3,848,614 | 2,472,931 | 900,335 | 475,349 | 98.7% | 2.0% | 13,879,866 |

## Change against I1 (paired, 95% interval)

| Scenario | KPI | Mean change | 95% interval | Replications better |
|---|---|---|---|---|
| I2 | Total cost (CU) | -413,100 | -426,700 to -399,500 | 100% |
| I2 | Lost margin (CU) | 246,347 | 233,345 to 259,349 | 0% |
| I2 | Fill rate | -0.8% | -0.8% to -0.8% | 0% |
| I2 | Average inventory value (CU) | -314,879 | -346,269 to -283,489 | 100% |
| I3 | Total cost (CU) | 16,536 | 10,317 to 22,755 | 20% |
| I3 | Lost margin (CU) | 408,312 | 402,046 to 414,578 | 0% |
| I3 | Fill rate | -1.4% | -1.4% to -1.3% | 0% |
| I3 | Average inventory value (CU) | -1,784,193 | -1,793,776 to -1,774,611 | 100% |
| I4 | Total cost (CU) | -446,096 | -459,999 to -432,193 | 100% |
| I4 | Lost margin (CU) | 70,993 | 57,007 to 84,978 | 0% |
| I4 | Fill rate | -0.4% | -0.4% to -0.3% | 0% |
| I4 | Average inventory value (CU) | 380,047 | 348,914 to 411,181 | 0% |
| I5 | Total cost (CU) | -498,544 | -511,226 to -485,862 | 100% |
| I5 | Lost margin (CU) | 197,112 | 185,222 to 209,002 | 0% |
| I5 | Fill rate | -0.6% | -0.7% to -0.6% | 0% |
| I5 | Average inventory value (CU) | -464,402 | -493,231 to -435,572 | 100% |

## Savings: theoretical against simulated (positive = saving)

The theoretical column is the textbook estimate (holding cost on cycle plus safety stock and ordering cost, no stockout cost); the simulated column is the paired change in simulated total cost including lost margin. They are different quantities and are never added.

| Scenario | Basis | Inventory reduction | Holding | Ordering | Lost margin | Net |
|---|---|---|---|---|---|---|
| I2 | theoretical | 602,383 | 116,073 | 605,895 | n/a | 721,968 |
| I3 | theoretical | 2,125,716 | 383,291 | -9,184 | n/a | 374,107 |
| I4 | theoretical | -199,724 | -28,075 | 605,895 | n/a | 577,820 |
| I5 | theoretical | 786,679 | 149,029 | 605,895 | n/a | 754,924 |
| I2 | simulated | 314,879 | 63,532 | 595,915 | -246,347 | 413,100 |
| I3 | simulated | 1,784,193 | 320,982 | 70,794 | -408,312 | -16,536 |
| I4 | simulated | -380,047 | -61,309 | 578,397 | -70,993 | 446,096 |
| I5 | simulated | 464,402 | 90,304 | 605,352 | -197,112 | 498,544 |

## Cost against service (one fill-rate target for every position)

| Point | Target | Fill rate | Avg inventory value | Holding | Ordering | Lost margin | Total cost |
|---|---|---|---|---|---|---|---|
| T800 | 80.0% | 98.1% | 13,575,497 | 2,418,360 | 901,129 | 685,607 | 4,005,096 |
| T900 | 90.0% | 98.2% | 13,592,552 | 2,421,273 | 901,550 | 670,461 | 3,993,283 |
| T950 | 95.0% | 98.3% | 13,786,669 | 2,456,168 | 904,030 | 607,947 | 3,968,144 |
| T970 | 97.0% | 98.4% | 13,983,894 | 2,491,744 | 908,637 | 526,636 | 3,927,017 |
| T980 | 98.0% | 98.7% | 14,242,000 | 2,538,327 | 915,328 | 433,335 | 3,886,990 |
| T990 | 99.0% | 99.1% | 14,687,294 | 2,618,392 | 929,899 | 286,255 | 3,834,546 |
| T995 (lowest cost) | 99.5% | 99.5% | 15,195,710 | 2,709,578 | 941,466 | 181,301 | 3,832,345 |
| T999 | 99.9% | 99.8% | 16,157,790 | 2,881,838 | 961,544 | 87,592 | 3,930,974 |
| CUR | n/a | 99.3% | 14,385,387 | 2,570,545 | 1,505,891 | 279,462 | 4,355,897 |
