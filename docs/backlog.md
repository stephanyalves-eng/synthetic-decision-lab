# Implementation Backlog

Status legend: `[ ]` not started, `[x]` done and verified. Nothing below is complete until its tests pass.
Priority order follows the blueprint: SDL Risk first, then Flow, Control, Performance, then the P2 projects.

## SDL Risk (01-sdl-risk, P1, phase 2)

- [x] **RISK-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md; done 2026-11-22 as design, contract-to-dictionary consistency tested; the tables themselves are not generated yet)_
- [x] **RISK-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(config.yaml `entities_demo`; stress mode not run yet)_
- [x] **RISK-03** Dimension and entity generators on SeedFactory streams _(src/generation/generator.py; 11 raw tables, demo counts match the blueprint; curated risk_assessment/risk_reason not built yet)_
- [x] **RISK-04** Causal business rules applied before noise _(latent propensity drives delivery, rejects, audits, findings, DD, remediation; tested by correlation)_
- [~] **RISK-05** Anomaly classes and separate ground-truth labels _(done: point, collective bursts, gradual deterioration, separate gt_ tables; NOT done: contextual anomalies, exceptional events, optional data-quality-error variant)_
- [x] **RISK-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(src/generation/contracts.py; 59 checks pass on dev and demo generated data; risk_assessment contracts still untested on real data)_
- [~] **RISK-07** Raw -> staging -> curated SQL (DuckDB) with tests _(curated risk_assessment and risk_reason done in Python 2026-11-22 with as-of truncation tests; DuckDB/SQL staging layer and SQL parity not done)_
- [x] **RISK-08** KPI registry with definitions, grain and verification tests _(done 2026-11-22: 10 KPIs in src/analytics/kpis.py, hand-computed fixture, consistency with score reason codes, catalog test; DAX parity not done)_
- [x] **RISK-09** Analytical modules with baselines and documented limitations _(done 2026-11-22: docs/model_card.md written for the rule-based score; no ML model; weight sensitivity run on 31 Dec 2025)_ _(in: src/analytics, docs/model_card.md)_
- [x] **RISK-10** Reproducibility test: same config and seed => identical content _(tests/integration/test_risk_generator.py; plus dev-scale regression pins)_
- [x] **RISK-11** Star-schema model spec, DAX measures, Power Query, theme _(done 2026-11-22: statically tested, then run in Desktop 2.159; all 10 KPIs match the Python reference; theme registered; Segoe variant not imported)_
- [~] **RISK-12** Wireframes and visual spec; build PBIP only if Power BI Desktop tooling is verified _(done 2026-11-22: PBIP generated with all 6 pages, opened, refreshed and inspected in Desktop 2.159; mobile layouts and separate wireframe images not done)_
- [~] **RISK-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(drafted 2026-11-22: README, reports/executive/executive_summary.md, assets/publication/case_study.md and linkedin_post_draft.md; owner review and final screenshots pending)_ _(in: reports/executive, assets/publication)_ _(2026-12-14: the owner approved the case studies of projects 1 to 6 in chat, her words: "estudo e caso (1 a 6) aprovado"; the other M6 documents and the report pages are not covered by this note.)_
- [~] **RISK-14** Definition of Done review against RELEASE_CHECKLIST.md _(reviewed 2026-11-22: 11 of 13 items done, not released; open: RISK-09 and first CI run; screenshots retaken/model card, screenshots, first CI run)_ _(in: RELEASE_CHECKLIST.md)_
- [~] **RISK-15** Define risk dimensions, weights and score explanation (reason codes) in docs/assumptions.md _(model v1.0 approved 2026-11-22; first calibration look on demo data in assumptions.md; weight sensitivity analysis and prevalence targets still to do)_
- [ ] **RISK-16** Generate findings so that severity and recency causally drive the risk score
- [x] **RISK-17** Reconcile supplier-level exposure to portfolio totals (monetary check) _(found already done on review 2026-11-22: supplier-month spend equals purchase orders in contracts.py; exposure sum equals portfolio and spend equals the 12-month window in test_risk_kpis.py; demo totals 567,797,234.48 in both tables)_
- [x] **RISK-18** Add finding -> corrective action FK contract and overdue-date chronology checks _(found already done on review 2026-11-22: foreign key, opened <= due and opened <= closed, finding_has_action and finding_matches_audit in contracts.py; tests in test_risk_contracts.py)_
- [ ] **RISK-19** Optional: Isolation Forest vs rules baseline with chronological split and leakage guard
- [x] **RISK-20** Generate a burn-in period before 2024-01 so findings, audits and open backlogs do not start from zero _(done 2026-11-22: 12 months for audits, findings, actions; also cut never-closing findings from ~15% to ~4%; mean score drift +8.0 to +2.5, residual mostly genuine deterioration; operations history still ramps in 2024)_
- [x] **RISK-21** Retune generator calibration against targets _(done 2026-11-22 against assistant-PROPOSED targets in calibration_targets.yaml, 18 of 18 enforced in range on 6 seeds; owner review of the ranges still pending)_
- [x] **RISK-23** Band cut-offs _(done 2026-11-22: owner issued model v1.1 with 20/40/60; ADR-011; v1.0 archived; band shares 49.0 / 40.5 / 9.2 / 1.2%)_
- [x] **RISK-22** Evaluate band hysteresis or minimum time in band _(done 2026-11-22: model v1.2, 2-point margin; month-to-month band changes 12.5% to 8.5%; ADR-016; rules compared on the demo data, a minimum-time-in-band rule inflated High or Critical to 14 to 20%)_
- [ ] **RISK-24** Revisit the override floor (50, now mid-High under v1.1) when the next model version is considered
- [ ] **RISK-25** Open critical findings still climb on demo data (25 in Jan 2024, 45 in Dec 2024, 59 in Dec 2025) because about 4% of findings never close; consider a risk-accepted or waived closure so the backlog reaches a steady state
- [x] **RISK-27** Validate the spec in Power BI Desktop _(done 2026-11-22 after the owner accepted the license; see powerbi/validation/VALIDATION_LOG.md)_
- [x] **RISK-29** Build the six report pages from powerbi/report/pages.yaml in the PBIP, then render and inspect them in Desktop _(done 2026-11-22; 14 checklist items ticked with evidence; 11 left open, listed in DESIGN_QA_CHECKLIST.md)_
- [~] **RISK-33** Round the OTD value in reason-code detail text _(done 2026-11-22: one decimal in risk_scoring.py; demo data regenerated; seen on screen as "OTD 93.9%")_
- [x] **RISK-28** Mobile layouts for the report pages _(done 2026-12-06: generated phone layouts for all seven pages, inspected in Desktop's phone view on five pages; opened in the Power BI mobile app by the owner on 2026-12-06 with no problems and the Home title confirmed; other pages in the app not reported)_
- [ ] **RISK-30** Slicers and cross-filtering were operated and verified against Python (validation log run 3; three defects fixed). Tooltips added on 9 charts and hovered in Desktop (run 4). Tab order fixed and checked (run 5). Performance Analyzer run on 4 pages (all visuals under 1 s, run 6). Still open: slicer dropdown by keyboard alone and keyboard in the service, timings with slicers set / on stress data / for Supplier Detail, operating the Category/Severity/Assessment-rating slicers, the remaining checklist boxes
- [ ] **RISK-32** Redesign follow-ups: KPI-card and tab icons, screen-reader reading and other browsers (run 11 covered Chrome in the service), decide whether the nine header stops before the first slicer need a skip link or a shorter header order, alt text for the title and wordmark, time Supplier Detail for a supplier with many findings (run 9 timed one), check contrast of the band colors, Supplier Detail's Home button
- [ ] **RISK-31** (screenshots of the redesigned pages are committed in `powerbi/screenshots/`; these are edit-mode captures) Export screenshots from the final report for the README and case study (none are committed; publication must use real ones), and decide whether to ship the Segoe UI theme variant after importing it once
- [x] **RISK-26** DAX parity: every KPI measure in Power BI must reproduce `reports/quality/kpi_monthly_<env>.csv` _(done 2026-11-22 on the demo dataset: 10 KPIs x 24 months, largest difference 6e-7; re-run after any measure or data change with validation/build_parity_query.py)_

## SDL Flow (02-sdl-flow, P1, phase 3)

- [x] **FLOW-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md; design only, to be updated to match the generated tables after M2)_
- [x] **FLOW-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(in: config.yaml; plant topology fixed in all modes, only products and orders scale; tests/unit/test_flow_config.py)_
- [x] **FLOW-03** Dimension and entity generators on SeedFactory streams _(in: src/generation)_ _(done 2026-12-06: src/generation/generator.py on SeedFactory streams; demo 6,000 orders, 26,915 production events)_
- [x] **FLOW-04** Causal business rules applied before noise _(in: src/generation)_ _(done 2026-12-06: wear -> cycle time, failures, scrap applied inside the engine before noise; see docs/assumptions.md)_
- [x] **FLOW-05** Anomaly classes and separate ground-truth labels _(in: src/generation, data/ground_truth)_ _(done 2026-12-06: 4 failure bursts, 3 scrap drifts, 2 degraded shifts in data/ground_truth; visible-in-data test)_
- [x] **FLOW-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(in: tests, data-quality)_ _(done 2026-12-06: 79 contract and reconciliation checks, negative test proves they can fail)_
- [x] **FLOW-07** Raw -> staging -> curated SQL (DuckDB) with tests _(in: sql, src/transformations)_ _(done 2026-12-06: DuckDB SQL in sql/, curated machine_period, order_flow, line_day reconcile with raw (11 checks))_
- [x] **FLOW-08** KPI registry with definitions, grain and verification tests _(in: docs/kpi_catalog.md, src/analytics)_ _(done 2026-12-06: 17 KPIs with hand-computed fixture tests and generated catalog)_
- [x] **FLOW-09** Analytical modules with baselines and documented limitations _(in: src/analytics, docs/model_card.md)_ _(done 2026-12-06: loss waterfall/Pareto and bottleneck rules vs utilization baseline vs ground truth; model_card.md)_
- [x] **FLOW-10** Reproducibility test: same config and seed => identical content _(in: tests)_ _(done 2026-12-06: same seed identical frames, other seed differs; demo aggregates pinned in tests/regression/test_flow_pinned.py)_
- [x] **FLOW-11** Star-schema model spec, DAX measures, Power Query, theme (DAX parity verified in Desktop 2026-12-07, largest difference 5e-7) _(in: powerbi/)_
- [x] **FLOW-12** Visual spec (`report/pages.yaml`) and generated PBIP (built, opened and inspected in Desktop: FLOW-20) _(in: powerbi/, assets)_
- [x] **FLOW-20** (done in Desktop: all pages, phone preview, 8 screenshots; follow-up: test on a real phone, republish) Inspect every page and phone layout in Power BI Desktop, record in VALIDATION_LOG.md and DESIGN_QA_CHECKLIST.md, add real screenshots (parity already passed)
- [x] **FLOW-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(in: reports/executive, assets/publication)_
- [x] **FLOW-14** Definition of Done review against RELEASE_CHECKLIST.md _(in: RELEASE_CHECKLIST.md)_
- [x] **FLOW-15** Write the OEE/MTBF/MTTR definition sheet before any code _(projects/02-sdl-flow/docs/kpi_definitions.md, 2026-12-06)_
- [x] **FLOW-16** Routing-valid flow generator with station-to-station quantity reconciliation _(done 2026-12-06: routing-valid flow with station-to-station reconciliation, checked on every order)_
- [x] **FLOW-17** Wear -> cycle time/failure causal model _(done 2026-12-06: machine-level wear model with PM reset; unit-tested in test_flow_plant.py)_
- [x] **FLOW-18** SimPy model with replications, CI reporting and scenarios A-F _(done 2026-12-06: 9 scenarios, 10 replications, paired 95% CI, A within 0.3% of facts on OEE; src/simulation/)_
- [x] **FLOW-19** A3 improvement report from implemented pipeline outputs

## SDL Control (03-sdl-control, P1, phase 4)

- [x] **CTRL-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md, assets/diagrams)_ _(done 2026-12-07, M1)_
- [x] **CTRL-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(in: config.yaml)_ _(done 2026-12-07, M1)_
- [x] **CTRL-03** Dimension and entity generators on SeedFactory streams _(in: src/generation)_ _(done 2026-12-07, M2: src/generation/generator.py on SeedFactory streams; demo 205,891 POs, 400,312 sales lines)_
- [x] **CTRL-04** Causal business rules applied before noise _(in: src/generation)_ _(done 2026-12-07, M2: delay -> receipt date -> availability -> backorder chain applied in the daily simulation before noise; see docs/assumptions.md)_
- [x] **CTRL-05** Anomaly classes and separate ground-truth labels _(in: src/generation, data/ground_truth)_ _(done 2026-12-07, M2: 3 supplier outages, 2 lane congestions, 3 demand spikes plus 4 hidden supplier profiles in data/ground_truth; visible-in-data tests)_
- [x] **CTRL-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(in: tests, data-quality)_ _(done 2026-12-07, M2: 103 contract and reconciliation checks, negative test proves they can fail)_
- [x] **CTRL-07** Raw -> staging -> curated SQL (DuckDB) with tests _(in: sql, src/transformations)_ _(done 2026-12-07, M3: DuckDB SQL in sql/, 4 curated tables reconcile with raw (15 checks))_
- [x] **CTRL-08** KPI registry with definitions, grain and verification tests _(in: docs/kpi_catalog.md, src/analytics)_ _(done 2026-12-07, M3: 18 KPIs with hand-computed fixture tests, independent rebuild from raw, generated catalog; Stockout Risk and Forecast Accuracy come with M4)_
- [x] **CTRL-09** Analytical modules with baselines and documented limitations _(in: src/analytics, docs/model_card.md)_ _(done 2026-12-07, M4: segmentation, late risk, exceptions, forecast, stockout risk; model card with results and limitations)_
- [x] **CTRL-10** Reproducibility test: same config and seed => identical content _(in: tests)_ _(done 2026-12-07, M2: same seed identical tables, other seed differs; dev and demo aggregates pinned)_
- [x] **CTRL-11** Star-schema model spec, DAX measures, Power Query, theme (needs brand tokens) _(in: powerbi/)_ _(done 2026-12-07, M5: 60 measures, 21 KPIs; DAX parity with Python to 5e-7 in Power BI Desktop)_
- [x] **CTRL-12** Wireframes and visual spec; build PBIP only if Power BI Desktop tooling is verified _(in: powerbi/, assets)_ _(done 2026-12-07, M5: generated PBIP, seven pages plus Home inspected in Desktop, phone preview reviewed, eight captures)_
- [x] **CTRL-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(in: reports/executive, assets/publication)_ _(done 2026-12-07, M6: generated executive summary, A3 report, case study and post drafts, README; publication test)_
- [x] **CTRL-14** Definition of Done review against RELEASE_CHECKLIST.md _(in: RELEASE_CHECKLIST.md)_ _(done 2026-12-07: 13 of 13, CI green on 55d8d33)_
- [x] **CTRL-15** Definition sheet for OTIF/fill rate/backorder (line vs order level) _(done 2026-12-07, M1)_
- [x] **CTRL-16** Inventory movement ledger reconciling to snapshots _(done 2026-12-07, M2: ledger rebuilds every weekly snapshot exactly (on hand, on order, backorder))_
- [x] **CTRL-17** Shipment delay -> availability -> stockout causal chain _(done 2026-12-07, M2: tests/integration/test_control_generator.py: stockout rate in the gap of a late shipment is more than 1.5x outside)_
- [x] **CTRL-18** Forecast baseline vs candidate with chronological split _(done 2026-12-07, M4: exponential smoothing WAPE 0.62 vs naive 0.78 one week ahead; tests alter the future)_
- [x] **CTRL-19** Disruption scenarios tagged data_origin=scenario _(done 2026-12-07, M4: 6 scenarios, 4 replications, paired deltas with 95% intervals)_
- [ ] **CTRL-20** Owner review of the eight report pages and the M6 documents (A3, case study, post draft) _(open 2026-12-07; the report was published by the owner on 2026-12-07)_ _(2026-12-14: the owner approved the case studies of projects 1 to 6 in chat, her words: "estudo e caso (1 a 6) aprovado"; the other M6 documents and the report pages are not covered by this note.)_
- [ ] **CTRL-21** Check the phone layouts on a real phone in the Power BI mobile app; month line charts scroll sideways at phone width in the Desktop preview _(open 2026-12-07)_
- [ ] **CTRL-22** Find the cause of the "cyclic reference" error on the first Desktop refresh (did not recur; XMLA refresh loads cleanly) _(open 2026-12-07)_
- [ ] **CTRL-23** Screen-reader test of the report (alt text and tab order are checked statically only) _(open 2026-12-07)_

## SDL Performance (04-sdl-performance, P1, phase 5)

- [x] **PERF-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md, assets/diagrams)_ _(done 2026-12-07, M1; design, to be updated to the generated tables after M2)_
- [x] **PERF-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(in: config.yaml)_ _(done 2026-12-07, M1: units, segments, cost centers and accounts structural; products and transactions scale; tests/unit/test_perf_config.py)_
- [x] **PERF-03** Dimension and entity generators on SeedFactory streams _(in: src/generation)_ _(done 2026-12-07, M2: src/generation/generator.py on SeedFactory streams; demo 100,069 invoice lines, 50,211 cost documents)_
- [x] **PERF-04** Causal business rules applied before noise _(in: src/generation)_ _(done 2026-12-07, M2: price -> volume through hidden elasticity, cost index -> unit cost -> contribution margin, before the noise draw; tests show the direction)_
- [x] **PERF-05** Anomaly classes and separate ground-truth labels _(in: src/generation, data/ground_truth)_ _(done 2026-12-07, M2: 5 event classes (13 events) plus hidden elasticities and planning bias in data/ground_truth; visible-in-data test)_
- [x] **PERF-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(in: tests, data-quality)_ _(done 2026-12-07, M2: 147 contract and reconciliation checks in integer cents, negative test proves they can fail)_
- [x] **PERF-07** Raw -> staging -> curated SQL (DuckDB) with tests _(in: sql, src/transformations)_ _(2026-12-08: pnl_month and product_segment_month; 7 curated checks in the build; tests/integration/test_perf_curated.py)_
- [x] **PERF-08** KPI registry with definitions, grain and verification tests _(in: docs/kpi_catalog.md, src/analytics)_ _(2026-12-08: 27 KPIs; hand-computed fixtures in tests/unit/test_perf_kpis.py; generated catalog tested against a fresh render)_
- [x] **PERF-09** Analytical modules with baselines and documented limitations _(in: src/analytics, docs/model_card.md)_ _(2026-12-08: elasticity, driver forecast, variance attribution, FY2026 scenarios; model card with limitations)_
- [x] **PERF-10** Reproducibility test: same config and seed => identical content _(in: tests)_ _(done 2026-12-07, M2: same seed identical tables and content hash, other seed differs; dev and demo aggregates pinned)_
- [x] **PERF-11** Star-schema model spec, DAX measures, Power Query, theme (needs brand tokens) _(in: powerbi/)_ _(2026-12-08: 15 tables, 75 measures incl. the 27 registry KPIs, DS 2.0 theme; DAX parity with Python to 5e-7 in Desktop)_
- [x] **PERF-12** Wireframes and visual spec; build PBIP only if Power BI Desktop tooling is verified _(in: powerbi/, assets)_ _(2026-12-08: 8 pages from report/pages.yaml on the standard layout, opened and checked in Desktop; screenshots in powerbi/screenshots; phone layouts not checked in Desktop)_
- [x] **PERF-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(in: reports/executive, assets/publication)_ _(2026-12-08: generated executive summary, A3, case study and post draft; quoted numbers tested in tests/integration/test_perf_publication.py)_
- [ ] **PERF-14** Definition of Done review against RELEASE_CHECKLIST.md _(in: RELEASE_CHECKLIST.md)_
- [x] **PERF-15** Sign convention and chart-of-accounts classification document _(done 2026-12-07, M1: projects/04-sdl-performance/docs/kpi_definitions.md)_
- [ ] **PERF-16** Reusable financial reconciliation utilities (add to data-quality or analytics-core only when needed) _(2026-12-07: cents-based checks live in projects/04-sdl-performance/src/generation/contracts.py; not promoted, no second project needs them yet)_
- [x] **PERF-17** PVM decomposition with exact reconciliation test _(2026-12-08: worked example, 50 random sets with launches and losses, every pvm_component row checked in the build)_
- [x] **PERF-18** Actual/budget/forecast scenario separation in the model _(2026-12-08: separate columns in pnl_month and product_segment_month, model forecast in its own table, scenario tables tagged; in Power BI separate measures, scenario tables only on Scenario Planning)_
- [x] **PERF-19** Driver-based forecast with baseline and evaluation _(2026-12-08: vs seasonal naive and company budget on FY2025; wins at product level, loses to the budget at unit level at 3 months)_
- [ ] **PERF-20** Owner review of the report pages and of the DS 2.0 chart palette mapping (ADR-032) _(2026-12-08: checked by Claude in Desktop only)_
- [ ] **PERF-21** Check the phone layouts on a real phone and the report with a screen reader _(2026-12-08: Desktop mobile view only)_
- [x] **PERF-22** Publish the report (owner, Publish to web) and add the link to the README, case study and post draft _(2026-12-08)_

## SDL Integrity (05-sdl-integrity, P2, phase 6)

- [x] **INTG-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md, assets/diagrams)_ _(done 2026-12-08, M1; data dictionary updated to the implemented tables after M4)_
- [x] **INTG-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(in: config.yaml)_ _(done 2026-12-08, M1: categories, departments, approval levels and employees structural; suppliers and documents scale; tests/unit/test_intg_config.py)_
- [x] **INTG-03** Dimension and entity generators on SeedFactory streams _(in: src/generation)_ _(done 2026-12-08, M2: src/generation/generator.py; demo 252,129 invoices, 80,437 POs, 25,916 payments)_
- [x] **INTG-04** Causal business rules applied before noise _(in: src/generation)_ _(done 2026-12-08, M2: approval by required level, receipt before invoice, posting after invoice date, payment runs after due date minus 3 days)_
- [x] **INTG-05** Anomaly classes and separate ground-truth labels _(in: src/generation, data/ground_truth)_ _(done 2026-12-08, M2: 9 scheme classes, 2,404 schemes in demo; gt_scheme and gt_document_label)_
- [x] **INTG-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(in: tests, data-quality)_ _(done 2026-12-08, M2: 109 checks on demo (0 errors, 0 warnings))_
- [x] **INTG-07** Raw -> staging -> curated SQL (DuckDB) with tests _(in: sql, src/transformations)_ _(done 2026-12-08, M3: sql/10 to sql/40; all 12 rules match an independent pandas rebuild)_
- [x] **INTG-08** KPI registry with definitions, grain and verification tests _(in: docs/kpi_catalog.md, src/analytics)_ _(done 2026-12-08, M3: 21 KPIs, generated catalog, hand-computed fixtures)_
- [x] **INTG-09** Analytical modules with baselines and documented limitations _(in: src/analytics, docs/model_card.md)_ _(done 2026-12-08, M4: rules, Isolation Forest, combined, random and largest-amount baselines; docs/model_card.md)_
- [x] **INTG-10** Reproducibility test: same config and seed => identical content _(in: tests)_ _(done 2026-12-08, M2: same seed identical content, other seed differs; dev aggregates pinned)_
- [x] **INTG-11** Star-schema model spec, DAX measures, Power Query, theme (needs brand tokens) _(in: powerbi/)_ (2026-12-08: 21 tables, 21 registry KPIs, DS 2.0 theme; DAX parity with Python in Desktop)
- [x] **INTG-12** Wireframes and visual spec; build PBIP only if Power BI Desktop tooling is verified _(in: powerbi/, assets)_ (2026-12-08: eight pages generated, opened, refreshed and inspected in Desktop on desktop and phone layouts; screenshots)
- [x] **INTG-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(in: reports/executive, assets/publication)_ _(done 2026-12-08, M6: generated executive summary, A3 report, case study and post drafts, README, docs/architecture.md; tests/integration/test_intg_publication.py)_
- [x] **INTG-14** Definition of Done review against RELEASE_CHECKLIST.md _(in: RELEASE_CHECKLIST.md)_ _(done 2026-12-08: 13 of 13, CI run 48130062996 on a4c1c5a)_
- [x] **INTG-15** Alert taxonomy with rule IDs for traceability _(done 2026-12-08, M1/M3: R01 to R12 with code, family, level and severity; every alert row carries its rule_id)_
- [x] **INTG-16** Imbalance-aware evaluation (precision, recall, FPR, PR curve) _(done 2026-12-08, M4: reports/evaluation/evaluation_demo.md)_
- [x] **INTG-17** Leakage test using sdl.evaluation.assert_no_label_leakage _(done 2026-12-08, M4: guard in fit_iforest, tested with a planted label; no-future feature test)_
- [x] **INTG-18** Rules vs Isolation Forest comparison report _(done 2026-12-08, M4: evaluation and triage scenario reports (T1 to T5))_
- [ ] **INTG-19** Owner review of the eight report pages and the M6 documents (A3, case study, post draft) _(2026-12-08: checked by Claude in Desktop only)_ _(2026-12-14: the owner approved the case studies of projects 1 to 6 in chat, her words: "estudo e caso (1 a 6) aprovado"; the other M6 documents and the report pages are not covered by this note.)_
- [ ] **INTG-20** Check the phone layouts on a real phone and the report with a screen reader; Model Performance column-chart labels at phone width _(2026-12-08: Desktop mobile view only, four pages looked at)_
- [x] **INTG-21** Publish the report (owner, Publish to web) and add the link to the README, case study and post draft _(2026-12-08)_

## SDL Quality (06-sdl-quality, P2, phase 6)

- [x] **QUAL-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md, assets/diagrams)_ _(done 2026-12-08, M1: docs/data_dictionary.md with Mermaid ERD, layers and tables)_
- [x] **QUAL-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(in: config.yaml)_ _(done 2026-12-08, M1: dev, demo and stress counts, seed 20260106)_
- [x] **QUAL-03** Dimension and entity generators on SeedFactory streams _(in: src/generation)_ _(done 2026-12-08, M2: every draw from SeedFactory streams)_
- [x] **QUAL-04** Causal business rules applied before noise _(in: src/generation)_ _(done 2026-12-08, M2: tool wear, coolant, humidity, machine age and shift move the results before measurement noise)_
- [x] **QUAL-05** Anomaly classes and separate ground-truth labels _(in: src/generation, data/ground_truth)_ _(done 2026-12-08, M2: 116 special causes in 6 classes, ground truth in data/ground_truth)_
- [x] **QUAL-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(in: tests, data-quality)_ _(done 2026-12-08, M2: 110 checks, 0 errors, 0 warnings)_
- [x] **QUAL-07** Raw -> staging -> curated SQL (DuckDB) with tests _(in: sql, src/transformations)_ _(done 2026-12-08, M3: sql/10 to 40, pandas rebuild tests)_
- [x] **QUAL-08** KPI registry with definitions, grain and verification tests _(in: docs/kpi_catalog.md, src/analytics)_ _(done 2026-12-08, M3: 25 KPIs, generated catalog, hand-computed fixtures)_
- [x] **QUAL-09** Analytical modules with baselines and documented limitations _(in: src/analytics, docs/model_card.md)_ _(done 2026-12-08, M4: rules against 3-sigma and out-of-spec baselines, gates, association, scenarios; docs/model_card.md)_
- [x] **QUAL-10** Reproducibility test: same config and seed => identical content _(in: tests)_ _(done 2026-12-08, M2: same seed identical content; dev aggregates pinned)_
- [x] **QUAL-11** Star-schema model spec, DAX measures, Power Query, theme (needs brand tokens) _(in: powerbi/)_ _(done 2026-12-08, M5: 23 tables, 77 measures, DS 2.0 theme; DAX parity with Python in Desktop)_
- [x] **QUAL-12** Wireframes and visual spec; build PBIP only if Power BI Desktop tooling is verified _(in: powerbi/, assets)_ _(done 2026-12-08, M5: eight pages opened, refreshed and inspected in Desktop on desktop and phone layouts; screenshots)_
- [x] **QUAL-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(in: reports/executive, assets/publication)_ _(done 2026-12-08, M6: generated executive summary, A3, case study and post drafts, README; tests/integration/test_qual_publication.py)_
- [x] **QUAL-14** Definition of Done review against RELEASE_CHECKLIST.md _(in: RELEASE_CHECKLIST.md)_ _(done 2026-12-08: 13 of 13, CI run 48205757219 on 0c197ff)_
- [x] **QUAL-15** Chart-selection decision table (subgroup size, data type) _(done 2026-12-08, M3: spc.chart_for and sql/30_spc.sql, tested)_
- [x] **QUAL-16** Normality and stability checks gating capability output _(done 2026-12-08, M3: data, stability and normality gates; Cp and Cpk only when all pass, tested)_
- [x] **QUAL-17** Control-limit vs spec-limit separation in the data model _(done 2026-12-08, M3/M5: separate control_limit and specification tables; no visual shows both, tested)_
- [x] **QUAL-18** Defect -> batch -> machine FK contracts _(done 2026-12-08, M2: defect -> inspection -> batch -> machine foreign keys in the contracts)_
- [ ] **QUAL-19** Owner review of the eight report pages and the M6 documents (A3, case study, post draft) _(2026-12-08: checked by Claude in Desktop only; 2026-12-12: the owner approved the A3, case study and post draft in chat; the eight report pages were not named, so the item stays open for them)_ _(2026-12-14: the owner approved the case studies of projects 1 to 6 in chat, her words: "estudo e caso (1 a 6) aprovado"; the other M6 documents and the report pages are not covered by this note.)_
- [ ] **QUAL-20** Check the phone layouts on a real phone and the report with a screen reader; 20-machine charts scroll sideways at phone width _(2026-12-08: Desktop mobile view only)_ _(2026-12-12: tried the published link at 375 px width; Publish to web serves the desktop layout there, so it does not test the phone layout; needs the Power BI mobile app on a phone)_
- [ ] **QUAL-21** In Desktop, change the Stream slicer and check the sync between Process Stability and Capability Analysis, and see the histogram's out-of-spec color on a stream with values outside its limits _(2026-12-08: default stream only)_ _(2026-12-12: checked in the generated report only: both Stream slicers share the sync group `Stream.Stream.single` with field and filter changes; the interactive test in Desktop was not done because the window could not be driven)_
- [x] **QUAL-22** Publish the report (owner, Publish to web) and add the link to the README, case study and post draft _(2026-12-08)_

## SDL Inventory (07-sdl-inventory, P2, phase 6)

- [x] **INVT-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md, assets/diagrams)_ _(2026-12-12: docs/data_dictionary.md generated from the dev build; no ERD diagram drawn)_
- [x] **INVT-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(in: config.yaml)_ _(2026-12-12)_
- [x] **INVT-03** Dimension and entity generators on SeedFactory streams _(in: src/generation)_ _(2026-12-12)_
- [x] **INVT-04** Causal business rules applied before noise _(in: src/generation)_ _(2026-12-12: legacy policy simulated daily with lost sales before noise)_
- [x] **INVT-05** Anomaly classes and separate ground-truth labels _(in: src/generation, data/ground_truth)_ _(2026-12-12: obsolescence, demand spikes and supplier degradation in gt_* tables)_
- [x] **INVT-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(in: tests, data-quality)_ _(2026-12-12: 87 checks)_
- [x] **INVT-07** Raw -> staging -> curated SQL (DuckDB) with tests _(in: sql, src/transformations)_ _(2026-12-12)_
- [x] **INVT-08** KPI registry with definitions, grain and verification tests _(in: docs/kpi_catalog.md, src/analytics)_ _(2026-12-12: 27 KPIs, hand-computed fixtures)_
- [x] **INVT-09** Analytical modules with baselines and documented limitations _(in: src/analytics, docs/model_card.md)_ _(2026-12-12: forecast, safety stock, scenarios; limitations in docs/model_card.md)_
- [x] **INVT-10** Reproducibility test: same config and seed => identical content _(in: tests)_ _(2026-12-12: tests/integration/test_inv_generator.py)_
- [x] **INVT-11** Star-schema model spec, DAX measures, Power Query, theme (needs brand tokens) _(in: powerbi/)_ _(2026-12-12)_
- [ ] **INVT-12** Wireframes and visual spec; build PBIP only if Power BI Desktop tooling is verified _(in: powerbi/, assets)_ _(2026-12-12: PBIP generated and opened in Desktop, DAX parity done; the six pages and phone layouts were not inspected in Desktop, so the item stays open)_
- [ ] **INVT-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(in: reports/executive, assets/publication)_ _(2026-12-12: executive summary, A3, case study and post draft generated and tested; the README has no screenshots because the pages were not captured)_
- [ ] **INVT-14** Definition of Done review against RELEASE_CHECKLIST.md _(in: RELEASE_CHECKLIST.md)_ _(2026-12-12: review recorded, 11 of 13; clean environment and CI not run)_
- [x] **INVT-15** Safety stock formula document with lead-time variance term _(2026-12-12: docs/safety_stock.md)_
- [x] **INVT-16** MOQ-aware replenishment simulator with non-negative stock invariant _(2026-12-12: invariant asserted daily; tests/unit/test_inv_analytics.py)_
- [x] **INVT-17** Savings: theoretical vs simulated reporting split _(2026-12-12: savings_summary and Power BI Basis split)_
- [x] **INVT-18** Cost vs service frontier _(2026-12-12: nearly flat in the demo build, lowest cost at a 99.5% target)_

- [ ] **INVT-19** Inspect the six report pages and the phone layouts in Power BI Desktop and capture screenshots (2026-12-14: all seven pages inspected in Desktop on the desktop and phone layouts, no screenshots saved; slicers, tooltips and a screen reader still open) (README, VALIDATION_LOG, DESIGN_QA_CHECKLIST) _(2026-12-12: the page tabs could not be driven in Desktop; 2026-12-13: seven pages viewed on the desktop layout through the published link, phone layouts and a screen reader still open; Year and ABC slicers and Year sync verified, the other slicers not; screenshots saved)_
- [x] **INVT-20** Owner review of the report pages _(2026-12-14: the owner reported in chat that she viewed all pages of projects 7 and 8 on the phone and saw no errors; her own report, no screenshots or device recorded here. Slicers by hand, tooltips and screen reader are tracked in INVT-19)_
- [x] **INVT-25** Owner review of the M6 documents of project 7 (executive summary, A3, case study, post draft). A3 approved by the owner in chat on 2026-12-14 (her words: "a3 aprovado"). 2026-12-14: she then wrote "aprovados 7 e 8", read here as the case studies of projects 7 and 8 (after "estudo e caso (1 a 6) aprovado"). Executive summary and post draft: no approval recorded yet _(2026-12-14: the owner then wrote "valida tudo", read as approval of the executive summary and the post draft too; all four M6 documents of this project are now approved by her in chat, no further review recorded.)_
- [x] **INVT-21** Clean-environment run (fresh venv) _(2026-12-13: CI on Python 3.11 and 3.12 passed, run 49059884429)_ _(2026-12-14: done on Python 3.12: fresh clone of 073f2d7 with core.autocrlf=true, venv from requirements-lock.txt, 1192 passed, 22 skipped, 0 failed. Python 3.11 fresh venv not run; CI covers 3.11.)_
- [ ] **INVT-22** Simulated current policy serves more demand (99.3%) than the 2025 history (98.8%): calibrate the simulator inputs so absolute savings are not optimistic
- [x] **INVT-24** Fix the defects seen on the published report (I3 card clipped, crowded forecast-error chart, truncated axis title, 'flat' wording) and republish _(2026-12-13: fixed in the generator and verified on the republished report; two leftovers noted in VALIDATION_LOG: series colors beyond the third and a truncated legend)_
- [ ] **INVT-23** Seasonality in the forecast; a better model for intermittent and lumpy demand (holdout WAPE 87% to 92%)

## SDL Liquidity (08-sdl-liquidity, P2, phase 6)

- [x] **LIQD-01** Entity model, ERD (Mermaid) and data dictionary _(in: docs/data_dictionary.md, assets/diagrams)_ _(2026-12-13: docs/data_dictionary.md, Mermaid ERD in docs/architecture.md; assets/diagrams is empty)_
- [x] **LIQD-02** Config: entity counts for dev/demo/stress via GenerationConfig.count() _(in: config.yaml)_ _(2026-12-13: config.yaml with dev, demo and stress counts)_
- [x] **LIQD-03** Dimension and entity generators on SeedFactory streams _(in: src/generation)_ _(2026-12-13: src/generation on SeedFactory streams)_
- [x] **LIQD-04** Causal business rules applied before noise _(in: src/generation)_ _(2026-12-13: causal test: slower payers collect a smaller share in the same window)_
- [x] **LIQD-05** Anomaly classes and separate ground-truth labels _(in: src/generation, data/ground_truth)_ _(2026-12-13: planted late payers and events in data/ground_truth, kept out of observable tables (tested))_
- [x] **LIQD-06** Table contracts (PK, FK, chronology, ranges, units, reconciliation) _(in: tests, data-quality)_ _(2026-12-13: 116 checks on demo, 0 errors)_
- [x] **LIQD-07** Raw -> staging -> curated SQL (DuckDB) with tests _(in: sql, src/transformations)_ _(2026-12-13: sql/10_staging, 20_curated; curated tests)_
- [x] **LIQD-08** KPI registry with definitions, grain and verification tests _(in: docs/kpi_catalog.md, src/analytics)_ _(2026-12-13: 25 KPIs, unit tests with hand-computed fixtures, DAX parity in Desktop)_
- [x] **LIQD-09** Analytical modules with baselines and documented limitations _(in: src/analytics, docs/model_card.md)_ _(2026-12-13: forecast with two baselines, docs/model_card.md)_
- [x] **LIQD-10** Reproducibility test: same config and seed => identical content _(in: tests)_ _(2026-12-13: same seed identical, another seed differs; dev aggregates pinned)_
- [x] **LIQD-11** Star-schema model spec, DAX measures, Power Query, theme (needs brand tokens) _(in: powerbi/)_ _(2026-12-13: generated PBIP; opened in Desktop, refreshed, parity run)_
- [x] **LIQD-12** Wireframes and visual spec; build PBIP only if Power BI Desktop tooling is verified _(in: powerbi/, assets)_ _(2026-12-13: seven pages inspected on the desktop layout, screenshots; phone layouts not inspected beyond one screen (LIQD-19))_
- [x] **LIQD-13** Findings, recommendations, README, case study and LinkedIn copy from real outputs _(in: reports/executive, assets/publication)_ _(2026-12-13: executive summary, A3, case study, post draft (drafts, not published), README with screenshots)_
- [ ] **LIQD-14** Definition of Done review against RELEASE_CHECKLIST.md _(in: RELEASE_CHECKLIST.md; 2026-12-13: 12 of 13, open: clean environment)_
- [x] **LIQD-15** Opening + flows = closing reconciliation contract _(2026-12-13: bank balances reconcile with the ledger (contract and test))_
- [x] **LIQD-16** Payment-delay distribution assumptions document _(2026-12-13: docs/assumptions.md)_
- [x] **LIQD-17** 13-week forecast vs actual backtest with baseline _(2026-12-13: backtest of 40 origins against naive_average and seasonal_naive)_
- [x] **LIQD-18** Monte Carlo with replicate()/summarize() and percentile-at-risk labelled as simulated _(2026-12-13: 400 paired replications, Liquidity-at-Risk labelled simulated)_
- [ ] **LIQD-19** (2026-12-14: all seven pages inspected in Desktop, desktop and phone layouts; slicers, tooltips and screen reader still open) Phone layouts of all pages (published Home shows the cover image after the owner republished), slicer dropdowns and tooltips by hand, screen reader (only the first screen of the forecast phone view was seen) _(2026-12-14: the owner reported in chat that she viewed all pages of projects 7 and 8 on the phone and saw no errors; her own report, no screenshots or device recorded here. Slicers by hand, tooltips and screen reader are still not checked.)_
- [x] **LIQD-20** Clean-environment run (fresh venv) _(2026-12-13: CI on Python 3.11 and 3.12 passed, runs 49087131025 and 49087972969; no fresh-venv run)_ _(2026-12-13 update: fresh clone and venv run on Python 3.12: ruff clean, 350 unit, 750 integration and regression passed, 9 failed, all from CRLF checkout of the PBIP files (`core.autocrlf=true`); recommend `.gitattributes` with `eol=lf`. Python 3.11 fresh venv: lint and unit tests passed, integration tail not captured. Keep open until the line-ending fix lands.)_ _(2026-12-14: done on Python 3.12: fresh clone of 073f2d7 with core.autocrlf=true, venv from requirements-lock.txt, 1192 passed, 22 skipped, 0 failed. Python 3.11 fresh venv not run; CI covers 3.11.)_
- [x] **LIQD-21** Home hero image _(2026-12-13: owner's cover image added via powerbi/build_cover.py; Home reopened in Desktop)_
- [ ] **LIQD-22** Cap the funding gap by the undrawn revolver or show both as a net position; today the gap is a shortfall against the policy minimum and is shown next to the revolver
- [ ] **LIQD-23** Revenue shock only reaches ending cash within 13 weeks; extend the horizon or add a lagged-cash view; lumpy capex is over-forecast
- [ ] **LIQD-24** Dev build warning: account 1 overdrawn on 14 days; unexplained "cyclic reference" on one Desktop load of ScenarioMetric (transient)
- [x] **LIQD-25** Owner review of the M6 documents of project 8 (executive summary, A3, case study, post draft); the report pages were reviewed by the owner on 2026-12-14 (her report in chat). A3 approved by the owner in chat on 2026-12-14 (her words: "a3 aprovado"). 2026-12-14: she then wrote "aprovados 7 e 8", read here as the case studies of projects 7 and 8 (after "estudo e caso (1 a 6) aprovado"). Executive summary and post draft: no approval recorded yet _(2026-12-14: the owner then wrote "valida tudo", read as approval of the executive summary and the post draft too; all four M6 documents of this project are now approved by her in chat, no further review recorded.)_
