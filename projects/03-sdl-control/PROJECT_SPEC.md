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

**Not started** when this specification was written (Phase 1); it records the original scope. M1 to M6 are done (2026-12-07): definitions ([docs/kpi_definitions.md](docs/kpi_definitions.md)), entity model and ERD ([docs/data_dictionary.md](docs/data_dictionary.md)), assumptions, configuration, the generator, contracts and a generated demo dataset, the curated layer and 18 KPIs verified against hand-computed fixtures, supplier and demand analytics with baselines, stockout risk and disruption scenarios ([docs/model_card.md](docs/model_card.md)), and the Power BI report (generated PBIP, DAX parity with Python verified in Desktop, [powerbi/README.md](powerbi/README.md)). M6 (findings, executive summary, A3 report, case study and post drafts, README) is done; the release checklist passed 13 of 13 on 2026-12-07 (RELEASE_CHECKLIST.md). Current status is in the README.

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

- [x] All fulfillment metrics use explicit business definitions. ([docs/kpi_definitions.md](docs/kpi_definitions.md), [docs/kpi_catalog.md](docs/kpi_catalog.md); 21 KPIs in one registry)
- [x] Order lines aggregate correctly into orders. (`test_lines_aggregate_into_orders_and_quantities_balance`; OTIF line and order are separate KPIs)
- [x] Inventory movements reconcile with stock balances. (`test_ledger_rebuilds_the_weekly_balances_exactly`)
- [x] Forecasting uses time-aware evaluation. (chronological split; `test_forecast_split_is_chronological_and_leaves_training_history`)
- [x] Scenario outputs are distinguishable from actual synthetic observations. (`data_origin = scenario`, tested; scenario tables kept apart in Power BI)

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Control). Project-specific items:

- [x] Definition sheet for OTIF/fill rate/backorder (line vs order level) (M1)
- [x] Inventory movement ledger reconciling to snapshots (M2)
- [x] Shipment delay -> availability -> stockout causal chain (M2)
- [x] Forecast baseline vs candidate with chronological split (M4)
- [x] Disruption scenarios tagged data_origin=scenario (M4)
