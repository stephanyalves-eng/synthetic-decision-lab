"""Raw -> staging -> curated for SDL Inventory, executed in DuckDB from the SQL files in sql/.

The raw tables are registered as raw_<name>; `params` comes from config.yaml. The SQL builds the
weekly position fact (values and flags the KPIs sum), the order fact and the ABC/XYZ segmentation.
Ground truth is never registered.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
SQL_FILES = ("10_staging.sql", "20_curated.sql", "30_segment.sql")
CURATED = ("position_week", "order_fact", "position_segment", "position_dim")
SORT = {
    "position_week": ["position_id", "week_start"],
    "order_fact": ["order_id"],
    "position_segment": ["position_id"],
    "position_dim": ["position_id"],
}


def parameter_table(cfg) -> pd.DataFrame:
    r = cfg.raw
    seg, cst = r["segmentation"], r["costs"]
    return pd.DataFrame(
        [
            {
                "capital_rate": float(cst["capital_rate"]),
                "excess_cover_weeks": float(cst["excess_cover_weeks"]),
                "slow_turnover_threshold": float(cst["slow_turnover_threshold"]),
                "slow_window_weeks": int(cst["slow_window_weeks"]),
                "window_weeks": int(seg["window_weeks"]),
                "abc_a": float(seg["abc_cutoffs"][0]),
                "abc_b": float(seg["abc_cutoffs"][1]),
                "xyz_x": float(seg["xyz_cutoffs"][0]),
                "xyz_y": float(seg["xyz_cutoffs"][1]),
                "min_xyz_weeks": int(seg.get("min_xyz_weeks", 13)),
            }
        ]
    )


def build_curated(tables: dict[str, pd.DataFrame], cfg) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(":memory:")
    try:
        for name, df in tables.items():
            con.register(f"raw_{name}", df)
        con.register("params", parameter_table(cfg))
        for f in SQL_FILES:
            con.execute((PROJECT / "sql" / f).read_text(encoding="utf-8"))
        out = {n: con.execute(f"SELECT * FROM {n}").df() for n in CURATED}  # noqa: S608
    finally:
        con.close()
    return {n: df.sort_values(SORT[n], ignore_index=True) for n, df in out.items()}
