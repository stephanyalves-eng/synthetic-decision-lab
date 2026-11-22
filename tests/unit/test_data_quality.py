import json

import pandas as pd

from sdl.data_quality import (
    ForeignKey,
    RangeRule,
    TableContract,
    check_allowed_values,
    check_anomaly_prevalence,
    check_chronological,
    check_foreign_key,
    check_primary_key,
    check_range,
    check_reconciliation,
    check_reproducible,
    validate_dataset,
)


def test_primary_key_detects_duplicates_and_nulls():
    assert check_primary_key(pd.DataFrame({"id": [1, 2, 3]}), "t", ["id"]).passed
    bad = check_primary_key(pd.DataFrame({"id": [1, 1, None]}), "t", ["id"])
    assert not bad.passed and bad.details["duplicates"] == 1 and bad.details["null_keys"] == 1


def test_foreign_key_orphans():
    parent = pd.DataFrame({"id": [1, 2]})
    assert check_foreign_key(pd.DataFrame({"p": [1, 2, 2]}), "c", "p", parent, "id").passed
    r = check_foreign_key(pd.DataFrame({"p": [1, 3]}), "c", "p", parent, "id")
    assert not r.passed and r.details["orphans"] == 1
    nullable = check_foreign_key(
        pd.DataFrame({"p": [1, None]}), "c", "p", parent, "id", allow_null=True
    )
    assert nullable.passed


def test_chronology():
    df = pd.DataFrame({"a": ["2024-01-01", "2024-01-05"], "b": ["2024-01-02", "2024-01-04"]})
    r = check_chronological(df, "t", "a", "b")
    assert not r.passed and r.details["violations"] == 1


def test_range_and_allowed_values_and_units():
    df = pd.DataFrame({"qty": [1, -2, 50], "unit": ["EA", "EA", "KG"]})
    assert not check_range(df, "t", "qty", minimum=0).passed
    assert check_range(df, "t", "qty", minimum=-5, maximum=50).passed
    assert not check_allowed_values(df, "t", "unit", ["EA"]).passed


def test_reconciliation_tolerance():
    assert check_reconciliation("t", "lines vs header", 100.004, 100.0, tolerance=0.01).passed
    assert not check_reconciliation("t", "lines vs header", 101.0, 100.0).passed


def test_anomaly_prevalence_bounds():
    assert check_anomaly_prevalence("t", 10, 1000, expected_rate=0.01).passed
    assert not check_anomaly_prevalence("t", 50, 1000, expected_rate=0.01).passed


def test_reproducibility_check():
    assert check_reproducible("t", "abc", "abc").passed
    assert not check_reproducible("t", "abc", "abd").passed


def test_contract_validation_and_report_outputs():
    tables = {
        "parent": pd.DataFrame({"id": [1, 2]}),
        "child": pd.DataFrame({"cid": [1, 2], "pid": [1, 9], "qty": [5, -1]}),
    }
    contracts = [
        TableContract("parent", ("id",)),
        TableContract(
            "child",
            ("cid",),
            required=("pid",),
            foreign_keys=(ForeignKey("pid", "parent", "id"),),
            ranges=(RangeRule("qty", minimum=0),),
        ),
        TableContract("missing", ("id",)),
    ]
    report = validate_dataset(contracts, tables, project="demo")
    assert not report.passed
    names = {(r.table, r.name) for r in report.failures}
    assert ("child", "foreign_key_valid") in names
    assert ("child", "valid_range") in names
    assert ("missing", "table_present") in names
    payload = json.loads(report.to_json())
    assert payload["passed"] is False and payload["n_checks"] == len(report.results)
    assert "FAIL" in report.to_markdown()
