# SDL Risk: Supplier Risk & Compliance Intelligence

| Field | Value |
|---|---|
| Domain | Risk & Compliance |
| Priority | P1 |
| Implementation phase | 2 |
| Namespace | `sdl` |
| Seed | 20260101 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started** when this specification was written (Phase 1); it records the original scope. The project has since been built and tested but is not released: current status is in the README and RELEASE_CHECKLIST.md.

## Business objective

Build a third-party risk intelligence solution that identifies supplier compliance exposure and supports monitoring, due diligence prioritization and corrective action.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- 2,000 suppliers
- 15,000 due diligence assessments
- 8,000 compliance findings
- 100,000 purchase orders
- 48,000 monthly performance observations
- 5,000 audit events

## Main entities

Supplier, SupplierLocation, DueDiligenceAssessment, ComplianceFinding, AuditEvent, CorrectiveAction, PurchaseOrder, SupplierPerformance, RiskAssessment, Calendar

## Key metrics

- Supplier Risk Score
- High-Risk Supplier Percentage
- Due Diligence Completion Rate
- Overdue Due Diligence Rate
- Critical Supplier Coverage
- Open Critical Findings
- Corrective Action Closure Time
- Risk-Weighted Spend Exposure
- Supplier Risk Migration

## Analytical methods

- Weighted risk-scoring model
- Risk segmentation
- Trend analysis
- Rules-based risk detection
- Optional Isolation Forest anomaly detection

## Power BI pages

1. Executive Risk Overview
2. Supplier Risk Segmentation
3. Due Diligence Monitoring
4. Audit Findings & Remediation
5. Supplier Detail Drill-Through

## Simulated business decisions

- Prioritize high-risk due diligence
- Escalate overdue corrective actions
- Review concentration in high-risk suppliers
- Allocate audit resources by risk exposure

## Engineering rules

- Supplier compliance findings must feed a documented risk-scoring model (causal, not independent noise).
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [ ] Every risk score is reproducible and explainable.
- [ ] All risk dimensions and weights are documented.
- [ ] Corrective actions relate to valid findings.
- [ ] Supplier-level and portfolio-level totals reconcile.
- [ ] Synthetic risk labels are never described as regulatory findings.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Risk). Project-specific items:

- [ ] Define risk dimensions, weights and score explanation (reason codes) in docs/assumptions.md
- [ ] Generate findings so that severity and recency causally drive the risk score
- [ ] Reconcile supplier-level exposure to portfolio totals (monetary check)
- [ ] Add finding -> corrective action FK contract and overdue-date chronology checks
- [ ] Optional: Isolation Forest vs rules baseline with chronological split and leakage guard
