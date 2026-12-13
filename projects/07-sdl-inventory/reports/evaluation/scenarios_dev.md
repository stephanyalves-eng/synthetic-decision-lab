# SDL Inventory: 2026 policy scenarios (dev)

_Simulations (data_origin = scenario), not forecasts. Parameters are estimated from the history; demand and lead times are drawn; 30 paired replications share random streams. Costs in CU._

| Scenario | Total cost | Holding | Ordering | Lost margin | Fill rate | Stockout frequency | Avg inventory value |
|---|---|---|---|---|---|---|---|
| I1 Current policy | 31,714 | 18,084 | 11,361 | 2,270 | 99.2% | 1.4% | 102,875 |
| I2 Optimized policy | 29,540 | 17,769 | 7,404 | 4,367 | 98.7% | 2.2% | 101,771 |
| I3 Reduce stock only | 32,248 | 16,032 | 10,929 | 5,287 | 98.1% | 3.1% | 91,760 |
| I4 Higher service targets | 29,397 | 18,433 | 7,533 | 3,431 | 99.2% | 1.5% | 105,591 |
| I5 Faster suppliers | 29,095 | 17,642 | 7,324 | 4,129 | 98.7% | 2.0% | 101,027 |

## Change against I1 (paired, 95% interval)

| Scenario | KPI | Mean change | 95% interval | Replications better |
|---|---|---|---|---|
| I2 | Total cost (CU) | -2,174 | -2,667 to -1,682 | 97% |
| I2 | Lost margin (CU) | 2,097 | 1,568 to 2,627 | 3% |
| I2 | Fill rate | -0.5% | -0.8% to -0.2% | 23% |
| I2 | Average inventory value (CU) | -1,104 | -1,711 to -496 | 77% |
| I3 | Total cost (CU) | 533 | 83 to 983 | 27% |
| I3 | Lost margin (CU) | 3,017 | 2,556 to 3,478 | 0% |
| I3 | Fill rate | -1.1% | -1.2% to -0.9% | 0% |
| I3 | Average inventory value (CU) | -11,115 | -11,691 to -10,539 | 100% |
| I4 | Total cost (CU) | -2,317 | -2,785 to -1,849 | 93% |
| I4 | Lost margin (CU) | 1,161 | 646 to 1,675 | 20% |
| I4 | Fill rate | 0.0% | -0.2% to 0.2% | 37% |
| I4 | Average inventory value (CU) | 2,716 | 2,137 to 3,295 | 3% |
| I5 | Total cost (CU) | -2,619 | -3,126 to -2,113 | 93% |
| I5 | Lost margin (CU) | 1,859 | 1,318 to 2,400 | 10% |
| I5 | Fill rate | -0.5% | -0.8% to -0.2% | 20% |
| I5 | Average inventory value (CU) | -1,847 | -2,369 to -1,326 | 90% |

## Savings: theoretical against simulated (positive = saving)

The theoretical column is the textbook estimate (holding cost on cycle plus safety stock and ordering cost, no stockout cost); the simulated column is the paired change in simulated total cost including lost margin. They are different quantities and are never added.

| Scenario | Basis | Inventory reduction | Holding | Ordering | Lost margin | Net |
|---|---|---|---|---|---|---|
| I2 | theoretical | 2,611 | 610 | 4,145 | n/a | 4,756 |
| I3 | theoretical | 13,345 | 2,469 | 0 | n/a | 2,469 |
| I4 | theoretical | -1,440 | -94 | 4,145 | n/a | 4,051 |
| I5 | theoretical | 3,160 | 705 | 4,145 | n/a | 4,850 |
| I2 | simulated | 1,104 | 315 | 3,957 | -2,097 | 2,174 |
| I3 | simulated | 11,115 | 2,052 | 432 | -3,017 | -533 |
| I4 | simulated | -2,716 | -349 | 3,827 | -1,161 | 2,317 |
| I5 | simulated | 1,847 | 442 | 4,036 | -1,859 | 2,619 |

## Cost against service (one fill-rate target for every position)

| Point | Target | Fill rate | Avg inventory value | Holding | Ordering | Lost margin | Total cost |
|---|---|---|---|---|---|---|---|
| T900 | 90.0% | 97.9% | 100,799 | 17,603 | 7,205 | 5,337 | 30,144 |
| T930 | 93.0% | 97.9% | 100,799 | 17,603 | 7,205 | 5,337 | 30,144 |
| T950 | 95.0% | 97.9% | 100,799 | 17,603 | 7,205 | 5,337 | 30,144 |
| T970 | 97.0% | 98.4% | 102,031 | 17,831 | 7,234 | 4,481 | 29,546 |
| T980 | 98.0% | 98.8% | 103,288 | 18,058 | 7,340 | 3,758 | 29,156 |
| T990 | 99.0% | 99.3% | 105,670 | 18,495 | 7,516 | 2,758 | 28,769 |
| T995 (lowest cost) | 99.5% | 99.2% | 109,445 | 19,165 | 7,543 | 1,997 | 28,706 |
| CUR | n/a | 98.9% | 103,042 | 18,127 | 11,209 | 2,141 | 31,478 |
