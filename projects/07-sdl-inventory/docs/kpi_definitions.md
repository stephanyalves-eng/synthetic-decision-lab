# SDL Inventory: KPI definitions

Synthetic data. The Python reference is `src/analytics/kpis.py`; the DAX twin is `powerbi/dax/measures.dax`; parity is checked in `powerbi/validation/VALIDATION_LOG.md`. Definitions must not drift from the registry (a test compares the names).

## Rules

- Every aggregate is a sum or a ratio of sums over the rows of the selection, never an average of ratios, so a month, a warehouse or a segment is the sum of its parts.
- The week grain: 104 Monday-start weeks (2024-01-01 to 2025-12-28); a week belongs to the month of its Monday. Orders belong to the month the order was placed.
- Flow KPIs (demand, service, cost, turnover, carrying cost) add the weeks of the selection. Stock KPIs (inventory value, active positions, excess, slow-moving, exposure) are snapshots at the last week of the selection.
- Values are at standard cost. Lost sales are not backordered.
- Undefined values are blank, not zero (Python NaN).

## Thresholds (`config.yaml`)

- Excess: on-hand above the larger of 26 weeks of trailing 13-week mean demand and the MOQ.
- Slow-moving: 26-week units fulfilled, annualised, below 1 turn of the on-hand stock, with a full 26 weeks of history, not already counted as excess.
- Carrying cost: (category holding rate + 10% capital rate) / 52 per week on average on-hand at standard cost.
- ABC: cumulative share of demand value in the last 52 weeks, A below 80%, B below 95%, C the rest. XYZ: coefficient of variation of weekly demand, X below 0.5, Y below 1.0, Z above; N when fewer than 13 weeks (too new).

## KPIs

| KPI | Definition | Formula | Unit |
|---|---|---|---|
| Units Demanded | Units customers asked for, fulfilled or not. | `sum(units_demanded)` | units |
| Units Lost | Demand that could not be served from stock. Lost sales are not backordered. | `sum(units_demanded - units_fulfilled)` | units |
| Service Level | Fill rate: share of demanded units served from stock. | `sum(units_fulfilled) / sum(units_demanded)` | ratio |
| Stockout Frequency | Share of position-weeks with at least one unit of demand lost. | `count(weeks with units_lost > 0) / count(position-weeks)` | ratio |
| Lost Margin | Margin on the units lost, at the selling price over the standard cost. | `sum(units_lost x (unit_price - unit_cost))` | CU |
| Consumption Cost | Standard cost of the units fulfilled (cost of goods consumed). | `sum(units_fulfilled x unit_cost)` | CU |
| Average Inventory Value | Mean over the weeks of the selection of the week's stock value, using each week's average daily on-hand at standard cost. | `sum(avg on-hand x unit_cost) / count(distinct weeks)` | CU |
| Inventory Turnover | Annualised consumption cost over the average inventory value. | `52 x sum(consumption cost) / sum(avg on-hand x unit_cost over position-weeks)` | turns per year |
| Days of Inventory | Days of consumption the average inventory covers. | `7 x sum(avg on-hand x unit_cost) / sum(consumption cost)` | days |
| Inventory Value | Stock on hand at the end of the last week of the selection, at standard cost. | `sum(on_hand_end x unit_cost) in the last week` | CU |
| Active Positions | Positions (SKU at warehouse) stocked in the last week of the selection. | `count(position-weeks in the last week)` | positions |
| Excess Inventory | Stock above the larger of 26 weeks of trailing demand and the MOQ, at standard cost. | `sum(max(0, on_hand_end - max(26 x avg demand 13w, MOQ)) x unit_cost) in the last week` | CU |
| Slow-Moving Inventory | Stock of positions whose annualised 26-week turnover is below 1, not already counted as excess. | `sum(on_hand_end x unit_cost - excess value) where 26-week units fulfilled x 2 < on_hand_end` | CU |
| Working Capital Exposure | Capital tied up in stock that recent demand does not need: excess plus slow-moving. | `Excess Inventory + Slow-Moving Inventory` | CU |
| Exposure Share | Working capital exposure as a share of inventory value. | `Working Capital Exposure / Inventory Value` | ratio |
| Carrying Cost | Cost of holding the average stock: cost of capital plus the category's storage and obsolescence rate. | `sum(avg on-hand x unit_cost x (holding_rate + capital_rate) / 52)` | CU |
| Orders Placed | Replenishment orders placed in the selection (received, open or cancelled). | `count(orders)` | orders |
| Orders Received | Orders placed in the selection that have been received. | `count(orders where status = received)` | orders |
| Ordering Cost | Fixed cost of placing the orders, by supplier. | `sum(supplier order cost per order)` | CU |
| Procurement Spend | Value of the quantities received at the price paid. | `sum(qty_received x unit_cost_paid)` | CU |
| Purchase Price Variance | Price paid against standard cost on the quantities received (positive = paid more). | `sum(qty_received x (unit_cost_paid - unit_cost))` | CU |
| On-Time Rate | Share of received orders that arrived on or before the supplier's promised date. | `count(received on time) / count(received)` | ratio |
| In-Full Rate | Share of received orders delivered in the ordered quantity. | `count(qty_received >= qty_ordered) / count(received)` | ratio |
| OTIF Rate | Share of received orders both on time and in full. | `count(on time and in full) / count(received)` | ratio |
| Average Lead Time | Mean days from order to receipt, received orders. | `sum(receipt_date - order_date) / count(received)` | days |
| Lead Time Std Dev | Population standard deviation of order-to-receipt days (the variability the safety stock must cover). | `stdev.p(receipt_date - order_date)` | days |
| Average Delay vs Quote | Mean days received after the promised date (negative = early); negative means earlier than promised. | `sum(receipt_date - promised_date) / count(received)` | days |

## Not KPIs

Forecast error (WAPE, bias), the policy recommendation and every scenario result are analytical estimates or simulations and are kept in their own tables (`data_origin`).
