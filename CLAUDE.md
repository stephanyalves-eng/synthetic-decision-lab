# CLAUDE.md: SIGNAL & STRUCTURE | Synthetic Decision Lab

Implementation guidance for Claude Code. Namespace: `sdl`. Source of truth for scope: the Master Development Blueprint (v1.0, renamed from the original working title; see DECISIONS.md ADR-001).

## Commands (Windows PowerShell)

```powershell
.\.venv\Scripts\python.exe -m pytest                 # all tests
.\.venv\Scripts\python.exe -m pytest tests/unit      # fast tests
.\.venv\Scripts\python.exe -m ruff check .           # lint
.\.venv\Scripts\python.exe -m ruff format --check .  # format check
```

The venv is Python 3.12 (see ADR-002). Packages are installed editable: `pip install -e . --no-deps`.

## Layout

- `packages/<name>/src/sdl/<module>`: shared code, one folder per package, all under the `sdl` namespace (explicit mapping in `pyproject.toml`; add new packages there).
- `projects/NN-sdl-<name>/`: one self-contained project each, scaffold per blueprint section 2.
- `templates/powerbi-standard-layout/`: the standard Power BI layout (spec, generator snapshots, brand asset) to reuse in new projects; see its LAYOUT_STANDARD.md.
- `tests/{unit,integration,regression}`: all tests live here (unique file names; no `__init__.py`).
- `configs/`: `base.yaml` plus `environments/{dev,demo,stress}.yaml`. Project `config.yaml` holds seed and demo-scale entity counts.

## Rules

1. Inspect before changing. Plan before substantial changes. Small, tested steps.
2. Never fabricate results. A KPI, test or dashboard is "done" only when actually run or opened and inspected.
3. All randomness comes from `SeedFactory` named streams. No global `np.random`, no unseeded Faker.
4. Ground-truth labels never appear in model features (`sdl.evaluation.assert_no_label_leakage`). Forecasts use chronological splits.
5. Synthetic facts, analytical estimates and scenarios stay distinguishable (`DataOrigin`, `tag_origin`).
6. Suspicion is not fraud; synthetic risk labels are not regulatory findings; simulated probabilities are not validated risk probabilities.
7. Do not invent brand colors. Derive Power BI themes only from the imported tokens in `docs/design-system/` (Stephany Alves Design System; never the discarded "SA Portfolio" tokens).
8. No paid services, no secrets in git, no committed generated datasets (see .gitignore).
9. Do not mark a project complete before RELEASE_CHECKLIST.md passes. Stop a release on critical test failures.
10. Update CHANGELOG.md, DECISIONS.md, QUALITY_REPORT.md and docs/backlog.md when work lands. Record limitations and technical debt.
11. Avoid premature abstraction: promote code to `packages/` only when a second project needs it.
