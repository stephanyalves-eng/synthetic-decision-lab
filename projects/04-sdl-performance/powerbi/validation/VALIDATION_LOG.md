# SDL Performance: Power BI validation log

Only what was actually run is recorded.

## 2026-12-08: static checks (no Desktop)

- `tests/integration/test_perf_powerbi_spec.py`: columns exist in the generated data, types and nullability, keys, sort-by columns, relationships resolve (many-to-one), filter columns match `kpis.select`, generated files equal the generators, measures reference real fields, all 27 registry KPIs have one measure with the registry name, the P&L measures check the product level, DS 2.0 tokens only and text contrast, bounds and overlaps, alt text, estimate labels, tab order, phone layouts, parity queries equal the generator.

## 2026-12-08: Power BI Desktop (owner signed in; PBIP opened from a local copy; Power BI Desktop 2.160.1233.0, read from the running process)

The local copy was generated with `build_tmdl.py --data-root <repo>/projects/04-sdl-performance/data --out <local dir>`, opened in Desktop and refreshed ("Refresh now" twice, then "Apply changes"). No load error.

**Row counts** (queried with the Power BI modeling MCP): PnL 3,819; ProductSales 10,964; Forecast 10,380; VarianceAttribution 216; Elasticity 8; ScenarioKpi 48; ScenarioDelta 40; Month 36; BusinessUnit 6; Segment 4; Product 80; Account 16; CostCenter 19; Scenario 6; ScenarioMetric 8. They equal the Python dataset (VarianceAttribution: unit x month rows only, as filtered).

**DAX parity** (`run_parity.ps1` with the ADOMD client of SSMS 22), largest absolute difference across all rows and measures of each query:

| Query | Reference rows | Measures | Largest difference |
|---|---|---|---|
| year | 3 | 27 | 4.7e-7 |
| month | 36 | 27 | 5.0e-7 |
| unit (fiscal year x business unit) | 18 | 27 | 5.0e-7 |
| segment (fiscal year x segment) | 12 | 27 | 5.0e-7 |
| forecast (horizon 1, 2, 3 and pooled) | 4 | 6 | 5.0e-7 |

The reference CSVs carry 6 decimals, so these are exact matches. In the segment query the P&L KPIs are blank where Python has NaN (difference 0). Run twice: on the first build and again on the final build after the layout fixes below (same results).

**Scenario cards** against `reports/evaluation/scenarios_demo.md`: baseline EBITDA 13M (12.8 M CU), S1 EBITDA change -4M (-3.76 M CU); the cards round to whole millions.

**Visual inspection**: all eight pages opened and looked at; screenshots of the final build in `../screenshots/`. Defects found and fixed in the generators (then regenerated, reopened and checked again):

1. Footer cut off on every page (two lines in a 32 px box): shortened; the P&L-blank note stays on Methodology and in the card alt text.
2. Monthly charts showed 36 truncated category labels and a horizontal scrollbar: they now use `Month[Month Start]` on a continuous axis (`axisType 'Scalar'`, which is what Desktop writes for "Continuous"; `'Continuous'` itself is ignored).
3. Raw codes in the report (`gross_revenue`, `fixed_cost`, `manufacturing`): readable labels added in Power Query from a `labels` map in `model_spec.yaml` (P&L line, main adverse driver, cost center function). The DAX filters on `PnL[Line]` keep the codes.
4. Scenario Planning: the two scenario card titles wrapped and clipped the value; the note box scrolled. Shorter titles (`EBITDA change, S1 (CU)`) and note.
5. Drivers and Units: bar charts by business unit scrolled; changed to column charts. Elasticity and attribution tables were cut on the right: short column headers per visual (`displayName`), least-squares column left out of the table (it stays in the model card), attribution table widened.

Known and accepted: the bar charts with many categories (16 accounts on P&L, product families on Units) scroll vertically; the operating leverage (year on year) series is empty until one fiscal year is selected (by design, stated in the alt text). 
**Phone layouts** (Desktop mobile view, not a phone), checked during the M6 release review: every page scrolls as one column without overlaps. Defect: on Home the title and intro text boxes were too short and scrolled inside; heights raised in `build_pages.py`, regenerated and checked again. Accepted: the P&L table scrolls sideways at phone width and the 16-account bar chart scrolls. Not checked: a real phone, a screen reader.

**Home cover image** (owner, 2026-12-08): converted from WebP to PNG once, blended by `build_cover.py` (background moved from cream to Ivory 2, edges faded; corners and edges measured at #FBF9F4). With the image the hero title wrapped and clipped at 660 px; set to 24pt when the image is present. Checked on desktop and in the phone view; `screenshots/01-home.jpg` retaken.

**Tables with few rows** (owner request, 2026-12-08): the P&L table (8 lines) became a waterfall from gross revenue to EBIT (actual; budget and variance in the tooltip; lines sorted by their P&L order) and the elasticity table (4 segments) a column chart with the 95% interval. The variance-attribution and top-15 product tables stay, styled with muted sage headers and dark-muted alternate rows. Regenerated, refreshed and checked in Desktop on all four pages (`screenshots/03` to `06` retaken); the waterfall fits the phone width in the mobile view, which removes the sideways scroll accepted above.
