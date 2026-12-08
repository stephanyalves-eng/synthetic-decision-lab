# SDL Integrity: detection evaluation (demo)

_Synthetic data. Labels are injected synthetic schemes, not fraud findings; a flag is a suspicion. Results show that the methods find planted patterns, not that they would work on a real ledger._

Protocol: invoice level; train 2024 (Isolation Forest fitted without labels), validation 2025-01 to 2025-06 (threshold: as many flags as the rules raise), test 2025-07 to 2025-12. Isolation Forest threshold (anomaly score): 0.4741.

## Test (76,634 invoices, 1,162 in a scheme, prevalence 1.5%)

| Method | Flagged | TP | FP | FN | Precision | Recall | False positive rate | F1 | Exposure capture | Average precision |
|---|---|---|---|---|---|---|---|---|---|---|
| rules_any | 4,356 | 1,014 | 3,342 | 148 | 23.3% | 87.3% | 4.43% | 0.368 | 94.7% | 0.422 |
| rules_high | 428 | 249 | 179 | 913 | 58.2% | 21.4% | 0.24% | 0.313 | 20.1% | 0.422 |
| iforest | 3,720 | 625 | 3,095 | 537 | 16.8% | 53.8% | 4.10% | 0.256 | 84.6% | 0.301 |
| combined | 6,859 | 1,029 | 5,830 | 133 | 15.0% | 88.6% | 7.72% | 0.257 | 98.3% | 0.512 |
| random | 4,356 | 82 | 4,274 | 1,080 | 1.9% | 7.1% | 5.66% | 0.030 | 9.2% |  |
| top_amount | 4,356 | 155 | 4,201 | 1,007 | 3.6% | 13.3% | 5.57% | 0.056 | 28.2% | 0.039 |

## Validation (61,588 invoices, 1,078 in a scheme, prevalence 1.8%)

| Method | Flagged | TP | FP | FN | Precision | Recall | False positive rate | F1 | Exposure capture | Average precision |
|---|---|---|---|---|---|---|---|---|---|---|
| rules_any | 2,964 | 926 | 2,038 | 152 | 31.2% | 85.9% | 3.37% | 0.458 | 88.5% | 0.551 |
| rules_high | 452 | 302 | 150 | 776 | 66.8% | 28.0% | 0.25% | 0.395 | 23.2% | 0.551 |
| iforest | 2,964 | 614 | 2,350 | 464 | 20.7% | 57.0% | 3.88% | 0.304 | 82.8% | 0.325 |
| combined | 4,773 | 965 | 3,808 | 113 | 20.2% | 89.5% | 6.29% | 0.330 | 98.7% | 0.590 |
| random | 2,964 | 47 | 2,917 | 1,031 | 1.6% | 4.4% | 4.82% | 0.023 | 7.2% |  |
| top_amount | 2,964 | 121 | 2,843 | 957 | 4.1% | 11.2% | 4.70% | 0.060 | 18.3% | 0.037 |

## Train (113,907 invoices, 2,185 in a scheme, prevalence 1.9%)

| Method | Flagged | TP | FP | FN | Precision | Recall | False positive rate | F1 | Exposure capture | Average precision |
|---|---|---|---|---|---|---|---|---|---|---|
| rules_any | 6,242 | 1,962 | 4,280 | 223 | 31.4% | 89.8% | 3.83% | 0.466 | 95.9% | 0.495 |
| rules_high | 1,944 | 893 | 1,051 | 1,292 | 45.9% | 40.9% | 0.94% | 0.433 | 43.8% | 0.495 |
| iforest | 4,735 | 1,034 | 3,701 | 1,151 | 21.8% | 47.3% | 3.31% | 0.299 | 62.5% | 0.317 |
| combined | 8,911 | 1,985 | 6,926 | 200 | 22.3% | 90.8% | 6.20% | 0.358 | 98.5% | 0.544 |
| random | 6,242 | 119 | 6,123 | 2,066 | 1.9% | 5.4% | 5.48% | 0.028 | 5.6% |  |
| top_amount | 6,242 | 207 | 6,035 | 1,978 | 3.3% | 9.5% | 5.40% | 0.049 | 20.5% | 0.036 |

## Recall by anomaly class (test)

| Class | Invoices | rules_any | iforest | combined | random | top_amount |
|---|---|---|---|---|---|---|
| approval_bypass | 132 | 100.0% | 95.5% | 100.0% | 8.3% | 12.1% |
| bank_diversion | 1 | 100.0% | 100.0% | 100.0% | 0.0% | 0.0% |
| billing_without_receipt | 150 | 100.0% | 92.0% | 100.0% | 7.3% | 8.0% |
| duplicate_exact | 102 | 100.0% | 100.0% | 100.0% | 4.9% | 9.8% |
| duplicate_near | 110 | 100.0% | 100.0% | 100.0% | 7.3% | 10.0% |
| ghost_vendor | 34 | 58.8% | 100.0% | 100.0% | 5.9% | 0.0% |
| off_hours_posting | 81 | 100.0% | 60.5% | 100.0% | 12.3% | 0.0% |
| overbilling | 185 | 27.6% | 3.2% | 28.1% | 6.5% | 5.4% |
| split_purchase | 367 | 100.0% | 16.1% | 100.0% | 6.3% | 26.2% |

## Precision of each rule and of the model on validation (orders the combined queue)

| Source | Invoices flagged | Precision | Exposure yield |
|---|---|---|---|
| R01 | 107 | 100.0% | 100.0% |
| R02 | 102 | 97.1% | 99.9% |
| R03 | 848 | 34.8% | 0.2% |
| R04 | 165 | 100.0% | 0.0% |
| R05 | 89 | 100.0% | 0.0% |
| R06 | 314 | 69.1% | 50.0% |
| R07 | 273 | 27.1% | 38.8% |
| R08 | 164 | 8.5% | 9.7% |
| R09 | 16 | 100.0% | 100.0% |
| R10 | 368 | 4.6% | 4.4% |
| R11 | 363 | 20.1% | 27.4% |
| R12 | 508 | 15.9% | 15.9% |
| IF | 2,964 | 20.7% | 5.6% |
