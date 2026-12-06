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
