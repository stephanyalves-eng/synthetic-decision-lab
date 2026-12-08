# SDL Integrity: investigation triage scenarios (dev)

_Synthetic data. Simulated investigation queues over the test months (2025-07 to 2025-12); results compare policies in a synthetic world and are not forecasts._

200 paired replications (common random numbers); capacity 60 investigations a week (Poisson), find probability 0.9, alerts expire after 8 weeks.

## Mean per scenario (95% interval of the mean; 5th to 95th percentile of replications)

| Scenario | Investigations | Scheme invoices found | Investigations of clean invoices | Hit rate of investigations | Exposure found (CU) | Share of test exposure found | Share of test scheme invoices found | Alerts expired unworked | Queue at the end |
|---|---|---|---|---|---|---|---|---|---|
| T1 Rules by severity | 33 | 15 | 17 | 44.1% | 17,760 | 55.5% | 72.7% | 0 | 0 |
| T2 Isolation Forest | 70 | 6 | 63 | 9.1% | 9,140 | 28.6% | 31.8% | 0 | 0 |
| T3 Rules and model by expected exposure | 83 | 15 | 67 | 17.5% | 17,760 | 55.5% | 72.7% | 0 | 0 |
| T4 Combined, capacity +50% | 83 | 15 | 67 | 17.5% | 17,760 | 55.5% | 72.7% | 0 | 0 |
| T5 Rules, capacity +50% | 33 | 15 | 17 | 44.1% | 17,760 | 55.5% | 72.7% | 0 | 0 |

## Difference to T1 (paired, 95% interval)

| Scenario | KPI | Difference | 95% interval |
|---|---|---|---|
| T2 | Investigations | +37 | +37 to +37 |
| T2 | Scheme invoices found | -8 | -8 to -8 |
| T2 | Investigations of clean invoices | +46 | +46 to +46 |
| T2 | Hit rate of investigations | -35.0% | -35.4% to -34.6% |
| T2 | Exposure found (CU) | -8,620 | -8,959 to -8,281 |
| T2 | Share of test exposure found | -26.9% | -28.0% to -25.9% |
| T2 | Share of test scheme invoices found | -40.9% | -41.5% to -40.3% |
| T2 | Alerts expired unworked | +0 | +0 to +0 |
| T2 | Queue at the end | +0 | +0 to +0 |
| T3 | Investigations | +50 | +50 to +50 |
| T3 | Scheme invoices found | +0 | +0 to +0 |
| T3 | Investigations of clean invoices | +50 | +50 to +50 |
| T3 | Hit rate of investigations | -26.5% | -26.8% to -26.2% |
| T3 | Exposure found (CU) | +0 | +0 to +0 |
| T3 | Share of test exposure found | +0.0% | +0.0% to +0.0% |
| T3 | Share of test scheme invoices found | +0.0% | +0.0% to +0.0% |
| T3 | Alerts expired unworked | +0 | +0 to +0 |
| T3 | Queue at the end | +0 | +0 to +0 |
| T4 | Investigations | +50 | +50 to +50 |
| T4 | Scheme invoices found | +0 | +0 to +0 |
| T4 | Investigations of clean invoices | +50 | +50 to +50 |
| T4 | Hit rate of investigations | -26.5% | -26.8% to -26.2% |
| T4 | Exposure found (CU) | +0 | +0 to +0 |
| T4 | Share of test exposure found | +0.0% | +0.0% to +0.0% |
| T4 | Share of test scheme invoices found | +0.0% | +0.0% to +0.0% |
| T4 | Alerts expired unworked | +0 | +0 to +0 |
| T4 | Queue at the end | +0 | +0 to +0 |
| T5 | Investigations | +0 | +0 to +0 |
| T5 | Scheme invoices found | +0 | +0 to +0 |
| T5 | Investigations of clean invoices | +0 | +0 to +0 |
| T5 | Hit rate of investigations | +0.0% | +0.0% to +0.0% |
| T5 | Exposure found (CU) | +0 | +0 to +0 |
| T5 | Share of test exposure found | +0.0% | +0.0% to +0.0% |
| T5 | Share of test scheme invoices found | +0.0% | +0.0% to +0.0% |
| T5 | Alerts expired unworked | +0 | +0 to +0 |
| T5 | Queue at the end | +0 | +0 to +0 |
