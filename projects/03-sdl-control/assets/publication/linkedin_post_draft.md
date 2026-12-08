# LinkedIn post draft, SDL Control (English)

*DRAFT for the owner to edit. Not posted. All numbers are from synthetic demo data.*

---

I built a model to predict which purchase-order lines would arrive late. It scored an AUC of 0.784. The supplier's own track record, with no model at all, scored 0.783.

That result is part of SDL Control, a supply chain control tower I built on synthetic data: 500 suppliers, 3,000 SKUs, 4 distribution centres and 52 weeks of orders, shipments and inventory.

Purchase-order OTIF is 74.0%, and most of the gap is timing: 79.2% of lines arrive on time, while 93.4% arrive in full. Grouping suppliers by how they actually deliver told me more than the model did. The chronically late and erratic ones carry 31.6% of the lines and 68.0% of the late ones.

One category had a 76.4% fill rate while its suppliers delivered normally. Every demand-spike flag in the data fell in that category, so pressing those suppliers would not have helped.

I also simulated disruptions. During a 21-day outage of five suppliers, three extra days of safety stock recovered +2.10 pp of fill rate. I did not model what that stock costs.

In Power BI, every KPI matches an independent Python calculation. Each model is compared with a simple baseline, and each scenario result carries a 95% interval. The data and the "right answers" come from the same generator, so this shows that the methods find the structure I planted, not how they would do on a real supply chain.

Live report (synthetic data): https://app.powerbi.com/view?r=eyJrIjoiNjQ1NzI3OTUtMzk3MS00MjNmLWFiMTMtMjUzYjAzMDI5OWJlIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

#SupplyChain #Procurement #PowerBI #DataAnalytics #SyntheticData

---

*Image: Global Control Tower page (`powerbi/screenshots/02-control-tower.jpg`) or the Home page.*
