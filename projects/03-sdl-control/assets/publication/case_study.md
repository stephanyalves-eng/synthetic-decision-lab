# Case study: SDL Control, supply chain control tower

*DRAFT, not published. Synthetic data throughout; the supply network is simulated, not a real company.*

**Live report:** [Power BI, public link](https://app.powerbi.com/view?r=eyJrIjoiNjQ1NzI3OTUtMzk3MS00MjNmLWFiMTMtMjUzYjAzMDI5OWJlIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) (synthetic data; may lag the repository until republished).

## The problem

A supply planner sees OTIF and fill rate below target. Is the cause a few suppliers, one distribution centre or the whole network? Which disruptions would hurt most, and what would extra safety stock buy, with the uncertainty stated?

## What I built

- **A simulated supply network:** 500 suppliers, 3,000 SKUs, 4 distribution centres, 52 weeks. It holds purchase orders, shipments with milestones, customer orders and weekly inventory. Supplier behaviour comes from four hidden profiles that the analysis never sees. Planted disruptions are outages, lane congestion and demand spikes. The quality checks run 118 tests with no errors.
- **Twenty-one KPIs** with written definitions: OTIF, on-time, in-full, lead time and its variability, fill rate, backorders, days of supply, turnover, stockout rate, forecast accuracy and others. Each is computed in one Python registry and tested.
- **Analytics, each checked against a baseline:**
  - supplier segmentation from observed behaviour;
  - a late-delivery model;
  - an exception detector;
  - demand forecasts on a chronological split;
  - a calibrated stockout risk.
- **Five disruption scenarios and a baseline**, simulated with paired replications and 95% intervals.
- **A Power BI report** generated from specifications: star schema, 60 DAX measures, seven pages plus Home, with phone layouts.

## How I checked it

- In Power BI, all 21 KPI measures match the Python reference for the network, each month, each DC, each category and a sample of suppliers. The largest difference was 5e-7.
- Ground-truth labels are used only to score the analytics, never as an input. Forecasts and risk are evaluated on later weeks than they were fitted on.
- The report was opened and inspected in Power BI Desktop, including the phone layouts in its mobile preview. Running it found defects the tests could not: blank month labels and an unlabelled supplier group.

## What it shows (demo data)

- **OTIF:** purchase-order OTIF is 74.0%, and most of the miss is lateness (on-time 79.2%, in-full 93.4%).
- **Suppliers:** chronically late and erratic suppliers, an estimated segment, carry 31.6% of the lines but 68.0% of the late ones.
- **DCs:** they differ by only 3.4 points of OTIF, so this is a supplier problem, not a DC problem.
- **Category 8:** its fill rate is 76.4%, against 94.4% to 95.8% for the other categories, while its supplier OTIF is normal. All 6 demand-spike flags fall in that category, so the loss comes from demand.
- **Scenarios:** a 21-day outage of the five suppliers with most SKUs costs 0.89 points of fill rate. Three extra days of safety stock recover +2.10 pp (95% interval +1.56 to +2.64) at +2.90 d of supply, a cost the model does not price.

Details: `reports/executive/executive_summary.md` and the A3 report.

## What I would not claim

- My late-delivery model does not beat a supplier's own history (AUC 0.784 against 0.783), so I recommend not using it.
- The stockout risk ranks no better than plain days of supply; what it adds is calibration.
- The "right answer" for segments and flags comes from the same generator, so agreement shows the methods recover planted structure, not that they work on a real supplier base.
- Scenario sizes are assumptions, the scenarios ran on a reduced network with 4 replications, and no cost is modelled.

## What I learned

- Splitting OTIF into on-time and in-full, then by supplier segment, located the problem faster than any model did.
- A fill-rate drop is not always a supplier problem. Reading supplier OTIF next to fill rate by category separated the two.
- A model that ties with a simple baseline is a result worth reporting, not a failure to hide.
- Opening the report on screen found errors that 54 specification tests passed over.
