# SDL Control: OTIF, fill rate and backorder definition sheet

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

**Status: definitions agreed before any code (CTRL-15).** Every KPI in `kpi_catalog.md`, every DuckDB query, every DAX measure and every scenario output must use exactly these definitions. A change here is a change to the model version and needs an entry in DECISIONS.md.

Conventions: dates are calendar days (no time of day); quantities are units; rates are fractions (0 to 1); parameters in `config.yaml` under `kpi`. **Every aggregate is a ratio of sums over the chosen grain, never an average of ratios.** A KPI has two sides: **inbound** (suppliers to distribution centers, measured on purchase order lines) and **outbound** (distribution centers to customers, measured on sales order lines). OTIF is inbound only; fill rate and backorder are outbound only. The two are never mixed in one number.

## 1. Grains and attribution

| Term | Definition |
|---|---|
| PO line | The atomic inbound record: one SKU on one purchase order, with `ordered_qty`, `promised_date`, `received_qty` and `received_date`. |
| PO (order) | A purchase order: its lines. Each PO ships in one shipment in model v1 (no split shipments), so all its lines share one arrival date. |
| Sales order line | The atomic outbound record: one SKU on one customer order, with `ordered_qty`, `requested_date`, `filled_qty_first_pass`, `backordered_qty`, `cancelled_qty`. |
| Attribution date | Inbound KPIs are attributed to the **promised date** of the line; outbound KPIs to the **requested date**. A period contains the lines whose attribution date falls in it. |
| In-scope line | An inbound line whose **promised date falls inside the window** (`in_scope` in the curated table). Lines promised before the window start (pipeline from the warm-up) or after its end are excluded: after the end they are open, neither on time nor late yet. An in-scope line not received by the window end counts as not on time and not in full (received_qty is 0). The first month, 2024-12, holds only 2 days (the window starts on 2024-12-30). |

## 2. Inbound (supplier) KPIs

| KPI | Definition |
|---|---|
| **On-Time line** | `received_date <= promised_date + on_time_tolerance_days` (default tolerance 0). Early receipts are on time; early receipts more than 7 days ahead are reported separately as "early" and are not penalized in v1. |
| **In-Full line** | `received_qty >= ordered_qty x (1 - in_full_tolerance)` (default tolerance 0). `received_qty` is accepted quantity (after damage and short shipment). Over-delivery counts as in full. |
| **OTIF (line level)** | Closed lines that are On-Time **and** In-Full / closed lines. This is the headline OTIF. |
| **OTIF (order level)** | POs where **every** line is On-Time and In-Full / closed POs. Reported next to the line value, never instead of it. Order-level OTIF is usually below line-level OTIF because multi-line POs fail more easily, but it is not a bound (a mix of many single-line POs and a few large late POs can reverse it). |
| **On-Time Delivery** | On-Time lines / closed lines. Order-level companion: POs whose shipment arrived on time. |
| **In-Full Delivery** | In-Full lines / closed lines. Unit companion: sum of min(received_qty, ordered_qty) / sum of ordered_qty ("quantity fill from suppliers"). |
| **Supplier Lead Time** | `received_date - po_date` in days, per PO line. Mean of closed and received lines; the P90 is reported next to it. Promised lead time is `promised_date - po_date`; **lead time gap** = actual minus promised. Lines never received have no lead time (they count in OTIF but not here). |
| **Lead Time Variability** | Coefficient of variation (standard deviation / mean) of actual lead time per supplier over received lines, for suppliers with at least `lead_time_min_orders` (default 10) received lines, using the sample standard deviation (n - 1). The portfolio value is the line-weighted mean of supplier values (not the CV of all lines pooled, which would mix real differences between suppliers into "variability"). |

Worked example (one supplier, four closed lines, tolerance 0): promised 10th, 10th, 12th, 15th; received 10th (full), 11th (full), 12th (80% of the quantity), 14th (full). On time: yes, no, yes, yes (3 of 4 = 0.75). In full: yes, yes, no, yes (0.75). OTIF: lines 1 and 4 only (0.50). If lines 1 and 2 are one PO and lines 3 and 4 another, order-level OTIF is 0 of 2.

## 3. Outbound (customer) KPIs

| KPI | Definition |
|---|---|
| **Fill Rate (unit)** | Sum of `filled_qty_first_pass` / sum of `ordered_qty`. "First pass" means filled from on-hand stock on the order date. This is the headline fill rate. |
| **Fill Rate (line)** | Sales order lines with `filled_qty_first_pass = ordered_qty` / lines. |
| **Perfect Order Rate (order level)** | Sales orders where every line is filled first pass / orders. Companion; not ordered against the line value (it depends on lines per order). |
| **Backorder Rate** | Sum of `backordered_qty` / sum of `ordered_qty`. Backordered quantity is the first-pass shortfall that the customer keeps waiting for. **Fill rate + backorder rate + cancelled rate = 1** (a tested identity; cancelled qty is the shortfall the customer abandoned, a lost sale). |
| **Open backorder** | Backordered quantity not cleared at a date (point in time, not a rate). Backorder age = clearance date minus requested date. |

Worked example: a sales order with two lines, ordered 100 and 50. Line 1 is filled 100 (first pass). Line 2 is filled 30, backordered 20, none cancelled. Unit fill rate = 130 / 150 = 0.867; line fill rate = 1 of 2; order perfect = 0 of 1; backorder rate = 20 / 150 = 0.133.

## 4. Inventory KPIs

Inventory is measured per SKU and DC from the weekly snapshot (end of week, Sunday) and the movement ledger. Value = `on_hand_qty x unit_cost`.

| KPI | Definition |
|---|---|
| **Days of Supply** | `on_hand_qty / average daily demand over the trailing dos_trailing_days (28)`. Demand = ordered quantity (not only filled, so a stockout does not hide demand). Undefined (null) when trailing demand is 0. Aggregate = sum of on-hand / sum of average daily demand (ratio of sums). Uses observed demand only, never a forecast. |
| **Inventory Turnover** | Cost of goods sold / average inventory value, annualized: `COGS x (365 / days in period) / average value`. COGS = filled quantity (first pass and cleared backorders) x unit cost. Average value = mean of the weekly snapshot values inside the period. |
| **Stockout** (fact) | A SKU-DC-day with `on_hand = 0` at close and unmet demand that day. **Stockout Rate** = stockout SKU-days / SKU-days in the period. |
| **Stockout Risk** (estimate, implemented in M4) | For a SKU-DC at origin date t: the probability that demand over the next `stockout_horizon_days` (14) exceeds `on_hand + inbound expected within the horizon`, assuming normally distributed demand with mean and standard deviation estimated from the trailing 28 days **at t** (nothing after t). Inbound counts a PO line at its promised date shifted by the supplier's historical mean delay observed up to t. Tagged `data_origin = analytical_estimate`. **It is a simulated probability, not a validated risk probability** (CLAUDE.md rule 6); it is judged against the Stockout fact in M4, never trusted on its own. |

## 5. Forecast KPIs

| KPI | Definition |
|---|---|
| **Forecast Accuracy** | `1 - WAPE`, with `WAPE = sum(abs(actual - forecast)) / sum(actual)` over SKU-week rows of the **test period** (last `test_weeks`), ratio of sums. At small grains it can be negative; it is reported at DC, category and total level, not clipped to 0 silently. |
| **Forecast Bias** | `sum(forecast - actual) / sum(actual)`; positive means over-forecast. |
| Rules (implemented in M4) | The split is chronological. A forecast for week w uses only data from weeks up to the origin (strictly before w); forecasts are made 1 to `horizon_weeks` ahead. The actual used is unconstrained demand (`ordered_qty`), never filled sales. The baseline (seasonal naive or moving average, chosen in M4) must be reported next to every candidate. |

## 6. Shipment and logistics terms

| Term | Definition |
|---|---|
| Planned arrival | ETA fixed at departure: `departure_date + planned_transit_days`. |
| **Shipment delay** | `actual_arrival_date - planned_arrival_date` (days, negative is early). A shipment is **delayed** when delay > 1 day. Received date = arrival date + dock lag (0 or 1 day), so lead time includes dock lag. |
| Supplier-side delay | `departure_date - ready_date` where `ready_date` is the supplier's promised ship date. Late arrival against the **promised date** can come from supplier-side delay, transit delay, or both; the data keeps them separate so exception analysis can name the source. |
| **Logistics exception** | A shipment event of type `delay`, `customs_hold`, `damage` or `reroute`. Counted per shipment, not per event. A delay exception is only recorded when the delay exceeds 1 day. |

## 7. Causal chain (rules, applied before noise)

1. A PO is placed when projected stock falls to the reorder point (a function of demand and the **assumed** supplier lead time).
2. The supplier's profile decides ship delay and short shipments; the lane and any disruption decide transit delay. Arrival, then dock lag, gives the received date.
3. On-hand rises only on the received date, by `received_qty`. **A delayed shipment therefore delays availability.**
4. Customer demand is served from on-hand. When on-hand is lower than demand, the shortfall is a backorder (or, after a patience limit, a cancellation).
5. Backorders lower fill rate; low on-hand against trailing demand lowers Days of Supply and raises Stockout Risk and the stockout rate.

The first-pass fill rate, stockouts and Days of Supply are **consequences of the shipment delays**, not independent random draws. A test in M2 checks the direction of every link (more delay, lower on-hand, more backorders).

## 8. Version

Model version 1.0 (2026-12-07). Known simplifications: one shipment per PO; no rework or return flow; no transport capacity; no cost of delay or holding; unit cost per SKU is constant; no multi-echelon transfers between DCs; lost sales are a cancel-after-patience rule, not a customer behaviour model. Recorded again in `assumptions.md`.
