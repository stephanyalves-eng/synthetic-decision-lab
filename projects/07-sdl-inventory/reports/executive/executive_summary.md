# SDL Inventory: executive summary (demo)

*Synthetic data for portfolio demonstration. The network, its SKUs and its suppliers are simulated; money is in currency units (CU). Forecast errors are analytical estimates (`data_origin = analytical_estimate`); the policy recommendation and every 2026 result are simulations (`data_origin = scenario`), not forecasts and not validated risk probabilities. Excess and slow-moving stock are exposure, not a loss.*

## Headline

A synthetic distribution network of 5,000 SKUs at four warehouses serves 98.8% of demanded units from stock in 2025 with 5.0 inventory turns (73 days of inventory). Working capital exposure (excess plus slow-moving stock) is 653,402 CU, 5.7% of inventory value, up from 2.4% in the first year. An optimized policy (safety stock for each position's fill-rate target with lead-time variance, EOQ order quantity under MOQ and pack size) lowers the simulated annual total cost by 413,100 CU against the current policy (4,347,158 CU), mostly through fewer orders, and costs 0.8 points of fill rate.

## Key figures (2025)

| KPI | Value |
|---|---|
| Service level (fill rate) | 98.8% |
| Inventory turnover | 4.97 |
| Days of inventory | 73.2 |
| Inventory value at year end (CU) | 11,367,741 |
| Working capital exposure (CU) | 653,402 |
| Exposure share | 5.7% |
| On-time rate | 68.8% |
| OTIF rate | 61.5% |
| Lost margin (CU) | 409,430 |

## Where the capital is

- A-class positions hold 77% of the inventory value.
- Tooling has the largest exposure, 136,056 CU (7.9% of its stock); Lubricants & Chemicals has the lowest service level, 97.9%.
- Exposure is the stock that the last 26 weeks of demand do not need (or that turns less than once a year). Part of it may still sell.

## Policy scenarios (simulated 2026, 30 paired replications, 95% intervals)

| Scenario | Total-cost saving (CU) | 95% interval | Fill-rate change | Average inventory change (CU) |
|---|---|---|---|---|
| I2 Optimized policy | 413,100 | 399,500 to 426,700 | -0.8 pt | -314,879 |
| I3 Reduce stock only | -16,536 | -22,755 to -10,317 | -1.4 pt | -1,784,193 |
| I4 Higher service targets | 446,096 | 432,193 to 459,999 | -0.4 pt | 380,047 |
| I5 Faster suppliers | 498,544 | 485,862 to 511,226 | -0.6 pt | -464,402 |

- Only reducing stock (I3) does not pay: inventory falls by 1,784,193 CU but lost margin rises by 408,312 CU, so the total cost changes by -16,536 CU.
- The theoretical saving of I2 (721,968 CU, holding plus ordering, no stockouts) is larger than the simulated one (413,100 CU, including lost margin). They are different quantities and are never added.
- Cost against service: with one fill-rate target for every position the simulated cost is lowest at a 99.5% target (3,832,345 CU, fill 99.5%); the curve is nearly flat because lot sizes and MOQs already protect most demand, and the lost-margin assumption favours high service.

## Forecast and safety-stock evidence

- Holdout WAPE (weeks 79 to 104): naive 40.2%, best method 30.7% (SES, alpha fitted on train). By class the planning rule gives 29.3% for smooth and 86.7% for intermittent demand: the forecast is weak where demand is sporadic.
- The optimized policy targets a 96.4% fill rate and the simulation delivers 98.5%; the current policy delivers 99.3% in the same simulation.

## Limitations

- Synthetic data and one seed; no result transfers to a real network.
- The simulated current policy serves more demand (99.3%) than the 2025 history (98.8%), so absolute savings are optimistic; compare scenarios with each other.
- No seasonality in the forecast; the normal approximation is weak for intermittent and lumpy demand.
- Excess and slow-moving values depend on the 26-week cover and turnover thresholds in `config.yaml`.
