# SDL Inventory: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Every KPI is a sum or a ratio of sums over the curated rows of the selection
(`position_week` and `order_fact`), so a month, a warehouse or a segment is always the sum of its
parts. Stock KPIs are snapshots at the last week of the selection; flow KPIs add the weeks.
Definitions, thresholds and the forecast and safety-stock formulas are in
[kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_inv_kpis.py` (hand-computed fixtures) and `tests/integration/test_inv_curated.py`
(independent pandas rebuild of the curated layer from the raw tables). Service level is a fill
rate; excess and exposure are measured against recent demand; none of these is a real-world result.

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `units_demanded` | Units Demanded | units | position-week | Inventory flow |
| `units_lost` | Units Lost | units | position-week | Inventory flow |
| `service_level` | Service Level | ratio | position-week | Inventory flow |
| `stockout_frequency` | Stockout Frequency | ratio | position-week | Inventory flow |
| `lost_margin` | Lost Margin | CU | position-week | Inventory flow |
| `consumption_cost` | Consumption Cost | CU | position-week | Inventory flow |
| `average_inventory_value` | Average Inventory Value | CU | week | Inventory flow |
| `inventory_turnover` | Inventory Turnover | turns per year | position-week | Inventory flow |
| `days_of_inventory` | Days of Inventory | days | position-week | Inventory flow |
| `inventory_value` | Inventory Value | CU | position | Inventory stock |
| `active_positions` | Active Positions | positions | position | Inventory stock |
| `excess_inventory` | Excess Inventory | CU | position | Inventory stock |
| `slow_moving_inventory` | Slow-Moving Inventory | CU | position | Inventory stock |
| `working_capital_exposure` | Working Capital Exposure | CU | position | Inventory stock |
| `exposure_share` | Exposure Share | ratio | position | Inventory stock |
| `carrying_cost` | Carrying Cost | CU | position-week | Inventory flow |
| `orders_placed` | Orders Placed | orders | order | Replenishment |
| `orders_received` | Orders Received | orders | order | Replenishment |
| `ordering_cost` | Ordering Cost | CU | order | Replenishment |
| `procurement_spend` | Procurement Spend | CU | order | Replenishment |
| `purchase_price_variance` | Purchase Price Variance | CU | order | Replenishment |
| `on_time_rate` | On-Time Rate | ratio | order | Replenishment |
| `in_full_rate` | In-Full Rate | ratio | order | Replenishment |
| `otif_rate` | OTIF Rate | ratio | order | Replenishment |
| `average_lead_time` | Average Lead Time | days | order | Replenishment |
| `lead_time_std_dev` | Lead Time Std Dev | days | order | Replenishment |
| `average_delay_vs_quote` | Average Delay vs Quote | days | order | Replenishment |

### Units Demanded (`units_demanded`)

- **Definition:** Units customers asked for, fulfilled or not.
- **Formula:** sum(units_demanded)
- **Grain:** position-week. **Unit:** units. **Direction:** neither (context).
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Units Lost (`units_lost`)

- **Definition:** Demand that could not be served from stock. Lost sales are not backordered.
- **Formula:** sum(units_demanded - units_fulfilled)
- **Grain:** position-week. **Unit:** units. **Direction:** lower is better.
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Service Level (`service_level`)

- **Definition:** Fill rate: share of demanded units served from stock.
- **Formula:** sum(units_fulfilled) / sum(units_demanded)
- **Grain:** position-week. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.
- **Expected behavior:** A fill rate, not the probability of no stockout in a cycle.

### Stockout Frequency (`stockout_frequency`)

- **Definition:** Share of position-weeks with at least one unit of demand lost.
- **Formula:** count(weeks with units_lost > 0) / count(position-weeks)
- **Grain:** position-week. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Lost Margin (`lost_margin`)

- **Definition:** Margin on the units lost, at the selling price over the standard cost.
- **Formula:** sum(units_lost x (unit_price - unit_cost))
- **Grain:** position-week. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.
- **Expected behavior:** An estimate of forgone margin; no demand is assumed to return later.

### Consumption Cost (`consumption_cost`)

- **Definition:** Standard cost of the units fulfilled (cost of goods consumed).
- **Formula:** sum(units_fulfilled x unit_cost)
- **Grain:** position-week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Average Inventory Value (`average_inventory_value`)

- **Definition:** Mean over the weeks of the selection of the week's stock value, using each week's average daily on-hand at standard cost.
- **Formula:** sum(avg on-hand x unit_cost) / count(distinct weeks)
- **Grain:** week. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Inventory Turnover (`inventory_turnover`)

- **Definition:** Annualised consumption cost over the average inventory value.
- **Formula:** 52 x sum(consumption cost) / sum(avg on-hand x unit_cost over position-weeks)
- **Grain:** position-week. **Unit:** turns per year. **Direction:** higher is better.
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.
- **Expected behavior:** Equals 364 / Days of Inventory.

### Days of Inventory (`days_of_inventory`)

- **Definition:** Days of consumption the average inventory covers.
- **Formula:** 7 x sum(avg on-hand x unit_cost) / sum(consumption cost)
- **Grain:** position-week. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Inventory Value (`inventory_value`)

- **Definition:** Stock on hand at the end of the last week of the selection, at standard cost.
- **Formula:** sum(on_hand_end x unit_cost) in the last week
- **Grain:** position. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Inventory stock
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class. A snapshot: the last week of the selection.

### Active Positions (`active_positions`)

- **Definition:** Positions (SKU at warehouse) stocked in the last week of the selection.
- **Formula:** count(position-weeks in the last week)
- **Grain:** position. **Unit:** positions. **Direction:** neither (context).
- **Display folder:** Inventory stock
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class. A snapshot: the last week of the selection.

### Excess Inventory (`excess_inventory`)

- **Definition:** Stock above the larger of 26 weeks of trailing demand and the MOQ, at standard cost.
- **Formula:** sum(max(0, on_hand_end - max(26 x avg demand 13w, MOQ)) x unit_cost) in the last week
- **Grain:** position. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Inventory stock
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class. A snapshot: the last week of the selection.
- **Expected behavior:** Excess is judged against recent demand; a collapsing demand turns its stock into excess.

### Slow-Moving Inventory (`slow_moving_inventory`)

- **Definition:** Stock of positions whose annualised 26-week turnover is below 1, not already counted as excess.
- **Formula:** sum(on_hand_end x unit_cost - excess value) where 26-week units fulfilled x 2 < on_hand_end
- **Grain:** position. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Inventory stock
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class. A snapshot: the last week of the selection.

### Working Capital Exposure (`working_capital_exposure`)

- **Definition:** Capital tied up in stock that recent demand does not need: excess plus slow-moving.
- **Formula:** Excess Inventory + Slow-Moving Inventory
- **Grain:** position. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Inventory stock
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class. A snapshot: the last week of the selection.
- **Expected behavior:** Exposure, not a loss: part of it may still sell.

### Exposure Share (`exposure_share`)

- **Definition:** Working capital exposure as a share of inventory value.
- **Formula:** Working Capital Exposure / Inventory Value
- **Grain:** position. **Unit:** ratio. **Direction:** lower is better.
- **Display folder:** Inventory stock
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class. A snapshot: the last week of the selection.

### Carrying Cost (`carrying_cost`)

- **Definition:** Cost of holding the average stock: cost of capital plus the category's storage and obsolescence rate.
- **Formula:** sum(avg on-hand x unit_cost x (holding_rate + capital_rate) / 52)
- **Grain:** position-week. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Inventory flow
- **Filters and scope:** Month or year of the week; warehouse; category; supplier; service policy; ABC class; XYZ class.
- **Expected behavior:** A policy rate on standard cost, not a ledger figure.

### Orders Placed (`orders_placed`)

- **Definition:** Replenishment orders placed in the selection (received, open or cancelled).
- **Formula:** count(orders)
- **Grain:** order. **Unit:** orders. **Direction:** neither (context).
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Orders Received (`orders_received`)

- **Definition:** Orders placed in the selection that have been received.
- **Formula:** count(orders where status = received)
- **Grain:** order. **Unit:** orders. **Direction:** neither (context).
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Ordering Cost (`ordering_cost`)

- **Definition:** Fixed cost of placing the orders, by supplier.
- **Formula:** sum(supplier order cost per order)
- **Grain:** order. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Procurement Spend (`procurement_spend`)

- **Definition:** Value of the quantities received at the price paid.
- **Formula:** sum(qty_received x unit_cost_paid)
- **Grain:** order. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Purchase Price Variance (`purchase_price_variance`)

- **Definition:** Price paid against standard cost on the quantities received (positive = paid more).
- **Formula:** sum(qty_received x (unit_cost_paid - unit_cost))
- **Grain:** order. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### On-Time Rate (`on_time_rate`)

- **Definition:** Share of received orders that arrived on or before the supplier's promised date.
- **Formula:** count(received on time) / count(received)
- **Grain:** order. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### In-Full Rate (`in_full_rate`)

- **Definition:** Share of received orders delivered in the ordered quantity.
- **Formula:** count(qty_received >= qty_ordered) / count(received)
- **Grain:** order. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### OTIF Rate (`otif_rate`)

- **Definition:** Share of received orders both on time and in full.
- **Formula:** count(on time and in full) / count(received)
- **Grain:** order. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Average Lead Time (`average_lead_time`)

- **Definition:** Mean days from order to receipt, received orders.
- **Formula:** sum(receipt_date - order_date) / count(received)
- **Grain:** order. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Lead Time Std Dev (`lead_time_std_dev`)

- **Definition:** Population standard deviation of order-to-receipt days (the variability the safety stock must cover).
- **Formula:** stdev.p(receipt_date - order_date)
- **Grain:** order. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.

### Average Delay vs Quote (`average_delay_vs_quote`)

- **Definition:** Mean days received after the promised date (negative = early); negative means earlier than promised.
- **Formula:** sum(receipt_date - promised_date) / count(received)
- **Grain:** order. **Unit:** days. **Direction:** lower is better.
- **Display folder:** Replenishment
- **Filters and scope:** Month or year the order was placed; warehouse; category; supplier; service policy; ABC class; XYZ class.
