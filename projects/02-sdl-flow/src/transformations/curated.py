"""Raw -> staging -> curated for SDL Flow, executed in DuckDB from the SQL files in sql/.

The raw tables are registered as raw_<name>; the SQL builds typed staging views and the curated
tables machine_period, order_flow and line_day (data_origin = analytical_estimate).
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
SQL_FILES = ("10_staging.sql", "20_curated.sql")
CURATED = ("machine_period", "order_flow", "line_day")


def build_curated(tables: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(":memory:")
    try:
        for name, df in tables.items():
            con.register(f"raw_{name}", df)
        for f in SQL_FILES:
            con.execute((PROJECT / "sql" / f).read_text(encoding="utf-8"))
        out = {n: con.execute(f"SELECT * FROM {n}").df() for n in CURATED}  # noqa: S608
    finally:
        con.close()
    mp = out["machine_period"].sort_values(["machine_id", "date_key"], ignore_index=True)
    out["machine_period"] = _fit_setup_into_work(mp)
    out["order_flow"] = out["order_flow"].sort_values("order_id", ignore_index=True)
    out["line_day"] = out["line_day"].sort_values(["line_id", "date_key"], ignore_index=True)
    return out


def _fit_setup_into_work(mp: pd.DataFrame) -> pd.DataFrame:
    """Setup is booked on the day a job starts; if it exceeds that day's work time (a job started
    minutes before midnight on a day that was mostly down), the excess moves to the next day.
    Totals are preserved and operating (run) time is never negative."""
    mp = mp.copy()
    setup = mp["setup_min"].to_numpy(dtype=float).copy()
    work = mp["work_min"].to_numpy(dtype=float)
    machine = mp["machine_id"].to_numpy()
    carry = 0.0
    for i in range(len(mp)):
        if i == 0 or machine[i] != machine[i - 1]:
            carry = 0.0
        want = setup[i] + carry
        setup[i] = min(want, work[i])
        carry = want - setup[i]
    mp["setup_min"] = setup
    mp["operating_min"] = mp["work_min"] - mp["setup_min"]
    return mp
