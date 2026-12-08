# LinkedIn post draft, SDL Integrity (English)

*DRAFT for the owner to edit. Not posted. All numbers are from synthetic demo data.*

---

An investigation team picks its cases from audit samples and tips. Twelve detection rules flag invoices every day. Nobody connects the two.

I built SDL Integrity to see what that costs, on synthetic procure-to-pay data: 252,129 invoices, two years, and schemes I planted myself (duplicates, ghost vendors, bank diversions, overbilling).

The rules flagged 5.4% of invoices. Only 16.8% of the cases looked at one of them, yet those cases ended with a finding in 71.1% of cases, against 10.5% for the rest.

Then I tested the rules against an Isolation Forest on later months. The rules won on precision and recall (23.3% and 87.3%), but the model caught 100.0% of ghost-vendor invoices, where the rules caught 58.8%. Overbilling beat both.

In a simulated investigation queue, working the rule alerts by severity found 78.2% of the money at risk. The model alone found 61.5%.

An alert is a suspicion, not fraud, and the schemes and the rules have the same author, so these numbers are an upper bound on what rules could do on a real ledger.

Live report (synthetic data): https://app.powerbi.com/view?r=eyJrIjoiNzIzYjJiMGMtZDc5Ny00YmM4LThmOGEtYjkyYmU5YTJkYWUwIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

#InternalControl #FraudDetection #ProcureToPay #PowerBI #SyntheticData

---

*Image: Fraud Risk Overview page (`powerbi/screenshots/02-fraud-risk-overview.jpg`) or the Home page.*
