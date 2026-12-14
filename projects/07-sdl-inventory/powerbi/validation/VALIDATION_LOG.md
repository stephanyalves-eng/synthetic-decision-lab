# SDL Inventory: Power BI validation log

Only what was actually run is recorded.

## 2026-12-12: static checks (no Desktop)

`tests/integration/test_inv_powerbi_spec.py`: columns exist in the generated data, types and nullability, keys, sort-by columns, relationships resolve (many-to-one), measures reference real fields, all 27 registry KPIs have one measure with the registry name, generated files equal the generators, bounds and overlaps, alt text, DS 2.0 tokens only, phone layouts, parity queries equal the generator.

## 2026-12-12: Power BI Desktop (demo build, seed 20260107)

Local copy generated with `build_tmdl.py --out C:\Claude\SDLInventory_pbip_local --data-root <repo>\projects\07-sdl-inventory\data`, opened, Refresh now, Apply changes. The first refresh failed (19 queries blocked) because the demo data folder lacked `position_dim.parquet` (the demo build predated that table); after rebuilding the demo data the refresh succeeded.

### DAX parity

`validation/run_parity.ps1 -Port <port> -AdomdDll <SSMS 22 AdomdClient.dll>` on the refreshed model. All 27 registry measures against the Python reference CSVs:

| Query | Rows | Counts | Largest difference on money, ratios and days |
|---|---:|---|---:|
| year | 2 | 0 | 1.0e-6 (CSV rounds to 6 decimals) |
| month | 24 | 0 | 5.6e-7 |
| window | 1 | 0 | 5.0e-7 |
| warehouse | 4 | 0 | 5.0e-7 |
| category | 8 | 0 | 5.0e-7 |
| segment | 9 | 0 | 4.8e-7 |

### Home page

The Home page opened with the owner's cover image beside the title; the hero text fits its box after shortening it (first version overflowed).

### Not done

- Row counts of every table in the loaded model (the model was reopened without refresh before counting; only the facts are covered, indirectly, by the zero count differences above).
- Inspection of the six report pages on the desktop and phone layouts, slicer sync, tooltips, screenshots: the page tabs are not exposed to background control and the full-screen capture did not show the Power BI window, so nothing was clicked through. These stay unverified.


## Published report inspection (2026-12-13, Publish to web link, browser, desktop layout only)

Seven pages opened one by one at 80% zoom (pt-BR viewer locale): Home, Overview, Segmentation, Replenishment, Scenarios, Working Capital, Methodology. Every page loaded with data and the footer. Card values agree with the Python reference: service level 99.0%, turnover 4.93, days of inventory 73.9, exposure 653 Mil, OTIF 62.8%, on-time 70.2%, lead time 18.6, delay vs quote -1.6, active positions 5,202, scenario savings +413 Mil, -17 Mil, +446 Mil, +499 Mil.

Defects seen (not fixed; INVT-24):
- Scenarios: the card "Saving, I3 reduce stock only (CU)" wraps its title and clips the value (-17 Mil). Total cost shows "4 Mi" (4.35M rounded).
- Segmentation: the forecast-error chart has 45 rotated category labels and truncated method names; hard to read.
- Working Capital: the y-axis title of the exposure chart is truncated; counts of positions are labelled "Mil".
- Methodology: the published copy says "the cost frontier is flat"; the source now says "nearly flat" (republish needed).

Not inspected: the phone layouts (Publish to web serves the desktop layout), slicer and tooltip interaction, a screen reader. No screenshot files were saved.

### Interaction checks on the published report (2026-12-13)
- Tooltip: hovering the Tooling bar of "Exposure share by category" shows Category Tooling, Exposure Share 7.9%, Working Capital Exposure 136,056, Inventory Value 1,714,463; the exposure equals the Python category figure (136,056 CU). Verified.
- Cross-filter: selecting that bar filters the page: exposure card 136 Mil, inventory value 2 Mi, days of inventory 79.9, turnover 4.55; the other bars dim and the warehouse chart highlights the share. A second click clears it. Verified.
- Slicer dropdowns (Year, Month, Warehouse, Category): clicks by coordinate, by element and Enter did not open the dropdown in this browser pane, so the slicer values and the sync across pages were NOT verified (INVT-19 stays open for them).
- Screenshots (desktop layout, 800x600 browser pane, 80% zoom) saved in `powerbi/screenshots/`: 01-home to 07-methodology, 08-tooltip-overview-exposure, 09-crossfilter-overview-tooling. They show the published copy, which predates the "nearly flat" wording fix.

### Fixes for the defects above (2026-12-13, source only)
I3 card title shortened to "Saving, I3 stock only (CU)"; the I1 total-cost card shows millions with two decimals; the forecast-error chart has the demand class as category and the method as series (30 bars, not 45 labels); the axis titles of stacked column charts are off; the position counts axis shows no display unit; a second column of a clustered column chart is now a series (also changes the policy-by-scenario and savings-by-basis charts to series with a legend). The PBIP was regenerated and the spec tests pass. **Not yet opened in Desktop or republished**, so none of these fixes is verified visually.

### Slicer dropdowns on the published report (2026-12-13, second attempt)
Mouse clicks do not open the dropdowns in the browser pane, but focusing the combobox and pressing Alt+Down does; the options are then clicked.
- Year = 2024 on Overview: turnover 4.88, days of inventory 74.6, exposure 263 Mil, equal to the 2024 column of the Python KPI snapshot (4.8809, 74.5769, 262,627). Verified.
- Sync: going to Segmentation keeps Year = 2024 (the slicer shows 2024; active positions 5,262 and exposure share 2.4%, equal to the 2024 snapshot). Verified for the Year slicer between Overview and Segmentation.
- ABC class = A on Segmentation: active positions 1,473, the segment charts keep only AX, AY and AZ, turnover by ABC shows only A. Verified. The forecast-error chart does not change, as it is not related to Segment.
- Not tested: the Month, Warehouse, Category and XYZ slicers, sync of Warehouse and Category across pages, the single-select KPI slicer on Scenarios, and the Supplier slicer.
Screenshots: 10-slicer-year-2024-overview, 11-slicer-sync-segmentation-2024, 12-slicer-abc-a-segmentation.

### Republished report checked (2026-12-13, new Publish to web link)
The first embed code kept serving the old version for over 40 minutes; the owner created a new code and the repository links were replaced. On the new link: Scenarios shows "Saving, I3 stock only (CU)" with -17 Mil whole and the I1 cost as 4,35 Mi; Segmentation's forecast-error chart has the five demand classes as categories and the methods as series with a legend (30 bars); Working Capital has no y-axis title on the stacked chart, the position counts axis reads 0, 2,000, 4,000, and net saving by scenario is split by basis (simulated, theoretical) with a legend; Methodology says the frontier is "nearly flat". All four defects of INVT-24 are fixed in the published copy. Screenshots 03, 05 and 06 were replaced with the new version.
Seen and left: the series colors of the Segmentation and Scenarios charts beyond the first three (orange, blue, purple) come from the theme data colors and should be checked against the design-system tokens; the legend of the Segmentation chart is cut at the right edge (method names truncated). Not rechecked on the new link: Overview, Replenishment, Home, the phone layouts and the other slicers.

### Desktop and phone inspection (2026-12-14)
2026-12-14: Power BI Desktop (Store build) opened `SDLInventory.pbip` from the local copy with data loaded; Claude went through all seven pages on the desktop layout and the phone layout (mobile layout view, scrolled to the end on six pages, Home down to the page buttons). Values seen: service level 99.0%, turnover 4.93, days of inventory 73.9, inventory value 11M, working capital exposure 653K (Python summary 653,402), I1 cost 4.35M, I3 saving -17K. Seen and not fixed: desktop Segmentation, the forecast-error legend is cut at the right edge; desktop Scenarios, the description text box is clipped and shows a scroll bar (complete on the phone layout); phone Replenishment, category labels on the lead-time chart are shortened (Fast..., Bear...); phone Segmentation, the forecast-error chart is small with a scrolling legend. Not checked: slicers and tooltips by hand in Desktop, a real phone, a screen reader. The Auto recovery banner (recovered files from an earlier session) was left unopened.
