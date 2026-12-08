# SDL Performance: KPI catalog

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

Every KPI is a sum or a ratio of sums of signed ledger amounts over the curated rows
of the selection (`pnl_month`, `product_segment_month`), so a month, a business unit or a product is
always the sum of its parts. Definitions, the sign convention, the chart of accounts and worked
examples are in [kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_perf_kpis.py` (hand-computed fixtures from the worked examples) and
`tests/integration/test_perf_curated.py` (independent rebuild from the raw tables). The full
price-volume-mix table (actual vs budget and vs prior year, on net revenue and contribution margin)
is `pvm_component`.

| Key | Name | Unit | Grain | Display folder |
|---|---|---|---|---|
| `net_revenue` | Net Revenue | CU | invoice line | Profitability |
| `gross_profit` | Gross Profit | CU | business unit x month | Profitability |
| `gross_margin` | Gross Margin | ratio | business unit x month | Profitability |
| `contribution_margin` | Contribution Margin | CU | invoice line | Profitability |
| `contribution_margin_ratio` | Contribution Margin Ratio | ratio | invoice line | Profitability |
| `fixed_costs` | Fixed Costs | CU | cost center x month | Profitability |
| `ebitda` | EBITDA | CU | cost center x month | Profitability |
| `ebitda_margin` | EBITDA Margin | ratio | business unit x month | Profitability |
| `ebit` | EBIT | CU | cost center x month | Profitability |
| `break_even_revenue` | Break-Even Revenue | CU | business unit x month | Profitability |
| `margin_of_safety` | Margin of Safety | ratio | business unit x month | Profitability |
| `operating_leverage` | Operating Leverage | ratio | business unit x month | Profitability |
| `operating_leverage_arc` | Operating Leverage (year on year) | ratio | business unit x month | Profitability |
| `net_revenue_vs_budget` | Net Revenue vs Budget | CU | product x segment x month | Budget and forecast |
| `net_revenue_vs_budget_pct` | Net Revenue vs Budget % | ratio | product x segment x month | Budget and forecast |
| `ebitda_vs_budget` | EBITDA vs Budget | CU | cost center x month | Budget and forecast |
| `ebitda_vs_budget_pct` | EBITDA vs Budget % | ratio | cost center x month | Budget and forecast |
| `contribution_vs_budget` | Contribution Margin vs Budget | CU | product x segment x month | Budget and forecast |
| `net_revenue_vs_forecast` | Net Revenue vs Forecast | CU | product x segment x month | Budget and forecast |
| `net_revenue_vs_forecast_pct` | Net Revenue vs Forecast % | ratio | product x segment x month | Budget and forecast |
| `ebitda_vs_forecast` | EBITDA vs Forecast | CU | cost center x month | Budget and forecast |
| `ebitda_vs_forecast_pct` | EBITDA vs Forecast % | ratio | cost center x month | Budget and forecast |
| `pvm_volume` | PVM Volume Effect | CU | product x month | Price-volume-mix |
| `pvm_mix` | PVM Mix Effect | CU | product x month | Price-volume-mix |
| `pvm_price` | PVM Price Effect | CU | product x month | Price-volume-mix |
| `pvm_new_lost` | PVM New/Lost Effect | CU | product x month | Price-volume-mix |
| `pvm_cost` | PVM Cost Effect | CU | product x month | Price-volume-mix |

### Net Revenue (`net_revenue`)

- **Definition:** Gross revenue plus discounts and rebates (signed ledger amounts).
- **Formula:** sum(4000) + sum(4100)
- **Grain:** invoice line. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product.
- **Expected behavior:** Corporate has none. Equals the product table at any grain (tested).

### Gross Profit (`gross_profit`)

- **Definition:** Net revenue plus cost of goods sold (materials, direct labor, manufacturing overhead).
- **Formula:** Net Revenue + sum(5000, 5100, 5200)
- **Grain:** business unit x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).

### Gross Margin (`gross_margin`)

- **Definition:** Gross profit as a share of net revenue.
- **Formula:** Gross Profit / Net Revenue
- **Grain:** business unit x month. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).
- **Expected behavior:** NaN when net revenue is 0 (Corporate).

### Contribution Margin (`contribution_margin`)

- **Definition:** Net revenue plus every variable cost (materials, direct labor, freight, commissions).
- **Formula:** Net Revenue + sum(5000, 5100, 6000, 6050)
- **Grain:** invoice line. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product.

### Contribution Margin Ratio (`contribution_margin_ratio`)

- **Definition:** Contribution margin as a share of net revenue.
- **Formula:** Contribution Margin / Net Revenue
- **Grain:** invoice line. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product.

### Fixed Costs (`fixed_costs`)

- **Definition:** Fixed cash costs above EBITDA, signed (negative): manufacturing overhead and operating expenses. D&A excluded.
- **Formula:** sum(5200, 6100 to 6900)
- **Grain:** cost center x month. **Unit:** CU. **Direction:** neither (context).
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).
- **Expected behavior:** EBITDA = Contribution Margin + Fixed Costs (tested).

### EBITDA (`ebitda`)

- **Definition:** Profit before depreciation and amortization: every account above the EBITDA line.
- **Formula:** sum(accounts with is_above_ebitda)
- **Grain:** cost center x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).
- **Expected behavior:** Company EBITDA = the five operating units + Corporate (negative); Corporate is not allocated.

### EBITDA Margin (`ebitda_margin`)

- **Definition:** EBITDA as a share of net revenue.
- **Formula:** EBITDA / Net Revenue
- **Grain:** business unit x month. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).
- **Expected behavior:** NaN for Corporate alone (no revenue); the company margin includes the Corporate costs.

### EBIT (`ebit`)

- **Definition:** EBITDA plus depreciation and amortization: the sum of every ledger amount.
- **Formula:** sum(all accounts)
- **Grain:** cost center x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).

### Break-Even Revenue (`break_even_revenue`)

- **Definition:** Net revenue at which EBITDA is 0 with the selection's cost structure.
- **Formula:** -Fixed Costs / Contribution Margin Ratio
- **Grain:** business unit x month. **Unit:** CU. **Direction:** lower is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).
- **Expected behavior:** NaN when the contribution margin ratio is <= 0.

### Margin of Safety (`margin_of_safety`)

- **Definition:** How far net revenue can fall before EBITDA reaches 0, as a share of net revenue.
- **Formula:** (Net Revenue - Break-Even Revenue) / Net Revenue
- **Grain:** business unit x month. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).

### Operating Leverage (`operating_leverage`)

- **Definition:** Degree of operating leverage at the point: contribution margin over EBITDA.
- **Formula:** Contribution Margin / EBITDA
- **Grain:** business unit x month. **Unit:** ratio. **Direction:** neither (context).
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).
- **Expected behavior:** NaN when EBITDA <= 0. The headline value.

### Operating Leverage (year on year) (`operating_leverage_arc`)

- **Definition:** Percentage change of EBITDA over percentage change of net revenue against the same period a year earlier.
- **Formula:** (EBITDA / EBITDA prior year - 1) / (Net Revenue / Net Revenue prior year - 1)
- **Grain:** business unit x month. **Unit:** ratio. **Direction:** neither (context).
- **Display folder:** Profitability
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated). Needs a month or year selection with a prior year (FY2024 and FY2025).
- **Expected behavior:** NaN when |net revenue change| < 1% or prior EBITDA <= 0. Shown next to the point value, never instead of it.

### Net Revenue vs Budget (`net_revenue_vs_budget`)

- **Definition:** Actual minus budget net revenue; positive is favorable.
- **Formula:** Net Revenue - Net Revenue budget
- **Grain:** product x segment x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product.

### Net Revenue vs Budget % (`net_revenue_vs_budget_pct`)

- **Definition:** Net revenue variance as a share of the absolute budget.
- **Formula:** (actual - budget) / |budget|
- **Grain:** product x segment x month. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product.
- **Expected behavior:** NaN when |budget| < 1 CU.

### EBITDA vs Budget (`ebitda_vs_budget`)

- **Definition:** Actual minus budget EBITDA; positive is favorable.
- **Formula:** EBITDA - EBITDA budget
- **Grain:** cost center x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).

### EBITDA vs Budget % (`ebitda_vs_budget_pct`)

- **Definition:** EBITDA variance as a share of the absolute budget (Corporate's budget is negative, so a smaller cost is positive).
- **Formula:** (actual - budget) / |budget|
- **Grain:** cost center x month. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated).
- **Expected behavior:** NaN when |budget| < 1 CU.

### Contribution Margin vs Budget (`contribution_vs_budget`)

- **Definition:** Actual minus budget contribution margin; positive is favorable.
- **Formula:** Contribution Margin - Contribution Margin budget
- **Grain:** product x segment x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product.

### Net Revenue vs Forecast (`net_revenue_vs_forecast`)

- **Definition:** Actual minus the latest company forecast made before each month; positive is favorable.
- **Formula:** sum over months with a forecast (actual - forecast)
- **Grain:** product x segment x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product. Only months with a reference company forecast (April to December) count, on both sides.
- **Expected behavior:** NaN for January to March (no forecast yet); a year adds each month's own reference version.

### Net Revenue vs Forecast % (`net_revenue_vs_forecast_pct`)

- **Definition:** Net revenue variance against the company forecast as a share of the absolute forecast.
- **Formula:** (actual - forecast) / |forecast|
- **Grain:** product x segment x month. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product. Only months with a reference company forecast (April to December) count, on both sides.

### EBITDA vs Forecast (`ebitda_vs_forecast`)

- **Definition:** Actual minus the latest company forecast EBITDA made before each month.
- **Formula:** sum over months with a forecast (actual - forecast)
- **Grain:** cost center x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated). Only months with a reference company forecast (April to December) count, on both sides.

### EBITDA vs Forecast % (`ebitda_vs_forecast_pct`)

- **Definition:** EBITDA variance against the company forecast as a share of the absolute forecast.
- **Formula:** (actual - forecast) / |forecast|
- **Grain:** cost center x month. **Unit:** ratio. **Direction:** higher is better.
- **Display folder:** Budget and forecast
- **Filters and scope:** Month or fiscal year, business unit (Corporate included). NaN when a segment or product is selected (fixed costs are not allocated). Only months with a reference company forecast (April to December) count, on both sides.

### PVM Volume Effect (`pvm_volume`)

- **Definition:** Net revenue change from total continuing units at the budget average net price.
- **Formula:** (Q_A - Q_B) x avg_P_B
- **Grain:** product x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Price-volume-mix
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product. Mix level: product (segments are summed inside a product first).
- **Expected behavior:** Volume, mix, price and new/lost sum exactly to Net Revenue vs Budget (tested). Volume and mix are not additive across business units.

### PVM Mix Effect (`pvm_mix`)

- **Definition:** Net revenue change from the product mix of continuing units, at budget prices.
- **Formula:** sum_i Q_A,i x P_B,i - Q_A x avg_P_B
- **Grain:** product x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Price-volume-mix
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product. Mix level: product (segments are summed inside a product first).
- **Expected behavior:** Volume, mix, price and new/lost sum exactly to Net Revenue vs Budget (tested). Volume and mix are not additive across business units.

### PVM Price Effect (`pvm_price`)

- **Definition:** Net revenue change from net price per unit of continuing products (includes segment mix inside a product).
- **Formula:** sum_i Q_A,i x (P_A,i - P_B,i)
- **Grain:** product x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Price-volume-mix
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product. Mix level: product (segments are summed inside a product first).
- **Expected behavior:** Volume, mix, price and new/lost sum exactly to Net Revenue vs Budget (tested). Volume and mix are not additive across business units.

### PVM New/Lost Effect (`pvm_new_lost`)

- **Definition:** Net revenue of products sold without a budget minus budget revenue of products not sold.
- **Formula:** R_A(only in A) - R_B(only in B)
- **Grain:** product x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Price-volume-mix
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product. Mix level: product (segments are summed inside a product first).
- **Expected behavior:** Volume, mix, price and new/lost sum exactly to Net Revenue vs Budget (tested). Volume and mix are not additive across business units.

### PVM Cost Effect (`pvm_cost`)

- **Definition:** Contribution margin change from variable cost per unit of continuing products against budget.
- **Formula:** -sum_i Q_A,i x (C_A,i - C_B,i)
- **Grain:** product x month. **Unit:** CU. **Direction:** higher is better.
- **Display folder:** Price-volume-mix
- **Filters and scope:** Month or fiscal year, business unit (Corporate included), segment, product. Mix level: product (segments are summed inside a product first).
- **Expected behavior:** With volume, mix, price and new/lost on contribution margin it sums to Contribution Margin vs Budget (tested).
