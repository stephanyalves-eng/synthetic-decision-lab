# SDL Inventory: design QA checklist

Status 2026-12-12. Only the Home page was seen in Power BI Desktop; everything else is checked statically by tests/integration/test_inv_powerbi_spec.py or is not verified.

| Item | Status |
|---|---|
| Colors only from the SA Design System 2.0 tokens (theme and chrome) | Verified by test |
| Standard frame (title band, nav, slicers, KPI row, primary, secondary, footer), no overlaps, inside the 1280 x 720 canvas | Verified by test |
| Alt text on every visual, synthetic footer on every page | Verified by test |
| Bar charts 96 px plus 20 px per category | Verified by test (top_n 5, three actions) |
| Phone layout generated, one column | Generated and tested statically; not seen on a phone layout in Desktop |
| Home page with the owner's cover image | Seen in Desktop (2026-12-12) |
| Six report pages rendering with data | Not verified in Desktop |
| Slicer sync, single-select KPI slicer, tooltips | Not verified in Desktop |
| Screen reader, real phone | Not verified |

## 2026-12-13 published-link pass
All seven pages were viewed on the desktop layout through the Publish to web link; defects are listed in `validation/VALIDATION_LOG.md` (INVT-24). Phone layouts, slicers and tooltips remain unverified.
