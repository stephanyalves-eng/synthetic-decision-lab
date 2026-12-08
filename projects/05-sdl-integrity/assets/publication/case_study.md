# Case study: SDL Integrity, procure-to-pay fraud and anomaly detection

*DRAFT, not published. Synthetic data throughout; the company, its suppliers and its schemes are simulated. Money is in currency units (CU). An alert is a suspicion, not a finding of fraud.*

**Live report:** [Power BI, public link](https://app.powerbi.com/view?r=eyJrIjoiNzIzYjJiMGMtZDc5Ny00YmM4LThmOGEtYjkyYmU5YTJkYWUwIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) (synthetic data).

## The problem

An internal-control team opens investigation cases from audit samples and hotline tips. Twelve detection rules raise alerts on invoices and payments, but nobody uses them to choose cases. Do the alerts point at real problems? Would an anomaly model find what the rules miss? With a fixed team, which queue finds the most money at risk?

## What I built

- **A simulated procure-to-pay process:** 2,015 suppliers, 80,437 purchase orders, 252,129 invoices, goods receipts, approvals, vendor bank changes and payment runs over 2024 and 2025, plus 1,194 investigation cases with their outcomes. Hidden in it: 2,404 injected schemes in 9 classes (duplicates, ghost vendors, bank diversions, overbilling, split purchases and others), kept in a separate ground-truth table. The quality checks run 109 tests with no errors.
- **A rule set with traceable alerts:** R01 to R12 in DuckDB SQL, each using only what was known on its alert date.
- **Twenty-one KPIs** with written definitions, from alert rate and unmatched invoice value to resolution time, case finding rate and model precision and recall, computed in one Python registry.
- **Detection, checked against baselines:** an Isolation Forest fitted on 2024 without labels, against the rules, a random pick and the largest amounts, on later months (chronological split), with precision, recall, false positive rate and exposure capture.
- **A triage simulation:** five investigation queues replayed over the test months, 200 paired replications with 95% intervals.
- **A Power BI report** generated from specifications: 21 tables, 66 DAX measures, seven pages plus Home with phone layouts, on my design system.

## How I checked it

- In Power BI, the KPI measures match the Python reference by year, month, the test window, spend category and method; counts and money exactly, ratios within 5e-7. Row counts match for every loaded table.
- The scheme labels score the methods and are never a model input (a leakage guard fails on a planted label); every rule and feature uses only earlier information.
- I opened every page in Power BI Desktop. That found defects the specification tests passed over: a query error on open cases, a DAX measure that broke every query, scrolling bar charts, cut card titles and risk tiers in the wrong order.

## What it shows (demo data)

- **The alerts:** 13,562 of 252,129 invoices (5.4%), worth 83.10 M of 928.54 M.
- **The case log:** only 16.8% of cases concern an alerted invoice. Those end with a finding in 71.1% of cases, the others in 10.5%.
- **Detection on the test months:** the rules reach precision 23.3% and recall 87.3%; the Isolation Forest 16.8% and 53.8%; random picks 1.9% precision. The model flags 100.0% of ghost-vendor invoices, the rules 58.8%. Overbilling stays hard (28.1% recall).
- **Triage:** working the rule alerts by severity finds 78.2% of the test exposure, the model alone 61.5%. Half again as many investigators find 81.4% with the rules and 83.4% with rules and model.

Details: `reports/executive/executive_summary.md` and the A3 report.

## What I would not claim

- None of this is fraud: alerts are suspicions, and the labels are schemes I planted.
- The schemes and the rules have the same author, so rule recall is an upper bound; real schemes adapt to controls.
- The Isolation Forest score is not a probability, and the triage simulation ignores case effort, linked cases and partial recovery.

## What I learned

- A plain rule set ordered by severity was hard to beat; the model earned its place on one pattern, not overall.
- Exposure found and scheme invoices found rank the queues differently; a team should look at both.
- The busiest rule was the least useful for finding money at risk.
- Looking at the report on screen still finds what specification tests cannot.
