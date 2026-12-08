# SDL Performance: design and QA checklist

Run this on the built report in Power BI Desktop. Tick a box only after looking at the real report.

Desktop version: 2.160.1233.0  Date checked: 2026-12-08  Checked by: Claude (computer use, owner signed in); owner review pending

## Data and measures
- [x] Refresh from a clean `DataRoot` loads all 15 tables and `_Measures`; row counts equal the Python dataset (PnL 3,819; ProductSales 10,964; Forecast 10,380; VarianceAttribution: unit x month rows only; Elasticity 8; ScenarioKpi 48; ScenarioDelta 40; Month 36; BusinessUnit 6; Segment 4; Product 80; Account 16; CostCenter 19; Scenario 6; ScenarioMetric 8)
- [x] The five parity queries (`validation/parity_*_demo.dax`) return a largest difference below 1e-5
- [x] Selecting a Segment or a Product family makes the P&L KPIs blank (checked by the segment parity query: blank where Python has NaN)
- [x] Scenario cards reproduce `reports/evaluation/scenarios_demo.md`: baseline EBITDA 12.8 M CU, S1 -3.76 M CU
- [x] No ground-truth table in the model (Data pane lists the 15 tables and `_Measures` only; ProductSales is hidden, all its columns are hidden)
- [x] Scenario Planning shows only scenario fields; the KPI slicer has one KPI selected

## Brand and layout (SA Design System 2.0, docs/design-system/v2/tokens.json)
- [x] Palette comes only from the DS 2.0 tokens; no new color appears
- [x] Page canvas Ivory 2, cards Warm Ivory with a Stone hairline; no shadows
- [x] Line charts start at zero
- [x] Header, navigation row (seven tabs) and Home button do not overlap the data status line
- [ ] No chart scrolls on desktop (fixed for the monthly and business unit charts; the 16-account and product family bar charts still scroll, accepted)
- [x] Fonts: Newsreader titles, IBM Plex Sans interface (or the Segoe UI theme as fallback)

## Accessibility and communication
- [ ] Alt text and tab order: checked by the static tests only, not with a screen reader
- [x] Synthetic-data footer visible on every page; estimates say "estimate"; scenario results labelled as simulated
- [x] Methodology page states the limits
- [x] Home: cover image supplied by the owner (2026-12-08), background moved to Ivory 2 and edges faded by `build_cover.py`, with alt text; checked on desktop and phone blended into Ivory 2, with alt text

## Phone layout (Desktop mobile preview, not a phone)
- [x] Every page has a phone layout; titles not clipped; slicers show their dropdown
- [x] Home: title, intro, the three data-origin boxes and seven page cards without inner scroll

## Defects found in Desktop and fixed
- Footer cut off; monthly axes truncated with scrollbars; raw codes as labels; scenario card titles clipped; BU bar charts and two tables scrolled. Fixed in the generators; details in `validation/VALIDATION_LOG.md`.
- Phone (mobile view): Home title and intro scrolled inside their boxes; fixed. The P&L table scrolled sideways at phone width; replaced by a waterfall (2026-12-08), which fits the phone width.
- Owner request (2026-12-08): tables with few rows replaced (P&L waterfall, elasticity column chart with interval); the two remaining tables use muted sage headers and dark-muted bands. Checked on desktop (all four pages) and the waterfall in the phone view.
- Alt text and tab order not checked with a screen reader; no real phone.
