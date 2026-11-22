"""Reusable data-quality checks. Each returns a CheckResult and never raises on bad data."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd

from sdl.data_quality.report import ERROR, CheckResult


def check_not_null(df: pd.DataFrame, table: str, columns: Sequence[str]) -> CheckResult:
    counts = {c: int(df[c].isna().sum()) for c in columns}
    bad = {c: n for c, n in counts.items() if n}
    return CheckResult(
        "not_null",
        table,
        not bad,
        "no nulls" if not bad else f"nulls found: {bad}",
        details={"null_counts": bad},
    )


def check_primary_key(df: pd.DataFrame, table: str, key: Sequence[str]) -> CheckResult:
    key = list(key)
    nulls = int(df[key].isna().any(axis=1).sum())
    dups = int(df.duplicated(subset=key).sum())
    ok = nulls == 0 and dups == 0
    return CheckResult(
        "primary_key_unique",
        table,
        ok,
        "primary key unique and complete" if ok else f"{dups} duplicates, {nulls} null keys",
        details={"key": key, "duplicates": dups, "null_keys": nulls},
    )


def check_foreign_key(
    child: pd.DataFrame,
    child_table: str,
    column: str,
    parent: pd.DataFrame,
    parent_column: str,
    allow_null: bool = False,
) -> CheckResult:
    values = child[column]
    if allow_null:
        values = values.dropna()
    orphans = int((~values.isin(parent[parent_column])).sum())
    return CheckResult(
        "foreign_key_valid",
        child_table,
        orphans == 0,
        f"{column} fully resolves" if orphans == 0 else f"{orphans} orphan rows in {column}",
        details={"column": column, "orphans": orphans},
    )


def check_chronological(
    df: pd.DataFrame, table: str, earlier: str, later: str, allow_equal: bool = True
) -> CheckResult:
    a, b = pd.to_datetime(df[earlier]), pd.to_datetime(df[later])
    valid = (a <= b) if allow_equal else (a < b)
    both = a.notna() & b.notna()
    violations = int((~valid & both).sum())
    return CheckResult(
        "chronological_order",
        table,
        violations == 0,
        f"{earlier} <= {later}"
        if violations == 0
        else f"{violations} rows where {later} < {earlier}",
        details={"earlier": earlier, "later": later, "violations": violations},
    )


def check_range(
    df: pd.DataFrame,
    table: str,
    column: str,
    minimum: float | None = None,
    maximum: float | None = None,
) -> CheckResult:
    s = df[column]
    low = int((s < minimum).sum()) if minimum is not None else 0
    high = int((s > maximum).sum()) if maximum is not None else 0
    return CheckResult(
        "valid_range",
        table,
        low + high == 0,
        f"{column} within [{minimum}, {maximum}]"
        if low + high == 0
        else f"{column}: {low} below {minimum}, {high} above {maximum}",
        details={"column": column, "below": low, "above": high},
    )


def check_allowed_values(
    df: pd.DataFrame, table: str, column: str, allowed: Sequence[object]
) -> CheckResult:
    """Use for units of measurement and categorical domains."""
    bad = df.loc[~df[column].isin(list(allowed)) & df[column].notna(), column]
    return CheckResult(
        "allowed_values",
        table,
        bad.empty,
        f"{column} uses allowed values"
        if bad.empty
        else f"{column}: unexpected {sorted(set(bad.astype(str)))[:5]}",
        details={"column": column, "n_invalid": int(len(bad))},
    )


def check_reconciliation(
    table: str, label: str, parts_total: float, whole_total: float, tolerance: float = 0.01
) -> CheckResult:
    """Monetary or quantity reconciliation: sum of parts must equal the whole within tolerance."""
    diff = float(parts_total) - float(whole_total)
    return CheckResult(
        "reconciliation",
        table,
        abs(diff) <= tolerance,
        f"{label} reconciles" if abs(diff) <= tolerance else f"{label} differs by {diff:.4f}",
        details={
            "parts_total": float(parts_total),
            "whole_total": float(whole_total),
            "diff": diff,
        },
    )


def check_anomaly_prevalence(
    table: str, n_anomalies: int, n_rows: int, expected_rate: float, relative_tolerance: float = 0.5
) -> CheckResult:
    observed = n_anomalies / n_rows if n_rows else 0.0
    low, high = expected_rate * (1 - relative_tolerance), expected_rate * (1 + relative_tolerance)
    ok = low <= observed <= high
    return CheckResult(
        "anomaly_prevalence",
        table,
        ok,
        f"observed {observed:.4f} vs expected {expected_rate:.4f}",
        details={"observed": observed, "expected": expected_rate, "bounds": [low, high]},
    )


def check_reproducible(table: str, fingerprint_a: str, fingerprint_b: str) -> CheckResult:
    ok = fingerprint_a == fingerprint_b
    return CheckResult(
        "reproducibility",
        table,
        ok,
        "identical across runs" if ok else "content differs between runs with the same seed",
        severity=ERROR,
    )
