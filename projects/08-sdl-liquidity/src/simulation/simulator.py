"""Monte Carlo simulation of the next 13 weeks of cash (docs/assumptions.md lists every assumption).

One replication draws, from a named random stream, the payment day of every open receivable and
payable (conditional on not having been paid yet, from the empirical delay distributions of
`forecast.py`), a common collection-speed shock, which of the largest customers turns slow, the
weekly invoicing noise, the operating-expense noise and capex surprises. Parameters of a stress
scenario or a lever only move the outcome of those draws, never how many are drawn, so replication i
of every scenario shares its random numbers (common random numbers) and differences between
scenarios are paired.

Output is the weekly closing cash before any revolver draw. It is a simulation under stated
assumptions (data_origin = scenario), not a forecast and not a validated risk probability.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent


def _sibling(name: str, rel: str):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, HERE.parent / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


fc = _sibling("sdl_liquidity_forecast", "analytics/forecast.py")
H = fc.H

# Every knob a scenario or a lever may move; the defaults reproduce the baseline behaviour.
BASE_PARAMS = {
    "delay_shift_days": 0.0,  # every customer pays this many days later
    "top_n_slip": 0,  # the largest customers by open receivables ...
    "top_slip_days": 0.0,  # ... pay this many days later
    "revenue_shock": 0.0,  # invoicing after the origin changes by this share
    "supplier_squeeze_days": 0.0,  # suppliers are paid this many days earlier
    "payables_stretch_days": 0.0,  # the company pays suppliers this many days later
    "collections_speedup": 0.0,  # share of the customer delay removed
    "collections_discount": 0.0,  # early-payment discount on the invoices that are sped up
    "defer_capex": 0.0,  # share of capex (run-rate and surprises) pushed past the horizon
}


def business_week(t: np.ndarray) -> np.ndarray:
    """Week (0-based) of a payment `t` days after the origin Monday; weekends move to Monday."""
    t = np.maximum(np.asarray(t, dtype=float), 0.0)
    ti = np.floor(t).astype(
        np.int64
    )  # the day number; the analytic weekly bins use the same convention
    dow = ti % 7
    ti = ti + np.where(dow == 5, 2, np.where(dow == 6, 1, 0))
    return ti // 7


class Simulator:
    def __init__(self, st, cfg) -> None:
        self.st = st
        self.sc = cfg.raw["scenario"]
        n_cust = len(st.prep.cust_seg)
        by_cust = np.bincount(st.open_cust, weights=st.open_amt, minlength=n_cust)
        self.rank = np.argsort(-by_cust, kind="stable")
        self.slow_pool = self.rank[: self.sc["slow_customer_top_n"]]
        self.exp = fc.expected_components(st)
        self.min_cash = st.prep.min_cash
        self.fixed = st.fixed.to_numpy(dtype=float)  # payroll, opex, capex, debt
        self.cap = st.prep.cfg.raw["forecast"]["capex_window_weeks"]
        self.capex_week = float(self.fixed[0, 2])
        self.n_open, self.n_pay = len(st.open_amt), len(st.pay_amt)
        self.seg_idx = [np.flatnonzero(st.open_seg == g) for g in range(st.prep.n_seg)]

    def simulate(self, params: dict, rng: np.random.Generator) -> dict:
        st, sc, p = self.st, self.sc, params
        # ---- every random number is drawn here, in a fixed order and count
        u_open = rng.random(self.n_open)
        u_pay = rng.random(self.n_pay)
        g = rng.normal(0.0, sc["global_delay_sd_days"])
        slow = rng.random(len(self.slow_pool)) < sc["slow_customer_probability"]
        slow_days = rng.uniform(*sc["slow_customer_extra_days"], len(self.slow_pool))
        vol = rng.normal(0.0, sc["invoicing_noise_sd"], (2, H))
        opex_noise = rng.normal(0.0, sc["opex_noise_sd"])
        surprise = rng.random(H) < sc["capex_surprise_probability"]

        # ---- per-customer extra delay (days)
        extra_c = np.zeros(len(st.prep.cust_seg))
        extra_c[self.slow_pool[slow]] += slow_days[slow]
        if p["top_n_slip"] > 0:
            extra_c[self.rank[: int(p["top_n_slip"])]] += p["top_slip_days"]
        common = p["delay_shift_days"] + g

        # ---- open receivables
        t = np.full(self.n_open, np.inf)
        keep = np.zeros(self.n_open, dtype=bool)
        x_pos = np.zeros(self.n_open, dtype=bool)
        for gi, idx in enumerate(self.seg_idx):
            if not len(idx):
                continue
            e = st.seg_emp[gi]
            lat, m = st.open_late[idx], st.open_mean[idx]
            f_lo = e.cdf_lt(lat - 2 - m)
            r = e.sample(f_lo + u_open[idx] * (1.0 - f_lo))
            x = r + m
            ok = (r < fc.INF / 2) & (
                f_lo < 1.0 - 1e-12
            )  # overdue beyond any observed delay: never paid, as in the analytic pmf
            xs = np.where(x > 0, x * (1.0 - p["collections_speedup"]), x)
            t[idx] = np.where(ok, xs - lat + common + extra_c[st.open_cust[idx]], np.inf)
            keep[idx] = ok
            x_pos[idx] = x > 0
        wk = np.full(self.n_open, H, dtype=np.int64)
        wk[keep] = business_week(t[keep])
        amt = st.open_amt * np.where(
            x_pos & (p["collections_speedup"] > 0), 1.0 - p["collections_discount"], 1.0
        )
        in_h = wk < H
        rec_open = np.bincount(wk[in_h], weights=amt[in_h], minlength=H)[:H]
        # ---- future invoices: weekly volume with noise, collected after the empirical lag
        slip_share = (
            float(st.customer_weight[self.rank[: int(p["top_n_slip"])]].sum())
            if p["top_n_slip"]
            else 0.0
        )
        shift_c = (
            common + p["top_slip_days"] * slip_share + float((st.customer_weight * extra_c).sum())
        )
        shift_c -= (
            p["collections_speedup"] * 12.0 * st.late_share
        )  # a share of a typical 12-day delay
        v = (
            st.v_rec
            * (1.0 + p["revenue_shock"])
            * np.exp(vol[0] - sc["invoicing_noise_sd"] ** 2 / 2)
        )
        disc = 1.0 - (
            p["collections_discount"] * st.late_share if p["collections_speedup"] > 0 else 0.0
        )
        rec_future = disc * (v[:, None] * fc.cohort_matrix(st.rec_lag, shift_c)).sum(axis=0)
        # ---- payables
        pay_open = np.zeros(H)
        if self.n_pay:
            e = st.pay_emp
            f_lo = e.cdf_lt(st.pay_late - 2)
            xp = e.sample(f_lo + u_pay * (1.0 - f_lo))
            tp = (
                np.where(xp < fc.INF / 2, xp - st.pay_late, 0.0)
                - p["supplier_squeeze_days"]
                + p["payables_stretch_days"]
            )
            wp = business_week(tp)
            wp = np.where(f_lo >= 1.0 - 1e-12, 0, wp)
            ok = wp < H
            pay_open = np.bincount(wp[ok], weights=st.pay_amt[ok], minlength=H)[:H]
        vp = st.v_pay * np.exp(vol[1] - sc["invoicing_noise_sd"] ** 2 / 2)
        pay_future = (
            vp[:, None]
            * fc.cohort_matrix(st.pay_lag, -p["supplier_squeeze_days"] + p["payables_stretch_days"])
        ).sum(axis=0)
        # ---- fixed items and their noise
        payroll, opex, capex, debt = (self.fixed[:, k] for k in range(4))
        opex = opex * (1.0 + opex_noise)
        capex = (capex + surprise * sc["capex_surprise_weeks_of_capex"] * self.capex_week) * (
            1.0 - p["defer_capex"]
        )
        receipts = rec_open + rec_future
        disb = pay_open + pay_future + payroll + opex + capex + debt
        closing = st.opening + np.cumsum(receipts - disb)
        return {"closing": closing, "receipts": float(receipts.sum()), "net": receipts - disb}

    def expected(self, params: dict | None = None) -> np.ndarray:
        """Weekly closing cash of the noise-free ledger model, for a cross-check against the mean of the draws."""
        e = self.exp
        net = e["receipts"] - e[
            ["supplier_payments", "payroll", "operating_expenses", "capex", "debt_service"]
        ].sum(axis=1)
        return self.st.opening + np.cumsum(net.to_numpy())
