# SDL Performance: sign convention, chart of accounts and KPI definition sheet

_Synthetic data for portfolio demonstration. Results are simulated and are not outcomes from any real organization._

**Status: definitions agreed before any code (PERF-15, M1, 2026-12-07).** Every KPI in `kpi_catalog.md`, every DuckDB query, every DAX measure and every scenario output must use exactly these definitions. A change here is a change to the model version and needs an entry in DECISIONS.md.

Conventions: money is in **CU** (a generic currency unit; one currency, no FX in v1). Quantities are units. Rates are fractions (0 to 1) shown as percentages. The fiscal year is the calendar year; the window is FY2023 to FY2025 (36 monthly periods). Parameters live in `config.yaml` (`accounts`, `kpi`, `company_forecast`, `forecast`). **Every aggregate is a ratio of sums over the chosen grain, never an average of ratios.**

## 1. Sign convention

| Where | Rule |
|---|---|
| **Ledger** (`gl_journal_line.amount`), budget and forecast amounts | **Signed.** Revenue is positive; every contra-revenue, cost and expense is negative. So **profit at any level = the sum of the amounts** of the accounts above it, with no sign flips in SQL or DAX. |
| **Subledger magnitudes** (`sales_transaction` quantities and money columns, `cost_transaction.amount_abs`) | **Positive magnitudes** (gross amount, discount, unit costs all >= 0). The posting rule (section 8) applies the account's `natural_sign` when they enter the ledger. The one exception: a `cost_transaction` of type `accrual_reversal` posts with the opposite of the natural sign. |
| **Variance** | `variance = actual - plan` on **signed** amounts, where plan is budget, forecast or prior year. **Positive is always favorable**, on every line: more revenue is positive, and a smaller expense (-180 against a planned -200) is +20. |
| **Variance %** | `(actual - plan) / abs(plan)`. Null when `abs(plan) < variance_pct_min_base` (1 CU), never infinity. The sign keeps the favorable/unfavorable reading. |
| **Display** | The P&L shows costs as negative numbers (in parentheses in Power BI). Margins and ratios are computed from signed amounts with the formulas below, so the sign is never re-applied by hand. |

Line-level rule (a contract in M2): in the ledger, `gross_revenue` lines are >= 0 and lines of every other account are <= 0, except accrual reversals. The net per account and month always follows the natural sign.

## 2. Chart of accounts and P&L structure

Sixteen accounts, the same in every mode (`config.yaml`, `accounts`). Each has exactly one statement line (`pnl_line`), one cost behavior (`variable` or `fixed`) and a flag for "above EBITDA". This mapping is the only classification: SQL, DAX and Python all read it from `dim_account`.

| Account | Name | P&L line | Behavior | Subledger |
|---|---|---|---|---|
| 4000 | Gross revenue | gross_revenue | variable | sales |
| 4100 | Discounts and rebates | deductions | variable | sales |
| 5000 | Materials | cogs | variable | sales |
| 5100 | Direct labor | cogs | variable | sales |
| 5200 | Manufacturing overhead | cogs | fixed | cost |
| 6000 | Outbound freight | selling_expense | variable | sales |
| 6050 | Sales commissions | selling_expense | variable | sales |
| 6100 | Salaries and benefits | operating_expense | fixed | cost |
| 6200 | Marketing and advertising | operating_expense | fixed | cost |
| 6300 | Rent and utilities | operating_expense | fixed | cost |
| 6400 | IT and software | operating_expense | fixed | cost |
| 6500 | Professional services | operating_expense | fixed | cost |
| 6600 | Travel | operating_expense | fixed | cost |
| 6700 | Legal and settlements | operating_expense | fixed | cost |
| 6900 | Other operating expense | operating_expense | fixed | cost |
| 7000 | Depreciation and amortization | depreciation_amortization | fixed | cost |

**Every variable account comes from the sales subledger and every fixed account from the cost subledger.** Variable costs are therefore known per invoice line, which makes contribution margin exact by product and segment.

Statement (subtotals are computed, never stored):

```
  Gross Revenue                        (4000)
- Discounts and rebates                (4100)
= Net Revenue
- Cost of goods sold                   (5000, 5100, 5200)
= Gross Profit
- Selling expenses                     (6000, 6050)
- Operating expenses                   (6100 to 6900)
= EBITDA
- Depreciation and amortization        (7000)
= EBIT
```

## 3. Grains and attribution

| Term | Definition |
|---|---|
| Period | A calendar month (`period_key` = year x 100 + month, e.g. 202403). Every fact is attributed to the period of its **document date**: invoice date for sales, posting date for costs. Quarters and years are sums of months. |
| Sales line | The atomic revenue record: one product sold to one customer segment on one invoice, with quantity, list price, discount and its variable unit costs. |
| Cost document | The atomic fixed-cost record: one vendor invoice, payroll run, accrual, accrual reversal or depreciation charge, on one cost center and one account. |
| Ledger line | `gl_journal_line`: the monthly posting of the subledgers, one row per period x account x cost center x business unit x source (sales or cost), and for sales accounts also x product x segment. |
| Reporting unit | Five operating business units plus **Corporate** (finance, HR, IT, executive). Corporate has fixed costs only and is **not allocated** to the operating units in v1: the company EBITDA = sum of the five operating EBITDAs + Corporate EBITDA (negative). |
| Product level | Products and segments have revenue and variable costs only. **Product and segment profitability stops at contribution margin**; Gross Profit, EBITDA and EBIT exist from the business unit up. Fixed overhead is not allocated to products in v1. |

## 4. Profitability KPIs

All amounts are signed ledger sums over the filter (section 1). `NR` = Net Revenue.

| KPI | Definition |
|---|---|
| **Net Revenue** | Gross revenue + discounts and rebates (4000 + 4100; the second is negative). |
| **Gross Profit** | NR + COGS (5000 + 5100 + 5200). Business unit level and above. |
| **Gross Margin** | Gross Profit / NR. Null when NR = 0. |
| **EBITDA** | Sum of every account with `ebitda = true`, i.e. Gross Profit + selling + operating expenses. Business unit level and above (Corporate included). |
| **EBITDA Margin** | EBITDA / NR. Null when NR = 0. Corporate has no revenue, so its margin is null; the company margin includes the Corporate costs. |
| **Contribution Margin** | NR + every variable cost (5000, 5100, 6000, 6050). Defined at every grain, including product and segment. |
| **Contribution Margin Ratio** | Contribution Margin / NR. |
| **Fixed Costs** (cash) | Sum of the fixed accounts above EBITDA (5200, 6100 to 6900), signed (negative). D&A is excluded (`break_even_basis: ebitda`). Identity: **EBITDA = Contribution Margin + Fixed Costs**. |
| **Break-Even Revenue** | `abs(Fixed Costs) / Contribution Margin Ratio`: the net revenue at which EBITDA is 0, with the period's cost structure. Null when the ratio <= 0. Defined from the business unit up (products have no fixed costs). **Margin of safety** = (NR - Break-Even Revenue) / NR. |
| **Operating Leverage (point)** | `DOL = Contribution Margin / EBITDA`. Null when EBITDA <= 0 (the ratio has no leverage reading there). The headline value. |
| **Operating Leverage (arc)** | `(% change in EBITDA) / (% change in NR)` between a period and the same period a year earlier. Null when `abs(% change in NR) < dol_arc_min_revenue_change` (1%) or the prior EBITDA <= 0. Shown next to the point value, never instead of it. |

Worked example (one business unit, one month, CU): gross revenue 1,000; discounts -100; materials -300; direct labor -120; manufacturing overhead -80; freight -30; commissions -27; operating expenses -200; D&A -40.
NR = 900. Gross Profit = 900 - 300 - 120 - 80 = 400, Gross Margin 44.4%. EBITDA = 400 - 30 - 27 - 200 = 143, EBITDA Margin 15.9%. EBIT = 103. Contribution Margin = 900 - 300 - 120 - 30 - 27 = 423, ratio 47.0%. Fixed Costs = -280, and 423 - 280 = 143 = EBITDA. Break-Even Revenue = 280 / 0.47 = 595.74; margin of safety 33.8%. DOL = 423 / 143 = 2.96.

## 5. Actual, budget and forecast

Three plan scenarios, kept apart in every table and measure. A number never mixes two of them.

| Scenario | Definition |
|---|---|
| **Actual** | The ledger (`gl_journal_line`). `data_origin = synthetic_fact`. |
| **Budget** | One version per fiscal year, made before the year starts from the prior year's actuals (FY2022, simulated but not published, for the FY2023 budget). Grain: period x product x segment for volume, list price, discount rate and variable unit costs; period x cost center x account for fixed costs. Stored as signed amounts plus the drivers. `data_origin = synthetic_fact` (the company's own plan is a fact of the synthetic world, not our estimate). |
| **Forecast** (company) | Quarterly reforecasts made by the company: versions `3+9`, `6+6`, `9+3` per year (`company_forecast`). A version with cutoff month c holds only the months after c (the months up to c are actuals). Same grain as the budget. `data_origin = synthetic_fact`. |
| **Forecast** (ours, M4) | The driver-based forecast of M4 and its baselines: `data_origin = analytical_estimate`, in separate tables. Never called "Forecast" in the report without the word "model". |
| **Scenario** (M4) | Hypothetical runs: `data_origin = scenario`, in separate tables. |

| KPI | Definition |
|---|---|
| **Actual vs Budget** | `actual - budget` per line and grain, with Variance % (section 1). Every month has a budget. |
| **Actual vs Forecast** | For month m, the reference is the **latest company forecast version whose cutoff is before m** (January to March of each year have no forecast: blank, not the budget). The reference is fixed per month, so a year total is the sum of each month's own reference. |
| **Full-year outlook** (company) | For a version with cutoff c: actuals of months 1 to c + that version's months c+1 to 12. Compared with the full-year budget. |

Worked example (one month): NR actual 900, budget 950: variance -50, -5.3% (unfavorable). Operating expenses actual -200, budget -180: variance -20, -11.1% (unfavorable). EBITDA actual 143, budget 150: variance -7, -4.7%.

## 6. Price-volume-mix (PVM)

Compares an actual period A with a reference B (budget, forecast or the same period a year earlier). The **mix level is the product** (`pvm_mix_level`): segment mix inside a product moves its average net price, so it shows in the price effect. Notation per product i: `Q` quantity, `P = net revenue / Q` (net price per unit), `C = variable cost / Q` (all four variable accounts), `m = P - C` (unit contribution). Totals over **continuing** products only (products with Q > 0 in both A and B): `Q_A`, `Q_B`, `avg_P_B = R_B / Q_B`, `avg_m_B = CM_B / Q_B`.

| Component | Net Revenue | Contribution Margin |
|---|---|---|
| **Volume** | `(Q_A - Q_B) x avg_P_B` | `(Q_A - Q_B) x avg_m_B` |
| **Mix** | `sum_i(Q_A,i x P_B,i) - Q_A x avg_P_B` | `sum_i(Q_A,i x m_B,i) - Q_A x avg_m_B` |
| **Price** | `sum_i Q_A,i x (P_A,i - P_B,i)` | same as for revenue |
| **Cost** | not applicable | `-sum_i Q_A,i x (C_A,i - C_B,i)` |
| **New / lost** | revenue of products sold only in A minus revenue of products sold only in B | same, on contribution margin |

**Exact reconciliation (tested in M3 with hand-made fixtures and on every generated comparison):** the components sum to `R_A - R_B` (and `CM_A - CM_B`) to rounding, with no residual term. Quantities are never negative (no returns in v1).

Aggregation rule: Volume and Mix depend on the grain at which they are computed (a company-level mix includes the shift between business units). **Components are computed at the grain shown, from product cells inside the filter, and are not summed across business units**; only the total change is additive. Price, Cost and New/lost are additive.

Worked example (budget B, actual A, two continuing products and one launch):

| Product | Q_B | P_B | C_B | Q_A | P_A | C_A |
|---|---|---|---|---|---|---|
| X | 100 | 10 | 6 | 120 | 11 | 6.5 |
| Y | 100 | 20 | 12 | 60 | 19 | 12 |
| Z (new) | 0 | | | 10 | 30 | 20 |

Revenue: R_B = 3,000; continuing R_A = 2,460; avg_P_B = 15. Volume = (180 - 200) x 15 = -300. Mix = (120 x 10 + 60 x 20) - 180 x 15 = 2,400 - 2,700 = -300. Price = 120 x 1 + 60 x (-1) = +60. New = +300. Total -300 - 300 + 60 + 300 = -240 = 2,760 - 3,000.
Contribution: CM_B = 1,200; continuing CM_A = 960; avg_m_B = 6. Volume = -120. Mix = (120 x 4 + 60 x 8) - 180 x 6 = -120. Price = +60. Cost = -(120 x 0.5) = -60. New = 10 x 10 = +100. Total -140 = 1,060 - 1,200.

## 7. Forecast evaluation KPIs (M4)

| KPI | Definition |
|---|---|
| **WAPE** | `sum(abs(actual - forecast)) / sum(abs(actual))` over the rows of the test year (FY2025), ratio of sums. Reported on Net Revenue at product x month and at business unit x month, by horizon (1 to 3 months). |
| **Forecast Bias** | `sum(forecast - actual) / sum(abs(actual))`; positive means over-forecast. |
| Rules | The split is chronological: train FY2023 to FY2024, test FY2025 with monthly origins. A forecast for month m uses only data up to its origin (strictly before m). Every candidate is reported next to two baselines: seasonal naive (same month a year earlier) and the company budget. A model that ties or loses is reported as such. The hidden price elasticities in `data/ground_truth` are used only to judge estimated elasticities, never as inputs. |

## 8. Reconciliation identities (contracts, M2 and M3)

"Financial statements reconcile" means every identity below holds exactly (to 0.01 CU on money). Each one is a test.

1. **Sales line arithmetic:** `gross = qty x list_price`; `discount = gross x discount_rate`; `net = gross - discount`; each variable cost = `qty x unit cost` (commission = `net x commission_rate`).
2. **Posting rule:** each subledger amount enters the ledger once, on the account its column maps to, with the account's natural sign (accrual reversals opposite). Ledger by period x account x cost center = the subledger sum, both ways (nothing missing, nothing extra).
3. **Statement from ledger = statement from subledgers**, for every P&L line and period.
4. **Units add up:** sum of the five operating units + Corporate = company, for every line and period.
5. **Time adds up:** quarter = sum of its months; year = sum of its months.
6. **Subtotals:** NR, Gross Profit, EBITDA and EBIT equal the sums of their accounts; EBITDA = Contribution Margin + Fixed Costs.
7. **Accruals:** every accrual has one reversal in the next period with the same amount and opposite sign (net zero over the pair); an accrual in the last window month reverses after the window and is listed as open.
8. **Classification:** every ledger line has exactly one account, and that account exactly one P&L line and behavior; every account appears only on cost centers allowed for it (e.g. 5200 only on manufacturing cost centers, 6050 only on sales cost centers; matrix fixed in M2).
9. **Plan scenarios stay separate:** budget and forecast rows never enter the ledger; each budget amount equals its drivers (qty x price and so on) on the same rule as line 1.
10. **PVM:** components sum to the total change (section 6).

## 9. Causal chain (rules, applied before noise)

1. The **list price** of each product changes once a year (January) by the business unit's pricing policy; price wars add **extra discount** for one unit and segment.
2. **Demand** per product, segment and month = base level x lifecycle x business unit seasonality x trend x `(net price / reference price) ^ elasticity` x noise. The elasticity is per product, scaled by the segment factor, and hidden (ground truth). **A price increase therefore lowers volume**, and the size depends on the hidden elasticity.
3. **Revenue** = quantity x net price; it is driven by demand, never drawn on its own.
4. **Material unit cost** follows a monthly input-cost index per business unit (shocks raise it); labor, freight per unit and commission rate are near-constant drivers. Variable costs = quantity x unit costs, so **contribution margin moves with price, volume, mix and cost** (the PVM components).
5. **Fixed costs** follow cost center run-rates with yearly salary increases, marketing seasonality and the injected one-off expenses; they do not move with volume.
6. **Budget** = prior-year outlook volume (actuals to September, 9+3 reforecast after) x (1 + growth target) x (price ratio) ^ the planner's assumed elasticity x (1 + the unit's hidden planning bias), with the year's list prices and standard costs (assumptions.md). Budget misses therefore have four traceable causes: planning bias, the gap between the assumed and the true price response, injected events, and noise.

A test in M2 checks the direction of every link (higher price, lower volume; cost shock, lower contribution margin; one-off expense, lower EBITDA and not contribution margin).

## 10. Version

Model version 1.0 (2026-12-07). Known simplifications: profit and loss only (no balance sheet or cash flow); one currency; no returns or credit notes; no allocation of fixed or corporate costs; no inventory (production equals sales, so COGS is the variable cost of the units sold plus overhead); no taxes or interest below EBIT. Recorded again in `assumptions.md`.
