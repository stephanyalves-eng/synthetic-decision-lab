# SDL Risk: executive summary

> Synthetic data (seed 20260101, demo scale, 2,000 suppliers, 24 month-ends from Jan 2024 to Dec 2025). Everything below describes simulated suppliers. Risk bands are model outputs, not regulatory findings; a high score means "review first", not "wrongdoing".

As of 31 December 2025. Numbers come from `reports/quality/kpi_snapshot_demo.md` and from the curated tables (`data/curated`), recomputed with pandas for this note; the totals match the Power BI report.

## What the data says

1. **Most suppliers are Low or Medium risk; about one in nine needs attention.** Bands: Low 45.9%, Medium 43.0%, High 9.8%, Critical 1.4% (model v1.2, with a 2-point hysteresis on the band). High-or-Critical is 11.2% (Jan 2024: 8.5%).
2. **Average risk is flat to slightly up.** Average score 22.1 in Jan 2024, 21.8 in Dec 2024, 23.1 in Dec 2025 (+1.3 versus 12 months earlier). In the 12 months to Dec 2025, 22% of suppliers moved to a higher band.
3. **The open critical-findings backlog is growing.** 25 in Jan 2024, 45 in Dec 2024, 59 in Dec 2025. Part of this is built into the synthetic data (about 4% of findings never close), so treat the trend as a feature of the simulation, not a forecast.
4. **Due diligence coverage slipped.** Completion rate 94.6% in Jan 2024, 91.2% in Dec 2025; overdue due diligence 9.6%; critical-tier suppliers with a current due diligence 93.0%.
5. **Exposure is concentrated.** Risk-weighted spend exposure is USD 65.4 M, 22.9% of trailing-12-month spend (USD 285.3 M). The 200 suppliers with the highest exposure (10% of suppliers) hold 54% of it. Facility services is the largest category (12.9%), then IT services (9.6%), MRO supplies (9.0%), Textiles (8.8%) and Energy (8.8%).
6. **Critical-tier suppliers are riskier.** Average score 25.8 (17.1% High or Critical) for critical-tier suppliers versus 22.5 (9.7%) for standard ones.
7. **What drives scores.** Mean contribution to the score: inherent (country and category) 5.7, due diligence 5.3, findings 4.6, audit and remediation 3.9, operations 3.5. The most frequent reason codes in December 2025 are low on-time delivery (1,124 suppliers), high-risk category (680), overdue corrective action (674) and aged findings (670).
8. **The score tracks the hidden supplier profile in the generated data** (reliable lowest, troubled highest; see `docs/assumptions.md`). That checks the plumbing, not the real-world validity of the weights.

## Recommendations (for a team using such a report)

| # | Recommendation | Why | Evidence |
|---|---|---|---|
| 1 | Work the open critical findings first, oldest first | 59 open and rising; findings carry the heaviest weight (0.30) | KPI snapshot, Executive Overview |
| 2 | Clear overdue due diligence for critical-tier suppliers before the rest | 7.0% of the 199 critical suppliers are overdue and 14 have no current due diligence | Due Diligence page, Python reference |
| 3 | Review the 200 highest-exposure suppliers each quarter | They hold 54% of risk-weighted spend | Risk Matrix page |
| 4 | Look at Facility services and IT services category controls | Largest shares of exposure; Facility services has the highest-risk tier (4) | Category chart, `dim_category_risk` |
| 5 | Chase overdue corrective actions | Fourth most common reason code; closure takes about 115 days on average | Audit & Remediation page |

## Cautions

- Weights, band cut-offs and calibration ranges are judgment calls, documented in `docs/assumptions.md` and `calibration_targets.yaml`; none was fitted to real outcomes.
- 8.5% of suppliers change band between consecutive months even with the 2-point hysteresis (12.5% without it), so a single month's band can still move; much of that is real score movement.
- Spend exposure multiplies spend by the score; it ranks, it does not estimate loss in money.
- Early 2024 rows have partial history; prefer 2025 for trends.
