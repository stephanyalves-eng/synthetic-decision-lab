# SDL Inventory: Inventory Optimization & Working Capital

Part of SIGNAL & STRUCTURE | Synthetic Decision Lab (project 7, seed 20260107). **Synthetic data only.** Recommendations and scenario results are simulations, not forecasts; exposure is not a loss.

Published report (Publish to web, owner, synthetic data): https://app.powerbi.com/view?r=eyJrIjoiYmM0MzMyOWMtYWE5Ni00NDM3LWE2OTItYjMzNzQxYTcyMzg2IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

Question: where can stock fall without hurting service?

## Result at a glance

![Bar chart of simulated annual total cost for the current and the optimized replenishment policy, 413,100 CU apart, with the service level, working capital exposure and the holdout error for intermittent demand.](assets/readme/result-card.png)

**Challenge.** Where can stock fall without hurting service?

**Solution.** A fill rate safety stock with lead time variance, order quantities that respect minimum order and pack size, and a daily simulator that never lets stock go negative. Theoretical and simulated savings are reported apart, and the weak forecast for intermittent demand is reported too.

![Animated preview of SDL Inventory with the main figures highlighted.](../../docs/media/video/gifs/07-sdl-inventory-preview.gif)

## Headline numbers (demo build; generated in [reports/executive/executive_summary.md](reports/executive/executive_summary.md))

- Service level 98.8% in 2025 with 5.0 inventory turns (73 days of inventory); working capital exposure 653,402 CU, 5.7% of inventory value (2.4% a year earlier).
- Optimized policy (fill-rate safety stock with lead-time variance, EOQ under MOQ and pack size): simulated annual total cost 413,100 CU lower (95% interval 399,500 to 426,700) against 4,347,158 CU, for 0.8 points of fill rate. Reducing stock only (I3) does not pay (-16,536 CU).
- Theoretical saving of I2 721,968 CU against 413,100 CU simulated: different quantities, never added.
- Holdout WAPE 30.7% overall, 86.7% for intermittent demand.

## What is here

| Path | What |
|---|---|
| `src/generation` | Generator, 87 data contracts, build entry point |
| `sql/`, `src/transformations` | DuckDB curated layer |
| `src/analytics` | 27 KPIs, forecast, safety stock, evaluation, executive summary |
| `src/simulation` | Daily MOQ-aware simulator, scenarios I1 to I5, frontier |
| `powerbi/` | Generated Power BI project (six pages plus Home), parity queries, see [powerbi/README.md](powerbi/README.md) |
| `docs/` | Architecture, assumptions, data dictionary, KPI catalog and definitions, [safety stock](docs/safety_stock.md), model card |
| `reports/executive`, `assets/publication` | Executive summary, A3 report, case study and LinkedIn post draft (drafts, not published) |

## Run

```powershell
.\.venv\Scripts\python.exe projects\07-sdl-inventory\src\generation\build_dataset.py --env demo
.\.venv\Scripts\python.exe projects\07-sdl-inventory\src\analytics\build_executive_summary.py --env demo
.\.venv\Scripts\python.exe -m pytest tests -k inv
```

## Screenshots (published report, desktop layout)

![Home](powerbi/screenshots/01-home.jpg) ![Overview](powerbi/screenshots/02-overview.jpg)
![Segmentation](powerbi/screenshots/03-segmentation.jpg) ![Replenishment](powerbi/screenshots/04-replenishment.jpg)
![Scenarios](powerbi/screenshots/05-scenarios.jpg) ![Working Capital](powerbi/screenshots/06-working-capital.jpg)
![Methodology](powerbi/screenshots/07-methodology.jpg)

## Status and limits

DAX parity on all 27 KPIs was checked in Power BI Desktop. The seven pages were inspected on the desktop layout through the published link, with tooltip and cross-filter checks (screenshots above); defects are listed in `powerbi/validation/VALIDATION_LOG.md` (INVT-24). The Year and ABC class slicers and the Year sync were checked. **Not verified: the Month, Warehouse, Category, XYZ, Supplier and KPI slicers, the phone layouts and a screen reader** (INVT-19). CI on Python 3.11 and 3.12 has not run (INVT-21). The simulated current policy serves more demand than the history did, so absolute savings are optimistic (INVT-22). No forecast seasonality (INVT-23). One seed, one synthetic world.
