# SDL Integrity: design and QA checklist

Run this on the built report in Power BI Desktop. Tick a box only after looking at the real report.

Desktop version: Power BI Desktop 2.160.1233.0 (the installed Store package, read after the session)  Date checked: 2026-12-08  Checked by: Claude (computer use), results in `validation/VALIDATION_LOG.md`

## Data and measures
- [x] Refresh from a clean `DataRoot` loads all 21 tables and `_Measures`; row counts equal the Python dataset
- [x] The five parity queries (`validation/parity_*_demo.dax`) return a largest difference below 1e-5 (counts and money 0, ratios at most 5e-7)
- [x] Model KPIs are blank under a month, year or category filter and when no single method is in context (window and category parity queries)
- [x] Triage cards reproduce `reports/evaluation/scenarios_demo.md` (T1 78.2%, T2 61.5%, T3 78.2%, T4 83.4%, T5 81.4% of test exposure found)
- [x] No ground-truth table in the model
- [x] Investigation Triage shows only scenario fields; the KPI slicer has one KPI selected; Model Performance has one evaluation period selected (test by default)

## Brand and layout (SA Design System 2.0, docs/design-system/v2/tokens.json)
- [x] Palette comes only from the DS 2.0 tokens; no new color appears (static test plus a look at every page)
- [x] Page canvas Ivory 2, cards Warm Ivory with a Stone hairline; no shadows
- [x] Line charts start at zero
- [x] Header, navigation row (seven tabs) and Home button do not overlap the data status line
- [x] No chart scrolls on desktop (after the fixes in the log)
- [x] Fonts: Newsreader titles, IBM Plex Sans interface (or the Segoe UI theme as fallback)

## Accessibility and communication
- [x] Alt text and tab order (static tests only; no screen reader was used)
- [x] Synthetic-data footer visible on every page; estimates say "estimate"; triage results labelled as simulated; no text calls an alert fraud
- [x] Methodology page states the limits
- [x] Home: the cover picture is the owner's (supplied 2026-12-08, blended into Ivory 2 by `build_cover.py`); checked on the desktop and phone layouts

## Phone layout (Desktop mobile preview, not a phone)
- [x] Every page has a phone layout; titles not clipped; slicers show their dropdown (Home, Overview, Model Performance and Triage looked at; the rest checked by the static test)
- [x] Home: title, intro, the three data-origin boxes and seven page cards without inner scroll
- Known limit: column charts with many categories and several series (Model Performance) shorten their axis labels at phone width; full names are in the tooltips
