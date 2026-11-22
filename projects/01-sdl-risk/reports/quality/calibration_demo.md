# SDL Risk calibration (demo)

**Status:** PASS  (18/18 enforced targets in range)

Targets are proposed plausibility ranges, not empirical benchmarks.

| Metric | Value | Target min | Target max | In range |
|---|---|---|---|---|
| dd_rating_low | 0.6415 | 0.55 | 0.7 | yes |
| dd_rating_medium | 0.2594 | 0.22 | 0.35 | yes |
| dd_rating_high | 0.0991 | 0.06 | 0.14 | yes |
| dd_conditional_share | 0.1632 | 0.1 | 0.2 | yes |
| audit_pass | 0.5018 | 0.48 | 0.62 | yes |
| audit_minor | 0.3162 | 0.22 | 0.34 | yes |
| audit_major | 0.1414 | 0.09 | 0.18 | yes |
| audit_critical | 0.0406 | 0.015 | 0.05 | yes |
| finding_critical | 0.0528 | 0.02 | 0.06 | yes |
| finding_high | 0.2180 | 0.12 | 0.24 | yes |
| finding_medium | 0.3922 | 0.33 | 0.48 | yes |
| finding_low | 0.3369 | 0.28 | 0.45 | yes |
| finding_never_closed_share | 0.0367 | 0.01 | 0.06 | yes |
| portfolio_otd_pct | 91.7869 | 90.0 | 94.0 | yes |
| suppliers_below_otd_target_share | 0.5688 | 0.45 | 0.72 | yes |
| reject_rate_mean | 0.0135 | 0.008 | 0.016 | yes |
| reject_corr_with_latent | 0.5540 | 0.45 | 0.8 | yes |
| point_anomaly_prevalence | 0.0021 | 0.0013 | 0.003 | yes |

## Reported only (outputs of the score model, not enforced)

| Metric | Value | Range | Within |
|---|---|---|---|
| band_low | 0.4901 | 0.4 to 0.6 | yes |
| band_medium | 0.4054 | 0.28 to 0.42 | yes |
| band_high | 0.0920 | 0.06 to 0.16 | yes |
| band_critical | 0.0125 | 0.005 to 0.04 | yes |
