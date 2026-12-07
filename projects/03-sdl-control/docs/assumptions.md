# SDL Control: assumptions

_Synthetic data for portfolio demonstration. Nothing here describes a real organization, supplier or customer._

**Status: design assumptions from M1; numeric parameters fixed in M2 (all live in `config.yaml`).** None of the values below is a benchmark; each is a choice of the synthetic world.

## Structure
- 4 distribution centers, fixed in every mode. Every SKU has one home DC and one primary supplier (no multi-sourcing, no inter-DC transfers). Suppliers deliver to the DC of their SKUs; a PO has one supplier and one DC.
- One shipment per PO (no split shipments). Short deliveries show up as `received_qty < ordered_qty`, not as a second shipment.
- Window of 52 whole ISO weeks (2024-12-30 to 2025-12-28) with weekly demand history, preceded by a 90-day warm-up so the window starts in steady state (open warm-up POs enter the tables as pipeline). With only 52 weeks, seasonality cannot be learned with a full cycle: forecasting in M4 compares a seasonal-naive baseline only where it is defined and says so.

## Supplier behaviour (hidden profiles)
- Four profiles with shares `reliable` 60%, `erratic` 15%, `chronically_late` 15%, `short_shipper` 10% (config). The profile sets the ship delay distribution (mean and spread) and the short-shipment probability. Observed lead times, not the profile, are what analyses may use.
- Transit time depends on shipping mode (road, ocean, air) and region; transit delay is a heavier-tailed draw. Dock lag is 0 or 1 day.

## Demand and replenishment
- Weekly demand per SKU follows a level by ABC class, mild seasonality, noise and a few injected spikes. Daily sales orders are drawn so their weekly sum is the demand history.
- Replenishment is a reorder-point policy (reorder point and order-up-to level in days of cover, `dim_sku_dc`) that **assumes the supplier's promised lead time**. Real delays are unknown to the planner, so delayed shipments cause stockouts: the causal chain in `kpi_definitions.md` section 7. The number of POs is calibrated through order cover so the demo reaches about 200,000.
- Unmet demand becomes backorder; after a patience limit (assumed days, per customer segment) the remainder is cancelled (lost).

## Injected disruptions (ground truth in `data/ground_truth`)
- Supplier outage (a supplier ships nothing for days), lane congestion (transit delays on a lane or DC) and demand spike (weeks of elevated demand on a SKU group). Counts in `config.yaml`. They are visible in the data (a test checks this) but are never a feature.

## Scenarios (M4)
- Scenario runs reuse the generator's replenishment engine with parameter overrides and replications; paired draws across scenarios. Outputs carry `data_origin = scenario`. Disruption propagation to fill rate is a **simulation under assumptions**, not a forecast of real events.

## Known simplifications (model v1)
No transport capacity or cost, no holding or stockout cost, no order minimums or price breaks, no returns, one currency, constant unit cost, no supplier capacity limit, no multi-echelon network, customers do not change behavior after a stockout. The simulated stockout risk is not a validated probability.

## Parameter values fixed in M2

- **Suppliers:** 500, profiles assigned by exact shares (300 / 75 / 75 / 50). Delivery behaviour per profile: delayed-departure probability 0.08 / 0.30 / 0.50 / 0.10 (reliable, erratic, chronically late, short shipper), mean delay 1.5 / 4.0 / 3.5 / 1.5 days, transit spread 0.02 / 0.12 / 0.05 / 0.03, short-shipment probability 0.02 / 0.05 / 0.04 / 0.30. Modes road 55%, ocean 30%, air 15% with promised lead times 6 to 14, 28 to 45 and 3 to 6 days. 30% of the lead time is preparation, the promise allows one day of dock lag.
- **SKUs:** 3,000; mean daily demand log-normal (median 6 units); A class = top SKUs up to 80% of volume, B up to 95%. Customer lines arrive as a Poisson process (0.62, 0.23, 0.062 lines per day for A, B, C, times a SKU factor) with a gamma day multiplier, a weekday pattern, a mild category seasonality (amplitude 0.15) and the injected spikes. 4% of SKUs launch inside the window.
- **Policy:** order when inventory position <= s, up to S. s = planned demand x (promised lead time + 4 days + 25% of the lead time) + 3 typical customer lines; S = s + 0.8 days of cover. The planner's demand estimate has a 15% error. Unmet demand is backordered for up to 14 days, then cancelled. Shrink: 0.3% of SKU-days lose about 1% of stock.
- **Disruptions:** 3 supplier outages (10 to 21 days), 2 lane congestions (7 to 14 days, +4 to +10 transit days), 3 demand spikes (14 to 28 days, x1.8 to x3.0 on one category).
- **Exceptions:** customs holds on 5% of ocean and 3% of air shipments (+2 to +6 days), reroutes 1% (+2 to +4 days), damage 1% of shipments (5 to 25% of quantity lost), over-delivery on 1% of lines (+5%).
- **Calibration:** `order_cycle_days`, `lines_per_day` and the safety terms were tuned until the demo volumes matched the spec targets and first-pass fill landed near 92% (see data_dictionary.md, "Volumes"). The demo result is a consequence of these assumptions, not a measurement of anything real: on-time delivery 79%, in-full 93%, OTIF 74% on purchase order lines, first-pass fill 92%.
