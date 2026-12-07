# SDL Flow: Power BI validation log

Only what was actually run is recorded.

## 2026-12-07: static checks (no Desktop)

- `tests/integration/test_flow_powerbi_spec.py` (51 tests): columns exist in the generated data, types, keys, relationships, generated files equal the generators, measures reference real fields, brand tokens only, bounds and overlaps, alt text, tab order, phone layouts.
- The generated model loads offline in the Power BI modeling tools (16 tables, 66 measures, 19 relationships).

## 2026-12-07: Power BI Desktop, demo data, model opened by the project owner

Queries were run against the open model through the Power BI modeling tools and `validation/run_parity.ps1` (ADOMD).

- Row counts after refresh equal the Python dataset: MachinePeriod 7,300; LineDay 1,095; OrderFlow 6,000; ProductionEvent 26,915; DowntimeEvent 59,439; MaintenanceEvent 4,817; Date 365; Product 40; Machine 20; Line 3; ScenarioKpi 162; ScenarioDelta 144.
- Parity, largest absolute difference against the Python reference (the CSVs hold 6 decimals, so about 5e-7 is an exact match):

| Query | Rows compared | Largest difference |
|---|---|---|
| plant: 17 KPIs x 12 months | 12 | 5.0e-7 |
| line: 17 KPIs x 3 lines x 12 months | 36 | 5.0e-7 |
| station: 17 KPIs x 5 stations x 12 months (order and line KPIs must be blank) | 60 | 5.0e-7; the six plant-level KPIs are blank as required |
| flow: utilization, starved, blocked, flow score, queue wait x line x station x (whole window and 12 months) | 195 | 5.0e-7 |
| loss: minutes per loss category, whole window | 7 | 5.0e-7 |

- Scenario measures for Manufacturing Lead Time reproduce `scenarios_demo.md`: D1 -7.8 h (-9.1 to -6.5), E2 +335.8 h, D2 not distinguishable.

### Found by running it

1. The first parity query compared nothing: the reference column `[loss]` (and `[line]`, `[station]`) resolved to the model columns of the same name. Reference columns are now prefixed `r_`.
2. `Scenario Reading` failed on the Capacity Simulation page ("MAX cannot work with Boolean"), shown as "Error fetching data for this visual". Fixed with a COUNTROWS test and checked on all nine scenarios.
3. Small tables (3 to 9 rows) were replaced by charts (see README).

## 2026-12-07: visual inspection by the project owner (Desktop)
Owner sent screenshots of Home, Executive, Bottleneck, Downtime, Simulation and Line Detail. Defects found and fixed: Line slicer forced to Line 1 by a shared sync group; scenario charts cut with scrollbars (now column charts by scenario key); Home intro text overflow. After regeneration the owner confirmed the pages are fine. See DESIGN_QA_CHECKLIST.md.

## 2026-12-06: inspection by Claude in the open Desktop (computer use)
OEE & Losses, Methodology, Executive, Simulation and the phone layouts of Home, Simulation and Methodology were looked at on screen. Fixed after seeing them: Loss Pareto and share-of-PPT charts as columns (7 categories, no scroll), Methodology boxes, Executive throughput card title, Simulation note, Home phone hero title. Applied through Desktop's 'Apply external changes'; the Executive card and Home phone title fixes were regenerated but not looked at again.

## 2026-12-06: phone pass and screenshots (Claude, computer use)
Reviewed the mobile preview of every page; fixed the month axis, bar chart heights and Methodology boxes. Eight real Desktop captures saved in `screenshots/`. Owner published the report (public link in the project README).

## Not checked

- The phone layouts on a real phone (the Desktop mobile preview was reviewed for all pages). The owner reported republishing the report on 2026-12-07 after the last layout changes; the published copy was not re-inspected.
- Desktop version was not recorded.
