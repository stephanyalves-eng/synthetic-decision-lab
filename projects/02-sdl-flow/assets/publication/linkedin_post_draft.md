# LinkedIn post draft, SDL Flow (English)

*DRAFT for the owner to edit. Not posted. All numbers are from synthetic demo data.*

---

A factory line can run well and still show a bad OEE. That is what I found when I built a plant simulation and a Power BI report on top of it.

SDL Flow is a portfolio project: a simulated three-line plant, 12 months, 6,000 orders, run minute by minute.

What the demo data shows:
- Plant OEE is 42.4%. Without the time machines spent waiting for work it is 76.4%. The machines are fine; the flow is not.
- Line 3 has the lowest OEE (31.6%), a 47 h lead time and 72% on-time orders. It has one assembler where the other lines have two.
- In the simulation, one more machine at the assembly station cuts lead time by 7.8 h (95% interval 6.5 to 9.1). The same machine at two other stations cannot be told from no change.

How I checked it: every KPI in Power BI matches an independent Python calculation, and every scenario difference carries a confidence interval.

What it is not: the "right answer" comes from the same generator, and a simple utilization rule found the same bottleneck. The flow view adds the explanation, not extra accuracy. Nothing here is a forecast for a real plant.

Live report (synthetic data): https://app.powerbi.com/view?r=eyJrIjoiMjY4Y2M1MjktZDFmNy00MjZmLWEzZjgtNTM2ZWUwYTYxNTY4IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

#OperationsAnalytics #Manufacturing #PowerBI #OEE #DataAnalytics #SyntheticData

---

*Image: Bottleneck Investigation page (`powerbi/screenshots/04-bottleneck-investigation.jpg`) or the Home page.*
