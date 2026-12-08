"""Raw -> staging -> curated for SDL Integrity, executed in DuckDB from the SQL files in sql/.

The raw tables are registered as raw_<name>; params, rules, severity_weights and approval_levels
come from config.yaml. The SQL builds staging views, the three-way match, the alert taxonomy R01 to
R12 and its roll-ups, and the model features (data_origin = analytical_estimate). Ground truth is
never registered.
"""

from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

PROJECT = Path(__file__).resolve().parents[2]
SQL_FILES = ("10_staging.sql", "20_curated.sql", "30_alerts.sql", "40_features.sql")
CURATED = (
    "invoice_match",
    "alert",
    "invoice_rule_hit",
    "invoice_risk",
    "po_risk",
    "payment_risk",
    "case_fact",
    "invoice_features",
)
SORT = {
    "invoice_match": ["invoice_id"],
    "alert": ["alert_id"],
    "invoice_rule_hit": ["invoice_id", "rule_id"],
    "invoice_risk": ["invoice_id"],
    "po_risk": ["po_id"],
    "payment_risk": ["payment_id"],
    "case_fact": ["case_id"],
    "invoice_features": ["invoice_id"],
}


def parameter_tables(cfg) -> dict[str, pd.DataFrame]:
    det = cfg.raw["detection"]
    lo, hi = det["threshold_band"]
    params = pd.DataFrame(
        [
            {
                "price_tolerance": float(det["price_tolerance"]),
                "price_tolerance_min_cu": float(det["price_tolerance_min_cu"]),
                "duplicate_window_days": int(det["duplicate_window_days"]),
                "split_window_days": int(det["split_window_days"]),
                "split_min_share_of_limit": float(det["split_min_share_of_limit"]),
                "bank_change_window_days": int(det["bank_change_window_days"]),
                "new_vendor_days": int(det["new_vendor_days"]),
                "threshold_low": float(lo),
                "threshold_high": float(hi),
                "off_hours_start": int(det["off_hours"]["start"]),
                "off_hours_end": int(det["off_hours"]["end"]),
            }
        ]
    )
    rules = pd.DataFrame(det["rules"])[["rule_id", "code", "family", "level", "severity", "name"]]
    weights = pd.DataFrame(
        {"severity": list(det["severity_weight"]), "weight": list(det["severity_weight"].values())}
    )
    levels = pd.DataFrame(cfg.raw["approval_levels"]).astype({"max_amount": "float64"})
    return {
        "params": params,
        "rules": rules,
        "severity_weights": weights,
        "approval_levels": levels,
    }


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
