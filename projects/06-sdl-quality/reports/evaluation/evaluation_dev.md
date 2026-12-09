# SDL Quality: SPC, capability and association evaluation (dev)

_Synthetic data. Special causes are injected by the generator; a signal is a reason to look, not a finding. The results show that the methods find planted patterns, not that they would work on a real line._

Phase I: subgroups up to 2024-06-30 (at most 3 rounds of exclusion). Phase II from then on; special causes start only in Phase II. Methods: `we_rules` (Western Electric 1 to 4 on the location chart, 1 on the dispersion chart), `we1_only` (a point outside the 3-sigma limits), `spec_alarm` (a subgroup mean outside the specification).

## Stream special causes: detection by method

Delay in subgroups from the cause's first subgroup to the first signal. The last row of each method is the share of Phase II subgroups with no cause that signal.

| Method | Cause class | Causes | Detected | Median delay | Signal share |
|---|---|---|---|---|---|
| we_rules | drift | 2 | 100.0% | 4.5 | 84.8% |
| we_rules | gauge_bias | 2 | 100.0% | 7.0 | 41.2% |
| we_rules | mean_shift | 2 | 100.0% | 0.0 | 100.0% |
| we_rules | recording_error | 2 | 50.0% | 0.0 | 50.0% |
| we_rules | variance_increase | 2 | 100.0% | 1.0 | 68.2% |
| we_rules | none (false alarm rate) | 438 | n/a | n/a | 5.9% |
| we1_only | drift | 2 | 100.0% | 4.5 | 68.6% |
| we1_only | gauge_bias | 2 | 100.0% | 7.0 | 10.3% |
| we1_only | mean_shift | 2 | 100.0% | 0.0 | 74.3% |
| we1_only | recording_error | 2 | 50.0% | 0.0 | 50.0% |
| we1_only | variance_increase | 2 | 100.0% | 1.0 | 61.2% |
| we1_only | none (false alarm rate) | 438 | n/a | n/a | 2.3% |
| spec_alarm | drift | 2 | 0.0% | n/a | 0.0% |
| spec_alarm | gauge_bias | 2 | 50.0% | 39.0 | 1.5% |
| spec_alarm | mean_shift | 2 | 50.0% | 1.0 | 1.4% |
| spec_alarm | recording_error | 2 | 0.0% | n/a | 0.0% |
| spec_alarm | variance_increase | 2 | 0.0% | n/a | 0.0% |
| spec_alarm | none (false alarm rate) | 438 | n/a | n/a | 0.0% |

## Attribute spikes (p or Laney p' chart per machine)

1 of 2 spikes detected; median delay 0.0 batches. Clustered defect events make the chart act as an event detector, so clean batches also signal (see the model card).

## Stability gate against injected causes in the capability window

| Flagged and caused | Flagged, no cause | Missed | Not flagged, no cause | Precision | Recall |
|---|---|---|---|---|---|
| 5 | 0 | 0 | 1 | 100.0% | 100.0% |

A flagged stream with no cause usually carries real common-cause instability (tool wear, thermal effects, batch offsets) that the gate is right to question.

## Capability estimates against the true in-control Cpk

| Group | Streams | Mean absolute error of Cpk | Agreement on Cpk >= 1.33 |
|---|---|---|---|
| assessed (gated) | 1 | 0.227 | 100.0% |
| provisional (Cpk not reported) | 5 | 0.485 | 80.0% |
| all with data, unchecked | 6 | 0.442 | 83.3% |

## Association models against the generator's effects

Fitted on 2024, checked on 2025. `found` = significant at 5% with the true sign; `missed` = true effect not found; `spurious` = significant where the generator has no effect. Coefficients are associations, not causal effects.

| Model | Found | Missed | Spurious | Correct null |
|---|---|---|---|---|
| attribute_logit | 0 | 7 | 0 | 17 |
| location_ols | 1 | 12 | 4 | 31 |

Location models: test RMSE 1.098 against 1.084 for the training mean (average over 12 characteristics). Attribute models: test AUC burr 0.70, surface_damage 0.46, crack 0.66, contamination 0.70. Process parameters explain little of the batch-to-batch variation; the value of the models is in the direction of the effects, not in prediction.

| Model | Outcome | Term | Coefficient | p-value | Verdict |
|---|---|---|---|---|---|
| location_ols | 1 | coolant_temp | +0.0428 | 0.22 | missed |
| location_ols | 1 | tool_wear | -0.0025 | 0.16 | missed |
| location_ols | 2 | coolant_temp | +0.0525 | 0.45 | missed |
| location_ols | 4 | coolant_temp | -0.1426 | 0.018 | missed |
| location_ols | 4 | spindle_speed | -0.1294 | 0.024 | spurious |
| location_ols | 4 | tool_wear | -0.0006 | 0.83 | missed |
| location_ols | 4 | humidity | +0.0307 | 0.022 | spurious |
| location_ols | 5 | tool_wear | -0.0104 | 0.0088 | spurious |
| location_ols | 6 | coolant_temp | +0.0246 | 0.61 | missed |
| location_ols | 7 | coolant_temp | +0.0239 | 0.66 | missed |
| location_ols | 7 | tool_wear | -0.0035 | 0.12 | missed |
| location_ols | 9 | coolant_temp | -0.0828 | 0.22 | missed |
| location_ols | 9 | humidity | +0.0206 | 0.021 | spurious |
| location_ols | 10 | coolant_temp | +0.1088 | 0.0084 | found |
| location_ols | 10 | tool_wear | +0.0013 | 0.5 | missed |
| location_ols | 11 | coolant_temp | -0.0180 | 0.73 | missed |
| location_ols | 12 | coolant_temp | -0.0152 | 0.89 | missed |
| attribute_logit | burr | tool_wear | +0.0125 | 0.34 | missed |
| attribute_logit | burr | night_shift | -0.3255 | 0.72 | missed |
| attribute_logit | surface_damage | night_shift | -0.1545 | 0.85 | missed |
| attribute_logit | crack | night_shift | +0.8879 | 0.6 | missed |
| attribute_logit | crack | machine_age | -0.3095 | 0.13 | missed |
| attribute_logit | contamination | humidity | +0.0804 | 0.17 | missed |
| attribute_logit | contamination | night_shift | +0.1879 | 0.84 | missed |
