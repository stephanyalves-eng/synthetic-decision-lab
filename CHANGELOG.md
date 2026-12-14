# Changelog

## [0.45.3] - 2026-12-14: PDFs of the executive summaries and A3 reports

### Added
- `scripts/build_executive_pdfs.py` builds `executive_summary.pdf` (A4) for the eight projects and `a3_improvement_report.pdf` (A3 landscape) for projects 2 to 8, each next to its Markdown in `projects/NN-*/reports/executive/`. They follow the layout of the one-page briefs (Deep Forest header band with the C2 monogram, Warm Ivory cards, Mineral Bronze section marks, Newsreader and IBM Plex) using only tokens from `docs/design-system/v2/tokens.json`. All text and numbers are read from the Markdown; nothing is typed in the script.
- `templates/executive-pdf/sa-monogram-c2-reversed.svg` (the official C2 monogram, reversed, copied unchanged from the briefs repository).
- `tests/integration/test_executive_pdfs.py` (parser, the numbers reach the page, PDF page sizes).

### Notes
- The PDFs are English only, like the Markdown. Every executive summary fits one A4 page (two columns; the font shrinks to fit, 8.5 pt for projects 1, 7 and 8 down to 6.3 pt for project 6); the A3 reports fit one page (the long A3 layouts of projects 2 to 6 use a smaller font, 7.5 to 8.5 pt).
- Inspected page by page for projects 2, 6, 7 and 8 only; the other PDFs were built by the same code and are not individually viewed.

## [0.45.2] - 2026-12-13: README result images and portfolio videos
### Added
- One result card per project (`projects/*/assets/readme/result-card.png`, built by `scripts/build_result_images.py`, fonts and brand mark in `templates/readme-result-card/`) with a "Result at a glance" section (challenge and solution) in each project README and a gallery in the root README. `tests/integration/test_readme_result_images.py` checks every card figure against the executive summaries.
- `docs/media/video/`: eight narrated walkthroughs (1920x1080, 30 fps, 77 to 91 s) with burned-in English subtitles plus SRT and VTT, narration scripts, audio (ElevenLabs voice "Stephany's clone"), a GIF and a 1920x1080 thumbnail per project, Dev.to (1000x420) and Medium (1400x788) covers, and the renderer (`src/build_media.py`, `src/storyboards.py`). `tests/integration/test_media_storyboards.py` checks narrated figures against the project documents and the files against the brief.
### Fixed
- Video sync (reported by the owner): the first build placed subtitles by detecting pauses, so cues drifted from the audio, and nothing on screen marked the figures. Now each narration is aligned word by word to ElevenLabs Scribe timestamps (`docs/media/video/timing/`), cues, scene changes and dashboard page changes follow the spoken words, and every spoken figure gets a callout with a page outline and an underline in the subtitle, tagged as synthetic data or simulation. Tests check that each callout phrase is spoken in order and its figures are in the project documents.
- Video corrections (owner feedback): the closing and on-screen series label now read "project N of the Synthetic Decision Lab" (closing sentence regenerated with the same ElevenLabs voice and spliced into the narration); the method scene has one card per step with a pictogram and an explicit description, appearing at the spoken step; on the result card the highlight is a rectangle around the figure being spoken (not the whole page) with a push-in zoom toward it, and the benefit tiles are outlined the same way. Figure positions come from the card HTML (`timing/card_regions.json`). Not verified: the reference video was not viewable, so the motion is an interpretation of the description; no one has listened to the spliced audio.
### Changed
- The eight MP4 videos and the eight MP3 narrations moved out of git into the GitHub release `media-v1` (16 files, about 79 MB); `docs/media/video/mp4/` and `audio/` are in `.gitignore` and the file-existence and MP4 tests skip when the files are not downloaded. They remain in the history of commit 59b345a (history was not rewritten).
- Added `.gitattributes` (`* text=auto eol=lf`, binary types listed) so a Windows checkout with `core.autocrlf=true` keeps LF; this addresses the nine CRLF failures below.
### Found
- Clean-clone run (Python 3.12, requirements.txt) on a Windows machine with `core.autocrlf=true`: 750 passed, 6 skipped, 9 failed. All nine are "committed PBIP matches the generator" tests: the checkout is CRLF, the generators write LF. With `core.autocrlf=false` the 424 powerbi_spec tests pass. Linux CI is unaffected. `.gitattributes` with `eol=lf` was added afterwards (see Changed); the fresh-clone result with it is recorded in QUALITY_REPORT or the checklist once run.
### Not verified
- Narration was not listened to in full by a person; subtitle sync now uses measured word times (see Fixed); it was checked frame by frame only for project 01. The Python 3.11 clean run: lint and 350 unit tests passed; the integration result was not captured.

## [0.45.1] - 2026-12-13: SDL Liquidity published link and cover image
### Added
- Home cover image (`powerbi/build_cover.py`, LIQD-21). Publish to web link in the README, case study and post draft; the published report was opened and its seven pages matched Desktop (VALIDATION_LOG). Its Home lacked the cover image until the owner republished (screenshot of the republished Home received, not re-opened).
### Not verified
- Published slicer dropdowns, tooltips, cross-filtering, phone layouts.

## [0.45.0] - 2026-12-13: SDL Liquidity (project 8) M1 to M6
### Added
- `projects/08-sdl-liquidity`: generator (400 customers, 300 suppliers, six bank accounts, about 60,000 customer and 45,000 supplier invoices, payroll, expenses, capex, three debt facilities, 104 weeks, business-day payments, planted late and deteriorating payers), data contracts (116 checks on demo, 0 errors; bank balances reconcile with the ledger), DuckDB curated layer, 25 KPIs, a 13-week ledger forecast with an empirical conditional delay distribution and a backtest of 40 origins against `naive_average` and `seasonal_naive`, and a Monte Carlo engine with common random numbers (scenarios S0 to S5, levers L1 to L4, sensitivity sweeps, paired 95% intervals).
- Power BI: model spec (16 tables), measures, generated Power Query, DS 2.0 theme, six pages plus Home, phone layouts, parity queries. DAX parity on 25 KPIs in six groupings run in Desktop: largest difference 5.7e-07.
- M6: generated executive summary, A3 report, case study and LinkedIn post draft (not published), docs, project README with screenshots, `tests/integration/test_liq_publication.py`.
- Tests: `test_liq_*` in unit, integration and regression; `_liq_support.py` helper module (not a conftest: a conftest in `tests/integration` broke the regression import of `conftest`).
### Fixed (found while building and in Desktop)
- Simulator: invoices overdue beyond any observed delay are treated as never paid, matching the analytic distribution (week-1 receipts bias at tenth scale; demo outputs unchanged).
- Desktop inspection: money cards now show two decimals, delay-sensitivity charts are lines on a continuous axis, the Scenario slicer no longer filters the scenario bar charts on the stress page, line-chart axis titles hidden, forward policy line only over the forward weeks (VALIDATION_LOG).
### Not verified
- Phone layouts beyond one screen, slicer dropdowns and tooltips by hand, screen reader, clean environment, CI (LIQD-19, LIQD-20).

## [0.44.0] - 2026-12-12: SDL Inventory (project 7) M1 to M6
### Added
- `projects/07-sdl-inventory`: generator (5,000 SKUs, 4 warehouses, 200 suppliers, about 5,400 positions, 104 weeks, legacy (s, Q) policy simulated daily, lost sales, planted obsolescence, demand spikes and supplier degradation), 87 contract checks, DuckDB curated layer, 27 KPIs (INVT-01 to INVT-10).
- Forecast (Syntetos-Boylan, SES, Croston-SBA, chronological holdout), fill-rate safety stock with the lead-time variance term, MOQ-aware daily simulator, scenarios I1 to I5 with paired intervals, cost frontier, theoretical against simulated savings (INVT-15 to INVT-18).
- Power BI: model spec, 70 measures, generated Power Query, DS 2.0 theme, six pages plus Home with the owner's cover image, phone layouts, parity queries (INVT-11). DAX parity on 27 KPIs in six groupings: counts exact, ratios within 5e-7.
- M6: generated executive summary, A3 report, case study and LinkedIn post draft (not published), docs, project README (INVT-13).
- Tests: `tests/unit/test_inv_*` (config, KPIs, analytics), `tests/integration/test_inv_*` (generator, curated, models, Power BI spec, publication), `tests/regression/test_inv_pinned.py`; `inv_dev_build` fixture.
### Not verified
- The six report pages and phone layouts in Desktop, screenshots, clean-environment run, CI (INVT-19 to INVT-21).

## [0.43.3] - 2026-12-08: SDL Quality released
### Changed
- Release review 13 of 13: CI run 48205757219 on 0c197ff passed on Python 3.11 and 3.12 (QUAL-14). README, PROJECT_SPEC status, backlog and quality report updated.

## [0.43.2] - 2026-12-08: SDL Quality published
### Added
- Public Publish to web link for the report (published by the owner) in the project README, case study and LinkedIn draft (QUAL-22). The published copy was opened: Home with the cover image, Overview with the same card values as Desktop.

## [0.43.1] - 2026-12-08: SDL Quality Home cover image
### Added
- The owner's cover image on the SDL Quality Home page: `powerbi/build_cover.py` crops it below its embedded title and blends the wall and edges into Ivory 2; the image sits beside the title (hero text 660 px wide). Checked in Power BI Desktop on the desktop and phone layouts; `powerbi/screenshots/01-home.jpg` updated.

## [0.43.0] - 2026-12-08: SDL Quality M6 (publication documents, release review)
### Added
- `projects/06-sdl-quality/src/analytics/build_executive_summary.py`: generates `reports/executive/executive_summary.md` from the KPI reference files, the defect log, the capability table and the evaluation and scenario outputs (never the ground truth); asserts the facts its sentences state (QUAL-13).
- A3 improvement report ("stabilize before you measure capability"), case study and LinkedIn post drafts (not published), project README with screenshots and headline numbers.
- `tests/integration/test_qual_publication.py` (20): key figures must be in the summary, every percentage and every amount with a thousands separator in the documents must come from it, synthetic and draft markers, no document presents a signal as a defect, the summary equals a fresh render.

## [0.42.0] - 2026-12-08: SDL Quality M5 (Power BI report, validated in Desktop)
### Added
- `projects/06-sdl-quality/powerbi/`: snowflake spec (23 tables, 32 relationships; Product, Characteristic, Machine, Family and Process filter the SPC facts through Stream), 25 registry KPIs plus control-chart, capability, method-evaluation and scenario measures (77 in all), generated Power Query, DS 2.0 theme, eight pages (Home, Quality Executive Overview, Process Stability, Capability Analysis, Defect Investigation, Cost of Poor Quality, Improvement Scenarios, Methodology) with phone layouts, generated PBIP, parity queries by year, month, capability window, machine and stream, `run_parity.ps1` (QUAL-11, QUAL-12).
- `tests/integration/test_qual_powerbi_spec.py` (58 tests): among them, every dimension reaches every fact by one path, capability measures follow the gates, control-limit and specification measures never share a visual. Screenshots of every page.

### Fixed (found in Power BI Desktop)
- The location control chart was a flat line from a zero baseline; it now scales to its data (ADR-039). The flat first-pass-yield trend became a defect-rate trend; the return PPM trend is labelled incomplete in its last months (returns arrive 7 to 60 days after the batch).
- Overflowing notes, a cut chart description, a wrapped Ppk title, rotated Pareto labels (now horizontal bars), money cards rounding 1.93M to 2M, the Home model line, and the phone heights of the capability specification card and note; see `powerbi/validation/VALIDATION_LOG.md`.

### Results
- Row counts equal the dataset for all 20 loaded tables; the five parity queries match the Python KPIs (counts and money exactly, ratios and stream Cpk within 5e-7).

## [0.41.0] - 2026-12-08: SDL Quality M1 to M4 (design, generator, curated layer and SPC, evaluation, association and scenarios)
### Added
- `projects/06-sdl-quality/`: KPI definitions written before the generator (`docs/kpi_definitions.md`), data dictionary with ERD, assumptions, architecture, `config.yaml` with seed 20260106 and dev, demo and stress counts (QUAL-01, QUAL-02).
- Generator on SeedFactory streams: machines, products, characteristics with sampling plans and specifications, batches, process parameter readings (tool wear, coolant temperature, humidity, machine age), measurements, final inspection, defect events with root causes, customer returns and calibrations; 116 special causes injected in Phase II with separate ground truth; table contracts including the defect to batch to machine foreign keys (QUAL-03 to QUAL-06, QUAL-18). Demo: 30,000 batches, 480,000 measurements, 15,850 defect events; 110 checks pass.
- DuckDB staging, curated and SPC layers: chart choice from subgroup size and data type, Phase I limits with iterative exclusion, Western Electric rules, p and Laney p' attribute charts, gated capability; control limits and specification limits in separate tables; KPI registry of 25 KPIs with generated catalog (QUAL-07, QUAL-08, QUAL-15 to QUAL-17).
- Evaluation of the rules and gates against the planted causes, association models (OLS with batch-clustered errors, logit; fitted on 2024, checked on 2025) and COPQ scenarios Q1 to Q5 for 2026 on paired random numbers (QUAL-09, QUAL-10); `docs/model_card.md`.

## [0.40.3] - 2026-12-08: SDL Integrity published
### Added
- Public Publish to web link for the report (published by the owner) in the project README, case study and LinkedIn draft (INTG-21). The published copy was opened: Home with the cover image, Overview with the new filter row and the same card values as Desktop.

## [0.40.2] - 2026-12-08: SDL Integrity filter row
### Changed
- The filter row no longer leaves empty space: Fraud Risk Overview and Case Resolution get a short context note beside their three filters (as on Model Performance and Investigation Triage); Exception Monitoring and Transaction Investigation spread their four filters across the row. Owner request; checked in Desktop, four screenshots retaken.

## [0.40.1] - 2026-12-08: SDL Integrity Home cover image
### Added
- The owner's cover image on the SDL Integrity Home page: `powerbi/build_cover.py` (copied from project 4) blends it into the Ivory 2 canvas; the image box keeps its aspect. Checked in Desktop on the desktop and phone layouts; Home screenshot retaken.

## [0.40.0] - 2026-12-08: SDL Integrity M6 (publication documents, release review)
### Added
- `projects/05-sdl-integrity/src/analytics/build_executive_summary.py`: generates `reports/executive/executive_summary.md` from the KPI reference files, case log, evaluation and scenario outputs (never the ground truth); asserts the facts its sentences state.
- A3 improvement report ("investigations that start in the wrong place"), case study and LinkedIn post drafts (not published), project README with screenshots and headline numbers, `docs/architecture.md` (pipeline, stages, storage, reproduction) (INTG-13).
- `tests/integration/test_intg_publication.py`: quoted numbers must be in the summary, every percentage and CU amount in the documents must come from it, synthetic and draft markers, no document calls an alert fraud, the summary equals a fresh render.

### Fixed
- Validation log named the wrong seed (20260515; the demo build uses 20260105); the Desktop version (2.160.1233.0) is now recorded.

## [0.39.0] - 2026-12-08: SDL Integrity M5 (Power BI report, validated in Desktop)
### Added
- `projects/05-sdl-integrity/powerbi/`: star-schema spec (21 tables, 29 relationships), 21 registry KPIs plus investigation, case, evaluation and scenario measures in DAX, generated Power Query, DS 2.0 theme, eight pages (Home, Fraud Risk Overview, Exception Monitoring, Transaction Investigation, Model Performance, Case Resolution, Investigation Triage, Methodology) with phone layouts, generated PBIP, parity queries and `run_parity.ps1` (INTG-11, INTG-12).
- `tests/integration/test_intg_powerbi_spec.py` (58 tests); screenshots of every page.

### Fixed (found in Power BI Desktop)
- Power Query failed on the 30 open cases (null outcome); `_Closed Cases With Finding` returned a table from `IF`.
- Clipped card titles, scrolling bar charts, cut category names, a sideways-scrolling table, risk tiers sorted by value, the Home data line and the phone bar charts; see `powerbi/validation/VALIDATION_LOG.md`.

### Results
- Row counts equal the dataset for all 16 loaded tables; the five parity queries match the Python KPIs (counts and money exactly, ratios within 5e-7).

## [0.38.0] - 2026-12-08: SDL Integrity M1 to M4 (design, generator, curated layer, detection and triage)
### Added
- `projects/05-sdl-integrity/`: definitions, alert taxonomy (R01 to R12) and evaluation rules written before the generator (`docs/kpi_definitions.md`), data dictionary with ERD, assumptions, `config.yaml` (INTG-01, INTG-02, INTG-15).
- Generator on SeedFactory streams: suppliers, employees, purchase orders, approvals, goods receipts, invoices, payment runs, vendor bank changes and investigation cases, with process rules applied before noise; 9 injected scheme classes with separate ground truth (`gt_scheme`, `gt_document_label`); table contracts and process checks (INTG-03 to INTG-06). Demo: 252,129 invoices, 80,437 POs, 25,916 payments, 2,404 schemes; 109 checks pass.
- DuckDB staging, three-way match, alerts, risk roll-ups and model features (`sql/10` to `sql/40`), checked by an independent pandas rebuild of all 12 rules; KPI registry of 21 KPIs with generated catalog (INTG-07, INTG-08).
- Detection (`src/analytics/detection.py`): rules against an Isolation Forest fitted on 2024 without labels, equal alert budget on validation, random and largest-amount baselines, precision, recall, false positive rate, exposure capture, average precision, recall by class and PR curves on a chronological split; leakage guard (INTG-09, INTG-16 to INTG-18).
- Triage scenarios T1 to T5 (`src/simulation/triage.py`): investigation queues with weekly capacity, 200 paired replications; reports in `reports/evaluation/`; model card.
- Tests: 31 unit, 25 integration, 2 pinned regression (`test_intg_*`).

### Results (demo; synthetic; a flag is a suspicion, not a fraud finding)
- Test months (2025-H2, prevalence 1.5%): rules precision 23.3%, recall 87.3%; Isolation Forest 16.8% and 53.8%; combined recall 88.6% with 57% more flags; random 1.9% precision. The model finds every ghost-vendor invoice (rules 58.8%); overbilling stays weak for all methods.
- Triage at 60 investigations a week: rules by severity find 78.2% of test exposure; the model alone 61.5%; +50% capacity on rules 81.4%, on rules and model 83.4%.

## [0.37.1] - 2026-12-08: SDL Performance published
### Added
- Public Publish to web link for the report (published by the owner) recorded in the project README, case study and LinkedIn draft (PERF-22).

## [0.37.0] - 2026-12-08: SDL Performance report tables, CI fix
### Changed
- P&L Analysis: the P&L table (8 lines, 3 numbers) is now a waterfall from gross revenue to EBIT (actual, tooltips with budget and variance; increases Deep Forest, decreases mineral bronze, total muted sage). Profitability Drivers: the elasticity table (4 segments) is now a column chart of the instrumented estimate with its 95% interval.
- The two tables that stay (variance attribution by unit and month; top 15 products) hold detail rows; their header uses muted sage and alternate rows dark-muted, the lightest greens of the DS 2.0 palette (text contrast 4.5:1 or more, tested). Owner request.
- Screenshots 03 to 06 retaken in Desktop.

### Fixed
- CI (Python 3.11): `test_demo_aggregates_are_pinned` compared money sums exactly; the 3.11 job installs numpy from the `requirements.txt` ranges and its float rounding moved the demo net revenue by 98 CU in 263 M. Row and unit counts stay exact; money sums now use a 1e-6 relative tolerance.

## [0.36.0] - 2026-12-08: SDL Performance M6 (executive summary, A3, case study, release review)
### Added
- `projects/04-sdl-performance/src/analytics/build_executive_summary.py` and the generated `reports/executive/executive_summary.md`: company KPIs by fiscal year, the exact EBITDA attribution against budget, units, models against baselines, FY2026 scenarios, recommendations and limits. Narrative claims are asserted in the generator (it fails rather than print a sentence the data contradicts).
- `reports/executive/a3_improvement_report.md`, `assets/publication/case_study.md` and `linkedin_post_draft.md` (drafts, not posted); project README rewritten with screenshots and headline numbers (PERF-13).
- `tests/integration/test_perf_publication.py` (11): every quoted number is in the summary, every document says synthetic, drafts are marked, the summary equals a fresh render.

### Fixed
- Phone layout of Home: title and intro boxes scrolled inside; heights raised (checked in Desktop's mobile view).

### Changed
- Home cover image supplied by the owner: `build_cover.py` now moves the image background to the Ivory 2 token before fading the edges; the hero title is 24pt next to the image.

### Results (demo; synthetic)
- EBITDA against budget over FY2023 to FY2025: -5.44 M CU, of which volume 88.6%; units with more optimistic plans missed more (Spearman -0.76, n = 15).

### Not verified
- CI for these changes (nothing committed yet); a real phone, a screen reader, the owner's review; the report is not published.

## [0.35.0] - 2026-12-08: SDL Performance M5 (Power BI report, DAX parity)
### Added
- `docs/design-system/v2/tokens.json`: SA Design System 2.0 transcribed from the owner's PDF (primitives, derived colors, roles, restrictions, typography) and a chart palette mapping marked for review (ADR-032).
- `projects/04-sdl-performance/powerbi/`: model spec (15 tables, 19 relationships), 75 DAX measures (the 27 registry KPIs under their registry names, budget, forecast, forecast accuracy, attribution, elasticity and scenario measures), generated Power Query, DS 2.0 theme, the standard layout chrome and 8 pages (Home, Executive Financial Overview, P&L Analysis, Profitability Drivers, Budget & Forecast Variance, Product and Business Unit Performance, Scenario Planning, Methodology & Definitions); PBIP in `pbip/` with a placeholder data path (PERF-11, PERF-12, PERF-18).
- `powerbi/validation/`: parity query generator, five parity queries, `run_parity.ps1`, validation log; `DESIGN_QA_CHECKLIST.md`; screenshots of every page.
- `tests/integration/test_perf_powerbi_spec.py` (58 tests).
- Generator options found in Desktop QA: `labels` per column (readable names for code values, in Power Query), `display` per visual (short headers), continuous month axis (`axisType 'Scalar'`).

### Verified in Power BI Desktop
- Row counts equal the Python dataset; DAX parity with the Python KPIs to 5e-7 for every group; scenario cards match `scenarios_demo.md`.

### Not verified
- Phone layouts in Desktop, a screen reader, the owner's review. Projects 1 to 3 still use the v1 design tokens.

## [0.34.0] - 2026-12-08: SDL Performance M4 (elasticity, driver forecast, variance attribution, scenarios)
### Added
- `projects/04-sdl-performance/src/analytics/elasticity.py`: price elasticity by segment from FY2023 to FY2024, least squares (baseline) and list price as instrument (used), cluster-robust intervals.
- `src/analytics/forecast.py`: driver forecast of net revenue and contribution margin per product x segment x month, FY2025 origins month by month, horizons 1 to 3, against seasonal naive and the company budget (and the company reforecast for reference); WAPE and bias (PERF-19).
- `src/analytics/variance.py`: EBITDA variance against budget split into volume, mix, price, variable cost, new/lost and fixed costs, evaluated against the injected events and the planning bias.
- `src/simulation/scenarios.py`: FY2026 driver model, scenarios S1 to S5 with 200 paired replications (exact common random numbers), 95% intervals and replication spread; scenario factors in `config.yaml`.
- `src/analytics/run_analytics.py` and the build: tables `elasticity_estimate`, `model_forecast`, `variance_attribution` (analytical_estimate) and `scenario_run`, `scenario_kpi`, `scenario_delta` (scenario); `reports/evaluation/` (evaluation and scenario reports, CSVs). `docs/model_card.md` (PERF-09).
- Tests: `tests/unit/test_perf_analytics.py` (9) and `tests/integration/test_perf_models.py` (6: origins, chronology, no future information, training-years-only elasticity, consistency, and the demo results quoted in the model card).

### Results (demo; synthetic, estimates and simulations labelled as such)
- Elasticity: the instrumented estimate has a mean absolute error of 0.18 against 0.36 for least squares; its interval covers the truth in 3 of 4 segments (Distributors -1.74 against -1.24).
- Forecast WAPE on net revenue at product x month, one month ahead: driver 8.4%, company budget 10.3%, seasonal naive 13.5%. At business unit level, three months ahead, the driver loses to the budget (4.0% against 3.6%).
- All 9 injected events with a money effect show in their matching component; volume effect vs planning bias Spearman -0.76 (n = 15).
- FY2026: input cost +10% lowers EBITDA by 3.76 M CU; adding a 3% price increase brings the loss to 2.46 M CU.

### Not verified
- No Power BI asset exists yet; DAX parity is M5.

## [0.33.0] - 2026-12-08: SDL Performance M3 (curated layer, KPIs, price-volume-mix)
### Added
- `projects/04-sdl-performance/sql/10_staging.sql` and `20_curated.sql` (DuckDB): staging views (reference forecast per month, sales plans by account, actual sales) and the curated tables `pnl_month` and `product_segment_month`; `src/transformations/curated.py` runs them (PERF-07).
- `src/analytics/pvm.py`: price-volume-mix at product level with a separate new/lost component, on net revenue and on contribution margin (which adds a cost effect); `pvm_component` covers actual vs budget and actual vs prior year by year and month, for the company and each unit (PERF-17).
- `src/analytics/kpis.py`: 27 KPIs (P&L to EBIT, contribution margin, break-even, margin of safety, operating leverage, budget and forecast variances, PVM effects) as sums or ratios of sums over the curated rows; generated `docs/kpi_catalog.md` (PERF-08).
- Build: 7 curated checks (curated vs ledger, plans and invoice lines in integer cents; pnl_month vs product_segment_month; forecast reference months; PVM residual), curated parquet files, and KPI reference files in `reports/quality/` (monthly, yearly, yearly by unit and by segment, snapshot), the targets of the M5 DAX parity check.
- Tests: `tests/unit/test_perf_kpis.py` (14: the worked examples of kpi_definitions.md as hand-computed fixtures, months without a forecast, ratios of sums, Corporate, product and segment selections, PVM on random sets, the committed catalog equals a fresh render) and `tests/integration/test_perf_curated.py` (8: an independent pandas rebuild of actuals, budgets, forecast reference, yearly KPIs and the PVM table from the raw tables; a broken curated table fails the checks).

### Changed
- The M1 `plan_variance_month` table is dropped: variances are KPIs over `pnl_month` (ADR-030). `pnl_month` is at cost center grain, not business unit.

### Results (demo; synthetic)
- Net revenue 86.75, 87.81 and 88.89 million CU in FY2023 to FY2025; EBITDA margin 15.1%, 14.6% and 13.9%; net revenue 4.2%, 4.6% and 1.6% below budget. Against budget, the volume effect is the largest component every year (-4.0, -5.2 and -2.5 million CU of net revenue). These are properties of the synthetic draw, not findings about any business.

### Not verified
- No forecast model, scenario or Power BI asset exists yet; the DAX parity check is M5.

## [0.32.0] - 2026-12-07: SDL Performance M2 (generator, contracts, quality)
### Added
- `projects/04-sdl-performance/src/generation/generator.py`: one monthly simulation on SeedFactory streams (FY2022 warm-up, FY2023 to FY2025 published) for 15 raw tables and 4 ground-truth tables: products with lifecycle, price lists, cost index, invoice lines, cost documents with accruals, ledger, budget and quarterly reforecasts (PERF-03, PERF-04).
- Injected events in `data/ground_truth`: 2 input-cost shocks, 2 price wars, 2 volume losses, 3 one-off expenses, 4 misclassified postings, plus hidden elasticities and planning bias (PERF-05).
- `src/generation/contracts.py`: 147 checks (table contracts and the reconciliation identities of kpi_definitions.md section 8 in integer cents); `build_dataset.py` writes data, provenance and `reports/quality/` (PERF-06).
- Tests: `tests/unit/test_perf_generator_units.py` (8), `tests/integration/test_perf_generator.py` (17: contracts, counts, leakage, reproducibility, a negative test, P&L identities, price lowers volume, events visible, cost shock lowers contribution margin, reforecast reacts, plan separation, demo pins), `tests/regression/test_perf_pinned.py` (2) (PERF-10).
- Config: generator parameters (demand, invoice, pricing, costs, fixed costs, planning).

### Changed
- Planning bias range [-3%, +10%] to [-6%, +8%]; planner's assumed elasticity -1.0 to -1.2; planned material inflation 3% added to standard costs (ADR-029).

### Fixed (found while generating)
- Every product faded in the last six months of FY2025, not only discontinued ones (now covered by a unit test).
- A misclassified invoice could leave an accrual reversal alone on its account and turn the month's ledger line positive; months with a reversal are no longer candidates.

### Not verified
- No KPI, curated layer, analysis or Power BI asset exists yet. Every parameter is an assumption; demo levels (net revenue about 87 to 89 million CU a year, EBITDA margin 14 to 15%) are results of them.

## [0.31.0] - 2026-12-07: SDL Performance M1 (definitions, entity model, config)
### Added
- SDL Performance `docs/kpi_definitions.md`: sign convention, 16-account chart of accounts with P&L line and cost behavior, P&L structure, profitability KPIs (net revenue to EBIT, contribution margin, break-even, operating leverage), actual/budget/forecast rules, PVM on revenue and contribution margin with worked examples, forecast evaluation rules, ten reconciliation identities and the causal chain, written before any code (PERF-15).
- SDL Performance `docs/data_dictionary.md` (ERD, 15 raw tables, 4 ground-truth tables, curated, analytical and scenario design) and `docs/assumptions.md` (PERF-01).
- SDL Performance `config.yaml`: FY2023 to FY2025 window with an unpublished FY2022, 5 operating units plus Corporate, 4 segments, 19 cost centers, the chart of accounts, product lifecycle, company forecast versions, injected event classes and planning bias, KPI parameters, forecast protocol and a first draft of the scenarios (PERF-02).
- `tests/unit/test_perf_config.py`: 15 tests.

### Not verified
- No data, KPI, forecast, simulation or Power BI asset exists yet. Every parameter is an assumption, not calibrated to anything real. The Mermaid ERD was not rendered.

## [0.30.0] - 2026-12-07: SDL Control M6 (findings and publication documents)
### Added
- `projects/03-sdl-control/src/analytics/build_executive_summary.py` writes `reports/executive/executive_summary.md`: KPIs from the curated tables, model results by re-running the M4 evaluation on the saved dataset (about 5 s), scenario results from the CSVs (CTRL-13).
- `reports/executive/a3_improvement_report.md` (late supplier deliveries and service protection; the action plan is labelled illustrative), `assets/publication/case_study.md` and `linkedin_post_draft.md` (drafts, not posted). Project README rewritten in the SDL Flow structure with the eight Desktop captures.
- `tests/integration/test_control_publication.py` (11): figures quoted in the README, A3, case study and post are in the summary; the summary equals a fresh render; each document says "synthetic"; the drafts say they are drafts.
- PROJECT_SPEC acceptance criteria ticked, each with its test.

### Findings (demo data; estimates and simulations labelled as such)
- OTIF 74.0%, mostly lateness (on-time 79.2%, in-full 93.4%). Chronically late and erratic suppliers (an estimated segment) carry 31.6% of lines and 68.0% of late lines; the four DCs are within 3.4 points of OTIF. Category 8 has a 76.4% fill rate with normal supplier OTIF, and all six demand-spike flags. Three extra days of safety stock, given a supplier outage, recover +2.10 pp of fill rate (+1.56 to +2.64) at +2.90 days of supply.

### Not verified
- A real phone, screen reader, the owner's review of the pages and documents. The owner published the report (Publish to web); Home and Global Control Tower of the published copy were opened and match Python, the other pages were not.

## [0.29.0] - 2026-12-07: SDL Control M5 (Power BI)
### Added
- `projects/03-sdl-control/powerbi/`: star-schema spec (6 dimensions, 10 fact tables, 29 active relationships), 60 DAX measures (the 21 registry KPIs by name), generated Power Query, theme from the design-system tokens, seven pages plus Home with phone layouts, generated PBIP (CTRL-11, CTRL-12).
- Parity queries for five groups (whole window, month, warehouse, category, first 20 suppliers) and `run_parity.ps1`; `build_dataset.py` writes the whole-window and supplier-sample references.
- Home cover image supplied by the owner (`assets/brand/control-hero-original.png`, blended by `build_cover.py`).
- `tests/integration/test_control_powerbi_spec.py` (54 tests). `powerbi/README.md`, `validation/VALIDATION_LOG.md`, `DESIGN_QA_CHECKLIST.md`, eight real Desktop captures in `powerbi/screenshots/`.

### Verified in Power BI Desktop (demo data)
- Row counts equal the Python dataset; all five parity queries agree with the Python reference to 5e-7; shipment KPIs blank under a category filter as required.

### Fixed (found by opening the report)
- Month labels blank (timestamp typed as date in Power Query), suppliers without orders shown as "(Blank)" (now `no_orders`), scrolling category charts, clipped footer and notes, truncated model card; phone layout of Home, Methodology and slicers.

### Changed
- `scenarios.paired_deltas` adds `baseline_mean` itself.

### Not verified
- A real phone, publication (M6), the owner's review. A first Desktop refresh reported a cyclic-reference error that did not recur; cause not found.

## [0.28.0] - 2026-12-07: SDL Control M4 (analytics, stockout risk, scenarios)
### Added
- `src/analytics/supplier_analysis.py`: supplier segmentation, late-delivery risk model with as-of features, exception detection, each against a simple baseline and the hidden truth (CTRL-09).
- `src/analytics/demand_analysis.py`: ABC x XYZ, naive / moving average / exponential smoothing with a chronological split; model and smoothing constant chosen on validation weeks (CTRL-18).
- `src/analytics/stockout_risk.py`: 14-day stockout probability from state known at each weekly origin, logistic recalibration fitted before the test period.
- `src/simulation/scenarios.py`: six scenarios (baseline, supplier outage, lane congestion, demand spike, outage with mitigation, combined), replicated, `data_origin = scenario`, paired differences with 95% intervals (CTRL-19). Config sections `scenario_runs`, `scenarios`; the generator accepts `scenario_disruptions`.
- KPI registry grows to 21: Forecast Accuracy, Forecast Bias, Stockout Risk (NaN when the analytical tables are absent). `build_dataset.py` writes the analytical tables, `reports/evaluation/evaluation_<env>.md` and the KPI references including them. `docs/model_card.md` written.
- Tests: `test_control_analytics_units.py` (6) and `test_control_analytics.py` integration (6): no-future perturbation of forecasts, as-of supplier features, truncation of stockout risk, calibration blind to test outcomes, scenario tags.

### Changed
- The generator draws the departure jitter on every day (so scenarios share the random stream); this moves the seed stream. Dev and demo pins re-set (demo: 205,925 POs, 420,721 shipment events, 679,666 ledger rows; dev: 1,925 POs).

### Demo results (assumption-driven; see docs/model_card.md)
- Supplier segmentation 93.4% four-class agreement; the late-risk model does not beat the supplier's own late rate (AUC 0.784 vs 0.783); outage detection finds 1 of 3 windows; exponential smoothing WAPE 0.62 vs naive 0.78 one week ahead; stockout risk ranks as well as low days of supply (AUC 0.836 vs 0.835) with a better Brier (0.063 vs 0.085 for a constant) after recalibration.

### Not verified
- The rules and the generator share an author, so agreement with the truth is weak evidence. Eight injected windows are too few for detection rates. Scenario pairing is approximate. DAX parity and Power BI are M5.

## [0.27.0] - 2026-12-07: SDL Control M3 (curated layer, KPIs)
### Added
- `sql/10_staging.sql`, `sql/20_curated.sql`, `src/transformations/curated.py`: DuckDB builds `po_line_fact`, `shipment_fact`, `sales_line_fact`, `sku_dc_week` (CTRL-07). 15 reconciliation checks against the raw tables; the quality report now has 118 checks.
- `src/analytics/kpis.py`: registry of 18 KPIs (10 inbound, 5 outbound, 3 inventory) with a reference implementation each, monthly and by-warehouse and by-category values written to `reports/quality/` (the DAX parity target for M5), generated `docs/kpi_catalog.md` (CTRL-08).
- Tests: `test_control_kpis.py` (12, hand-computed fixture incl. the worked examples of the definition sheet), `test_control_curated.py` (5, independent pandas rebuild of OTIF, fill, turnover and days of supply from raw). Full suite 408 passed in 5m45s, ruff check and format clean.

### Changed
- Definitions sheet corrected: order-level OTIF, perfect order rate and line fill rate are **not** bounded by their line-level companions (a counter-example exists); only OTIF <= on-time and OTIF <= in-full, and fill + backorder + cancelled = 1, are guaranteed. The planned `supplier_month` table was dropped.

### Not verified
- Stockout Risk and Forecast Accuracy are not in the registry yet (M4 analytical outputs). DAX parity and Power BI are M5. Inventory turnover (about 21 per year in the demo) and days of supply (about 17) reflect the generator's lean-stock assumptions, not any benchmark.

## [0.26.0] - 2026-12-07: SDL Control M2 (generator, contracts, quality)
### Added
- `src/generation/generator.py`: one daily replenishment simulation (vectorized over SKUs) produces 13 raw tables: suppliers, SKUs, POs and lines, shipments and events, sales orders and lines, inventory ledger, weekly snapshots, weekly demand. Hidden supplier profiles and 8 injected disruptions go to `data/ground_truth` (CTRL-03, 04, 05, 17).
- `src/generation/contracts.py`: 103 checks, including exact reconciliation of the ledger to every weekly snapshot (on hand, on order, backorder), fill + backorder + cancelled = ordered, demand history = sales lines (CTRL-06, 16).
- `build_dataset.py`, quality reports in `reports/quality/`.
- Tests: `test_control_generator.py` (16), `test_control_generator_units.py` (3), `test_control_pinned.py` (2) (CTRL-10). Full suite 391 passed, ruff clean (18 minutes on this machine).

### Changed
- Window is 52 whole ISO weeks, 2024-12-30 to 2025-12-28, with a 90-day warm-up; `dim_calendar` has 454 rows. Config gained `supplier_behavior`, `supply`, `demand`, `replenishment`. Docs updated to match.

### Demo result (assumption-driven, not real)
- 205,891 POs (197,285 placed in the window), 420,448 shipment events, 400,312 sales lines, 153,161 demand rows. On-time 79%, in-full 93%, OTIF 74%, first-pass fill 92%.

### Not verified
- No KPI is computed through the curated layer yet (M3). Cancellation of purchase orders, split shipments and transfers are not modelled. Parameters were tuned to the volume targets, not calibrated to anything real.

## [0.25.0] - 2026-12-07: SDL Control M1 (definitions, entity model, config)
### Added
- SDL Control `docs/kpi_definitions.md`: inbound (OTIF, on-time, in-full, lead time, variability) and outbound (fill rate, backorder) definitions at line and order level, inventory, forecast and logistics terms, and the causal chain, written before any code (CTRL-15).
- SDL Control `docs/data_dictionary.md` (ERD, 16 raw tables, 2 ground-truth tables, curated and scenario design) and `docs/assumptions.md` (CTRL-01).
- SDL Control `config.yaml`: 12-month window, 4 DCs, entity counts (`orders` renamed `purchase_orders`; `sales_orders` and `sales_order_lines` added), supplier profile shares, disruption classes, KPI parameters, forecast protocol (CTRL-02).
- `tests/unit/test_control_config.py`: 10 tests. Full suite 370 tests: 369 passed at first run, the one failure (spec wording check) fixed, ruff clean.

### Not verified
- No data, KPI, forecast, simulation or Power BI asset exists yet. Volumes, profile shares and policy parameters are assumptions, not calibrated to anything real.

## [0.24.0] - 2026-12-07: SDL Flow M6 (README, A3 report, case study, release review)
### Added
- `src/analytics/build_executive_summary.py` writes `reports/executive/executive_summary.md` from the curated tables, raw dimensions and scenario CSVs.
- `reports/executive/a3_improvement_report.md` (Line 3), `assets/publication/case_study.md` and `linkedin_post_draft.md` (drafts, not posted), `docs/architecture.md` rewritten with pipeline and ERD diagrams.
- `tests/integration/test_flow_publication.py` (7): numbers quoted in the documents exist in the summary; documents say "synthetic"; the summary equals a fresh render.
### Changed
- Project README rewritten (status, headline numbers, quick start, checks, limitations); stale statuses in PROJECT_SPEC, model card and assumptions updated.
- RELEASE_CHECKLIST: review of 02-sdl-flow, 13 of 13 (CI green on 3.11 and 3.12, commit dd5d8d5). Desktop version recorded (2.160.1151.0).
### Verified
- Fresh Python 3.12 venv from `requirements-lock.txt`: 360 tests pass, ruff clean; 360 pass in the project venv, ruff check and format clean.

## [0.23.0] - 2026-12-07: SDL Flow M5 (Power BI model and report, inspected in Desktop)
### Added
- `projects/02-sdl-flow/powerbi/`: model spec (16 tables, 19 relationships), 66 DAX measures (17 KPIs mirroring `kpis.py`), generated Power Query, theme from tokens only, 7 pages plus Home with phone layouts, generators and the committed PBIP.
- Parity queries (`validation/build_parity_query.py`): plant, by line, by station, flow (utilization, shares, flow score, queue wait) and loss minutes against the Python reference files; new reference `reports/quality/station_flow_demo.csv` (`flow_analysis.station_flow_reference`).
- Tests: `tests/integration/test_flow_powerbi_spec.py` (51).
### Verified in Power BI Desktop (owner opened the model)
- Row counts equal the Python dataset; all five parity queries agree with the Python reference (largest difference 5e-7). `validation/run_parity.ps1` runs them.
### Fixed
- `Scenario Reading` failed (MAX on a Boolean); parity query columns collided with model columns (now prefixed `r_`); `build_tmdl.py` removes stale visuals.
### Changed
- Small tables replaced by charts; Home page carries the owner-supplied image.
### Desktop inspection
- All eight pages and the phone layout preview of every page were inspected in Power BI Desktop; eight real captures are in `projects/02-sdl-flow/powerbi/screenshots/`; the owner published the report (link in the project README).
- Fixed after inspection: Line slicer forced to Line 1 on every page (single-select slicer now has its own sync group), charts that scrolled or hid categories (now columns), clipped footer, Methodology boxes, Executive card title, month axis on phones (short month names), taller phone bar charts.
### Not done
- Test on a real phone; republish after the last layout changes.

## [0.22.0] - 2026-12-06: SDL Flow M4 (scenarios A to F)
### Added
- Scenario runner (`src/simulation/scenarios.py`, `run_scenarios.py`): 9 scenarios (A baseline, B changeover, C reliability, D1 to D3 capacity at ASSEMBLE, MACHINE, TEST, E1 and E2 operators, F demand +20%), 10 replications each in the demo, paired differences with 95% t intervals, tables `scenario_run`, `scenario_kpi`, `scenario_delta` tagged `data_origin = scenario`, report `reports/evaluation/scenarios_demo.md`.
- Plant engine: operators per station (concurrency cap, helper speed-up), `FlowGenerator.simulate()` with replication seeds and added machines. Facts and pinned values are unchanged.
- Tests (302 in total): operators in the plant (2), scenario integration (7: definitions, tags, reproducibility, confidence interval, paired deltas, baseline vs facts, capacity and labour effects). Event-log contracts pass in all 9 scenarios.

### Fixed
- `order_flow` dropped orders that had no production event yet (invisible in the facts, visible when a scenario is overloaded); it now keeps them and WIP counts them.

### Results (demo, lead time vs baseline, 95% CI)
- Capacity at ASSEMBLE -7.8 h (-9.1 to -6.5), on-time +7.3 pp; at MACHINE or TEST no distinguishable effect. Reliability -5.2 h, changeover -2.5 h (not cost-equalised). Helper at ASSEMBLE -3.0 h (assumed gain). Moving an operator off MACHINE: +336 h. Demand +20%: +54 h, on-time -35 pp. OEE falls 5.5 points when a machine is added.

### Not verified
- No cost model; helper gain is an assumption; no real plant is represented. Power BI page 5 and DAX parity are M5.

## [0.21.0] - 2026-12-06: SDL Flow M3 (curated layer, KPIs, analysis)
### Added
- DuckDB curated layer (`sql/10_staging.sql`, `sql/20_curated.sql`, `src/transformations/curated.py`): `machine_period` (7,300 machine-days), `order_flow`, `line_day`. 11 reconciliation checks against the raw tables; the quality report now has 90 checks, all pass (dev and demo).
- KPI registry `src/analytics/kpis.py` with 17 KPIs, hand-computed fixture tests and a generated `docs/kpi_catalog.md` (a test fails if it drifts). Reference monthly CSVs (plant, by line, by station) in `reports/quality/` are the future DAX parity target.
- `src/analytics/flow_analysis.py`: OEE loss waterfall and Pareto, station flow shares, blocking-starvation bottleneck rule scored against the utilization baseline and the hidden truth; report in `reports/evaluation/`. `docs/model_card.md` written.
- 19 new tests (293 total, ruff clean).

### Changed
- Quality is ideal-time-weighted (equals good/total for one product) so that Availability x Performance x Quality equals ideal time of good units / planned production time exactly; the plain count ratio differed by 0.08 points. Added Equipment OEE (excluding starved and blocked time) as a companion KPI. Both are in `docs/kpi_definitions.md`.

### Results (demo, whole window)
- OEE 42.4% (Availability 47.8%, Performance 90.5%, Quality 98.0%); Equipment OEE 76.4%. Starved time is 40.7% of planned production time, the largest loss; the plant is not saturated, only its assembly stations are.
- Both bottleneck rules find ASSEMBLE on all three lines (utilization 36 of 36 line-months, flow rule 35 of 36). The baseline is not beaten; stated in the model card.

### Not verified
- The flow rule has not been tested where utilization and the true bottleneck differ. DAX parity and Power BI are M5.

## [0.20.0] - 2026-12-06: SDL Flow M2 (generator, contracts, quality)
### Added
- SDL Flow SimPy plant engine (`src/simulation/plant.py`) and generator (`src/generation/generator.py`): 12 raw tables and 2 ground-truth tables. Demo (seed 20260102): 6,000 orders, 26,915 production events, 59,439 downtime rows, 4,817 maintenance events; generation takes about 1.5 s.
- Causal model: run hours since preventive maintenance -> wear -> cycle time, failure hazard and scrap; changeovers by family step; starvation and blocking from finite buffers; seasonal demand; 9 injected anomalies with labels in `data/ground_truth`.
- `contracts.py` (79 checks incl. routing validity, station-to-station quantity reconciliation, no overlap, job and machine time partition), `build_dataset.py` and quality reports `reports/quality/quality_report_{dev,demo}.md`.
- 22 tests: plant engine on tiny plants with known answers, generator integration (contracts, negative test, reproducibility, causality, anomalies, leakage guard) and pinned demo aggregates. Full suite 274 passed, ruff clean.
- `docs/assumptions.md` (generator assumptions, causal rules, limitations); data dictionary updated to the generated tables.

### Changed
- Plant now runs 24/7 (was Mon to Fri in M1) so no job straddles a weekend. Amends ADR-017: the fact generator is the SimPy engine itself, not a separate scheduler.

### Not verified
- No KPI is computed yet (M3). Cycle times, failure rates and load targets are assumptions; demo load is about 80% effective on the busiest stations and about 8% of orders finish late, which is a result of the assumptions, not a calibration to anything real.

## [0.19.0] - 2026-12-06: SDL Flow M1 (definitions, entity model, config)
### Added
- SDL Flow `docs/kpi_definitions.md`: time hierarchy, OEE, MTBF, MTTR, flow KPIs and the bottleneck rule, written before any code (FLOW-15).
- SDL Flow `docs/data_dictionary.md`: entity model, ERD and table rules (design only; nothing is generated yet) (FLOW-01).
- SDL Flow `config.yaml`: 12-month window, plant topology (3 lines, 15 stations, 20 machines, 3 shifts), 4 product families and 3 routings (FLOW-02).
- `tests/unit/test_flow_config.py`: 10 tests on topology, shifts, routings and mode scaling. Full suite 252 passed, ruff clean.

### Not verified
- No data, KPI, simulation or Power BI asset exists yet. The nominal cycle times and the shift calendar are plant assumptions, not calibrated to anything.

## [0.18.3] - 2026-12-06: tested in the Power BI mobile app
### Verified (reported by the owner, not observed by the assistant)
- The republished report opens without problems in the Power BI mobile app, and the Home title shows both lines.

### Not verified
- Which other pages were looked at in the app was not reported; Due Diligence and Findings & Remediation phone layouts have not been seen by anyone in this project. No app screenshots were taken.

## [0.18.2] - 2026-12-06: Home title on the phone layout
### Fixed
- Home phone layout: the title bar was 64 px and clipped the second line of "Supplier Risk & Compliance Intelligence"; it is now 88 px. Checked in Desktop's Mobile layout view (new capture `m1-home.jpg`). 242 tests pass.

### Not verified
- The Publish to web copy was made before this fix and was not republished, so its phone layout keeps the old title height until the report is published again.

## [0.18.1] - 2026-12-06: published report link
### Added
- Public Publish to web link for the report recorded in the project README, case study and LinkedIn draft (https://app.powerbi.com/view?r=eyJrIjoiNGZiNjc0MDktMDI1NS00NTU5LWE3OGYtZjUyYjI5ZDBhODc3IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9). The owner published it; it is public by design (synthetic data).

### Verified
- Opened the link in a browser without signing in: Home loads, navigation to Executive Risk Overview works, and the KPIs match the Desktop values (average score 23.1, High or Critical 11.2%, overdue due diligence 9.6%, open critical findings 59, exposure 22.9%; model v1.2, as of 31 Dec 2025). The web viewer lists 6 pages (Supplier Detail is a hidden drill-through page).

### Not verified
- The other pages in the published copy were not opened. In a narrow browser window the viewer shows the desktop layout scaled down, so the phone layouts could not be seen there; they apply in the Power BI mobile app, which was not tested.

## [0.18.0] - 2026-12-06: phone layouts (RISK-28), CI Node 24, margin check

### Added
- Phone (mobile) layout for all seven report pages, generated by `build_pages.py` (`mobile_layout`, one `mobile.json` per visual, schema visualContainerMobileState 1.0.0): single 320 px column, month slicer plus the first page filter, one KPI card per row, charts and tables full width. Not on the phone: header navigation, status line, footer, remaining slicers, decorative icons and images. Two tests added.

### Changed
- CI: `actions/checkout` v4 to v7 and `actions/setup-python` v5 to v7 (both run on Node 24), which removes the "Node.js 20 is deprecated" annotation.
- Band hysteresis margin kept at 2 points after comparing with public credit-rating stability (ADR-016 follow-up); no model change.

### Verified
- 242 tests pass. The phone view was opened in Desktop 2.159 and inspected on Home, Executive Overview, Supplier Risk Matrix, Supplier Detail and Methodology; Due Diligence and Findings & Remediation use the same rules and were not scrolled. CI run on the new action versions (commit e63d057) passed on Python 3.11 and 3.12 with no annotations, so the Node 20 warning is gone: https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/47711726914.

### Not verified
- Phone layouts on a real phone or in the Power BI mobile app; tables scroll sideways at phone width; large KPI values were checked at one height (92 px).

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
