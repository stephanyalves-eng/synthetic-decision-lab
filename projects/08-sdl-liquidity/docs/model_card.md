# SDL Liquidity: model card

Synthetic data. The forecast is an analytical estimate and the stress tests are simulations; none is a validated risk probability or a real-world result. Figures below are the demo build (seed 20260108) from `reports/evaluation/evaluation_demo.md`.

## Thirteen-week cash forecast

**Purpose.** Project weekly receipts, disbursements and closing cash for the 13 weeks after a Monday, and the lowest closing cash against the policy minimum (the funding gap).

**Data and leakage control.** The model reads the raw ledger tables (invoices, payments, payroll, expenses, capex, debt) and the weekly curated cash. At an origin it uses only invoices issued and payments made before it. `assert_no_label_leakage` checks that no ground-truth column reaches the features, and `tests/integration/test_liq_models.py` rewrites everything that happens after an origin and checks that the origin's forecast does not change.

**Method.** Open receivables: segment empirical residual-delay distribution, conditional on not yet paid, shifted by the customer's recent mean delay (shrunk toward its segment); invoices past any observed delay count as never paid. Future invoices: trailing 13-week run-rate times last year's seasonal factor, collected through the amount-weighted invoice-to-payment lag. Payables: the same. Payroll, operating expenses, debt service and revolver interest are known; capex is the 26-week average.

**Baselines.** `naive_average` (13-week mean) and `seasonal_naive` (same week last year).

**Protocol.** Rolling origin: 40 origins (weeks 53 to 92), 13 horizons each, 520 forecast weeks per method. Forecast error = sum of absolute net-flow errors over the sum of actual receipts and disbursements.

| Method | Forecast error | Receipts WAPE | Closing-cash MAE (CU) | Closing-cash bias (CU) |
|---|---|---|---|---|
| Ledger model | 4.5% | 6.1% | 817,073 | -227,503 |
| Naive average | 13.3% | 9.5% | 1,595,355 | -176,159 |
| Seasonal naive | 10.4% | 10.5% | 2,012,670 | -370,317 |

By horizon the ledger model's error is 3.7% (weeks 1 to 4), 4.3% (5 to 8) and 5.3% (9 to 13). The estimated customer delay correlates 0.90 with the planted truth (mean absolute error 2.1 days; 4.4 for the customers whose behaviour worsened), measured only in evaluation.

**Known weaknesses.** Lumpy capex is the largest residual (the 26-week average over-forecasts the weeks without a payment). Closing cash is biased low at long horizons (-0.6M at weeks 9 to 13). The forward forecast rises from about 7M to 14M because the first quarter is a seasonal inflow period; this is the model's reading of the pattern and should be checked before relying on it.

## Monte Carlo stress tests

**Purpose.** Show how far the minimum cash of the next 13 weeks falls under adverse conditions and which levers help, with the assumptions listed in `assumptions.md`.

**Method.** The ledger model drawn at random: each open invoice gets a payment week from its conditional delay distribution, plus a common collection-speed shock, a few customers turning slow, invoicing and expense noise, and capex surprises. Scenarios are overrides of the baseline parameters; every run uses the same random numbers (common random numbers), so differences are paired. 400 replications.

**Results (minimum cash policy 3,367,930 CU).**

| Run | Mean minimum cash (CU) | Mean funding gap (CU) | Breach frequency |
|---|---|---|---|
| S0 Baseline | 6,878,355 | 161 | 0.2% |
| S1 Delayed collections (+10 days) | 1,910,352 | 1,474,925 | 95.2% |
| S2 Top 10 customers +30 days | 1,785,436 | 1,611,575 | 92.5% |
| S3 Revenue shock (-15%) | 6,878,355 | 161 | 0.2% |
| S4 Suppliers paid 15 days earlier | 1,963,256 | 1,459,890 | 89.8% |
| S5 Severe combined | -5,913,992 | 9,281,922 | 100% |
| S5 + all three levers | -785,289 | 4,153,219 | 100% |

Payment timing, not volume, drives the 13-week result: the revenue shock leaves the minimum unchanged (the minimum falls in week 1, before lower invoicing reaches cash) and lowers ending cash by 2.5M. In S5, stretching payables helps most single lever (+2.8M), then collecting faster (+1.8M) and deferring capex (+0.5M). Even with all three levers S5 still ends below the policy minimum.

**Validation.** With the noise switched off the mean of the draws equals the analytic forecast within 3% of its movement (`test_liq_models.py`); same seed gives identical output; a scenario's tags and percentile order are checked.

## Limitations

- One seed, one synthetic world; the delay distributions are assumptions, not observed behaviour.
- The funding gap is the shortfall against the policy minimum; it is not capped by the undrawn revolver (about 18M), which would cover every single-driver scenario but not S5. The stress tests do not model the company's reaction beyond the named levers.
- Minimum cash is over weekly closings; intra-week dips are not captured.
- Liquidity-at-Risk and breach frequencies are simulated quantiles and frequencies under stated assumptions; they are not validated risk probabilities or regulatory measures.
