"""SDL Integrity KPI registry: definitions and reference implementations.

Definitions are in docs/kpi_definitions.md section 5 and must not drift from this file. Every
aggregate is a count, a sum or a ratio of sums over the curated rows of the selection (never an
average of ratios). The Python values are the reference that the DAX measures must reproduce (M5).

Selection: one month (`month`, a period key such as 202403) or one year (`year`), optionally one
spend category (`category`) or supplier (`supplier`). Model KPIs read `model_evaluation` for one
`method` and `split` (default split: test); they are NaN when a month, year, category or supplier is
selected, because the evaluation is per split. Alerts are suspicions, not findings. Synthetic data.
"""

# ruff: noqa: E501  (the registry holds long definition strings)
from __future__ import annotations

import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry, safe_divide
from sdl.reporting_utils import kpi_catalog_markdown

NAN = float("nan")
WINDOW_END = pd.Timestamp("2025-12-31")
POLICY_RULES = ("R03", "R04", "R05")
DUPLICATE_RULES = ("R01", "R02")


def _ratio(n, d) -> float:
    return float(safe_divide(float(n), float(d)))


def _period(df: pd.DataFrame, col: str, month, year) -> pd.DataFrame:
    if month is not None:
        df = df[df[col] == month]
    if year is not None:
        df = df[df[col] // 100 == year]
    return df


def _scope(df: pd.DataFrame, category, supplier) -> pd.DataFrame:
    if category is not None:
        df = df[df["category_id"] == category]
    if supplier is not None:
        df = df[df["supplier_id"] == supplier]
    return df


def _as_of(month, year) -> pd.Timestamp:
    if month is not None:
        return pd.Period(f"{month // 100}-{month % 100:02d}", "M").end_time.normalize()
    if year is not None:
        return pd.Timestamp(f"{year}-12-31")
    return WINDOW_END


def select(
    curated: dict[str, pd.DataFrame],
    month: int | None = None,
    year: int | None = None,
    category: int | None = None,
    supplier: int | None = None,
    method: str | None = None,
    split: str = "test",
) -> dict:
    """Rows of each curated table that belong to the selection."""

    def pick(name: str, col: str = "period_key") -> pd.DataFrame:
        return _scope(_period(curated[name], col, month, year), category, supplier)

    cases = _scope(curated["case_fact"], category, supplier)
    as_of = _as_of(month, year)
    ev = curated.get("model_evaluation")
    model = None
    if (
        ev is not None
        and method is not None
        and month is None
        and year is None
        and category is None
        and supplier is None
    ):
        model = ev[(ev["method"] == method) & (ev["split"] == split)]
    return {
        "invoice": pick("invoice_risk"),
        "alert": pick("alert"),
        "po": pick("po_risk"),
        "payment": pick("payment_risk"),
        "opened": _period(cases, "opened_period_key", month, year),
        "closed": _period(cases[cases["closed_date"].notna()], "closed_period_key", month, year),
        "backlog": cases[
            (cases["opened_date"] <= as_of)
            & (cases["closed_date"].isna() | (cases["closed_date"] > as_of))
        ],
        "model": model,
    }


# ---------------------------------------------------------------- KPI functions
def invoice_count(s) -> float:
    return float(len(s["invoice"]))


def invoice_value(s) -> float:
    return float(s["invoice"]["amount"].sum())


def alert_count(s) -> float:
    return float(len(s["alert"]))


def duplicate_invoice_alerts(s) -> float:
    return float(s["alert"]["rule_id"].isin(DUPLICATE_RULES).sum())


def _alerted(s) -> pd.DataFrame:
    return s["invoice"][s["invoice"]["rule_count"] > 0]


def alerted_invoice_count(s) -> float:
    return float(len(_alerted(s)))


def alerted_invoice_value(s) -> float:
    return float(_alerted(s)["amount"].sum())


def alert_rate(s) -> float:
    return _ratio(len(_alerted(s)), len(s["invoice"]))


def _unmatched(s) -> pd.DataFrame:
    return s["invoice"][s["invoice"]["match_status"].isin(["price_variance", "no_receipt"])]


def unmatched_invoice_value(s) -> float:
    return float(_unmatched(s)["amount"].sum())


def unmatched_invoice_rate(s) -> float:
    po_inv = s["invoice"][s["invoice"]["has_po"]]
    return _ratio(_unmatched(s)["amount"].sum(), po_inv["amount"].sum())


def po_count(s) -> float:
    return float(len(s["po"]))


def policy_exception_rate(s) -> float:
    return _ratio(s["po"]["has_policy_exception"].sum(), len(s["po"]))


def payment_value(s) -> float:
    return float(s["payment"]["amount"].sum())


def high_risk_payment_exposure(s) -> float:
    p = s["payment"]
    return float(p.loc[p["is_high_risk"], "amount"].sum())


def cases_opened(s) -> float:
    return float(len(s["opened"]))


def exception_resolution_time(s) -> float:
    c = s["closed"]
    return _ratio(c["resolution_days"].sum(), len(c))


def investigation_backlog(s) -> float:
    return float(len(s["backlog"]))


def case_finding_rate(s) -> float:
    c = s["closed"]
    return _ratio((c["outcome"] != "no_issue").sum(), len(c))


def _m(s, col: str) -> float:
    m = s["model"]
    return NAN if m is None or not len(m) else float(m[col].sum())


def model_precision(s) -> float:
    return _ratio(_m(s, "tp"), _m(s, "tp") + _m(s, "fp")) if s["model"] is not None else NAN


def model_recall(s) -> float:
    return _ratio(_m(s, "tp"), _m(s, "tp") + _m(s, "fn")) if s["model"] is not None else NAN


def false_positive_rate(s) -> float:
    return _ratio(_m(s, "fp"), _m(s, "fp") + _m(s, "tn")) if s["model"] is not None else NAN


def exposure_capture(s) -> float:
    return (
        _ratio(_m(s, "exposure_flagged"), _m(s, "exposure_total"))
        if s["model"] is not None
        else NAN
    )


# ---------------------------------------------------------------- registry
def build_registry() -> KpiRegistry:
    reg = KpiRegistry()

    def add(
        key, name, fn, definition, formula, grain, unit, better, folder, filters="", behavior=""
    ):
        reg.register(
            KpiDefinition(
                key=key,
                name=name,
                definition=definition,
                formula=formula,
                grain=grain,
                unit=unit,
                higher_is_better=better,
                display_folder=folder,
                filters=filters,
                behavior=behavior,
                compute=fn,
            )
        )

    vol, exc, cas, mod = "Volume", "Exceptions and alerts", "Case resolution", "Model performance"
    f_inv = "Month or year of AP posting; spend category; supplier."
    add("invoice_count", "Invoices", invoice_count,
        "Supplier invoices posted by AP.", "count(invoice)", "invoice", "count", None, vol, f_inv)  # fmt: skip
    add("invoice_value", "Invoice Value", invoice_value,
        "Amount of the invoices posted.", "sum(invoice.amount)", "invoice", "CU", None, vol, f_inv)  # fmt: skip
    add("alert_count", "Alerts", alert_count,
        "Rule alerts raised: one per rule and document (invoice, purchase order or payment).",
        "count(alert)", "alert", "count", None, exc,
        "Month of the alert date (posting, PO or payment date); category; supplier.",
        "An alert is a suspicion that deserves a look, never a finding.")  # fmt: skip
    add("duplicate_invoice_alerts", "Duplicate Invoice Alerts", duplicate_invoice_alerts,
        "Alerts of the duplicate rules: exact (R01) and near (R02) duplicates.",
        "count(alert where rule in R01, R02)", "alert", "count", False, exc,
        "Month of posting; category; supplier.")  # fmt: skip
    add("alerted_invoice_count", "Alerted Invoices", alerted_invoice_count,
        "Invoices with at least one rule hit of their own, of their purchase order or of their payment.",
        "count(invoice where rule_count > 0)", "invoice", "count", None, exc, f_inv,
        "Payment rules reach an invoice when it is paid, after posting.")  # fmt: skip
    add("alerted_invoice_value", "Alerted Invoice Value", alerted_invoice_value,
        "Amount of the alerted invoices.", "sum(amount where rule_count > 0)", "invoice", "CU", None, exc, f_inv)  # fmt: skip
    add("alert_rate", "Alert Rate", alert_rate,
        "Share of invoices that are alerted.", "Alerted Invoices / Invoices", "invoice", "ratio", None, exc, f_inv,
        "NaN when there is no invoice in the selection.")  # fmt: skip
    add("unmatched_invoice_value", "Unmatched Invoice Value", unmatched_invoice_value,
        "Amount of PO invoices that fail the three-way match: billed above what was received beyond tolerance, or with nothing received.",
        "sum(amount where match_status in price_variance, no_receipt)", "invoice", "CU", False, exc, f_inv,
        "Non-PO invoices are outside the match (match_status no_po).")  # fmt: skip
    add("unmatched_invoice_rate", "Unmatched Invoice Rate", unmatched_invoice_rate,
        "Unmatched invoice value as a share of the value of PO invoices.",
        "Unmatched Invoice Value / sum(amount of PO invoices)", "invoice", "ratio", False, exc, f_inv)  # fmt: skip
    add("po_count", "Purchase Orders", po_count,
        "Purchase orders raised.", "count(purchase_order)", "purchase order", "count", None, vol,
        "Month of the PO date; category; supplier.")  # fmt: skip
    add("policy_exception_rate", "Policy Exception Rate", policy_exception_rate,
        "Share of purchase orders with a policy alert: split below a limit (R03), approved above the approver's limit (R04) or self-approved (R05).",
        "POs with an R03, R04 or R05 alert / POs", "purchase order", "ratio", False, exc,
        "Month of the PO date; category; supplier.", "A policy exception is a breach of the delegation of authority, not a loss.")  # fmt: skip
    add("payment_value", "Payment Value", payment_value,
        "Amount paid.", "sum(payment.amount)", "payment", "CU", None, vol, "Month of the payment date; category; supplier.")  # fmt: skip
    add("high_risk_payment_exposure", "High-Risk Payment Exposure", high_risk_payment_exposure,
        "Amount of payments that carry a high-severity rule hit, on the payment itself (R08, R09) or on any invoice it pays (R01, R04, R05).",
        "sum(payment.amount where is_high_risk)", "payment", "CU", False, exc,
        "Month of the payment date; category; supplier.", "Each payment counts once whatever the number of hits.")  # fmt: skip
    add("cases_opened", "Cases Opened", cases_opened,
        "Investigation cases opened by the synthetic company (sample audits and hotline tips).",
        "count(case where opened in the selection)", "case", "count", None, cas,
        "Month of opening; category and supplier of the reviewed invoice.")  # fmt: skip
    add("exception_resolution_time", "Exception Resolution Time", exception_resolution_time,
        "Mean days from opening to closing, over the cases closed in the selection.",
        "sum(closed_date - opened_date) / count(closed cases)", "case", "days", False, cas,
        "Month of closing; category; supplier.", "Open cases are excluded (they count in the backlog).")  # fmt: skip
    add("investigation_backlog", "Investigation Backlog", investigation_backlog,
        "Cases opened on or before the last day of the selection and not closed by then.",
        "count(case where opened <= end and (closed is null or closed > end))", "case", "count", False, cas,
        "End = last day of the month, 31 December of the year, or 2025-12-31 for the whole window; category; supplier.")  # fmt: skip
    add("case_finding_rate", "Case Finding Rate", case_finding_rate,
        "Share of closed cases whose outcome is not no_issue (error corrected, recovery requested or referred).",
        "closed cases with outcome <> no_issue / closed cases", "case", "ratio", None, cas,
        "Month of closing; category; supplier.", "Referred means sent to a further review; it is not a fraud finding.")  # fmt: skip
    f_mod = "One method and one split (train, validation, test); NaN with a month, year, category or supplier selected."
    add("model_precision", "Model Precision", model_precision,
        "Share of flagged invoices that belong to an injected scheme.", "TP / (TP + FP)", "method x split", "ratio", True, mod, f_mod,
        "Compare with the prevalence: with about 2% positives, chance precision is about 2%.")  # fmt: skip
    add("model_recall", "Model Recall", model_recall,
        "Share of scheme invoices that are flagged.", "TP / (TP + FN)", "method x split", "ratio", True, mod, f_mod)  # fmt: skip
    add("false_positive_rate", "False Positive Rate", false_positive_rate,
        "Share of clean invoices that are flagged.", "FP / (FP + TN)", "method x split", "ratio", False, mod, f_mod)  # fmt: skip
    add("exposure_capture", "Exposure Capture", exposure_capture,
        "Share of the injected money at risk that sits on flagged invoices.",
        "exposure on flagged scheme invoices / all scheme exposure", "method x split", "ratio", True, mod, f_mod,
        "Policy schemes have no exposure and do not count here.")  # fmt: skip
    return reg


REGISTRY_KEYS = [k.key for k in build_registry()]


def compute_all(curated, **selection) -> dict[str, float]:
    sel = select(curated, **selection)
    return {k.key: k.compute(sel) for k in build_registry()}


def compute_monthly(curated, **selection) -> pd.DataFrame:
    months = sorted(curated["invoice_risk"]["period_key"].unique())
    frame = pd.DataFrame({m: compute_all(curated, month=int(m), **selection) for m in months}).T
    frame.index.name = "period_key"
    return frame


def compute_yearly(curated, **selection) -> pd.DataFrame:
    years = sorted((curated["invoice_risk"]["period_key"] // 100).unique())
    frame = pd.DataFrame({y: compute_all(curated, year=int(y), **selection) for y in years}).T
    frame.index.name = "year"
    return frame


def compute_by_category(curated) -> pd.DataFrame:
    rows = []
    for c in sorted(curated["invoice_risk"]["category_id"].unique()):
        rows.append({"category_id": int(c), **compute_all(curated, category=int(c))})
    return pd.DataFrame(rows)


def compute_models(curated) -> pd.DataFrame:
    ev = curated["model_evaluation"]
    rows = []
    for method, split in ev[["method", "split"]].drop_duplicates().itertuples(index=False):
        rows.append(
            {"method": method, "split": split, **compute_all(curated, method=method, split=split)}
        )
    return pd.DataFrame(rows)


CATALOG_INTRO = """Every KPI is a count, a sum or a ratio of sums over the curated rows of the selection
(`invoice_risk`, `alert`, `po_risk`, `payment_risk`, `case_fact`, `model_evaluation`), so a month,
a category or a supplier is always the sum of its parts. The three-way match, the alert taxonomy and
the evaluation rules are in [kpi_definitions.md](kpi_definitions.md); the verification tests are in
`tests/unit/test_intg_kpis.py` (hand-computed fixtures) and `tests/integration/test_intg_curated.py`
(independent pandas rebuild of the rules from the raw tables). An alert is a suspicion, never a
finding, and model KPIs measure agreement with injected synthetic schemes, not with real fraud."""


def render_catalog() -> str:
    return kpi_catalog_markdown(build_registry(), "SDL Integrity: KPI catalog", CATALOG_INTRO)


__all__ = ["build_registry", "compute_all", "compute_monthly", "compute_yearly", "select"]
