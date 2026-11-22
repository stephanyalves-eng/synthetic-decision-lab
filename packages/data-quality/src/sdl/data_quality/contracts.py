"""Declarative table contracts executed against a dict of DataFrames."""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from sdl.data_quality import checks
from sdl.data_quality.report import CheckResult, QualityReport


@dataclass(frozen=True)
class ForeignKey:
    column: str
    parent_table: str
    parent_column: str
    allow_null: bool = False


@dataclass(frozen=True)
class RangeRule:
    column: str
    minimum: float | None = None
    maximum: float | None = None


@dataclass(frozen=True)
class TableContract:
    name: str
    primary_key: tuple[str, ...]
    required: tuple[str, ...] = ()
    foreign_keys: tuple[ForeignKey, ...] = ()
    ranges: tuple[RangeRule, ...] = ()
    chronological: tuple[tuple[str, str], ...] = ()  # (earlier, later) column pairs
    allowed: dict[str, tuple[object, ...]] = field(default_factory=dict)


def validate_table(contract: TableContract, tables: dict[str, pd.DataFrame]) -> list[CheckResult]:
    if contract.name not in tables:
        return [CheckResult("table_present", contract.name, False, "table missing from dataset")]
    df = tables[contract.name]
    expected = set(contract.primary_key) | set(contract.required)
    missing_cols = sorted(expected - set(df.columns))
    if missing_cols:
        return [
            CheckResult("columns_present", contract.name, False, f"missing columns {missing_cols}")
        ]
    out = [checks.check_primary_key(df, contract.name, contract.primary_key)]
    if contract.required:
        out.append(checks.check_not_null(df, contract.name, contract.required))
    for fk in contract.foreign_keys:
        if fk.parent_table not in tables:
            out.append(
                CheckResult(
                    "foreign_key_valid",
                    contract.name,
                    False,
                    f"parent table {fk.parent_table} missing",
                )
            )
            continue
        out.append(
            checks.check_foreign_key(
                df,
                contract.name,
                fk.column,
                tables[fk.parent_table],
                fk.parent_column,
                fk.allow_null,
            )
        )
    for r in contract.ranges:
        out.append(checks.check_range(df, contract.name, r.column, r.minimum, r.maximum))
    for earlier, later in contract.chronological:
        out.append(checks.check_chronological(df, contract.name, earlier, later))
    for column, values in contract.allowed.items():
        out.append(checks.check_allowed_values(df, contract.name, column, values))
    return out


def validate_dataset(
    contracts: list[TableContract], tables: dict[str, pd.DataFrame], project: str = ""
) -> QualityReport:
    report = QualityReport(project=project)
    for contract in contracts:
        report.extend(validate_table(contract, tables))
    return report
