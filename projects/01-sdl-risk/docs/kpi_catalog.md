# SDL Risk: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Reference implementations are in `src/analytics/kpis.py` and are tested against hand-computed fixtures. All KPIs are as of a month-end date D and use only information known on D. Rates are fractions (0 to 1). Scope is all suppliers. The score model is v1.1 (see assumptions.md).

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `supplier_risk_score` | Supplier Risk Score (average) | score points | supplier x month-end (portfolio value is the mean) | Executive KPIs |
| `high_risk_supplier_pct` | High-Risk Supplier Percentage | ratio (0 to 1) | supplier x month-end | Executive KPIs |
| `dd_completion_rate` | Due Diligence Completion Rate | ratio (0 to 1) | assessment | Operational Performance |
| `overdue_dd_rate` | Overdue Due Diligence Rate | ratio (0 to 1) | supplier x month-end | Operational Performance |
| `critical_supplier_coverage` | Critical Supplier Coverage | ratio (0 to 1) | supplier x month-end | Operational Performance |
| `open_critical_findings` | Open Critical Findings | count | finding x month-end | Risk Metrics |
| `ca_closure_days` | Corrective Action Closure Time | days | corrective action | Operational Performance |
| `risk_weighted_exposure_usd` | Risk-Weighted Spend Exposure (USD) | USD | supplier x month-end (portfolio value is the sum) | Financial Metrics |
| `risk_weighted_exposure_pct` | Risk-Weighted Exposure Rate | ratio (0 to 1) | supplier x month-end (portfolio ratio) | Financial Metrics |
| `risk_migration_up_pct` | Supplier Risk Migration (worsened) | ratio (0 to 1) | supplier x month-end pair | Risk Metrics |

### Supplier Risk Score (average) (`supplier_risk_score`)

- **Definition:** Mean supplier risk score on the 0 to 100 scale (higher is riskier) from the approved weighted model, across all suppliers.
- **Formula:** mean(risk_assessment.score at D)
- **Grain:** supplier x month-end (portfolio value is the mean). **Unit:** score points. **Direction:** lower is better.
- **Display folder:** Executive KPIs
- **Filters and scope:** All suppliers scored at D. Early 2024 rows have partial operations history (history_months < 12); prefer 2025 for trends.
- **Expected behavior:** Moves slowly; a supplier-level score is explained by five contributions and reason codes. Not spend-weighted (see risk_weighted_exposure_pct).

### High-Risk Supplier Percentage (`high_risk_supplier_pct`)

- **Definition:** Share of suppliers whose band at D is High or Critical.
- **Formula:** count(band in {high, critical}) / count(scored suppliers)
- **Grain:** supplier x month-end. **Unit:** ratio (0 to 1). **Direction:** lower is better.
- **Display folder:** Executive KPIs
- **Filters and scope:** All suppliers scored at D, regardless of spend or criticality.
- **Expected behavior:** Depends on the model's band cut-offs (v1.2: 40 and 60, with a 2-point hysteresis on the reported band); changes with a model version change. About 10% of suppliers on the demo data.

### Due Diligence Completion Rate (`dd_completion_rate`)

- **Definition:** Share of due diligence assessments that fell due in the 12 months to D and were completed on or before D.
- **Formula:** count(due_date in (D-12m, D] and completed_date <= D) / count(due_date in (D-12m, D])
- **Grain:** assessment. **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** Operational Performance
- **Filters and scope:** Assessments by due date, trailing 12 months. Completion may be late.
- **Expected behavior:** Counts late completions as complete. NaN when nothing fell due. Assessments due near D are naturally not yet complete.

### Overdue Due Diligence Rate (`overdue_dd_rate`)

- **Definition:** Share of suppliers with no current due diligence at D: the latest completed assessment has expired, or none was ever completed.
- **Formula:** count(status in {expired, never}) / count(suppliers)
- **Grain:** supplier x month-end. **Unit:** ratio (0 to 1). **Direction:** lower is better.
- **Display folder:** Operational Performance
- **Filters and scope:** All suppliers. Current means latest assessment completed by D with expiry_date >= D.
- **Expected behavior:** Matches the DD-EXPIRED and DD-NEVER reason codes exactly (tested). Includes suppliers never assessed.

### Critical Supplier Coverage (`critical_supplier_coverage`)

- **Definition:** Share of suppliers with criticality tier 'critical' that have a current due diligence at D.
- **Formula:** count(critical suppliers with status current) / count(critical suppliers)
- **Grain:** supplier x month-end. **Unit:** ratio (0 to 1). **Direction:** higher is better.
- **Display folder:** Operational Performance
- **Filters and scope:** Criticality tier is a supplier attribute, independent of risk score. Current as for overdue_dd_rate.
- **Expected behavior:** Complement view of overdue_dd_rate restricted to critical suppliers. NaN if there are no critical suppliers.

### Open Critical Findings (`open_critical_findings`)

- **Definition:** Number of findings of critical severity identified by D and not closed on or before D.
- **Formula:** count(severity = critical and identified <= D and (closed is null or closed > D))
- **Grain:** finding x month-end. **Unit:** count. **Direction:** lower is better.
- **Display folder:** Risk Metrics
- **Filters and scope:** All suppliers. Findings closed after D count as open at D (as-of reconstruction).
- **Expected behavior:** A count of findings, not suppliers; one supplier can hold several. Includes findings from burn-in months before 2024.

### Corrective Action Closure Time (`ca_closure_days`)

- **Definition:** Mean days from opening to closing for corrective actions closed in the 12 months to D.
- **Formula:** mean(closed_date - opened_date) for closed_date in (D-12m, D]
- **Grain:** corrective action. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Operational Performance
- **Filters and scope:** Only actions closed by D, trailing 12 months, by close date.
- **Expected behavior:** Right-censored: actions still open are excluded, so it understates true time when a backlog is growing. NaN if none closed.

### Risk-Weighted Spend Exposure (USD) (`risk_weighted_exposure_usd`)

- **Definition:** Trailing-12-month spend with each supplier multiplied by its risk score divided by 100, summed over suppliers.
- **Formula:** sum(spend_12m x score / 100)
- **Grain:** supplier x month-end (portfolio value is the sum). **Unit:** USD. **Direction:** lower is better.
- **Display folder:** Financial Metrics
- **Filters and scope:** Spend from supplier_performance for the 12 months ending in D's month; fewer months early in the data.
- **Expected behavior:** Supplier-level values add up to the portfolio value exactly (tested). It is a ranking measure, not an estimate of loss.

### Risk-Weighted Exposure Rate (`risk_weighted_exposure_pct`)

- **Definition:** Risk-weighted spend exposure divided by total trailing-12-month spend: the spend-weighted average score divided by 100.
- **Formula:** sum(spend_12m x score / 100) / sum(spend_12m)
- **Grain:** supplier x month-end (portfolio ratio). **Unit:** ratio (0 to 1). **Direction:** lower is better.
- **Display folder:** Financial Metrics
- **Filters and scope:** As risk_weighted_exposure_usd.
- **Expected behavior:** Lower than the simple average score when big suppliers are safer; higher when spend is concentrated in risky suppliers.

### Supplier Risk Migration (worsened) (`risk_migration_up_pct`)

- **Definition:** Share of suppliers whose band at D is higher than their band 12 months earlier.
- **Formula:** count(rank(band at D) > rank(band at D-12m)) / count(suppliers scored at both dates)
- **Grain:** supplier x month-end pair. **Unit:** ratio (0 to 1). **Direction:** lower is better.
- **Display folder:** Risk Metrics
- **Filters and scope:** Suppliers scored at both dates. The full transition matrix is migration_matrix().
- **Expected behavior:** NaN when the earlier date is not scored (2024 as-of dates). Rises with band churn near cut-offs, so read it with the matrix.
