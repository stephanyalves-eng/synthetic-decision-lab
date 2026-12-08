# SDL Performance evaluation (demo)

_Synthetic data. Estimates are checked against the simulated truth in `data/ground_truth`, which no model reads. Nothing here is a validated estimate of a real market or company._

## Price elasticity by segment

Estimated on FY2023 to FY2024 (steady products only), compared with the volume-weighted mean of the hidden true elasticities of the same cells. `ols` is the baseline (realized price), `iv` the candidate (list price as instrument); the forecast and the scenarios use `iv`.

| segment_id | method | elasticity | ci_low | ci_high | true_elasticity | error | truth_in_ci |
|---|---|---|---|---|---|---|---|
| 1 | ols | -0.478 | -0.729 | -0.226 | -0.991 | 0.514 | False |
| 1 | iv | -0.961 | -1.275 | -0.647 | -0.991 | 0.030 | True |
| 2 | ols | -1.146 | -1.454 | -0.837 | -1.238 | 0.092 | True |
| 2 | iv | -1.736 | -2.169 | -1.303 | -1.238 | -0.498 | False |
| 3 | ols | -0.988 | -1.304 | -0.671 | -1.486 | 0.498 | False |
| 3 | iv | -1.370 | -1.805 | -0.935 | -1.486 | 0.116 | True |
| 4 | ols | -1.406 | -1.802 | -1.011 | -1.727 | 0.321 | True |
| 4 | iv | -1.657 | -2.179 | -1.135 | -1.727 | 0.070 | True |

## Forecast of FY2025 (origins month by month, horizons 1 to 3)

WAPE (lower is better) and bias (positive = over-forecast) on actual rows of the test year. `company_forecast` is the company's own reforecast available at the origin, shown for reference.

### WAPE, net revenue, product x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.0838 | 0.1347 | 0.1026 | 0.1020 |
| 2 | 0.0891 | 0.1371 | 0.1019 | 0.1015 |
| 3 | 0.0916 | 0.1376 | 0.1005 | 0.1007 |
| all | 0.0880 | 0.1364 | 0.1017 | 0.1014 |

### WAPE, contribution, product x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.0950 | 0.1475 | 0.1171 | 0.1210 |
| 2 | 0.1070 | 0.1499 | 0.1190 | 0.1264 |
| 3 | 0.1163 | 0.1504 | 0.1198 | 0.1282 |
| all | 0.1054 | 0.1492 | 0.1186 | 0.1250 |

### WAPE, net revenue, business unit x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.0310 | 0.0516 | 0.0387 | 0.0435 |
| 2 | 0.0351 | 0.0528 | 0.0368 | 0.0432 |
| 3 | 0.0401 | 0.0523 | 0.0364 | 0.0431 |
| all | 0.0352 | 0.0522 | 0.0374 | 0.0433 |

### WAPE, contribution, business unit x month

| horizon | driver | seasonal_naive | company_budget | company_forecast |
|---|---|---|---|---|
| 1 | 0.0533 | 0.0656 | 0.0656 | 0.0753 |
| 2 | 0.0653 | 0.0671 | 0.0674 | 0.0815 |
| 3 | 0.0807 | 0.0660 | 0.0703 | 0.0847 |
| all | 0.0656 | 0.0662 | 0.0676 | 0.0802 |

### Bias, all horizons

| grain | measure | company_budget | company_forecast | driver | seasonal_naive |
|---|---|---|---|---|---|
| product_month | contribution | +0.0357 | +0.0015 | +0.0111 | -0.0043 |
| product_month | net_revenue | +0.0136 | -0.0087 | -0.0047 | -0.0111 |
| unit_month | contribution | +0.0357 | +0.0015 | +0.0111 | -0.0043 |
| unit_month | net_revenue | +0.0136 | -0.0087 | -0.0047 | -0.0111 |

## Variance attribution against the injected events

Each event's matching component (in % of the unit's monthly budget net revenue; fixed costs in % of the unit's monthly budget fixed costs) in the event months and in the unit's other months.

| event_id | kind | business_unit_id | months | component | adverse_share_event | adverse_share_other | mean_pct_event | mean_pct_other | main_driver_share_event | main_driver_share_other | separated |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | input_cost_shock | 3 | 3 | variable_cost | 1.000 | 0.394 | -0.052 | 0.001 | 1.000 | 0.333 | True |
| 2 | input_cost_shock | 2 | 3 | variable_cost | 1.000 | 0.545 | -0.072 | -0.000 | 1.000 | 0.030 | True |
| 3 | price_war | 5 | 6 | price | 1.000 | 0.600 | -0.023 | -0.002 | 0.000 | 0.167 | True |
| 4 | price_war | 4 | 6 | price | 1.000 | 0.467 | -0.007 | -0.000 | 0.500 | 0.033 | True |
| 5 | volume_loss | 5 | 11 | volume | 1.000 | 0.720 | -0.068 | -0.020 | 1.000 | 0.720 | True |
| 6 | volume_loss | 5 | 6 | volume | 1.000 | 0.767 | -0.082 | -0.025 | 1.000 | 0.767 | True |
| 7 | one_off_expense | 1 | 1 | fixed_cost | 1.000 | 0.486 | -0.323 | -0.007 | 1.000 | 0.029 | True |
| 8 | one_off_expense | 2 | 1 | fixed_cost | 1.000 | 0.629 | -0.158 | -0.005 | 1.000 | 0.029 | True |
| 9 | one_off_expense | 1 | 1 | fixed_cost | 1.000 | 0.486 | -0.321 | -0.007 | 1.000 | 0.029 | True |

Volume effect vs hidden planning bias across unit x year: Spearman -0.76 (n = 15; indicative only). A negative value means more optimistic plans show more adverse volume effects.
