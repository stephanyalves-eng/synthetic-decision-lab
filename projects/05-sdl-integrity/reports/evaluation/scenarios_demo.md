# SDL Integrity: investigation triage scenarios (demo)

_Synthetic data. Simulated investigation queues over the test months (2025-07 to 2025-12); results compare policies in a synthetic world and are not forecasts._

200 paired replications (common random numbers); capacity 60 investigations a week (Poisson), find probability 0.9, alerts expire after 8 weeks.

## Mean per scenario (95% interval of the mean; 5th to 95th percentile of replications)

| Scenario | Investigations | Scheme invoices found | Investigations of clean invoices | Hit rate of investigations | Exposure found (CU) | Share of test exposure found | Share of test scheme invoices found | Alerts expired unworked | Queue at the end |
|---|---|---|---|---|---|---|---|---|---|
| T1 Rules by severity | 1,620 | 656 | 891 | 40.5% | 2,087,929 | 78.2% | 56.5% | 1,765 | 971 |
| T2 Isolation Forest | 1,620 | 431 | 1,141 | 26.6% | 1,640,943 | 61.5% | 37.1% | 1,332 | 768 |
| T3 Rules and model by expected exposure | 1,620 | 322 | 1,263 | 19.9% | 2,087,888 | 78.2% | 27.7% | 3,381 | 1,858 |
| T4 Combined, capacity +50% | 2,430 | 431 | 1,952 | 17.7% | 2,226,872 | 83.4% | 37.1% | 2,837 | 1,592 |
| T5 Rules, capacity +50% | 2,430 | 760 | 1,586 | 31.3% | 2,172,731 | 81.4% | 65.4% | 1,221 | 705 |

## Difference to T1 (paired, 95% interval)

| Scenario | KPI | Difference | 95% interval |
|---|---|---|---|
| T2 | Investigations | +0 | +0 to +0 |
| T2 | Scheme invoices found | -225 | -227 to -224 |
| T2 | Investigations of clean invoices | +250 | +249 to +250 |
| T2 | Hit rate of investigations | -13.9% | -14.0% to -13.8% |
| T2 | Exposure found (CU) | -446,986 | -451,665 to -442,308 |
| T2 | Share of test exposure found | -16.7% | -16.9% to -16.6% |
| T2 | Share of test scheme invoices found | -19.4% | -19.5% to -19.3% |
| T2 | Alerts expired unworked | -433 | -433 to -432 |
| T2 | Queue at the end | -203 | -204 to -203 |
| T3 | Investigations | +0 | +0 to +0 |
| T3 | Scheme invoices found | -334 | -336 to -333 |
| T3 | Investigations of clean invoices | +372 | +371 to +372 |
| T3 | Hit rate of investigations | -20.7% | -20.7% to -20.6% |
| T3 | Exposure found (CU) | -41 | -1,004 to +922 |
| T3 | Share of test exposure found | -0.0% | -0.0% to +0.0% |
| T3 | Share of test scheme invoices found | -28.8% | -28.9% to -28.7% |
| T3 | Alerts expired unworked | +1,615 | +1,615 to +1,616 |
| T3 | Queue at the end | +888 | +887 to +888 |
| T4 | Investigations | +810 | +809 to +811 |
| T4 | Scheme invoices found | -225 | -226 to -224 |
| T4 | Investigations of clean invoices | +1,060 | +1,059 to +1,062 |
| T4 | Hit rate of investigations | -22.8% | -22.9% to -22.7% |
| T4 | Exposure found (CU) | +138,943 | +137,355 to +140,531 |
| T4 | Share of test exposure found | +5.2% | +5.1% to +5.3% |
| T4 | Share of test scheme invoices found | -19.4% | -19.5% to -19.3% |
| T4 | Alerts expired unworked | +1,072 | +1,071 to +1,073 |
| T4 | Queue at the end | +621 | +620 to +622 |
| T5 | Investigations | +810 | +809 to +811 |
| T5 | Scheme invoices found | +104 | +103 to +105 |
| T5 | Investigations of clean invoices | +694 | +693 to +696 |
| T5 | Hit rate of investigations | -9.2% | -9.3% to -9.2% |
| T5 | Exposure found (CU) | +84,802 | +83,286 to +86,317 |
| T5 | Share of test exposure found | +3.2% | +3.1% to +3.2% |
| T5 | Share of test scheme invoices found | +8.9% | +8.9% to +9.0% |
| T5 | Alerts expired unworked | -544 | -545 to -543 |
| T5 | Queue at the end | -266 | -266 to -265 |
