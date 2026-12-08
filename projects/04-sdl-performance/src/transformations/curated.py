"""Raw -> staging -> curated for SDL Performance, executed in DuckDB from the SQL files in sql/.

The raw tables are registered as raw_<name>; plan_versions carries the company forecast versions.
The SQL builds staging views and the curated tables pnl_month and product_segment_month
(data_origin = analytical_estimate). The price-volume-mix table is computed in Python from
product_segment_month (src/analytics/pvm.py).
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
SQL_FILES = ("10_staging.sql", "20_curated.sql")
CURATED = ("pnl_month", "product_segment_month")
SORT = {
    "pnl_month": ["period_key", "cost_center_id", "account_id"],
    "product_segment_month": ["period_key", "product_id", "segment_id"],
}


def build_curated(tables: dict[str, pd.DataFrame], cfg) -> dict[str, pd.DataFrame]:
    versions = pd.DataFrame(cfg.raw["company_forecast"]["versions"])
    con = duckdb.connect(":memory:")
    try:
        for name, df in tables.items():
            con.register(f"raw_{name}", df)
        con.register("plan_versions", versions[["version", "cutoff_month"]])
        for f in SQL_FILES:
            con.execute((PROJECT / "sql" / f).read_text(encoding="utf-8"))
        out = {n: con.execute(f"SELECT * FROM {n}").df() for n in CURATED}  # noqa: S608
    finally:
        con.close()
    return {n: df.sort_values(SORT[n], ignore_index=True) for n, df in out.items()}
