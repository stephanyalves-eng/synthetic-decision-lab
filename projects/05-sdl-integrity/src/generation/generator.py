"""SDL Integrity synthetic dataset generator (raw procure-to-pay tables and ground truth).

The normal process is generated first and agrees by construction (kpi_definitions.md section 3):

1. Suppliers with a log-normal activity, an onboarding date and one bank account each.
2. Purchase orders (amount by spend category), approved before release by an approver whose level
   covers the amount (delegation of authority).
3. Goods receipts after a lead time (one or two per order, some short); each receipt is billed in
   one or more invoices after it, so invoiced = received apart from small price noise. Benign
   look-alikes are added on purpose (surcharges, service invoices before the entry sheet, monthly
   rent, approved bank changes, month-end weekend postings).
4. Non-PO invoices (rent, utilities, part of services) approved after posting.
5. Injected schemes then change or add documents (duplicates, split purchases, approval bypass,
   overbilling, billing without receipt, bank diversion, ghost vendors, off-hours postings).
6. Payment runs every second Friday pay what is due, one payment per supplier, to the account valid
   on the run date (after the bank diversions are in place).
7. The company's own investigation cases sample documents, independent of the detection rules.

Every key is assigned at the end in time order with a random tie-break, so an identifier never
reveals whether a document was injected. Labels go to ground-truth tables only.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.synthetic_core import DatasetGenerator, GenerationContext, GenerationResult

D = "datetime64[D]"
S = "datetime64[s]"


# ------------------------------------------------------------------------------ helpers
def split_counts(shares: list[float], n: int, minimum: int = 0) -> list[int]:
    """Integer counts that sum to n, at least `minimum` each, largest remainder on the rest."""
    k = len(shares)
    if n < minimum * k:
        raise ValueError(f"{n} items cannot give {minimum} to each of {k} groups")
    rest = n - minimum * k
    raw = np.asarray(shares, dtype=float) / sum(shares) * rest
    base = np.floor(raw).astype(int)
    order = np.argsort(-(raw - base), kind="stable")
    base[order[: rest - base.sum()]] += 1
    return [int(b) + minimum for b in base]


def weekday(d: np.ndarray) -> np.ndarray:
    """Monday = 0 for datetime64[D] values (1970-01-01 was a Thursday)."""
    return (np.asarray(d, dtype=D).astype("int64") + 3) % 7


def next_business_day(d: np.ndarray) -> np.ndarray:
    d = np.asarray(d, dtype=D)
    wd = weekday(d)
    return d + np.where(wd == 5, 2, np.where(wd == 6, 1, 0)).astype("timedelta64[D]")


def days(x) -> np.ndarray:
    return np.asarray(np.round(x), dtype="int64").astype("timedelta64[D]")


def office_time(rng: np.random.Generator, d: np.ndarray) -> np.ndarray:
    """A timestamp between 08:00 and 17:59 on each date."""
    secs = rng.integers(8 * 3600, 18 * 3600, size=len(d))
    return np.asarray(d, dtype=D).astype(S) + secs.astype("timedelta64[s]")


def required_level(amount, limits) -> np.ndarray:
    """Smallest approval level whose limit covers the amount (levels 1..len(limits)+1)."""
    return 1 + np.searchsorted(np.asarray(limits, dtype=float), np.asarray(amount), side="left")


def split_cents(rng: np.random.Generator, totals: np.ndarray, k: np.ndarray, shape: float = 4.0):
    """Split each total (integer cents) into k[i] positive parts that sum to it exactly.

    Returns (group index per part, cents per part).
    """
    k = np.asarray(k, dtype=int)
    g = np.repeat(np.arange(len(k)), k)
    w = rng.gamma(shape, size=g.size)
    gsum = np.bincount(g, weights=w, minlength=len(k))
    cw = np.cumsum(w)
    first = np.r_[0, np.cumsum(k)[:-1]]
    offset = (cw[first] - w[first])[g]
    within = (cw - offset) / gsum[g]
    cum = np.round(within * np.asarray(totals, dtype=np.int64)[g]).astype(np.int64)
    prev = np.r_[0, cum[:-1]]
    prev[first] = 0
    parts = cum - prev
    return g, parts


def lognormal_days(rng, median: float, sigma: float, n: int) -> np.ndarray:
    return np.maximum(0, np.round(median * np.exp(rng.normal(0.0, sigma, n)))).astype(int)


def tokens(rng: np.random.Generator, n: int, taken: set[str] | None = None) -> list[str]:
    """Unique synthetic account tokens ACCT-########."""
    taken = taken or set()
    out: list[str] = []
    while len(out) < n:
        for v in rng.integers(10_000_000, 100_000_000, size=2 * (n - len(out)) + 10):
            t = f"ACCT-{v:08d}"
            if t not in taken:
                taken.add(t)
                out.append(t)
                if len(out) == n:
                    break
    return out


def remap(df: pd.DataFrame, rng: np.random.Generator, by: list[str], key: str = "k") -> dict:
    """New 1-based ids in time order with a random tie-break: {old key: new id}."""
    order = df.assign(_r=rng.random(len(df))).sort_values([*by, "_r"], kind="stable")
    return dict(zip(order[key].to_numpy(), np.arange(1, len(df) + 1), strict=True))


# ------------------------------------------------------------------------------ world
class World:
    """Configuration, calendar and the frames built step by step (temporary keys `k`)."""

    def __init__(self, ctx: GenerationContext) -> None:
        self.ctx = ctx
        self.cfg = ctx.config
        self.raw = ctx.config.raw
        self.seeds = ctx.seeds
        self.start = np.datetime64(self.raw["generation"]["start_date"], "D")
        self.end = np.datetime64(self.raw["generation"]["end_date"], "D")
        self.cats = pd.DataFrame(self.raw["categories"])
        self.depts = pd.DataFrame(self.raw["departments"])
        self.limits = [lv["max_amount"] for lv in self.raw["approval_levels"] if lv["max_amount"]]
        self.next_key = 0

    def rng(self, name: str) -> np.random.Generator:
        return self.seeds.rng(name)

    def keys(self, n: int) -> np.ndarray:
        out = np.arange(self.next_key, self.next_key + n)
        self.next_key += n
        return out

    def count(self, name: str) -> int:
        return self.cfg.count(self.raw["entities_demo"][name])

    def scheme_count(self, cls: str) -> int:
        return self.cfg.count(self.raw["integrity_anomalies"][cls]["count"], minimum=2)


def build_dims(w: World) -> dict[str, pd.DataFrame]:
    months = pd.period_range(str(w.start), str(w.end), freq="M")
    dim_period = pd.DataFrame(
        {
            "period_key": months.year * 100 + months.month,
            "year": months.year,
            "quarter": months.quarter,
            "month": months.month,
            "month_label": months.strftime("%Y-%m"),
            "period_start": months.start_time.normalize(),
            "period_end": months.end_time.normalize(),
        }
    )
    dept_id = dict(zip(w.depts["name"], w.depts["department_id"], strict=True))
    dim_category = pd.DataFrame(
        {
            "category_id": w.cats["category_id"],
            "category_name": w.cats["name"],
            "is_goods": w.cats["goods"].astype(bool),
            "po_share": w.cats["po_share"].astype(float),
            "recurring": w.cats["recurring"],
            "department_id": w.cats["department"].map(dept_id),
        }
    )
    dim_department = w.depts.rename(columns={"name": "department_name"})
    e = w.raw["employees"]
    finance, supply = dept_id["Finance"], dept_id["Supply Chain"]
    rows: list[tuple[str, int, int]] = []
    for d in w.depts["department_id"]:
        rows += [("requester", int(d), 0)] * e["requesters_per_department"]
    rows += [("buyer", supply, 0)] * e["buyers"]
    for d in w.depts["department_id"]:
        for lvl, n in sorted(e["approvers_per_department"].items()):
            rows += [("approver", int(d), int(lvl))] * n
    for lvl, n in sorted(e["central_approvers"].items()):
        rows += [("approver", finance, int(lvl))] * n
    rows += [("ap_clerk", finance, 0)] * e["ap_clerks"]
    rows += [("analyst", finance, 0)] * e["analysts"]
    emp = pd.DataFrame(rows, columns=["role", "department_id", "approval_level"])
    emp.insert(0, "employee_id", np.arange(1, len(emp) + 1))
    emp.insert(1, "employee_name", [f"Employee {i:03d}" for i in emp["employee_id"]])
    w.account_tokens: set[str] = set()
    emp["payroll_account"] = tokens(w.rng("employee_accounts"), len(emp), w.account_tokens)
    return {
        "dim_period": dim_period,
        "dim_category": dim_category,
        "dim_department": dim_department,
        "dim_employee": emp,
    }


def build_suppliers(w: World) -> pd.DataFrame:
    rng = w.rng("suppliers")
    sp = w.raw["suppliers"]
    n = w.count("suppliers")
    counts = split_counts(
        list(w.cats["supplier_share"]), n, minimum=w.raw["min_suppliers_per_category"]
    )
    cat = np.repeat(w.cats["category_id"].to_numpy(), counts)
    in_window = rng.random(n) < sp["onboarded_in_window_share"]
    span = int((w.end - w.start).astype(int)) - 90
    onboard = np.where(
        in_window,
        w.start + days(rng.integers(0, span, n)),
        w.start - days(rng.integers(30, 3000, n)),
    )
    terms = rng.choice(sp["payment_terms_days"], size=n, p=sp["payment_terms_weights"])
    return pd.DataFrame(
        {
            "k": w.keys(n),
            "category_id": cat,
            "region": rng.choice(sp["regions"], size=n),
            "onboarding_date": onboard.astype(D),
            "payment_terms_days": terms.astype(int),
            "activity": np.exp(rng.normal(0.0, sp["activity_sigma"], n)),
            "is_ghost": False,
        }
    )


def day_weights(w: World) -> tuple[np.ndarray, np.ndarray]:
    """Business days of the window and the cumulative PO-date distribution over them."""
    all_days = np.arange(w.start, w.end + np.timedelta64(1, "D"), dtype=D)
    month = pd.DatetimeIndex(all_days).month.to_numpy()
    amp = w.raw["purchasing"]["monthly_seasonality_amplitude"]
    wt = (weekday(all_days) < 5) * (1 + amp * np.cos(2 * np.pi * (month - 11) / 12))
    return all_days, np.cumsum(wt) / wt.sum()


def draw_dates_after(rng, all_days, cdf, lo: np.ndarray) -> np.ndarray:
    """One business day per row, from the seasonal distribution restricted to dates >= lo."""
    lo_idx = np.searchsorted(all_days, np.maximum(lo, all_days[0]))
    f_lo = np.where(lo_idx > 0, cdf[np.maximum(lo_idx - 1, 0)], 0.0)
    u = f_lo + rng.random(len(lo)) * (1.0 - f_lo)
    return all_days[np.minimum(np.searchsorted(cdf, u), len(all_days) - 1)]


def pick_supplier(rng, sup: pd.DataFrame, cat_ids: np.ndarray) -> np.ndarray:
    """A supplier key of each requested category, proportional to activity."""
    out = np.empty(len(cat_ids), dtype=np.int64)
    for c in np.unique(cat_ids):
        pool = sup[(sup["category_id"] == c) & ~sup["is_ghost"]]
        p = pool["activity"].to_numpy() / pool["activity"].sum()
        idx = np.flatnonzero(cat_ids == c)
        out[idx] = rng.choice(pool["k"].to_numpy(), size=len(idx), p=p)
    return out


def pick_approver(rng, emp: pd.DataFrame, level: np.ndarray, dept: np.ndarray, finance: int):
    """An approver with exactly the given level: department approvers for 1-2, central above."""
    out = np.zeros(len(level), dtype=np.int64)
    appr = emp[emp["role"] == "approver"]
    for lvl in np.unique(level):
        for d in np.unique(dept[level == lvl]):
            home = finance if lvl >= 3 else d
            pool = appr[(appr["approval_level"] == lvl) & (appr["department_id"] == home)]
            idx = np.flatnonzero((level == lvl) & (dept == d))
            out[idx] = rng.choice(pool["employee_id"].to_numpy(), size=len(idx))
    return out


# ------------------------------------------------------------------------------ purchasing
def make_pos(w: World, sup: pd.DataFrame, emp: pd.DataFrame, n: int, rng) -> pd.DataFrame:
    po_cats = w.cats[w.cats["po_share"] > 0]
    share = (po_cats["spend_weight"] * po_cats["po_share"]).to_numpy()
    cat = rng.choice(po_cats["category_id"].to_numpy(), size=n, p=share / share.sum())
    supk = pick_supplier(rng, sup, cat)
    onboard = sup.set_index("k").loc[supk, "onboarding_date"].to_numpy().astype(D)
    all_days, cdf = day_weights(w)
    po_date = draw_dates_after(rng, all_days, cdf, onboard)
    c = w.cats.set_index("category_id").loc[cat]
    amount = np.round(
        np.maximum(
            50.0,
            c["amount_median"].to_numpy()
            * np.exp(rng.normal(0, 1, n) * c["amount_sigma"].to_numpy()),
        ),
        2,
    )
    dept_of_cat = c["department"].map(
        dict(zip(w.depts["name"], w.depts["department_id"], strict=True))
    )
    dept = np.where(
        rng.random(n) < 0.85, dept_of_cat.to_numpy(), rng.choice(w.depts["department_id"], size=n)
    )
    req = emp[emp["role"] == "requester"]
    requester = np.empty(n, dtype=np.int64)
    for d in np.unique(dept):
        idx = np.flatnonzero(dept == d)
        requester[idx] = rng.choice(
            req.loc[req["department_id"] == d, "employee_id"], size=len(idx)
        )
    buyers = emp.loc[emp["role"] == "buyer", "employee_id"].to_numpy()
    return pd.DataFrame(
        {
            "k": w.keys(n),
            "supplier_k": supk,
            "requester_id": requester,
            "buyer_id": rng.choice(buyers, size=n),
            "department_id": dept.astype(int),
            "category_id": cat.astype(int),
            "po_date": po_date.astype(D),
            "po_amount": amount,
        }
    )


def approve_pos(w: World, po: pd.DataFrame, emp: pd.DataFrame, rng) -> pd.DataFrame:
    finance = int(w.depts.set_index("name").loc["Finance", "department_id"])
    level = required_level(po["po_amount"].to_numpy(), w.limits)
    approver = pick_approver(rng, emp, level, po["department_id"].to_numpy(), finance)
    lo, hi = w.raw["purchasing"]["approval_lag_hours"]
    lag = rng.integers(lo * 3600, hi * 3600 + 1, size=len(po)).astype("timedelta64[s]")
    return pd.DataFrame(
        {
            "k": w.keys(len(po)),
            "document_type": "po",
            "document_k": po["k"].to_numpy(),
            "approver_id": approver,
            "approval_ts": po["po_date"].to_numpy().astype(D).astype(S) - lag,
        }
    )


def receive_pos(w: World, po: pd.DataFrame, rng) -> pd.DataFrame:
    pu = w.raw["purchasing"]
    n = len(po)
    goods = w.cats.set_index("category_id").loc[po["category_id"], "goods"].to_numpy()
    med = np.where(
        goods, pu["lead_time_days_median"]["goods"], pu["lead_time_days_median"]["service"]
    )
    lead = np.maximum(1, np.round(med * np.exp(rng.normal(0, pu["lead_time_sigma"], n)))).astype(
        int
    )
    total = po["po_amount"].to_numpy().copy()
    short = rng.random(n) < pu["short_receipt_share"]
    total[short] = np.round(total[short] * rng.uniform(0.70, 0.95, short.sum()), 2)
    partial = rng.random(n) < pu["partial_receipt_share"]
    first_share = np.where(partial, rng.uniform(0.4, 0.7, n), 1.0)
    first_amt = np.round(total * first_share, 2)
    d1 = po["po_date"].to_numpy().astype(D) + days(lead)
    rec = pd.DataFrame(
        {"po_k": po["k"].to_numpy(), "receipt_date": d1, "received_amount": first_amt}
    )
    second = rec[partial].copy()
    second["receipt_date"] = second["receipt_date"].to_numpy().astype(D) + days(
        np.maximum(1, np.round(med[partial] * 0.5 * np.exp(rng.normal(0, 0.4, partial.sum()))))
    )
    second["received_amount"] = np.round(total[partial] - first_amt[partial], 2)
    rec = pd.concat([rec, second], ignore_index=True)
    rec["receipt_date"] = next_business_day(rec["receipt_date"].to_numpy())
    rec = rec[(rec["receipt_date"].to_numpy().astype(D) <= w.end) & (rec["received_amount"] > 0)]
    rec.insert(0, "k", w.keys(len(rec)))
    return rec.reset_index(drop=True)


def post_dates(w: World, rng, invoice_date: np.ndarray) -> np.ndarray:
    """AP posting time: a few days after the invoice date, office hours, some month-end weekends."""
    pu = w.raw["purchasing"]
    n = len(invoice_date)
    d = next_business_day(
        invoice_date + days(lognormal_days(rng, pu["posting_lag_days_median"], 0.5, n))
    )
    ts = office_time(rng, d)
    di = pd.DatetimeIndex(d)
    month_end = (di + pd.offsets.MonthEnd(0)).to_numpy().astype(D)
    near_end = (month_end - d).astype(int) <= 4
    pick = near_end & (rng.random(n) < pu["month_end_weekend_posting_share"])
    # the weekend days among the last three days of that month
    for offset in (0, 1, 2):
        cand = month_end - np.timedelta64(offset, "D")
        ok = pick & (weekday(cand) >= 5) & (cand >= np.asarray(invoice_date, dtype=D))
        d = np.where(ok, cand, d)
        pick = pick & ~ok
    moved = d != pd.DatetimeIndex(ts.astype(D)).to_numpy().astype(D)
    return np.where(moved, office_time(rng, d), ts)


def invoice_receipts(w: World, po: pd.DataFrame, rec: pd.DataFrame, sup: pd.DataFrame, rng):
    """Bill each receipt in one or more invoices after it (cents exact before price noise)."""
    pu = w.raw["purchasing"]
    lam = pu["invoices_per_po_mean"] / (1 + pu["partial_receipt_share"]) - 1
    k = 1 + rng.poisson(lam, len(rec))
    totals = np.round(rec["received_amount"].to_numpy() * 100).astype(np.int64)
    k = np.minimum(k, np.maximum(1, totals // 2000))  # no part below about 20 CU
    g, cents = split_cents(rng, totals, k)
    r = rec.iloc[g].reset_index(drop=True)
    p = po.set_index("k").loc[r["po_k"]].reset_index()
    n = len(r)
    amount = cents / 100.0 * (1 + rng.normal(0, pu["price_noise_sd"], n))
    sur = rng.random(n) < pu["surcharge_share"]
    lo, hi = pu["surcharge_range"]
    amount[sur] *= 1 + rng.uniform(lo, hi, sur.sum())
    lag = lognormal_days(rng, pu["invoice_lag_days_median"], 0.6, n)
    inv_date = r["receipt_date"].to_numpy().astype(D) + days(lag)
    goods = w.cats.set_index("category_id").loc[p["category_id"], "goods"].to_numpy()
    early = ~goods & (rng.random(n) < pu["service_invoice_before_receipt_share"])
    inv_date[early] = r["receipt_date"].to_numpy().astype(D)[early] - days(
        rng.integers(3, 12, early.sum())
    )
    inv_date = np.maximum(inv_date, p["po_date"].to_numpy().astype(D))
    return pd.DataFrame(
        {
            "supplier_k": p["supplier_k"].to_numpy(),
            "po_k": r["po_k"].to_numpy(),
            "invoice_date": inv_date,
            "amount": np.round(np.maximum(amount, 0.01), 2),
        }
    )


def recurring_invoices(w: World, sup: pd.DataFrame, rng) -> pd.DataFrame:
    """Rent (fixed amount) and utilities (varying amount): one invoice a month per supplier."""
    cats = w.cats.set_index("category_id")
    frames = []
    rec_sup = sup[sup["category_id"].map(cats["recurring"]).ne("none") & ~sup["is_ghost"]]
    months = pd.date_range(str(w.start), str(w.end), freq="MS").to_numpy().astype(D)
    for _, s in rec_sup.iterrows():
        m = months[months >= np.datetime64(s["onboarding_date"], "M").astype(D)]
        if not len(m):
            continue
        c = cats.loc[s["category_id"]]
        base = round(float(c["amount_median"] * np.exp(rng.normal(0, c["amount_sigma"]))), -1)
        amt = (
            np.full(len(m), base)
            if c["recurring"] == "fixed"
            else np.round(base * np.exp(rng.normal(0, 0.15, len(m))), 2)
        )
        frames.append(
            pd.DataFrame(
                {
                    "supplier_k": s["k"],
                    "po_k": -1,
                    "invoice_date": m + days(rng.integers(0, 5, len(m))),
                    "amount": amt,
                }
            )
        )
    return pd.concat(frames, ignore_index=True)


def other_non_po(w: World, sup: pd.DataFrame, n_other: int, rng) -> pd.DataFrame:
    """Services and small purchases billed without an order."""
    cats = w.cats.set_index("category_id")
    other = cats[(cats["po_share"] < 1) & (cats["recurring"] == "none")]
    share = (other["spend_weight"] * (1 - other["po_share"])).to_numpy()
    cat = rng.choice(other.index.to_numpy(), size=n_other, p=share / share.sum())
    supk = pick_supplier(rng, sup, cat)
    onboard = sup.set_index("k").loc[supk, "onboarding_date"].to_numpy().astype(D)
    all_days, cdf = day_weights(w)
    c = cats.loc[cat]
    return pd.DataFrame(
        {
            "supplier_k": supk,
            "po_k": -1,
            "invoice_date": draw_dates_after(rng, all_days, cdf, onboard),
            "amount": np.round(
                np.maximum(
                    20.0,
                    c["amount_median"].to_numpy()
                    * np.exp(rng.normal(0, 1, n_other) * c["amount_sigma"].to_numpy()),
                ),
                2,
            ),
        }
    )


def finish_invoices(w: World, inv: pd.DataFrame, sup: pd.DataFrame, emp, rng) -> pd.DataFrame:
    """Posting time, due date, poster; drops invoices posted after the window."""
    inv = inv.copy()
    inv["posted_ts"] = post_dates(w, rng, inv["invoice_date"].to_numpy().astype(D))
    terms = sup.set_index("k").loc[inv["supplier_k"], "payment_terms_days"].to_numpy()
    inv["due_date"] = inv["invoice_date"].to_numpy().astype(D) + days(terms)
    clerks = emp.loc[emp["role"] == "ap_clerk", "employee_id"].to_numpy()
    inv["posted_by"] = rng.choice(clerks, size=len(inv))
    inv = inv[inv["posted_ts"].to_numpy().astype(D) <= w.end]
    inv.insert(0, "k", w.keys(len(inv)))
    return inv.reset_index(drop=True)


def approve_non_po(w: World, inv: pd.DataFrame, sup, emp, rng) -> pd.DataFrame:
    finance = int(w.depts.set_index("name").loc["Finance", "department_id"])
    cat = sup.set_index("k").loc[inv["supplier_k"], "category_id"].to_numpy()
    dept = (
        w.cats.set_index("category_id")
        .loc[cat, "department"]
        .map(dict(zip(w.depts["name"], w.depts["department_id"], strict=True)))
    )
    level = required_level(inv["amount"].to_numpy(), w.limits)
    approver = pick_approver(rng, emp, level, dept.to_numpy(), finance)
    lag = rng.integers(3600, 48 * 3600, size=len(inv)).astype("timedelta64[s]")
    return pd.DataFrame(
        {
            "k": w.keys(len(inv)),
            "document_type": "invoice",
            "document_k": inv["k"].to_numpy(),
            "approver_id": approver,
            "approval_ts": inv["posted_ts"].to_numpy().astype(S) + lag,
        }
    )


def number_invoices(w: World, inv: pd.DataFrame, rng) -> pd.Series:
    """Each supplier numbers its invoices in date order in one of three styles, with gaps."""
    style = {
        k: s
        for k, s in zip(
            inv["supplier_k"].unique(), rng.integers(0, 3, inv["supplier_k"].nunique()), strict=True
        )
    }
    order = inv.sort_values(["supplier_k", "invoice_date", "k"]).index
    gaps = rng.integers(1, 4, len(inv))
    seq = pd.Series(gaps, index=order).groupby(inv.loc[order, "supplier_k"]).cumsum()
    seq += (
        pd.Series(rng.integers(100, 5000, len(inv)), index=order)
        .groupby(inv.loc[order, "supplier_k"])
        .transform("first")
    )
    seq = seq.reindex(inv.index)
    year = pd.DatetimeIndex(inv["invoice_date"]).year
    st = inv["supplier_k"].map(style).to_numpy()
    out = np.where(
        st == 0,
        [f"INV-{s:06d}" for s in seq],
        np.where(
            st == 1,
            [f"{y}/{s:05d}" for y, s in zip(year, seq, strict=True)],
            [f"{s:07d}" for s in seq],
        ),
    )
    return pd.Series(out, index=inv.index)


# ------------------------------------------------------------------------------ the generator
class IntegrityGenerator(DatasetGenerator):
    project = "05-sdl-integrity"

    def generate(self, ctx: GenerationContext) -> GenerationResult:
        w = World(ctx)
        dims = build_dims(w)
        emp = dims["dim_employee"]
        sup = build_suppliers(w)
        rng = w.rng("purchase_orders")
        po = make_pos(w, sup, emp, w.count("purchase_orders"), rng)
        appr = approve_pos(w, po, emp, w.rng("po_approvals"))
        rec = receive_pos(w, po, w.rng("receipts"))
        inv_po = invoice_receipts(w, po, rec, sup, w.rng("po_invoices"))
        inv_po = finish_invoices(w, inv_po, sup, emp, w.rng("po_posting"))
        recurring = recurring_invoices(w, sup, w.rng("recurring_invoices"))
        n_other = max(0, w.count("invoices") - len(inv_po) - len(recurring))
        other = other_non_po(w, sup, n_other, w.rng("non_po_invoices"))
        nonpo = finish_invoices(
            w, pd.concat([recurring, other], ignore_index=True), sup, emp, w.rng("non_po_posting")
        )
        inv = pd.concat([inv_po, nonpo], ignore_index=True)
        labels: list[pd.DataFrame] = []
        schemes: list[dict] = []
        st = {"sup": sup, "po": po, "appr": appr, "rec": rec, "inv": inv, "emp": emp}
        inject_before_numbering(w, st, labels, schemes)
        st["inv"]["invoice_number"] = number_invoices(w, st["inv"], w.rng("invoice_numbers"))
        inject_duplicates(w, st, labels, schemes)
        approvals_np = approve_non_po(
            w, st["inv"][st["inv"]["po_k"] < 0], st["sup"], emp, w.rng("invoice_approvals")
        )
        st["appr"] = pd.concat([st["appr"], approvals_np], ignore_index=True)
        build_vendor_master(w, st, labels, schemes)
        pay_invoices(w, st, labels, schemes)
        cases = open_cases(w, st, labels, schemes)
        return finalize(w, dims, st, cases, labels, schemes)


# ------------------------------------------------------------------------------ schemes
def _label(labels, doc_type: str, keys, scheme_ids, cls: str) -> None:
    keys = np.atleast_1d(np.asarray(keys))
    sid = np.broadcast_to(np.asarray(scheme_ids), keys.shape)
    labels.append(
        pd.DataFrame(
            {"document_type": doc_type, "document_k": keys, "scheme_k": sid, "anomaly_class": cls}
        )
    )


def _new_schemes(w: World, schemes, cls: str, n: int, supplier_k, start) -> np.ndarray:
    ids = w.keys(n)
    supplier_k = np.broadcast_to(np.asarray(supplier_k), (n,))
    start = np.broadcast_to(np.asarray(start, dtype=D), (n,))
    for i in range(n):
        schemes.append(
            {
                "scheme_k": ids[i],
                "anomaly_class": cls,
                "supplier_k": supplier_k[i],
                "start_date": start[i],
            }
        )
    return ids


def inject_before_numbering(w: World, st: dict, labels, schemes) -> None:
    """Schemes that create or change orders, receipts and invoices (numbers assigned after)."""
    an = w.raw["integrity_anomalies"]
    emp, sup = st["emp"], st["sup"]
    finance = int(w.depts.set_index("name").loc["Finance", "department_id"])

    # split purchases: one need just above a limit raised as 2-4 orders below it
    rng = w.rng("scheme_split")
    n = w.scheme_count("split_purchase")
    sp = an["split_purchase"]
    level = rng.choice([1, 2, 3], size=n, p=[0.6, 0.3, 0.1])
    parts = rng.integers(sp["parts"][0], sp["parts"][1] + 1, n)
    base = make_pos(w, sup, emp, n, rng)
    all_days, _ = day_weights(w)
    base["po_date"] = np.minimum(
        base["po_date"].to_numpy().astype(D), w.end - np.timedelta64(60, "D")
    )
    rows = base.loc[base.index.repeat(parts)].reset_index(drop=True)
    gidx = np.repeat(np.arange(n), parts)
    lim = np.asarray(w.limits, dtype=float)[level - 1][gidx]
    lo, hi = sp["share_of_limit"]
    rows["po_amount"] = np.round(lim * rng.uniform(lo, hi, len(rows)), 2)
    rows["po_date"] = next_business_day(
        rows["po_date"].to_numpy().astype(D)
        + days(rng.integers(0, sp["window_days"] - 1, len(rows)))
    )
    rows["k"] = w.keys(len(rows))
    sids = _new_schemes(
        w, schemes, "split_purchase", n, base["supplier_k"].to_numpy(), base["po_date"].to_numpy()
    )
    split_po = rows
    split_sid = sids[gidx]

    # extra orders go through the normal process
    split_appr = approve_pos(w, split_po, emp, rng)
    split_rec = receive_pos(w, split_po, rng)
    split_inv = finish_invoices(
        w, invoice_receipts(w, split_po, split_rec, sup, rng), sup, emp, rng
    )
    _label(labels, "po", split_po["k"], split_sid, "split_purchase")
    sid_of_po = dict(zip(split_po["k"], split_sid, strict=True))
    _label(labels, "receipt", split_rec["k"], split_rec["po_k"].map(sid_of_po), "split_purchase")
    _label(labels, "invoice", split_inv["k"], split_inv["po_k"].map(sid_of_po), "split_purchase")
    st["po"] = pd.concat([st["po"], split_po], ignore_index=True)
    st["appr"] = pd.concat([st["appr"], split_appr], ignore_index=True)
    st["rec"] = pd.concat([st["rec"], split_rec], ignore_index=True)
    st["inv"] = pd.concat([st["inv"], split_inv], ignore_index=True)

    # approval bypass: a lower-level approver, or the requester, approves an invoiced order
    rng = w.rng("scheme_approval")
    n = w.scheme_count("approval_bypass")
    po, appr = st["po"], st["appr"]
    invoiced = set(st["inv"]["po_k"])
    lvl = required_level(po["po_amount"].to_numpy(), w.limits)
    labelled_po = set(pd.concat(labels)["document_k"]) if labels else set()
    cand = po[(lvl >= 2) & po["k"].isin(invoiced) & ~po["k"].isin(labelled_po)]
    chosen = cand.sample(n=min(n, len(cand)), random_state=rng.integers(2**31)).copy()
    self_appr = rng.random(len(chosen)) < an["approval_bypass"]["self_approval_share"]
    lower = required_level(chosen["po_amount"].to_numpy(), w.limits) - 1
    new_appr = np.where(
        self_appr,
        chosen["requester_id"].to_numpy(),
        pick_approver(rng, emp, lower, chosen["department_id"].to_numpy(), finance),
    )
    a_idx = appr.index[appr["document_type"].eq("po") & appr["document_k"].isin(chosen["k"])]
    pos_of = dict(zip(chosen["k"], new_appr, strict=True))
    appr.loc[a_idx, "approver_id"] = appr.loc[a_idx, "document_k"].map(pos_of).to_numpy()
    sids = _new_schemes(
        w,
        schemes,
        "approval_bypass",
        len(chosen),
        chosen["supplier_k"].to_numpy(),
        chosen["po_date"].to_numpy(),
    )
    _label(labels, "po", chosen["k"], sids, "approval_bypass")
    sid_of_po = dict(zip(chosen["k"], sids, strict=True))
    inv_b = st["inv"][st["inv"]["po_k"].isin(chosen["k"])]
    _label(labels, "invoice", inv_b["k"], inv_b["po_k"].map(sid_of_po), "approval_bypass")

    # overbilling: an invoice inflated above what was received
    rng = w.rng("scheme_overbilling")
    n = w.scheme_count("overbilling")
    inv = st["inv"]
    touched = set(pd.concat(labels)["document_k"])
    cand = inv[(inv["po_k"] >= 0) & ~inv["k"].isin(touched)]
    chosen = cand.sample(n=n, random_state=rng.integers(2**31))
    lo, hi = an["overbilling"]["inflation"]
    infl = rng.uniform(lo, hi, n)
    new_amt = np.round(chosen["amount"].to_numpy() * (1 + infl), 2)
    exposure = np.round(new_amt - chosen["amount"].to_numpy(), 2)
    inv.loc[chosen.index, "amount"] = new_amt
    sids = _new_schemes(
        w,
        schemes,
        "overbilling",
        n,
        chosen["supplier_k"].to_numpy(),
        chosen["invoice_date"].to_numpy(),
    )
    for i in range(n):
        schemes[-n + i]["exposure"] = float(exposure[i])
    _label(labels, "invoice", chosen["k"], sids, "overbilling")

    # billing without receipt: (a) a receipt that never happened, (b) an extra invoice on top
    rng = w.rng("scheme_no_receipt")
    n = w.scheme_count("billing_without_receipt")
    touched = set(pd.concat(labels)["document_k"])
    rec = st["rec"]
    one_rec = rec.groupby("po_k").filter(lambda g: len(g) == 1)
    cand_po = one_rec[~one_rec["po_k"].isin(touched) & one_rec["po_k"].isin(set(inv["po_k"]))]
    n_a = n // 2
    a = cand_po.sample(n=n_a, random_state=rng.integers(2**31))
    st["rec"] = rec[~rec["k"].isin(a["k"])].reset_index(drop=True)
    sup_of_po = st["po"].set_index("k")["supplier_k"]
    sids_a = _new_schemes(
        w,
        schemes,
        "billing_without_receipt",
        n_a,
        sup_of_po.loc[a["po_k"]].to_numpy(),
        a["receipt_date"].to_numpy(),
    )
    sid_of_po = dict(zip(a["po_k"], sids_a, strict=True))
    inv_a = inv[inv["po_k"].isin(a["po_k"])]
    _label(labels, "invoice", inv_a["k"], inv_a["po_k"].map(sid_of_po), "billing_without_receipt")
    _label(labels, "po", a["po_k"], sids_a, "billing_without_receipt")
    n_b = n - n_a
    last = inv[inv["po_k"] >= 0].groupby("po_k")["invoice_date"].max()
    last = last[~last.index.isin(touched) & ~last.index.isin(a["po_k"])]
    last = last[last.to_numpy().astype(D) < w.end - np.timedelta64(30, "D")]
    b = last.sample(n=n_b, random_state=rng.integers(2**31))
    po_amt = st["po"].set_index("k").loc[b.index, "po_amount"].to_numpy()
    extra = pd.DataFrame(
        {
            "supplier_k": sup_of_po.loc[b.index].to_numpy(),
            "po_k": b.index.to_numpy(),
            "invoice_date": b.to_numpy().astype(D) + days(rng.integers(3, 20, n_b)),
            "amount": np.round(po_amt * rng.uniform(0.3, 1.0, n_b), 2),
        }
    )
    extra = finish_invoices(w, extra, sup, emp, rng)
    sids_b = _new_schemes(
        w,
        schemes,
        "billing_without_receipt",
        len(extra),
        extra["supplier_k"].to_numpy(),
        extra["invoice_date"].to_numpy(),
    )
    _label(labels, "invoice", extra["k"], sids_b, "billing_without_receipt")
    st["inv"] = pd.concat([inv, extra], ignore_index=True)

    # ghost vendors: new suppliers with only non-PO invoices in round amounts
    rng = w.rng("scheme_ghost")
    n = w.scheme_count("ghost_vendor")
    gv = an["ghost_vendor"]
    ghosts = pd.DataFrame(
        {
            "k": w.keys(n),
            "category_id": rng.choice([3, 5, 8], size=n),
            "region": rng.choice(w.raw["suppliers"]["regions"], size=n),
            "onboarding_date": w.start
            + days(rng.integers(30, int((w.end - w.start).astype(int)) - 150, n)),
            "payment_terms_days": 30,
            "activity": 0.0,
            "is_ghost": True,
            "use_payroll": rng.random(n) < 0.5,
        }
    )
    st["sup"] = pd.concat([st["sup"], ghosts], ignore_index=True)
    sids = _new_schemes(
        w, schemes, "ghost_vendor", n, ghosts["k"].to_numpy(), ghosts["onboarding_date"].to_numpy()
    )
    _label(labels, "supplier", ghosts["k"], sids, "ghost_vendor")
    k_inv = rng.integers(gv["invoices"][0], gv["invoices"][1] + 1, n)
    gi = np.repeat(np.arange(n), k_inv)
    step = np.concatenate([np.cumsum(rng.integers(10, 30, k)) for k in k_inv])
    g_inv = pd.DataFrame(
        {
            "supplier_k": ghosts["k"].to_numpy()[gi],
            "po_k": -1,
            "invoice_date": next_business_day(
                ghosts["onboarding_date"].to_numpy().astype(D)[gi] + days(step)
            ),
            "amount": np.round(rng.uniform(*gv["amount_range"], len(gi)), -2),
        }
    )
    g_inv = finish_invoices(w, g_inv, st["sup"], emp, rng)
    sid_of_sup = dict(zip(ghosts["k"], sids, strict=True))
    _label(labels, "invoice", g_inv["k"], g_inv["supplier_k"].map(sid_of_sup), "ghost_vendor")
    st["inv"] = pd.concat([st["inv"], g_inv], ignore_index=True)

    # off-hours postings: non-PO invoices just below the level 1 limit, at night or on a weekend
    rng = w.rng("scheme_off_hours")
    n = w.scheme_count("off_hours_posting")
    oh = an["off_hours_posting"]
    cats = [3, 5, 8]
    supk = pick_supplier(rng, st["sup"], rng.choice(cats, size=n))
    onboard = st["sup"].set_index("k").loc[supk, "onboarding_date"].to_numpy().astype(D)
    all_days, cdf = day_weights(w)
    inv_date = draw_dates_after(rng, all_days, cdf, onboard)
    o = pd.DataFrame(
        {
            "supplier_k": supk,
            "po_k": -1,
            "invoice_date": inv_date,
            "amount": np.round(w.limits[0] * rng.uniform(*oh["share_of_threshold"], n), 2),
        }
    )
    o = finish_invoices(w, o, st["sup"], emp, rng)
    d = o["posted_ts"].to_numpy().astype(D)
    weekend = rng.random(len(o)) < 0.5
    sat = d + ((5 - weekday(d)) % 7).astype("timedelta64[D]")
    night_hour = rng.choice([20, 21, 22, 23, 0, 1, 2, 3, 4, 5], size=len(o))
    day_for = np.where(weekend, sat, d)
    hour = np.where(weekend, rng.integers(8, 20, len(o)), night_hour)
    secs = hour * 3600 + rng.integers(0, 3600, len(o))
    o["posted_ts"] = day_for.astype(S) + secs.astype("timedelta64[s]")
    o = o[o["posted_ts"].to_numpy().astype(D) <= w.end].reset_index(drop=True)
    sids = _new_schemes(
        w,
        schemes,
        "off_hours_posting",
        len(o),
        o["supplier_k"].to_numpy(),
        o["invoice_date"].to_numpy(),
    )
    _label(labels, "invoice", o["k"], sids, "off_hours_posting")
    st["inv"] = pd.concat([st["inv"], o], ignore_index=True)


def inject_duplicates(w: World, st: dict, labels, schemes) -> None:
    an = w.raw["integrity_anomalies"]
    inv = st["inv"]
    touched = set(pd.concat(labels)["document_k"])
    base_pool = inv[
        ~inv["k"].isin(touched)
        & (inv["posted_ts"].to_numpy().astype(D) < w.end - np.timedelta64(30, "D"))
    ]
    clerks = st["emp"].loc[st["emp"]["role"] == "ap_clerk", "employee_id"].to_numpy()
    out = []
    for cls, stream in (
        ("duplicate_exact", "scheme_dup_exact"),
        ("duplicate_near", "scheme_dup_near"),
    ):
        rng = w.rng(stream)
        n = w.scheme_count(cls)
        src = base_pool.sample(n=n, random_state=rng.integers(2**31))
        base_pool = base_pool.drop(src.index)
        dup = src.copy()
        if cls == "duplicate_exact":
            lo, hi = an["duplicate_exact"]["repost_lag_days"]
        else:
            lo, hi = 1, 25
            shift = days(
                rng.integers(
                    an["duplicate_near"]["date_shift_days"][0],
                    an["duplicate_near"]["date_shift_days"][1] + 1,
                    n,
                )
            )
            dup["invoice_date"] = dup["invoice_date"].to_numpy().astype(D) + shift
            dup["due_date"] = dup["due_date"].to_numpy().astype(D) + shift
            dup["invoice_number"] = [alter_number(rng, s) for s in dup["invoice_number"]]
        d = next_business_day(
            np.maximum(
                src["posted_ts"].to_numpy().astype(D) + days(rng.integers(lo, hi + 1, n)),
                dup["invoice_date"].to_numpy().astype(D) + np.timedelta64(1, "D"),
            )
        )
        dup["posted_ts"] = office_time(rng, d)
        dup["posted_by"] = rng.choice(clerks, size=n)
        dup = dup[dup["posted_ts"].to_numpy().astype(D) <= w.end].copy()
        dup["k"] = w.keys(len(dup))
        sids = _new_schemes(
            w, schemes, cls, len(dup), dup["supplier_k"].to_numpy(), dup["invoice_date"].to_numpy()
        )
        _label(labels, "invoice", dup["k"], sids, cls)
        out.append(dup)
    st["inv"] = pd.concat([inv, *out], ignore_index=True)


def alter_number(rng: np.random.Generator, number: str) -> str:
    """A near-duplicate reference: suffix, two adjacent digits swapped, or the prefix dropped."""
    choice = int(rng.integers(0, 3))
    digits = [i for i, ch in enumerate(number) if ch.isdigit()]
    if choice == 1 and len(digits) >= 2:
        pairs = [
            (a, b)
            for a, b in zip(digits, digits[1:], strict=False)
            if b == a + 1 and number[a] != number[b]
        ]
        if pairs:
            a, b = pairs[int(rng.integers(0, len(pairs)))]
            s = list(number)
            s[a], s[b] = s[b], s[a]
            return "".join(s)
    if choice == 2 and ("-" in number or "/" in number):
        sep = "-" if "-" in number else "/"
        return number.split(sep, 1)[1]
    return number + ("-1" if rng.random() < 0.5 else "A")


# ------------------------------------------------------------------------------ vendor master
def payment_runs(w: World) -> np.ndarray:
    pay = w.raw["payments"]
    first = w.start + np.timedelta64(
        int((pay["run_weekday"] - weekday(np.array([w.start]))[0]) % 7), "D"
    )
    return np.arange(first, w.end + np.timedelta64(1, "D"), 7 * pay["run_every_weeks"], dtype=D)


def assign_runs(w: World, inv: pd.DataFrame) -> np.ndarray:
    runs = payment_runs(w)
    target = inv["due_date"].to_numpy().astype(D) - np.timedelta64(
        w.raw["payments"]["pay_days_before_due"], "D"
    )
    target = np.maximum(target, inv["posted_ts"].to_numpy().astype(D))
    idx = np.searchsorted(runs, target, side="left")
    out = np.full(len(inv), np.datetime64("NaT", "D"), dtype=D)
    ok = idx < len(runs)
    out[ok] = runs[idx[ok]]
    return out


def build_vendor_master(w: World, st: dict, labels, schemes) -> None:
    """Bank accounts with legitimate changes and diversions, plus other master data changes."""
    rng = w.rng("vendor_master")
    sup, emp, inv = st["sup"], st["emp"], st["inv"]
    vm = w.raw["vendor_master"]
    clerks = emp.loc[emp["role"] == "ap_clerk", "employee_id"].to_numpy()
    approvers = emp.loc[
        (emp["role"] == "approver") & (emp["approval_level"] >= 2), "employee_id"
    ].to_numpy()
    payroll = emp["payroll_account"].to_numpy()
    inv["run_date"] = assign_runs(w, inv)
    st["inv"] = inv
    span = int((w.end - w.start).astype(int))

    # bank diversion: account changed shortly before a run by an AP clerk, no approver, then back
    an = w.raw["integrity_anomalies"]["bank_diversion"]
    rng_d = w.rng("scheme_bank_diversion")
    n = w.scheme_count("bank_diversion")
    paid = inv[inv["run_date"].notna()]
    runs_amt = paid.groupby(["supplier_k", "run_date"])["amount"].sum().reset_index()
    normal = set(sup.loc[~sup["is_ghost"], "k"])
    runs_amt = runs_amt[
        runs_amt["supplier_k"].isin(normal)
        & (runs_amt["run_date"].to_numpy().astype(D) > w.start + np.timedelta64(40, "D"))
        & (runs_amt["run_date"].to_numpy().astype(D) < w.end - np.timedelta64(40, "D"))
    ]
    runs_amt = runs_amt[runs_amt["amount"] >= runs_amt["amount"].median()]
    runs_amt = runs_amt.drop_duplicates("supplier_k")
    div = runs_amt.sample(n=n, random_state=rng_d.integers(2**31)).reset_index(drop=True)
    lo, hi = an["change_days_before_run"]
    div["change"] = div["run_date"].to_numpy().astype(D) - days(rng_d.integers(lo, hi + 1, n))
    lo, hi = an["revert_days_after"]
    div["revert"] = div["run_date"].to_numpy().astype(D) + days(rng_d.integers(lo, hi + 1, n))

    # legitimate approved changes on other suppliers
    others = sup[~sup["k"].isin(div["supplier_k"]) & ~sup["is_ghost"]]
    legit = others.sample(frac=vm["legit_bank_change_share"], random_state=rng.integers(2**31))
    lo_d = np.maximum(legit["onboarding_date"].to_numpy().astype(D), w.start) + np.timedelta64(
        10, "D"
    )
    off = (rng.random(len(legit)) * np.maximum(1, (w.end - lo_d).astype(int))).astype(int)
    legit_change = next_business_day(lo_d + days(off))

    accounts, changes = [], []
    initial_tokens = tokens(rng, len(sup), w.account_tokens)
    use_payroll = (
        sup.get("use_payroll", pd.Series(False, index=sup.index)).fillna(False).to_numpy(bool)
    )
    init_tok = np.where(use_payroll, rng.choice(payroll, size=len(sup)), initial_tokens)
    end_of = {}
    for s_k, tok, onb in zip(
        sup["k"], init_tok, sup["onboarding_date"].to_numpy().astype(D), strict=True
    ):
        a_k = w.keys(1)[0]
        accounts.append(
            {
                "k": a_k,
                "supplier_k": s_k,
                "account_number": tok,
                "valid_from": onb,
                "valid_to": None,
            }
        )
        end_of[s_k] = len(accounts) - 1
    clerk_of = rng.choice(clerks, size=len(legit))
    appr_of = rng.choice(approvers, size=len(legit))
    new_tok = tokens(rng, len(legit), w.account_tokens)
    for s_k, d, c, a, t in zip(legit["k"], legit_change, clerk_of, appr_of, new_tok, strict=True):
        accounts[end_of[s_k]]["valid_to"] = d - np.timedelta64(1, "D")
        a_k = w.keys(1)[0]
        accounts.append(
            {"k": a_k, "supplier_k": s_k, "account_number": t, "valid_from": d, "valid_to": None}
        )
        end_of[s_k] = len(accounts) - 1
        changes.append(
            {
                "k": w.keys(1)[0],
                "supplier_k": s_k,
                "change_type": "bank_account",
                "change_ts": office_time(rng, np.array([d]))[0],
                "changed_by": c,
                "approved_by": a,
                "new_bank_account_k": a_k,
            }
        )
    sids = _new_schemes(
        w, schemes, "bank_diversion", n, div["supplier_k"].to_numpy(), div["change"].to_numpy()
    )
    fraud_tok = tokens(rng_d, n, w.account_tokens)
    for i, r in div.iterrows():
        s_k = r["supplier_k"]
        orig = accounts[end_of[s_k]]
        c_d, r_d = np.datetime64(r["change"], "D"), np.datetime64(r["revert"], "D")
        orig["valid_to"] = c_d - np.timedelta64(1, "D")
        f_k, b_k = w.keys(2)
        accounts.append(
            {
                "k": f_k,
                "supplier_k": s_k,
                "account_number": fraud_tok[i],
                "valid_from": c_d,
                "valid_to": r_d - np.timedelta64(1, "D"),
            }
        )
        accounts.append(
            {
                "k": b_k,
                "supplier_k": s_k,
                "account_number": orig["account_number"],
                "valid_from": r_d,
                "valid_to": None,
            }
        )
        clerk = rng_d.choice(clerks)
        for d, a_k in ((c_d, f_k), (r_d, b_k)):
            ck = w.keys(1)[0]
            changes.append(
                {
                    "k": ck,
                    "supplier_k": s_k,
                    "change_type": "bank_account",
                    "change_ts": office_time(rng_d, np.array([d]))[0],
                    "changed_by": clerk,
                    "approved_by": None,
                    "new_bank_account_k": a_k,
                }
            )
            _label(labels, "vendor_change", [ck], sids[i], "bank_diversion")
        st.setdefault("diversions", []).append((s_k, c_d, r_d, sids[i]))

    # other master data changes (benign; 10% without an approver)
    n_other = w.cfg.count(vm["other_change_events"])
    s_k = rng.choice(sup.loc[~sup["is_ghost"], "k"].to_numpy(), size=n_other)
    d = w.start + days(rng.integers(0, span, n_other))
    has_appr = rng.random(n_other) < 0.9
    other = pd.DataFrame(
        {
            "k": w.keys(n_other),
            "supplier_k": s_k,
            "change_type": rng.choice(vm["change_types"], size=n_other),
            "change_ts": office_time(rng, next_business_day(d)),
            "changed_by": rng.choice(clerks, size=n_other),
            "approved_by": np.where(has_appr, rng.choice(approvers, size=n_other), -1),
            "new_bank_account_k": -1,
        }
    )
    ch = pd.DataFrame(changes)
    ch["approved_by"] = ch["approved_by"].fillna(-1)
    st["changes"] = pd.concat([ch, other], ignore_index=True)
    acc = pd.DataFrame(accounts)
    acc["valid_from"] = acc["valid_from"].to_numpy().astype(D)
    st["accounts"] = acc


def pay_invoices(w: World, st: dict, labels, schemes) -> None:
    """One payment per supplier and run, to the account valid on the run date."""
    inv = st["inv"]
    paid = inv[inv["run_date"].notna()]
    pay = paid.groupby(["supplier_k", "run_date"], as_index=False).agg(
        amount=("amount", "sum"), invoice_count=("k", "size")
    )
    pay["amount"] = pay["amount"].round(2)
    pay["k"] = w.keys(len(pay))
    acc = st["accounts"]
    vt = acc["valid_to"].map(
        lambda x: np.datetime64("2100-01-01") if x is None or pd.isna(x) else np.datetime64(x, "D")
    )
    acc = acc.assign(_to=vt.to_numpy().astype(D))
    m = pay.merge(
        acc[["k", "supplier_k", "valid_from", "_to"]].rename(columns={"k": "bank_account_k"}),
        on="supplier_k",
    )
    rd = m["run_date"].to_numpy().astype(D)
    m = m[(m["valid_from"].to_numpy().astype(D) <= rd) & (rd <= m["_to"].to_numpy())]
    pay = pay.merge(m[["k", "bank_account_k"]], on="k", how="left")
    clerks = st["emp"].loc[st["emp"]["role"] == "ap_clerk", "employee_id"].to_numpy()
    pay["released_by"] = w.rng("payments").choice(clerks, size=len(pay))
    key = dict(zip(zip(pay["supplier_k"], pay["run_date"], strict=True), pay["k"], strict=True))
    inv["payment_k"] = [
        key.get((s, r), -1) if pd.notna(r) else -1
        for s, r in zip(inv["supplier_k"], inv["run_date"], strict=True)
    ]
    for s_k, c_d, r_d, sid in st.get("diversions", []):
        hit = pay[
            (pay["supplier_k"] == s_k)
            & (pay["run_date"].to_numpy().astype(D) >= c_d)
            & (pay["run_date"].to_numpy().astype(D) < r_d)
        ]
        _label(labels, "payment", hit["k"], sid, "bank_diversion")
        hi = inv[inv["payment_k"].isin(hit["k"])]
        _label(labels, "invoice", hi["k"], sid, "bank_diversion")
        for s in schemes:
            if s["scheme_k"] == sid:
                s["exposure"] = float(hit["amount"].sum())
    ghost = set(st["sup"].loc[st["sup"]["is_ghost"], "k"])
    gp = pay[pay["supplier_k"].isin(ghost)]
    sid_of_sup = {
        s["supplier_k"]: s["scheme_k"] for s in schemes if s["anomaly_class"] == "ghost_vendor"
    }
    _label(labels, "payment", gp["k"], gp["supplier_k"].map(sid_of_sup), "ghost_vendor")
    st["pay"] = pay
    st["inv"] = inv


# ------------------------------------------------------------------------------ cases
def open_cases(w: World, st: dict, labels, schemes) -> pd.DataFrame:
    rng = w.rng("investigation_cases")
    iv = w.raw["investigations"]
    inv = st["inv"]
    n = w.count("investigation_cases")
    lab = pd.concat(labels)
    lab_inv = lab[lab["document_type"] == "invoice"].drop_duplicates("document_k")
    late = inv["posted_ts"].to_numpy().astype(D) < w.end - np.timedelta64(30, "D")
    pool_bad = inv[late & inv["k"].isin(lab_inv["document_k"])]
    pool_ok = inv[late & ~inv["k"].isin(lab_inv["document_k"])]
    n_bad = min(len(pool_bad), int(round(n * iv["anomalous_share"])))
    chosen = pd.concat(
        [
            pool_bad.sample(n=n_bad, random_state=rng.integers(2**31)).assign(bad=True),
            pool_ok.sample(n=n - n_bad, random_state=rng.integers(2**31)).assign(bad=False),
        ]
    )
    m = len(chosen)
    opened = chosen["posted_ts"].to_numpy().astype(D) + days(
        np.maximum(1, lognormal_days(rng, iv["open_lag_days_median"], 0.6, m))
    )
    opened = next_business_day(opened)
    closed = opened + days(
        np.maximum(1, lognormal_days(rng, iv["duration_days_median"], iv["duration_sigma"], m))
    )
    keep = opened <= w.end
    cls = lab_inv.set_index("document_k")["anomaly_class"]
    found = chosen["bad"].to_numpy() & (rng.random(m) < iv["find_prob"])
    money = ~chosen["k"].map(cls).isin(["split_purchase", "approval_bypass"]).to_numpy()
    outcome = np.where(
        found,
        np.where(
            money,
            np.where(rng.random(m) < 0.6, "recovery_requested", "referred"),
            "error_corrected",
        ),
        np.where(rng.random(m) < 0.9, "no_issue", "error_corrected"),
    )
    is_open = closed > w.end
    analysts = st["emp"].loc[st["emp"]["role"] == "analyst", "employee_id"].to_numpy()
    cases = pd.DataFrame(
        {
            "k": w.keys(m),
            "document_type": "invoice",
            "document_k": chosen["k"].to_numpy(),
            "source": np.where(rng.random(m) < 0.7, "audit_sample", "hotline"),
            "opened_date": opened,
            "closed_date": np.where(is_open, np.datetime64("NaT", "D"), closed).astype(D),
            "outcome": np.where(is_open, None, outcome),
            "analyst_id": rng.choice(analysts, size=m),
        }
    )
    return cases[keep].reset_index(drop=True)


# ------------------------------------------------------------------------------ final tables
def finalize(w: World, dims, st, cases, labels, schemes) -> GenerationResult:
    rng = w.rng("ids")
    sup, po, rec, inv, pay = st["sup"], st["po"], st["rec"], st["inv"], st["pay"]
    acc, ch, appr = st["accounts"], st["changes"], st["appr"]

    sup_id = remap(sup, rng, ["onboarding_date"])
    po_id = remap(po, rng, ["po_date"])
    rec_id = remap(rec, rng, ["receipt_date"])
    inv_id = remap(inv, rng, ["posted_ts"])
    pay = pay.assign(supplier_id=pay["supplier_k"].map(sup_id))
    pay_id = remap(pay, rng, ["run_date", "supplier_id"])
    acc_id = remap(acc, rng, ["valid_from"])
    ch_id = remap(ch, rng, ["change_ts"])
    case_id = remap(cases, rng, ["opened_date"])
    doc_id = {"po": po_id, "invoice": inv_id}
    appr = appr.assign(
        document_id=[
            doc_id[t][k] for t, k in zip(appr["document_type"], appr["document_k"], strict=True)
        ]
    )
    appr_id = remap(appr, rng, ["approval_ts"])

    def nullable(series: pd.Series, mapping: dict) -> pd.Series:
        return series.map(mapping).astype("Int64")

    dim_supplier = pd.DataFrame(
        {
            "supplier_id": sup["k"].map(sup_id),
            "supplier_name": "",
            "category_id": sup["category_id"].astype(int),
            "region": sup["region"],
            "onboarding_date": pd.to_datetime(sup["onboarding_date"]),
            "payment_terms_days": sup["payment_terms_days"].astype(int),
        }
    ).sort_values("supplier_id", ignore_index=True)
    dim_supplier["supplier_name"] = [f"Supplier {i:05d}" for i in dim_supplier["supplier_id"]]

    vendor_bank_account = pd.DataFrame(
        {
            "bank_account_id": acc["k"].map(acc_id),
            "supplier_id": acc["supplier_k"].map(sup_id),
            "account_number": acc["account_number"],
            "valid_from": pd.to_datetime(acc["valid_from"]),
            "valid_to": pd.to_datetime(acc["valid_to"]),
        }
    ).sort_values("bank_account_id", ignore_index=True)

    vendor_change_event = pd.DataFrame(
        {
            "change_id": ch["k"].map(ch_id),
            "supplier_id": ch["supplier_k"].map(sup_id),
            "change_type": ch["change_type"],
            "change_ts": pd.to_datetime(ch["change_ts"]),
            "changed_by": ch["changed_by"].astype(int),
            "approved_by": ch["approved_by"].replace(-1, np.nan).astype("Int64"),
            "new_bank_account_id": nullable(ch["new_bank_account_k"], acc_id),
        }
    ).sort_values("change_id", ignore_index=True)

    purchase_order = pd.DataFrame(
        {
            "po_id": po["k"].map(po_id),
            "supplier_id": po["supplier_k"].map(sup_id),
            "requester_id": po["requester_id"].astype(int),
            "buyer_id": po["buyer_id"].astype(int),
            "department_id": po["department_id"].astype(int),
            "category_id": po["category_id"].astype(int),
            "po_date": pd.to_datetime(po["po_date"]),
            "po_amount": po["po_amount"].round(2),
        }
    ).sort_values("po_id", ignore_index=True)

    approval = pd.DataFrame(
        {
            "approval_id": appr["k"].map(appr_id),
            "document_type": appr["document_type"],
            "document_id": appr["document_id"].astype(int),
            "approver_id": appr["approver_id"].astype(int),
            "approval_ts": pd.to_datetime(appr["approval_ts"]),
        }
    ).sort_values("approval_id", ignore_index=True)

    goods_receipt = pd.DataFrame(
        {
            "receipt_id": rec["k"].map(rec_id),
            "po_id": rec["po_k"].map(po_id),
            "receipt_date": pd.to_datetime(rec["receipt_date"]),
            "received_amount": rec["received_amount"].round(2),
        }
    ).sort_values("receipt_id", ignore_index=True)

    invoice = pd.DataFrame(
        {
            "invoice_id": inv["k"].map(inv_id),
            "supplier_id": inv["supplier_k"].map(sup_id),
            "po_id": nullable(inv["po_k"], po_id),
            "invoice_number": inv["invoice_number"],
            "invoice_date": pd.to_datetime(inv["invoice_date"]),
            "posted_ts": pd.to_datetime(inv["posted_ts"]),
            "due_date": pd.to_datetime(inv["due_date"]),
            "amount": inv["amount"].round(2),
            "posted_by": inv["posted_by"].astype(int),
            "payment_id": nullable(inv["payment_k"], pay_id),
        }
    ).sort_values("invoice_id", ignore_index=True)

    payment = pd.DataFrame(
        {
            "payment_id": pay["k"].map(pay_id),
            "supplier_id": pay["supplier_id"],
            "bank_account_id": pay["bank_account_k"].map(acc_id),
            "payment_date": pd.to_datetime(pay["run_date"]),
            "amount": pay["amount"].round(2),
            "invoice_count": pay["invoice_count"].astype(int),
            "released_by": pay["released_by"].astype(int),
        }
    ).sort_values("payment_id", ignore_index=True)

    investigation_case = pd.DataFrame(
        {
            "case_id": cases["k"].map(case_id),
            "document_type": cases["document_type"],
            "document_id": cases["document_k"].map(inv_id),
            "source": cases["source"],
            "opened_date": pd.to_datetime(cases["opened_date"]),
            "closed_date": pd.to_datetime(cases["closed_date"]),
            "outcome": cases["outcome"],
            "analyst_id": cases["analyst_id"].astype(int),
        }
    ).sort_values("case_id", ignore_index=True)

    # ground truth
    id_maps = {
        "invoice": inv_id,
        "po": po_id,
        "payment": pay_id,
        "supplier": sup_id,
        "vendor_change": ch_id,
        "receipt": rec_id,
    }
    lab = pd.concat(labels, ignore_index=True)
    sc = pd.DataFrame(schemes)
    if "exposure" not in sc:
        sc["exposure"] = np.nan
    scheme_id = remap(
        sc.assign(start_date=pd.to_datetime(sc["start_date"])),
        rng,
        ["start_date", "anomaly_class"],
        key="scheme_k",
    )
    # exposure of the money schemes from final amounts
    inv_amt = dict(zip(inv["k"], inv["amount"], strict=True))
    first_inv = lab[lab["document_type"] == "invoice"].groupby("scheme_k")["document_k"].apply(list)
    exposure = []
    for _, s in sc.iterrows():
        cls = s["anomaly_class"]
        if cls in ("split_purchase", "approval_bypass"):
            exposure.append(0.0)
        elif cls in ("overbilling", "bank_diversion") and pd.notna(s.get("exposure")):
            exposure.append(float(s["exposure"]))
        else:
            exposure.append(float(sum(inv_amt[k] for k in first_inv.get(s["scheme_k"], []))))
    gt_scheme = pd.DataFrame(
        {
            "scheme_id": sc["scheme_k"].map(scheme_id),
            "anomaly_class": sc["anomaly_class"],
            "supplier_id": sc["supplier_k"].map(sup_id),
            "start_date": pd.to_datetime(sc["start_date"]),
            "exposure": np.round(exposure, 2),
        }
    ).sort_values("scheme_id", ignore_index=True)
    gt_document_label = (
        pd.DataFrame(
            {
                "document_type": lab["document_type"],
                "document_id": [
                    id_maps[t].get(k)
                    for t, k in zip(lab["document_type"], lab["document_k"], strict=True)
                ],
                "scheme_id": lab["scheme_k"].map(scheme_id),
                "anomaly_class": lab["anomaly_class"],
            }
        )
        .dropna(subset=["document_id"])
        .astype({"document_id": int, "scheme_id": int})
        .drop_duplicates()
        .sort_values(["document_type", "document_id", "scheme_id"], ignore_index=True)
    )
    tables = {
        **dims,
        "dim_supplier": dim_supplier,
        "vendor_bank_account": vendor_bank_account,
        "vendor_change_event": vendor_change_event,
        "purchase_order": purchase_order,
        "approval": approval,
        "goods_receipt": goods_receipt,
        "invoice": invoice,
        "payment": payment,
        "investigation_case": investigation_case,
    }
    return GenerationResult(
        tables=tables, ground_truth={"gt_scheme": gt_scheme, "gt_document_label": gt_document_label}
    )
