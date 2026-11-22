# SDL Inventory: Inventory Optimization & Working Capital

| Field | Value |
|---|---|
| Domain | Supply Chain & Operations |
| Priority | P2 |
| Implementation phase | 6 |
| Namespace | `sdl` |
| Seed | 20260107 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started.** Only the scaffold and this specification exist (Phase 1). No dataset has been generated, no KPI has been verified and no Power BI asset exists.

## Business objective

Optimize inventory investment while maintaining specified service levels.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- 5,000 SKUs
- Multi-location inventory
- Consumption history
- Supplier lead times
- Procurement costs, MOQs, holding costs

## Main entities

Product, Warehouse, InventoryPosition, DemandHistory, Supplier, ReplenishmentOrder, ProcurementCost, ServiceLevelPolicy

## Key metrics

- Inventory Turnover
- Days of Inventory
- Safety Stock
- Reorder Point
- Service Level
- Stockout Frequency
- Excess Inventory
- Slow-Moving Inventory
- Working Capital Exposure

## Analytical methods

- ABC/XYZ segmentation
- Demand forecasting
- Safety stock modeling (lead time variability)
- Reorder point calculation
- Inventory optimization
- Cost-versus-service tradeoff simulation

## Power BI pages

1. Inventory Executive Overview
2. ABC/XYZ Segmentation
3. Replenishment Performance
4. Optimization Scenarios
5. Working Capital Impact

## Simulated business decisions

- Where to reduce stock without breaching service level
- Which SKUs deserve higher safety stock

## Engineering rules

- Reuse SDL Control entity patterns but keep an independent dataset.
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [ ] Lead time variability is accounted for.
- [ ] MOQ and business constraints are respected.
- [ ] Inventory never goes negative unless backorders are explicitly modeled.
- [ ] Theoretical savings are separated from simulated financial impact.
- [ ] Service-level tradeoffs are evaluated.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Inventory). Project-specific items:

- [ ] Safety stock formula document with lead-time variance term
- [ ] MOQ-aware replenishment simulator with non-negative stock invariant
- [ ] Savings: theoretical vs simulated reporting split
- [ ] Cost vs service frontier
