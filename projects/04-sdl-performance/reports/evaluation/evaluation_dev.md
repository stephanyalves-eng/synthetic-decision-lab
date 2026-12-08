# SDL Performance evaluation (dev)

_Synthetic data. Estimates are checked against the simulated truth in `data/ground_truth`, which no model reads. Nothing here is a validated estimate of a real market or company._

## Price elasticity by segment

Estimated on FY2023 to FY2024 (steady products only), compared with the volume-weighted mean of the hidden true elasticities of the same cells. `ols` is the baseline (realized price), `iv` the candidate (list price as instrument); the forecast and the scenarios use `iv`.

| segment_id | method | elasticity | ci_low | ci_high | true_elasticity | error | truth_in_ci |
|---|---|---|---|---|---|---|---|
| 1 | ols | -0.036 | -0.589 | 0.517 | -1.004 | 0.968 | False |
| 1 | iv | -0.608 | -2.433 | 1.217 | -1.004 | 0.396 | True |
| 2 | ols | -1.078 | -2.300 | 0.144 | -1.250 | 0.172 | True |
| 2 | iv | -2.042 | -4.167 | 0.082 | -1.250 | -0.792 | True |
| 3 | ols | -0.817 | -1.878 | 0.245 | -1.503 | 0.687 | True |
| 3 | iv | -0.330 | -2.590 | 1.930 | -1.503 | 1.173 | True |
| 4 | ols | -0.339 | -1.137 | 0.460 | -1.745 | 1.406 | False |
| 4 | iv | -0.731 | -2.781 | 1.319 | -1.745 | 1.014 | True |

## Forecast of FY2025 (origins month by month, horizons 1 to 3)

WAPE (lower is better) and bias (positive = over-forecast) on actual rows of the test year. `company_forecast` is the company's own reforecast available at the origin, shown for reference.

### WAPE, net revenue, product x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.0938 | 0.2036 | 0.1274 | 0.1317 |
| 2 | 0.1140 | 0.2095 | 0.1317 | 0.1384 |
| 3 | 0.1212 | 0.2117 | 0.1300 | 0.1393 |
| all | 0.1088 | 0.2080 | 0.1296 | 0.1362 |

### WAPE, contribution, product x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.1169 | 0.2199 | 0.1530 | 0.1639 |
| 2 | 0.1384 | 0.2265 | 0.1592 | 0.1752 |
| 3 | 0.1373 | 0.2286 | 0.1572 | 0.1707 |
| all | 0.1302 | 0.2247 | 0.1563 | 0.1697 |

### WAPE, net revenue, business unit x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.0677 | 0.1728 | 0.1046 | 0.1040 |
| 2 | 0.0863 | 0.1771 | 0.1081 | 0.1114 |
| 3 | 0.0987 | 0.1792 | 0.1079 | 0.1138 |
| all | 0.0833 | 0.1762 | 0.1068 | 0.1094 |

### WAPE, contribution, business unit x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.0952 | 0.1865 | 0.1329 | 0.1404 |
| 2 | 0.1216 | 0.1902 | 0.1373 | 0.1500 |
| 3 | 0.1188 | 0.1912 | 0.1354 | 0.1477 |
| all | 0.1111 | 0.1891 | 0.1351 | 0.1458 |

### Bias, all horizons

| grain | measure | company_budget | company_forecast | driver | seasonal_naive |
|---|---|---|---|---|---|
| product_month | contribution | +0.0419 | +0.0327 | +0.0373 | +0.0591 |
| product_month | net_revenue | +0.0226 | +0.0286 | +0.0193 | +0.0485 |
| unit_month | contribution | +0.0419 | +0.0327 | +0.0373 | +0.0591 |
| unit_month | net_revenue | +0.0226 | +0.0286 | +0.0193 | +0.0485 |

## Variance attribution against the injected events

Each event's matching component (in % of the unit's monthly budget net revenue; fixed costs in % of the unit's monthly budget fixed costs) in the event months and in the unit's other months.

| event_id | kind | business_unit_id | months | component | adverse_share_event | adverse_share_other | mean_pct_event | mean_pct_other | main_driver_share_event | main_driver_share_other | separated |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | input_cost_shock | 3 | 3 | variable_cost | 1.000 | 0.394 | -0.054 | 0.001 | 1.000 | 0.212 | True |
| 2 | input_cost_shock | 2 | 3 | variable_cost | 1.000 | 0.485 | -0.097 | -0.000 | 1.000 | 0.182 | True |
| 3 | price_war | 5 | 6 | price | 1.000 | 0.667 | -0.017 | -0.004 | 0.167 | 0.200 | True |
| 4 | price_war | 4 | 6 | price | 0.667 | 0.633 | -0.004 | -0.002 | 0.167 | 0.100 | True |
| 5 | volume_loss | 5 | 11 | volume | 1.000 | 0.640 | -0.057 | -0.011 | 1.000 | 0.520 | True |
| 6 | volume_loss | 5 | 6 | volume | 1.000 | 0.700 | -0.073 | -0.016 | 1.000 | 0.600 | True |
| 7 | one_off_expense | 1 | 1 | fixed_cost | 1.000 | 0.486 | -0.323 | -0.007 | 1.000 | 0.057 | True |
| 8 | one_off_expense | 2 | 1 | fixed_cost | 1.000 | 0.629 | -0.158 | -0.005 | 0.000 | 0.171 | True |
| 9 | one_off_expense | 1 | 1 | fixed_cost | 1.000 | 0.486 | -0.321 | -0.007 | 1.000 | 0.057 | True |

Volume effect vs hidden planning bias across unit x year: Spearman -0.29 (n = 15; indicative only). A negative value means more optimistic plans show more adverse volume effects.
