"""Shared fixtures, including a tiny deterministic generator used to exercise the framework."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from sdl.synthetic_core import (
    DatasetGenerator,
    GenerationConfig,
    GenerationContext,
    GenerationResult,
    build_calendar,
    inject_point,
    load_config,
    seasonal_index,
)

BASE_CONFIG = {
    "sdl": {"dataset_version": "test"},
    "generation": {
        "seed": 123,
        "mode": "dev",
        "scale": 1.0,
        "start_date": "2024-01-01",
        "end_date": "2024-12-31",
    },
    "labels": {"synthetic_notice": "Synthetic test data."},
}


@pytest.fixture
def config() -> GenerationConfig:
    return load_config(overrides=BASE_CONFIG)


class ToyGenerator(DatasetGenerator):
    """Suppliers -> purchase orders with seasonality and labelled point anomalies."""

    project = "toy"

    def generate(self, ctx: GenerationContext) -> GenerationResult:
        n_sup = ctx.config.count(40)
        n_po = ctx.config.count(400)
        rng = ctx.seeds.rng("toy.suppliers")
        suppliers = pd.DataFrame(
            {
                "supplier_id": np.arange(1, n_sup + 1),
                "risk_tier": rng.choice(["low", "medium", "high"], size=n_sup, p=[0.6, 0.3, 0.1]),
            }
        )
        cal = build_calendar(ctx.config.start_date, ctx.config.end_date)
        rng = ctx.seeds.rng("toy.orders")
        order_date = cal["date"].sample(n=n_po, replace=True, random_state=int(rng.integers(1e9)))
        order_date = order_date.sort_values().reset_index(drop=True)
        amount = rng.lognormal(mean=8.0, sigma=0.4, size=n_po) * seasonal_index(order_date)
        amount, labels = inject_point(
            amount, rate=0.05, magnitude=3.0, rng=ctx.seeds.rng("toy.anom")
        )
        orders = pd.DataFrame(
            {
                "po_id": np.arange(1, n_po + 1),
                "supplier_id": rng.integers(1, n_sup + 1, size=n_po),
                "order_date": order_date,
                "delivery_date": order_date
                + pd.to_timedelta(rng.integers(3, 30, size=n_po), unit="D"),
                "amount": amount.round(2),
            }
        )
        return GenerationResult(
            tables={"supplier": suppliers, "purchase_order": orders, "calendar": cal},
            ground_truth={"gt_purchase_order_anomaly": labels.assign(po_id=orders["po_id"])},
        )


@pytest.fixture
def toy_generator() -> ToyGenerator:
    return ToyGenerator()


@pytest.fixture(scope="session")
def intg_demo_build(tmp_path_factory):
    """One SDL Integrity demo build shared by its integration tests (they only read it).

    Returns (cfg, result, report, curated, out). Building the demo once instead of once per test
    module saves several minutes of a full run.
    """
    import importlib.util
    import sys
    from pathlib import Path

    name = "sdl_integrity_build_session"
    if name not in sys.modules:
        path = (
            Path(__file__).resolve().parents[1]
            / "projects/05-sdl-integrity/src/generation/build_dataset.py"
        )
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    out = tmp_path_factory.mktemp("intg_demo_shared")
    cfg, result, report, curated = sys.modules[name].build("demo", out=out)
    return cfg, result, report, curated, out


@pytest.fixture(scope="session")
def qual_demo_build(tmp_path_factory):
    """One SDL Quality demo build shared by its integration tests (they only read it).

    Returns (cfg, result, report, curated, out).
    """
    import importlib.util
    import sys
    from pathlib import Path

    name = "sdl_quality_build_session"
    if name not in sys.modules:
        path = (
            Path(__file__).resolve().parents[1]
            / "projects/06-sdl-quality/src/generation/build_dataset.py"
        )
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    out = tmp_path_factory.mktemp("qual_demo_shared")
    cfg, result, report, curated = sys.modules[name].build("demo", out=out)
    return cfg, result, report, curated, out


@pytest.fixture(scope="session")
def inv_dev_build(tmp_path_factory):
    """One SDL Inventory dev build (generator, curated layer, analytics, scenarios) shared by its
    integration tests (they only read it). Dev scale keeps it fast enough for CI.

    Returns (cfg, result, report, curated, out).
    """
    import importlib.util
    import sys
    from pathlib import Path

    name = "sdl_inventory_build_session"
    if name not in sys.modules:
        path = (
            Path(__file__).resolve().parents[1]
            / "projects/07-sdl-inventory/src/generation/build_dataset.py"
        )
        spec = importlib.util.spec_from_file_location(name, path)
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    out = tmp_path_factory.mktemp("inv_dev_shared")
    cfg, result, report, curated = sys.modules[name].build("dev", out=out)
    return cfg, result, report, curated, out
