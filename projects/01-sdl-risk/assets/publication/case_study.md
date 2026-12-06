# Case study: SDL Risk, supplier risk and compliance intelligence

*DRAFT, not published. Synthetic data throughout; no real company or supplier.*

**Live report:** [Power BI, public link](https://app.powerbi.com/view?r=eyJrIjoiNGZiNjc0MDktMDI1NS00NTU5LWE3OGYtZjUyYjI5ZDBhODc3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9) (synthetic data).

## The problem

A procurement and compliance team has thousands of suppliers and limited time. Which ones need due diligence, an audit or a corrective-action follow-up first, and is the overall picture improving?

## What I built

- **A synthetic supply base** (2,000 suppliers, 100,000 purchase orders, 12,000 findings, 7,500 audits, 24 months) generated from a seed so every run is reproducible, with a 12-month burn-in so the first month does not start from an empty backlog.
- **An explainable risk score** (0 to 100). Five dimensions (findings, due diligence, audit and remediation, operations, inherent country and category risk) add up exactly to the score, and each supplier carries reason codes that say why. Spend is deliberately kept out of the score and combined afterwards as risk-weighted exposure.
- **Ten KPIs** with a written definition, grain and test each.
- **A Power BI report** (star schema, 38 DAX measures, seven pages) built from a page specification, so layout is repeatable.

## How I checked it

- Every KPI in Power BI matches the Python reference for 24 months (largest difference 6e-7).
- Hand-computed fixtures for the score; tests that adding risk never lowers a score.
- Data quality: 69 checks, no errors. Calibration: 18 of 18 target ranges met (ranges proposed by me as plausibility checks, not benchmarks).
- Ground-truth labels never enter the score; the hidden supplier profile is only used to confirm scores follow it.
- Keyboard and Tab order tested in Power BI Desktop and in the Power BI service.

## What it shows (demo data, Dec 2025)

Average risk score 23.1; 11.2% of suppliers High or Critical; 9.6% overdue on due diligence; 59 open critical findings (25 two years earlier); USD 65.4 M risk-weighted exposure, with 10% of suppliers holding 54% of it. Details: `reports/executive/executive_summary.md`.

## What I would not claim

The weights and band cut-offs are my judgment, not fitted to real outcomes; the data is generated so the score is self-consistent, which is not validation. A band hysteresis (2 points) cut month-to-month band changes from 12.5% to 8.5%; much of the rest is real movement. The phone layouts were checked only in Power BI Desktop's phone view. A score points to where to look; it is not a finding of wrongdoing.

## What I learned

- A score people can interrogate (reason codes) is worth more than a clever one.
- Testing a dashboard against an independent calculation caught more than looking at it.
- A Power BI project file holds no data, so the "open and refresh" step belongs in the README.
