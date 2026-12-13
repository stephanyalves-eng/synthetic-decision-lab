# SDL Liquidity: architecture

Synthetic data. Pipeline: generator -> contracts -> DuckDB curated layer -> KPIs -> thirteen-week forecast and backtest -> Monte Carlo stress tests -> reports and Power BI.

| Layer | Where | Notes |
|---|---|---|
| Generation | `src/generation/generator.py` | Seeded `SeedFactory` streams. Customers and suppliers with payment behaviour; invoices; payroll, operating expenses, capex and debt schedules; then a daily cash ledger over six bank accounts with a revolver that draws and repays. Planted events and the true delay of every invoice go to `gt_*` tables |
| Contracts | `src/generation/contracts.py` | 117 checks (dev): keys, ranges, opening + flows = closing, ledger against bank balances, every receipt and payment traced to an invoice, business-day rule, due date = invoice date + terms, transfers net to zero, revolver within its limit; 11 more on the curated layer |
| Curated | `sql/10_staging.sql`, `sql/20_curated.sql`, `src/transformations/curated.py` | `cash_week`, `customer_week`, `supplier_week`, `account_week` in DuckDB |
| KPIs | `src/analytics/kpis.py` | 25 KPIs in a registry with definitions, in four groups (cash, receivables, payables, forecast) |
| Forecast | `src/analytics/forecast.py` | Ledger model (open invoices with an empirical delay distribution, future invoices by run-rate and payment lag, known payroll, opex, debt) and two baselines; rolling-origin backtest |
| Simulation | `src/simulation/` | Monte Carlo of the next 13 weeks, common random numbers, scenarios S0 to S5, levers L1 to L4 on top of S5, sensitivity sweeps |
| Evaluation | `src/analytics/run_analytics.py` | Backtest summary and the estimated customer delay against the planted truth; the only readers of ground truth |
| Reports | `reports/` | KPI reference CSVs (the DAX parity target), quality and evaluation reports, executive summary and A3 |
| Power BI | `powerbi/` | PBIP generated from `model_spec.yaml`, `measures.dax` and `pages.yaml` |

```mermaid
erDiagram
    dim_customer ||--o{ receivable : "customer_id"
    dim_supplier ||--o{ payable : "supplier_id"
    dim_bank_account ||--o{ cash_transaction : "account_id"
    dim_bank_account ||--o{ bank_balance : "account_id"
    dim_debt_facility ||--o{ debt_schedule : "facility_id"
    receivable ||--o{ cash_transaction : "source_id (receipt)"
    payable ||--o{ cash_transaction : "source_id (payment)"
    dim_period ||--o{ cash_week : "period_key"
    cash_week ||--o{ account_week : "week_start"
    dim_customer ||--o{ customer_week : "customer_id"
    dim_supplier ||--o{ supplier_week : "supplier_id"
    cash_forecast }o--|| forecast_origin : "origin_week, method"
    scenario_def ||--o{ scenario_kpi : "run_key"
    scenario_def ||--o{ scenario_path : "run_key"
    scenario_def ||--o{ scenario_delta : "run_key"
```

Reproduce from the repository root with the venv active:

```powershell
.\.venv\Scripts\python.exe projects/08-sdl-liquidity/src/generation/build_dataset.py --env demo
.\.venv\Scripts\python.exe projects/08-sdl-liquidity/src/analytics/build_docs.py
```

Randomness only from `SeedFactory` streams (seed 20260108). Ground truth never reaches a model feature (`assert_no_label_leakage`), and forecasts use only what was known before the origin. Origins: `synthetic_fact` (generator and curated facts), `analytical_estimate` (forecast) and `scenario` (stress tests); scenario tables carry `run_key` because the shared engine's `scenario_key` column is the origin tag.
