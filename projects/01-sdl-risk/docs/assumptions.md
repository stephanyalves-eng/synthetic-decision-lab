# SDL Risk: assumptions and risk-score design

**Status: model v1.2 is current (same weights, rules and cut-offs as v1.1, plus a 2-point band hysteresis, ADR-016, 2026-11-22). Model v1.1 (band cut-offs 20 / 40 / 60, issued by the owner) is archived in `model_history/risk_model_v1.1.yaml`. Model v1.0 (cut-offs 25 / 50 / 75) was approved as drafted earlier the same day and is archived in `model_history/risk_model_v1.0.yaml`.** The decisions cover the design, not an external validation: a weight sensitivity analysis is still required (backlog RISK-15) and any change needs a new model version. Score statistics quoted in the sections below were measured under v1.0 cut-offs unless they say otherwise; scores themselves are identical under both versions, only bands differ. All values are modelling choices for a synthetic portfolio. They are not empirical estimates and not regulatory standards, and a score is never a regulatory finding.

Model file: [risk_model.yaml](../risk_model.yaml). Implementation: [risk_scoring.py](../src/analytics/risk_scoring.py). Tests: `tests/unit/test_risk_scoring.py`.

## Design principles

1. **Explainable by construction.** Score = sum of five weighted dimension contributions. The contributions are returned with every score and add up exactly to it.
2. **Reproducible.** A pure function of (signals as of a date, model file). The model carries a version that is stored with each score.
3. **Risk is not exposure.** The score measures likelihood-side risk signals. Spend and supplier criticality are kept out of it and combined afterward (see Derived metrics), so a small supplier is not scored "safer" and a big one "riskier" for the wrong reason.
4. **Unknown is not safe.** Missing data gets a neutral penalty and a reason code instead of a free pass.
5. **No single severe item may be averaged away** (override rule RC-OVR-1).

## Dimensions and proposed weights

| Dimension | Weight | Sub-score (0 to 100) | Why this weight |
|---|---|---|---|
| Findings | 0.30 | Open findings by severity points (critical 40, high 20, medium 8, low 3), uplifted up to +50% by age (full at 180 days), plus findings closed in the last 12 months at 25%. Capped at 100. | Direct evidence of non-compliance, so the heaviest weight. |
| Due diligence | 0.20 | max(status points, rating points). Status: approved 0, conditional 40, expired 60 (+ up to 40 by days overdue, full at 90), never assessed 100. Rating: low 0, medium 40, high 80. | A supplier with no current assessment is a blind spot. |
| Audit & remediation | 0.20 | 0.6 x last audit outcome (pass 0, minor 30, major 70, critical 100; none in 24 months 40) + 0.4 x overdue corrective actions (25 each, cap 100). | Outcomes plus whether problems are being fixed. |
| Operations | 0.15 | 0.6 x on-time delivery (0 at or above 95%, 100 at or below 70%) + 0.4 x reject rate (100 at or above 5%). Unknown metric = 50. | Weak operational control often accompanies compliance weakness, but it is indirect. |
| Inherent | 0.15 | 0.6 x country tier + 0.4 x category tier, tiers 1 to 4 mapped to 0, 33, 67, 100. | Context risk that exists before any finding. Tier tables will be synthetic. |

Final score = sum(weight x sub-score), then the override.

**Override RC-OVR-1:** if any critical finding has been open more than 90 days, the final score is at least 50 (High). The uplift is reported separately from the dimension contributions.

**Bands (lower bounds), v1.1 and v1.2:** Low 0, Medium 20, High 40, Critical 60 (v1.0 used 25 / 50 / 75). The override floor was not changed: it stays at 50, which is now the middle of the High band, not its lower bound.

## Reason codes

`FND-CRIT-OPEN`, `FND-HIGH-OPEN`, `FND-AGED`, `DD-NEVER`, `DD-EXPIRED`, `DD-CONDITIONAL`, `DD-RATING-HIGH`, `AUD-NONE`, `AUD-MAJOR`, `AUD-CRITICAL`, `CA-OVERDUE`, `OPS-OTD-LOW`, `OPS-QUALITY`, `OPS-NO-DATA`, `INH-COUNTRY-HIGH`, `INH-CATEGORY-HIGH`, `RC-OVR-1`. Each carries its dimension and a short detail. Power BI will show the contributions as a waterfall and the codes as text.

## Derived metrics (kept separate from the score)

- **Risk-Weighted Spend Exposure** = trailing-12-month spend x score / 100, per supplier. Portfolio total = sum of suppliers (reconciliation test required).
- **Critical Supplier Coverage** uses a supplier criticality attribute (not part of the score): share of critical suppliers with a current due diligence.
- **Supplier Risk Migration**: band at a month-end versus the band 12 months earlier, shown as a transition matrix. The scalar KPI is the share of suppliers that moved to a higher band (the registry in `src/analytics/kpis.py`; full definitions in [kpi_catalog.md](kpi_catalog.md)).
- **High-Risk Supplier Percentage**: share of suppliers in High or Critical.

## Verified so far

Hand-calculated fixtures reproduce exactly (mixed-exposure supplier 65.51, clean supplier 1.2, unknown-data supplier 32.3, override case 15.33 raised to 50). Also tested: determinism, monotonicity (adding risk never lowers the score), 0 to 100 bounds, band boundaries, contributions sum to score, and model-file validation. These test the implementation against the design, not the design against reality.

## Known limitations and decisions for the owner

1. **Weights are judgment, not data.** The synthetic generator will make the score's inputs causal (findings drive remediation backlog, and so on), which makes the weights self-consistent but not externally validated. A sensitivity analysis (weights +/- 25%) belongs in Phase 2 to show how many suppliers change band.
2. **Additive scores compress.** With these weights a supplier needs several bad dimensions to reach Critical (75). Check the band distribution once data exists; the override and band cut-offs may need tuning. Expected prevalence targets are not set yet.
3. **Severity points are not on a probability scale.** They rank, they do not estimate loss.
4. **Country and category tier tables** are placeholders to be generated and documented as synthetic.
5. **Age uplift, lookbacks and the 90-day override** are conventions, easy to change in the YAML.
6. Scoring is currently per supplier in Python. A vectorized version and a DAX/SQL parity check are backlog items.

## Curated risk_assessment: conventions and first calibration look (2026-11-22)

Transform: `src/transformations/risk_assessment.py`. One row per supplier and month-end, scored with model v1.0 using only information dated on or before that date. Verified by a truncation test: removing every later event (and reopening items closed later) and rescoring gives identical rows and reasons for three dates.

Conventions: open finding = identified by D and not closed by D; closed-recent = closed in the 12 months to D; due diligence uses the latest assessment completed by D (current while expiry >= D, else expired, none = never assessed); audits looked back 24 months; overdue corrective action = opened by D, due before D, not closed by D; operations use the 12 monthly rows ending in D's month. Scores are rounded to 4 decimals; bands use the unrounded score.

Findings from the demo data (seed 20260101, 48,000 rows). Treat as diagnostics, not validation:

1. **Cold-start drift (found, then addressed; see "Burn-in" below).** On the first build the window began with no history, so mean score rose from 24.3 (Jan 2024) to 32.3 (Dec 2025) and the High-or-Critical share from 1.2% to 17.8%. The figures in items 2 to 6 below were taken on that first build and have since moved slightly; the post-fix figures are in the Burn-in section.
2. **Bands on mature rows** (history_months = 12, 26,000 rows): low 41.6%, medium 43.8%, high 12.6%, critical 2.0%.
3. **Score tracks the hidden profile** (mature rows): reliable 11.7, average 22.3, weak 35.7, deteriorating 33.4, troubled 55.8. Deteriorating suppliers average 25.7 at Dec 2024 and 41.0 at Dec 2025.
4. **Migration Dec 2024 to Dec 2025:** 40% of suppliers changed band, 26% moved up. Month-on-month 9.7% change band, which is volatile for a monitoring tool; hysteresis or a minimum-time-in-band rule may be worth considering.
5. **Dimension mix** (mean contribution, mature): due diligence 9.0, findings 5.8, inherent 5.7, audit and remediation 5.2, operations 5.0. Due diligence dominates because the generator rates a third of assessments high; the override fired on 0.9% of mature rows.
6. **OPS-OTD-LOW applies to 70% of suppliers** because portfolio on-time delivery is 87.5% against a 95% target. This is a generator calibration issue, not a model finding.

None of these changed model v1.0. Items 1, 5 and 6 point at generator calibration, not at the weights.

## Burn-in (2026-11-22)

`generation.burn_in_months` (project `config.yaml`, default 12, 0 = off) generates audits, findings and corrective actions for that many months before the 2024-01 window, at the same density as the window (7,500 audits and 12,000 findings in total at demo scale: the 5,000 and 8,000 targets in-window plus 2,500 and 4,000 burn-in). Purchase orders and monthly performance stay in-window (48,000 rows), so `history_months` still ramps from 1 to 12 in 2024. Due diligence already carried history. Burn-in uses its own seed streams, so window data keep their targets exactly.

Two causes of drift were found, not one:

- **Start-up artifact.** Burn-in fixes this. January 2024 High-or-Critical share went from 1.2% to 7.8%.
- **A generator flaw.** About 15% of findings were generated as never closing, so open backlogs grew without limit and scores rose even for suppliers that did not change. Burn-in alone left the non-deteriorating suppliers drifting from 29.3 to 33.6. The never-close share is now 1% + 8% x propensity^1.3 (about 4% overall, constants `NEVER_CLOSE_BASE` / `NEVER_CLOSE_SLOPE` in `generator.py`). This is a calibration decision, not an empirical one; revisit under RISK-21.

Result at demo scale (seed 20260101), mean score by month-end (measured before the realism retune described in the next section, which lowered all levels further and removed almost all remaining drift):

| | Jan 2024 | Dec 2025 | Change |
|---|---|---|---|
| All suppliers, first build (no burn-in, 15% never-close) | 24.3 | 32.3 | +8.0 |
| All suppliers, now | 27.8 | 30.3 | +2.5 |
| Non-deteriorating suppliers, now | 28.1 | 29.6 | +1.5 |

High-or-Critical share: 7.8% in Jan 2024 to 13.8% in Dec 2025 (was 1.2% to 17.8%). The residual +2.5 is mostly the 8% of suppliers that deteriorate by design. The remaining +1.5 for stable suppliers is a smaller echo of the same effect: a 12-month burn-in is shorter than the longest closure times, so backlog is still settling in early 2024. A longer burn-in or warm-start state could remove it; not judged worth the extra data.

Mature rows (history_months = 12) after the fix: low 43.9%, medium 43.9%, high 11.1%, critical 1.2%. Mean score by hidden profile: reliable 11.3, average 21.4, weak 34.1, deteriorating 32.3, troubled 53.8. Dec 2024 to Dec 2025: 38.3% of suppliers changed band, 22.3% moved up. A regression test (`test_burn_in_removes_most_of_the_start_up_drift_in_scores`) checks that burn-in raises the first-month level by more than 2 points and at least halves the drift for stable suppliers at 500-supplier scale.

Also fixed: a supplier that was never assessed could be recorded as onboarded after its own purchase orders. Onboarding now precedes the earlier of its first assessment and the burn-in start; a test checks every supplier's first PO, audit and finding.

## Realism calibration (2026-11-22)

`calibration_targets.yaml` holds plausibility ranges for the generator. **The ranges are my proposal for owner review, set from general procurement practice, not empirical benchmarks.** `src/generation/calibration.py` computes the metrics; the build writes `reports/quality/calibration_<env>.md`; `tests/integration/test_risk_calibration.py` enforces 18 of them at demo scale for three seeds (20260101, 1, 2). A separate check over seeds 1 to 6 found all 18 in range on every seed.

| Metric (demo scale) | Before | After | Enforced range |
|---|---|---|---|
| Due diligence rating low / medium / high | 34% / 33% / 32% | 64% / 26% / 10% | 55-70 / 22-35 / 6-14% |
| Due diligence conditional outcome | 35% | 16% | 10-20% |
| Audit pass / minor / major / critical | 41 / 25 / 27 / 7% | 50 / 32 / 14 / 4% | 48-62 / 22-34 / 9-18 / 1.5-5% |
| Finding severity critical / high | 11% / 30% | 5% / 22% | 2-6 / 12-24% |
| Portfolio on-time delivery | 87.5% | 91.8% | 90-94% |
| Suppliers under the 95% OTD target | 71% | 57% | 45-72% |
| Reject rate mean | 1.70% | 1.35% | 0.8-1.6% |
| Reject rate vs hidden propensity (supplier correlation) | 0.93 | 0.55 | 0.45-0.80 |
| Targets in range | 9 of 18 (plus 4 band metrics) | 18 of 18 | |

Changes in `generator.py`: due diligence rating weights; audit outcome probabilities; severity mix of audit-sourced findings; lateness probability; reject rate now has a persistent supplier-specific level plus month-to-month noise. Window counts are unchanged.

**Score diagnostics after the retune** (demo, seed 20260101): mean score 22.1 (Jan 2024) to 23.1 (Dec 2025), +1.0 overall and +0.5 for non-deteriorating suppliers, so the drift is gone. Mean score by hidden profile (mature rows): reliable 9.8, average 17.4, weak 25.6, deteriorating 23.7, troubled 38.0. Dimension mix (mean contribution): inherent 5.7, due diligence 5.2, findings 4.3, audit and remediation 3.8, operations 3.4.

### Band cut-offs: decided, model v1.1 issued

Band shares are outputs of the model, so they are reported (`informational_targets`) but not enforced, and the generator was not tuned to them. Under the v1.0 cut-offs, realistic inputs rarely produced High or Critical (mature rows, 26,000 supplier-months). The owner chose **20 / 40 / 60** (model v1.1). Alternatives considered:

| Cut-offs (medium / high / critical) | Low | Medium | High | Critical | "Troubled" suppliers in High+Critical |
|---|---|---|---|---|---|
| **25 / 50 / 75 (approved v1.0)** | 62.5% | 33.3% | 4.1% | 0.1% | 21% |
| 25 / 45 / 65 | 62.5% | 30.9% | 6.0% | 0.6% | 29% |
| 20 / 40 / 60 | 49.0% | 40.5% | 9.2% | 1.2% | 40% |
| 20 / 40 / 55 | 49.0% | 40.5% | 8.3% | 2.2% | 40% |
| 20 / 35 / 50 | 49.0% | 34.0% | 12.8% | 4.2% | 55% |

Score percentiles: median 20.4, 90th 40.5, 99th 61.5, 99.9th 76.6. Under v1.0 only 21% of the "troubled" profile reached High; this was the score compression flagged when the model was drafted.

**Measured under v1.1** (rebuilt demo data, seed 20260101, mature rows): low 49.0%, medium 40.5%, high 9.2%, critical 1.2%, all four inside their reported ranges, and about 40% of the troubled profile in High or Critical. Cost: more band churn. Dec 2024 to Dec 2025, 44.3% of suppliers changed band (33.3% under v1.0) and 23.9% moved up; month to month, 12.2% change band (9.5% under v1.0). More suppliers now sit near a cut-off, so hysteresis or a minimum time in band (RISK-22) matters more. A regression test (`test_model_v1_1_band_shares_fall_inside_the_reported_ranges`) pins the band shares at 500-supplier scale, and another checks that v1.1 differs from the archived v1.0 only in version and bands.

## Exploratory preview on generated demo data (2026-11-22)

A throwaway script (not committed, not a finished transform) scored all 2,000 suppliers at 2025-12-31 with model v1.0 and the demo dataset (seed 20260101). Treat this as a first look, not calibration:

- Bands: low 39.0%, medium 43.3%, high 15.1%, critical 2.6%. Mean score 32.3, median 29.6, 90th percentile 59.1. The override fired for 25 suppliers.
- Score tracks the hidden profile as designed: mean score reliable 11.6, average 22.6, weak 36.8, deteriorating 41.0, troubled 59.0; correlation with latent propensity 0.70. This confirms the generator and the score agree, which is partly circular because the generator was built to make them agree.
- No prevalence targets exist yet, so nothing was tuned. Model v1.0 is unchanged.

Generator observations the owner may want to adjust (all configurable in `generator.py`, none set by evidence):

1. Due diligence ratings are about one-third each low, medium and high. A third rated high is likely too pessimistic.
2. 27% of audits end major and 7% critical; 10.9% of findings are critical. Also high for a typical supplier base.
3. Reject rate is strongly coupled to the hidden propensity (supplier-level correlation 0.93); real data would be noisier.
4. Portfolio on-time delivery is 87.5%.

## Approval record

On 2026-11-22 the owner approved the dimensions, weights (0.30 / 0.20 / 0.20 / 0.15 / 0.15), the 90-day override and the band cut-offs (25 / 50 / 75) as drafted, including Operations inside the score (model v1.0). Later the same day, after calibration data showed the Critical band was almost never reached, the owner issued model v1.1 with cut-offs 20 / 40 / 60. Weights, sub-score rules and the override were left unchanged.

## Band hysteresis, model v1.2 (2026-11-22)

The reported band keeps the previous month's band until the score is more than `band_hysteresis_points` (2) past a cut-off; the first month and a margin of 0 give the plain cut-off band, which is also stored as `band_raw`. Under the plain rule 12.5% of suppliers changed band from one month to the next on the demo data; with the margin 8.5% do. Dec 2025 reported bands: low 45.9%, medium 43.0%, high 9.8%, critical 1.4% (plain: 47.3 / 41.5 / 9.6 / 1.7). Much of the remaining churn comes from real score jumps (90th percentile of the monthly score change is 8 points). Alternatives and numbers: ADR-016.
