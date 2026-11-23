# SDL Risk: Model card

**Model:** supplier risk score, version 1.2 (`risk_model.yaml`; v1.0 and v1.1 archived in `model_history/`). **Status:** documented 2026-11-22. **Type:** transparent rule-based weighted score. There is **no machine-learning model** in this project, so there is no training set, no train/test split and no learned parameters.

> Synthetic data only. The score ranks simulated suppliers for review. It is not a regulatory finding, not a probability of default or misconduct, and not validated against real outcomes.

## Purpose and intended use

Rank suppliers for due diligence, audit and corrective-action attention, show why each ranks where it does (reason codes), and track the portfolio over time. Intended use is a portfolio demonstration of explainable third-party risk scoring. Not for decisions about real suppliers.

## How the score works

Score (0 to 100, higher is riskier) = sum of five weighted sub-scores, then an override floor.

| Dimension | Weight | Inputs (as of the month-end, nothing later) |
|---|---|---|
| Findings | 0.30 | Open findings by severity, uplifted by age; findings closed in the last 12 months at 25% |
| Due diligence | 0.20 | Latest assessment status and rating |
| Audit & remediation | 0.20 | Last audit outcome (24-month lookback), overdue corrective actions |
| Operations | 0.15 | On-time delivery and reject rate; unknown data gets a neutral 50 and a reason code |
| Inherent | 0.15 | Country and category risk tiers |

Override RC-OVR-1: a critical finding open more than 90 days floors the score at 50. Bands (lower bounds): Low 0, Medium 20, High 40, Critical 60. Hysteresis (v1.2): the reported band moves only when the score is more than 2 points past a cut-off; the plain band is kept as `band_raw` (ADR-016). Every score carries its five contributions (they add up exactly) and reason codes. Full rules and rationale: [assumptions.md](assumptions.md).

## Data

Synthetic, generated from seed 20260101 (demo scale: 2,000 suppliers, 100,000 purchase orders, 12,000 findings, 7,500 audits, 48,000 supplier-months, 24 month-ends from 2024-01). Generator, calibration and quality checks: `src/generation/`, `reports/quality/`. A 12-month burn-in avoids an empty backlog at the start. Early 2024 rows have partial operations history (`history_months < 12`).

## Baseline and alternatives

The score itself is the baseline: simple, additive, explainable. Considered and **not built**: an Isolation Forest or other anomaly model on the same signals (backlog RISK-19). A learned model would need real outcome labels, which synthetic data cannot provide honestly; fitting a model to labels the generator wrote would only recover the generator.

## Evaluation

| Check | Result | Where |
|---|---|---|
| Hand-computed fixtures (mixed-exposure 65.51, clean 1.2, unknown-data 32.3, override 15.33 raised to 50) | Reproduce exactly | `tests/unit/test_risk_scoring.py` |
| Monotonic: adding risk never lowers the score; bounded 0 to 100; deterministic | Pass | same |
| Contributions plus override equal the score | Max gap below 0.01 on every row | `contracts.py` reconciliation |
| No look-ahead: dropping all later events leaves earlier scores unchanged | Pass (truncation test) | `tests/unit/test_risk_assessment.py` |
| Score tracks the generator's hidden supplier profile | Mature rows, v1.0 look: reliable 11.7, average 22.3, weak 35.7, deteriorating 33.4, troubled 55.8 | `assumptions.md` |
| Band shares at 31 Dec 2025 | Reported band: Low 45.9%, Medium 43.0%, High 9.8%, Critical 1.4% (plain cut-offs: 47.3 / 41.5 / 9.6 / 1.7) | `data/curated`, matches the report |
| Month-to-month band changes | 8.5% reported, 12.5% plain | `data/curated` |
| Hysteresis rule, no look-ahead, plain band recoverable | Pass | `test_risk_scoring.py`, `test_risk_assessment.py` |

The profile check shows the score follows the simulated risk; it does not show the weights are right for any real portfolio.

## Weight sensitivity (31 Dec 2025, 2,000 suppliers)

The sensitivity run used the plain cut-off band (before hysteresis). Each weight in turn scaled by 0.75 and 1.25, weights renormalised to sum to 1, override floor kept. Computed from the stored contributions (the unperturbed recomputation reproduces every stored score and band). One date, one seed; not a statistical study.

| Dimension scaled | Suppliers changing band (x0.75 / x1.25) | High or Critical share (x0.75 / x1.25) |
|---|---|---|
| Findings | 5.4% / 4.2% | 12.8% / 10.2% |
| Due diligence | 5.2% / 5.8% | 10.1% / 12.8% |
| Audit & remediation | 3.4% / 2.6% | 12.0% / 11.0% |
| Operations | 2.9% / 2.2% | 11.5% / 11.2% |
| Inherent | 2.9% / 3.6% | 11.0% / 11.5% |

Baseline High or Critical share is 11.2%. A 25% change in any single weight moves between 2% and 6% of suppliers to another band and the High or Critical share between 10% and 13%, so the ranking is moderately robust to individual weights, and most sensitive to findings and due diligence.

## Limitations

- Weights, severity points, lookbacks and band cut-offs are judgment calls; none is fitted to outcomes. Calibration ranges in `calibration_targets.yaml` are assistant-proposed plausibility ranges awaiting owner review.
- Self-consistency is not validity: the generator makes findings and remediation drive the score's inputs.
- Band stability: 8.5% of suppliers change band between consecutive months with the 2-point hysteresis (12.5% without). Much of the rest is real score movement. The reported band can lag the score by up to 2 points past a cut-off. A rule that delays downgrades was tested and rejected because it inflated High or Critical (ADR-016).
- The override floor (50) is mid-High under v1.1 (RISK-24).
- About 4% of findings never close by construction, so open critical findings keep rising (RISK-25).
- On-time delivery is below target for most suppliers on the demo data, so `OPS-OTD-LOW` is the most frequent reason code; this reflects generator calibration, not a finding.
- Spend is deliberately outside the score; risk-weighted exposure (spend x score) ranks, it does not estimate money at risk.
- Country and category tiers and all names are synthetic.

## Governance

Any change to weights, rules or cut-offs needs a new model version in `model_history/` and a DECISIONS.md entry (see ADR-011). Scores store their model version.
