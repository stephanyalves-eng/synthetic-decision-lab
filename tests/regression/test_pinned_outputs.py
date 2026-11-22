"""Pinned outputs guard against silent drift in seeded generation.

Values were recorded from a real run on the versions in requirements-lock.txt. If a pinned
value changes, decide deliberately: either the change is a bug, or the pins (and the
CHANGELOG) must be updated together. Aggregates are pinned instead of byte hashes so the
tests do not break on harmless pandas serialization changes.
"""

import pytest
from conftest import BASE_CONFIG, ToyGenerator

from sdl.synthetic_core import GenerationContext, SeedFactory, load_config

pytestmark = pytest.mark.regression


def test_seed_stream_values_are_stable():
    drawn = SeedFactory(20260101).rng("pin").random(3)
    expected = [0.48949747542903754, 0.874211586313976, 0.047459648136608745]
    assert drawn.tolist() == pytest.approx(expected, rel=1e-12)


def test_sdl_risk_dev_dataset_aggregates_are_stable(tmp_path):
    """Pinned from a real dev-mode run (seed 20260101); update deliberately with the CHANGELOG."""
    import importlib.util
    import sys
    from pathlib import Path

    p = Path(__file__).resolve().parents[2] / "projects/01-sdl-risk/src/generation/build_dataset.py"
    spec = importlib.util.spec_from_file_location("sdl_risk_build_reg", p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    _, result, report, _ = mod.build("dev", out=tmp_path)
    t = result.tables
    assert report.passed
    assert {k: len(v) for k, v in t.items() if k != "dim_calendar"} == {
        "dim_country_risk": 20,
        "dim_category_risk": 12,
        "supplier": 20,
        "supplier_location": 29,
        "due_diligence_assessment": 150,
        "audit_event": 75,  # 50 in window + 25 burn-in
        "compliance_finding": 120,  # 80 in window + 40 burn-in
        "corrective_action": 129,
        "purchase_order": 1000,
        "supplier_performance": 480,
    }
    assert t["purchase_order"]["amount_usd"].sum() == pytest.approx(5973128.01, abs=0.01)
    assert t["audit_event"]["outcome"].value_counts().to_dict() == {
        "pass": 34,
        "minor": 28,
        "major": 13,
    }


def test_toy_dataset_aggregates_are_stable():
    result = ToyGenerator().run(GenerationContext.from_config(load_config(overrides=BASE_CONFIG)))
    po = result.tables["purchase_order"]
    assert len(po) == 400
    assert po["amount"].sum() == pytest.approx(1326675.14, abs=0.01)
    assert int(result.ground_truth["gt_purchase_order_anomaly"]["is_anomaly"].sum()) == 12
    assert result.tables["supplier"]["risk_tier"].value_counts().to_dict() == {
        "low": 30,
        "medium": 9,
        "high": 1,
    }
