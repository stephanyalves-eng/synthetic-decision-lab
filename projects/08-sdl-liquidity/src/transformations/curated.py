"""Raw -> staging -> curated for SDL Liquidity, executed in DuckDB from the SQL files in sql/.

The raw tables are registered as raw_<name>. The SQL builds the weekly cash fact, the receivables and
payables facts by customer and supplier, and the weekly balance of each bank account. Ground truth is
never registered.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
SQL_FILES = ("10_staging.sql", "20_curated.sql")
CURATED = ("cash_week", "customer_week", "supplier_week", "account_week")
SORT = {
    "cash_week": ["week_start"],
    "customer_week": ["customer_id", "week_start"],
    "supplier_week": ["supplier_id", "week_start"],
    "account_week": ["account_id", "week_start"],
}


def build_curated(tables: dict[str, pd.DataFrame], cfg=None) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(":memory:")
    try:
        for name, df in tables.items():
            con.register(f"raw_{name}", df)
        for f in SQL_FILES:
            con.execute((PROJECT / "sql" / f).read_text(encoding="utf-8"))
        out = {n: con.execute(f"SELECT * FROM {n}").df() for n in CURATED}  # noqa: S608
    finally:
        con.close()
    out = {n: df.sort_values(SORT[n], ignore_index=True) for n, df in out.items()}
    for df in out.values():
        for c in df.columns:
            if "date" in c or c.endswith("_start"):
                df[c] = pd.to_datetime(df[c])
    return out
