# SDL Control: Supply Chain Control Tower

| Field | Value |
|---|---|
| Domain | Supply Chain & Operations |
| Priority | P1 |
| Implementation phase | 4 |
| Namespace | `sdl` |
| Seed | 20260103 |

> Synthetic data only. Nothing here describes a real organization, and no result in this project is a real-world outcome.

## Status

**Not started.** Only the scaffold and this specification exist (Phase 1). No dataset has been generated, no KPI has been verified and no Power BI asset exists.

## Business objective

Provide integrated visibility into suppliers, purchase orders, logistics, inventory and demand fulfillment.

## Synthetic data scope

Target demo scale (all counts configurable; see `config.yaml`):

- 500 suppliers
- 3,000 SKUs
- 4 distribution centers
- 200,000 orders
- 400,000 logistics events
- 150,000 demand observations
- Inventory snapshots

## Main entities

Supplier, Product, Warehouse, PurchaseOrder, PurchaseOrderLine, Shipment, ShipmentEvent, InventorySnapshot, SalesOrder, DemandHistory, DemandForecast, Calendar

## Key metrics

- OTIF
- On-Time Delivery
- In-Full Delivery
- Supplier Lead Time
- Lead Time Variability
- Inventory Turnover
- Days of Supply
- Fill Rate
- Backorder Rate
- Forecast Accuracy
- Stockout Risk

## Analytical methods

- Supplier delivery segmentation
- Time-series forecasting with time-aware evaluation
- Demand variability analysis
- Exception detection
- Lead time risk modeling
- Supply disruption simulation

## Power BI pages

1. Global Control Tower
2. Supplier Delivery Performance
3. Logistics Exceptions
4. Inventory Health
5. Demand Forecasting
6. Supply Disruption Scenarios

## Simulated business decisions

- Which suppliers need delivery intervention
- Where stockout risk is rising
- How a disruption propagates to fill rate

## Engineering rules

- Delayed shipments affect inventory availability and stockout risk (causal).
- Ground-truth labels live in `data/ground_truth` and never enter model features.
- Scenario or simulated output carries `data_origin = scenario` and stays separate from synthetic facts.

## Acceptance criteria

- [ ] All fulfillment metrics use explicit business definitions.
- [ ] Order lines aggregate correctly into orders.
- [ ] Inventory movements reconcile with stock balances.
- [ ] Forecasting uses time-aware evaluation.
- [ ] Scenario outputs are distinguishable from actual synthetic observations.

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Control). Project-specific items:

- [ ] Definition sheet for OTIF/fill rate/backorder (line vs order level)
- [ ] Inventory movement ledger reconciling to snapshots
- [ ] Shipment delay -> availability -> stockout causal chain
- [ ] Forecast baseline vs candidate with chronological split
- [ ] Disruption scenarios tagged data_origin=scenario
