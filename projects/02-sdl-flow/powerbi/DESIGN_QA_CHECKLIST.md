# SDL Flow: design and QA checklist

Run this on the built report in Power BI Desktop. Tick a box only after looking at the real report, and note the Desktop version used. Ticked items were seen in real Desktop screenshots sent by the project owner (2026-12-07) and confirmed by them after the fixes below; unticked items are not yet checked. OEE & Losses and Methodology were inspected by Claude through computer use in the open Desktop on 2026-12-06 (all eight page tabs exist). Phone layouts: only Home, Simulation and Methodology were looked at; the rest are not yet inspected.

Desktop version: not recorded  Date checked: 2026-12-07 (desktop pages)  Checked by: project owner, with screenshots

## Data and measures
- [x] Refresh from a clean `DataRoot` loads all 16 tables with row counts equal to the Python dataset (verified 2026-12-07 for 13 tables by COUNTROWS; Loss, Scenario and ScenarioMetric are static)
- [x] The five parity queries (`validation/parity_*_demo.dax`) return a largest difference below 1e-5 (verified: 5e-7)
- [ ] With no Month selected the KPIs equal the whole-window values in `reports/quality/kpi_snapshot_demo.md`
- [x] Selecting a Station or Machine makes order and line KPIs blank (yield, lead time, throughput, WIP, plan adherence, on-time) (verified through the station parity query)
- [ ] MTBF is blank, not zero, where there is no failure
- [ ] Flow Rule Station and Utilization Rule Station agree with `reports/evaluation/bottleneck_demo.md` for each line
- [x] Capacity Simulation shows only scenario fields; the KPI slicer always has one KPI selected
- [ ] No ground-truth field is visible anywhere (no `gt_` table in the model)

## Brand and layout (from the Stephany Alves Design System)
- [x] Palette comes only from the imported tokens; no new color appears
- [x] Page background Ivory; cards with a 1 px hairline border; no shadows
- [ ] Charts: row gridlines only, labelled axes, zero baseline
- [x] Fonts render (IBM Plex Sans installed, or the Segoe UI theme applied)
- [x] Header, navigation row (seven tabs) and Home button do not overlap the data status line
- [x] Home page: no clipped text (card navigation by click not recorded)

## Accessibility and communication
- [ ] Alt text on every visual; tab order follows reading order
- [x] Synthetic-data notice visible on every page seen (Home, Executive, Bottleneck, Downtime, Simulation, Line Detail); scenario results labelled as simulated
- [x] Every page title says what the page is for; Methodology page states the limits (Methodology seen in Desktop)

## Phone layout
- [ ] Every page has a phone layout; titles are not clipped (seen: Home, Simulation, Methodology; not yet the other pages) (88 px bar if a title wraps to two lines)
- [x] KPI cards one per row (preview); Home cards tappable not tested on a phone

## Defects found in the owner's screenshots and fixed (2026-12-07)
- Line slicer stuck on Line 1 on every page: the single-select slicer of Line Detail shared a sync group with the others. It now has its own group (`Line.Line.single`).
- Scenario bar charts showed 5 of 9 scenarios with a scrollbar: now column charts keyed by scenario letter, names in the tooltip. Axis titles removed from bar charts.
- Home intro text overflowed its box: 11 pt.
- Open: footer text looked cut at the bottom edge in the screenshots (possibly the capture crop).
- Found with computer use: Loss Pareto hid its 7th category (now columns); Methodology KPI text clipped (boxes resized); Executive throughput card title wrapped and clipped the value (title shortened); Simulation note overflowed (shortened); Home phone hero title clipped (taller box).
- Open (minor): on the phone the Data origin card on Simulation truncates its text.
- Phone pass (Claude, Desktop mobile preview): month axes now use short names (Jan to Dec) so labels are not cut; bar charts on the phone are taller so they do not scroll; Methodology text boxes taller. Footer text was clipped on desktop (box 24 px): now 32 px.
- Desktop pass: Bottleneck utilization chart, Downtime cause-code and machine charts and Line Detail machine chart are columns, so all categories show without a scrollbar.
