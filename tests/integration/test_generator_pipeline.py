"""End-to-end framework test on a small dataset: generate -> validate -> persist -> query."""

import duckdb
import pandas as pd
import pytest

from sdl.data_quality import (
    ForeignKey,
    RangeRule,
    TableContract,
    check_anomaly_prevalence,
    check_reproducible,
    validate_dataset,
)
from sdl.synthetic_core import GenerationContext, write_result

pytestmark = pytest.mark.integration

CONTRACTS = [
    TableContract(
        "supplier",
        ("supplier_id",),
        required=("risk_tier",),
        allowed={"risk_tier": ("low", "medium", "high")},
    ),
    TableContract(
        "purchase_order",
        ("po_id",),
        required=("supplier_id", "amount"),
        foreign_keys=(ForeignKey("supplier_id", "supplier", "supplier_id"),),
        ranges=(RangeRule("amount", minimum=0),),
        chronological=(("order_date", "delivery_date"),),
    ),
    TableContract("calendar", ("date_key",)),
]


def test_generated_dataset_passes_contracts(toy_generator, config):
    result = toy_generator.run(GenerationContext.from_config(config))
    report = validate_dataset(CONTRACTS, result.tables, project="toy")
    assert report.passed, report.to_markdown()


def test_same_seed_reproduces_identical_content(toy_generator, config):
    r1 = toy_generator.run(GenerationContext.from_config(config))
    r2 = toy_generator.run(GenerationContext.from_config(config))
    assert r1.provenance.content_hash() == r2.provenance.content_hash()
    for name in r1.tables:
        a, b = r1.provenance.tables[name]["sha256"], r2.provenance.tables[name]["sha256"]
        assert check_reproducible(name, a, b).passed


def test_different_seed_changes_content(toy_generator, config):
    from sdl.synthetic_core import load_config

    other = load_config(
        overrides={**config.raw, "generation": {**config.raw["generation"], "seed": 999}}
    )
    r1 = toy_generator.run(GenerationContext.from_config(config))
    r2 = toy_generator.run(GenerationContext.from_config(other))
    assert r1.provenance.content_hash() != r2.provenance.content_hash()


def test_ground_truth_is_separate_from_model_inputs(toy_generator, config):
    result = toy_generator.run(GenerationContext.from_config(config))
    assert not set(result.tables) & set(result.ground_truth)
    for df in result.tables.values():
        assert not any(
            c.startswith("gt_") or c in {"is_anomaly", "anomaly_kind"} for c in df.columns
        )
    gt = result.ground_truth["gt_purchase_order_anomaly"]
    po = result.tables["purchase_order"]
    assert check_anomaly_prevalence(
        "purchase_order", int(gt["is_anomaly"].sum()), len(po), 0.05, 0.9
    ).passed


def test_persist_and_query_with_duckdb(toy_generator, config, tmp_path):
    result = toy_generator.run(GenerationContext.from_config(config))
    root = write_result(result, tmp_path)
    assert (root / "provenance.json").exists()
    assert (root / "ground_truth" / "gt_purchase_order_anomaly.parquet").exists()
    con = duckdb.connect()
    total = con.execute(
        f"select sum(amount) from read_parquet('{(root / 'raw' / 'purchase_order.parquet').as_posix()}')"
    ).fetchone()[0]
    assert total == pytest.approx(result.tables["purchase_order"]["amount"].sum())
    roundtrip = pd.read_parquet(root / "raw" / "supplier.parquet")
    assert len(roundtrip) == len(result.tables["supplier"])


def test_scale_changes_entity_counts(toy_generator, config):
    from sdl.synthetic_core import load_config

    big = load_config(
        overrides={**config.raw, "generation": {**config.raw["generation"], "scale": 2.0}}
    )
    small = toy_generator.run(GenerationContext.from_config(config))
    large = toy_generator.run(GenerationContext.from_config(big))
    assert len(large.tables["supplier"]) == 2 * len(small.tables["supplier"])
