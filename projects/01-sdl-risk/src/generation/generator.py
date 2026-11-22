"""SDL Risk synthetic dataset generator (raw tables and ground truth).

Causal chain (see docs/data_dictionary.md): a hidden per-supplier propensity, correlated with
country and category tier, drives delivery lateness, rejects, audit outcomes, finding rate and
severity, due diligence ratings and remediation speed. A subset of suppliers deteriorates
gradually. The curated risk_assessment / risk_reason tables are NOT produced here; they are
derived later from these raw tables with the approved score model.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from faker import Faker

from sdl.synthetic_core import (
    AnomalyKind,
    DatasetGenerator,
    GenerationContext,
    GenerationResult,
    build_calendar,
    inject_point,
    seasonal_index,
)

CATEGORIES = (
    "Raw materials",
    "Electronic components",
    "Packaging",
    "Logistics services",
    "IT services",
    "MRO supplies",
    "Chemicals",
    "Textiles",
    "Machined parts",
    "Facility services",
    "Professional services",
    "Energy",
)
FINDING_CATEGORIES = (
    "labor",
    "environmental",
    "anti_corruption",
    "data_protection",
    "quality_system",
    "safety",
)
SEVERITIES = np.array(["critical", "high", "medium", "low"])
WINDOW_DAYS = {"critical": 30, "high": 60, "medium": 90, "low": 120}
AUDIT_OUTCOMES = np.array(["pass", "minor", "major", "critical"])
# severity mix of audit-sourced findings by audit outcome (rows: minor, major, critical)
AUDIT_SEVERITY_MIX = {
    "minor": [0.0, 0.05, 0.35, 0.60],
    "major": [0.02, 0.28, 0.47, 0.23],
    "critical": [0.20, 0.45, 0.30, 0.05],
}
AUDIT_FINDING_COUNT = {"minor": (1, 1), "major": (1, 3), "critical": (2, 4)}
N_COUNTRIES = 20
# Share of findings that are never closed = BASE + SLOPE * propensity^1.3. An earlier setting
# (0.04, 0.35, about 15% overall) let open backlogs grow without limit, so scores drifted upward
# even for suppliers whose behaviour did not change. Keep it small so backlogs reach a steady state.
NEVER_CLOSE_BASE = 0.01
NEVER_CLOSE_SLOPE = 0.08


def _pick(rng: np.random.Generator, probs: np.ndarray) -> np.ndarray:
    """Row-wise categorical draw: returns column index per row for a row-normalised matrix."""
    cum = np.cumsum(probs / probs.sum(axis=1, keepdims=True), axis=1)
    return np.minimum((rng.random(len(probs))[:, None] > cum).sum(axis=1), probs.shape[1] - 1)


def _days(arr) -> pd.TimedeltaIndex:
    return pd.to_timedelta(np.asarray(arr, dtype=float), unit="D")


class RiskGenerator(DatasetGenerator):
    project = "01-sdl-risk"

    # ------------------------------------------------------------------ public
    def generate(self, ctx: GenerationContext) -> GenerationResult:
        cfg = ctx.config
        self.seeds = ctx.seeds
        self.start = pd.Timestamp(cfg.start_date)
        self.end = pd.Timestamp(cfg.end_date)
        ent = cfg.raw.get("entities_demo", {})
        an = cfg.raw.get("anomalies", {})
        self.point_rate = float(an.get("point_rate", 0.002))
        self.n_sup = cfg.count(ent.get("suppliers", 2000))
        self.n_dd = cfg.count(ent.get("due_diligence_assessments", 15000))
        self.n_find = cfg.count(ent.get("compliance_findings", 8000))
        self.n_po = cfg.count(ent.get("purchase_orders", 100000))
        self.n_audit = cfg.count(ent.get("audit_events", 5000))
        self.calendar = build_calendar(cfg.start_date, cfg.end_date)
        self.gt_rows: list[pd.DataFrame] = []
        # burn-in: audits, findings and actions also exist for N months BEFORE the window, so the
        # window does not start with an empty backlog (POs and monthly performance stay in-window)
        self.burn_months = int(cfg.raw.get("generation", {}).get("burn_in_months", 0))
        self.burn_start = self.start - pd.DateOffset(months=self.burn_months)
        win_months = (self.end.year - self.start.year) * 12 + self.end.month - self.start.month + 1
        ratio = self.burn_months / win_months
        self.n_audit_burn = round(self.n_audit * ratio)
        self.n_find_burn = round(self.n_find * ratio)

        countries, categories = self._dimensions()
        suppliers, profile = self._suppliers(countries, categories)
        locations = self._locations(suppliers)
        dd = self._due_diligence()
        # onboarding precedes the first assessment and the start of every generated event
        first_due = dd.groupby("supplier_id")["due_date"].min()
        rng = self.seeds.rng("risk.onboard")
        offs = rng.integers(30, 121, len(suppliers))
        base = suppliers["supplier_id"].map(first_due).fillna(self.start)
        base = base.clip(upper=self.burn_start)
        suppliers["onboarded_date"] = (base - _days(offs)).dt.normalize()
        audits = self._audits()
        findings = self._findings(audits, dd)
        actions = self._actions(findings)
        po = self._purchase_orders()
        perf = self._performance(po)

        tables = {
            "dim_calendar": self.calendar,
            "dim_country_risk": countries,
            "dim_category_risk": categories,
            "supplier": suppliers,
            "supplier_location": locations,
            "due_diligence_assessment": dd,
            "audit_event": audits,
            "compliance_finding": findings,
            "corrective_action": actions,
            "purchase_order": po,
            "supplier_performance": perf,
        }
        gt_anom = (
            pd.concat(self.gt_rows, ignore_index=True)
            if self.gt_rows
            else pd.DataFrame(columns=["table_name", "row_key", "anomaly_kind", "note"])
        )
        return GenerationResult(
            tables=tables,
            ground_truth={"gt_supplier_profile": profile, "gt_injected_anomaly": gt_anom},
        )

    # ----------------------------------------------------------------- helpers
    def _propensity(self, idx: np.ndarray, when) -> np.ndarray:
        """Time-varying risk propensity: latent value plus gradual deterioration."""
        span = max((self.end - self.start).days, 1)
        ramp_from = 150
        t = np.asarray((pd.DatetimeIndex(when) - self.start).days, dtype=float)
        ramp = np.clip((t - ramp_from) / max(span - ramp_from, 1), 0.0, 1.0)
        return np.clip(self.latent[idx] + self.det[idx] * 0.35 * ramp, 0.0, 1.0)

    def _random_days(self, rng, n: int, lo=None, hi=None, weekday_weighted: bool = True):
        days = pd.date_range(self.start if lo is None else lo, self.end if hi is None else hi)
        w = np.where(days.day_of_week >= 5, 0.15, 1.0) if weekday_weighted else np.ones(len(days))
        return days[rng.choice(len(days), size=n, p=w / w.sum())]

    # -------------------------------------------------------------- dimensions
    def _dimensions(self) -> tuple[pd.DataFrame, pd.DataFrame]:
        rng = self.seeds.rng("risk.dims")
        c_tier = rng.choice([1, 2, 3, 4], size=N_COUNTRIES, p=[0.35, 0.35, 0.20, 0.10])
        countries = pd.DataFrame(
            {
                "country_code": [f"CT{i:02d}" for i in range(1, N_COUNTRIES + 1)],
                # generic placeholder names; the dataset-level synthetic notice covers labelling
                "country_name": [f"Country {i:02d}" for i in range(1, N_COUNTRIES + 1)],
                "risk_tier": c_tier,
            }
        )
        k_tier = rng.choice([1, 2, 3, 4], size=len(CATEGORIES), p=[0.30, 0.35, 0.25, 0.10])
        categories = pd.DataFrame(
            {
                "category_code": [f"CAT{i:02d}" for i in range(1, len(CATEGORIES) + 1)],
                "category_name": list(CATEGORIES),
                "risk_tier": k_tier,
            }
        )
        return countries, categories

    # --------------------------------------------------------------- suppliers
    def _suppliers(self, countries, categories) -> tuple[pd.DataFrame, pd.DataFrame]:
        rng = self.seeds.rng("risk.suppliers")
        n = self.n_sup
        ci = rng.integers(0, len(countries), n)
        ki = rng.integers(0, len(categories), n)
        ct, kt = countries["risk_tier"].to_numpy()[ci], categories["risk_tier"].to_numpy()[ki]
        latent = np.clip(0.75 * rng.beta(2, 5, n) + 0.05 * (ct - 1) + 0.04 * (kt - 1), 0, 1)
        det = np.zeros(n)
        eligible = np.flatnonzero(latent < 0.5)
        n_det = min(len(eligible), round(0.08 * n))
        if n_det:
            det[rng.choice(eligible, size=n_det, replace=False)] = 1.0
        self.latent, self.det = latent, det
        self.size_w = rng.lognormal(0.0, 1.0, n)
        crit = rng.choice(["critical", "important", "standard"], size=n, p=[0.10, 0.25, 0.65])
        self.crit = crit
        fake = Faker()
        fake.seed_instance(self.seeds.child_seed("risk.faker") % (2**32))
        profile_label = np.select(
            [det == 1, latent < 0.15, latent < 0.30, latent < 0.50],
            ["deteriorating", "reliable", "average", "weak"],
            default="troubled",
        )
        sup = pd.DataFrame(
            {
                "supplier_id": np.arange(1, n + 1),
                "supplier_name": [fake.company() for _ in range(n)],
                "country_code": countries["country_code"].to_numpy()[ci],
                "category_code": categories["category_code"].to_numpy()[ki],
                "criticality_tier": crit,
                "onboarded_date": pd.NaT,
                "status": rng.choice(["active", "inactive"], size=n, p=[0.95, 0.05]),
            }
        )
        profile = pd.DataFrame(
            {
                "supplier_id": sup["supplier_id"],
                "latent_risk_propensity": latent.round(6),
                "risk_profile": profile_label,
            }
        )
        return sup, profile

    def _locations(self, sup: pd.DataFrame) -> pd.DataFrame:
        rng = self.seeds.rng("risk.locations")
        fake = Faker()
        fake.seed_instance(self.seeds.child_seed("risk.faker.city") % (2**32))
        n = len(sup)
        extra = rng.poisson(0.6, n)
        sid = np.concatenate([sup["supplier_id"].to_numpy(), np.repeat(sup["supplier_id"], extra)])
        home = np.concatenate(
            [sup["country_code"].to_numpy(), np.repeat(sup["country_code"], extra)]
        )
        is_hq = np.arange(len(sid)) < n
        other = rng.random(len(sid)) > 0.8
        codes = np.array([f"CT{i:02d}" for i in range(1, N_COUNTRIES + 1)])
        country = np.where(other & ~is_hq, rng.choice(codes, len(sid)), home)
        kind = np.where(is_hq, "headquarters", rng.choice(["plant", "warehouse"], len(sid)))
        loc = pd.DataFrame(
            {
                "supplier_id": sid,
                "country_code": country,
                "city": [fake.city() for _ in range(len(sid))],
                "location_type": kind,
            }
        ).sort_values(["supplier_id", "location_type"], kind="stable", ignore_index=True)
        loc.insert(0, "location_id", np.arange(1, len(loc) + 1))
        return loc

    # ---------------------------------------------------------- due diligence
    def _due_diligence(self) -> pd.DataFrame:
        rng = self.seeds.rng("risk.dd")
        n = self.n_sup
        never = np.zeros(n, bool)
        n_never = round(0.03 * n)
        if n_never:
            never[rng.choice(n, size=n_never, replace=False)] = True
        others = np.flatnonzero(~never)
        k = np.zeros(n, int)
        k[never] = 1
        remaining = max(self.n_dd - n_never, len(others))
        k[others] = remaining // len(others)
        extra = remaining - k[others].sum()
        if extra > 0:
            k[rng.choice(others, size=extra, replace=False)] += 1
        sid = np.repeat(np.arange(n), k)
        cycle = np.concatenate([np.arange(c) for c in k])
        last_due = self.end - _days(rng.integers(0, 366, n))
        due = last_due[sid] - _days(cycle * 365)
        due = pd.DatetimeIndex(
            np.where(never[sid], self.end - _days(rng.integers(0, 200, n))[sid], due)
        )
        p_due = self._propensity(sid, due)
        late = rng.random(len(sid)) < 0.05 + 0.40 * p_due
        delay = np.where(late, rng.integers(10, 200, len(sid)), rng.integers(-20, 11, len(sid)))
        completed = pd.DatetimeIndex(due + _days(delay))
        open_ = never[sid] | (completed > self.end)
        p_c = self._propensity(sid, completed.where(~open_, due))
        w = np.column_stack(
            [np.ones(len(sid)), 0.25 + 0.5 * p_c, 0.02 + 1.2 * p_c**2]  # low, medium, high
        )
        rating = np.array(["low", "medium", "high"])[_pick(rng, w)]
        p_cond = np.select([rating == "high", rating == "medium"], [0.8, 0.25], default=0.03)
        outcome = np.where(rng.random(len(sid)) < p_cond, "conditional", "approved")
        df = pd.DataFrame(
            {
                "supplier_id": sid + 1,
                "due_date": due,
                "completed_date": completed.where(~open_, pd.NaT),
                "expiry_date": (completed + _days(365)).where(~open_, pd.NaT),
                "outcome": pd.Series(np.where(open_, None, outcome), dtype=object),
                "risk_rating": pd.Series(np.where(open_, None, rating), dtype=object),
            }
        )
        df = df.sort_values(["due_date", "supplier_id"], kind="stable", ignore_index=True)
        df.insert(0, "assessment_id", np.arange(1, len(df) + 1))
        return df

    # ------------------------------------------------------------------ audits
    def _audits(self) -> pd.DataFrame:
        batches = []
        if self.burn_months > 0 and self.n_audit_burn > 0:
            batches.append(
                self._audit_batch(
                    self.seeds.rng("risk.audits.burn"),
                    self.n_audit_burn,
                    self.burn_start,
                    self.start - pd.Timedelta(days=1),
                )
            )
        batches.append(
            self._audit_batch(self.seeds.rng("risk.audits"), self.n_audit, self.start, self.end)
        )
        df = pd.concat(batches, ignore_index=True)
        df = df.sort_values(["audit_date", "supplier_id"], kind="stable", ignore_index=True)
        df.insert(0, "audit_id", np.arange(1, len(df) + 1))
        return df

    def _audit_batch(self, rng, n: int, lo, hi) -> pd.DataFrame:
        bonus = np.select([self.crit == "critical", self.crit == "important"], [3.0, 1.5], 1.0)
        w = bonus * (0.5 + self.latent)
        sid = rng.choice(self.n_sup, size=n, p=w / w.sum())
        dates = self._random_days(rng, n, lo, hi)
        x = self._propensity(sid, dates)
        probs = np.column_stack(
            [  # pass, minor, major, critical
                np.maximum(0.05, 1.3 - 1.2 * x),
                0.40 + 0.40 * x,
                0.08 + 0.50 * x,
                0.01 + 0.40 * x**2,
            ]
        )
        outcome = AUDIT_OUTCOMES[_pick(rng, probs)]
        df = pd.DataFrame(
            {
                "supplier_id": sid + 1,
                "audit_date": dates,
                "audit_type": rng.choice(
                    ["onsite", "remote", "certification"], n, p=[0.5, 0.3, 0.2]
                ),
                "outcome": outcome,
            }
        )
        return df

    # ---------------------------------------------------------------- findings
    def _findings(self, audits: pd.DataFrame, dd: pd.DataFrame) -> pd.DataFrame:
        batches = []
        if self.burn_months > 0 and self.n_find_burn > 0:
            lo, hi = self.burn_start, self.start - pd.Timedelta(days=1)
            sub = audits[(audits["audit_date"] >= lo) & (audits["audit_date"] <= hi)]
            rng_b = self.seeds.rng("risk.findings.burn")
            batches.append(self._finding_events(rng_b, sub, dd, lo, hi, self.n_find_burn, False))
        sub = audits[audits["audit_date"] >= self.start]
        rng_w = self.seeds.rng("risk.findings")
        batches.append(
            self._finding_events(rng_w, sub, dd, self.start, self.end, self.n_find, True)
        )
        return self._finish_findings(
            pd.concat(batches, ignore_index=True), self.seeds.rng("risk.findings.attrs")
        )

    def _finding_events(self, rng, audits, dd, lo, hi, n_target: int, in_window: bool):
        """Raw finding events for one period: audit-sourced, due-diligence-sourced, monitoring."""
        parts: list[pd.DataFrame] = []

        # 1) audit-sourced: count and severity follow the audit outcome
        a = audits[audits["outcome"] != "pass"]
        counts = np.array(
            [
                rng.integers(AUDIT_FINDING_COUNT[o][0], AUDIT_FINDING_COUNT[o][1] + 1)
                for o in a["outcome"]
            ],
            dtype=int,
        )
        rep = a.loc[a.index.repeat(counts)]
        sev_idx = np.zeros(len(rep), int)
        for o, mix in AUDIT_SEVERITY_MIX.items():
            m = (rep["outcome"] == o).to_numpy()
            if m.any():
                sev_idx[m] = _pick(rng, np.tile(mix, (int(m.sum()), 1)))
        audit_f = pd.DataFrame(
            {
                "supplier_id": rep["supplier_id"].to_numpy(),
                "audit_id": rep["audit_id"].to_numpy(),
                "source": "audit",
                "severity": SEVERITIES[sev_idx],
                "identified_date": rep["audit_date"].to_numpy(),
                "burst": False,
            }
        )
        if len(audit_f) > n_target:
            audit_f = audit_f.iloc[np.sort(rng.choice(len(audit_f), n_target, replace=False))]
        parts.append(audit_f)
        remaining = max(n_target - len(audit_f), 0)

        # 2) due-diligence-sourced: raised at completion of medium/high rated assessments
        elig = dd[
            dd["risk_rating"].isin(["medium", "high"])
            & dd["completed_date"].notna()
            & (dd["completed_date"] >= lo)
            & (dd["completed_date"] <= hi)
        ]
        n_dd_f = min(len(elig), round(0.35 * remaining))
        if n_dd_f:
            wgt = np.where(elig["risk_rating"] == "high", 3.0, 1.0)
            pick = elig.iloc[rng.choice(len(elig), n_dd_f, replace=False, p=wgt / wgt.sum())]
            p_sev = self._propensity(
                pick["supplier_id"].to_numpy() - 1, pd.DatetimeIndex(pick["completed_date"])
            )
            parts.append(self._monitoring_like(rng, pick, p_sev, "due_diligence"))
        remaining -= n_dd_f

        # 3) monitoring bursts (collective anomaly), then ordinary monitoring findings
        n_burst = max(1, round(0.005 * self.n_sup)) if in_window and remaining >= 5 else 0
        burst_rows = []
        span = max((hi - lo).days - 30, 1)
        for _ in range(n_burst):
            s = int(rng.integers(0, self.n_sup))
            d0 = lo + _days([int(rng.integers(0, span))])[0]
            for _j in range(5):
                burst_rows.append(
                    (
                        s + 1,
                        d0 + pd.Timedelta(days=int(rng.integers(0, 21))),
                        rng.choice(["high", "medium"]),
                    )
                )
        if burst_rows:
            parts.append(
                pd.DataFrame(
                    {
                        "supplier_id": [r[0] for r in burst_rows],
                        "audit_id": pd.NA,
                        "source": "monitoring",
                        "severity": [r[2] for r in burst_rows],
                        "identified_date": pd.DatetimeIndex([r[1] for r in burst_rows]),
                        "burst": True,
                    }
                )
            )
        remaining -= len(burst_rows)
        if remaining > 0:
            w = (0.05 + self.latent**1.5) * self.size_w**0.3
            sid = rng.choice(self.n_sup, remaining, p=w / w.sum())
            skew = np.where((self.det[sid] > 0) & in_window, 0.5, 1.0)
            u = rng.random(remaining) ** skew
            when = lo + _days(np.floor(u * (hi - lo).days))
            p = self._propensity(sid, when)
            sevw = np.column_stack(
                [0.02 + 0.12 * p, 0.10 + 0.30 * p, np.full(remaining, 0.40), 0.40 - 0.2 * p]
            )
            parts.append(
                pd.DataFrame(
                    {
                        "supplier_id": sid + 1,
                        "audit_id": pd.NA,
                        "source": "monitoring",
                        "severity": SEVERITIES[_pick(rng, sevw)],
                        "identified_date": when,
                        "burst": False,
                    }
                )
            )

        return pd.concat(parts, ignore_index=True)

    def _finish_findings(self, f: pd.DataFrame, rng) -> pd.DataFrame:
        """Order, number and complete finding events (category, due date, closure)."""
        f["audit_id"] = f["audit_id"].astype("Int64")
        f["identified_date"] = pd.to_datetime(f["identified_date"])
        f = f.sort_values(["identified_date", "supplier_id"], kind="stable", ignore_index=True)
        n = len(f)
        f["finding_category"] = rng.choice(FINDING_CATEGORIES, n)
        window = f["severity"].map(WINDOW_DAYS).to_numpy()
        f["due_date"] = f["identified_date"] + _days(window)
        p = self._propensity(
            f["supplier_id"].to_numpy() - 1, pd.DatetimeIndex(f["identified_date"])
        )
        close_days = np.maximum(
            1, np.ceil(window * rng.lognormal(np.log(0.75 * (1 + 1.6 * p)), 0.5))
        )
        never = rng.random(n) < NEVER_CLOSE_BASE + NEVER_CLOSE_SLOPE * p**1.3
        closed = f["identified_date"] + _days(close_days)
        f["closed_date"] = closed.where(~never & (closed <= self.end), pd.NaT)
        f.insert(0, "finding_id", np.arange(1, n + 1))
        burst = f[f["burst"]]
        if len(burst):
            self.gt_rows.append(
                pd.DataFrame(
                    {
                        "table_name": "compliance_finding",
                        "row_key": burst["finding_id"].astype(str).to_numpy(),
                        "anomaly_kind": AnomalyKind.COLLECTIVE.value,
                        "note": "burst of findings within 21 days",
                    }
                )
            )
        f = f.drop(columns="burst")
        return f[
            [
                "finding_id", "supplier_id", "audit_id", "source", "severity", "finding_category",
                "identified_date", "due_date", "closed_date",
            ]
        ]  # fmt: skip

    def _monitoring_like(self, rng, pick: pd.DataFrame, p: np.ndarray, source: str) -> pd.DataFrame:
        sevw = np.column_stack(
            [0.02 + 0.12 * p, 0.10 + 0.30 * p, np.full(len(p), 0.40), 0.40 - 0.2 * p]
        )
        return pd.DataFrame(
            {
                "supplier_id": pick["supplier_id"].to_numpy(),
                "audit_id": pd.NA,
                "source": source,
                "severity": SEVERITIES[_pick(rng, sevw)],
                "identified_date": pd.DatetimeIndex(pick["completed_date"]),
                "burst": False,
            }
        )

    # --------------------------------------------------------------- actions
    def _actions(self, f: pd.DataFrame) -> pd.DataFrame:
        rng = self.seeds.rng("risk.actions")
        n_act = 1 + (
            (f["severity"].isin(["critical", "high"])) & (rng.random(len(f)) < 0.3)
        ).astype(int)
        rep = f.loc[f.index.repeat(n_act.to_numpy())].reset_index(drop=True)
        first = (rep["finding_id"] != rep["finding_id"].shift()).to_numpy()
        m = len(rep)
        window = rep["severity"].map(WINDOW_DAYS).to_numpy()
        closed_f = rep["closed_date"]
        close_gap = (closed_f - rep["identified_date"]).dt.days.fillna(10**6).to_numpy()
        offset = np.minimum(rng.integers(0, 6, m), close_gap).astype(float)
        opened = (rep["identified_date"] + _days(offset)).clip(upper=self.end)
        due = opened + _days(np.maximum(1, np.round(window * 0.9)))
        back = _days(rng.integers(0, 3, m))
        closed = pd.Series(pd.NaT, index=rep.index, dtype="datetime64[us]")
        fin_closed = closed_f.notna().to_numpy()
        cand = np.maximum(closed_f - back, opened)
        closed = pd.Series(np.where(fin_closed, cand, pd.NaT), index=rep.index)
        # on open findings, a first action of a multi-action finding may already be closed
        multi = (rep.groupby("finding_id")["finding_id"].transform("size") > 1).to_numpy()
        early = ~fin_closed & first & multi & (rng.random(m) < 0.5)
        early_close = opened + _days(rng.integers(3, 31, m))
        closed = closed.where(~early | (early_close > self.end), early_close)
        df = pd.DataFrame(
            {
                "finding_id": rep["finding_id"].to_numpy(),
                "opened_date": opened.to_numpy(),
                "due_date": due.to_numpy(),
                "closed_date": pd.to_datetime(closed).to_numpy(),
            }
        )
        df.insert(0, "action_id", np.arange(1, len(df) + 1))
        return df

    # ------------------------------------------------------ purchase orders
    def _purchase_orders(self) -> pd.DataFrame:
        rng = self.seeds.rng("risk.po")
        n = self.n_po
        days = pd.date_range(self.start, self.end, freq="D")
        w = np.where(days.day_of_week >= 5, 0.15, 1.0) * seasonal_index(pd.Series(days), 0.15, 11)
        order = days[rng.choice(len(days), n, p=w / w.sum())]
        sid = rng.choice(self.n_sup, n, p=self.size_w / self.size_w.sum())
        lead = np.clip(np.round(rng.lognormal(np.log(21), 0.4, n)), 3, 90)
        due = order + _days(lead)
        p = self._propensity(sid, order)
        late = rng.random(n) < np.clip(0.01 + 0.25 * p**1.1, 0.01, 0.7)
        delay = np.ceil(rng.exponential(4 * (1 + 2 * p)))
        early = rng.integers(0, 4, n)
        deliv = pd.DatetimeIndex(
            np.where(late, due + _days(delay), np.maximum(order, due - _days(early)))
        )
        gone = (rng.random(n) < 0.015) | (deliv > self.end)
        amount = np.exp(rng.normal(8.0 + 0.3 * np.log(self.size_w[sid]), 0.8, n))
        amount = np.maximum(1.0, (amount * seasonal_index(pd.Series(order), 0.15, 11)).round(2))
        df = pd.DataFrame(
            {
                "supplier_id": sid + 1,
                "order_date": order,
                "due_date": due,
                "delivered_date": deliv.where(~gone, pd.NaT),
                "amount_usd": amount,
            }
        ).sort_values(["order_date", "supplier_id"], kind="stable", ignore_index=True)
        df.insert(0, "po_id", np.arange(1, len(df) + 1))
        return df

    # ----------------------------------------------------------- performance
    def _performance(self, po: pd.DataFrame) -> pd.DataFrame:
        rng = self.seeds.rng("risk.perf")
        months = pd.date_range(self.start.replace(day=1), self.end, freq="MS")
        grid = pd.MultiIndex.from_product(
            [np.arange(1, self.n_sup + 1), months], names=["supplier_id", "month_start"]
        )
        om = po["order_date"].dt.to_period("M").dt.to_timestamp()
        g = po.groupby([po["supplier_id"], om.rename("month_start")])["amount_usd"].agg(
            ["sum", "size"]
        )
        ok = po["delivered_date"].notna()
        dm = po.loc[ok, "delivered_date"].dt.to_period("M").dt.to_timestamp().rename("month_start")
        deliv = po.loc[ok].groupby([po.loc[ok, "supplier_id"], dm]).size()
        on_time = (
            po.loc[ok & (po["delivered_date"] <= po["due_date"])]
            .groupby(
                [
                    po.loc[ok & (po["delivered_date"] <= po["due_date"]), "supplier_id"],
                    po.loc[ok & (po["delivered_date"] <= po["due_date"]), "delivered_date"]
                    .dt.to_period("M")
                    .dt.to_timestamp()
                    .rename("month_start"),
                ]
            )
            .size()
        )
        perf = pd.DataFrame(index=grid)
        perf["spend_usd"] = g["sum"].reindex(grid).fillna(0.0).round(2)
        perf["po_count"] = g["size"].reindex(grid).fillna(0).astype(int)
        perf["delivered_po_count"] = deliv.reindex(grid).fillna(0).astype(int)
        perf["on_time_po_count"] = on_time.reindex(grid).fillna(0).astype(int)
        perf["otd_pct"] = np.where(
            perf["delivered_po_count"] > 0,
            perf["on_time_po_count"] / perf["delivered_po_count"].replace(0, np.nan) * 100,
            np.nan,
        )
        perf = perf.reset_index()
        sidx = perf["supplier_id"].to_numpy() - 1
        p = self._propensity(sidx, pd.DatetimeIndex(perf["month_start"]) + pd.Timedelta(days=14))
        # persistent supplier-specific quality level plus month-to-month noise, so reject rate is
        # related to, but not a near-deterministic function of, the hidden propensity
        sup_level = rng.lognormal(0.0, 0.5, self.n_sup)
        rate = (0.003 + 0.04 * p**1.5) * sup_level[sidx] * rng.lognormal(0.0, 0.4, len(perf))
        rate, labels = inject_point(rate, self.point_rate, 4.0, self.seeds.rng("risk.perf.anom"))
        perf["reject_rate"] = np.clip(rate, 0.0, 1.0).round(6)
        key = (
            perf["supplier_id"].astype(str) + "|" + perf["month_start"].dt.strftime("%Y-%m-%d")
        ).to_numpy()
        hit = labels["is_anomaly"].to_numpy()
        if hit.any():
            self.gt_rows.append(
                pd.DataFrame(
                    {
                        "table_name": "supplier_performance",
                        "row_key": key[hit],
                        "anomaly_kind": AnomalyKind.POINT.value,
                        "note": "reject_rate multiplied by 1 +/- 4",
                    }
                )
            )
        det_rows = (self.det[sidx] > 0) & (
            (pd.DatetimeIndex(perf["month_start"]) - self.start).days.to_numpy() > 150
        )
        if det_rows.any():
            self.gt_rows.append(
                pd.DataFrame(
                    {
                        "table_name": "supplier_performance",
                        "row_key": key[det_rows],
                        "anomaly_kind": AnomalyKind.DETERIORATION.value,
                        "note": "gradual deterioration of a flagged supplier",
                    }
                )
            )
        return perf
