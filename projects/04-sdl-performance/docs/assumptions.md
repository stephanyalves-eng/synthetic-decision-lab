# SDL Performance: assumptions

_Synthetic data for portfolio demonstration. Nothing here describes a real organization, product, customer or market._

**Status: design assumptions from M1; numeric parameters fixed in M2 (2026-12-07), all in `config.yaml`.** None of the values below is a benchmark; each is a choice of the synthetic world.

## Structure
- Five operating business units and a Corporate unit, fixed in every mode. Each product belongs to one unit (product shares 25 / 25 / 20 / 15 / 15%); 80 products in demo, at least 2 per unit in any mode.
- Four customer segments (Key Accounts, Distributors, Retail, Online) with different mean discounts and price sensitivity. Every product can be sold to every segment. There is no customer entity below the segment.
- Nineteen cost centers: Manufacturing, Sales and Marketing per operating unit, and Finance, Human Resources, IT and Executive under Corporate. Corporate costs are reported on their own and never allocated to the units in v1, because any allocation key would be an arbitrary choice that changes every unit's EBITDA.
- Sixteen accounts (kpi_definitions.md section 2). Variable costs are known per invoice line; fixed costs come from cost documents. Product and segment profitability therefore stops at contribution margin.
- Three fiscal years equal to calendar years (FY2023 to FY2025), monthly periods. FY2022 is simulated only to build the FY2023 budget and is not published. One currency, CU, no FX.

## Revenue and demand
- Demand per product, segment and month = base level (log-normal across products) x lifecycle (ramp-up after a launch, fade before a discontinuation) x unit seasonality (peak month per unit in config) x a mild trend x `(net price / reference price) ^ elasticity` x noise. Invoice lines split the monthly demand into documents dated on business days.
- Hidden price elasticity per product (negative, roughly -0.5 to -2.0 before the segment factor; Online the most sensitive, Key Accounts the least). Stored only in ground truth.
- List prices change once a year in January by a unit pricing policy (a few percent, with spread across products). Discounts are the segment mean plus line-level noise; price wars add extra discount for one unit and segment for some months.
- About 6 products launch and 4 are discontinued inside the window, so PVM has a real new/lost component.

## Costs
- Material unit cost = standard material cost x the unit's monthly input-cost index (a mean-reverting random walk; injected cost shocks jump it for a few months). Labor and freight per unit drift slowly; the commission rate is fixed per segment.
- Fixed costs follow cost center run-rates: salaries with a yearly increase in January, rent flat, IT and professional services with noise, marketing with the unit's seasonality, travel with noise. Some months carry accruals that reverse in the next month. Depreciation is straight-line per cost center with a step when new assets are added.
- No inventory in v1: units produced equal units sold, so COGS is the variable cost of the units sold plus manufacturing overhead.

## Budget and company forecast
- Budget for year Y is built before Y from year Y-1: volume = Y-1 actual for January to September and the 9+3 reforecast for October to December (the company's outlook, not the real outcome) x (1 + the unit's growth target) x (list price ratio) ^ the planner's assumed elasticity (-1.2) x (1 + the unit's hidden planning bias); list prices are the year's price list (decided before the year); discounts at the segment policy; standard material cost = the unit's January-to-September index of Y-1 x 1.03 (planned inflation); labor at the agreed wage; fixed costs = Y-1 outlook x (1 + planned increase: salaries 5%, depreciation 5%, others 3%), phased flat except marketing (seasonal). FY2022 is planned on its own expected values. The planning bias (between -6% and +8% per unit) is ground truth.
- The company reforecasts quarterly (3+9, 6+6, 9+3): remaining volume = budget x the year-to-date actual/budget ratio of the unit and segment, clipped to 0.7 to 1.3; discount = year-to-date actual rate of the unit and segment; unit costs = the last actual month; fixed costs = budget x the year-to-date ratio of the cost center and account (same clip). A forecast reacts to events that already happened but not to future ones.

## Injected events (ground truth in `data/ground_truth`)
- Input cost shock (2): material index of one unit jumps 12 to 25% for 3 to 6 months.
- Price war (2): one unit x segment gives 4 to 10 points of extra discount for 4 to 8 months.
- Volume loss (2): one unit x segment loses 15 to 35% of volume from a month onward, lasting 6 to 12 months (a lost large customer).
- One-off expense (3): an unbudgeted cost of 0.5 to 1.5 months of a cost center's run-rate in one month (e.g. a settlement on account 6700).
- Misclassified posting (4): 5 to 20 cost documents posted to a wrong but allowed account; totals unchanged.
They are visible in the data (a test in M2 checks this) but are never a feature. The counts are the same in every mode.

## Forecasting and scenarios (M4)
- Driver-based forecast: volume x price x unit cost drivers, with elasticities estimated from the training years only, against seasonal-naive and budget baselines on FY2025 (chronological split, origins month by month, horizons 1 to 3 months).
- Scenarios re-run the driver model for FY2026 with paired replications (common random numbers) and report scenario minus baseline with 95% intervals. They use estimated elasticities, never the hidden ones. A scenario is a **simulation under assumptions**, not a forecast of real events.
- Fixed in M4 (2026-12-08; details in docs/model_card.md): the elasticity is one per segment, estimated on products with no launch or discontinuation in the window, with the list price as instrument. The forecast takes discount and unit variable cost from the cell's last three months and clips the underlying growth to [0.7, 1.3]. The list price of the target year is treated as known at the origin (it is set before the year), and so are launch and discontinuation months. FY2026 scenarios: list prices rise by each unit's mean January increase of FY2023 to FY2025; the material index follows a random walk with the unit's historical drift and spread; labor and freight per unit rise by their FY2025 change; fixed costs carry FY2025 over with each account's last change and are not random; volume noise has a cell term (0.21 on the log scale) and a unit x month term (0.06), measured on the FY2025 one-month-ahead forecast errors. Scenario factors are in `config.yaml`.

## Parameter values fixed in M2

- **Products:** 80 (20, 20, 16, 12, 12 per unit). Monthly base demand log-normal (median 1,500 units over all segments, spread 0.8), segment volume shares 35 / 30 / 25 / 10%, seasonality amplitude 0.15 around each unit's peak month, unit demand trend drawn from N(4%, 2%) per year, month noise 10% (log-normal) before a Poisson draw. Launch ramp time constant 4 months; discontinued products fade to 30% over their last 6 months.
- **Prices:** FY2022 list prices log-normal (median 40 CU, spread 0.6); January increases by unit 4 / 3 / 5 / 6 / 2% with a 3% spread across products. Hidden base elasticity uniform in [-2.0, -0.5], times the segment factor 0.8 / 1.0 / 1.2 / 1.4. Mean discounts 12 / 15 / 6 / 3% with 2 points of line noise.
- **Variable costs:** material 30 to 45%, labor 8 to 15% and freight 2 to 5% of the FY2022 list price. Material index per unit: 3% yearly drift plus AR(1) noise (0.8, 2%); freight index AR(1) (0.7, 1.5%); both average 1 in FY2022. Wages +5% every January with 2% monthly noise. Commission 2 / 3 / 4 / 1% of net revenue by segment.
- **Fixed costs:** run-rates as shares of expected FY2022 net revenue (config `fixed_costs`), which gives fixed cash costs of about a quarter of revenue. Salaries +4 to 6%, other cash accounts +1 to 5%, depreciation +0 to 10% every January; vendor accounts vary 5% a month, payroll 1%. 15% of vendor cost center-account-months book an accrual of 20 to 40% of the month, invoiced and reversed the next month.
- **Events (demo draw):** two input-cost shocks (+15% and +21% for 3 months), two price wars (+10 and +6 points of discount for 6 months), two volume losses (-29% for 11 months and -19% for 6 months, both in Agro Inputs), three one-off expenses (0.96 to 1.39 months of the cost center's run-rate), four misclassifications (41 documents).
- **Calibration:** the invoice line size and the vendor invoice counts are solved from the targets; first draft parameters gave two changes before the numbers were accepted: the planning bias range was moved from [-3%, +10%] to [-6%, +8%] and the planner's elasticity from -1.0 to -1.2, and a 3% planned material inflation was added, because in the first draft almost every unit missed its EBITDA budget every year, by up to 40%, for reasons built into the planner rather than into the business (optimism in most draws, no inflation in standard costs). The demo result is still a consequence of the assumptions and the draw: net revenue 86.8, 87.8 and 88.9 million CU in FY2023 to FY2025, contribution margin 40.3 to 40.5%, EBITDA margin 15.1%, 14.6% and 13.9%; net revenue 4.2%, 4.6% and 1.6% below budget and EBITDA 12.4%, 15.1% and 9.6% below budget (the drawn planning biases are mostly positive).

## Known simplifications (model v1)
Profit and loss only (no balance sheet, cash flow, working capital or capex cash); one currency; no taxes, interest or items below EBIT; no returns, credit notes or bad debt; no inventory or production variances beyond material cost; no allocation of fixed or corporate costs; no customer below the segment; one price list per product and year. Simulated elasticities and probabilities are not validated estimates of any real market.
