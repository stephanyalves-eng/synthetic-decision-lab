"""Raw -> staging -> curated for SDL Control, executed in DuckDB from the SQL files in sql/.

The raw tables are registered as raw_<name>; kpi_params carries the business-rule parameters. The
SQL builds typed staging views and the curated tables po_line_fact, shipment_fact,
sales_line_fact and sku_dc_week (data_origin = analytical_estimate).
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
SQL_FILES = ("10_staging.sql", "20_curated.sql")
CURATED = ("po_line_fact", "shipment_fact", "sales_line_fact", "sku_dc_week")
SORT = {
    "po_line_fact": ["po_id", "line_no"],
    "shipment_fact": ["shipment_id"],
    "sales_line_fact": ["sales_order_id", "line_no"],
    "sku_dc_week": ["sku_id", "week_key"],
}


def build_curated(tables: dict[str, pd.DataFrame], cfg) -> dict[str, pd.DataFrame]:
    kpi = cfg.raw["kpi"]
    params = pd.DataFrame(
        {
            "window_start": [pd.Timestamp(cfg.start_date).date()],
            "window_end": [pd.Timestamp(cfg.end_date).date()],
            "on_time_tolerance_days": [int(kpi["on_time_tolerance_days"])],
            "in_full_tolerance": [float(kpi["in_full_tolerance"])],
        }
    )
    con = duckdb.connect(":memory:")
    try:
        for name, df in tables.items():
            con.register(f"raw_{name}", df)
        con.register("kpi_params", params)
        for f in SQL_FILES:
            con.execute((PROJECT / "sql" / f).read_text(encoding="utf-8"))
        out = {n: con.execute(f"SELECT * FROM {n}").df() for n in CURATED}  # noqa: S608
    finally:
        con.close()
    return {n: df.sort_values(SORT[n], ignore_index=True) for n, df in out.items()}
