# SDL Risk calibration (dev)

**Status:** OUT OF RANGE  (13/18 enforced targets in range)

Targets are proposed plausibility ranges, not empirical benchmarks.

| Metric | Value | Target min | Target max | In range |
|---|---|---|---|---|
| dd_rating_low | 0.6174 | 0.55 | 0.7 | yes |
| dd_rating_medium | 0.2550 | 0.22 | 0.35 | yes |
| dd_rating_high | 0.1275 | 0.06 | 0.14 | yes |
| dd_conditional_share | 0.2013 | 0.1 | 0.2 | NO |
| audit_pass | 0.5200 | 0.48 | 0.62 | yes |
| audit_minor | 0.3200 | 0.22 | 0.34 | yes |
| audit_major | 0.1600 | 0.09 | 0.18 | yes |
| audit_critical | 0.0000 | 0.015 | 0.05 | NO |
| finding_critical | 0.0250 | 0.02 | 0.06 | yes |
| finding_high | 0.2750 | 0.12 | 0.24 | NO |
| finding_medium | 0.4167 | 0.33 | 0.48 | yes |
| finding_low | 0.2833 | 0.28 | 0.45 | yes |
| finding_never_closed_share | 0.0750 | 0.01 | 0.06 | NO |
| portfolio_otd_pct | 93.2292 | 90.0 | 94.0 | yes |
| suppliers_below_otd_target_share | 0.4211 | 0.45 | 0.72 | NO |
| reject_rate_mean | 0.0095 | 0.008 | 0.016 | yes |
| reject_corr_with_latent | 0.5680 | 0.45 | 0.8 | yes |
| point_anomaly_prevalence | 0.0021 | 0.0013 | 0.003 | yes |

## Reported only (outputs of the score model, not enforced)

| Metric | Value | Range | Within |
|---|---|---|---|
| band_low | 0.5154 | 0.4 to 0.6 | yes |
| band_medium | 0.3615 | 0.28 to 0.42 | yes |
| band_high | 0.1192 | 0.06 to 0.16 | yes |
| band_critical | 0.0038 | 0.005 to 0.04 | no |
