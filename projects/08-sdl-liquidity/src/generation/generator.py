"""SDL Liquidity synthetic dataset generator (raw treasury tables and ground truth).

The world is built in the order of cause and effect (docs/assumptions.md):

1. Customers (segment, terms, size, how late they pay) and suppliers (terms). Events are planted and
   labelled in ground truth only: customer payment deterioration and supplier terms squeezes.
2. Customer invoices follow a seasonal, growing weekly volume; each invoice is paid on its due date
   plus a right-skewed delay that belongs to the customer (disputed invoices are paid very late,
   some never). The payment date is therefore caused by the invoice and the customer, and a later
   payment moves cash later (the cash ledger is built from these dates).
3. Supplier invoices follow the revenue three weeks ahead (purchases lead sales); the company pays
   them close to the due date. Payroll (every second Friday), operating expenses, capital projects
   and the amortization of two term loans complete the outflows.
4. The cash ledger is built from those facts. Customer receipts land in two collection accounts that
   are swept to the operating account the next business day; payroll and capex/debt accounts are funded the
   business day before they pay. A revolving credit facility is drawn when total cash falls under
   the minimum cash policy and repaid when cash is ample; its interest is paid at month end.
5. The daily bank balance of each account is the opening balance plus the account's ledger flows.

Money is built in cents so that opening balance plus flows equals closing balance exactly.
Identifiers are assigned in time order with a random tie-break, so an identifier never reveals
whether a customer, supplier or invoice was touched by an event. Ground truth never enters a
published table.
"""

# ruff: noqa: E501  (long config-style rows read better unwrapped)
from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.synthetic_core import (
    DatasetGenerator,
    GenerationContext,
    GenerationResult,
    build_calendar,
)

FLOW_TYPES = (
    "receipt",
    "supplier_payment",
    "payroll",
    "operating_expense",
    "capex",
    "debt_principal",
    "debt_interest",
    "revolver_draw",
    "revolver_repay",
    "transfer_in",
    "transfer_out",
)
ACCOUNTS = [
    # account_id, name, role
    (1, "Operating account", "operating"),
    (2, "Collections North", "collections"),
    (3, "Collections South", "collections"),
    (4, "Payroll account", "payroll"),
    (5, "Capex and debt service", "disbursement"),
    (6, "Treasury reserve", "reserve"),
]


def split_counts(shares, n: int, minimum: int = 0) -> list[int]:
    """Integer counts that sum to n, at least `minimum` each, largest remainder on the rest."""
    k = len(shares)
    rest = n - minimum * k
    if rest < 0:
        raise ValueError(f"{n} items cannot give {minimum} to each of {k} groups")
    raw = np.asarray(shares, dtype=float) / sum(shares) * rest
    base = np.floor(raw).astype(int)
    order = np.argsort(-(raw - base), kind="stable")
    base[order[: rest - base.sum()]] += 1
    return [int(b) + minimum for b in base]


def to_business_day(day: np.ndarray) -> np.ndarray:
    """Day offsets (0 = the Monday start date): Saturday and Sunday move to Monday."""
    d = np.asarray(day, dtype=np.int64)
    dow = d % 7
    return d + np.where(dow == 5, 2, np.where(dow == 6, 1, 0))


def prev_business_day(day: np.ndarray) -> np.ndarray:
    d = np.asarray(day, dtype=np.int64)
    dow = d % 7
    return d - np.where(dow == 0, 3, np.where(dow == 6, 2, 1))


class World:
    def __init__(self, ctx: GenerationContext) -> None:
        self.ctx = ctx
        self.cfg = ctx.config
        self.raw = ctx.config.raw
        self.seeds = ctx.seeds
        self.start = pd.Timestamp(self.raw["generation"]["start_date"])
        end = pd.Timestamp(self.raw["generation"]["end_date"])
        self.n_days = int((end - self.start).days) + 1
        assert self.start.weekday() == 0 and self.n_days % 7 == 0, "whole Monday-start weeks"
        self.n_weeks = self.n_days // 7
        self.lb_weeks = int(np.ceil(self.raw["receivables"]["lookback_days"] / 7))

    def rng(self, name: str) -> np.random.Generator:
        return self.seeds.rng(name)

    def count(self, name: str, minimum: int = 1) -> int:
        return self.cfg.count(self.raw["entities_demo"][name], minimum)

    def date(self, day) -> pd.DatetimeIndex:
        return self.start + pd.to_timedelta(np.asarray(day), unit="D")

    def level(self, week) -> np.ndarray:
        """Relative weekly invoicing level: yearly growth times seasonality (peak month)."""
        rc = self.raw["receivables"]
        w = np.asarray(week, dtype=float)
        month = (self.start + pd.to_timedelta(w * 7, unit="D")).month.to_numpy()
        seas = 1 + rc["seasonality"]["amplitude"] * np.cos(
            2 * np.pi * (month - rc["seasonality"]["peak_month"]) / 12.0
        )
        return (1 + rc["growth_per_year"]) ** (w / 52.0) * seas


def build_period(w: World) -> pd.DataFrame:
    months = pd.period_range(w.start, w.start + pd.Timedelta(days=w.n_days - 1), freq="M")
    return pd.DataFrame(
        {
            "period_key": [p.year * 100 + p.month for p in months],
            "year": [p.year for p in months],
            "quarter": [(p.month - 1) // 3 + 1 for p in months],
            "month": [p.month for p in months],
            "month_label": [p.start_time.strftime("%b %Y") for p in months],
            "period_start": [p.start_time.normalize() for p in months],
            "period_end": [p.end_time.normalize() for p in months],
        }
    )


# ------------------------------------------------------------------------------ counterparties
def build_customers(w: World):
    r, rc = w.rng("customers"), w.raw["receivables"]
    n = w.cfg.count(w.raw["entities_demo"]["customers"], w.raw["min_customers"])
    segs = w.raw["segments"]
    counts = split_counts([s["share"] for s in segs], n, minimum=1)
    seg_idx = r.permutation(np.repeat(np.arange(len(segs)), counts))
    terms = np.zeros(n, dtype=int)
    bias = np.zeros(n)
    sd = np.zeros(n)
    wt = np.zeros(n)
    med = np.zeros(n)
    for k, s in enumerate(segs):
        m = seg_idx == k
        terms[m] = r.choice(s["terms_days"], m.sum())
        bias[m] = r.uniform(*s["bias_days"], m.sum())
        sd[m] = r.uniform(*s["sd_days"], m.sum())
        wt[m] = s["weight"]
        med[m] = s["invoice_median"]
    wt = wt * np.exp(r.normal(0, rc["customer_weight_sigma"], n))
    med = med * np.exp(r.normal(0, rc["customer_scale_sigma"], n))
    region = r.integers(0, len(w.raw["regions"]), n)
    dim = pd.DataFrame(
        {
            "customer_id": np.arange(1, n + 1),
            "customer_name": [f"Customer {i:04d}" for i in range(1, n + 1)],
            "segment": [segs[k]["name"] for k in seg_idx],
            "region": [w.raw["regions"][k] for k in region],
            "payment_terms_days": terms,
        }
    )
    return dim, {"bias": bias, "sd": sd, "weight": wt, "median": med, "region": region}


def build_suppliers(w: World):
    r, rp = w.rng("suppliers"), w.raw["payables"]
    n = w.cfg.count(w.raw["entities_demo"]["suppliers"], w.raw["min_suppliers"])
    terms = r.choice(rp["terms_days"], n)
    cats = ["Materials", "Logistics", "Services", "Utilities & facilities"]
    cat = r.choice(cats, n, p=[0.55, 0.15, 0.20, 0.10])
    wt = np.exp(r.normal(0, rp["supplier_weight_sigma"], n))
    med = np.exp(r.normal(0, rp["supplier_scale_sigma"], n))
    dim = pd.DataFrame(
        {
            "supplier_id": np.arange(1, n + 1),
            "supplier_name": [f"Supplier {i:04d}" for i in range(1, n + 1)],
            "category": cat,
            "payment_terms_days": terms.astype(int),
        }
    )
    return dim, {"weight": wt, "scale": med, "terms": terms}


def draw_events(w: World, n_cust: int, n_sup: int, cust_ids_weight: np.ndarray):
    """Event parameters per customer/supplier and the label table (ground truth only)."""
    r, ev = w.rng("events"), w.raw["events"]
    labels = []
    c_start = np.full(n_cust, -1)
    c_shift = np.zeros(n_cust)
    k = max(1, int(round(ev["customer_deterioration"]["share"] * n_cust)))
    for c in r.choice(n_cust, min(k, n_cust), replace=False):
        c_start[c] = int(r.integers(*ev["customer_deterioration"]["start_week"]))
        c_shift[c] = r.uniform(*ev["customer_deterioration"]["shift_days"])
        labels.append(
            (
                "customer_deterioration",
                "customer",
                int(c) + 1,
                int(c_start[c]),
                w.n_weeks,
                float(c_shift[c]),
            )
        )
    s_start = np.full(n_sup, -1)
    k = max(1, int(round(ev["supplier_terms_squeeze"]["share"] * n_sup)))
    cut = float(ev["supplier_terms_squeeze"]["terms_cut_days"])
    for s in r.choice(n_sup, min(k, n_sup), replace=False):
        s_start[s] = int(r.integers(*ev["supplier_terms_squeeze"]["start_week"]))
        labels.append(
            ("supplier_terms_squeeze", "supplier", int(s) + 1, int(s_start[s]), w.n_weeks, cut)
        )
    lab = pd.DataFrame(
        labels, columns=["event_type", "entity", "entity_id", "start_week", "end_week", "magnitude"]
    )
    lab.insert(0, "event_id", np.arange(1, len(lab) + 1))
    return {"c_start": c_start, "c_shift": c_shift, "s_start": s_start, "cut": cut}, lab


# ------------------------------------------------------------------------------ invoices
def _weekly_counts(w: World, rng, target: int, shift_weeks: int) -> tuple[np.ndarray, np.ndarray]:
    weeks = np.arange(-w.lb_weeks, w.n_weeks)
    lev = w.level(weeks + shift_weeks)
    inside = weeks >= 0
    rate = target / lev[inside].sum()
    return weeks, rng.poisson(rate * lev)


def _day_in_week(rng, weeks: np.ndarray, counts: np.ndarray) -> np.ndarray:
    wk = np.repeat(weeks, counts)
    return wk * 7 + rng.integers(0, 5, len(wk))  # Monday to Friday


def build_receivables(w: World, cust, ctruth, evs):
    r, rc = w.rng("receivables"), w.raw["receivables"]
    weeks, counts = _weekly_counts(w, r, w.count("receivables"), 0)
    inv_day = _day_in_week(r, weeks, counts)
    n = len(inv_day)
    p = ctruth["weight"] / ctruth["weight"].sum()
    c = r.choice(len(p), n, p=p)
    amount = ctruth["median"][c] * np.exp(r.normal(0, rc["invoice_sigma"], n))
    terms = cust["payment_terms_days"].to_numpy()[c]
    due = inv_day + terms
    # delay: customer mean (plus a planted deterioration) and a right-skewed deviation
    active = (evs["c_start"][c] >= 0) & (due >= evs["c_start"][c] * 7)
    s = rc["delay_skew_sigma"]
    dev = np.exp(s * r.standard_normal(n)) - np.exp(s * s / 2)
    delay = ctruth["bias"][c] + evs["c_shift"][c] * active + ctruth["sd"][c] * dev
    disputed = r.random(n) < rc["dispute_probability"]
    delay = delay + np.where(disputed, r.uniform(*rc["dispute_extra_days"], n), 0.0)
    never = disputed & (r.random(n) < rc["dispute_never_paid_share"])
    delay = np.clip(np.round(delay), rc["min_delay_days"], rc["max_delay_days"]).astype(int)
    pay = np.maximum(to_business_day(due + delay), inv_day + 1)
    true_delay = pay - due
    # an invoice issued before the start belongs to the history only if still open at the start
    keep = (inv_day >= 0) | never | (pay >= 0)
    order = np.lexsort((r.random(n), inv_day))
    order = order[keep[order]]
    rid = np.arange(1, len(order) + 1)
    inv_d, due_d, pay_d, amt = inv_day[order], due[order], pay[order], amount[order]
    unpaid = never[order] | (pay_d >= w.n_days)
    df = pd.DataFrame(
        {
            "receivable_id": rid,
            "customer_id": c[order] + 1,
            "invoice_date": w.date(inv_d),
            "due_date": w.date(due_d),
            "terms_days": terms[order],
            "amount": np.round(amt, 2).clip(1.0),
            "paid_date": pd.Series(w.date(pay_d)).where(~unpaid),
            "carried_in": (inv_d < 0).astype(int),
        }
    )
    truth = pd.DataFrame(
        {
            "receivable_id": rid,
            "true_delay_days": true_delay[order],
            "disputed": disputed[order].astype(int),
            "never_paid": never[order].astype(int),
        }
    )
    return (
        df,
        truth,
        {
            "inv": inv_d,
            "pay": pay_d,
            "unpaid": unpaid,
            "cust": c[order],
            "amt": df["amount"].to_numpy(),
        },
    )


def build_payables(w: World, sup, strue, evs, receivable_window_total: float):
    r, rp = w.rng("payables"), w.raw["payables"]
    weeks, counts = _weekly_counts(w, r, w.count("payables"), rp["purchase_lead_weeks"])
    inv_day = _day_in_week(r, weeks, counts)
    n = len(inv_day)
    p = strue["weight"] / strue["weight"].sum()
    s = r.choice(len(p), n, p=p)
    rel = strue["scale"][s] * np.exp(r.normal(0, rp["invoice_sigma"], n))
    squeeze = (evs["s_start"][s] >= 0) & (inv_day >= evs["s_start"][s] * 7)
    terms = strue["terms"][s] - np.where(squeeze, evs["cut"], 0).astype(int)
    due = inv_day + terms
    d = rp["pay_delay"]
    delay = np.clip(np.round(r.normal(d["mean"], d["sd"], n)), d["min"], d["max"]).astype(int)
    pay = np.maximum(to_business_day(due + delay), inv_day + 1)
    keep = (inv_day >= 0) | (pay >= 0)
    order = np.lexsort((r.random(n), inv_day))
    order = order[keep[order]]
    in_win = inv_day[order] >= 0
    scale = rp["cogs_ratio"] * receivable_window_total / rel[order][in_win].sum()
    amt = np.maximum(np.round(rel[order] * scale, 2), 1.0)
    inv_d, due_d, pay_d = inv_day[order], due[order], pay[order]
    unpaid = pay_d >= w.n_days
    df = pd.DataFrame(
        {
            "payable_id": np.arange(1, len(order) + 1),
            "supplier_id": s[order] + 1,
            "invoice_date": w.date(inv_d),
            "due_date": w.date(due_d),
            "terms_days": terms[order],
            "amount": amt,
            "paid_date": pd.Series(w.date(pay_d)).where(~unpaid),
            "carried_in": (inv_d < 0).astype(int),
        }
    )
    return df, {"pay": pay_d, "unpaid": unpaid, "amt": amt}


# ------------------------------------------------------------------------------ other outflows
def month_days(w: World, day_of_month: int, step: int = 1) -> np.ndarray:
    months = pd.period_range(w.start, w.start + pd.Timedelta(days=w.n_days - 1), freq="M")[::step]
    out = []
    for p in months:
        dom = min(day_of_month, p.days_in_month)
        out.append((p.start_time + pd.Timedelta(days=dom - 1) - w.start).days)
    return to_business_day(np.array(out))


def build_payroll(w: World, rbar: float):
    r, pr, rc = w.rng("payroll"), w.raw["payroll"], w.raw["receivables"]
    first = (pd.Timestamp(pr["first_payday"]) - w.start).days
    days = np.arange(first, w.n_days, 14)
    year = w.date(days).year.to_numpy() - w.start.year
    wk = days / 7.0
    growth = ((1 + rc["growth_per_year"]) ** (wk / 52.0)) ** pr["headcount_growth_share_of_revenue"]
    amt = 2 * pr["weekly_ratio"] * rbar * growth * (1 + pr["raise_each_january"]) ** year
    amt = amt * (1 + r.normal(0, pr["noise_sd"], len(days)))
    return pd.DataFrame(
        {
            "payroll_id": np.arange(1, len(days) + 1),
            "pay_date": w.date(days),
            "amount": np.round(amt, 2),
        }
    )


def build_opex(w: World, rbar: float):
    r = w.rng("opex")
    rows = []
    for item in w.raw["operating_expenses"]:
        cad, base = item["cadence"], item["weekly_ratio"] * rbar
        if cad == "monthly":
            days, mult = month_days(w, item["day"]), 52 / 12
        elif cad == "quarterly":
            qd = month_days(w, item["day"])
            m = w.date(qd).month.to_numpy()
            days, mult = qd[np.isin(m, (1, 4, 7, 10))], 13.0
        else:
            days, mult = np.arange(item["day"], w.n_days, 7), 1.0
        amt = base * mult * np.clip(1 + r.normal(0, item["noise_sd"], len(days)), 0.2, None)
        rows += [(item["category"], int(d), float(a)) for d, a in zip(days, amt, strict=True)]
    df = pd.DataFrame(rows, columns=["category", "day", "amount"]).sort_values(["day", "category"])
    return pd.DataFrame(
        {
            "expense_id": np.arange(1, len(df) + 1),
            "expense_date": w.date(df["day"].to_numpy()),
            "category": df["category"].to_numpy(),
            "amount": np.round(df["amount"].to_numpy(), 2),
        }
    )


def build_capex(w: World, rbar: float):
    r, cx = w.rng("capex"), w.raw["capex"]
    n_proj = w.cfg.count(cx["projects_demo"], 2)
    total = cx["weekly_ratio"] * rbar * w.n_weeks
    size = np.exp(r.normal(0, cx["sigma"], n_proj))
    size = size / size.sum() * total
    rows = []
    for j in range(n_proj):
        start = int(r.integers(10, w.n_days - 30))
        k = int(r.integers(cx["installments"][0], cx["installments"][1] + 1))
        parts = np.full(k, size[j] / k)
        for i in range(k):
            d = int(to_business_day(np.array([start + 30 * i]))[0])
            if d < w.n_days:
                rows.append((j + 1, i + 1, d, float(parts[i])))
    df = pd.DataFrame(rows, columns=["project_id", "installment", "day", "amount"]).sort_values(
        ["day", "project_id"]
    )
    return pd.DataFrame(
        {
            "capex_id": np.arange(1, len(df) + 1),
            "project_id": df["project_id"].to_numpy(),
            "installment": df["installment"].to_numpy(),
            "payment_date": w.date(df["day"].to_numpy()),
            "amount": np.round(df["amount"].to_numpy(), 2),
        }
    )


def build_debt(w: World, rbar: float):
    d = w.raw["debt"]
    annual = rbar * 52
    dims, rows = [], []
    last_bd = []
    for p in pd.period_range(w.start, periods=60, freq="M"):
        me = (p.end_time.normalize() - w.start).days
        last_bd.append(int(me - ({5: 1, 6: 2}.get(me % 7, 0))))
    for f in d["term_loans"]:
        principal0 = f["outstanding_years_of_revenue"] * annual
        m = f["remaining_months"]
        bal = principal0
        pay = principal0 / m
        for i in range(m):
            interest = bal * f["annual_rate"] / 12
            bal -= pay
            rows.append(
                (
                    f["facility_id"],
                    last_bd[i],
                    round(pay, 2),
                    round(interest, 2),
                    round(max(bal, 0.0), 2),
                )
            )
        mat = w.date(np.array([last_bd[m - 1]]))[0]
        dims.append(
            (f["facility_id"], f["name"], "term_loan", f["annual_rate"], round(principal0, 2), mat)
        )
    rv = d["revolver"]
    limit = round(rv["limit_years_of_revenue"] * annual, 2)
    dims.append((rv["facility_id"], rv["name"], "revolver", rv["annual_rate"], limit, pd.NaT))
    fac = pd.DataFrame(
        dims,
        columns=[
            "facility_id",
            "facility_name",
            "facility_type",
            "annual_rate",
            "amount_limit",
            "maturity_date",
        ],
    )
    sch = pd.DataFrame(
        rows, columns=["facility_id", "day", "principal_due", "interest_due", "balance_after"]
    )
    sch = sch.sort_values(["day", "facility_id"], ignore_index=True)
    sched = pd.DataFrame(
        {
            "schedule_id": np.arange(1, len(sch) + 1),
            "facility_id": sch["facility_id"].to_numpy(),
            "due_date": w.date(sch["day"].to_numpy()),
            "principal_due": sch["principal_due"].to_numpy(),
            "interest_due": sch["interest_due"].to_numpy(),
            "balance_after": sch["balance_after"].to_numpy(),
        }
    )
    return fac, sched, limit, rv["annual_rate"]


# ------------------------------------------------------------------------------ ledger
def cents(x) -> np.ndarray:
    return np.round(np.asarray(x, dtype=float) * 100).astype(np.int64)


def build_ledger(
    w: World, cust_region, recv, ctr, pay, ptr, payroll, opex, capex, sched, rev_rate, limit
):
    """All external flows, the revolver loop, internal transfers and the daily bank balances."""
    r, tr = w.rng("ledger"), w.raw["treasury"]
    parts = []  # (day, account, flow_type, cents (signed), customer_id, supplier_id, facility_id, source_id)

    def add(day, acct, flow, signed, cust=0, sup=0, fac=0, src=0):
        n = len(day)
        parts.append(
            pd.DataFrame(
                {
                    "day": np.asarray(day, dtype=np.int64),
                    "account_id": np.broadcast_to(np.asarray(acct, dtype=np.int64), n).copy(),
                    "flow_type": flow,
                    "cents": np.asarray(signed, dtype=np.int64),
                    "customer_id": np.broadcast_to(np.asarray(cust, dtype=np.int64), n).copy(),
                    "supplier_id": np.broadcast_to(np.asarray(sup, dtype=np.int64), n).copy(),
                    "facility_id": np.broadcast_to(np.asarray(fac, dtype=np.int64), n).copy(),
                    "source_id": np.broadcast_to(np.asarray(src, dtype=np.int64), n).copy(),
                }
            )
        )

    paid = ~recv["unpaid"] & (recv["pay"] < w.n_days)
    rid = np.flatnonzero(paid)
    add(recv["pay"][paid], 2 + cust_region[recv["cust"][paid]], "receipt", cents(recv["amt"][paid]),
        cust=recv["cust"][paid] + 1, src=rid + 1)  # fmt: skip
    pm = ~ptr["unpaid"]
    pid = np.flatnonzero(pm)
    add(ptr["pay"][pm], 1, "supplier_payment", -cents(ptr["amt"][pm]),
        sup=pay["supplier_id"].to_numpy()[pm], src=pid + 1)  # fmt: skip
    pr_day = (payroll["pay_date"] - w.start).dt.days.to_numpy()
    add(pr_day, 4, "payroll", -cents(payroll["amount"]), src=payroll["payroll_id"].to_numpy())
    ox_day = (opex["expense_date"] - w.start).dt.days.to_numpy()
    add(ox_day, 1, "operating_expense", -cents(opex["amount"]), src=opex["expense_id"].to_numpy())
    cx_day = (capex["payment_date"] - w.start).dt.days.to_numpy()
    add(cx_day, 5, "capex", -cents(capex["amount"]), src=capex["capex_id"].to_numpy())
    sc = sched[sched["due_date"] <= w.date(np.array([w.n_days - 1]))[0]]
    dd = (sc["due_date"] - w.start).dt.days.to_numpy()
    add(
        dd,
        5,
        "debt_principal",
        -cents(sc["principal_due"]),
        fac=sc["facility_id"].to_numpy(),
        src=sc["schedule_id"].to_numpy(),
    )
    add(
        dd,
        5,
        "debt_interest",
        -cents(sc["interest_due"]),
        fac=sc["facility_id"].to_numpy(),
        src=sc["schedule_id"].to_numpy(),
    )
    ext = pd.concat(parts, ignore_index=True)

    # ---- minimum cash policy, opening cash and the revolver loop
    outflow_week = -ext.loc[ext["cents"] < 0, "cents"].sum() / 100.0 / w.n_weeks
    min_cash = round(tr["min_cash_weeks_of_outflows"] * outflow_week, 2)
    opening_op = round(tr["opening_cash_weeks_of_outflows"] * outflow_week, 2)
    monthly_ds = float(
        sc.loc[sc["due_date"] < w.start + pd.Timedelta(days=31), ["principal_due", "interest_due"]]
        .sum()
        .sum()
    )
    reserve = round(tr["reserve_months_of_debt_service"] * monthly_ds, 2)
    net = np.zeros(w.n_days, dtype=np.int64)
    np.add.at(net, ext["day"].to_numpy(), ext["cents"].to_numpy())
    dates = w.date(np.arange(w.n_days))
    me_flag = np.zeros(w.n_days, dtype=bool)
    nxt_month = np.append(dates.month.to_numpy()[1:], 0) != dates.month.to_numpy()
    dow = np.arange(w.n_days) % 7
    # last weekday of the month: the last day of the month that is Monday to Friday
    last_of_month = np.flatnonzero(nxt_month)
    for d in last_of_month:
        if not dates[d].is_month_end:
            continue  # the history ends inside a month: its interest is not paid yet
        k = d - ({5: 1, 6: 2}.get(int(dow[d]), 0))
        me_flag[k] = True
    cash = int(round((opening_op + reserve) * 100))
    drawn, accrual = 0, 0.0
    limit_c, min_c = int(round(limit * 100)), int(round(min_cash * 100))
    rnd = int(tr["draw_round"] * 100)
    rev_rows = []
    for i in range(w.n_days):
        cash += int(net[i])
        accrual += drawn * rev_rate / 365.0
        if me_flag[i] and accrual > 0:
            pay_c = int(round(accrual))
            cash -= pay_c
            rev_rows.append((i, "debt_interest", -pay_c))
            accrual = 0.0
        if cash < min_c and drawn < limit_c:
            need = int(np.ceil((tr["revolver_draw_target"] * min_c - cash) / rnd) * rnd)
            draw = min(need, limit_c - drawn)
            cash += draw
            drawn += draw
            rev_rows.append((i, "revolver_draw", draw))
        elif cash > tr["revolver_repay_above"] * min_c and drawn > 0:
            rep = int(np.floor((cash - tr["revolver_repay_to"] * min_c) / rnd) * rnd)
            rep = min(rep, drawn)
            if rep > 0:
                cash -= rep
                drawn -= rep
                rev_rows.append((i, "revolver_repay", -rep))
    if rev_rows:
        rr = pd.DataFrame(rev_rows, columns=["day", "flow_type", "cents"])
        fac = 3
        add(rr["day"], 1, rr["flow_type"].to_numpy(), rr["cents"], fac=fac)
    ext = pd.concat(parts, ignore_index=True)

    # ---- internal transfers: weekly sweep of the collection accounts, funding of payroll and capex/debt
    tparts = []
    tid = 0

    def transfer(day, src, dst, amount_c):
        nonlocal tid
        n = len(day)
        ids = np.arange(tid + 1, tid + n + 1)
        tid += n
        for acct, sign, flow in ((src, -1, "transfer_out"), (dst, 1, "transfer_in")):
            tparts.append(
                pd.DataFrame(
                    {
                        "day": day, "account_id": acct, "flow_type": flow, "cents": sign * np.asarray(amount_c),
                        "customer_id": 0, "supplier_id": 0, "facility_id": 0, "source_id": ids,
                    }
                )
            )  # fmt: skip

    for acct in (2, 3):
        x = ext[(ext["account_id"] == acct) & (ext["flow_type"] == "receipt")]
        if len(x):
            nd = x["day"].to_numpy()
            nxt = nd + np.where(
                nd % 7 == 4, 3, 1
            )  # swept to the operating account the next business day
            g = x.assign(sweep=nxt).groupby("sweep")["cents"].sum()
            transfer(g.index.to_numpy(), acct, 1, g.to_numpy())
    for acct in (4, 5):
        x = ext[(ext["account_id"] == acct) & (ext["cents"] < 0)]
        g = x.groupby("day")["cents"].sum()
        fund_day = np.maximum(prev_business_day(g.index.to_numpy()), 0)
        f = pd.DataFrame({"day": fund_day, "c": -g.to_numpy()}).groupby("day")["c"].sum()
        transfer(f.index.to_numpy(), 1, acct, f.to_numpy())
    led = pd.concat([ext, *tparts], ignore_index=True)
    led = led[led["day"] < w.n_days]
    order = np.lexsort((r.random(len(led)), led["day"].to_numpy()))
    led = led.iloc[order].reset_index(drop=True)
    txn = pd.DataFrame(
        {
            "txn_id": np.arange(1, len(led) + 1),
            "txn_date": w.date(led["day"].to_numpy()),
            "account_id": led["account_id"].to_numpy(),
            "flow_type": led["flow_type"].to_numpy(),
            "amount": led["cents"].to_numpy() / 100.0,
            "customer_id": led["customer_id"].where(led["customer_id"] > 0).astype("Int64"),
            "supplier_id": led["supplier_id"].where(led["supplier_id"] > 0).astype("Int64"),
            "facility_id": led["facility_id"].where(led["facility_id"] > 0).astype("Int64"),
            "source_id": led["source_id"].where(led["source_id"] > 0).astype("Int64"),
        }
    )
    # ---- daily bank balances
    opening = {1: int(round(opening_op * 100)), 6: int(round(reserve * 100))}
    bal_rows = []
    for acct, _, _ in ACCOUNTS:
        x = led[led["account_id"] == acct]
        flow = np.zeros(w.n_days, dtype=np.int64)
        infl = np.zeros(w.n_days, dtype=np.int64)
        outf = np.zeros(w.n_days, dtype=np.int64)
        if len(x):
            np.add.at(flow, x["day"].to_numpy(), x["cents"].to_numpy())
            pos = x[x["cents"] > 0]
            neg = x[x["cents"] < 0]
            np.add.at(infl, pos["day"].to_numpy(), pos["cents"].to_numpy())
            np.add.at(outf, neg["day"].to_numpy(), -neg["cents"].to_numpy())
        close = opening.get(acct, 0) + np.cumsum(flow)
        open_ = np.concatenate([[opening.get(acct, 0)], close[:-1]])
        bal_rows.append(
            pd.DataFrame(
                {
                    "account_id": acct,
                    "balance_date": dates,
                    "opening_balance": open_ / 100.0,
                    "total_inflows": infl / 100.0,
                    "total_outflows": outf / 100.0,
                    "closing_balance": close / 100.0,
                }
            )
        )
    bank = pd.concat(bal_rows, ignore_index=True)
    acct_dim = pd.DataFrame(
        {
            "account_id": [a[0] for a in ACCOUNTS],
            "account_name": [a[1] for a in ACCOUNTS],
            "role": [a[2] for a in ACCOUNTS],
            "opening_balance": [
                opening_op if a[0] == 1 else reserve if a[0] == 6 else 0.0 for a in ACCOUNTS
            ],
        }
    )
    policy = pd.DataFrame(
        [
            {
                "policy_id": 1,
                "min_cash": min_cash,
                "revolver_limit": limit,
                "revolver_rate": rev_rate,
                "avg_weekly_outflows": round(outflow_week, 2),
            }
        ]
    )
    return txn, bank, acct_dim, policy


class LiquidityGenerator(DatasetGenerator):
    project = "08-sdl-liquidity"

    def generate(self, ctx: GenerationContext) -> GenerationResult:
        w = World(ctx)
        cust, ctruth = build_customers(w)
        sup, strue = build_suppliers(w)
        evs, events = draw_events(w, len(cust), len(sup), ctruth["weight"])
        recv, rtruth, rinfo = build_receivables(w, cust, ctruth, evs)
        win = recv["invoice_date"] >= w.start
        rbar = float(recv.loc[win, "amount"].sum()) / w.n_weeks
        pay, pinfo = build_payables(w, sup, strue, evs, float(recv.loc[win, "amount"].sum()))
        payroll = build_payroll(w, rbar)
        opex = build_opex(w, rbar)
        capex = build_capex(w, rbar)
        fac, sched, limit, rate = build_debt(w, rbar)
        txn, bank, acct, policy = build_ledger(
            w, ctruth["region"], rinfo, ctruth, pay, pinfo, payroll, opex, capex, sched, rate, limit
        )
        cal = build_calendar(w.cfg.start_date, w.cfg.end_date)
        tables = {
            "dim_period": build_period(w),
            "dim_calendar": cal,
            "dim_customer": cust,
            "dim_supplier": sup,
            "dim_bank_account": acct,
            "dim_debt_facility": fac,
            "dim_treasury_policy": policy,
            "receivable": recv,
            "payable": pay,
            "payroll_run": payroll,
            "operating_expense": opex,
            "capex_payment": capex,
            "debt_schedule": sched,
            "cash_transaction": txn,
            "bank_balance": bank,
        }
        truth = pd.DataFrame(
            {
                "customer_id": np.arange(1, len(cust) + 1),
                "true_bias_days": np.round(ctruth["bias"], 2),
                "true_sd_days": np.round(ctruth["sd"], 2),
                "deteriorated": (evs["c_start"] >= 0).astype(int),
            }
        )
        ground_truth = {
            "gt_event": events,
            "gt_customer_truth": truth,
            "gt_receivable_truth": rtruth,
        }
        return GenerationResult(tables=tables, ground_truth=ground_truth)
