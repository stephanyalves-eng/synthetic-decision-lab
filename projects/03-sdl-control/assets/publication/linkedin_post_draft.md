# LinkedIn post draft, SDL Control (English)

*DRAFT for the owner to edit. Not posted. All numbers are from synthetic demo data.*

---

When OTIF is low, the first instinct is to build a model that predicts late deliveries. In my latest portfolio project, the model tied with the supplier's own track record.

SDL Control is a supply chain control tower built on a simulated network: 500 suppliers, 3,000 SKUs, 4 distribution centres and 52 weeks of orders, shipments and inventory.

What the demo data shows:
- Purchase-order OTIF is 74.0%, and most of the miss is lateness, not short shipments.
- Suppliers segmented by behaviour: chronically late and erratic ones carry 31.6% of the lines but 68.0% of the late ones.
- One category has a 76.4% fill rate while its suppliers deliver normally. The cause is demand spikes, not supply.
- In the simulation, three extra days of safety stock recover +2.10 pp of fill rate during a supplier outage. The cost of that stock is not modelled.

How I checked it: every KPI in Power BI matches an independent Python calculation. Every model was compared with a simple baseline, and every scenario difference carries a confidence interval.

What it is not: the "right answer" comes from the same generator that made the data. Nothing here is a forecast for a real supply chain.

Live report (synthetic data): https://app.powerbi.com/view?r=eyJrIjoiNjQ1NzI3OTUtMzk3MS00MjNmLWFiMTMtMjUzYjAzMDI5OWJlIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

#SupplyChain #Procurement #PowerBI #DataAnalytics #SyntheticData

---

*Image: Global Control Tower page (`powerbi/screenshots/02-control-tower.jpg`) or the Home page.*
