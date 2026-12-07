# SDL Flow: Manufacturing Performance & Bottleneck Analytics

| Field | Value |
|---|---|
| Domain | Manufacturing & Industrial Engineering |
| Priority | P1 |
| Implementation phase | 3 |
| Namespace | `sdl` |
| Seed | 20260102 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started** when this specification was written (Phase 1); it records the original scope. Milestones M1 to M6 are built (definitions, entity model, plant config, generator, contracts, curated layer, KPIs, analysis, scenarios, Power BI report, documents); the release checklist review decides whether it counts as complete. Current status is in the README and RELEASE_CHECKLIST.md.

## Business objective

Analyze production-line efficiency, detect capacity constraints and simulate operational improvements.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- 3 production lines
- 20 machines
- 3 shifts
- 12 months
- Multiple product families
- Configurable production routings

## Main entities

ProductionLine, Machine, WorkCenter, Product, Routing, ProductionOrder, ProductionEvent, DowntimeEvent, QualityInspection, MaintenanceEvent, Shift, Calendar

## Key metrics

- Overall Equipment Effectiveness
- Availability
- Performance
- Quality
- Throughput
- First Pass Yield
- Scrap Rate
- MTBF and MTTR
- Setup Time
- Capacity Utilization
- Production Plan Adherence
- Work-in-Process
- Manufacturing Lead Time

## Analytical methods

- OEE decomposition
- Bottleneck analysis (flow, queues, blocking, starvation; never utilization alone)
- Pareto analysis
- Queue and utilization analysis
- Discrete-event simulation (SimPy)
- Scenario comparison (A baseline, B changeover, C reliability, D capacity, E operators, F demand growth)

## Power BI pages

1. Manufacturing Executive Overview
2. OEE & Loss Analysis
3. Bottleneck Investigation
4. Downtime & Maintenance
5. Capacity Simulation
6. Production Line Detail

## Simulated business decisions

- Which station to add capacity to
- Whether changeover reduction beats reliability investment
- How to reallocate operators

## Engineering rules

- OEE uses consistent definitions of planned production time, operating time, ideal cycle time and good production.
- MTBF and MTTR use consistent event and operating-time definitions.
- Machine wear raises cycle time and failure probability (causal).
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [x] Material flow follows valid routings.
- [x] Production quantities reconcile between stations.
- [x] Event timestamps are physically plausible.
- [x] Simulation outputs are reproducible under a fixed seed.
- [x] Replicated simulation results include variability and uncertainty.
- [ ] The final report includes an A3 improvement case.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Flow). Project-specific items:

- [x] Write the OEE/MTBF/MTTR definition sheet before any code (docs/kpi_definitions.md)
- [x] Routing-valid flow generator with station-to-station quantity reconciliation
- [x] Wear -> cycle time/failure causal model
- [x] SimPy model with replications, CI reporting and scenarios A-F
- [ ] A3 improvement report from implemented pipeline outputs
