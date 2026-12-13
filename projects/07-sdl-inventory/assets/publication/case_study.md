# Case study: inventory optimization and working capital (draft)

*Synthetic data for portfolio demonstration. The network, its SKUs and its suppliers are simulated; money is in currency units (CU). Forecast errors are analytical estimates (`data_origin = analytical_estimate`); the policy recommendation and every 2026 result are simulations (`data_origin = scenario`), not forecasts and not validated risk probabilities. Excess and slow-moving stock are exposure, not a loss.*

## The question

Where can stock fall without hurting service? A synthetic network of 5,000 SKUs, four warehouses and 200 suppliers, two years of weekly data, and a legacy reorder-point policy.

## What was built

A generator with planted events (obsolescence, demand spikes, supplier degradation), a curated DuckDB layer, 27 KPIs with a DAX twin checked to 1e-6, a demand forecast (Syntetos-Boylan classes, SES and Croston-SBA, chronological holdout), a safety-stock model for fill-rate targets with the lead-time variance term, a day-by-day simulator with MOQ and pack lots, and five policy scenarios.

## What it found

- Service 98.8%, turnover 4.97, exposure 5.7% of inventory value (653,402 CU).
- The optimized policy saves 413,100 CU of simulated annual cost (399,500 to 426,700) for 0.8 points of fill rate.
- Reducing stock only changes the cost by -16,536 CU: less inventory, more lost margin.
- Holdout WAPE 30.7% overall and 86.7% for intermittent demand.

Published report (Publish to web, synthetic data): https://app.powerbi.com/view?r=eyJrIjoiOGRiNDMyNzAtMjZkYy00Nzk2LThlZjItZGE2MmYxNjU2ZTMxIiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9

## What it does not show

Everything is synthetic and one seed. The simulated current policy beats the history, there is no seasonality, and theoretical and simulated savings differ and are never added.
