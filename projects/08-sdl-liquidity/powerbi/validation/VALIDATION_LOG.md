# SDL Liquidity: Power BI validation log

Only what was actually run is recorded.

## Static checks (no Desktop)

`tests/integration/test_liq_powerbi_spec.py`: columns exist in the generated data, types and nullability, keys, sort-by columns, relationships resolve (many-to-one), measures reference real fields, all 25 registry KPIs have one measure with the registry name, generated files equal the generators, bounds and overlaps, alt text, DS 2.0 tokens only, phone layouts, parity queries equal the generator.

## Power BI Desktop, 2026-12-13 (demo data, local copy generated with `build_tmdl.py --out ... --data-root ...`)

Run: opened the generated PBIP in Desktop, Refresh now, Apply changes, Save (data cache written).
The final model loaded all 17 tables without a load error. On one earlier open a refresh reported a
"cyclic reference" for ScenarioMetric (16 queries blocked); closing the dialog and applying the pending
changes loaded everything, and the cause was not found (transient; not seen on the final open).

### DAX parity against the Python KPI reference files (`run_parity.ps1`, AdomdClient, final model)

| Group | Rows compared | Measures | Largest absolute difference |
|---|---|---|---|
| year | 2 | 25 | 4.7e-07 |
| month | 24 | 25 | 5.0e-07 |
| window (all data) | 1 | 25 | 4.7e-07 |
| segment | 3 | 25 | 5.7e-07 |
| region | 2 | 25 | 4.9e-07 |
| category | 4 | 25 | 4.8e-07 |

All 25 registry KPIs match to floating-point precision in every grouping. The scenario cards, path,
sensitivity and Data Status measures are not covered by the parity query; they were inspected on the pages below.

### Pages inspected on the desktop layout (screenshots in `../screenshots/`)

Home, Treasury Overview, Thirteen-Week Cash Forecast, Receivables & Payables, Liquidity Stress Testing,
Scenario Comparison, Methodology & Definitions. Treasury cards agree with the Python run
(closing cash 8.22M, net cash flow 3.48M); Forecast cards agree with the evaluation report
(minimum forecast cash 6.96M, policy minimum 3.37M, backtest error 4.5%); the stress cards agree
(S0 6.88M, S1 1.91M, S5 -5.91M, funding gap S5 9.28M, breach frequency S1 95%).

Defects found while inspecting, fixed in the specs and re-inspected:
1. KPI cards rounded millions to whole numbers (8M for 8.22M): `precision: 2` on every money card.
2. The two collection-delay charts were column charts on a numeric axis (hairline bars): now line charts on a continuous axis that follows the data (the lines cross zero).
3. On Liquidity Stress Testing the single-select Scenario slicer filtered the two scenario-comparison bar charts down to S0: the page now sets visual interactions so the slicer drives only the cash path.
4. Line-chart axis titles were truncated ("Closing cash an..."): axis titles hidden on line charts (the chart title names the measure).
5. The forward-forecast chart showed a flat policy line across the 2025 backtest weeks: it now uses `Forward Policy Minimum`, blank outside the forward weeks.

Series colors checked against `docs/design-system/v2/tokens.json`: all six theme data colors are tokens.

### Not verified

- Phone layout: opened in Desktop's phone view for the forecast page and the first screen (title, slicer, note, two cards) was legible; the rest of the phone canvases were not scrolled or inspected on any page.
- Slicer dropdown behaviour and tooltips were not exercised by hand (the page and slicer state was checked only as rendered: Scenario slicer shows "S0 Baseline", KPI slicer "Minimum Cash").
- Home page: the owner's cover image (2026-12-13) was added after the inspection above (`build_cover.py` crops it and blends it into the Ivory 2 canvas) and the Home page was reopened in Desktop: the image sits right of the title and text, edges blended, no overlap. Phone layout of Home not inspected.
- Only the demo scale was opened; stress scale not opened in Desktop.

## Published report, 2026-12-13 (opened in the in-app browser, Publish to web link in the README)

All seven pages rendered with data. Treasury (closing cash 8.22M, net cash flow 3.48M), Forecast (6.96M, 3.37M, 17.97M, 4.5%), Receivables (37.28M, 21.0%, DSO 62.9, DPO 46.4, CCC 16.5), Stress Testing (6.88M, 1.91M, -5.91M, 9.28M, 95%), Scenario Comparison (1.78M, -5.91M, -0.79M, 9.28M, 17.97M) and the Methodology text equal the Desktop values; the two scenario bar charts on the stress page show all scenarios (the NoFilter interaction holds in the Service). Home: no cover image in this copy, because it was published before the image was added. The owner then republished and sent a screenshot of the published Home with the cover image (2026-12-13); I did not reopen the published report after that. Not verified in the published report: the slicer dropdowns (Scenario, KPI, Year and others did not open from the automated clicks; alt+Down moved focus to a card instead), tooltips, cross-filtering and the phone layouts.

### Desktop and phone inspection (2026-12-14)
2026-12-14: Power BI Desktop (Store build) opened `SDLLiquidity.pbip` from the local copy with data loaded; Claude went through all seven pages on the desktop layout and the phone layout (mobile layout view, scrolled to the end on every page). Values seen equal the Python executive summary: closing cash 8.22M (8,219,773), net cash flow 3.48M (3,482,770), 2.4 weeks of cover, receivables 37.28M, overdue 21.0%, DSO 62.9, DPO 46.4, cash conversion cycle 16.5, S5 min cash -5.91M, S5 funding gap 9.28M. Seen and left: phone, the payable-category and bank-account labels are shortened (Utilities..., Capex and debt se...); phone, the legends of the 13-week and stress charts are shortened; phone, the Scenario, Stress and Receivables pages end with a blank area under the last chart; desktop, the Funding gap card reads 0.00M next to an undrawn revolver of 17.97M (LIQD-22, known). Not checked: slicers and tooltips by hand in Desktop, a real phone, a screen reader. The Auto recovery banner (recovered files from an earlier session) was left unopened.
