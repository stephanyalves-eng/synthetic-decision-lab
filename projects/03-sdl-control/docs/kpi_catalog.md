# SDL Control: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Every KPI is a ratio of sums over the curated rows of the selection, so a month, a
warehouse or a supplier is always the sum of its parts. Definitions, grains and worked examples are
in [kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_control_kpis.py` (hand-computed fixtures). Forecast Accuracy, Forecast Bias and
Stockout Risk are analytical estimates (M4): they need the tables `demand_forecast` and
`stockout_risk` and are NaN when those are absent.

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `otif_line` | OTIF (line) | ratio | PO line | Inbound |
| `otif_order` | OTIF (order) | ratio | PO | Inbound |
| `on_time_rate` | On-Time Delivery | ratio | PO line | Inbound |
| `in_full_rate` | In-Full Delivery | ratio | PO line | Inbound |
| `supplier_fill_qty` | Supplier Quantity Fill | ratio | PO line | Inbound |
| `lead_time_days` | Supplier Lead Time | days | PO line | Inbound |
| `lead_time_p90_days` | Supplier Lead Time (P90) | days | PO line | Inbound |
| `lead_time_cv` | Lead Time Variability | coefficient | Supplier | Inbound |
| `delayed_shipment_rate` | Delayed Shipment Rate | ratio | Shipment | Inbound |
| `exception_rate` | Logistics Exception Rate | ratio | Shipment | Inbound |
| `fill_rate_unit` | Fill Rate | ratio | Sales order line | Outbound |
| `fill_rate_line` | Fill Rate (line) | ratio | Sales order line | Outbound |
| `perfect_order_rate` | Perfect Order Rate | ratio | Sales order | Outbound |
| `backorder_rate` | Backorder Rate | ratio | Sales order line | Outbound |
| `cancelled_rate` | Cancelled (Lost) Rate | ratio | Sales order line | Outbound |
| `days_of_supply` | Days of Supply | days | SKU x week | Inventory |
| `inventory_turnover` | Inventory Turnover | turns per year | SKU x week | Inventory |
| `stockout_rate` | Stockout Rate | ratio | SKU x week | Inventory |
| `forecast_accuracy` | Forecast Accuracy | ratio | SKU x DC x target week | Inventory |
| `forecast_bias` | Forecast Bias | ratio | SKU x DC x target week | Inventory |
| `stockout_risk` | Stockout Risk | probability | SKU x DC x origin week | Inventory |

### OTIF (line) (`otif_line`)

- **Definition:** Share of PO lines received on time and in full.
- **Formula:** lines on time and in full / lines
- **Grain:** PO line. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** Headline OTIF. Unreceived lines past their promised date count as failed. Never above On-Time or In-Full (a line needs both).

### OTIF (order) (`otif_order`)

- **Definition:** Share of POs where every line is on time and in full.
- **Formula:** POs with all lines on time and in full / POs
- **Grain:** PO. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** Usually below the line value because multi-line orders fail more easily, but not guaranteed. With a category filter an order is judged on its selected lines only.

### On-Time Delivery (`on_time_rate`)

- **Definition:** Share of PO lines received on or before the promised date plus the tolerance.
- **Formula:** lines with received date <= promised date + tolerance / lines
- **Grain:** PO line. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** Early receipts count as on time. An unreceived line is not on time.

### In-Full Delivery (`in_full_rate`)

- **Definition:** Share of PO lines whose received quantity covers the ordered quantity.
- **Formula:** lines with received qty >= ordered qty x (1 - tolerance) / lines
- **Grain:** PO line. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** Over-delivery counts as in full. Received quantity is net of shortage and damage.

### Supplier Quantity Fill (`supplier_fill_qty`)

- **Definition:** Quantity received (capped at the ordered quantity) over quantity ordered.
- **Formula:** sum(min(received, ordered)) / sum(ordered)
- **Grain:** PO line. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** Unit companion of In-Full; a short line costs a little here and a whole line there, so the two can differ either way.

### Supplier Lead Time (`lead_time_days`)

- **Definition:** Mean days from PO date to received date over received lines.
- **Formula:** sum(received date - PO date) / received lines
- **Grain:** PO line. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** Lines never received have no lead time. Attributed by promised month, so a late line is not in the month it arrived.

### Supplier Lead Time (P90) (`lead_time_p90_days`)

- **Definition:** 90th percentile of the lead time over received lines.
- **Formula:** P90 of (received date - PO date)
- **Grain:** PO line. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** A percentile, not a ratio of sums: it is computed on the selected lines.

### Lead Time Variability (`lead_time_cv`)

- **Definition:** Coefficient of variation of the lead time per supplier, averaged over suppliers weighted by received lines.
- **Formula:** sum(n_s x std_s / mean_s) / sum(n_s), suppliers with at least 10 received lines
- **Grain:** Supplier. **Unit:** coefficient. **Direction:** lower is better.
- **Display folder:** Inbound
- **Filters and scope:** Month, supplier, warehouse, category. Attributed to the promised date; lines promised inside the window only.
- **Expected behavior:** Sample standard deviation. Suppliers below the minimum line count are left out; NaN if none qualifies.

### Delayed Shipment Rate (`delayed_shipment_rate`)

- **Definition:** Share of arrived shipments that arrived more than 1 day after the planned arrival.
- **Formula:** shipments with arrival - planned arrival > 1 / arrived shipments
- **Grain:** Shipment. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Inbound
- **Filters and scope:** Month (of arrival), supplier, warehouse. NaN when a category is selected.
- **Expected behavior:** Transit delay only; supplier-side departure delay is a separate column.

### Logistics Exception Rate (`exception_rate`)

- **Definition:** Share of arrived shipments with at least one exception event (delay, customs hold, damage, reroute).
- **Formula:** arrived shipments with an exception / arrived shipments
- **Grain:** Shipment. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Inbound
- **Filters and scope:** Month (of arrival), supplier, warehouse. NaN when a category is selected.
- **Expected behavior:** Counted per shipment, not per event.

### Fill Rate (`fill_rate_unit`)

- **Definition:** Quantity filled from stock on the order date over quantity ordered.
- **Formula:** sum(filled first pass) / sum(ordered)
- **Grain:** Sales order line. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Outbound
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Attributed to the requested date.
- **Expected behavior:** Headline fill rate. Fill + backorder + cancelled rates = 1.

### Fill Rate (line) (`fill_rate_line`)

- **Definition:** Share of order lines filled completely on the order date.
- **Formula:** lines with filled = ordered / lines
- **Grain:** Sales order line. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Outbound
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Attributed to the requested date.
- **Expected behavior:** Counts a partly filled line as not filled, so it is usually below the unit fill rate, but not guaranteed.

### Perfect Order Rate (`perfect_order_rate`)

- **Definition:** Share of sales orders where every line was filled completely on the order date.
- **Formula:** orders with all lines filled / orders
- **Grain:** Sales order. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Outbound
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Attributed to the requested date.
- **Expected behavior:** Depends on how many lines an order has; not ordered against the line value.

### Backorder Rate (`backorder_rate`)

- **Definition:** First-pass shortfall that the customer kept waiting for, over quantity ordered.
- **Formula:** sum(backordered) / sum(ordered)
- **Grain:** Sales order line. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Outbound
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Attributed to the requested date.
- **Expected behavior:** Includes backorders cleared later and those still open at the window end.

### Cancelled (Lost) Rate (`cancelled_rate`)

- **Definition:** Shortfall abandoned after the patience limit, over quantity ordered.
- **Formula:** sum(cancelled) / sum(ordered)
- **Grain:** Sales order line. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Outbound
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Attributed to the requested date.
- **Expected behavior:** A lost sale in the synthetic world.

### Days of Supply (`days_of_supply`)

- **Definition:** On-hand units over the trailing 28-day average daily demand.
- **Formula:** sum(on hand) / sum(demand last 4 weeks / 28)
- **Grain:** SKU x week. **Unit:** days. **Direction:** neither (context).
- **Display folder:** Inventory
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Weekly snapshots whose Sunday falls in the month.
- **Expected behavior:** Only weeks with 4 weeks of history and positive demand; the first 3 weeks have none. Observed demand, never a forecast.

### Inventory Turnover (`inventory_turnover`)

- **Definition:** Annualized cost of goods sold over inventory value.
- **Formula:** sum(COGS) x 365 / (7 x sum(weekly on-hand value))
- **Grain:** SKU x week. **Unit:** turns per year. **Direction:** higher is better.
- **Display folder:** Inventory
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Weekly snapshots whose Sunday falls in the month.
- **Expected behavior:** COGS = first-pass fills and cleared backorders at unit cost. Constant unit cost per SKU.

### Stockout Rate (`stockout_rate`)

- **Definition:** Share of SKU-days with unmet demand.
- **Formula:** sum(stockout days) / (7 x live SKU-weeks)
- **Grain:** SKU x week. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Inventory
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Weekly snapshots whose Sunday falls in the month.
- **Expected behavior:** A fact. The Stockout Risk estimate (a probability from a model) is an analytical output of M4.

### Forecast Accuracy (`forecast_accuracy`)

- **Definition:** One minus the weighted absolute percentage error of the one-week-ahead demand forecast.
- **Formula:** 1 - sum(|forecast - actual|) / sum(actual)
- **Grain:** SKU x DC x target week. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Inventory
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Needs the analytical tables demand_forecast and stockout_risk; NaN when they are absent or the month has no rows.
- **Expected behavior:** analytical_estimate. Selected model (chosen on validation), test weeks only (the last 12). Month = target week.

### Forecast Bias (`forecast_bias`)

- **Definition:** Signed relative error of the one-week-ahead forecast; positive means over-forecasting.
- **Formula:** sum(forecast - actual) / sum(actual)
- **Grain:** SKU x DC x target week. **Unit:** ratio. **Direction:** neither (context).
- **Display folder:** Inventory
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Needs the analytical tables demand_forecast and stockout_risk; NaN when they are absent or the month has no rows.
- **Expected behavior:** analytical_estimate. Same rows as Forecast Accuracy. Neither higher nor lower is better; zero is the target.

### Stockout Risk (`stockout_risk`)

- **Definition:** Average modelled probability that a live SKU at a DC has a stockout day in the next 14 days.
- **Formula:** sum(calibrated risk) / count(live SKU x DC x origin week)
- **Grain:** SKU x DC x origin week. **Unit:** probability. **Direction:** lower is better.
- **Display folder:** Inventory
- **Filters and scope:** Month, supplier (of the SKU), warehouse, category. Needs the analytical tables demand_forecast and stockout_risk; NaN when they are absent or the month has no rows.
- **Expected behavior:** analytical_estimate: a model score calibrated on earlier weeks, not a validated risk probability. Month = origin week (Sunday). Uses only information known at the origin.
