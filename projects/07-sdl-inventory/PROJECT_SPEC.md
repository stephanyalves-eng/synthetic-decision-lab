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

**Delivered 2026-12-12 (M1 to M6, after the Phase 1 line above):** generator and 87 data contracts, curated DuckDB layer, 27 KPIs verified against hand-computed fixtures and an independent pandas rebuild, forecast and safety-stock models with a chronological holdout, MOQ-aware simulator and scenarios I1 to I5, generated Power BI project with DAX parity on all 27 KPIs, generated executive summary, A3 report, case study and post draft (drafts, not published). Not verified: the six report pages and phone layouts in Power BI Desktop, CI on Python 3.11 and 3.12. See [README.md](README.md), RELEASE_CHECKLIST.md and docs/backlog.md (INVT-19 to INVT-23).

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

- [x] Lead time variability is accounted for.
- [x] MOQ and business constraints are respected.
- [x] Inventory never goes negative unless backorders are explicitly modeled.
- [x] Theoretical savings are separated from simulated financial impact.
- [x] Service-level tradeoffs are evaluated.

Evidence: lead-time variance term in `docs/safety_stock.md` and `tests/unit/test_inv_analytics.py`; MOQ and pack rules and the daily non-negative stock invariant in the contracts and the simulator tests; theoretical and simulated savings in `savings_summary`; fill rate against cost in the frontier and `reports/evaluation/scenarios_demo.md` (lost sales, not backorders, are modelled).

## Implementation backlog

See [docs/backlog.md](../../docs/backlog.md) (section SDL Inventory). Project-specific items:

- [x] Safety stock formula document with lead-time variance term
- [x] MOQ-aware replenishment simulator with non-negative stock invariant
- [x] Savings: theoretical vs simulated reporting split
- [x] Cost vs service frontier
