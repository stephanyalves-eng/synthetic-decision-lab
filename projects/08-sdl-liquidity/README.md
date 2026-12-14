# SDL Liquidity: Cash Flow & Liquidity Stress Testing

Part of SIGNAL & STRUCTURE | Synthetic Decision Lab (project 8, seed 20260108). **Synthetic data only.** The forecast is an analytical estimate; every stress-test result is a simulation, not a forecast and not a validated risk probability. A funding gap is a shortfall against the minimum cash policy, not a loss.

Question: will cash hold if customers pay later?

Published report (Publish to web, owner, synthetic data): https://app.powerbi.com/view?r=eyJrIjoiMjI1MmFmZmYtYjEwNi00NGVhLWFiYTEtMjdkYTM3NmY1MjM3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

## Result at a glance

![Bar chart of the mean lowest cash over the next 13 weeks for the baseline, five stress scenarios and four levers, from 6.88 million CU at baseline to minus 5.91 million in the severe scenario, with the forecast backtest error and the closing cash.](assets/readme/result-card.png)

**Challenge.** Will cash hold if customers pay later?

**Solution.** A thirteen week cash forecast built from the invoice ledger (backtest error 4.5% against 13.3% and 10.4% for two baselines), 25 KPIs, and Monte Carlo stress tests with common random numbers: scenarios S0 to S5 and levers L1 to L4.

![Animated preview of SDL Liquidity with the main figures highlighted.](../../docs/media/video/gifs/08-sdl-liquidity-preview.gif)

## Headline numbers (demo build; generated in [reports/executive/executive_summary.md](reports/executive/executive_summary.md))

- Closing cash 8,219,773 CU at the end of 2025, 2.4 weeks of cash cover, no revolver drawn; minimum cash policy 3,367,930 CU; undrawn revolver about 18 million CU. DSO 62.9 days, DPO 46.4 days, 21.0% of receivables overdue.
- Thirteen-week forecast from the invoice ledger: backtest error 4.5% against 13.3% for a 13-week average and 10.4% for last year's week; lowest forecast closing cash 6,962,009 CU, no funding gap.
- Stress tests (400 paired replications): customers paying 10 days later cut the mean lowest cash from 6,878,355 CU to 1,910,352 CU (breach in 95.2% of replications, a simulated frequency). The severe combined scenario S5 has a mean funding gap of 9,281,922 CU; all three levers together cut it to 4,153,219 CU.

## What is here

| Path | What |
|---|---|
| `src/generation` | Generator (customers, suppliers, invoices, payroll, debt, bank balances), data contracts, build entry point |
| `sql/`, `src/transformations` | DuckDB curated layer |
| `src/analytics` | 25 KPIs, 13-week ledger forecast with backtest, evaluation, executive summary builder |
| `src/simulation` | Monte Carlo engine with common random numbers, scenarios S0 to S5, levers L1 to L4, sensitivity sweeps |
| `powerbi/` | Generated Power BI project (six pages plus Home), parity queries, see [powerbi/README.md](powerbi/README.md) |
| `docs/` | Architecture, assumptions, data dictionary, KPI catalog and definitions, model card |
| `reports/executive`, `assets/publication` | Executive summary, A3 report, case study and LinkedIn post draft (drafts, not published) |

## Run

```powershell
.\.venv\Scripts\python.exe projects\08-sdl-liquidity\src\generation\build_dataset.py --env demo
.\.venv\Scripts\python.exe projects\08-sdl-liquidity\src\analytics\build_executive_summary.py --env demo
.\.venv\Scripts\python.exe -m pytest tests -k liq
```

## Screenshots (Power BI Desktop, desktop layout, demo data)

![Home](powerbi/screenshots/home.jpg) ![Treasury Overview](powerbi/screenshots/treasury-overview.jpg)
![Thirteen-Week Cash Forecast](powerbi/screenshots/thirteen-week-cash-forecast.jpg) ![Receivables and Payables](powerbi/screenshots/receivables-payables.jpg)
![Liquidity Stress Testing](powerbi/screenshots/liquidity-stress-testing.jpg) ![Scenario Comparison](powerbi/screenshots/scenario-comparison.jpg)
![Methodology](powerbi/screenshots/methodology-definitions.jpg)

## Status and limits

The published report was opened in the browser on 2026-12-13: all seven pages render with data and the card values equal the Desktop ones. It was published before the Home cover image was added; the owner then republished it and sent a screenshot of the published Home showing the cover image (not re-opened by me after the republish).

DAX parity on all 25 KPIs was run in Power BI Desktop for six groupings (year, month, all data, segment, region, category): the largest difference is 5.7e-07. All seven pages were opened with data and inspected on the desktop layout; five defects found were fixed and re-inspected (`powerbi/validation/VALIDATION_LOG.md`). **Not verified: the phone layouts beyond the first screen of one page, slicer dropdowns and tooltips used by hand, a screen reader, the stress data scale in Desktop.** CI has not run (needs a push). One seed and one synthetic world; the funding gap is not capped by the revolver; minimum cash is over weekly closings; a revenue shock moves ending cash but not the 13-week minimum; lumpy capex is the largest forecast residual and the forecast closing cash is biased low at long horizons. See docs/backlog.md (LIQD items).
