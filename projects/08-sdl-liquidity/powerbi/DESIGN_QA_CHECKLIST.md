# SDL Liquidity: design QA checklist

Status: see `validation/VALIDATION_LOG.md` for what was inspected in Power BI Desktop. Items marked "test" are checked statically by tests/integration/test_liq_powerbi_spec.py.

| Item | Status |
|---|---|
| Colors only from the SA Design System 2.0 tokens (theme and chrome) | Verified by test |
| Standard frame (title band, nav, slicers, KPI row, primary, secondary, footer), no overlaps, inside the 1280 x 720 canvas | Verified by test |
| Alt text on every visual, synthetic footer on every page | Verified by test |
| Bar charts 96 px plus 20 px per category | Verified by test |
| Phone layout generated, one column | Tested statically; first screen of the forecast page seen in Desktop phone view, the rest not inspected |
| Pages rendering with data in Desktop | Verified 2026-12-13, all 7 pages, screenshots in `screenshots/` |
| Slicer sync, single-select slicers, tooltips | Rendered state checked (Scenario and KPI slicers single-select, interaction filter on the stress page); dropdown use and tooltips not exercised by hand |
| Screen reader, real phone | Not verified |
