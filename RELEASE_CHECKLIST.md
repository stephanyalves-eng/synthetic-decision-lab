# Release Checklist (Definition of Done)

A project may be marked completed only when every box is checked with evidence. A failing critical test stops the release.

- [ ] Data pipeline runs from a clean environment (fresh venv, lockfile install)
- [ ] Core business rules pass validation (contracts, reconciliation, chronology)
- [ ] KPI calculations verified against independent hand-computed fixtures
- [ ] Analytical module tested (baseline, leakage, chronological split where relevant)
- [ ] Reproducibility test passes (same seed => same content)
- [ ] Power BI assets present and actually opened and inspected (state tool and version)
- [ ] User-facing visuals come from the real implementation
- [ ] Synthetic-data labelling visible in every report and README
- [ ] README complete; business case traceable to pipeline outputs
- [ ] Limitations and technical debt documented
- [ ] No fabricated results, no claims of real-world deployment
- [ ] CHANGELOG, DECISIONS, QUALITY_REPORT updated
- [ ] CI green (lint, unit, integration)

## Sign-off record

| Project | Date | Evidence | Result |
|---|---|---|---|
| 01-sdl-risk | 2026-11-22 | Review below | **Checklist passed** (13 of 13) |
| 02-sdl-flow | 2026-12-07 | Review: 02-sdl-flow below | **Checklist passed** (13 of 13) |
| 03-sdl-control | 2026-12-07 | Review: 03-sdl-control below | **Checklist passed** (13 of 13) |
| 04-sdl-performance | 2026-12-08 | Review: 04-sdl-performance below | **13 of 13** (CI run 47991360477 on 3ab94a1) |
| 05-sdl-integrity | 2026-12-08 | Review: 05-sdl-integrity below | **13 of 13** (CI run 48130062996 on a4c1c5a) |
| 06-sdl-quality | 2026-12-08 | Review: 06-sdl-quality below | **13 of 13** (CI run 48205757219 on 0c197ff) |
| 07-sdl-inventory | 2026-12-12 | Review: 07-sdl-inventory below | **Not passed: 11 of 13** (CI run 49059884429 green on Python 3.11 and 3.12; seven pages inspected on the published report with screenshots, not in Desktop; phone layouts and clean environment not done) |
| 08-sdl-liquidity | 2026-12-13 | Review: 08-sdl-liquidity below | **Not passed: 12 of 13** (CI runs 49087131025 on 2315c1c and 49087972969 on 283852b green on Python 3.11 and 3.12; clean environment not run; phone layouts and hand-used slicers not verified) |

## Review: 01-sdl-risk (2026-11-22)

Checked item by item. A tick needs evidence from a run in this review or one cited with its log.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done | Fresh Python 3.12.10 venv, `requirements-lock.txt` install, `pip install -e . --no-deps`: 224 tests passed, ruff clean. Python 3.11 with `requirements.txt` (what CI installs): 224 passed, ruff and format clean. Not re-run from clean: full demo-scale generation (the shared `data/` folder holds the demo data used by Power BI). |
| 2 | Core business rules | Done | Quality report: 68 checks, 0 errors (contracts, keys, chronology, finding-to-action, spend vs purchase orders). Exposure reconciles supplier to portfolio (`test_exposure_reconciles_from_supplier_to_portfolio`); demo spend totals 567,797,234.48 in purchase orders and in monthly performance. RISK-17 and RISK-18 were already implemented; the backlog was stale. |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit` fixtures; DAX parity on 10 KPIs x 24 months, largest difference 6e-7 (VALIDATION_LOG). |
| 4 | Analytical module | Done | The score is rule-based and tested (fixtures, monotonicity, bounds, truncation test for look-ahead). No ML model, so no chronological split applies, but `docs/model_card.md` was written 2026-11-22 (purpose, data, evaluation, weight sensitivity, limitations; RISK-09 closed). |
| 5 | Reproducibility | Done | Same seed gives identical content (`tests/integration/test_risk_generator.py`), plus dev-scale regression pins. |
| 6 | Power BI opened and inspected | Done | Power BI Desktop 2.159; keyboard and Tab also in the service (run 11). After the last layout change, Home, Executive Overview and Risk Matrix were reopened with data; the other four pages were not re-inspected. |
| 7 | Visuals from the real implementation | Done | Seven screenshots retaken from the final generated project in Desktop 2.159 with demo data (VALIDATION_LOG run 12). |
| 8 | Synthetic labelling | Done | README, executive summary, case study, report footer on every page. |
| 9 | README and traceability | Done | README rewritten; numbers trace to `reports/quality/kpi_snapshot_demo.md` and the curated tables. |
| 10 | Limitations and debt | Done | README, `docs/backlog.md`, QUALITY_REPORT (mobile, hysteresis RISK-22, never-closing findings RISK-25, model card). |
| 11 | No fabricated results | Done | Calibration targets are assistant-proposed ranges and are labelled so; owner review of the ranges is still pending. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | Updated this session. |
| 13 | CI green | Done | First run on GitHub Actions, commit 6ff750a (private repo stephanyalves-eng/synthetic-decision-lab): lint, format, unit, integration and regression green on Python 3.11 and 3.12 (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/45083566365). Earlier note: the repository had no commits and CI had never run. CI uses ranges from `requirements.txt` on 3.11 and 3.12 (both pass locally); `requirements-lock.txt` installs on 3.12 only (numpy 2.5.5 has no 3.11 build). |

**Result: checklist passed 2026-11-22 (13 of 13); re-run after model v1.2 (RISK-22): tests 240 pass, Desktop parity and screenshots redone, CI re-run green on commit 002c568 (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/45086409018).** Known gaps stay in docs/backlog.md (screen-reader testing, real-phone check of mobile layouts).

## Review: 02-sdl-flow (2026-12-07)

Checked item by item. A tick needs evidence from a run in this review or one cited with its log.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done | Fresh Python 3.12.10 venv, `requirements-lock.txt` install, `pip install -e . --no-deps`: 360 tests passed, ruff clean. Not re-run from clean: full demo-scale generation and the nine-scenario run (the shared `data/` folder holds the demo data used by Power BI). |
| 2 | Core business rules | Done | Quality report: 90 checks, 0 errors, 0 warnings (keys, chronology, every machine-minute is setup, run or one downtime category). |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit/test_flow_kpis.py` fixtures; DAX parity on the plant, each line, each station, flow measures and loss minutes, largest difference 5e-7 (VALIDATION_LOG). |
| 4 | Analytical module | Done | Rule-based bottleneck analysis scored against the generator's structure (`reports/evaluation/bottleneck_demo.md`); ground truth never reaches the tables or a rule (`test_ground_truth_never_reaches_the_tables`, `assert_no_label_leakage`). No ML model, so no chronological split applies. Weakness stated: the reference comes from the same generator. |
| 5 | Reproducibility | Done | `test_same_seed_gives_identical_content_and_other_seed_differs`, `test_same_seed_same_log_and_different_seed_differs`, `test_same_seed_reproduces_and_replications_differ`, plus pinned regression values. |
| 6 | Power BI opened and inspected | Done | Power BI Desktop 2.160.1151.0 (version read from the running process on 2026-12-07; the log did not record it earlier). All eight pages seen, slicer sync, phone preview of every page; owner reviewed the pages. Not inspected: a real phone, screen reader. The published copy may lag the last layout changes. |
| 7 | Visuals from the real implementation | Done | Eight screenshots are real Desktop captures of the generated project with demo data. |
| 8 | Synthetic labelling | Done | README, executive summary, A3 report, case study, post draft (tested: each says "synthetic"), report footer on every page. |
| 9 | README and traceability | Done | README headline numbers come from `reports/executive/executive_summary.md`, generated by `build_executive_summary.py`; `tests/integration/test_flow_publication.py` fails if the A3, case study or post quote a number not in it, or if the summary differs from a fresh render. |
| 10 | Limitations and debt | Done | README, A3 section 8, `docs/model_card.md`, `docs/backlog.md`, QUALITY_REPORT. |
| 11 | No fabricated results | Done | Every figure traces to a run; scenario results are labelled simulations; the A3 plan (owners, dates, targets) is labelled illustrative. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | Updated for M6 (0.24.0, ADR-021). |
| 13 | CI green | Done | Push of commit dd5d8d5 to main: lint, format, unit, integration and regression green on Python 3.11 (2m5s) and 3.12 (1m48s) (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/47740910588). |

**Result: checklist passed 2026-12-07 (13 of 13).** Known gaps stay in docs/backlog.md (real-phone check of the mobile layouts, screen-reader testing; the report was republished by the owner on 2026-12-07).

## Review: 03-sdl-control (2026-12-07)

Checked item by item. A tick needs evidence from a run in this review or one cited with its log.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done | Fresh Python 3.12.10 venv, `requirements-lock.txt` install, `pip install -e . --no-deps`: 485 tests passed (7m13s), ruff check and format clean. Not re-run from clean: full demo-scale generation and the scenario run (the shared `data/` folder holds the demo data used by Power BI). |
| 2 | Core business rules | Done | Quality report: 118 checks, 0 errors, 0 warnings (keys, chronology, ranges, 15 curated reconciliations); the ledger rebuilds every weekly snapshot (`test_ledger_rebuilds_the_weekly_balances_exactly`); lines aggregate into orders (`test_lines_aggregate_into_orders_and_quantities_balance`). |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit/test_control_kpis.py` and `test_control_analytics_units.py` fixtures, independent rebuild from raw; DAX parity on 21 KPIs for the network, months, DCs, categories and 20 suppliers, largest difference 5e-7 (VALIDATION_LOG). |
| 4 | Analytical module | Done | Every module against a baseline (`reports/evaluation/evaluation_demo.md`); `assert_no_label_leakage` on the late-risk features; chronological splits with no-future tests (`test_forecasts_at_an_origin_ignore_every_later_week`, `test_stockout_risk_at_an_origin_uses_nothing_after_it`, `test_calibration_never_sees_test_outcomes`). Losses reported: the late-risk model ties with supplier history. |
| 5 | Reproducibility | Done | `test_same_seed_gives_identical_content_and_other_seed_differs`, pinned dev and demo aggregates (`tests/regression/test_control_pinned.py`, `test_demo_aggregates_are_pinned`). |
| 6 | Power BI opened and inspected | Done | Power BI Desktop 2.160.1233.0 (read from the running process; earlier runs that day not version-checked). All eight pages and the phone preview of every page inspected by Claude through computer use; published copy opened (Home and Global Control Tower match Python). Not inspected: a real phone, screen reader; the owner has not reviewed the pages (CTRL-20). |
| 7 | Visuals from the real implementation | Done | Eight screenshots are real Desktop captures of the generated project with demo data. |
| 8 | Synthetic labelling | Done | README, executive summary, A3 report, case study, post draft (tested: each says "synthetic"), footer on every report page. |
| 9 | README and traceability | Done | README headline numbers come from `reports/executive/executive_summary.md`, generated by `build_executive_summary.py`; `tests/integration/test_control_publication.py` fails if the README, A3, case study or post quote a number not in it, or if the summary differs from a fresh render. |
| 10 | Limitations and debt | Done | README, A3 section 8, `docs/model_card.md`, `docs/backlog.md` (CTRL-20 to CTRL-23), QUALITY_REPORT. |
| 11 | No fabricated results | Done | Every figure traces to a run; estimates and simulations labelled; the A3 plan is labelled illustrative and its untested action says so. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | Updated for M6 (0.30.0, ADR-027). |
| 13 | CI green | Done | Push of commit 175aa3a to main created no workflow run (GitHub status operational; cause unknown); an empty commit 55d8d33 with the same content re-triggered it: lint, format, unit, integration and regression green on Python 3.11 (3m41s) and 3.12 (2m17s) (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/47928209479). |

**Result: checklist passed 2026-12-07 (13 of 13).** Known gaps stay in docs/backlog.md (CTRL-20 owner review, CTRL-21 real phone, CTRL-22 cyclic-reference cause, CTRL-23 screen reader).

## Review: 04-sdl-performance (2026-12-08)

Checked item by item. A tick needs evidence from a run in this review or one cited with its log.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done | Fresh Python 3.12.10 venv, `requirements-lock.txt` install, `pip install -e . --no-deps`: 631 tests passed (3m46s), ruff check and format clean. Not re-run from clean: full demo-scale generation (the shared `data/` folder holds the demo data used by Power BI). |
| 2 | Core business rules | Done | Quality report: 154 checks, 0 errors, 0 warnings (keys, chronology, ranges); the ledger reconciles to invoices, cost documents and plans in integer cents; curated checks reconcile the curated tables with the ledger and the PVM residual (`tests/integration/test_perf_curated.py`). |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit/test_perf_kpis.py` (worked examples of kpi_definitions.md), independent pandas rebuild from raw; DAX parity on 27 KPIs by year, month, unit and segment and 6 forecast measures by horizon, largest difference 5e-7 (VALIDATION_LOG). |
| 4 | Analytical module | Done | Every model against a baseline (`reports/evaluation/evaluation_demo.md`); `assert_no_label_leakage` on the forecast features; no-future tests (the forecast at an origin ignores later actuals; the elasticity ignores the test year). Losses reported: the driver forecast loses to the budget at unit level three months ahead; one elasticity misses the truth. |
| 5 | Reproducibility | Done | Same seed gives identical tables and content hash, other seed differs; dev and demo aggregates pinned (PERF-10). |
| 6 | Power BI opened and inspected | Done | Power BI Desktop 2.160.1233.0 (read from the running process). All eight pages and the phone view of every page inspected by Claude through computer use; six layout defects fixed and checked again. Not inspected: a real phone, screen reader; the owner has not reviewed the pages (PERF-20, PERF-21). Not published (PERF-22). |
| 7 | Visuals from the real implementation | Done | Eight screenshots are real Desktop captures of the generated project with demo data. |
| 8 | Synthetic labelling | Done | README, executive summary, A3 report, case study, post draft (tested: each says "synthetic"), footer on every report page. |
| 9 | README and traceability | Done | README headline numbers come from `reports/executive/executive_summary.md`, generated by `build_executive_summary.py`; `tests/integration/test_perf_publication.py` fails if the README, A3, case study or post quote a number not in it, or if the summary differs from a fresh render. |
| 10 | Limitations and debt | Done | README, A3 section 8, `docs/model_card.md`, `docs/backlog.md` (PERF-16, PERF-20 to PERF-22), QUALITY_REPORT. |
| 11 | No fabricated results | Done | Every figure traces to a run; estimates and simulations labelled; the A3 plan is labelled illustrative and its untested action says so. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | Updated for M5 and M6 (0.35.0, 0.36.0, ADR-032). |
| 13 | CI green | Done | Run 47989404399 on 00687dd failed on Python 3.11 (`test_demo_aggregates_are_pinned` pinned money sums to the cent; numpy differs on 3.11); fixed in 3ab94a1. Run 47991360477 on 3ab94a1: test (3.11) and test (3.12) passed. |

**Result: 13 of 13 on 2026-12-08.** Open after release (backlog): owner review (PERF-20), real phone and screen reader (PERF-21), publish (PERF-22).

## Review: 05-sdl-integrity (2026-12-08)

Checked item by item. A tick needs evidence from a run in this review or one cited with its log.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done | Fresh Python 3.12.10 venv, `requirements-lock.txt` install, `pip install -e . --no-deps`: 766 passed, 1 failed (6m). Fresh Python 3.11.9 venv with `requirements.txt` (what CI installs): the same 766 passed and 1 failed. The failure was `test_project_spec_has_required_sections_and_status[05-sdl-integrity]`: the PROJECT_SPEC status had dropped the Phase 1 "Not started" line. Fixed, and the structure and publication tests were rerun in both clean venvs (59 passed each). Ruff check and format were clean (307 files). Not re-run from clean: the full demo-scale generation, because the shared `data/` folder holds the demo data used by Power BI. |
| 2 | Core business rules | Done | Quality report: 109 checks, 0 errors, 0 warnings (keys, chronology, ranges, process rules: approval by required level, receipt before invoice, payment after due date minus 3 days). All 12 rules match an independent pandas rebuild (`test_every_rule_matches_an_independent_rebuild`). |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit/test_intg_kpis.py` (worked examples of kpi_definitions.md). DAX parity on 21 KPIs by year, month, window, category and method x split: counts and money are exact, ratios are within 5e-7 (VALIDATION_LOG). |
| 4 | Analytical module | Done | Rules against an Isolation Forest, random and largest-amount baselines, on a chronological split (train 2024, validation 2025-H1, test 2025-H2) with an equal alert budget. `assert_no_label_leakage` runs in `fit_iforest` and is tested with a planted label. There are no-future feature tests. Losses are reported: the model alone loses to the rules, and overbilling is weak for every method. |
| 5 | Reproducibility | Done | The same seed gives identical content and another seed differs (`test_same_seed_gives_identical_content_and_other_seed_differs`). Dev aggregates are pinned (counts exact, money rel 1e-6). |
| 6 | Power BI opened and inspected | Done | Power BI Desktop 2.160.1233.0 (installed Store package). Claude inspected all eight pages and the phone view of four pages through computer use. The defects found were fixed in the generators and checked again. Not inspected: a real phone or a screen reader. The owner has not reviewed the pages (INTG-19, INTG-20). Published by the owner (Publish to web, 2026-12-08, INTG-21). |
| 7 | Visuals from the real implementation | Done | Eight screenshots are real Desktop captures of the generated project with demo data. |
| 8 | Synthetic labelling | Done | README, executive summary, A3 report, case study and post draft each say "synthetic" (tested), and the footer is on every report page. No document calls an alert fraud (tested). |
| 9 | README and traceability | Done | The README headline numbers come from `reports/executive/executive_summary.md`, generated by `build_executive_summary.py`. `tests/integration/test_intg_publication.py` fails if the README, A3, case study or post quote a percentage or CU amount that is not in the summary, or if the summary differs from a fresh render. |
| 10 | Limitations and debt | Done | README, A3 section 8, `docs/model_card.md`, `docs/backlog.md` (INTG-19 to INTG-21), QUALITY_REPORT. |
| 11 | No fabricated results | Done | Every figure traces to a run. Estimates and simulations are labelled, and so is the illustrative A3 plan. The summary asserts the facts its sentences state. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | Updated for M1 to M6 (0.38.0 to 0.40.0, ADR-033 to ADR-036). |
| 13 | CI green | Done | Push of a4c1c5a to main (owner request): run 48130062996, test (3.11) passed in 3m54s and test (3.12) in 5m45s (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/48130062996). |

**Result: 13 of 13 on 2026-12-08.** Open after release (backlog): owner review (INTG-19), real phone and screen reader (INTG-20). Published 2026-12-08 (INTG-21).

## Review: 06-sdl-quality (2026-12-08)

Checked item by item. A tick needs evidence from a run in this review or one cited with its log.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done | Fresh Python 3.12.10 venv, `requirements-lock.txt` install, `pip install -e . --no-deps`: 914 passed (16m43s). Fresh Python 3.11.9 venv with `requirements.txt` (what CI installs): 914 passed (12m44s). Ruff check and format clean (351 files). Not re-run from clean: the full demo-scale generation, because the shared `data/` folder holds the demo data used by Power BI. |
| 2 | Core business rules | Done | Quality report: 110 checks, 0 errors, 0 warnings (keys including defect -> inspection -> batch -> machine, chronology, ranges, units). Batch quality, Phase I limits and signals and the attribute chart match independent pandas rebuilds (`tests/integration/test_qual_curated.py`). |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit/test_qual_kpis.py` (worked examples of kpi_definitions.md). DAX parity on 25 KPIs by year, month, capability window, machine and stream: counts and money exact, ratios and stream Cpk within 5e-7 (VALIDATION_LOG). |
| 4 | Analytical module | Done | Rules scored against 3-sigma-only and out-of-spec baselines; capability gates scored against the true in-control Cpk; association fitted on 2024 and checked on 2025 (changing 2025 leaves the coefficients unchanged, tested); scenario inputs and batch features carry no ground-truth column (tested). Weak results reported: attribute models miss 4 of 7 effects, AUC 0.54 to 0.61. |
| 5 | Reproducibility | Done | Same seed gives identical content (`tests/integration/test_qual_generator.py`); dev aggregates pinned (counts exact, money rel 1e-6); scenarios reproducible and paired (tested). |
| 6 | Power BI opened and inspected | Done | Power BI Desktop 2.160.1233.0 (Store package). Claude refreshed the model, ran the parity queries and inspected all eight pages on the desktop and phone layouts through computer use; defects found were fixed in the generators and checked again. Not inspected: a Stream slicer change, a real phone, a screen reader; the owner has not reviewed the pages (QUAL-19 to QUAL-21). Not published (QUAL-22). |
| 7 | Visuals from the real implementation | Done | Eight screenshots are real Desktop captures of the generated project with demo data. |
| 8 | Synthetic labelling | Done | README, executive summary, A3 report, case study and post draft each say "synthetic" (tested), and the footer is on every report page. No document presents a signal as a defect (tested). |
| 9 | README and traceability | Done | The README headline numbers come from `reports/executive/executive_summary.md`, generated by `build_executive_summary.py`. `tests/integration/test_qual_publication.py` fails if the README, A3, case study or post quote a percentage or amount that is not in the summary, or if the summary differs from a fresh render. |
| 10 | Limitations and debt | Done | README, A3 section 8, `docs/model_card.md`, `docs/backlog.md` (QUAL-19 to QUAL-22), QUALITY_REPORT, ADR-039 (the one exception to the zero-baseline rule). |
| 11 | No fabricated results | Done | Every figure traces to a run. Estimates and simulations are labelled, and so is the illustrative A3 plan. The summary asserts the facts its sentences state. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | Updated for M1 to M6 (0.41.0 to 0.43.0, ADR-037 to ADR-040). |
| 13 | CI green | Done | Push of 0c197ff to main (owner request): run 48205757219, test (3.11) passed in 4m3s and test (3.12) in 4m25s (https://github.com/stephanyalves-eng/synthetic-decision-lab/actions/runs/48205757219). |

**Result: 13 of 13 on 2026-12-08.** Open after release (backlog): owner review (QUAL-19), real phone and screen reader (QUAL-20), Stream slicer check in Desktop (QUAL-21). Published 2026-12-08 (QUAL-22).

## Review: 07-sdl-inventory (2026-12-12)

Checked item by item. A tick needs evidence from a run in this review.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done (Python 3.12) | Working venv 2026-12-13: unit 327 passed; integration and regression 687 passed after the PBIP was regenerated. Ruff clean. 2026-12-14: fresh clone of commit 073f2d7 with `core.autocrlf=true`, new Python 3.12 venv from `requirements-lock.txt`, `pip install -e . --no-deps`: 1192 passed, 22 skipped (MP4 and MP3 release assets, imageio_ffmpeg, generated data not in git), 0 failed; ruff check and format clean on the earlier clone. An earlier fresh clone (a72a7e1, `autocrlf=false`) gave 1192 passed, 14 skipped. Python 3.11 only in CI, not in a fresh local venv. |
| 2 | Core business rules | Done | 87 contract checks, 0 errors (demo); curated layer matches an independent pandas rebuild (`test_inv_curated.py`); stock never negative (daily simulator invariant, generator contracts). |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit/test_inv_kpis.py` (27 KPIs). DAX parity in Desktop on year, month, window, warehouse, category and segment: counts exact, ratios within about 1e-6 (VALIDATION_LOG). |
| 4 | Analytical module | Done | Forecast against naive baselines on a chronological holdout; supplier degradation and obsolescence flags scored against planted events; safety stock calibrated against simulated fill rate; no ground-truth column in features (tested). Weak results reported (intermittent WAPE 87%, flags' precision 41% to 55%). |
| 5 | Reproducibility | Done | Same seed gives identical content; dev aggregates pinned (`test_inv_pinned.py`); scenarios paired and deterministic (tested). |
| 6 | Power BI opened and inspected | Partly | Desktop opened the generated PBIP, refreshed and ran parity. On 2026-12-13 the seven pages were viewed on the desktop layout through the published link (not in Desktop), defects found were fixed and the report republished (INVT-24); Year and ABC slicers checked, the others not. 2026-12-14: Claude inspected all seven pages in Desktop on the desktop and phone layouts (VALIDATION_LOG); four minor layout issues left open. The owner also reported viewing all pages on her phone with no errors (her report in chat; device and screenshots not recorded). Not done: slicers and tooltips by hand in Desktop, a screen reader (INVT-19). |
| 7 | Visuals from the real implementation | Done | Page screenshots of the published report are in `powerbi/screenshots/` and the README (2026-12-13). |
| 8 | Synthetic labelling | Done | Summary, A3, case study, post draft and README say "synthetic"; footer on every page (tested). |
| 9 | README and traceability | Done | Headline numbers come from the generated executive summary; `test_inv_publication.py` checks the quoted figures and the fresh render. The README shows the page screenshots. |
| 10 | Limitations and debt | Done | README, model card, backlog INVT-19 to INVT-23, QUALITY_REPORT, ADR-041 to ADR-044. |
| 11 | No fabricated results | Done | Every figure traces to a run; unverified items are named as such. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | 0.44.0; ADR-041 to ADR-044. |
| 13 | CI green | Done | Push of c94f28c failed CI (the fresh-render test needs generated data that is not in git); fixed by skipping it when the data is absent. Run 49059884429: test (3.11) and test (3.12) passed. |

**Result: 11 of 13 on 2026-12-13; not released** (2026-12-14: item 1 is now evidenced; the count was not recomputed). Open: slicers, tooltips and a screen reader (INVT-19), owner review of the M6 documents is done (INVT-25: A3, case study, executive summary and post draft approved by the owner in chat on 2026-12-14). Done 2026-12-14: Desktop and phone inspection, clean-environment run (INVT-21), owner review of the report pages (INVT-20, her report in chat). The owner published the report (Publish to web); the link is in the README, case study and post draft.

## Review: 08-sdl-liquidity (2026-12-13)

Checked item by item. A tick needs evidence from a run in this review.

| # | Item | Status | Evidence / gap |
|---|---|---|---|
| 1 | Clean environment | Done (Python 3.12) | Working venv 2026-12-13, counts in QUALITY_REPORT; ruff clean; CI on Python 3.11 and 3.12 (item 13). 2026-12-14: fresh clone of commit 073f2d7 with `core.autocrlf=true`, new Python 3.12 venv from `requirements-lock.txt`, `pip install -e . --no-deps`: 1192 passed, 22 skipped (MP4 and MP3 release assets, imageio_ffmpeg, generated data not in git), 0 failed; ruff check and format clean on the earlier clone. An earlier fresh clone (a72a7e1, `autocrlf=false`) gave 1192 passed, 14 skipped. Python 3.11 only in CI, not in a fresh local venv. The nine CRLF failures seen on 2026-12-13 did not recur after `.gitattributes` (LIQD-20). |
| 2 | Core business rules | Done | 116 contract checks, 0 errors (demo); bank balances reconcile with the ledger; receipts trace to invoices and fall on business days (`test_liq_generator.py`, `test_liq_curated.py`). |
| 3 | KPIs vs hand-computed fixtures | Done | `tests/unit/test_liq_kpis.py` (25 KPIs). DAX parity in Desktop on year, month, window, segment, region and category: largest difference 5.7e-07 (VALIDATION_LOG). |
| 4 | Analytical module | Done | Forecast against two baselines on 40 backtest origins using only information up to each origin; Monte Carlo agrees with the analytic expectation (noise-free test); no ground-truth column in features (tested). Weak spots reported (forecast bias at long horizons, capex). |
| 5 | Reproducibility | Done | Same seed identical, another seed differs; dev aggregates pinned (`test_liq_pinned.py`); scenarios paired and deterministic. |
| 6 | Power BI opened and inspected | Done, with gaps | Desktop (PBIP generated locally): refreshed, parity run, all seven pages inspected on the desktop layout; five defects fixed and re-inspected. Phone: on 2026-12-14 the owner reported viewing all pages on her phone with no errors (her report in chat; device and screenshots not recorded). 2026-12-14: Claude inspected all seven pages in Desktop on the desktop and phone layouts, values equal to the executive summary (VALIDATION_LOG); minor label and spacing issues left open. Not verified: slicer dropdowns and tooltips by hand, a screen reader, a real phone (LIQD-19). |
| 7 | Visuals from the real implementation | Done | Screenshots in `powerbi/screenshots/` taken from Desktop on the demo data. |
| 8 | Synthetic labelling | Done | Summary, A3, case study, post draft and README say "synthetic"; footer on every page (tested). |
| 9 | README and traceability | Done | Headline numbers come from the generated executive summary; `test_liq_publication.py` checks quoted figures and the fresh render. |
| 10 | Limitations and debt | Done | README, model card, backlog LIQD-19 to LIQD-24, QUALITY_REPORT, ADR-045 and ADR-046. |
| 11 | No fabricated results | Done | Every figure traces to a run; unverified items are named as such. |
| 12 | CHANGELOG, DECISIONS, QUALITY_REPORT | Done | 0.45.0; ADR-045 and ADR-046. |
| 13 | CI green | Done | Pushed 2026-12-13. Run 49087131025 (2315c1c) and run 49087972969 (283852b): test (3.11) and test (3.12) passed. The run for 5ddf228 (docs only) had not finished when this was written. |

**Result: 12 of 13 on 2026-12-13; not released** (2026-12-14: item 1 is now evidenced; the count was not recomputed). Open: slicers, tooltips and a screen reader (LIQD-19), owner review of the M6 documents is done (LIQD-25: A3, case study, executive summary and post draft approved by the owner in chat on 2026-12-14). Done 2026-12-14: Desktop and phone inspection, clean-environment run (LIQD-20), owner review of the report pages (her report in chat). The owner published the report (Publish to web); the link is in the README, case study and post draft.
