# Architecture Decision Records

## ADR-001: Final naming convention
**Decision:** Brand "SIGNAL & STRUCTURE | Synthetic Decision Lab"; code namespace `sdl`; repository folder `Synthetic Decision Lab`. The blueprint's working title (OPERIS) is retired. Projects are renamed `01-sdl-risk` ... `08-sdl-liquidity` (display names "SDL Risk", "SDL Flow", "SDL Control", "SDL Performance", "SDL Integrity", "SDL Quality", "SDL Inventory", "SDL Liquidity").
**Why:** Instruction from the project owner. **Consequence:** a test forbids the legacy name outside DECISIONS.md and CHANGELOG.md.

## ADR-002: Python 3.12 virtual environment
**Decision:** Use a Python 3.12 venv (`requires-python >=3.11`). The machine default `python` is 3.15.2, an unreleased-line interpreter for which scientific wheels are not guaranteed. Python 3.11, 3.12, 3.14 and 3.15 are installed.
**Why:** Blueprint requires 3.11+ and confirmed compatibility before installing. **Consequence:** CI tests 3.11 and 3.12.

## ADR-003: One distribution, six namespace modules
**Decision:** A single installable project `sdl` exposing `sdl.synthetic_core`, `sdl.data_quality`, `sdl.analytics_core`, `sdl.scenario_engine`, `sdl.reporting_utils`, `sdl.evaluation`, mapped from `packages/<name>/src/sdl/<module>` with explicit `package-dir` entries.
**Why:** Keeps the blueprint's folder layout while avoiding six separate build files. `packages.find` with several roots failed to build (verified); explicit mapping works. **Trade-off:** new packages need a `pyproject.toml` entry.

## ADR-004: Lightweight in-house data-quality checks instead of Pandera (for now)
**Decision:** Phase 1 implements contracts and checks in pandas. Pandera is not installed.
**Why:** Blueprint lists Pandera but also says optional libraries need a documented requirement. The needed checks (PK, FK, chronology, reconciliation, prevalence, reproducibility) are cross-table, which Pandera schemas do not express directly. **Revisit** if a project needs per-column schema validation at ingest.

## ADR-005: Order-independent seed streams
**Decision:** Randomness comes from `SeedFactory.rng(name)`, derived by hashing (seed, name).
**Why:** Adding a generator never changes numbers of existing ones, which keeps regression pins and published datasets stable.

## ADR-006: Ground truth physically separate from model inputs
**Decision:** `GenerationResult` has distinct `tables` and `ground_truth`; names may not overlap; files are written to `raw/` and `ground_truth/`; label columns carry a `gt_` prefix and `assert_no_label_leakage` rejects them.

## ADR-007: Generated data is not committed
**Decision:** Parquet and DuckDB outputs are git-ignored; reproducibility comes from config + seed + provenance manifest (`provenance.json` with per-table SHA-256).
**Why:** Avoids oversized repos; no Git LFS needed.

## ADR-008: Brand tokens imported from the Stephany Alves Design System
**Decision:** Phase 1 deferred tokens because only logo SVGs were found at first. On request, tokens were located in `Downloads\Stephany Alves Design System.zip` and copied verbatim to `docs/design-system/` (`tokens.json` v1.0.0, `colors.md`, `colors.css`, `dataviz.css`). The older "SA Portfolio" tokens (`Portfolio_Dados\identidade_visual\tokens.css`) are deliberately not used: the owner's notes say that system was discarded in October 2026.
**Consequence:** Power BI themes must be derived from these files with no new hex values. IBM Plex is not bundled with Power BI Desktop (font fallback decision pending). Signal 700 on Ivory measures 4.495:1, just under AA; use it on White/Paper cards. See docs/design-system/README.md.

## ADR-010: SDL Risk score design (model v1.0, approved 2026-11-22)
**Decision:** Additive five-dimension score (findings 0.30, due diligence 0.20, audit and remediation 0.20, operations 0.15, inherent 0.15), a 90-day critical-finding floor of 50, and four bands. Spend and criticality are excluded from the score and combined afterward as exposure. Missing data is penalised and flagged. Details: `projects/01-sdl-risk/docs/assumptions.md`.
**Why:** Every score must be reproducible and explainable (blueprint acceptance criteria); contributions sum exactly to the score. **Status:** approved by the owner as drafted; calibration check and sensitivity analysis on generated data still pending (any change = new model version).

## ADR-011: SDL Risk model v1.1, band cut-offs 20 / 40 / 60 (2026-11-22)
**Decision:** Lower the band cut-offs from 25 / 50 / 75 to 20 / 40 / 60. Weights, sub-score rules and the 90-day override (floor 50) are unchanged. v1.0 is archived in `projects/01-sdl-risk/model_history/`; every `risk_assessment` row records its `model_version`.
**Why:** On calibrated demo data v1.0 gave 4.1% High and 0.1% Critical, and only 21% of the hidden "troubled" profile reached High. v1.1 gives 9.2% High and 1.2% Critical, about 40% of troubled suppliers in High or Critical.
**Trade-offs:** more band churn (month to month 12.2% change band, up from 9.5%), so hysteresis (RISK-22) matters more. The override floor of 50 now sits mid-band. The cut-offs were chosen from distribution data on synthetic suppliers, not from an external risk standard.

## ADR-012: SDL Risk Power BI specification as validated files, PBIP deferred (2026-11-22)
**Decision:** Specify the report as machine-readable files (model spec, DAX, generated Power Query and theme, page layouts) with static tests, and do not yet generate a PBIP/TMDL project or a PBIX.
**Why:** Power BI Desktop 2.159 is installed, but nothing was opened. The Power BI modeling tools need the user to read and accept a Microsoft license, which an agent must not accept on their behalf. Hand-written TMDL that cannot be loaded would look finished while being unverified.
**Consequences:** DAX is unexecuted and the theme unimported; both are labelled so in the README. The hex colors, fonts and layouts are generated or tested against the brand tokens. Two theme variants ship (IBM Plex Sans, installed locally; Segoe UI for sharing). Parity with the Python KPIs is a gate before any screenshot (RISK-26).

**Update, same day:** the project owner read and accepted the Microsoft license and told the agent to proceed. The model was then generated as a PBIP (`build_tmdl.py`), opened and refreshed in Desktop 2.159, and checked through the modeling tools: all 10 KPI measures match the Python reference at every month-end, a defect in the blank-date handling was found and fixed, and the theme registered. The committed `pbip/` keeps a placeholder `DataRoot` so it holds no machine path; Desktop caches (`.pbi/`, `cache.abf`) are git-ignored. Report pages remain a specification. See `powerbi/validation/VALIDATION_LOG.md`.

## ADR-013: Report pages generated from a spec, with Desktop as the source of truth for file formats (2026-11-22)
**Decision:** The six report pages are generated (`build_pages.py`) from `report/pages.yaml` into PBIR files, not hand-edited. When a visual property or page setting is unfamiliar, it is first set up once in Power BI Desktop, saved, and the format Desktop wrote is copied into the generator.
**Why:** A hand-written drill-through binding made Desktop fail to load the whole report with no usable error; the same setting configured in the UI gave an exact reference. Generated pages also keep the spec, the visuals and the tests consistent (a test checks every field in every visual exists in the model).
**Consequences:** Page changes go through the spec and regeneration. The committed `pbip/` carries a placeholder data path. The PBIR schema versions in use (visual 2.0.0, page 2.0.0 and 2.1.0, report 3.0.0) were accepted by Desktop 2.159 and may need updating with newer Desktop versions.

## ADR-014: SDL Risk report redesign uses repository tokens, the project's own logo, and a Supplier Detail entry through the Risk Matrix (2026-11-22)
**Decision:** The header, navigation row and Home page are generated (`build_chrome.py`) with colors taken only from `docs/design-system/tokens.json`, not the hex values pasted in the redesign brief (Deep Forest `#0B302B`, not `#06402B`; table light green `#E4ECE7`). The logo is the project's SVG used as is, with only its forest fill swapped for ivory on the dark header. Supplier Detail, a hidden drill-through page, is not opened directly by any button: its Home card and tab open the Risk Matrix, where a supplier row drills through. Pages were renamed to the brief's names.
**Why:** `CLAUDE.md` rule 7 and the brief both prefer production tokens; an unfiltered Detail page would show all suppliers combined, which misleads. A Deep Forest logo on a Deep Forest band would be invisible.
**Consequences:** The hero image slot is a placeholder until the asset exists; KPI and tab icons were not built. Differences from the brief are listed in `powerbi/DESIGN_IMPLEMENTATION.md`. The model and DAX are unchanged (tested against a pre-redesign baseline).

## ADR-015: The SDL Risk report layout is the standard for later projects, kept as a template, not a package (2026-11-22)
**Decision:** `templates/powerbi-standard-layout/` holds the layout spec (`LAYOUT_STANDARD.md`), a snapshot of the SDL Risk generators, the example page spec, the design QA checklist and the monogram. Each project adds its own cover picture as it advances.
**Why:** The owner approved this layout in Desktop and asked for it to be reused. Rule 11 says to promote code to `packages/` only when a second project needs it, so it is a copy for now.
**Consequences:** The snapshot can drift from `projects/01-sdl-risk/powerbi/`; when the second project reuses it, reconcile and promote. Ruff skips `templates/`. Only SDL Risk has used this layout so far.

## ADR-016: SDL Risk model v1.2, band hysteresis of 2 points (2026-11-22)
**Decision:** The reported band keeps last month's band until the score is more than 2 points past a cut-off (`band_hysteresis_points: 2` in `risk_model.yaml`). The first month uses plain cut-offs. The plain cut-off band is stored as `band_raw`. Scores, weights, rules and cut-offs are unchanged; v1.1 is archived in `model_history/`.
**Why:** RISK-22: 12.5% of suppliers changed band month to month. Rules tried on the demo data: margins of 1 to 5 points (changes fall to 10.2% to 5.4%, High or Critical share stays within 10.8% to 11.2%), and a rule that lets a supplier go down only after 2 to 6 months below (changes fall to 10.5% to 7.1%, but the High or Critical share rises to 13.7% to 19.7%, which would change the report's headline). A 2-point margin cut changes to 8.5% and kept the shares, so it was chosen. The owner asked for the instability to be treated; the margin is a judgment call and is a single number to change.
**Consequences:** Much of the churn is real (score jumps of 8 points or more at the 90th percentile come from findings and due diligence events), so hysteresis removes only about a third of it. The band is now path-dependent: it depends on earlier months, and the no-look-ahead test rebuilds all months up to the date. Dec 2025: High or Critical 11.2% (11.25% plain), worsened-in-12-months 22.4% (24.0% plain). A lag is possible: a supplier can sit up to 2 points past a cut-off in its old band. Calibration targets are measured on `band_raw`. Power BI reads `band`; `band_raw` is not loaded.

**Follow-up check against public data (2026-12-06):** No public dataset of supplier risk bands exists, so the closest public analog is credit-rating stability. The S&P Global transition studies state that higher ratings are more stable than speculative grade, but their transition tables could not be read (page returned 403), so no S&P figure is quoted. CI Ratings' [2025 transition report](https://ciratings.com/wp-content/uploads/2026/01/Transition-and-Default-Rates_-2025_0126.pdf) shows about 93% of AA- issuers unchanged over one year. Margin sweep on the demo data (monthly band change / suppliers in the same band after 12 months / High or Critical at Dec 2025): 0 pt 12.5% / 56.8% / 11.3%; 2 pt 8.5% / 58.6% / 11.2%; 5 pt 5.4% / 63.3% / 10.9%; 10 pt 2.6% / 74.9% / 11.1%. Reaching about 90% twelve-month stability would need a margin above 10 points, which is half the width of a band, and would hide real movement. Margin kept at 2. A credit rating is an annual agency opinion, not a monthly rule-based score, so the comparison is directional only.

## ADR-017: SDL Flow definitions and plant topology (2026-12-06)
**Decision:** OEE = Availability x Performance x Quality over planned production time; setups and flow losses (starved, blocked) are availability losses; MTBF and MTTR count only equipment failures and use operating time; no rework loop in v1, so machine Quality equals first pass yield. The bottleneck is judged by flow evidence (queue, blocking, starvation), with utilization kept only as the naive baseline. The plant topology (3 lines, 15 stations, 20 machines, 3 shifts) is fixed in every mode; only products and production orders scale. Events are per order and routing step (lot), not per unit. The fact generator is the SimPy plant engine itself (first come first served per station, finite buffers) and scenarios A to F reuse it with parameter overrides (amended in M2; the first version of this ADR planned a separate scheduler). The plant runs 24/7.
**Why:** One definition sheet prevents the DAX, Python and SimPy numbers from drifting apart. Excluding flow losses from MTBF stops a bottleneck's neighbours from looking unreliable. A scaled-down topology (dev scale 0.01) would be meaningless.
**Consequences:** Dev mode has the full plant with 60 orders and 4 products. Rework, operator skill and material shortage are limitations of model v1. Full text: projects/02-sdl-flow/docs/kpi_definitions.md.

## ADR-018: SDL Flow Quality is ideal-time-weighted; Equipment OEE is a companion KPI (2026-12-06)
**Decision:** Quality = sum(ideal time x good) / sum(ideal time x total), which equals good/total for one product at one station. Equipment OEE (starved and blocked time removed from planned production time) is reported next to OEE, never instead of it.
**Why:** With products of different cycle times a plain count ratio made A x P x Q differ from ideal time of good units / PPT by 0.08 points, so the decomposition did not add up. Plant OEE of 42% is mostly machines waiting for work (starved 41% of PPT); without a companion the headline would read as poor equipment.
**Consequences:** Plant Quality is not 1 - scrap rate (98.0% vs 98.2% in the demo); scrap rate stays a unit ratio. The DAX measures must use the same weighting.

## ADR-019: SDL Flow scenarios reuse the plant engine; operators are a scenario-only constraint (2026-12-06)
**Decision:** Scenarios A to F run the same SimPy engine as the fact generator, with parameter overrides, no injected anomalies, replication-specific randomness shared across scenarios (paired comparison) and a fixed plant. Demand comes from the baseline layout, so added machines add capacity. Operators default to one per machine (never binding, so the facts and pinned values do not change); fewer operators than machines caps concurrent machines, extra operators speed a station by an assumed `helper_gain`. Capacity options are judged on lead time and on-time rate, not plant OEE.
**Why:** One engine means the baseline reproduces the facts (OEE within 0.3%) and the scenarios cannot drift from the data model. Paired draws shrink the noise in differences. Plant OEE falls when a machine is added, so it would rank capacity options backwards.
**Consequences:** E1 depends on an uncalibrated helper gain and B versus C compares assumed sizes, not costs (stated in the report and model card). 90 runs take about 3 minutes in the demo.

## ADR-020: SDL Flow Power BI model keeps scenarios apart and attributes orders by role-playing dates (2026-12-07)
Scenario results (`data_origin = scenario`) load into two tables related only to `Scenario` and `ScenarioMetric`, so no measure can mix them with observed facts. Orders relate to Date by completion date (active; yield, lead time) and due date (inactive, used by Plan Adherence and On-Time Rate via USERELATIONSHIP), matching the Python attribution. Order and line KPIs return blank when a Station or Machine filter is active, like the Python NaN. The Home page uses one owner-supplied image. Accepted risk: DAX is unexecuted until the parity run in Desktop.

## ADR-009: Pinned regression values are aggregates, not byte hashes
**Decision:** Regression tests pin seed-stream values and dataset aggregates. Byte-level frame hashes are used only for same-run reproducibility comparisons.
**Why:** Hashes can change with pandas serialization behavior without any real drift.

## ADR-021: SDL Flow publication numbers are generated and tested, not typed (2026-12-07)
**Decision:** The executive summary is generated from the pipeline outputs; the A3 report, case study and post draft quote it by hand, and a test fails if a quoted figure is not in the summary or the summary differs from a fresh render. The project is not signed off while CI has not run.
**Why:** Documents written by hand drift from the data; a check keeps them traceable (checklist item 9). Publication drafts stay unposted until the owner decides.
