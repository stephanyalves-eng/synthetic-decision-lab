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
