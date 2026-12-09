# SDL Quality: design and QA checklist

Run this on the built report in Power BI Desktop. Tick a box only after looking at the real report.

Desktop version: 2.160.1233.0  Date checked: 2026-12-08  Checked by: Claude (computer use), demo build  Results in `validation/VALIDATION_LOG.md`

## Data and measures
- [x] Refresh from a clean `DataRoot` loads all 23 tables and `_Measures`; row counts equal the Python dataset
- [x] The five parity queries (`validation/parity_*_demo.dax`) return a largest difference below 1e-5 (counts and money 0)
- [x] Capability KPIs are blank under a month or year; Cpk only for one assessed stream (year checked on the Overview; Cpk shown for the assessed default stream)
- [x] Scenario cards reproduce `reports/evaluation/scenarios_demo.md`
- [x] No ground-truth table in the model (the 20 loaded tables listed in the log)
- [ ] Improvement Scenarios shows only scenario fields; the KPI slicer has one KPI selected; the Stream slicer has one stream selected and is synced between Process Stability and Capability Analysis (one KPI and one stream seen selected; changing the stream was not tried in Desktop, sync settings checked by the spec test)

## SPC
- [x] Control charts show the subgroup value with the Phase I centre line and control limits; no specification line on them
- [ ] The capability histogram shows the bins outside the specification in a second color; no control limit on it (no control limit seen; the stream checked had no bin outside the specification, so the second color was not seen)
- [x] The chart description card names the chart type, subgroup size and scale

## Brand and layout (SA Design System 2.0, docs/design-system/v2/tokens.json)
- [x] Palette comes only from the DS 2.0 tokens; no new color appears
- [x] Page canvas Ivory 2, cards Warm Ivory with a Stone hairline; no shadows
- [x] Line charts start at zero, except the location control chart (`axis: data`, ADR-039), which was unreadable from zero
- [x] Header, navigation row (seven tabs) and Home button do not overlap the data status line
- [x] No chart scrolls on desktop
- [x] Fonts: Newsreader titles, IBM Plex Sans interface (or the Segoe UI theme as fallback)

## Accessibility and communication
- [x] Alt text and tab order (static tests only; not checked with a screen reader)
- [x] Synthetic-data footer visible on every page; estimates say "estimate"; scenario results labelled as simulated
- [x] Methodology page states the limits
- [x] Home: the owner's cover image, blended into Ivory 2, beside the title with no overlap (desktop and phone)

## Phone layout (Desktop mobile preview)
- [x] Every page has a phone layout; titles not clipped; slicers show their dropdown
- [x] Home: title, intro, the three data-origin boxes and seven page cards without inner scroll
