# Case study: SDL Performance, financial performance and profitability

*DRAFT, not published. Synthetic data throughout; the company is simulated, not a real business. Money is in currency units (CU).*

**Live report:** [Power BI, public link](https://app.powerbi.com/view?r=eyJrIjoiZmI3NDA5N2EtMDk3Yy00M2JjLThhZGUtNjI1OWQ1NjI1NWM1IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) (synthetic data).

## The problem

A finance team sees EBITDA below budget every year and a margin that falls while revenue grows. Is the miss price, volume, cost or the budget itself? What would an input-cost rise do to next year, and how much of it could a price increase recover?

## What I built

- **A simulated company:** 5 business units and a corporate center, 80 products, 4 customer segments, a 16-account chart of accounts, 36 months of invoices, cost documents, a general ledger, a budget and three reforecasts a year. Hidden in the simulation: a planning bias per unit and year, product price elasticities, and planted events (input-cost shocks, price wars, volume losses, one-off expenses). The quality checks run 154 tests with no errors, and the ledger reconciles to the cent.
- **Twenty-seven KPIs** with written definitions and a sign convention, from net revenue to EBIT, contribution margin, break-even, margin of safety, operating leverage, budget and forecast variances and price-volume-mix. Each is computed in one Python registry and tested against hand-computed examples.
- **Analytics, each checked against a baseline:**
  - price elasticity by segment, with the list price as instrument, against least squares;
  - a driver forecast of revenue, against the company budget and a seasonal naive forecast, on a chronological split;
  - an exact attribution of the EBITDA variance into volume, mix, price, variable cost, new and lost products and fixed costs.
- **FY2026 scenarios:** input cost, freight, price and volume shocks, with 200 paired replications and 95% intervals.
- **A Power BI report** generated from specifications: star schema, 75 DAX measures, seven pages plus Home, on my design system.

## How I checked it

- In Power BI, all 27 KPI measures match the Python reference by year, month, business unit and segment, and the forecast-error measures by horizon. The largest difference was 5e-7.
- The hidden truth is used only to score the analytics, never as an input. The forecast is evaluated on a later year than it was fitted on.
- I opened every page in Power BI Desktop. That found five defects the 58 specification tests passed over, such as a cut-off footer, 36 unreadable month labels and raw codes shown as labels.

## What it shows (demo data)

- **The trend:** net revenue grew from 86.75 M to 88.89 M, but EBITDA fell from 13.09 M to 12.33 M and the margin from 15.1% to 13.9%. Break-even revenue rose from 54.38 M to 58.26 M.
- **The miss:** EBITDA was -5.44 M against budget over three years, and volume explains 88.6% of it. Units with more optimistic plans missed more (Spearman -0.76, n = 15).
- **The attribution works in the simulation:** it shows 9 of 9 planted events in their matching component.
- **The forecast:** the driver forecast beats the budget at product level (WAPE 8.4% against 10.3%), but the budget wins at unit level three months ahead (3.6% against 4.0%).
- **FY2026:** a 10% input-cost rise costs -3.76 M of EBITDA. A 3% price increase on top recovers 1.30 M of it.

Details: `reports/executive/executive_summary.md` and the A3 report.

## What I would not claim

- The attribution is an accounting split, not proof of cause, and the planning-bias link rests on 15 points.
- One of the four segment elasticities misses the truth (Distributors, -1.74 against -1.24), and the price scenarios depend on those estimates.
- The "right answers" come from the same generator, so agreement shows the methods recover planted structure, not that they work on a real company.
- Scenario sizes are assumptions, with no capacity limit or competitor reaction.

## What I learned

- Splitting a variance into price, volume and mix pointed at the budget faster than any model did.
- Least squares on realized prices understated price sensitivity in every segment; an instrument fixed most of it.
- A forecast can win at one level and lose at another; both results belong in the report.
- Looking at the report on screen still finds what specification tests cannot.
