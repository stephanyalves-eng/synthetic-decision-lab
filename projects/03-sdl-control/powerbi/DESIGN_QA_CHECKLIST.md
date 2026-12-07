# SDL Control: design and QA checklist

Run this on the built report in Power BI Desktop. Tick a box only after looking at the real report. Ticked items were checked by Claude through computer use in the open Desktop on 2026-12-07 (project owner signed in), on the demo dataset; unticked items are not yet checked.

Desktop version: 2.160.1233.0 (read from the running process during the M6 review)  Date checked: 2026-12-07  Checked by: Claude (computer use), not yet by the owner

## Data and measures
- [x] Refresh from a clean `DataRoot` loads all 17 tables; row counts equal the Python dataset (POLine 259,922 in scope; Shipment 197,330 arrived; SalesLine 400,312; InventoryWeek 156,000; Forecast 377,640; StockoutRisk 144,517; ExceptionFlag 14; SkuVariability 3,000; ScenarioKpi 60; ScenarioDelta 60; Supplier 500; Month 13; Category 8; Warehouse 4; Scenario 7)
- [x] The five parity queries (`validation/parity_*_demo.dax`) return a largest difference below 1e-5 (verified: 5e-7)
- [x] With no filter the 21 KPIs equal the whole-window Python values (`parity_whole_demo.dax`)
- [x] Selecting a Category makes the two shipment KPIs blank (category parity query)
- [x] Scenario cards reproduce `reports/evaluation/scenarios_demo.md` for OTIF (line): baseline A 75.71%
- [x] No ground-truth table in the model (Data pane lists the 16 tables and `_Measures` only)
- [x] Scenarios page shows only scenario fields; the KPI slicer has one KPI selected

## Brand and layout (from the Stephany Alves Design System)
- [x] Palette comes only from the imported tokens; no new color appears
- [x] Page background Ivory; cards with a 1 px hairline border; no shadows
- [x] Line charts start at zero (seen on all month charts)
- [x] Header, navigation row (seven tabs) and Home button do not overlap the data status line
- [x] No chart scrolls on desktop (category and segment charts are columns)
- [ ] Fonts: IBM Plex Sans rendering not confirmed against the Segoe UI theme

## Accessibility and communication
- [ ] Alt text and tab order: checked by the static tests only, not with a screen reader
- [x] Synthetic-data footer visible on every page; estimates say "estimate" in their titles; scenario results labelled as simulated
- [x] Methodology page states the limits
- [x] Home cover image (supplied by the owner) renders on desktop and phone, edges blended into Ivory, with alt text

## Phone layout (Desktop mobile preview, not a phone)
- [x] Every page has a phone layout; titles not clipped; slicers show their dropdown
- [x] Home: title, intro, cover image, the three data-origin boxes and seven page cards without inner scroll
- [x] Methodology text boxes without inner scroll
- [ ] Month line charts scroll sideways on the phone (13 months at 320 px); accepted, not fixed

## Defects found in Desktop and fixed (2026-12-07)
- Month labels and the data status line were blank: the calendar date is a timestamp and Power Query typed the month start as a date, which loaded as an error (null). Now `Date.From`.
- 24 suppliers without purchase orders showed as "(Blank)" in the segment chart: labelled `no_orders`.
- Category and segment bar charts scrolled: now column charts. The footer wrapped to two lines and was cut: shortened. The Scenarios note overflowed: shortened.
- Selected model card truncated `exponential_smoothing`: the measure returns a readable name.
- Phone: stray logo, wordmark and empty label bar on Home removed; Home cards, Methodology data box and slicers taller.
- A first refresh in Desktop reported "A cyclic reference was encountered during evaluation" for `_Measures`; a refresh through XMLA, and every later refresh and apply in Desktop, loaded without error. Cause not found.
