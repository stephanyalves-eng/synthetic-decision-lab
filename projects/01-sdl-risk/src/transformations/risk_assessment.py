"""Curated layer: month-end risk_assessment and risk_reason from the raw tables.

Each (supplier, month-end) row is scored with the approved model using ONLY information dated on
or before that month-end (as-of reconstruction, no look-ahead): events after the date are
ignored, and events that happened but were closed after the date are treated as still open.

Conventions (documented in docs/assumptions.md):
- Open finding: identified <= D and not closed on or before D. Closed-recent: closed within
  the 12 months up to D.
- Due diligence: latest assessment completed <= D. Current while expiry_date >= D, otherwise
  expired (days overdue = D - expiry). No completed assessment = never assessed.
- Audit: latest audit in the 24 months up to D (none = no audit).
- Overdue corrective action: opened <= D, due_date < D, not closed on or before D.
- Operations: trailing 12 monthly performance rows ending in D's month (fewer at the start of
  the data). history_months records how many months were available (warm-up flag).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd

_SCORING = Path(__file__).resolve().parents[1] / "analytics" / "risk_scoring.py"


def load_scoring():
    name = "sdl_risk_scoring"
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, _SCORING)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def month_ends(start: str | pd.Timestamp, end: str | pd.Timestamp) -> pd.DatetimeIndex:
    return pd.date_range(pd.Timestamp(start), pd.Timestamp(end), freq="ME")


def _d64(s: pd.Series) -> np.ndarray:
    return pd.to_datetime(s).to_numpy(dtype="datetime64[D]")


def _by_supplier(df: pd.DataFrame, key: str = "supplier_id") -> dict[int, pd.DataFrame]:
    return {k: g for k, g in df.groupby(key, sort=False)}


def build_risk_assessment(
    tables: dict[str, pd.DataFrame],
    model: dict,
    as_of_dates: pd.DatetimeIndex | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    rs = load_scoring()
    sup = tables["supplier"]
    perf = tables["supplier_performance"]
    if as_of_dates is None:
        m = pd.to_datetime(perf["month_start"])
        as_of_dates = month_ends(m.min(), m.max() + pd.offsets.MonthEnd(0))
    country_tier = tables["dim_country_risk"].set_index("country_code")["risk_tier"]
    category_tier = tables["dim_category_risk"].set_index("category_code")["risk_tier"]

    f = tables["compliance_finding"]
    act = tables["corrective_action"].merge(
        f[["finding_id", "supplier_id"]], on="finding_id", how="left"
    )
    f_by, a_by = _by_supplier(f), _by_supplier(act)
    au_by = _by_supplier(tables["audit_event"])
    dd = tables["due_diligence_assessment"]
    dd = dd[dd["completed_date"].notna()].sort_values("completed_date")
    dd_by = _by_supplier(dd)
    p_by = _by_supplier(perf.sort_values(["supplier_id", "month_start"]))

    ds = np.array(as_of_dates.to_numpy(dtype="datetime64[D]"))
    d12 = np.array(
        [(d - pd.DateOffset(months=12)).to_datetime64() for d in as_of_dates], "datetime64[D]"
    )
    d24 = np.array(
        [(d - pd.DateOffset(months=24)).to_datetime64() for d in as_of_dates], "datetime64[D]"
    )
    empty_f = (np.array([], "datetime64[D]"), np.array([], "datetime64[D]"), np.array([], str))

    ra_rows: list[tuple] = []
    reason_rows: list[tuple] = []
    for r in sup.itertuples(index=False):
        sid = r.supplier_id
        ctier, ktier = int(country_tier[r.country_code]), int(category_tier[r.category_code])
        if sid in f_by:
            g = f_by[sid]
            f_id, f_cl, f_sev = (
                _d64(g["identified_date"]),
                _d64(g["closed_date"]),
                g["severity"].to_numpy(),
            )
        else:
            f_id, f_cl, f_sev = empty_f
        if sid in a_by:
            g = a_by[sid]
            a_op, a_due, a_cl = _d64(g["opened_date"]), _d64(g["due_date"]), _d64(g["closed_date"])
        else:
            a_op = a_due = a_cl = np.array([], "datetime64[D]")
        if sid in au_by:
            g = au_by[sid].sort_values("audit_date")
            au_d, au_o = _d64(g["audit_date"]), g["outcome"].to_numpy()
        else:
            au_d, au_o = np.array([], "datetime64[D]"), np.array([], str)
        if sid in dd_by:
            g = dd_by[sid]
            dd_c, dd_e = _d64(g["completed_date"]), _d64(g["expiry_date"])
            dd_o, dd_r = g["outcome"].to_numpy(), g["risk_rating"].to_numpy()
        else:
            dd_c = dd_e = np.array([], "datetime64[D]")
            dd_o = dd_r = np.array([], object)
        if sid in p_by:
            g = p_by[sid]
            p_m = _d64(g["month_start"])
            p_del, p_ot = g["delivered_po_count"].to_numpy(), g["on_time_po_count"].to_numpy()
            p_rej = g["reject_rate"].to_numpy()
        else:
            p_m = np.array([], "datetime64[D]")
            p_del = p_ot = np.array([], int)
            p_rej = np.array([], float)

        prev_band: str | None = None
        for i, D in enumerate(ds):
            # findings
            seen = f_id <= D
            is_open = seen & (np.isnat(f_cl) | (f_cl > D))
            open_f = tuple(
                (str(s), int(a))
                for s, a in zip(f_sev[is_open], (D - f_id[is_open]).astype(int), strict=True)
            )
            rec = seen & ~np.isnat(f_cl) & (f_cl <= D) & (f_cl >= d12[i])
            closed_recent = tuple(str(s) for s in f_sev[rec])
            # due diligence
            k = int(np.searchsorted(dd_c, D, side="right"))
            if k == 0:
                status, over, rating = "never", 0, None
            else:
                rating = str(dd_r[k - 1])
                if dd_e[k - 1] >= D:
                    status, over = ("approved" if dd_o[k - 1] == "approved" else "conditional"), 0
                else:
                    status, over = "expired", int((D - dd_e[k - 1]).astype(int))
            # audit
            j = int(np.searchsorted(au_d, D, side="right"))
            last_audit = str(au_o[j - 1]) if j > 0 and au_d[j - 1] >= d24[i] else None
            # corrective actions
            n_over = int(((a_op <= D) & (a_due < D) & (np.isnat(a_cl) | (a_cl > D))).sum())
            # operations window: 12 months ending in D's month
            m_end = D.astype("datetime64[M]").astype("datetime64[D]")
            m_start = (D.astype("datetime64[M]") - np.timedelta64(11, "M")).astype("datetime64[D]")
            w = (p_m >= m_start) & (p_m <= m_end)
            hist = int(w.sum())
            dl = int(p_del[w].sum())
            otd = float(p_ot[w].sum() / dl * 100) if dl > 0 else None
            rej = float(p_rej[w].mean()) if hist > 0 else None

            sig = rs.SupplierSignals(
                open_findings=open_f,
                closed_recent_findings=closed_recent,
                dd_status=status,
                dd_days_overdue=over,
                dd_rating=rating,
                last_audit_outcome=last_audit,
                overdue_corrective_actions=n_over,
                otd_pct=otd,
                reject_rate=rej,
                country_tier=ctier,
                category_tier=ktier,
            )
            res = rs.score_supplier(sig, model)
            c = res.contributions
            asof = pd.Timestamp(D)
            # reported band: hysteresis against last month's reported band; band_raw is the plain
            # cut-off band of the same score (the rounded score is what is stored and re-checked)
            score_r = round(res.score, 4)
            band = rs.band_with_hysteresis(score_r, prev_band, model)
            prev_band = band
            ra_rows.append(
                (
                    sid, asof, res.model_version, score_r, band, rs.band_for(score_r, model),
                    round(c["findings"], 4), round(c["due_diligence"], 4),
                    round(c["audit_remediation"], 4), round(c["operations"], 4),
                    round(c["inherent"], 4), round(res.override_uplift, 4), hist,
                )
            )  # fmt: skip
            for rc in res.reasons:
                reason_rows.append((sid, asof, rc.code, rc.dimension, rc.detail))

    ra = pd.DataFrame(
        ra_rows,
        columns=[
            "supplier_id", "as_of_date", "model_version", "score", "band", "band_raw",
            "findings_contribution", "due_diligence_contribution",
            "audit_remediation_contribution", "operations_contribution",
            "inherent_contribution", "override_uplift", "history_months",
        ],
    )  # fmt: skip
    reasons = pd.DataFrame(
        reason_rows, columns=["supplier_id", "as_of_date", "code", "dimension", "detail"]
    ).drop_duplicates(["supplier_id", "as_of_date", "code", "detail"], ignore_index=True)
    return ra, reasons
