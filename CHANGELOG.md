# Changelog

## [0.17.0] - 2026-11-22: model v1.2, band hysteresis (RISK-22)

### Changed
- `risk_model.yaml` v1.2: `band_hysteresis_points: 2`. The reported band (`band`) moves only when the score is more than 2 points past a cut-off; the plain cut-off band is kept as `band_raw`. v1.1 archived in `model_history/`. ADR-016.
- Month-to-month band changes on the demo data: 12.5% to 8.5%. Dec 2025: High or Critical 11.2% (11.25% plain), worsened in 12 months 22.4% (24.0% plain); other KPIs unchanged.
- Calibration measures band shares on `band_raw`. Methodology page text updated. Reason-code OTD text rounded to one decimal (RISK-33).

### Verified
- 240 tests pass. Demo data regenerated (69 checks, 0 errors). In Desktop 2.159 High-Risk Supplier % and Suppliers Worsened vs 12M match the Python reference in all 24 months (difference 0); seven screenshots retaken.

### Not done
- Hysteresis margin is a judgment call, not tuned against real outcomes. Committed after this entry only if the owner asks.

## [0.16.0] - 2026-11-22: initial commit, first CI run, SDL Risk checklist passed

- Initial commit 6ff750a pushed to a private GitHub repository. First CI run green on Python 3.11 and 3.12.
- RELEASE_CHECKLIST.md: 13 of 13 items done for 01-sdl-risk.

## [0.15.9] - 2026-11-22: model card (RISK-09)

- `projects/01-sdl-risk/docs/model_card.md` written for the rule-based score (no ML model). Includes a weight sensitivity run (each weight x0.75 and x1.25, 31 Dec 2025): 2% to 6% of suppliers change band; the unperturbed recomputation reproduces every stored score and band.
- Release checklist: 12 of 13 done; only the first CI run is open.

## [0.15.8] - 2026-11-22: RISK-17/18 closed, screenshots retaken

- RISK-17 and RISK-18 were already implemented and tested; backlog corrected with evidence.
- Seven screenshots retaken from the final layout (VALIDATION_LOG run 12). Found: unrounded number in a Supplier Detail reason-code detail (RISK-33; code fixed, demo data not regenerated).
- Release checklist: 11 of 13 done; open: RISK-09 and the first CI run.

## [0.15.7] - 2026-11-22: standard layout template, README, executive summary, release review

### Added
- `templates/powerbi-standard-layout/`: the approved SDL Risk layout as the standard for later projects (spec, generator snapshots, example page spec, QA checklist, monogram); ADR-015. Ruff skips `templates/`.
- `projects/01-sdl-risk/README.md` rewritten from the real outputs; `reports/executive/executive_summary.md`; `assets/publication/case_study.md` and `linkedin_post_draft.md` (drafts, not published).
- RELEASE_CHECKLIST.md: item-by-item review of 01-sdl-risk with evidence.

### Found
- `requirements-lock.txt` installs on Python 3.12 only (numpy 2.5.5 has no 3.11 build). CI installs `requirements.txt` ranges, which pass on 3.11 and 3.12 locally.

### Result
- SDL Risk is **not released**: RISK-17, RISK-18, RISK-09, retaking screenshots and a first CI run remain.

## [0.15.6] - 2026-11-22: slicers, title band and cover on the Home

### Changed
- Slicers 58 px high (the "All" text was cut), KPI cards and primary charts re-spaced; pages are top-aligned so the title band touches the top edge; the area around the page is Deep Forest; cover image sits under the band.
- Pages use page schema 2.1.0 with `displayArea.verticalAlignment = Top`.

### Note
- A PBIP stores no data: after opening the project, use Refresh (twice if a banner says tables are incomplete) or all visuals show (Blank). Verified in Desktop after refresh: Executive Overview and Risk Matrix show values.


## [0.15.5] - 2026-11-22: keyboard and Tab checked in the Power BI service

### Added
- `VALIDATION_LOG.md` run 11: a scratch copy was published to the owner's My workspace and tested in Chrome. Tab order matches Desktop, a slicer was opened, set and cleared by keyboard alone (values equal Python), a navigation link was activated with Enter, and the Supplier Detail page was reached by keyboard through the context menu (Shift+F10, Drill-through). No code change.

### Found
- After a navigation, focus returns to the start of the report, so the nine header stops come before the first slicer on every page; the title and wordmark are tab stops without alt text.

### Not done
- Screen-reader reading, other browsers, the other slicers by keyboard. The published scratch copy (report and semantic model) was deleted from My workspace afterwards.

## [0.15.4] - 2026-11-22: tab order and keyboard checked on the new layout

### Added
- `VALIDATION_LOG.md` run 10. Tab order read in Desktop on Methodology, Executive and Home (reading order on all three); the Month slicer operated by keyboard alone (Ctrl+Right Arrow, Enter, Down Arrows, Space; result equals Python); a navigation button activated with Ctrl+Enter. No code change.

### Found
- In edit mode Tab did not move from a selected Home button and jumped back to the wordmark from a navigation button; not investigated, may be edit-mode behavior.

### Not done
- Keyboard behavior and screen-reader reading in the Power BI service, focus indicators, the Category / Severity / Assessment rating slicers.

## [0.15.3] - 2026-11-22: fewer decorative visuals, first loads re-measured

### Changed
- The header band is now the page-title text box (full width, centered title) instead of a separate rectangle; each Home card is one rounded text box plus icon plus a transparent button (3 visuals instead of 6); the arrow images and metadata icons on Home are removed; the Home label is one box. Generated visuals 203 to 176 (Home 57 to 36).
- Found on screen and fixed: a first version with a filled button on top hid the card text and icon; the label box overflowed vertically and got a taller box.

### Measured
- First page loads in Desktop (no slicers), new layout: longest item per page Home 240, Executive 441, Risk Matrix 867, Due Diligence 613, Audit 544 ms. The old layout, rebuilt and measured in a clean session the same way: Home 297, Executive 412, Risk Matrix 858, Due Diligence 643, Audit 528 ms. So the earlier 1.1 to 1.3 s loads were caused by the loaded machine (about a dozen Desktop windows open), not by the decorative visuals; the cut is neutral on the analytical pages and about 15 to 20% quicker on Home.

- Supplier Detail (opened by drill-through) longest item 541 ms; Methodology longest item 174 ms. Supplier Detail with no supplier chosen (not reachable by viewers) reached 1,098 ms because its tables list every row.

### Not done
- Tab order and keyboard on the new layout, other suppliers on Supplier Detail.

## [0.15.2] - 2026-11-22: slicers and performance re-checked after the redesign

### Added
- `VALIDATION_LOG.md` run 8: slicer selections on the redesigned report compared with pandas (all equal; two new combinations) and Performance Analyzer timings for all pages except Supplier Detail and Methodology. No code change.

### Found
- First page loads rose after the redesign (longest item per page 749 to 1,313 ms against 347 to 807 ms before); the Risk Matrix and Due Diligence first loads are over the 1 s bar used earlier. Probably the extra 11 to 13 visuals per page; not isolated.

### Not done
- Tab order and keyboard on the new layout, Category / Severity / Assessment rating slicers, Supplier Detail and Methodology timings, the Power BI service.

## [0.15.1] - 2026-11-22: SDL Risk Home cover image

### Changed
- The Home page cover is now `assets/brand/Checklist de Compliance com Escudo Verde.png`, registered as a byte-identical report image (replaces the green panel with the large monogram). `build_tmdl.py` can now write binary resources. Suite still 224 passed. Inspected on the Home page in Desktop. A faint edge showed where the image's cream met the page background, so `powerbi/build_cover.py` writes `compliance-checklist-shield-blended.png` (edges faded to the Ivory token; the original is kept) and the report uses that; `screenshots/01-home.jpg` was retaken. Links were then clicked from Methodology and Supplier Detail as well (all work).

## [0.15.0] - 2026-11-22: SDL Risk report redesign (header, navigation, Home)

### Added
- `powerbi/build_chrome.py`: Deep Forest header with the official monogram, single page title and Home button; five-tab navigation with the current page highlighted; new Home page (the report's first and active page) with five navigation cards and a data / coverage / model strip read from the configuration; line icons drawn for the report. Generated pages grew from 6 to 7 and visuals from 91 to 203.
- `powerbi/assets/brand/sa-monogram-c2-forest.svg` (the project's logo, used as is), `powerbi/DESIGN_IMPLEMENTATION.md`, real screenshots in `powerbi/screenshots/`, `powerbi/validation/baseline_pre_redesign.json`.
- 5 new tests (suite now 224): Home and card targets, logo / Home button / navigation / one title per page, registered images and the unmodified logo, no data fields in the chrome, and a regression test that the semantic model, measures and every original visual are unchanged.

### Changed
- Pages renamed "Supplier Risk Matrix" and "Audit & Remediation"; layout frame moved down; tables alternate Ivory 2 and light sage; cards use Ivory 2 with radius 6; risk bands read forest, sage, ochre, red; footer no longer cites a page number.
- Colors come from the repository tokens, which differ from the hex values in the redesign brief (see ADR-014).

### Found by looking at it in Desktop
- Button formatting stored the wrong way (empty boxes), semi-transparent fills, clipped text boxes, a truncated status chip and a navigation row too close to the slicers. Fixed; see `powerbi/validation/VALIDATION_LOG.md` run 7.

### Not done
- KPI and tab icons, mobile layouts, re-running slicer / keyboard / performance checks on the new layout, the Power BI service.

## [0.14.0] - 2026-11-22: SDL Risk Performance Analyzer run

### Added
- Performance Analyzer timings recorded in Desktop on the demo data for 4 of the 6 pages (`powerbi/validation/VALIDATION_LOG.md`, run 6): every visual under 1 s, slowest 807 ms. No code change was needed.

### Not done
- Supplier Detail and Methodology timings, timings with slicers set, stress data, the Power BI service, repeat runs; slicer dropdown by keyboard alone, screen reader, mobile layouts, committed screenshots.

## [0.13.0] - 2026-11-22: SDL Risk keyboard tab order

### Changed
- `tabOrder` is now `n_visuals - index`. Desktop's Selection pane lists tab order from the highest value down, so the earlier `tabOrder = index` put the footer first and the title last on every page.
- 1 new test (suite now 219): each page's tab order reads top to bottom, left to right.

### Not done
- Slicer dropdown by keyboard alone, keyboard behavior in the service, screen reader, Performance Analyzer, mobile layouts, committed screenshots. Tab order was read in Desktop on the Executive page only (the other pages use the same code).

## [0.12.0] - 2026-11-22: SDL Risk chart tooltips

### Added
- `tooltip_measures` / `tooltip_columns` in `report/pages.yaml`, emitted as the "Tooltips" field well by `build_pages.py`; 9 charts carry tooltips (trend lines, category, country and criticality bars, scatter).
- 1 new test (suite now 218): tooltips only on charts and never repeat a plotted measure.

### Found by hovering in Desktop
- A band-chart tooltip repeated the plotted count and a column-based scatter tooltip rendered as one crowded line; both removed.

### Not done
- Keyboard navigation, screen reader, Performance Analyzer, mobile layouts, committed screenshots. Tooltip values were not recomputed independently, and the country bars and Supplier Detail trend were not hovered.

## [0.11.0] - 2026-11-22: SDL Risk slicers and cross-filtering tested in Desktop

### Changed
- Month, Criticality, Country and Category slicers are synced across the dashboard pages (`syncGroup`); the Month slicers filter out the blank month created by burn-in rows.
- `Risk-Weighted Exposure Rate` now divides by a new hidden measure `Spend 12M Scored` (spend of scored suppliers), matching the Python reference. Unfiltered values and KPI parity are unchanged.
- Methodology page states which slicers reach which figures (the Risk band slicer filters score-based figures only).
- 2 new tests (suite now 217): slicer sync and the not-blank Month filter; the exposure-rate denominator.

### Found by operating the slicers in Desktop
- A "(Blank)" month option, slicers not carrying between pages, and an exposure rate of 2.5% (Python 48.0%) under a Risk band filter. Static tests had passed. Results are checked against an independent pandas calculation in `powerbi/validation/VALIDATION_LOG.md` (run 3).

### Not done
- Tooltips, keyboard and screen-reader checks, Performance Analyzer, mobile layouts, committed screenshots (RISK-28, RISK-30, RISK-31).

## [0.10.0] - 2026-11-22: SDL Risk report pages built and inspected in Desktop

### Added
- `powerbi/build_pages.py`: generates the six PBIR pages (91 visuals) from `report/pages.yaml`, including real top-N and measure visual filters, sorting, zero-based line axes, a hidden drill-through page, and measure-driven card titles. `build_tmdl.py` now writes the whole PBIP, report included.
- A disconnected `Driver` table and the `Avg Contribution` selector measure (score-drivers chart); 7 new measures (38 total): `Avg Contribution`, four `Selected ...` text measures for the detail header, two score-card titles.
- 4 new tests and updates to existing ones (suite now 215): every spec visual generated, every field in every visual.json exists in the model, layout and formatting rules, drill-through binding.

### Changed
- Layout frame: slicers 48 px, KPI row at y 112, primary row 216 to 472, footer 24 px tall.
- Count measures (open critical findings, open findings, overdue corrective actions, audits) show 0 instead of blank when a date is in context; KPI parity unchanged.
- Generator: country names are plain "Country 01" (no "(synthetic)" suffix).

### Found by looking at the pages in Desktop
- A hand-written drill-through binding made the report fail to load; fixed by copying the format Desktop itself wrote. A two-measure card, a one-dot scatter, blank count cards, unreadable drivers axis, truncated country labels, non-zero line axes and clipped slicers, footer and header cards: all fixed. See `powerbi/validation/VALIDATION_LOG.md`.

### Not done
- Slicer and cross-filter behavior, tooltips, keyboard and screen-reader checks, performance timings, mobile layouts, committed screenshots (RISK-28, RISK-30, RISK-31).

## [0.9.0] - 2026-11-22: SDL Risk model validated in Power BI Desktop

### Added
- `powerbi/build_tmdl.py` and the generated `powerbi/pbip/` project (TMDL semantic model, report stub with the brand theme registered, placeholder `DataRoot`).
- `powerbi/validation/` with the parity query builder, the generated `parity_demo.dax` and `VALIDATION_LOG.md`.
- 5 tests (suite now 211): committed project equals the generator, no machine path or cache committed, TMDL declares every table, measure and relationship, theme registered, parity query current.
- `.gitignore` entries for Power BI caches.

### Verified in Desktop 2.159 (model only)
- TMDL loads; full refresh through the Power Query scripts reproduces every Python row count; all 31 measures execute; all 10 KPI measures match the Python reference at all 24 month-ends (largest difference 6e-7); supplier-to-portfolio exposure reconciles; the theme registers and the page background renders as Ivory.

### Fixed
- Blank Date member (burn-in rows) made three measures return false values (overdue due diligence 100%, critical coverage 0%, suppliers without due diligence 2,000): found only by running it. `Current DD Flag` and `Suppliers Without Current DD` now return blank without a date.
- Report stub used an invalid `layoutOptimization` property and a string `reportVersionAtImport`.

### Not done
- Report pages not built or rendered; Segoe theme not imported; no mobile layouts.

## [0.8.0] - 2026-11-22: SDL Risk Power BI specification

### Added
- `projects/01-sdl-risk/powerbi/`: model spec (3 dimensions, 7 facts, 18 relationships), 31 DAX measures, 10 generated Power Query scripts plus the `DataRoot` parameter, two themes generated from brand tokens, a 6-page layout spec (91 visuals with coordinates and alt text), README with build steps, and a design QA checklist.
- Generators `build_powerquery.py` and `build_theme.py`; tests fail if generated files drift from the spec.
- 30 tests (suite now 206): spec against generated data, relationship resolution, one active relationship per fact and dimension, every KPI mapped to a measure, DAX references, blank-date guard, brand-token-only colors, layout bounds and overlaps, alt text, synthetic labelling.

### Not done
- Nothing was opened or run in Power BI Desktop; DAX unexecuted; no PBIP or PBIX; no rendered wireframes or mobile layouts (ADR-012, RISK-27, RISK-28).

## [0.7.0] - 2026-11-22: SDL Risk KPI registry

### Added
- `projects/01-sdl-risk/src/analytics/kpis.py`: 10 KPIs (the 9 in the blueprint plus a risk-weighted exposure rate) with as-of definitions, filters, expected behavior and reference implementations; `migration_matrix`, `supplier_exposure`, `compute_monthly`.
- `docs/kpi_catalog.md` generated from the registry; a test fails if it drifts.
- Build now writes `reports/quality/kpi_monthly_<env>.csv` (reference series for DAX parity) and `kpi_snapshot_<env>.md`.
- 11 tests (suite now 176): hand-computed values for every KPI, later events ignored, NaN not zero when undefined, registry hygiene, agreement with score reason codes, supplier-to-portfolio reconciliation.

### Changed
- Shared `KpiDefinition` gained optional `filters` and `behavior`; the catalog renderer now writes a summary table plus one section per KPI.

### Findings
- Open critical findings climb from 25 to 59 over the window (RISK-25). Demo KPIs at 2025-12-31: average score 23.1, high-risk share 11.3%, overdue due diligence 9.6%, risk-weighted exposure 22.9% of spend.

## [0.6.0] - 2026-11-22: SDL Risk model v1.1

### Changed
- `risk_model.yaml` to version 1.1: band cut-offs 25/50/75 to 20/40/60 (ADR-011). Nothing else in the model changed. v1.0 archived in `model_history/`.
- Demo `risk_assessment` rebuilt; bands on mature rows: low 49.0%, medium 40.5%, high 9.2%, critical 1.2% (was 62.5 / 33.3 / 4.1 / 0.1).

### Added
- Tests (suite now 165): v1.1 differs from archived v1.0 only in version and bands; band boundaries at 20/40/60; band shares of the issued model inside the reported ranges at 500-supplier scale.

### Findings
- Band churn rose (Dec 2024 to Dec 2025: 44.3% change band vs 33.3%; month to month 12.2% vs 9.5%). RISK-22 stays open.

## [0.5.0] - 2026-11-22: SDL Risk realism calibration

### Added
- `calibration_targets.yaml` (proposed, pending owner review): 18 enforced plausibility ranges plus 4 informational band ranges.
- `src/generation/calibration.py` and a calibration report written by the build (`reports/quality/calibration_<env>.md`).
- `tests/integration/test_risk_calibration.py` (suite now 162): enforced targets at demo scale for three seeds, metric correctness on a hand-built dataset.

### Changed
- Generator retuned: due diligence ratings, audit outcomes, finding severity mix, lateness, and reject rate (supplier-specific level plus noise). 9 of 18 targets in range before, 18 of 18 after (all 18 on seeds 1 to 6).
- Dev regression pins updated (corrective_action 129, audit outcome mix).

### Findings
- Score drift now +1.0 over 24 months. With realistic inputs the approved cut-offs give 4.2% High+Critical and 0.1% Critical (assumptions.md; backlog RISK-23). Model v1.0 not changed.

## [0.4.0] - 2026-11-22: SDL Risk burn-in

### Added
- `generation.burn_in_months` (default 12): audits, findings and corrective actions generated for the year before the window, on separate seed streams. Demo totals: audit_event 7,500, compliance_finding 12,000, corrective_action 13,452 (window targets unchanged).
- 5 tests (suite now 157): burn-in rows exist only for events, onboarding precedes first events, burn-in off gives no pre-window events, start-up drift reduction.

### Changed
- Findings that never close dropped from about 15% to about 4% (constants in `generator.py`); the earlier setting made open backlogs grow without limit.
- Supplier onboarding date now precedes the earlier of the first assessment and the burn-in start.
- Dev regression pins updated (audit_event 75, compliance_finding 120, corrective_action 132, audit outcome mix); purchase order total unchanged.

### Effect
- Demo mean score drift +8.0 to +2.5; Jan 2024 High-or-Critical share 1.2% to 7.8%. See assumptions.md.

## [0.3.0] - 2026-11-22: SDL Risk curated risk_assessment

### Added
- `src/transformations/risk_assessment.py`: month-end `risk_assessment` and `risk_reason` with as-of reconstruction.
- `history_months` column (data dictionary and contract).
- 11 unit tests incl. two hand-computed as-of cases and a truncation invariant on generated data (suite now 153).
- Demo build writes `data/curated/`; 68 contract checks.

### Changed
- `build_dataset.build()` returns `(cfg, result, report, curated)`.

### Findings
- Cold-start drift in scores over the 24 months (see assumptions.md); backlog RISK-20 to RISK-22.

## [0.2.0] - 2026-11-22: SDL Risk generators

### Added
- `projects/01-sdl-risk/src/generation/generator.py`: causal generator for 11 raw tables and 2 ground-truth tables.
- `build_dataset.py`: generate, validate against contracts, write Parquet, provenance and quality reports (`--env dev|demo`).
- 10 integration tests and 1 regression pin (suite now 142).
- Quality reports for dev and demo in `projects/01-sdl-risk/reports/quality/`.

### Not done
- Curated `risk_assessment` / `risk_reason` (as-of reconstruction), contextual and exceptional-event anomalies, data-quality-error variant, stress mode, Power BI assets.

## [0.1.3] - 2026-11-22: SDL Risk approval, entity model and contracts

### Changed
- Risk model approved by the owner as drafted; `risk_model.yaml` is now version 1.0 (ADR-010).

### Added
- `projects/01-sdl-risk/docs/data_dictionary.md`: 13 tables, ERD, causal generation design, reconciliation list.
- `projects/01-sdl-risk/src/generation/contracts.py`: executable contracts plus cross-table reconciliations.
- 22 tests (suite now 132): valid dataset passes, eight deliberate defects are caught, contracts match the dictionary.

## [0.1.2] - 2026-11-22: SDL Risk score design

### Added
- `projects/01-sdl-risk/risk_model.yaml` (proposed weights), `src/analytics/risk_scoring.py`, `docs/assumptions.md`, ADR-010.
- 16 unit tests with hand-computed fixtures (suite now 110).

## [0.1.1] - 2026-11-22: Brand tokens

### Added
- Imported the Stephany Alves Design System tokens into `docs/design-system/` with provenance and hashes (ADR-008).
- `tests/unit/test_design_tokens.py`: token structure, hex validity and WCAG contrast checks (12 tests; suite now 94).

### Findings
- Signal 700 on Ivory is 4.495:1, marginally below AA although the brand docs state 4.5:1.

## [0.1.0] - 2026-11-22: Phases 0 and 1

### Added
- Repository foundation under the final brand "SIGNAL & STRUCTURE | Synthetic Decision Lab" (namespace `sdl`; replaces the blueprint's working title, ADR-001).
- Six shared modules: `synthetic_core`, `data_quality`, `analytics_core`, `scenario_engine`, `reporting_utils`, `evaluation`.
- Layered configs (`base` + `dev`/`demo`/`stress`), per-project `config.yaml`.
- Test suite (unit, integration, regression) and GitHub Actions CI.
- Scaffolds, specifications and stub docs for all eight projects; implementation backlog.
- Governance, decision, release and roadmap documents.

### Fixed during development
- `inject_point` could flip the sign of non-negative quantities; added `non_negative` guard (found by a data-quality contract test).

### Not done
- No dataset generation, no project implementation, no Power BI assets.
