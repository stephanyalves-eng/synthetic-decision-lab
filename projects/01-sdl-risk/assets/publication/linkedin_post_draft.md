# LinkedIn post draft, SDL Risk (English)

*DRAFT for the owner to edit. Not posted. All numbers are from synthetic demo data.*

---

I built a supplier risk dashboard, and the part I'm proudest of is that I can explain every score.

SDL Risk is a portfolio project: 2,000 synthetic suppliers, two years of monthly history, one 0 to 100 risk score. Each score is the sum of five parts (findings, due diligence, audits and remediation, operations, country and category), and every supplier carries reason codes that say why.

What the demo data shows:
- 11.2% of suppliers sit in High or Critical.
- Open critical findings went from 25 to 59 in two years.
- 10% of suppliers hold 54% of the risk-weighted spend.

How I checked it: every KPI in Power BI matches an independent Python calculation across 24 months, and the data comes from a seed, so anyone can reproduce it.

What it is not: the weights are my judgment, not fitted to real outcomes, and a high score means "look closer", not "wrongdoing".

Next: checking the 2-point band hysteresis against real outcomes (here it cut band flips from 12.5% to 8.5% a month).

Live report (synthetic data): https://app.powerbi.com/view?r=eyJrIjoiNGZiNjc0MDktMDI1NS00NTU5LWE3OGYtZjUyYjI5ZDBhODc3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

#ProcurementAnalytics #SupplierRisk #PowerBI #DataAnalytics #Compliance #SyntheticData

---

*Image: Home page of the report (retake the screenshot after the final layout is approved).*
