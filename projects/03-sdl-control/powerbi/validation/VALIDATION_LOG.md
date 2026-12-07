# SDL Control: Power BI validation log

Only what was actually run is recorded.

## 2026-12-07: static checks (no Desktop)

- `tests/integration/test_control_powerbi_spec.py` (54 tests): columns exist in the generated data, types and nullability, keys, relationships resolve (many-to-one), month attribution matches `kpis.select`, generated files equal the generators, measures reference real fields, all 21 registry KPIs have one measure with the registry name, brand tokens only, bounds and overlaps, alt text, estimate labels, tab order, phone layouts, parity queries equal the generator.
- Found by the tests and fixed: two Home text boxes overlapped by 2 px; Cancelled (Lost) Rate appeared only in a tooltip (now on the Control Tower DC chart); the worst-suppliers table did not say the segment is an estimate.

## 2026-12-07: Power BI Desktop, demo data (Claude through computer use; owner signed in)

The local copy was built with `build_tmdl.py --data-root` and opened in Desktop. Queries ran against the open model through the Power BI modeling tools and `validation/run_parity.ps1` (ADOMD client from SQL Server Management Studio 22; `Add-Type` prints a loader warning, the queries still run).

- Row counts after refresh equal the Python dataset: POLine 259,922 (in-scope lines); Shipment 197,330 (arrived); SalesLine 400,312; InventoryWeek 156,000; Forecast 377,640; StockoutRisk 144,517; ExceptionFlag 14; SkuVariability 3,000; ScenarioKpi 60; ScenarioDelta 60; Supplier 500; Month 13; Category 8; Warehouse 4; Scenario 7; ScenarioMetric 10.
- Parity, largest absolute difference against the Python reference (the CSVs hold 6 decimals, so about 5e-7 is an exact match). Run twice: after an XMLA refresh, and again after Desktop's own refresh and apply.

| Query | Rows compared | Largest difference |
|---|---|---|
| whole window: 21 KPIs, no filter | 1 | 5.0e-7 |
| month: 21 KPIs x 13 months | 13 | 5.0e-7 |
| warehouse: 21 KPIs x 4 DCs x 13 months | 52 | 5.0e-7 |
| category: 21 KPIs x 8 categories x 13 months (shipment KPIs must be blank) | 104 | 5.0e-7; the two shipment KPIs blank as required |
| supplier: 21 KPIs x the first 20 suppliers, whole window | 20 | 5.0e-7 |

- Scenario cards for OTIF (line) reproduce `reports/evaluation/scenarios_demo.md`: baseline A 75.71%, largest change S5.

### Found by running it

1. Month labels, month axes and the data status line were blank. `dim_calendar.date` is a timestamp; the Month query typed `List.Min([date])` as a date, which loads as an error (null). Fixed with `Date.From`. The static tests could not see this.
2. 24 suppliers have no purchase-order lines and no segment: the segment chart showed "(Blank)". Now `no_orders`.
3. Layout: category and segment bar charts scrolled (now columns); footer cut (shortened); Scenarios note overflowed (shortened); Selected model card truncated (readable names).
4. Phone preview: stray logo arc and empty label bar on Home (removed from the phone layout), Home cards and the Methodology data box scrolled inside (taller), slicers showed no dropdown (taller). Month line charts still scroll sideways at phone width (13 categories); left as is.
5. The first Desktop refresh reported "A cyclic reference was encountered during evaluation" on `_Measures` (16 queries blocked). No measure cycle exists (checked by parsing the DAX), every table refreshed through XMLA, and three later Desktop refresh and apply runs loaded without error. Cause not found.

## 2026-12-07: Home cover image (owner request)

- The owner's image was added to Home (right of the title; the data-origin panel became three boxes under it, and the four question captions were dropped because the page cards say the same). Seen in Desktop on the desktop canvas and in the phone preview; `screenshots/01-home.jpg` replaced. Specification tests: 54 passed.

## 2026-12-07: Desktop version (M6 release review)

- Power BI Desktop 2.160.1233.0, read from the running process (`pbidesktop.exe` file version) during the release review. This process was started at 15:45 the same day and shows the Home image; the earlier M5 runs that day were not version-checked, so an update between them is not ruled out.

## 2026-12-07: published copy (owner published with Publish to web)

- Opened the public link in a browser (Claude): Home shows the cover image and the eight-page navigation; Global Control Tower with no filter shows OTIF 74.0%, fill rate 92.2%, days of supply 16.7, stockout rate 1.9%, stockout risk 9.6%, the whole-window Python values. Only these two pages were looked at.

## Not checked

- A real phone in the Power BI mobile app; the other six pages of the published copy.
- The owner has not reviewed the pages yet.
- Screen-reader behaviour (alt text and tab order are checked statically only).
