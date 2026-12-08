# SDL Integrity: Power BI validation log

Only what was actually run is recorded.

## 2026-12-08: static checks (no Desktop)

- `tests/integration/test_intg_powerbi_spec.py`: columns exist in the generated data, types and nullability, keys, sort-by columns, relationships resolve (many-to-one), filter columns match `kpis.select`, generated files equal the generators, measures reference real fields, all 21 registry KPIs have one measure with the registry name, case and model measures follow the Python selection rules, the DAX label filters match the Power Query labels, no text calls an alert fraud, DS 2.0 tokens only and text contrast, bounds and overlaps, alt text, estimate labels, tab order, phone layouts, parity queries equal the generator.

## 2026-12-08: Power BI Desktop (demo build, seed 20260105)

Power BI Desktop 2.160.1233.0 (installed Store package version, read after the session). Local copy generated with `build_tmdl.py --out C:\Claude\SDLIntegrity_pbip_local --data-root <repo>\projects\05-sdl-integrity\data`, opened in Power BI Desktop, Refresh now, Apply changes.

### Refresh and row counts

First refresh: one query error, `Case` (30 rows): `Record.FieldOrDefault` failed on the null outcome of the 30 open cases. Fixed in `build_powerquery.py` (a null code stays null). After the fix every table loads without error.

Row counts in the model (DAX `COUNTROWS`) against the parquet files (DuckDB `count(*)`, `rule_precision` without the IF row):

| Table | Model | Data | | Table | Model | Data |
|---|---:|---:|---|---|---:|---:|
| Month | 24 | 24 | | Case | 1,194 | 1,194 |
| Category | 8 | 8 | | ModelScore | 252,129 | 252,129 |
| Supplier | 2,015 | 2,015 | | ModelEvaluation | 18 | 18 |
| Department | 6 | 6 | | RecallByClass | 162 | 162 |
| Invoice | 252,129 | 252,129 | | PrCurve | 326 | 326 |
| Alert | 10,158 | 10,158 | | RulePrecision | 12 | 12 |
| PurchaseOrder | 80,437 | 80,437 | | ScenarioKpi | 45 | 45 |
| Payment | 25,916 | 25,916 | | ScenarioDelta | 36 | 36 |

Static tables: Rule 12, Method 6, Split 3, Scenario 5, ScenarioMetric 9. Open cases with a blank outcome: 30, as in `case_fact`.

### DAX parity

First run: every query failed on `_Closed Cases With Finding` ("the expression refers to multiple columns"): an `IF` returned a table. Rewritten as two scalar `CALCULATE` branches in `dax/measures.dax`. Then `validation/run_parity.ps1 -Port <port> -AdomdDll <SSMS 22 AdomdClient.dll>`, run twice (after the fix and on the final model):

| Query | Rows | Counts and money | Largest difference on a ratio or mean |
|---|---:|---|---:|
| year | 2 | 0 | 4.8e-7 |
| month | 24 | 0 | 5.0e-7 |
| window | 1 | 0 | 3.9e-7 |
| category | 8 | 0 | 4.6e-7 |
| models | 18 (6 methods x 3 splits) | 0 | 5.0e-7 |

The reference values are rounded to six decimals, which is the whole remaining difference. The model KPIs are blank under a year, month or category filter and when no single method is in context (the `-999` markers match a blank).

### Pages (desktop, 1280 x 720)

Defects found by looking at the pages, fixed in the generators, and checked again after regeneration:

- Cards whose title wrapped cut their value (High-risk payment exposure, Model-flagged invoices, Exposure found T4 and T5): shorter titles.
- Bar charts scrolled: Desktop gives each category at least 20 px ("Minimum category height", `preferredCategoryWidth`, cannot go lower), so eight spend categories need about 260 px. The Overview, Investigation and Case Resolution grids were re-cut so every bar chart fits its rows; short lists became column charts (Alerts by rule family).
- Long category names were cut: bar charts take up to 40% of their width for labels (`maxMarginFactor`).
- Risk tiers sorted by value (Medium, Low, High): Invoice gets a `Risk Tier Order` column built in Power Query from the labels, so tiers read High, Medium, Low.
- The review table scrolled sideways: the posting date column was dropped and the anomaly header shortened.
- Model Performance: the exposure capture chart scrolled; exposure capture joined the precision and recall chart (false positive rate in its tooltip) and the scheme class chart got the room. Labels shortened: "Top amounts (baseline)", "No-receipt billing"; legend names Precision, Recall, Exposure capture.
- Triage: interval legend reads Lower bound, Change, Upper bound; hit rate chart uses T1 to T5 with the scenario in the tooltip.
- Home: the data line wrapped and showed a scrollbar ("payments (targets)" removed).

Card values on the pages (display-rounded, e.g. 14K) agree with the Python outputs: alert rate 5.38%, 13,562 alerted invoices, 841 duplicate alerts, 1,194 cases opened, 1,164 closed, backlog 30, resolution 16.7 days, finding rate 20.8%; test split precision of the rules 23.3%, recall 87.3%, Isolation Forest recall 53.8%, rules or model 88.6%; triage exposure found T1 78.2%, T2 61.5%, T3 78.2%, T4 83.4%, T5 81.4% (`reports/evaluation/scenarios_demo.md`).

Screenshots: `screenshots/01-home.jpg` to `08-methodology.jpg`.

### Home cover image (2026-12-08, later)

The owner supplied a cover image. After `build_cover.py` and regeneration, the Home page was opened again in Desktop (refresh, apply changes): the image keeps its proportions, the cream edge blends into the canvas, and it does not overlap the title, intro or the data-origin boxes. Phone layout: the image sits full width below the intro text without cropping. `screenshots/01-home.jpg` retaken.

### Phone layout (Desktop mobile view)

Home, Overview, Model Performance and Investigation Triage looked at. Titles are not clipped, slicers show their dropdown, KPI cards are one per row. Fixed: the Home data line had an inner scrollbar (taller box) and the eight-category bar chart scrolled (phone bar charts 340 px). Known limit: on the 320 px phone width the column charts with six to nine categories and several series (methods, scheme classes) shorten their axis labels; the full names are in the tooltips and on the desktop layout.

### Filter row (2026-12-08, later)

Owner request: the filter row left empty space on four pages. Fraud Risk Overview and Case Resolution (three filters) get a short note in the free space, as Model Performance and Investigation Triage already have; Exception Monitoring and Transaction Investigation (four filters) get wider filters (301 px) across the row. Checked in Desktop after refresh: the Case Resolution note first wrapped to three lines and scrolled, so it was shortened; every note now fits in two lines. Phone layout of Case Resolution: the note shows in full. Screenshots 02, 03, 04 and 06 retaken.

