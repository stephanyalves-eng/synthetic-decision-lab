# SDL Inventory: architecture

Synthetic data. Pipeline: generator -> contracts -> DuckDB curated layer -> KPIs -> forecast and segmentation -> safety stock -> simulator and scenarios -> reports and Power BI.

| Layer | Where | Notes |
|---|---|---|
| Generation | `src/generation/generator.py` | Seeded `SeedFactory` streams; weekly history of positions (SKU x warehouse) with a legacy (s, Q) policy simulated daily, lost sales, MOQ and pack lots; planted obsolescence, demand spikes and supplier degradation kept in `gt_*` tables |
| Contracts | `src/generation/contracts.py` | 87 checks: keys, ranges, stock balance, non-negative stock, MOQ and pack rules, receipt reconciliation, order status |
| Curated | `sql/*.sql`, `src/transformations/curated.py` | `position_week`, `order_fact`, `position_segment`, `position_dim` in DuckDB |
| KPIs | `src/analytics/kpis.py` | 27 KPIs, registry with definitions |
| Models | `src/analytics/forecast.py`, `policy.py` | Syntetos-Boylan classes, SES, Croston-SBA, chronological holdout; fill-rate safety stock with the lead-time variance term |
| Simulation | `src/simulation/` | Daily vectorised simulator, common random numbers, paired replications, scenarios I1 to I5, cost frontier |
| Evaluation | `src/analytics/evaluation.py` | Forecast against the true demand, supplier degradation and obsolescence detection, policy calibration; the only readers of ground truth |
| Reports | `reports/` | KPI reference CSVs (the DAX parity target), evaluation and scenario reports, executive summary and A3 |
| Power BI | `powerbi/` | PBIP generated from `model_spec.yaml`, `measures.dax` and `pages.yaml` |

Randomness only from `SeedFactory` streams (seed 20260107). Ground truth never reaches a model feature (`assert_no_label_leakage`). Origins: synthetic facts, `analytical_estimate`, `scenario`.
