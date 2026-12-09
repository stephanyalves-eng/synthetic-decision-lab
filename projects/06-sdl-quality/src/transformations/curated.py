"""Raw -> staging -> curated for SDL Quality, executed in DuckDB from the SQL files in sql/.

The raw tables are registered as raw_<name>; params and spc_constants come from config.yaml and
the standard control-chart constants. The SQL builds the quality facts (batch_quality,
defect_fact, calibration_fact), the SPC layer (spc_stream, control_limit, spc_point, spc_signal,
attribute_chart, attribute_point) and the association features (batch_features). Ground truth
is never registered.
"""

from __future__ import annotations

import math
from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
SQL_FILES = ("10_staging.sql", "20_curated.sql", "30_spc.sql", "40_features.sql")
CURATED = (
    "batch_quality",
    "defect_fact",
    "calibration_fact",
    "spc_stream",
    "control_limit",
    "spc_point",
    "spc_signal",
    "attribute_chart",
    "attribute_point",
    "batch_features",
)
SORT = {
    "batch_quality": ["batch_id"],
    "defect_fact": ["defect_id"],
    "calibration_fact": ["calibration_id"],
    "spc_stream": ["stream_id"],
    "control_limit": ["stream_id", "chart"],
    "spc_point": ["stream_id", "seq"],
    "spc_signal": ["stream_id", "subgroup_ts", "batch_id", "subgroup_no", "chart", "rule"],
    "attribute_chart": ["machine_id"],
    "attribute_point": ["machine_id", "seq"],
    "batch_features": ["batch_id"],
}

# d2 and d3: expected value and sd of the range of n standard normal values (standard tables).
D2 = {2: 1.128, 3: 1.693, 4: 2.059, 5: 2.326, 6: 2.534, 7: 2.704, 8: 2.847, 9: 2.970,
      10: 3.078, 11: 3.173, 12: 3.258, 13: 3.336, 14: 3.407, 15: 3.472, 16: 3.532, 17: 3.588,
      18: 3.640, 19: 3.689, 20: 3.735, 21: 3.778, 22: 3.819, 23: 3.858, 24: 3.895, 25: 3.931}  # fmt: skip  # noqa: E501
D3 = {2: 0.853, 3: 0.888, 4: 0.880, 5: 0.864, 6: 0.848, 7: 0.833, 8: 0.820, 9: 0.808,
      10: 0.797, 11: 0.787, 12: 0.778, 13: 0.770, 14: 0.763, 15: 0.756, 16: 0.750, 17: 0.744,
      18: 0.739, 19: 0.734, 20: 0.729, 21: 0.724, 22: 0.720, 23: 0.716, 24: 0.712, 25: 0.708}  # fmt: skip  # noqa: E501


def c4(n: int) -> float:
    """Bias correction of the sample sd: E[s] = c4 sigma."""
    return math.sqrt(2.0 / (n - 1)) * math.exp(math.lgamma(n / 2) - math.lgamma((n - 1) / 2))


def spc_constants() -> pd.DataFrame:
    return pd.DataFrame([{"n": n, "d2": D2[n], "d3": D3[n], "c4": c4(n)} for n in sorted(D2)])


def parameter_tables(cfg) -> dict[str, pd.DataFrame]:
    r = cfg.raw
    params = pd.DataFrame(
        [
            {
                "phase1_end": pd.Timestamp(r["spc"]["phase1_end"]),
                "phase1_min_subgroups": int(r["spc"]["phase1_min_subgroups"]),
                "window_start": pd.Timestamp(r["capability"]["window_start"]),
                "window_end": pd.Timestamp(r["capability"]["window_end"]),
                "laney_threshold": float(r["spc"]["laney_threshold"]),
                "scrap_factor": float(r["costs"]["scrap_factor"]),
                "rework_factor": float(r["costs"]["rework_factor"]),
                "external_factor": float(r["costs"]["external_factor"]),
                "inspection_cost_per_unit": float(r["costs"]["inspection_cost_per_unit"]),
                "calibration_cost": float(r["calibration"]["cost_per_event"]),
            }
        ]
    )
    return {"params": params, "spc_constants": spc_constants()}


def build_curated(tables: dict[str, pd.DataFrame], cfg) -> dict[str, pd.DataFrame]:
    con = duckdb.connect(":memory:")
    try:
        for name, df in tables.items():
            con.register(f"raw_{name}", df)
        for name, df in parameter_tables(cfg).items():
            con.register(name, df)
        for f in SQL_FILES:
            con.execute((PROJECT / "sql" / f).read_text(encoding="utf-8"))
        out = {n: con.execute(f"SELECT * FROM {n}").df() for n in CURATED}  # noqa: S608
    finally:
        con.close()
    return {n: df.sort_values(SORT[n], ignore_index=True) for n, df in out.items()}
