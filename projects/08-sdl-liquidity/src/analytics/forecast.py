"""Thirteen-week cash forecast from the receivables and payables ledger, with two baselines.

At a forecast origin (a Monday) the model sees only what was known before it: invoices issued and
payments made before the origin. The ledger model (docs/model_card.md):

* open receivables: a customer pays on its due date plus a delay. The delay distribution is the
  segment's empirical distribution of delays around each customer's own mean (customers due 330 to
  150 days before the origin; invoices still unpaid at the origin count as "never paid"), moved to
  the customer's recent mean delay (payments of the last 180 days, shrunk toward the segment). An
  invoice already late is conditioned on not having been paid yet. The expected receipts of each
  week are the probability-weighted amounts;
* invoices not yet issued: the weekly invoicing run-rate (13 weeks, times last year's seasonal
  pattern once 65 weeks of history exist) collected after the empirical invoice-to-payment lag;
* open and future payables: the same method with the company's own payment delay;
* payroll on its fortnightly pay days, operating expenses on each category's own cadence, debt service
  from the contractual schedule, revolver interest on the drawn balance, capex at its 26-week average.

Baselines: the average of the last 13 weeks of each flow, and the same week of last year. Closing cash
is shown before any revolver draw: the forecast says how much cash there would be without borrowing.
These are analytical estimates (data_origin = analytical_estimate), not scenarios and not facts.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

H = 13
BIG = 10**6  # day index of "not paid in the history"
INF = 1e9
METHODS = ("ledger_model", "naive_average", "seasonal_naive")
COMPONENTS = (
    "receipts",
    "supplier_payments",
    "payroll",
    "operating_expenses",
    "capex",
    "debt_service",
)
LAG_DAYS = 400


class Emp:
    """Empirical distribution with a mass of 'never within the history' values (infinite)."""

    def __init__(self, finite: np.ndarray, n_inf: int = 0) -> None:
        f = np.sort(np.asarray(finite, dtype=float))
        if len(f) + n_inf == 0:
            f = np.zeros(1)
        self.f = f
        self.n = len(f) + int(n_inf)

    def cdf_lt(self, v) -> np.ndarray:
        """P(value < v)."""
        return np.searchsorted(self.f, np.asarray(v, dtype=float), side="left") / self.n

    def sample(self, q: np.ndarray) -> np.ndarray:
        idx = np.minimum((np.asarray(q) * self.n).astype(np.int64), self.n - 1)
        return np.where(idx < len(self.f), self.f[np.minimum(idx, len(self.f) - 1)], INF)


@dataclass
class Prep:
    cfg: object
    start: pd.Timestamp
    n_days: int
    n_weeks: int
    rec: dict
    pay: dict
    cust_seg: np.ndarray
    n_seg: int
    weekly: dict
    invoiced_w: np.ndarray
    purchases_w: np.ndarray
    payroll: pd.DataFrame
    opex: pd.DataFrame
    sched: pd.DataFrame
    drawn_end: np.ndarray
    revolver_rate: float
    min_cash: float
    revolver_limit: float


def _day(s: pd.Series, start: pd.Timestamp) -> np.ndarray:
    return ((s - start).dt.days.to_numpy()).astype(np.int64)


def prepare(tables: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], cfg) -> Prep:
    start = pd.Timestamp(cfg.start_date)
    n_days = (pd.Timestamp(cfg.end_date) - start).days + 1
    n_weeks = n_days // 7
    cust = tables["dim_customer"]
    segs = [s["name"] for s in cfg.raw["segments"]]
    cust_seg = cust["segment"].map({n: i for i, n in enumerate(segs)}).to_numpy()
    cid = {c: i for i, c in enumerate(cust["customer_id"])}
    sid = {c: i for i, c in enumerate(tables["dim_supplier"]["supplier_id"])}

    def pack(df, key, ids, idcol):
        paid = df["paid_date"]
        return {
            "inv": _day(df["invoice_date"], start),
            "due": _day(df["due_date"], start),
            "paid": np.where(paid.isna(), BIG, _day(paid.fillna(start), start)),
            "amt": df["amount"].to_numpy(dtype=float),
            key: df[idcol].map(ids).to_numpy(),
            "terms": df["terms_days"].to_numpy(),
        }

    rec = pack(tables["receivable"], "cust", cid, "customer_id")
    pay = pack(tables["payable"], "sup", sid, "supplier_id")
    cw = curated["cash_week"].sort_values("week_start").reset_index(drop=True)
    weekly = {
        "receipts": cw["receipts"].to_numpy(),
        "supplier_payments": cw["supplier_payments"].to_numpy(),
        "payroll": cw["payroll"].to_numpy(),
        "operating_expenses": cw["operating_expenses"].to_numpy(),
        "capex": cw["capex"].to_numpy(),
        "debt_service": (cw["debt_principal"] + cw["debt_interest"]).to_numpy(),
        "opening": cw["opening_cash"].to_numpy(),
        "closing": cw["closing_cash"].to_numpy(),
    }
    in_win = rec["inv"] >= 0
    inv_w = np.bincount(rec["inv"][in_win] // 7, weights=rec["amt"][in_win], minlength=n_weeks)
    in_win_p = pay["inv"] >= 0
    pur_w = np.bincount(pay["inv"][in_win_p] // 7, weights=pay["amt"][in_win_p], minlength=n_weeks)
    pol = tables["dim_treasury_policy"].iloc[0]
    sch = tables["debt_schedule"].copy()
    sch["day"] = _day(sch["due_date"], start)
    sch["service"] = sch["principal_due"] + sch["interest_due"]
    po = tables["payroll_run"].copy()
    po["day"] = _day(po["pay_date"], start)
    ox = tables["operating_expense"].copy()
    ox["day"] = _day(ox["expense_date"], start)
    return Prep(
        cfg, start, n_days, n_weeks, rec, pay, cust_seg, len(segs), weekly,
        inv_w[:n_weeks], pur_w[:n_weeks], po, ox, sch, cw["revolver_drawn_end"].to_numpy(),
        float(pol["revolver_rate"]), float(pol["min_cash"]), float(pol["revolver_limit"]),
    )  # fmt: skip


# --------------------------------------------------------------------------- state at an origin
@dataclass
class State:
    prep: Prep
    o: int  # origin, day index
    w0: int
    open_amt: np.ndarray
    open_late: np.ndarray  # L = origin - due date
    open_mean: np.ndarray  # predicted mean delay of the customer
    open_cust: np.ndarray
    open_seg: np.ndarray
    seg_emp: list
    cust_mean: np.ndarray
    pay_amt: np.ndarray
    pay_late: np.ndarray
    pay_emp: Emp
    rec_lag: np.ndarray  # histogram of invoice-to-payment lags (0..LAG_DAYS-1) / n_total
    pay_lag: np.ndarray
    v_rec: np.ndarray  # weekly invoicing of the next 13 weeks
    v_pay: np.ndarray
    customer_weight: np.ndarray  # share of recent invoicing per customer
    late_share: float  # share of the invoiced amount paid after its due date (issue-date window)
    fixed: pd.DataFrame  # payroll, opex, capex, debt service by horizon week (no uncertainty)
    opening: float
    drawn: float


def _shrunk_means(cust_idx, delay, n_cust, seg_of_cust, n_seg, k):
    n = np.bincount(cust_idx, minlength=n_cust).astype(float)
    sm = np.bincount(cust_idx, weights=delay, minlength=n_cust)
    seg_n = np.bincount(seg_of_cust[cust_idx], minlength=n_seg).astype(float)
    seg_sum = np.bincount(seg_of_cust[cust_idx], weights=delay, minlength=n_seg)
    overall = delay.mean() if len(delay) else 0.0
    seg_mean = np.where(seg_n > 0, seg_sum / np.maximum(seg_n, 1), overall)
    return (sm + k * seg_mean[seg_of_cust]) / (n + k), seg_mean


def _lag_hist(lag: np.ndarray, amount: np.ndarray, total: float) -> np.ndarray:
    """Share of the invoiced amount paid after each lag (days); amount-weighted, as the cash is."""
    ok = (lag >= 0) & (lag < LAG_DAYS)
    h = np.bincount(lag[ok].astype(int), weights=amount[ok], minlength=LAG_DAYS)
    return h / max(total, 1e-9)


def cohort_matrix(hist: np.ndarray, shift_days: float = 0.0) -> np.ndarray:
    """M[j, h]: share of the invoices issued in horizon week j+1 paid in horizon week h+1."""
    lags = np.maximum(np.arange(LAG_DAYS) + int(round(shift_days)), 0)
    m = np.zeros((H, H))
    for j in range(H):
        wk = (7 * j + 2 + lags + 2) // 7  # a weekend payment moves to Monday, the next week
        ok = wk < H
        np.add.at(m[j], wk[ok], hist[ok])
    return m


def _seasonal_factor(prep: Prep, series: np.ndarray, w0: int) -> np.ndarray:
    if w0 < prep.cfg.raw["forecast"]["seasonal_min_weeks"]:
        return np.ones(H)
    ref = series[w0 - 52 - H : w0 - 52].mean()
    out = np.ones(H)
    for j in range(H):
        c = w0 - 52 + j
        out[j] = series[max(c - 1, 0) : c + 2].mean() / ref if ref > 0 else 1.0
    return np.clip(out, 0.8, 1.2)


def _month_end_business_days(prep: Prep, o: int) -> list[int]:
    out = []
    for p in pd.period_range(prep.start + pd.Timedelta(days=o), periods=5, freq="M"):
        me = (p.end_time.normalize() - prep.start).days
        d = me - {5: 1, 6: 2}.get(me % 7, 0)
        if o <= d < o + 7 * H:
            out.append(int(d))
    return out


def _fixed_components(prep: Prep, o: int) -> pd.DataFrame:
    fc = prep.cfg.raw["forecast"]
    fixed = np.zeros((H, 4))  # payroll, opex, capex, debt service
    end = o + 7 * H
    # payroll: fortnightly, level of the last two runs
    po = prep.payroll[prep.payroll["day"] < o]
    if len(po):
        last, amt = int(po["day"].iloc[-1]), float(po["amount"].tail(2).mean())
        for d in range(last + 14, end, 14):
            if d >= o:
                fixed[(d - o) // 7, 0] += amt
    # operating expenses by category cadence
    for _cat, g in prep.opex[prep.opex["day"] < o].groupby("category"):
        days = g["day"].to_numpy()
        if len(days) < 2:
            continue
        period = float(np.median(np.diff(days)))
        if period < 10:  # weekly
            amt = float(g["amount"].tail(8).mean())
            fixed[:, 1] += amt
        else:
            step = max(1, int(round(period / 30.44)))
            amt = float(g["amount"].tail(3 if step == 1 else 1).mean())
            last = prep.start + pd.Timedelta(days=int(days[-1]))
            k = 1
            while True:
                nxt = last + pd.DateOffset(months=step * k)
                d = int(to_bd(np.array([(nxt - prep.start).days]))[0])
                if d >= end:
                    break
                if d >= o:
                    fixed[(d - o) // 7, 1] += amt
                k += 1
    # capex: average weekly capex of the last 26 weeks
    w0 = o // 7
    cw = fc["capex_window_weeks"]
    fixed[:, 2] = prep.weekly["capex"][max(0, w0 - cw) : w0].mean() if w0 > 0 else 0.0
    # debt service: contractual schedule plus revolver interest on the drawn balance
    s = prep.sched[(prep.sched["day"] >= o) & (prep.sched["day"] < end)]
    for d, v in zip(s["day"], s["service"], strict=True):
        fixed[(int(d) - o) // 7, 3] += float(v)
    drawn = float(prep.drawn_end[w0 - 1]) if w0 > 0 else 0.0
    for d in _month_end_business_days(prep, o):
        fixed[(d - o) // 7, 3] += drawn * prep.revolver_rate * 30.0 / 365.0
    return pd.DataFrame(fixed, columns=["payroll", "operating_expenses", "capex", "debt_service"])


def to_bd(day: np.ndarray) -> np.ndarray:
    d = np.asarray(day, dtype=np.int64)
    return d + np.where(d % 7 == 5, 2, np.where(d % 7 == 6, 1, 0))


def build_state(prep: Prep, w0: int) -> State:
    cfg = prep.cfg.raw
    fc = cfg["forecast"]
    o = 7 * w0
    rec, pay = prep.rec, prep.pay
    n_cust = len(prep.cust_seg)
    k = fc["shrink_obs"]
    lag_lo, lag_hi = fc["lag_window_days"]
    # customers' recent mean delay: payments in the last delay_window_days
    paid_recent = (rec["paid"] < o) & (rec["paid"] >= o - fc["delay_window_days"])
    delay_recent = (rec["paid"] - rec["due"])[paid_recent].astype(float)
    cust_mean, _ = _shrunk_means(
        rec["cust"][paid_recent], delay_recent, n_cust, prep.cust_seg, prep.n_seg, k
    )
    # residual delay distribution per segment: invoices due lag_hi..lag_lo days before the origin
    samp = (rec["due"] >= o - lag_lo) & (rec["due"] < o - lag_hi) & (rec["inv"] < o)
    fin = samp & (rec["paid"] < o)
    cm_s, _ = _shrunk_means(
        rec["cust"][fin],
        (rec["paid"] - rec["due"])[fin].astype(float),
        n_cust,
        prep.cust_seg,
        prep.n_seg,
        k,
    )
    resid = (rec["paid"] - rec["due"]).astype(float) - cm_s[rec["cust"]]
    seg_of_inv = prep.cust_seg[rec["cust"]]
    seg_emp = [
        Emp(resid[fin & (seg_of_inv == g)], int((samp & ~fin & (seg_of_inv == g)).sum()))
        for g in range(prep.n_seg)
    ]
    # open receivables at the origin
    op = (rec["inv"] < o) & (rec["paid"] >= o)
    o_cust = rec["cust"][op]
    # payables
    pop = (pay["inv"] < o) & (pay["paid"] >= o)
    psamp = (
        (pay["due"] >= o - lag_lo)
        & (pay["due"] < o - lag_hi)
        & (pay["inv"] < o)
        & (pay["paid"] < o)
    )
    pay_emp = Emp((pay["paid"] - pay["due"])[psamp].astype(float), 0)
    # invoice-to-payment lags of the issue-date window
    rs = (rec["inv"] >= o - lag_lo) & (rec["inv"] < o - lag_hi)
    paid_r = rs & (rec["paid"] < o)
    rec_lag = _lag_hist(
        (rec["paid"] - rec["inv"])[paid_r], rec["amt"][paid_r], float(rec["amt"][rs].sum())
    )
    ps = (pay["inv"] >= o - lag_lo) & (pay["inv"] < o - lag_hi)
    paid_p = ps & (pay["paid"] < o)
    pay_lag = _lag_hist(
        (pay["paid"] - pay["inv"])[paid_p], pay["amt"][paid_p], float(pay["amt"][ps].sum())
    )
    # run-rates and seasonal factors
    rr = fc["run_rate_weeks"]
    v_rec = prep.invoiced_w[max(0, w0 - rr) : w0].mean() * _seasonal_factor(
        prep, prep.invoiced_w, w0
    )
    v_pay = prep.purchases_w[max(0, w0 - rr) : w0].mean() * _seasonal_factor(
        prep, prep.purchases_w, w0
    )
    recent = (rec["inv"] >= o - 91) & (rec["inv"] < o)
    wgt = np.bincount(rec["cust"][recent], weights=rec["amt"][recent], minlength=n_cust)
    wgt = wgt / max(wgt.sum(), 1e-9)
    late = paid_r & (rec["paid"] > rec["due"])
    late_share = float(rec["amt"][late].sum() / max(rec["amt"][rs].sum(), 1e-9))
    return State(
        prep, o, w0, rec["amt"][op], (o - rec["due"][op]).astype(float), cust_mean[o_cust], o_cust,
        prep.cust_seg[o_cust], seg_emp, cust_mean, pay["amt"][pop], (o - pay["due"][pop]).astype(float),
        pay_emp, rec_lag, pay_lag, np.asarray(v_rec), np.asarray(v_pay), wgt, late_share, _fixed_components(prep, o),
        float(prep.weekly["opening"][w0]) if w0 < prep.n_weeks else float(prep.weekly["closing"][-1]),
        float(prep.drawn_end[w0 - 1]) if w0 > 0 else 0.0,
    )  # fmt: skip


# --------------------------------------------------------------------------- expected collections
def _week_edges(lat: np.ndarray, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Delay interval of horizon week h (1-based) for an invoice that is `lat` days past due on the origin.

    Payments only happen Monday to Friday and a weekend payment moves to Monday, so week h collects the
    days from the Saturday before it to its Friday. The origin is a Monday: a payment due on the weekend
    before it is made on the origin itself, so an invoice unpaid at the origin may still have
    x >= lat - 2.
    """
    return lat + 7 * (h - 1) - 2, lat + 7 * (h - 1) + 5


def open_receipt_pmf(st: State, extra_days=0.0) -> np.ndarray:
    """(n_open, 13) probability that each open receivable is collected in each horizon week."""
    n = len(st.open_amt)
    out = np.zeros((n, H))
    extra = np.broadcast_to(np.asarray(extra_days, dtype=float), (n,))
    for g in range(st.prep.n_seg):
        idx = np.flatnonzero(st.open_seg == g)
        if not len(idx):
            continue
        e = st.seg_emp[g]
        lat, m = st.open_late[idx] - extra[idx], st.open_mean[idx]
        den = 1.0 - e.cdf_lt(lat - 2 - m)
        ok = den > 1e-12
        for h in range(1, H + 1):
            lo, hi = _week_edges(lat, h)
            out[idx, h - 1] = np.where(
                ok, (e.cdf_lt(hi - m) - e.cdf_lt(lo - m)) / np.where(ok, den, 1), 0.0
            )
    return out


def open_payment_pmf(st: State, shift_days: float = 0.0) -> np.ndarray:
    n = len(st.pay_amt)
    out = np.zeros((n, H))
    if not n:
        return out
    lat = st.pay_late - shift_days
    den = 1.0 - st.pay_emp.cdf_lt(lat - 2)
    ok = den > 1e-12
    for h in range(1, H + 1):
        lo, hi = _week_edges(lat, h)
        out[:, h - 1] = np.where(
            ok, (st.pay_emp.cdf_lt(hi) - st.pay_emp.cdf_lt(lo)) / np.where(ok, den, 1), 0.0
        )
    out[~ok, 0] = 1.0  # overdue beyond any observed delay: paid at once
    return out


def expected_components(st: State) -> pd.DataFrame:
    """Expected weekly flows of the ledger model, week 1..13 after the origin."""
    rec_open = (st.open_amt[:, None] * open_receipt_pmf(st)).sum(axis=0)
    rec_future = (st.v_rec[:, None] * cohort_matrix(st.rec_lag)).sum(axis=0)
    pay_open = (st.pay_amt[:, None] * open_payment_pmf(st)).sum(axis=0)
    pay_future = (st.v_pay[:, None] * cohort_matrix(st.pay_lag)).sum(axis=0)
    df = st.fixed.copy()
    df.insert(0, "supplier_payments", pay_open + pay_future)
    df.insert(0, "receipts", rec_open + rec_future)
    df["receipts_open"] = rec_open
    df["receipts_future"] = rec_future
    return df


def baseline_components(prep: Prep, w0: int, method: str) -> pd.DataFrame:
    rows = {}
    for c in COMPONENTS:
        s = prep.weekly[c]
        if method == "naive_average":
            rows[c] = np.full(H, s[max(0, w0 - 13) : w0].mean())
        elif method == "seasonal_naive":
            rows[c] = s[w0 - 52 : w0 - 52 + H].copy()
        else:
            raise ValueError(method)
    return pd.DataFrame(rows)


def forecast_table(prep: Prep) -> pd.DataFrame:
    """Backtest origins (information up to the origin only) plus the forward forecast."""
    fc = prep.cfg.raw["forecast"]
    origins = list(range(fc["first_origin_week"], fc["last_origin_week"] + 1)) + [prep.n_weeks]
    rows = []
    for w0 in origins:
        st = build_state(prep, w0)
        comps = {"ledger_model": expected_components(st)}
        for m in ("naive_average", "seasonal_naive"):
            comps[m] = baseline_components(prep, w0, m)
        full = w0 + H <= prep.n_weeks
        opening = st.opening
        origin_date = prep.start + pd.Timedelta(days=7 * w0)
        for method, c in comps.items():
            tot_disb = c[
                ["supplier_payments", "payroll", "operating_expenses", "capex", "debt_service"]
            ].sum(axis=1)
            net = c["receipts"] - tot_disb
            closing = opening + net.cumsum()
            for h in range(H):
                if full:
                    wk = w0 + h
                    a_rec = prep.weekly["receipts"][wk]
                    a_dis = sum(prep.weekly[k][wk] for k in COMPONENTS if k != "receipts")
                    a_net = a_rec - a_dis
                    a_close = opening + sum(
                        prep.weekly["receipts"][w0 + i]
                        - sum(prep.weekly[k][w0 + i] for k in COMPONENTS if k != "receipts")
                        for i in range(h + 1)
                    )
                else:
                    a_rec = a_dis = a_net = a_close = np.nan
                rows.append(
                    (
                        origin_date, origin_date + pd.Timedelta(days=7 * h), h + 1, method,
                        float(c["receipts"].iat[h]), float(c["supplier_payments"].iat[h]), float(c["payroll"].iat[h]),
                        float(c["operating_expenses"].iat[h]), float(c["capex"].iat[h]), float(c["debt_service"].iat[h]),
                        float(tot_disb.iat[h]), float(net.iat[h]), float(closing.iat[h]),
                        a_rec, a_dis, a_net, a_close, opening, int(full),
                    )
                )  # fmt: skip
    cols = [
        "origin_week", "target_week", "horizon", "method", "receipts", "supplier_payments", "payroll",
        "operating_expenses", "capex", "debt_service", "total_disbursements", "net_cash_flow",
        "forecast_closing_cash", "actual_receipts", "actual_disbursements", "actual_net_cash_flow",
        "actual_closing_cash", "opening_cash_at_origin", "is_backtest",
    ]  # fmt: skip
    out = pd.DataFrame(rows, columns=cols)
    out["actual_gross"] = out["actual_receipts"] + out["actual_disbursements"]
    out["abs_net_error"] = (out["net_cash_flow"] - out["actual_net_cash_flow"]).abs()
    out["closing_error"] = out["forecast_closing_cash"] - out["actual_closing_cash"]
    return out


def origin_summary(fc: pd.DataFrame, min_cash: float) -> pd.DataFrame:
    """Minimum forecast cash and funding gap of every origin and method (an analytical estimate)."""
    g = fc.groupby(["origin_week", "method"])
    out = g.agg(
        min_forecast_cash=("forecast_closing_cash", "min"),
        is_backtest=("is_backtest", "max"),
        opening_cash_at_origin=("opening_cash_at_origin", "first"),
        actual_min_cash=("actual_closing_cash", "min"),
    ).reset_index()
    out["min_cash_policy"] = min_cash
    out["funding_gap"] = np.maximum(0.0, min_cash - out["min_forecast_cash"])
    out["actual_funding_gap"] = np.where(
        out["actual_min_cash"].notna(), np.maximum(0.0, min_cash - out["actual_min_cash"]), np.nan
    )
    return out
