# SDL Integrity: detection evaluation (dev)

_Synthetic data. Labels are injected synthetic schemes, not fraud findings; a flag is a suspicion. Results show that the methods find planted patterns, not that they would work on a real ledger._

Protocol: invoice level; train 2024 (Isolation Forest fitted without labels), validation 2025-01 to 2025-06 (threshold: as many flags as the rules raise), test 2025-07 to 2025-12. Isolation Forest threshold (anomaly score): 0.4842.

## Test (728 invoices, 20 in a scheme, prevalence 2.7%)

| Method | Flagged | TP | FP | FN | Precision | Recall | False positive rate | F1 | Exposure capture | Average precision |
|---|---|---|---|---|---|---|---|---|---|---|
| rules_any | 33 | 16 | 17 | 4 | 48.5% | 80.0% | 2.40% | 0.604 | 59.5% | 0.583 |
| rules_high | 0 | 0 | 0 | 20 | n/a | 0.0% | 0.00% | nan | 0.0% | 0.583 |
| iforest | 70 | 7 | 63 | 13 | 10.0% | 35.0% | 8.90% | 0.156 | 30.4% | 0.107 |
| combined | 83 | 16 | 67 | 4 | 19.3% | 80.0% | 9.46% | 0.311 | 59.5% | 0.443 |
| random | 33 | 0 | 33 | 20 | 0.0% | 0.0% | 4.66% | nan | 0.0% |  |
| top_amount | 33 | 5 | 28 | 15 | 15.2% | 25.0% | 3.95% | 0.189 | 0.0% | 0.135 |

## Validation (649 invoices, 29 in a scheme, prevalence 4.5%)

| Method | Flagged | TP | FP | FN | Precision | Recall | False positive rate | F1 | Exposure capture | Average precision |
|---|---|---|---|---|---|---|---|---|---|---|
| rules_any | 69 | 24 | 45 | 5 | 34.8% | 82.8% | 7.26% | 0.490 | 88.8% | 0.254 |
| rules_high | 35 | 8 | 27 | 21 | 22.9% | 27.6% | 4.35% | 0.250 | 15.8% | 0.254 |
| iforest | 69 | 18 | 51 | 11 | 26.1% | 62.1% | 8.23% | 0.367 | 70.1% | 0.353 |
| combined | 105 | 25 | 80 | 4 | 23.8% | 86.2% | 12.90% | 0.373 | 92.2% | 0.351 |
| random | 69 | 2 | 67 | 27 | 2.9% | 6.9% | 10.81% | 0.041 | 5.9% |  |
| top_amount | 69 | 5 | 64 | 24 | 7.2% | 17.2% | 10.32% | 0.102 | 40.7% | 0.110 |

## Train (1,161 invoices, 16 in a scheme, prevalence 1.4%)

| Method | Flagged | TP | FP | FN | Precision | Recall | False positive rate | F1 | Exposure capture | Average precision |
|---|---|---|---|---|---|---|---|---|---|---|
| rules_any | 55 | 15 | 40 | 1 | 27.3% | 93.8% | 3.49% | 0.423 | 99.2% | 0.629 |
| rules_high | 11 | 7 | 4 | 9 | 63.6% | 43.8% | 0.35% | 0.519 | 59.2% | 0.629 |
| iforest | 83 | 10 | 73 | 6 | 12.0% | 62.5% | 6.38% | 0.202 | 45.2% | 0.350 |
| combined | 104 | 15 | 89 | 1 | 14.4% | 93.8% | 7.77% | 0.250 | 99.2% | 0.620 |
| random | 55 | 2 | 53 | 14 | 3.6% | 12.5% | 4.63% | 0.056 | 29.8% |  |
| top_amount | 55 | 2 | 53 | 14 | 3.6% | 12.5% | 4.63% | 0.056 | 0.0% | 0.026 |

## Recall by anomaly class (test)

| Class | Invoices | rules_any | iforest | combined | random | top_amount |
|---|---|---|---|---|---|---|
| duplicate_near | 1 | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% |
| ghost_vendor | 4 | 50.0% | 25.0% | 50.0% | 0.0% | 0.0% |
| overbilling | 3 | 33.3% | 0.0% | 33.3% | 0.0% | 0.0% |
| split_purchase | 12 | 100.0% | 41.7% | 100.0% | 0.0% | 41.7% |

## Precision of each rule and of the model on validation (orders the combined queue)

| Source | Invoices flagged | Precision | Exposure yield |
|---|---|---|---|
| R01 | 2 | 100.0% | 100.0% |
| R02 | 3 | 100.0% | 100.0% |
| R06 | 1 | 100.0% | 100.0% |
| R07 | 5 | 0.0% | 0.0% |
| R08 | 33 | 18.2% | 26.3% |
| R10 | 8 | 100.0% | 100.0% |
| R11 | 6 | 66.7% | 80.7% |
| R12 | 13 | 15.4% | 15.4% |
| IF | 69 | 26.1% | 19.3% |
