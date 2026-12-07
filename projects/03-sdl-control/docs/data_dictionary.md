# SDL Control: data dictionary and entity model

**Status: the 13 raw tables and 2 ground-truth tables are implemented and generated (dev and demo; 103 contract and reconciliation checks pass) and the 4 curated tables (15 more checks). The analytical and scenario tables are still design (M4).** Counts are demo-mode targets from `config.yaml` and scale through `GenerationConfig.count()`, except the 4 distribution centers, which are structural. All data is synthetic. Definitions of every KPI are in [kpi_definitions.md](kpi_definitions.md).

Window: 2024-12-30 to 2025-12-28 (52 whole ISO weeks: ISO weeks 1 to 52 of 2025, Monday to Sunday). The simulation starts 90 days earlier (warm-up) so the window begins in steady state; `dim_calendar` covers the warm-up too (454 rows, `in_window` marks the 364 window days) because purchase orders placed in the warm-up that are still open at the window start are in the tables (`pipeline_at_start = true`). Dates are calendar days without time zones. Quantities are units; money is a generic currency unit per unit of stock.

## Layers and origin

| Layer | Tables | `data_origin` |
|---|---|---|
| raw (generated) | dim_calendar, dim_supplier, dim_sku, dim_warehouse, purchase_order, purchase_order_line, shipment, shipment_event, sales_order, sales_order_line, inventory_ledger, inventory_snapshot, demand_history | synthetic_fact |
| curated (derived, M3) | po_line_fact, sales_line_fact, sku_dc_week, supplier_month | analytical_estimate |
| analytical output (M4) | demand_forecast, stockout_risk, supplier_segment, exception_flag | analytical_estimate |
| scenario (M4) | scenario_run, scenario_kpi, scenario_delta | scenario |
| ground truth (never a model input) | gt_supplier_profile, gt_injected_disruption | synthetic_fact |

## Entity relationship diagram

```mermaid
erDiagram
  dim_supplier ||--o{ purchase_order : receives
  dim_warehouse ||--o{ purchase_order : "delivers to"
  purchase_order ||--|{ purchase_order_line : contains
  dim_sku ||--o{ purchase_order_line : "ordered as"
  purchase_order ||--|| shipment : "ships as"
  shipment ||--|{ shipment_event : "milestones and exceptions"
  dim_warehouse ||--o{ sales_order : fulfills
  sales_order ||--|{ sales_order_line : contains
  dim_sku ||--o{ sales_order_line : "sold as"
  dim_sku ||--o{ dim_sku_dc : "stocked at"
  dim_warehouse ||--o{ dim_sku_dc : stocks
  dim_sku_dc ||--o{ inventory_ledger : "movements"
  dim_sku_dc ||--o{ inventory_snapshot : "weekly balance"
  dim_sku_dc ||--o{ demand_history : "weekly demand"
  dim_sku_dc ||--o{ demand_forecast : "forecast (M4)"
  dim_calendar ||--o{ purchase_order : po_date
  dim_calendar ||--o{ sales_order : order_date
  dim_supplier ||--|| gt_supplier_profile : "hidden truth"
  dim_supplier ||--o{ dim_sku : "primary supplier"
```

`dim_sku_dc` is the stocking relationship: in model v1 every SKU has exactly one home DC (about 3,000 rows), which is why demand history, ledger and snapshots can be keyed by `sku_id` and `warehouse_id`.

## Tables

Types: `int`, `str`, `date`, `float`, `bool`. Nullable only where stated.

### dim_calendar
Built by `sdl.synthetic_core.build_calendar`. PK `date_key`. 454 rows (90 warm-up days + 364 window days). Adds `week_start` (Monday), `week_key` (ISO year x 100 + ISO week, e.g. 202501) and `in_window`.

### dim_warehouse
PK `warehouse_id`. 4 rows: warehouse_id, warehouse_name, region, demand_share.

### dim_supplier
PK `supplier_id`. About 500 rows. Columns: supplier_id, supplier_name (generic), region, country_code (synthetic region code), supplier_size (small, medium, large), promised_lead_days (the standard lead time the supplier quotes), shipping_mode (road, ocean, air). **No delivery profile here**: it is ground truth.

### dim_sku
PK `sku_id`. FK `primary_supplier_id`. About 3,000 rows. Columns: sku_id, sku_name (generic), category (8 generic categories), abc_class (A, B, C by demand volume), unit_cost, unit_price, primary_supplier_id, launch_date (most are before the window; a few launch inside it, which makes demand rows slightly below SKUs x 52).

### dim_sku_dc
PK (`sku_id`, `warehouse_id`). One row per stocked SKU and DC (home DC in v1). Columns: sku_id, warehouse_id, reorder_point_days, order_up_to_days, safety_stock_days (the **assumed** policy used by the generator; the planner does not know the real supplier delays).

### purchase_order
PK `po_id`. FK `supplier_id`, `warehouse_id`, `po_date` to dim_calendar. About 200,000 rows. Columns: po_id, supplier_id, warehouse_id, po_date, promised_date, status (received, partially_received, open), line_count, pipeline_at_start (placed in the warm-up and not yet received at the window start).
Rules: promised_date > po_date; `open` means no line was received by the window end (the shipment is still on its way or had not left); `partially_received` means received with at least one line short of its ordered quantity. Cancellation of purchase orders is not modelled in v1.
Volume: about 197,000 POs were placed inside the window in the demo plus about 8,600 pipeline POs.

### purchase_order_line
PK (`po_id`, `line_no`). FK `po_id`, `sku_id`. Columns: po_id, line_no, sku_id, ordered_qty, unit_cost, promised_date, received_qty (0 while open), received_date (nullable: not received by the window end).
Rules: ordered_qty > 0; 0 <= received_qty (can exceed ordered_qty slightly, over-delivery); received_date >= shipment arrival; `sum(ordered_qty)` of the lines is what the PO header states in the quality report; **lines aggregate into orders** (line count equals `line_count`; a PO is received exactly when all its lines have a received date).

### shipment
PK `shipment_id`. FK `po_id` (unique: one shipment per PO). Columns: shipment_id (= po_id), po_id, carrier_mode, ready_date (supplier promised ship date), departure_date (nullable: had not left by the window end), planned_transit_days, planned_arrival_date (nullable with departure_date), arrival_date (nullable: still in transit at the window end), dock_lag_days (0 or 1).
Rules: departure_date >= ready_date; arrival_date >= departure_date; delay is derived (arrival minus planned), not stored.

### shipment_event
PK `event_id`. FK `shipment_id`. About 400,000 rows. Columns: event_id, shipment_id, event_type (departed, arrived, delay, customs_hold, damage, reroute), event_date, detail_code (nullable).
Rules: every shipment has `departed`, and `arrived` unless still in transit; exception events fall between departure and arrival; `delay` events exist exactly for shipments delayed more than 1 day (checked both ways).

### sales_order and sales_order_line
`sales_order`: PK `sales_order_id`, FK `warehouse_id`; columns: sales_order_id, warehouse_id, order_date, customer_segment (retail, wholesale, online), line_count. About 120,000 rows.
`sales_order_line`: PK (`sales_order_id`, `line_no`), FK `sku_id`; columns: sales_order_id, line_no, sku_id, ordered_qty, requested_date, filled_qty_first_pass, backordered_qty (shortfall not cancelled, whether cleared later or still open), cancelled_qty (shortfall abandoned after the patience limit of 14 days), cleared_backorder_qty (part of backordered_qty already supplied), backorder_cleared_date (nullable: set only when the whole backordered quantity was cleared; the date of the last clearance). About 400,000 rows.
Rules: `filled_qty_first_pass + backordered_qty + cancelled_qty = ordered_qty` on every line (the fill + backorder + cancel identity); a line with backordered_qty > 0 has a clearance date or is open at the window end; lines aggregate into orders.

### inventory_ledger
PK `movement_id`. FK (`sku_id`, `warehouse_id`). One row per movement. Columns: movement_id, sku_id, warehouse_id, movement_date, movement_type (opening, receipt, issue_first_pass, issue_backorder, adjustment), qty (signed: opening and receipts add, issues and shrink adjustments subtract), ref_type (`purchase_order_line` or `sales_order_line`, null for opening and adjustment), ref_id (po_id or sales_order_id), ref_line_no. About 680,000 rows in the demo.
Rules: receipts equal `received_qty` of the PO line on `received_date` (checked line by line); first-pass issues equal the filled quantities of the sales lines and backorder issues equal the cleared quantities (checked in total); on-hand never goes below 0 (checked per SKU and day). Adjustments are small random shrink events (0.3% of SKU-days, about 1% of stock).

### inventory_snapshot
PK (`sku_id`, `warehouse_id`, `week_key`). End-of-week (Sunday) balance. Columns: sku_id, warehouse_id, snapshot_date, on_hand_qty, on_order_qty (open PO lines), backorder_qty (open), unit_cost.
Rules (reconciliation, CTRL-16, all exact, all checked on every row): `sum(ledger qty up to snapshot_date) = on_hand_qty` (the opening movement is part of the ledger); `on_order_qty` = ordered quantity of PO lines placed and not yet received at the date; `backorder_qty` = shortfall - cleared - cancelled up to the date. Exactly 52 snapshots per SKU (Sundays), so 156,000 rows in the demo.

### demand_history
PK (`sku_id`, `warehouse_id`, `week_key`). About 150,000 rows. Columns: sku_id, warehouse_id, week_key, ordered_qty (unconstrained demand), filled_qty_first_pass, stockout_days (days of the week with unmet demand). Equals the weekly sum of sales order lines (checked). Rows exist from the SKU launch week: 153,161 rows in the demo (the 120 SKUs launched in the window have fewer weeks).

### Curated tables (M3, implemented)
Built by DuckDB from `sql/10_staging.sql` and `sql/20_curated.sql` (`data_origin = analytical_estimate`); all four reconcile exactly with the raw tables (15 checks). All KPIs are ratios of sums over them.
- `po_line_fact` (one row per PO line, 271,889 in the demo): keys, supplier, warehouse, SKU category, `promised_date`, `received_date`, `year_month` (of the promised date), `in_scope` (promised date inside the window), `is_received`, `lead_time_days`, `promised_lead_days`, `lead_gap_days`, `is_on_time`, `is_in_full`, `is_otif`, `qty_within_order`, `is_early`.
- `shipment_fact` (one row per shipment): supplier and warehouse, `is_arrived`, `supplier_delay_days` (departure minus ready date), `transit_delay_days`, `is_delayed` (more than 1 day), `has_exception`, `year_month` of arrival.
- `sales_line_fact` (one row per sales line): ordered, filled, backordered, cancelled and cleared quantities, `is_line_filled`, `year_month` of the requested date, the SKU's primary supplier and category.
- `sku_dc_week` (one row per SKU and week, 156,000): the snapshot plus weekly demand, first-pass fills, cleared backorders, `cogs_qty` and `cogs_value`, `stockout_days`, `is_live`, `demand_28d` (this week and the 3 before), `has_full_trailing` (week 4 or later).
The planned `supplier_month` table was dropped: supplier KPIs are computed from `po_line_fact` directly, so a second aggregate table could only drift from it.

### Analytical tables (M4, implemented)
All have `data_origin = analytical_estimate` and are written to `data/curated/` (git-ignored). Built by `src/analytics/run_analytics.py`; evaluation in `reports/evaluation/evaluation_<env>.md`.
- `demand_forecast` (377,640 rows in the demo): sku_id, warehouse_id, supplier_id, category, abc_class, `origin_week_key`, `target_week_key`, `year_month` (of the target week), `horizon_weeks` (1 to 4), `model` (naive, moving_average_4, exponential_smoothing), `forecast_qty`, `actual_qty` (for evaluation only), `is_selected` (model chosen on validation). Only origins in the test period; origin_week_key < target_week_key always (tested).
- `stockout_risk` (144,517): sku_id, warehouse_id, supplier_id, category, week_key, week_no, `origin_date` (Sunday snapshot), year_month, `days_of_supply`, `risk_structural` (normal-demand estimate), `risk` (calibrated, the value the KPI averages), `in_test`. One row per live SKU x DC and weekly origin from week 4. Uses only information known at the origin (tested by truncation). Outcomes are not stored.
- `supplier_segment` (one row per supplier): observed late rate, in-full rate, mean gap, `segment` (reliable, erratic, chronically_late, short_shipper, insufficient_data), `baseline_problem`.
- `exception_flag`: flagged supplier-weeks, DC-weeks and category-weeks (kind, entity, week, value, score).
- `sku_variability`: weekly demand mean, standard deviation, CV and XYZ class per SKU.

### Scenario outputs (M4, implemented)
`reports/evaluation/scenario_run_<env>.csv` (one row per scenario and replication, all KPIs), `scenario_kpi_<env>.csv` (mean and 95% interval) and `scenario_delta_<env>.csv` (paired scenario minus baseline, plus S4 minus S1), always `data_origin = scenario`. They come from separate re-simulations on a reduced network (`scenario_runs.scale`) and never enter a fact table.

### Ground truth (data/ground_truth)
- `gt_supplier_profile`: supplier_id, profile (reliable, erratic, chronically_late, short_shipper), p_delay, mean_delay_days, transit_sigma, short_prob. Used only to evaluate the supplier segmentation and the lead time risk model.
- `gt_injected_disruption`: disruption_id, kind (supplier_outage, lane_congestion, demand_spike), supplier_id (nullable), warehouse_id (nullable), category (nullable), start_date, end_date, severity (outage days, extra transit days, or demand multiplier). 8 rows in every mode (3 outages, 2 congestions, 3 spikes). Used only to evaluate exception detection.
Neither is a model feature (`sdl.evaluation.assert_no_label_leakage`).

## Volumes

The counts are targets that the generator calibrates through a few parameters (`order_cycle_days`, `lines_per_day`) and does not force row by row. The quality report checks them as **warnings**: purchase orders placed in the window, demand observations, sales orders and lines within 10%, logistics events within 20% (two milestones per shipment plus exceptions). Demo result, 2026-12-07: 197,285 / 153,161 / 120,101 / 400,312 / 420,448. At dev scale the counts follow structure rather than scale linearly (30 SKUs, 5 suppliers), so dev shows volume warnings.
