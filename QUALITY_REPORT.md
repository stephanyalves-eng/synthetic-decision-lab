# Quality Report

Results below come from commands actually run on 2026-11-22. Nothing is estimated.

## Phase 1 foundation

| Check | Command | Result |
|---|---|---|
| Tests, Python 3.12.10 (numpy 2.5.5, pandas 3.1.1) | `pytest` | **82 passed**, 0 failed, ~20 s |
| Tests, Python 3.11.9 (numpy 2.4.6, pandas 3.1.1) | `pytest` | **82 passed**, 0 failed, ~109 s |
| Lint | `ruff check .` | All checks passed |
| Format | `ruff format --check .` | 100 files already formatted |
| Coverage of `sdl` packages (3.12) | `pytest --cov=sdl` | **98%** (566 of 580 statements) |

Test split: unit (framework primitives), integration (generate -> validate -> persist -> DuckDB query, reproducibility, scale, ground-truth separation, repository scaffold for all eight projects), regression (pinned seed-stream and dataset aggregates).

## After brand-token import (2026-11-22)

`pytest` on Python 3.12: **94 passed**. `ruff check` and `ruff format --check` clean. (The 3.11 run and coverage figures above predate the 12 token tests and were not repeated.)

## After risk-score design (2026-11-22)

`pytest` on Python 3.12: **110 passed**; `ruff check` and `ruff format --check` clean. The score implementation matches hand calculations; the weights themselves are unvalidated proposals.

## After SDL Risk entity model and contracts (2026-11-22)

`pytest` on Python 3.12: **132 passed**; lint and format clean. Contracts were exercised only on a 3-row-per-table hand-built dataset; no generated data exists yet.

## SDL Risk model v1.2: band hysteresis (2026-11-22)

- Rule: reported band moves only when the score is more than 2 points past a cut-off (ADR-016); `band_raw` keeps the plain band. Month-to-month band changes 12.5% to 8.5% on the demo data; Dec 2025 High or Critical 11.2% (11.25% plain), worsened 22.4% (24.0% plain).
- Tests: 240 pass (rule table, margin 0 equals plain, no look-ahead rebuilds all months, calibration uses `band_raw`). Demo data regenerated: 69 contract checks, 0 errors.
- Power BI: refreshed in Desktop 2.159; High-Risk Supplier % and Suppliers Worsened vs 12M match the Python reference for all 24 months (maximum difference 0); score and exposure within 7e-7.
- Open: the hysteresis margin is a judgment call; the Methodology page text was updated and still needs a visual re-check (screenshot 07).

## SDL Risk release review (2026-11-22)

- **Update:** first CI run is green on Python 3.11 and 3.12; checklist 13 of 13.

- Clean Python 3.12 venv from the lockfile: 224 tests, ruff clean. Python 3.11 from `requirements.txt` (CI's install): 224 tests, ruff and format clean. The lockfile does not install on 3.11.
- Model card written (RISK-09) with a weight sensitivity run. Screenshots retaken (run 12). Checklist: 12 of 13 items done (was 10) (RISK-17 and RISK-18 were already implemented; backlog corrected); open: first CI run. Not released.
- Executive summary numbers recomputed from the curated tables and match the KPI snapshot (average score 23.07, 11.25% High or Critical, USD 65.4 M exposure).

## SDL Risk keyboard and Tab in the Power BI service (2026-11-22)

- No code changed. A scratch copy published to My workspace was tested in Chrome: tab order as in Desktop with a visible focus rectangle; a slicer set and cleared by keyboard alone with values equal to Python; Enter on a navigation link; Supplier Detail reached by keyboard (Shift+F10 > Drill-through). Escape is needed to leave an open slicer.
- **Open:** nine header stops before the first slicer on every page, title and wordmark without alt text, screen-reader reading, other browsers. The scratch report and semantic model were deleted from the owner's My workspace after the test.

## SDL Risk tab order and keyboard on the new layout (2026-11-22)

- No code changed. Tab order read in Desktop on three pages follows reading order; the Month slicer worked from the keyboard alone and gave the Python values; Ctrl+Enter activated a navigation button (edit mode).
- **Not clean / not verified:** edit-mode Tab traversal from buttons was inconsistent (cause not investigated); the service, screen reader, focus indicators and the other slicers were not tested. Details: `projects/01-sdl-risk/powerbi/validation/VALIDATION_LOG.md` run 10.

## SDL Risk fewer decorative visuals (2026-11-22)

- `pytest` on Python 3.12 with `-W error::DeprecationWarning`: **224 passed** (run after the memory problem was cleared); ruff check and format clean.
- Visuals cut from 203 to 176. Opened in Desktop (clean session): all pages, a drill-through and the links; two defects found on screen and fixed (a filled button hiding the Home card content, an overflowing label box).
- **First loads** (Performance Analyzer, no slicers, one run each, clean session): new layout Home 240, Executive 441, Risk Matrix 867, Due Diligence 613, Audit 544 ms (longest item); old layout rebuilt and measured the same way Home 297, Executive 412, Risk Matrix 858, Due Diligence 643, Audit 528. The 1.1 to 1.3 s loads of run 8 were therefore caused by the loaded machine, not by the decorative visuals; the visual cut is neutral on the analytical pages and a little quicker on Home.
- Supplier Detail by drill-through (one supplier): longest item 541 ms; Methodology: 174 ms. Supplier Detail with no supplier chosen (a state viewers cannot reach) reached 1,098 ms.
- **Not verified:** other suppliers on Supplier Detail, repeat runs (differences of a few percent are noise), tab order and keyboard, the service.

## SDL Risk slicers and performance after the redesign (2026-11-22)

- No code changed (224 tests still pass). Slicers were operated on the redesigned report and 8 selections matched pandas (3 of them new); Performance Analyzer was recorded for Home, Executive, Risk Matrix, Due Diligence and Audit.
- **Finding:** first page loads are slower than before the redesign: longest item per page 749 to 1,313 ms (was 347 to 807); the Risk Matrix (1,313) and Due Diligence (1,158) first loads exceed 1 s, repeats are under 0.9 s. Probably the extra visuals; not isolated; nothing changed.
- **Not verified:** tab order and keyboard on the new layout, the Category / Severity / Assessment rating slicers, Supplier Detail and Methodology timings, the service. Details: `projects/01-sdl-risk/powerbi/validation/VALIDATION_LOG.md` run 8.

## SDL Risk report redesign (2026-11-22)

- `pytest` on Python 3.12 with `-W error::DeprecationWarning`: **224 passed**; ruff check and format clean. A regression test confirms the semantic model (17 files), `measures.dax` and `model_spec.yaml` are byte-identical to the pre-redesign baseline and that all 91 original visuals keep their type, fields and filters.
- **Inspected and clicked through in Power BI Desktop 2.159 (edit mode, demo data):** Home page, all analytical pages, the five Home cards, the navigation tabs, the Home button (from five pages) and one drill-through; the Executive KPI values equal the earlier ones. Real screenshots are in `projects/01-sdl-risk/powerbi/screenshots/`.
- **Defects found only by looking:** buttons that rendered as empty boxes, semi-transparent fills, clipped text boxes and a truncated status chip. All fixed.
- **Not verified:** slicers, tab order and performance on the new layout; the Power BI service; fonts on a machine without Newsreader / IBM Plex; contrast of the new band colors. The Home cover image was swapped in afterwards (`Checklist de Compliance com Escudo Verde.png`): tests pass and the Home page was inspected in Desktop; a blended copy of the image (`build_cover.py`) removes the faint edge the original left. KPI and tab icons are not built. Differences from the redesign brief: `projects/01-sdl-risk/powerbi/DESIGN_IMPLEMENTATION.md`.

## SDL Risk Performance Analyzer (2026-11-22)

- Documentation only; the code and tests are unchanged since the last run (219 passed, not re-run this turn).
- Recorded in Desktop 2.159 on the demo data, default slicers, one run per page, 4 of 6 pages: every visual finished in under 1 s (slowest 807 ms, a top-10 table, 24 ms of it DAX). The Due Diligence trend line's DAX query took 282 ms. Not timed: Supplier Detail, Methodology, slicer-set states, stress data, the service. 24 of 29 checklist items ticked; the second performance item (no unexplained slow queries) stays open because the DAX component was read for only 2 visuals.

## SDL Risk keyboard tab order (2026-11-22)

- `pytest` on Python 3.12 with `-W error::DeprecationWarning`: **219 passed**; ruff check and format clean.
- Desktop's Tab order list showed a reversed order (footer first) on the Executive page; fixed in the generator and confirmed on a test copy of that page. Other pages were not opened. Slicers were reached by Tab; operating a dropdown by keyboard alone, the service, and screen readers were not verified. 23 of 29 checklist items ticked.

## SDL Risk tooltips (2026-11-22)

- `pytest` on Python 3.12 with `-W error::DeprecationWarning`: **218 passed**; ruff check and format clean.
- Tooltips on 9 charts hovered in Desktop 2.159 on the demo data (6 of 9 charts hovered); two weak tooltips removed after looking. Values reuse measures verified earlier; the tooltip numbers were not recomputed independently. The final project, without the two removed fields, was not re-opened in Desktop. 22 of 29 checklist items ticked.

## SDL Risk slicers and cross-filtering, tested in Desktop (2026-11-22)

- `pytest` on Python 3.12 with `-W error::DeprecationWarning`: **217 passed**; ruff check and format clean. Python 3.11 and the stress dataset were not run.
- **Operated in Power BI Desktop 2.159 on the demo data:** Month (single and Ctrl multi-select), Criticality, Risk band and Country slicers, a bar cross-filter, and carry-over to the Due Diligence and Audit Findings pages. Eight selections were compared with an independent pandas calculation and matched to the displayed precision.
- **Defects found only by operating the slicers:** a "(Blank)" month option, slicers not synced between pages, and a wrong exposure rate under a Risk band filter (2.5% against 48.0%). All fixed; KPI parity re-run, largest difference 6e-7 or less.
- **Not verified:** Category, Severity and Assessment rating slicers directly, tooltips (none built), keyboard navigation, screen reader, Performance Analyzer, mobile, the Power BI service. 21 of 29 checklist items ticked (the earlier "14 of 25" count was wrong).

## SDL Risk report pages, inspected in Desktop (2026-11-22)

- `pytest` on Python 3.12: **215 passed** (with `-W error::DeprecationWarning`); lint and format clean.
- **Inspected in Power BI Desktop 2.159.1231.0 on the demo data:** all six pages rendered with real data in the brand theme and IBM Plex Sans; KPI cards, trend lines, bar charts, scatter, tables and the methodology page are legible at 1280 x 720; top-N filters and the measure filter are applied (visible in the Filters pane); right-click Drill through opens the hidden Supplier Detail page for the chosen supplier. KPI parity with the Python reference was re-run on the final measures: all 10 KPIs, 24 month-ends, largest difference 6e-7.
- **Defects found only by looking at the pages:** a hand-written drill-through binding that Desktop rejects, a two-measure card, a scatter with one dot, blank instead of zero on count cards, an unreadable drivers axis, truncated country labels, non-zero line axes, and clipped slicers, status card and footer. All fixed and re-inspected. Static tests had passed before any of these.
- **Not verified:** slicer and cross-filter behavior, tooltips (none built), keyboard navigation, screen-reader reading, Performance Analyzer timings, mobile layouts, the Segoe UI theme variant. No screenshots are committed. 14 of 25 checklist items are ticked with evidence; see `projects/01-sdl-risk/powerbi/DESIGN_QA_CHECKLIST.md`.

## SDL Risk Power BI model, validated in Desktop (2026-11-22)

- `pytest` on Python 3.12: **211 passed**; lint and format clean.
- **Run in Power BI Desktop 2.159.1231.0:** the generated TMDL loaded (11 tables, 31 measures, 18 relationships as specified); a full refresh reproduced every Python row count exactly (for example RiskAssessment 48,000, RiskReason 122,141, Finding 12,000); all 31 measures executed; **all 10 KPI measures match the Python reference at all 24 month-ends**, largest absolute difference 6.0e-7 (the CSV's rounding), counts and the blank-in-2024 migration case exactly 0; exposure adds up from supplier to portfolio; the status line and filtered contexts behave as designed; the theme registered and the page background renders as brand Ivory.
- **Defect found only by running it:** the burn-in blank-date member made three measures return false values (2,000 suppliers without due diligence, 100% overdue, 0% coverage). Fixed and re-verified. Static tests had passed before this.
- **Not verified:** report pages (none built), visual layout and legibility, slicer and drill-through behavior, page performance, the Segoe theme variant, mobile layouts, stress-scale behavior. Details: `projects/01-sdl-risk/powerbi/validation/VALIDATION_LOG.md`.

## SDL Risk Power BI specification (2026-11-22)

- `pytest` on Python 3.12: **206 passed** (with `-W error::DeprecationWarning`); lint and format clean.
- Verified statically: every spec column exists in the generated data with a matching type and nullability; all 18 relationships are many-to-one with unique dimension keys and resolving foreign keys (burn-in dates excepted by design); each of the 10 registry KPIs has one measure with the matching display folder; every table, column and measure referenced in DAX or on a page exists; nullable date columns are never compared without a blank guard; no color in the theme or DAX is outside the brand tokens; 91 visuals stay inside the 1280 x 720 canvas with no overlaps; every non-text visual has alt text; every page carries the synthetic-data labelling.
- **Not verified:** nothing has been opened in Power BI Desktop. The DAX has not been executed or compared with `kpi_monthly_demo.csv`; Power Query has not run; the theme has not been imported; layouts have not been rendered; there are no mobile layouts.
- Open: RISK-26 (DAX parity), RISK-27 (validate in Desktop, then PBIP), RISK-28 (wireframes, mobile).

## SDL Risk KPI registry (2026-11-22)

- `pytest` on Python 3.12: **176 passed** (with `-W error::DeprecationWarning`); lint and format clean.
- Verified: every KPI against a hand-computed 3-supplier fixture; overdue due diligence rate equals the share of suppliers carrying DD-EXPIRED or DD-NEVER reason codes; open critical findings is consistent with FND-CRIT-OPEN; exposure adds up from supplier to portfolio; the published catalog equals the registry.
- Demo KPIs as of 2025-12-31 (synthetic): average score 23.07, high-risk share 11.25%, DD completion 91.2%, overdue DD 9.55%, critical coverage 93.0%, open critical findings 59, closure time 115 days, exposure USD 65.4M (22.9% of spend), migration worsened 24.0%.
- Caveats: scope is all suppliers (status has no history); closure time is right-censored; open critical findings still trend up (RISK-25); the KPIs are Python reference implementations and have not been reproduced in DAX.
- Not verified: Python 3.11 run, stress mode.

## SDL Risk model v1.1 (2026-11-22)

- `pytest` on Python 3.12: **165 passed** (with `-W error::DeprecationWarning`); lint and format clean.
- Demo build under v1.1: 68 contract checks, 0 errors; 18 of 18 enforced calibration targets in range; 4 of 4 reported band ranges in range (low 49.0%, medium 40.5%, high 9.2%, critical 1.2%).
- Open: band churn is higher under v1.1 (RISK-22); the override floor of 50 was not revisited; weight sensitivity analysis not done (RISK-15).
- Not verified: Python 3.11 run, stress mode.

## SDL Risk realism calibration (2026-11-22)

- `pytest` on Python 3.12: **162 passed** (with `-W error::DeprecationWarning`); lint and format clean.
- Demo build: 68 contract checks, 0 errors; calibration 18 of 18 enforced targets in range (seeds 20260101 and 1 to 6). Row counts: audit_event 7,500; compliance_finding 12,000; corrective_action 12,971; risk_assessment 48,000; risk_reason 122,141.
- Caveat: the targets are my proposal, not owner-approved or empirical. Passing them shows the generator matches its own stated assumptions.
- Open at the time: Critical band almost never reached under cut-offs 25/50/75 (0.1% of mature supplier-months). Resolved by model v1.1 (RISK-23).
- Not verified: Python 3.11 run, stress mode.

## SDL Risk burn-in (2026-11-22)

- `pytest` on Python 3.12: **157 passed** (with `-W error::DeprecationWarning`); lint and format clean.
- Demo build: 68 contract and reconciliation checks, 0 errors. Row counts: audit_event 7,500; compliance_finding 12,000; corrective_action 13,452; risk_assessment 48,000; risk_reason 154,365.
- Drift: mean score Jan 2024 to Dec 2025 changed from 24.3 to 32.3 (+8.0) before, to 27.8 to 30.3 (+2.5) after.
- Not verified: Python 3.11 run, stress mode. The 12-month burn-in is shorter than the longest closure times, so a small start-up effect remains.

## SDL Risk curated risk_assessment (2026-11-22)

- `pytest` on Python 3.12: **153 passed** (run with `-W error::DeprecationWarning`); lint and format clean.
- Demo build: about 20 s total, about 4.2 MB. `risk_assessment` 48,000 rows; `risk_reason` 162,461 rows. 68 contract and reconciliation checks, 0 errors (includes score decomposition within 0.01).
- No-look-ahead: truncation test passes at 2024-06-30, 2025-03-31 and 2025-12-31 on dev data. Hand-computed cases match (18.67 at 2024-03-31; 13.36 at 2024-02-29).
- Known artifact: scores drift upward because the data starts from zero history (assumptions.md, RISK-20).
- Not verified: Python 3.11 run, stress mode, DuckDB/SQL parity.

## SDL Risk generators (2026-11-22)

- `pytest` on Python 3.12: **142 passed**; lint and format clean; no deprecation warnings with `-W error::DeprecationWarning`.
- Demo-scale build (`--env demo`): about 2.4 s, about 3 MB of Parquet. 59 contract and reconciliation checks, 0 errors. Row counts: supplier 2,000; due_diligence_assessment 15,000; compliance_finding 8,000; purchase_order 100,000; supplier_performance 48,000; audit_event 5,000.
- Point-anomaly prevalence in reject_rate: 0.21% observed vs 0.20% configured.
- Causal direction verified by test (higher propensity: lower on-time delivery, more findings, higher reject rate; deteriorating suppliers worsen over time).
- Not verified: Python 3.11 run of the new tests, stress mode, any risk_assessment data.

## Defects found and fixed during Phase 1

- `inject_point` could make non-negative quantities negative (caught by a contract range check). Fixed with `non_negative=True` default; covered by a unit test.

## Not yet verified

- GitHub Actions workflow has not run (nothing pushed).
- Pandera is not used (ADR-004).
- `requirements-lock.txt` was produced on Windows and includes Windows-only packages (e.g. colorama); CI installs from `requirements.txt` ranges instead.
- No project dataset, KPI, simulation or Power BI asset exists, so none can be verified.

## 2026-12-06: phone layouts and CI
- Phone layouts generated for all seven pages (RISK-28); inspected in Desktop's phone view on five pages. **Not verified:** Due Diligence and Findings & Remediation phone views, a real phone, the Power BI mobile app, sideways table scrolling on a phone. 242 tests pass.
- CI actions moved to Node 24 versions (checkout v7, setup-python v7); first run on them (commit e63d057) passed on Python 3.11 and 3.12 with no annotations (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/47711726914).
- Owner reported (2026-12-06) that the republished report opens without problems in the Power BI mobile app and the Home title shows both lines. **Still not verified:** the other pages in the app, Due Diligence and Findings & Remediation phone views.
- Band hysteresis margin kept at 2 after a public-data comparison (ADR-016 follow-up); no public supplier band data exists, so this is a directional check only.

## SDL Flow M1 (2026-12-06)

`pytest` on Python 3.12: **252 passed** (10 new in `test_flow_config.py`). `ruff check` and `ruff format --check` clean. Only configuration and documents exist; no Flow data, KPI or model has been run.

## SDL Flow M2 (2026-12-06)

`pytest` on Python 3.12: **274 passed**. `ruff check` and `ruff format --check` clean. `build_dataset.py --env dev` and `--env demo`: **79 checks, 0 errors** (reports in `projects/02-sdl-flow/reports/quality/`). Setup + run + downtime equals scheduled time for every machine (gap under 0.5 min). No KPI, analysis or Power BI asset exists yet.

## SDL Flow M3 (2026-12-06)

`pytest` on Python 3.12: **293 passed**, `ruff check` and `ruff format --check` clean. `build_dataset.py --env dev` and `--env demo`: **90 checks, 0 errors**, including curated-vs-raw reconciliation (run minutes, setup, good, scrap, failures, scheduled time, orders, units out). KPIs are tested against a hand-computed fixture (ratio of sums, not mean of ratios; zero failures gives NaN). Bottleneck rules scored against the hidden truth: utilization 36/36 line-months, flow rule 35/36 (demo).

## SDL Flow M4 (2026-12-06)

`pytest` on Python 3.12: **302 passed**; `ruff check` and `ruff format --check` clean. `run_scenarios.py --env demo`: 90 runs (9 scenarios x 10 replications) in about 3 minutes. Event-log contracts pass in 9 of 9 scenarios (replication 0). Scenario A against the facts: OEE +0.3%, availability +0.2%, throughput +0.1%, MTBF +0.3%, lead time -4.9%, WIP -5.3% (facts include injected anomalies). Same seed reproduces identical results (tested). Pinned fact aggregates are unchanged.

## SDL Flow M5 (2026-12-07)
- Static: 51 Power BI specification tests pass; the committed PBIP, Power Query and theme equal what the generators write; the TMDL loads offline in the modeling tools (16 tables, 66 measures, 19 relationships).
- Power BI Desktop (owner opened the model): row counts equal Python; five parity queries agree with the Python reference to 5e-7 (plant, line, station, flow, loss). A failing measure (`Scenario Reading`) was found and fixed.
- Inspected in Desktop (owner and Claude through computer use): all eight pages, slicer sync, phone layout preview of every page, eight real captures. Full suite 353 passed after the last layout changes. Not verified: a real phone, and the published copy after the last changes. Recorded in `powerbi/validation/VALIDATION_LOG.md`.

## SDL Flow M6 (2026-12-07)
- Full suite 360 passed, ruff check and format clean; the same 360 pass in a fresh Python 3.12 venv installed from `requirements-lock.txt`.
- Publication test (7): quoted figures are in the executive summary, which equals a fresh render; each document says the data is synthetic.
- Release review: 13 of 13; CI green on Python 3.11 and 3.12 for commit dd5d8d5. Not verified: a real phone, screen reader. The owner reported republishing on 2026-12-07; the published copy was not re-inspected.

## SDL Control M1 (2026-12-07)
- Design only: definitions, ERD, data dictionary, assumptions, config. Full suite 370 tests, ruff check and format clean (a spec-status test caught wording that claimed progress; fixed).
- Not verified: no data or KPI exists; the Mermaid ERD was not rendered.

## SDL Control M2 (2026-12-07)
- Quality report: dev 103 checks, 0 errors (2 volume warnings at dev scale, expected); demo 103 checks, 0 errors, 0 warnings. The ledger rebuilds every weekly snapshot exactly.
- Tests: full suite 391 passed (about 18 minutes, dominated by the demo build); generator integration (16), units (3), pinned regression (2). A negative test corrupts data and the right checks fail.
- A profiling pass found per-day `itertuples` in the simulation loop; hoisted (demo generation about 2.5 minutes).
- Not verified: no KPI yet; the causal tests show direction (stockouts in the gap of late receipts above 1.5x), not size.

## SDL Control M3 (2026-12-07)
- Quality report: 118 checks (103 raw plus 15 curated reconciliations), 0 errors on dev and demo. KPI reference values for the demo in `reports/quality/kpi_snapshot_demo.md`.
- KPI tests: 12 hand-computed fixture tests (every KPI, ratio-of-sums additivity, empty selection gives NaN, catalog equals the file) and 5 integration tests that rebuild OTIF, fill rate, turnover and days of supply from the raw tables independently of the SQL.
- A negative test shows the curated checks fail when rows or units are lost.
- Full suite 408 passed (5m45s), ruff clean. Not verified: DAX parity (M5). Stockout Risk and Forecast Accuracy (M4).

## SDL Control M4 (2026-12-07)
- Quality report: 118 checks, 0 errors on dev and demo. Evaluation tables in `reports/evaluation/` (evaluation, forecast, scenarios), regenerated by the build and the scenario runner.
- Tests added: 6 unit and 6 integration (no-future perturbation, truncation of stockout risk, calibration blind to test outcomes, as-of features, scenario tags, hand-computed KPI values); registry now 21 KPIs.
- Findings reported as they are: late-risk model equals the baseline; structural stockout risk loses to low days of supply until recalibrated; outage detection finds 1 of 3 windows.
- Not verified: DAX parity (M5); any real-world validity of the models (rules and generator share an author); scenario pairing is approximate.
- Full suite: 419 passed and 1 failed in 6m00s; the failure was a range test that counted the signed Forecast Bias as a share. The test was fixed and its file re-run green (5 passed); the whole suite was not re-run after that fix. ruff check and format clean.

## SDL Control M5 (2026-12-07)
- Static: 54 Power BI specification tests pass; the committed PBIP, Power Query and theme equal what the generators write.
- Power BI Desktop (Claude through computer use, owner signed in, demo data): row counts equal the Python dataset; five parity queries (whole window, month, warehouse, category, 20 suppliers) agree with the Python reference to 5e-7, run after an XMLA refresh and again after Desktop's own refresh. Shipment KPIs blank under a category filter as required.
- Defects only Desktop showed, fixed: blank month labels (timestamp typed as date in Power Query), "(Blank)" segment for 24 suppliers without orders, scrolling category charts, clipped footer and notes, truncated model card; phone layout of Home, Methodology and slicers. Eight real captures in `powerbi/screenshots/`.
- Not verified: a real phone (month line charts scroll sideways in the phone preview), publication, the owner's review; the cause of a cyclic-reference error on the first Desktop refresh, which did not recur. Recorded in `powerbi/validation/VALIDATION_LOG.md`.
- Home cover image supplied by the owner added (blended into Ivory; seen on desktop and in the phone preview).
- Full suite: 474 passed in 2m50s after the last change; ruff check and format clean.

## SDL Control M6 (2026-12-07)
- Executive summary generated from the pipeline outputs; it re-runs the M4 evaluation on the saved dataset and reproduces every figure in `evaluation_demo.md`.
- Publication test (11): quoted figures in the README, A3, case study and post are in the summary, which equals a fresh render; each document says "synthetic"; the drafts are marked as drafts.
- Fresh Python 3.12.10 venv from `requirements-lock.txt`: 485 passed, ruff check and format clean.
- Published copy (owner, Publish to web) opened: Home and Global Control Tower match the Python values; the other pages of the published copy were not opened.
- Not verified: a real phone, screen reader, the owner's review (CTRL-20 to CTRL-23).
- Full suite in the project venv after the last change: 485 passed in 2m19s; ruff check and format clean.
- Release review 13 of 13: CI green on Python 3.11 and 3.12 for 55d8d33 (same content as 175aa3a, whose push created no run) (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/47928209479).

## SDL Performance M1 (2026-12-07)
- Design only: sign convention, chart of accounts, KPI definitions, ERD, data dictionary, assumptions, config. Full suite 500 passed in 21m43s (15 new config tests); after a lint fix in the new test file, that file and the repository-structure tests were re-run green. ruff check and format clean.
- Worked examples in `kpi_definitions.md` (P&L, variance, PVM) were checked by hand; they become fixture tests in M3.
- Not verified: no data or KPI exists; the Mermaid ERD was not rendered.

## SDL Performance M2 (2026-12-07)
- Generator, contracts and build: demo passes 147 checks (0 errors, 0 warnings); dev passes with two expected volume warnings (structure floors). The demo build takes about 7 s for generation.
- 40 project tests (config 15, generator units 8, generator integration 17 including reproducibility, leakage, a negative test and visible events) plus 2 pinned regression tests. Full suite 525 passed in 14m59s; ruff check and format clean.
- Not verified: no curated layer or KPI existed yet; every parameter is an assumption.

## SDL Performance M3 (2026-12-08)
- Curated layer (DuckDB) and PVM: 7 curated checks added to the build; dev and demo both pass 154 checks with 0 errors (dev keeps its 2 volume warnings). pnl_month and product_segment_month match the ledger, plans and invoice lines to the cent (max cross-table gap 0 cents); every one of the 780 pvm_component rows sums to its change (max residual 1.0e-6 CU).
- KPI registry: 27 KPIs, every one documented; the worked examples of kpi_definitions.md (P&L, variances, PVM) pass as hand-computed fixtures. `docs/kpi_catalog.md` is generated and tested against a fresh render.
- Independent rebuild (tests/integration/test_perf_curated.py, 8 tests): actuals, budgets, the forecast reference rule, yearly KPIs, unit sums and the yearly PVM table recomputed in pandas from the raw tables agree; adding 0.01 CU to one curated row makes the build checks fail.
- Project tests 62 passed in 2m36s; full suite 547 passed in 5m36s; ruff check and format clean on the repository.
- Demo results are consistent with M2 (net revenue 4.2%, 4.6% and 1.6% below budget; EBITDA 12.4%, 15.1% and 9.6% below). The year-on-year operating leverage is negative in FY2024 and FY2025 (EBITDA falls while revenue grows), reported as computed.
- Not verified: no forecast model, scenario or Power BI asset exists; DAX parity is M5.

## SDL Performance M4 (2026-12-08)
- Models evaluated against baselines and the simulated truth (`reports/evaluation/evaluation_demo.md`, `scenarios_demo.md`; model card `docs/model_card.md`). Demo: instrumented elasticity mean absolute error 0.18 vs 0.36 for least squares, truth inside the 95% interval in 3 of 4 segments; driver forecast WAPE on net revenue at product x month 8.4% one month ahead vs 10.3% (budget) and 13.5% (seasonal naive), and it loses to the budget at unit level three months ahead (4.0% vs 3.6%); all 9 injected events with a money effect show in their matching variance component; FY2026 scenarios with 200 paired replications.
- A method error was caught by a test before any result was used: the per-segment elasticity removed fixed effects jointly but estimated slopes separately (inexact; a noiseless fixture gave -0.81 for -0.80). Replaced by one joint regression; the noiseless test now recovers the slopes to 1e-6.
- No-future tests: the driver forecast at an origin is unchanged when every later actual is tripled; the elasticity is unchanged when the test year is altered. Ground-truth columns are excluded from the forecast features (`assert_no_label_leakage`).
- Project tests 77 passed in 1m08s; full suite 562 passed in 3m55s; ruff check and format clean.
- Not verified: no Power BI asset exists yet (M5).

## SDL Performance M5 (2026-12-08)
- Power BI report generated from `powerbi/model/model_spec.yaml`, `dax/measures.dax` and `report/pages.yaml` (8 pages, SA Design System 2.0 tokens), opened and refreshed in Power BI Desktop: row counts equal the Python dataset for all 15 tables.
- DAX parity (`run_parity.ps1`): 27 KPIs by year (3 rows), month (36), unit x year (18), segment x year (12, P&L KPIs blank as required) and 6 forecast-accuracy measures by horizon (4); largest difference 5.0e-7 (exact at the 6 decimals of the reference CSVs). Run on the first and on the final build.
- Visual inspection of every page in Desktop found 5 defects (footer cut off, monthly axes truncated with scrollbars, raw codes as labels, scenario card titles clipped, scrolling BU charts and cut tables); fixed in the generators and checked again. Screenshots in `powerbi/screenshots/`.
- Spec test `tests/integration/test_perf_powerbi_spec.py` 58 passed; full suite 620 passed in 4m30s; ruff check and format clean.
- Not verified: phone layouts in Desktop, a screen reader, the owner's review of the DS 2.0 chart palette mapping.

## SDL Performance M6 (2026-12-08)
- Executive summary generated from the pipeline outputs (`build_executive_summary.py`); the A3 report, case study, post draft and README quote it, and `tests/integration/test_perf_publication.py` (11) fails on a quoted number not in the summary or a summary that differs from a fresh render. The generator asserts the facts its sentences state.
- Phone layouts checked in Desktop's mobile view (2.160.1233.0): Home text boxes scrolled inside, fixed. Owner's Home cover image added (background moved to Ivory 2) and checked on desktop and phone.
- Clean environment: fresh Python 3.12.10 venv, `requirements-lock.txt`, `pip install -e . --no-deps`: **631 passed** in 3m46s; ruff check and format clean (266 files). A first clean run had 1 failure (`test_committed_pbip_matches_the_generator`) because the PBIP was regenerated for the cover image while it ran; the rerun on the final state passed.
- Not verified: CI (nothing committed or pushed yet), a real phone, a screen reader, the owner's review.

## SDL Performance report tables and CI fix (2026-12-08)
- CI run 47989404399 on 00687dd failed on Python 3.11 (1 failed, 397 passed): `test_demo_aggregates_are_pinned` pinned money sums to the cent, and numpy from the `requirements.txt` ranges moved demo net revenue by 98 CU in 263 M (rows and units equal). Money sums now use rel=1e-6; counts stay exact.
- Owner request: P&L table to a waterfall, elasticity table to a column chart with interval; the two remaining tables in the light greens (muted sage header, dark-muted bands; contrast tested). Spec test 59 passed; checked in Desktop on desktop and (waterfall) phone view.

## SDL Integrity M1 to M4 (2026-12-08)
- Definitions, alert taxonomy (R01 to R12) and evaluation protocol written before the generator. Demo build: 252,129 invoices, 80,437 POs, 25,916 payments, 2,404 injected schemes; 109 contract and process checks pass with 0 errors and 0 warnings.
- The curated layer (DuckDB) is checked by an independent pandas rebuild of all 12 rules; the KPI registry (21 KPIs) has a generated catalog tested against a fresh render.
- Detection on a chronological split (train 2024, validation 2025-H1, test 2025-H2) with an equal alert budget; ground-truth columns are kept out of the features (leakage test), and the Isolation Forest is shown to see only training rows. Test results: rules precision 23.3%, recall 87.3%; Isolation Forest 16.8% and 53.8%; rules or model recall 88.6%; random 1.9% precision.
- A triage definition changed after a result was seen (T3 first ordered by validation precision x amount and found less exposure than T1); corrected to exposure yield before any result was used and recorded in ADR-034.
- First full run of the project tests: 58 passed in 37m38s (slow machine); the demo build is now a shared session fixture.
- Not verified: Power BI (M5), publication documents (M6).

## SDL Integrity M5 (2026-12-08)
- Power BI report generated from `powerbi/model/model_spec.yaml`, `dax/measures.dax` and `report/pages.yaml` (8 pages, DS 2.0 tokens), opened and refreshed in Power BI Desktop: row counts equal the Python dataset for all 16 loaded tables.
- Two defects stopped the first run: Power Query failed on the 30 open cases (null outcome) and one DAX measure returned a table from `IF`, which broke every parity query. Both fixed in the generators.
- DAX parity (`run_parity.ps1`): 21 KPIs by year (2 rows), month (24), whole window (1), category (8) and method x split (18); counts and money exact, ratios within 5.0e-7 (the 6-decimal rounding of the reference CSVs); model KPIs blank where Python leaves them empty. Run after the fix and on the final build.
- Visual inspection of every page found clipped card titles, scrolling bar charts (Desktop keeps at least 20 px per category), cut category names, a sideways-scrolling table, risk tiers in value order and a scrollbar on the Home data line; fixed in the generators and checked again. Phone layout looked at on four pages; the Home data line and the eight-category bar charts were fixed. Screenshots in `powerbi/screenshots/`.
- SDL Integrity tests 116 passed in 47 s (spec test 58); ruff check and format clean.
- Not verified: a screen reader, a real phone; on the phone layout, Model Performance column charts shorten their axis labels (known limit, tooltips carry the names).

## SDL Integrity M6 (2026-12-08)
- The executive summary is generated from the pipeline outputs (`build_executive_summary.py`; it reads no ground truth) and asserts the facts its sentences state. The A3 report, case study, post draft and README quote it. `tests/integration/test_intg_publication.py` (19) checks that every percentage and CU amount in those documents is in the summary and that the summary equals a fresh render. `docs/architecture.md` is written.
- Clean environments: a fresh Python 3.12.10 venv (lockfile) and a fresh Python 3.11.9 venv (`requirements.txt` ranges) both gave **766 passed, 1 failed**. The failure was the repository structure test: the PROJECT_SPEC status had lost the Phase 1 "Not started" line in M5, and the 116-test project run had not covered that file. Fixed, and the structure and publication tests were rerun in both venvs (59 passed). Ruff check and format were clean.
- Validation log: the seed is corrected to 20260105, and the Desktop version (2.160.1233.0) is recorded.
- CI run 48130062996 on a4c1c5a: test (3.11) and test (3.12) passed. Release checklist 13 of 13.
- Not verified: a real phone, a screen reader, the owner's review.

## SDL Integrity Home cover image (2026-12-08)
- The owner's cover image was added to Home (blended into Ivory 2 by `build_cover.py`), the PBIP regenerated, and the Home page reopened in Power BI Desktop 2.160.1233.0 on the desktop and phone layouts: no overlap, no cropping. The spec tests pass (58).

## SDL Integrity filter row (2026-12-08)
- Notes beside the three filters on Overview and Case Resolution, wider filters on Exception Monitoring and Transaction Investigation. Seen in Desktop: the first Case Resolution note scrolled (three lines) and was shortened; all notes fit. Spec tests pass (58).


## SDL Integrity published (2026-12-08)
- The owner published the report (Publish to web). The public link was opened: Home shows the cover image; Overview shows the new filter row and the same card values as Desktop (alert rate 5.38%, 83 M, 129 M, 841). The link is in the README, case study and post draft (INTG-21).

## SDL Quality M1 to M4 (2026-12-08)
- Demo build (seed 20260106): 30,000 batches, 480,000 measurements, 15,850 defect events, 116 injected special causes; data quality 110 checks, 0 errors, 0 warnings (dev and demo). Batch quality, Phase I limits and signals and the attribute chart match independent pandas rebuilds; the KPIs match hand-computed fixtures; same seed gives identical content; dev aggregates pinned.
- Evaluation (analytical estimates against the planted causes): Western Electric rules detect 99.0% of 104 stream causes (false alarm rate 3.4%), 3-sigma alone 97.1% (1.3%), out-of-spec baseline 7.7%; attribute charts 10 of 12 spikes. Gated Cpk error 0.064 against 0.134 for withheld Cpk. Location association: 13 found, 0 missed, 2 spurious; attribute: 3 found, 4 missed, 1 spurious (test AUC 0.54 to 0.61). Scenarios: all four levers save with intervals below zero; Q2 stabilize saves most (119,038 CU a year).

## SDL Quality M5 (2026-12-08)
- Power BI Desktop 2.160.1233.0: refreshed without error; row counts equal the dataset for all 20 loaded tables; the five parity queries (year, month, capability window, machine, stream) match the Python KPIs, counts and money exactly, ratios and stream Cpk within 5e-7.
- All eight pages inspected on the desktop and phone layouts through computer use; defects found were fixed in the generators and checked after regeneration (`projects/06-sdl-quality/powerbi/validation/VALIDATION_LOG.md`). Spec tests: 58 pass.
- Not verified: changing the Stream slicer in Desktop, the histogram's out-of-spec color, a real phone, a screen reader, the owner's review (QUAL-19 to QUAL-21).

## SDL Quality M6 (2026-12-08)
- The executive summary is generated from the pipeline outputs (`build_executive_summary.py`; it reads no ground truth) and asserts the facts its sentences state. `tests/integration/test_qual_publication.py` (20) checks that every percentage and every thousands-separated amount in the A3, case study, post draft and README is in the summary, and that the summary equals a fresh render.
- Clean environments: a fresh Python 3.12.10 venv (`requirements-lock.txt`) and a fresh Python 3.11.9 venv (`requirements.txt`), `pip install -e . --no-deps`: **914 passed** in each (16m43s and 12m44s); ruff check and format clean (351 files). Not re-run from clean: the demo-scale generation into the shared `data/` folder used by Power BI.
- Not done: CI (needs a push; the owner decides), so the release checklist stands at 12 of 13.

## SDL Quality Home cover image (2026-12-08)
- The owner's cover image was added to Home (cropped below its own title and blended into Ivory 2 by `build_cover.py`), the PBIP regenerated, and Home reopened in Power BI Desktop 2.160.1233.0 on the desktop and phone layouts: no overlap, no clipping. Spec, publication and structure tests rerun: 118 passed.
- The owner published the report (Publish to web). The public link was opened: Home shows the cover image; Overview shows the same card values as Desktop (first pass yield 98.94%, defect rate 1.06%, return PPM 441, COPQ 1.93M CU, stability alert rate 6.9%). The link is in the README, case study and post draft (QUAL-22).
- CI run 48205757219 on 0c197ff: test (3.11) and test (3.12) passed. Release checklist 13 of 13.

## SDL Inventory M1 to M6 (2026-12-12)
- Demo build (seed 20260107): about 5,400 positions, 104 weeks, 200 suppliers; data quality 87 checks, 0 errors. KPIs match hand-computed fixtures and an independent pandas rebuild; same seed gives identical content; dev aggregates pinned.
- Evaluation (analytical estimates): holdout WAPE 30.7% overall (naive 40.2%), 86.7% intermittent and 92.4% lumpy; supplier degradation flags precision 92.3%, recall 60.0%; obsolescence flags precision 41% to 55%. Optimized policy targets 96.4% fill and simulates 98.5%.
- Scenarios (30 paired replications, simulation): I2 saves 413,100 CU (399,500 to 426,700), I4 446,096, I5 498,544; I3 (reduce stock only) does not pay (-16,536). Theoretical I2 saving 721,968 CU is a different quantity and is not added.
- Power BI: DAX parity on 27 KPIs in six groupings (counts exact, ratios about 1e-6). Home seen in Desktop; the six pages and phone layouts not inspected (INVT-19).
- Tests: unit 327, integration and regression 687 passed (one stale-PBIP failure fixed); ruff clean. Not run: clean environment, Python 3.11, CI. Checklist 10 of 13, not released.
- Limitations: simulated current policy (99.3% fill) is more generous than the 2025 history (98.8%), so absolute savings are optimistic (INVT-22); no seasonality; weak normal approximation for intermittent demand; one seed and one synthetic world; flat cost frontier driven by lot sizes and the lost-margin assumption.

## SDL Liquidity M1 to M6 (2026-12-13)
- Demo build (seed 20260108): 400 customers, 300 suppliers, six bank accounts, 104 weeks; data quality 116 checks, 0 errors (dev: 117 checks, 0 errors, 1 warning: account 1 overdrawn on 14 days). KPIs match hand-computed fixtures; same seed gives identical content; dev aggregates pinned.
- Evaluation (analytical estimates): 13-week backtest error 4.5% for the ledger model against 13.3% (13-week average) and 10.4% (seasonal naive); closing cash biased low at long horizons (-598,060 CU at weeks 9 to 13).
- Stress tests (400 paired replications, simulation): mean lowest cash S0 6.88M, S1 1.91M, S5 -5.91M CU; S5 funding gap 9.28M, 4.15M with all three levers; breach frequency S1 95.2% (simulated, not a validated probability).
- Power BI (Desktop, demo data): DAX parity on 25 KPIs in six groupings, largest difference 5.7e-07; seven pages inspected on the desktop layout, five defects fixed (VALIDATION_LOG). Phone layouts beyond one screen, hand-used slicers and tooltips, screen reader not verified (LIQD-19).
- Tests: full suite 1115 passed in 8 min 56 s (Python 3.12, working venv); ruff check and format clean. Not run locally: clean environment, Python 3.11. CI on Python 3.11 and 3.12 passed for 2315c1c (run 49087131025) and 283852b (run 49087972969). Checklist 12 of 13, not released.
- Limitations: one seed and one synthetic world; the funding gap is not capped by the revolver; minimum cash is over weekly closings; a revenue shock moves ending cash but not the 13-week minimum; lumpy capex is the largest forecast residual (LIQD-22, LIQD-23).
