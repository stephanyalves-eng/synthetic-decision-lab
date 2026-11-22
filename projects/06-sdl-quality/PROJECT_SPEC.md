# SDL Quality: Production Quality & Statistical Process Control

| Field | Value |
|---|---|
| Domain | Manufacturing & Industrial Engineering |
| Priority | P2 |
| Implementation phase | 6 |
| Namespace | `sdl` |
| Seed | 20260106 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started.** Only the scaffold and this specification exist (Phase 1). No dataset has been generated, no KPI has been verified and no Power BI asset exists.

## Business objective

Monitor process stability, detect abnormal variation and quantify quality losses.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- 500,000 process measurements
- 30,000 inspections
- 15,000 defect events
- Product specifications and process parameters

## Main entities

Machine, Product, ProductionBatch, Measurement, Inspection, Defect, Specification, CalibrationEvent, ProcessParameter, Calendar

## Key metrics

- First Pass Yield
- Defect Rate
- Scrap Rate
- Rework Rate
- Cost of Poor Quality
- Cp / Cpk
- Pp / Ppk
- Process Stability Alerts
- Defects by Root Cause

## Analytical methods

- Statistical process control
- X-bar and R charts
- I-MR charts
- Attribute control charts
- Capability analysis
- Defect classification
- Process-variable association analysis

## Power BI pages

1. Quality Executive Overview
2. Process Stability
3. Capability Analysis
4. Defect Investigation
5. Cost of Poor Quality

## Simulated business decisions

- Which processes need stabilization before capability work
- Where cost of poor quality concentrates

## Engineering rules

- Cp/Cpk only on stable, approximately normal processes; otherwise label as provisional Pp/Ppk.
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [ ] Control charts are selected from subgroup design and variable type.
- [ ] Specification limits are never confused with control limits.
- [ ] Distribution and stability assumptions are validated.
- [ ] Capability is not reported as definitive when assumptions fail.
- [ ] Each quality event links to a valid production context.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Quality). Project-specific items:

- [ ] Chart-selection decision table (subgroup size, data type)
- [ ] Normality and stability checks gating capability output
- [ ] Control-limit vs spec-limit separation in the data model
- [ ] Defect -> batch -> machine FK contracts
