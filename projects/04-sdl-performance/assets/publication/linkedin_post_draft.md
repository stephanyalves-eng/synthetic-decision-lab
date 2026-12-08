# LinkedIn post draft, SDL Performance (English)

*DRAFT for the owner to edit. Not posted. All numbers are from synthetic demo data.*

---

A company misses its EBITDA budget three years in a row. Is it price, cost, or the budget itself?

I built SDL Performance to answer that on synthetic data: 5 business units, 80 products, 4 customer segments and three years of ledger, budget and reforecasts.

Revenue grew from 86.75 M to 88.89 M, yet the EBITDA margin fell from 15.1% to 13.9%. Over three years EBITDA was -5.44 M against budget. Splitting that variance into price, volume, mix and cost showed volume behind 88.6% of it, and the units with the most optimistic plans missed the most.

So the first suspect is the budget, not the market.

I also built a driver-based forecast. At product level it beat the company budget (WAPE 8.4% against 10.3%). At business-unit level, three months ahead, the budget won. I report both.

For FY2026 I simulated cost and price scenarios: a 10% input-cost rise takes 3.76 M off EBITDA, and a 3% price increase on top recovers 1.30 M of it.

In Power BI, every KPI matches an independent Python calculation. The data and the "right answers" come from the same generator, so this shows the methods find the structure I planted, not how they would do on a real company.

Live report (synthetic data): https://app.powerbi.com/view?r=eyJrIjoiZmI3NDA5N2EtMDk3Yy00M2JjLThhZGUtNjI1OWQ1NjI1NWM1IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

#FinancialPlanning #FPandA #PowerBI #DataAnalytics #SyntheticData

---

*Image: Executive Financial Overview page (`powerbi/screenshots/02-executive-overview.jpg`) or the Home page.*
