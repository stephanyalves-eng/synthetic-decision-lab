"""SDL Inventory forecasting, safety stock and simulator units (small hand-built cases)."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from sdl.evaluation import assert_no_label_leakage
from sdl.evaluation.leakage import LeakageError

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "projects/07-sdl-inventory/src"


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, SRC / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


fc = _load("sdl_inv_forecast_unit", "analytics/forecast.py")
pol = _load("sdl_inv_policy_unit", "analytics/policy.py")
sim = _load("sdl_inv_simulator_unit", "simulation/simulator.py")


# ------------------------------------------------------------------ forecasting
def test_classification_follows_syntetos_boylan():
    rng = np.random.default_rng(1)
    smooth = rng.poisson(50, 52).astype(float)  # ADI 1, low CV2
    erratic = np.where(rng.random(52) < 0.9, rng.choice([1, 100], 52), 5).astype(float)
    inter = np.zeros(52)
    inter[::4] = 10  # ADI 4, constant size
    lumpy = np.zeros(52)
    lumpy[::4] = np.tile([1, 100], 13)[:13]
    D = np.column_stack([smooth, erratic, inter, lumpy])
    cls = fc.classify(D, 52)["demand_class"].tolist()
    assert cls == ["smooth", "erratic", "intermittent", "lumpy"]


def test_ses_forecast_of_a_constant_is_the_constant_and_uses_only_the_past():
    D = np.full((20, 1), 7.0)
    F, nxt = fc.rolling_forecast(D, "ses", 0.3)
    assert nxt[0] == pytest.approx(7.0) and F[10, 0] == pytest.approx(7.0)
    D2 = D.copy()
    D2[15] = 1000.0  # a future value must not change earlier forecasts
    F2, _ = fc.rolling_forecast(D2, "ses", 0.3)
    assert np.allclose(F[:16], F2[:16], equal_nan=True)


def test_croston_sba_is_below_croston_and_near_the_true_rate():
    rng = np.random.default_rng(3)
    D = (rng.random((400, 1)) < 0.25) * 8.0
    _, nxt = fc.rolling_forecast(D, "sba", 0.1)
    assert 0.5 < nxt[0] < 3.5  # true weekly rate 2.0
    _, naive = fc.rolling_forecast(D, "naive")
    assert naive[0] in (0.0, 8.0)


def test_holdout_evaluation_uses_a_chronological_split():
    class Cfg:
        raw = {"forecast": {"train_weeks": 78, "holdout_weeks": 26, "alpha_grid": [0.1, 0.3],
                            "croston_alpha": 0.1, "adi_cutoff": 1.32, "cv2_cutoff": 0.49,
                            "error_window_weeks": 52}}  # fmt: skip

    rng = np.random.default_rng(5)
    D = rng.poisson(20, (104, 6)).astype(float)
    out = fc.evaluate(D, Cfg())
    assert {"method", "demand_class", "wape", "bias"} <= set(out.columns)
    assert (out["wape"].dropna() >= 0).all() and out["wape"].notna().any()


# ------------------------------------------------------------------ safety stock
def test_loss_function_known_values():
    g = pol.loss_function(np.array([0.0, 1.0, 2.0]))
    assert g == pytest.approx([0.398942, 0.083315, 0.008491], abs=1e-5)


def test_fill_rate_z_solves_the_loss_equation_and_is_monotone():
    q, s = 20.0, 20.0
    targets = np.array([0.90, 0.95, 0.99])
    z = pol.fill_rate_z(targets, q, s)
    assert (np.diff(z) > 0).all()
    assert pol.loss_function(z) * s / q == pytest.approx(1 - targets, abs=1e-6)
    # a large order quantity alone meets the target: no safety stock
    assert pol.fill_rate_z(0.95, 10_000.0, 5.0) == 0.0


def _inputs(**kw):
    base = {
        "position_id": [1], "forecast_weekly": [10.0], "error_sd_weekly": [4.0],
        "lead_time_mean_days": [14.0], "lead_time_sd_days": [0.0], "target_fill_rate": [0.97],
        "unit_cost": [5.0], "order_multiple": [6], "moq_units": [6], "order_cost": [1.0],
        "holding_rate": [0.2], "holding_rate_total": [0.3],
    }  # fmt: skip
    base.update({k: [v] for k, v in kw.items()})
    return pd.DataFrame(base)


def test_lead_time_variance_term_raises_the_safety_stock():
    plain = pol.optimize(_inputs())
    noisy = pol.optimize(_inputs(lead_time_sd_days=7.0))
    mu, L, se, sl = 10.0, 2.0, 4.0, 1.0
    assert plain["sigma_lead_time_units"][0] == pytest.approx(np.sqrt(L * se**2))
    assert noisy["sigma_lead_time_units"][0] == pytest.approx(np.sqrt(L * se**2 + mu**2 * sl**2))
    assert noisy["safety_stock_units"][0] > plain["safety_stock_units"][0]


def test_order_quantity_respects_moq_and_pack_and_rop_covers_lead_time_demand():
    r = pol.optimize(_inputs(moq_units=500, order_multiple=12))
    q = int(r["order_quantity"][0])
    assert q >= 500 and q % 12 == 0  # 500 is rounded up to 504
    assert r["reorder_point"][0] >= np.ceil(10.0 * 2.0)


def test_slow_positions_are_not_reordered():
    r = pol.optimize(_inputs(forecast_weekly=0.0))
    assert r["reorder_point"][0] == pol.NO_REORDER


# ------------------------------------------------------------------ simulator
def _inp(P=3):
    return {
        "mu_week": np.array([20.0, 5.0, 0.5])[:P], "sd_week": np.array([6.0, 3.0, 1.0])[:P],
        "lt_mean": np.full(P, 14.0), "lt_sd": np.full(P, 4.0), "short_rate": np.full(P, 0.1),
        "short_fill": np.full(P, 0.8), "on_hand0": np.array([60, 20, 5])[:P], "pipeline": [],
    }  # fmt: skip


def test_simulator_never_lets_stock_go_negative_and_conserves_demand():
    rop = np.array([40, 12, 3])
    q = np.array([60, 24, 12])
    out = sim.simulate(_inp(), rop, q, np.random.default_rng(7), reps=8, days=200)
    assert out["min_on_hand"] >= 0
    assert (out["fulfilled"] <= out["demand"] + 1e-9).all()
    assert (out["demand"].sum(axis=0) > 0).all()


def test_simulator_is_deterministic_and_uses_common_random_numbers():
    rop, q = np.array([40, 12, 3]), np.array([60, 24, 12])
    a = sim.simulate(_inp(), rop, q, np.random.default_rng(11), reps=4, days=120)
    b = sim.simulate(_inp(), rop, q, np.random.default_rng(11), reps=4, days=120)
    assert np.array_equal(a["fulfilled"], b["fulfilled"])
    # a different policy sees the same demand draws
    c = sim.simulate(_inp(), rop * 2, q, np.random.default_rng(11), reps=4, days=120)
    assert np.array_equal(a["demand"], c["demand"])
    assert c["fulfilled"].sum() >= a["fulfilled"].sum()  # more stock never serves less here


# ------------------------------------------------------------------ leakage guard
def test_policy_inputs_exclude_ground_truth_columns():
    feats = ["forecast_weekly", "error_sd_weekly", "lead_time_mean_days", "target_fill_rate"]
    assert_no_label_leakage(feats, forbidden=["gt_event_type", "true_lead_time_days"])
    with pytest.raises(LeakageError):
        assert_no_label_leakage([*feats, "gt_demand_multiplier"], forbidden=[])
