# Phase 0: Environment Report

Assessed 2026-11-22 on Windows 11 (Git Bash and PowerShell available).

## Findings

| Item | Finding |
|---|---|
| Working directory | `C:\Claude\Synthetic Decision Lab`: empty and not a git repository. Nothing was overwritten. |
| Sibling projects | `C:\Claude\Projeto Cockpit` (git repo, Python 3.11 venv, Node app) and `C:\Claude\procurement-market-briefs`. Neither was modified. |
| Python | Default `python` is 3.15.2. Installed: 3.11.9, 3.12.10, 3.14, 3.15. **Chosen: 3.12** (ADR-002). |
| Git | 2.56.0; global `user.name`/`user.email` configured (GitHub no-reply address). `gh` CLI present. Repository initialised on branch `main`; **nothing committed**. |
| Not installed | `uv`, `make`, the `duckdb` CLI (the Python `duckdb` package is installed in the venv). The Makefile is provided for environments with make; commands are documented for PowerShell. |
| Power BI | A Power BI modeling MCP server is available in this session. Power BI Desktop installation was **not** verified, so PBIP creation is untested. |
| Brand assets | Three logo SVGs only (`procurement-market-briefs\briefs\brand`). **No color/typography tokens found** (ADR-008). |
| Network packages | Installed from PyPI into `.venv`; versions in `requirements-lock.txt`. |

## Architecture (Phase 1)

```mermaid
flowchart LR
  CFG[configs + project config.yaml] --> GEN[DatasetGenerator]
  SEED[SeedFactory named streams] --> GEN
  GEN --> T[tables: model inputs]
  GEN --> GT[ground_truth: labels]
  T --> DQ[data_quality contracts]
  DQ --> REP[JSON + Markdown quality report]
  T --> AN[analytics_core KPIs and splits]
  AN --> EV[evaluation: metrics, baselines, leakage guards]
  AN --> SC[scenario_engine: scenarios, Monte Carlo]
  AN --> RU[reporting_utils: KPI catalog, synthetic banner]
  T --> PQ[(Parquet + provenance.json)]
```

## Phase 2 prerequisites outstanding

See the final report: brand tokens, Power BI Desktop confirmation, and a decision on the risk-score design.
