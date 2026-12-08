# SDL Integrity: Procure-to-Pay Fraud & Anomaly Detection

| Field | Value |
|---|---|
| Domain | Risk & Compliance |
| Priority | P2 |
| Implementation phase | 6 |
| Namespace | `sdl` |
| Seed | 20260105 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started** when this specification was written (Phase 1); it records the original scope. M1 to M6 are done (2026-12-08): definitions and alert taxonomy, generator with injected schemes and separate ground truth, DuckDB curated layer, 21-KPI registry, rules against Isolation Forest and baselines on a chronological split, triage scenarios, and the Power BI report (opened, refreshed and checked in Desktop with DAX parity). M6: generated executive summary, A3 report, case study and post drafts, README and architecture, publication test; release review in RELEASE_CHECKLIST.md. Current status is in the README.

## Business objective

Identify suspicious payment and purchasing patterns that warrant further investigation. Suspicion is never presented as confirmed fraud.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- 250,000 invoices
- 80,000 purchase orders
- 25,000 payments
- 2,000 suppliers
- Approval workflows and vendor master changes

## Main entities

Supplier, VendorBankAccount, PurchaseOrder, Invoice, Payment, GoodsReceipt, Approval, VendorChangeEvent, InvestigationCase

## Key metrics

- Duplicate Invoice Alerts
- Unmatched Invoice Value
- Policy Exception Rate
- High-Risk Payment Exposure
- Exception Resolution Time
- Model Precision
- Model Recall
- False Positive Rate
- Investigation Backlog

## Analytical methods

- Duplicate detection
- Three-way matching exceptions
- Approval-limit analysis
- Temporal anomaly detection
- Isolation Forest
- Rules-based versus ML comparison

## Power BI pages

1. Fraud Risk Overview
2. Exception Monitoring
3. Transaction Investigation
4. Model Performance
5. Case Resolution

## Simulated business decisions

- Which alerts to investigate first
- Whether the ML model adds value over rules

## Engineering rules

- Ground-truth labels stored separately from features; chronological train/validation/test.
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [ ] Suspicion is never represented as confirmed fraud.
- [ ] Model training excludes ground-truth labels from input features.
- [ ] Class imbalance is considered.
- [ ] Evaluation includes false positives.
- [ ] Every alert classification is traceable to rules or model outputs.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Integrity). Project-specific items:

- [ ] Alert taxonomy with rule IDs for traceability
- [ ] Imbalance-aware evaluation (precision, recall, FPR, PR curve)
- [ ] Leakage test using sdl.evaluation.assert_no_label_leakage
- [ ] Rules vs Isolation Forest comparison report
