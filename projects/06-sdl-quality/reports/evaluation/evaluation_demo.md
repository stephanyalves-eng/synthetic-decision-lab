# SDL Quality: SPC, capability and association evaluation (demo)

_Synthetic data. Special causes are injected by the generator; a signal is a reason to look, not a finding. The results show that the methods find planted patterns, not that they would work on a real line._

Phase I: subgroups up to 2024-06-30 (at most 3 rounds of exclusion). Phase II from then on; special causes start only in Phase II. Methods: `we_rules` (Western Electric 1 to 4 on the location chart, 1 on the dispersion chart), `we1_only` (a point outside the 3-sigma limits), `spec_alarm` (a subgroup mean outside the specification).

## Stream special causes: detection by method

Delay in subgroups from the cause's first subgroup to the first signal. The last row of each method is the share of Phase II subgroups with no cause that signal.

| Method | Cause class | Causes | Detected | Median delay | Signal share |
|---|---|---|---|---|---|
| we_rules | drift | 15 | 100.0% | 7.0 | 72.2% |
| we_rules | gauge_bias | 4 | 100.0% | 24.5 | 37.2% |
| we_rules | mean_shift | 30 | 96.7% | 0.0 | 89.7% |
| we_rules | recording_error | 40 | 100.0% | 0.0 | 100.0% |
| we_rules | variance_increase | 15 | 100.0% | 1.0 | 48.5% |
| we_rules | none (false alarm rate) | 80,061 | n/a | n/a | 3.4% |
| we1_only | drift | 15 | 93.3% | 12.0 | 42.9% |
| we1_only | gauge_bias | 4 | 100.0% | 58.5 | 7.3% |
| we1_only | mean_shift | 30 | 93.3% | 0.0 | 67.0% |
| we1_only | recording_error | 40 | 100.0% | 0.0 | 100.0% |
| we1_only | variance_increase | 15 | 100.0% | 1.0 | 39.8% |
| we1_only | none (false alarm rate) | 80,061 | n/a | n/a | 1.3% |
| spec_alarm | drift | 15 | 6.7% | 99.0 | 0.1% |
| spec_alarm | gauge_bias | 4 | 0.0% | n/a | 0.0% |
| spec_alarm | mean_shift | 30 | 10.0% | 6.0 | 0.5% |
| spec_alarm | recording_error | 40 | 2.5% | 0.0 | 2.5% |
| spec_alarm | variance_increase | 15 | 20.0% | 7.0 | 1.4% |
| spec_alarm | none (false alarm rate) | 80,061 | n/a | n/a | 0.0% |

## Attribute spikes (p or Laney p' chart per machine)

10 of 12 spikes detected; median delay 2.0 batches. Clustered defect events make the chart act as an event detector, so clean batches also signal (see the model card).

## Stability gate against injected causes in the capability window

| Flagged and caused | Flagged, no cause | Missed | Not flagged, no cause | Precision | Recall |
|---|---|---|---|---|---|
| 29 | 27 | 2 | 97 | 51.8% | 93.5% |

A flagged stream with no cause usually carries real common-cause instability (tool wear, thermal effects, batch offsets) that the gate is right to question.

## Capability estimates against the true in-control Cpk

| Group | Streams | Mean absolute error of Cpk | Agreement on Cpk >= 1.33 |
|---|---|---|---|
| assessed (gated) | 84 | 0.064 | 95.2% |
| provisional (Cpk not reported) | 71 | 0.134 | 84.5% |
| all with data, unchecked | 155 | 0.096 | 90.3% |

## Association models against the generator's effects

Fitted on 2024, checked on 2025. `found` = significant at 5% with the true sign; `missed` = true effect not found; `spurious` = significant where the generator has no effect. Coefficients are associations, not causal effects.

| Model | Found | Missed | Spurious | Correct null |
|---|---|---|---|---|
| attribute_logit | 3 | 4 | 1 | 16 |
| location_ols | 13 | 0 | 2 | 33 |

Location models: test RMSE 0.779 against 0.781 for the training mean (average over 12 characteristics). Attribute models: test AUC burr 0.56, surface_damage 0.54, crack 0.54, contamination 0.61. Process parameters explain little of the batch-to-batch variation; the value of the models is in the direction of the effects, not in prediction.

| Model | Outcome | Term | Coefficient | p-value | Verdict |
|---|---|---|---|---|---|
| location_ols | 1 | coolant_temp | +0.0165 | 1.8e-05 | found |
| location_ols | 1 | tool_wear | +0.0018 | 4.3e-20 | found |
| location_ols | 2 | coolant_temp | +0.0231 | 4.9e-06 | found |
| location_ols | 4 | coolant_temp | +0.0193 | 1e-06 | found |
| location_ols | 4 | tool_wear | -0.0018 | 3.9e-22 | found |
| location_ols | 4 | humidity | +0.0028 | 1.8e-05 | spurious |
| location_ols | 6 | coolant_temp | +0.0290 | 7.8e-09 | found |
| location_ols | 7 | coolant_temp | +0.0214 | 9.8e-06 | found |
| location_ols | 7 | tool_wear | -0.0019 | 3.8e-14 | found |
| location_ols | 9 | coolant_temp | +0.0200 | 0.00034 | found |
| location_ols | 10 | coolant_temp | +0.0177 | 0.0029 | found |
| location_ols | 10 | spindle_speed | +0.0110 | 0.036 | spurious |
| location_ols | 10 | tool_wear | +0.0020 | 3e-12 | found |
| location_ols | 11 | coolant_temp | +0.0227 | 0.0003 | found |
| location_ols | 12 | coolant_temp | +0.0299 | 0.039 | found |
| attribute_logit | burr | tool_wear | +0.0061 | 4.5e-06 | found |
| attribute_logit | burr | night_shift | +0.1650 | 0.058 | missed |
| attribute_logit | surface_damage | night_shift | +0.3171 | 9e-05 | found |
| attribute_logit | crack | night_shift | +0.3130 | 0.054 | missed |
| attribute_logit | crack | machine_age | +0.0239 | 0.18 | missed |
| attribute_logit | contamination | spindle_speed | -0.0705 | 0.027 | spurious |
| attribute_logit | contamination | humidity | +0.0261 | 5.8e-06 | found |
| attribute_logit | contamination | night_shift | +0.1913 | 0.082 | missed |
