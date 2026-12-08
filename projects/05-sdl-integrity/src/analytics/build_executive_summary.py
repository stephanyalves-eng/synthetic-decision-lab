"""Write reports/executive/executive_summary.md from the pipeline outputs.

Usage (repository root, venv active; the demo dataset must exist):
    python projects/05-sdl-integrity/src/analytics/build_executive_summary.py --env demo

Every number in the summary is computed here: KPIs from the reference files the build writes
(`reports/quality/kpi_*`), the case log against the alerts from the curated tables, detection
results from the evaluation files (`reports/evaluation/`), triage results from the scenario CSVs.
No ground-truth table is read. The A3 report, the case study, the post draft and the README quote
these figures, and a test checks that the quoted figures still match. Synthetic data, analytical
estimates and simulated scenarios only; an alert is a suspicion, not a finding.
"""

# ruff: noqa: E501  (long report strings)
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
import yaml

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]

NOTICE = (
    "*Synthetic data for portfolio demonstration. The company, its suppliers and its schemes are "
    "simulated; money is in currency units (CU). An alert is a suspicion that deserves a look, not "
    "a finding of fraud. Scheme labels are injected synthetic patterns used only to evaluate the "
    "methods (`data_origin = analytical_estimate`); triage results are simulations "
    "(`data_origin = scenario`). None of them is an audit or regulatory finding.*"
)
METHODS = [
    ("rules_any", "Rules (any hit)"),
    ("rules_high", "Rules (high tier only)"),
    ("iforest", "Isolation Forest"),
    ("combined", "Rules or model"),
    ("random", "Random (baseline)"),
    ("top_amount", "Largest amounts (baseline)"),
]
CLASSES = {
    "approval_bypass": "Approval bypass",
    "bank_diversion": "Bank diversion",
    "billing_without_receipt": "Billing without receipt",
    "duplicate_exact": "Exact duplicate",
    "duplicate_near": "Near duplicate",
    "ghost_vendor": "Ghost vendor",
    "off_hours_posting": "Off-hours posting",
    "overbilling": "Overbilling",
    "split_purchase": "Split purchase",
}
SCENARIOS = ["T1", "T2", "T3", "T4", "T5"]


def _m(x: float, d: int = 2, sign: bool = False) -> str:
    """Millions of CU."""
    return f"{x / 1e6:{'+' if sign else ''}.{d}f} M"


def _pct(x: float, d: int = 1, sign: bool = False) -> str:
    return f"{100 * x:{'+' if sign else ''}.{d}f}%"


def _pp(x: float) -> str:
    """A share difference in percentage points, without a negative zero."""
    return f"{round(100 * x, 1) + 0.0:+.1f}"


def _n(x: float) -> str:
    return f"{x:,.0f}"


def compute(env: str = "demo") -> dict:
    """All figures used in the summary and in the documents that quote it."""
    q, e = PROJECT / "reports" / "quality", PROJECT / "reports" / "evaluation"
    cur, raw = PROJECT / "data" / "curated", PROJECT / "data" / "raw"
    years = pd.read_csv(q / f"kpi_yearly_{env}.csv").set_index("year")
    window = pd.read_csv(q / f"kpi_window_{env}.csv").iloc[0]
    cats = pd.read_csv(q / f"kpi_by_category_{env}.csv")
    names = pd.read_parquet(raw / "dim_category.parquet").set_index("category_id")["category_name"]
    cats["category"] = cats["category_id"].map(names)

    # the company's case log against the rule alerts: both are synthetic facts, no label is read
    cases = pd.read_parquet(cur / "case_fact.parquet")
    risk = pd.read_parquet(cur / "invoice_risk.parquet", columns=["invoice_id", "rule_count"])
    cases = cases.merge(risk, on="invoice_id", how="left", validate="many_to_one")
    cases["alerted"] = cases["rule_count"].fillna(0) > 0
    closed = cases[cases["outcome"].notna()]
    finding = closed["outcome"] != "no_issue"

    cfg = yaml.safe_load((PROJECT / "config.yaml").read_text(encoding="utf-8"))
    ev = pd.read_csv(e / f"model_evaluation_{env}.csv")
    rc = pd.read_csv(e / f"recall_by_class_{env}.csv")
    rp = pd.read_csv(e / f"rule_precision_{env}.csv").set_index("rule_id")
    skpi = pd.read_csv(e / f"scenario_kpi_{env}.csv")
    delta = pd.read_csv(e / f"scenario_delta_{env}.csv")
    return {
        "years": years,
        "window": window,
        "cats": cats,
        "cases": cases,
        "case_alerted_share": cases["alerted"].mean(),
        "finding_alerted": finding[closed["alerted"]].mean(),
        "finding_other": finding[~closed["alerted"]].mean(),
        "closed_alerted": int(closed["alerted"].sum()),
        "closed_other": int((~closed["alerted"]).sum()),
        "test": ev[ev["split"] == "test"].set_index("method"),
        "rc": rc[rc["split"] == "test"],
        "rp": rp,
        "skpi": skpi,
        "delta": delta,
        "triage": cfg["triage"],
        "families": {r["rule_id"]: r["family"] for r in cfg["detection"]["rules"]},
    }


def _s(skpi: pd.DataFrame, key: str, kpi: str) -> pd.Series:
    return skpi[(skpi["scenario_key"] == key) & (skpi["kpi"] == kpi)].iloc[0]


def _d(delta: pd.DataFrame, key: str, kpi: str) -> pd.Series:
    return delta[(delta["scenario_key"] == key) & (delta["kpi"] == kpi)].iloc[0]


def _recall(rc: pd.DataFrame, cls: str, method: str) -> float:
    return float(rc[(rc["anomaly_class"] == cls) & (rc["method"] == method)]["recall"].iloc[0])


def render(env: str = "demo") -> str:
    d = compute(env)
    y, w, t, rc, sk, dl = d["years"], d["window"], d["test"], d["rc"], d["skpi"], d["delta"]
    yrs = [int(i) for i in y.index]
    first, last = yrs[0], yrs[-1]

    def row(label: str, col: str, fmt) -> str:
        return f"| {label} | " + " | ".join(fmt(y.loc[i, col]) for i in yrs) + f" | {fmt(w[col])} |"

    # the narrative below states these; fail rather than print a sentence the data contradicts
    ghost_rules, ghost_if = (
        _recall(rc, "ghost_vendor", "rules_any"),
        _recall(rc, "ghost_vendor", "iforest"),
    )
    over_comb = _recall(rc, "overbilling", "combined")
    assert ghost_if > ghost_rules and over_comb < 0.5
    assert t.loc["rules_any", "precision"] > t.loc["iforest", "precision"]
    assert t.loc["rules_any", "recall"] > t.loc["iforest", "recall"]
    assert d["finding_alerted"] > 3 * d["finding_other"]
    share = {k: _s(sk, k, "exposure_found_share")["mean"] for k in SCENARIOS}
    t3 = _d(dl, "T3", "exposure_found_share")
    assert t3["ci_low"] <= 0 <= t3["ci_high"]  # the combined queue finds the same exposure as T1
    assert share["T4"] > share["T5"] > share["T1"] > share["T2"]
    found = {k: _s(sk, k, "true_hits")["mean"] for k in SCENARIOS}
    assert found["T5"] > found["T1"] > found["T4"]
    rp = d["rp"]
    big = rp.drop(index="IF", errors="ignore")["hits"].idxmax()
    assert rp.loc[big, "exposure_yield"] < 0.01 and d["families"][big] == "policy"

    out = [
        f"# SDL Integrity executive summary (demo data, {first} to {last})",
        "",
        NOTICE,
        "",
        "Generated by `src/analytics/build_executive_summary.py` from the pipeline outputs; "
        "do not edit by hand.",
        "",
        "## Accounts payable, by year",
        "",
        "| KPI | " + " | ".join(str(i) for i in yrs) + " | Both years |",
        "|---|" + "---|" * (len(yrs) + 1),
        row("Invoices", "invoice_count", _n),
        row("Invoice value (CU)", "invoice_value", _m),
        row("Alerted invoices", "alerted_invoice_count", _n),
        row("Alert rate", "alert_rate", _pct),
        row("Alerted invoice value (CU)", "alerted_invoice_value", _m),
        row("Unmatched invoice rate", "unmatched_invoice_rate", _pct),
        row("Policy exception rate (POs)", "policy_exception_rate", _pct),
        row("High-risk payment exposure (CU)", "high_risk_payment_exposure", _m),
        row("Cases opened", "cases_opened", _n),
        row("Resolution time (days)", "exception_resolution_time", lambda v: f"{v:.1f}"),
        row("Case finding rate", "case_finding_rate", _pct),
        "",
        f"Twelve rules raised alerts on {_n(w['alerted_invoice_count'])} of {_n(w['invoice_count'])} "
        f"invoices ({_pct(w['alert_rate'])}), worth {_m(w['alerted_invoice_value'])} of "
        f"{_m(w['invoice_value'])}. Payments of {_m(w['high_risk_payment_exposure'])} carried a "
        "high-severity hit on the payment or an invoice it settled.",
        "",
        "## Where the alerts fall",
        "",
        "| Spend category | Invoice value (CU) | Alert rate | Alerted value (CU) | Policy exception rate |",
        "|---|---|---|---|---|",
    ]
    cats = d["cats"].sort_values("alerted_invoice_value", ascending=False)
    for _, r in cats.iterrows():
        out.append(
            f"| {r['category']} | {_m(r['invoice_value'])} | {_pct(r['alert_rate'])} | "
            f"{_m(r['alerted_invoice_value'])} | "
            + (
                _pct(r["policy_exception_rate"])
                if pd.notna(r["policy_exception_rate"])
                else "no POs"
            )
            + " |"
        )
    top2 = cats.head(2)
    top2_share = top2["alerted_invoice_value"].sum() / cats["alerted_invoice_value"].sum()
    out += [
        "",
        f"{top2.iloc[0]['category']} and {top2.iloc[1]['category']} hold {_pct(top2_share)} of the "
        "alerted value.",
        "",
        "## The case log against the alerts",
        "",
        f"The company opened {_n(len(d['cases']))} cases from audit samples and hotline tips. Only "
        f"{_pct(d['case_alerted_share'])} of them concern an invoice the rules alert on. Of the "
        f"closed cases, those on an alerted invoice ended with a finding (error corrected, recovery "
        f"requested or referred) in {_pct(d['finding_alerted'])} of cases ({d['closed_alerted']} "
        f"cases), the others in {_pct(d['finding_other'])} ({d['closed_other']} cases). The case "
        "outcomes are the company's records, not the scheme labels.",
        "",
        "## Detection, test months 2025-H2 (analytical estimates against injected schemes)",
        "",
        f"{_n(t.loc['rules_any', 'invoices'])} invoices, {_n(t.loc['rules_any', 'positives'])} in a "
        f"scheme (prevalence {_pct(t.loc['rules_any', 'prevalence'])}). The Isolation Forest was "
        "fitted on 2024 without labels; its threshold flags as many invoices as the rules on the "
        "validation months, and the baselines get the rules' budget.",
        "",
        "| Method | Flagged | Precision | Recall | False positive rate | Exposure capture |",
        "|---|---|---|---|---|---|",
    ]
    for k, name in METHODS:
        r = t.loc[k]
        out.append(
            f"| {name} | {_n(r['flagged'])} | {_pct(r['precision'])} | {_pct(r['recall'])} | "
            f"{_pct(r['false_positive_rate'], 2)} | {_pct(r['exposure_capture'])} |"
        )
    extra = t.loc["combined", "flagged"] / t.loc["rules_any", "flagged"] - 1
    out += [
        "",
        f"- The rules lead: precision {_pct(t.loc['rules_any', 'precision'])} and recall "
        f"{_pct(t.loc['rules_any', 'recall'])}, against {_pct(t.loc['iforest', 'precision'])} and "
        f"{_pct(t.loc['iforest', 'recall'])} for the model and {_pct(t.loc['random', 'precision'])} "
        "precision for random picks.",
        f"- The model adds what the rules miss: it flags {_pct(ghost_if)} of ghost-vendor invoices, "
        f"the rules {_pct(ghost_rules)}. Rules or model reach {_pct(t.loc['combined', 'recall'])} "
        f"recall with {_pct(extra)} more flags.",
        f"- Overbilling stays hard for every method ({_pct(over_comb)} recall for rules or model): "
        "a modest markup on a real purchase looks like a price change.",
        f"- {big}, the busiest rule ({_n(rp.loc[big, 'hits'])} validation invoices), catches "
        f"policy breaks (precision {_pct(rp.loc[big, 'precision'])}) that carry almost no money at "
        f"risk (exposure yield {_pct(rp.loc[big, 'exposure_yield'])}).",
        "",
        "## Investigation triage, 2025-H2 (simulated)",
        "",
    ]
    tr = d["triage"]
    out += [
        f"The test months replayed through an investigation queue of {tr['capacity_per_week']} "
        f"investigations a week on average (T4 and T5: +50%), {tr['replications']} paired "
        "replications. Means; differences to T1 in percentage points with their 95% interval.",
        "",
        "| Scenario | Investigations | Scheme invoices found | Hit rate | Share of test exposure found | Difference to T1 |",
        "|---|---|---|---|---|---|",
    ]
    for k in SCENARIOS:
        inv, hits, hr = (_s(sk, k, x)["mean"] for x in ("investigated", "true_hits", "hit_rate"))
        name = _s(sk, k, "investigated")["scenario_name"]
        if k == "T1":
            diff = "reference"
        else:
            r = _d(dl, k, "exposure_found_share")
            diff = f"{_pp(r['delta_mean'])} pp ({_pp(r['ci_low'])} to {_pp(r['ci_high'])})"
        out.append(
            f"| {k} {name} | {_n(inv)} | {_n(hits)} | {_pct(hr)} | {_pct(share[k])} | {diff} |"
        )
    out += [
        "",
        f"- With today's capacity, working the rule alerts by severity (T1) finds {_pct(share['T1'])} "
        f"of the test exposure; the model alone (T2) {_pct(share['T2'])}.",
        f"- Adding the model to the queue at the same capacity (T3) finds the same exposure "
        f"({_pct(share['T3'])}) but opens {_n(found['T1'] - found['T3'])} fewer scheme invoices: it "
        "chases large amounts.",
        f"- Half again as many investigators find {_pct(share['T5'])} with the rules (T5) and "
        f"{_pct(share['T4'])} with rules and model (T4). T5 opens the most scheme invoices "
        f"({_n(found['T5'])}).",
        "",
        "## Recommendations",
        "",
        "1. Feed the rule alerts into case selection: today most cases start from audit samples and "
        "tips, and cases on alerted invoices end with a finding far more often.",
        f"2. Keep the rules as the first line of the queue; route {big} (many alerts, little money "
        "at risk) to a policy review rather than to investigators.",
        "3. Add the anomaly model as a second queue for the patterns rules do not describe (ghost "
        "vendors), not as a replacement, and set its threshold on alert volume the team can work.",
        "4. Treat overbilling as a contract and price-check problem: no alert here finds it reliably.",
        "5. If the team grows, measure exposure found and scheme invoices found together; the two "
        "rank the queues differently.",
        "",
        "## What this does not show",
        "",
        "Synthetic data, not a real company. The schemes and the rules have the same author, so rule "
        "recall is an upper bound; real schemes adapt to controls. Labels are known only because "
        "they were injected; on a real ledger the evaluation would need case outcomes. The "
        "Isolation Forest score is not a probability. The triage simulation ignores case effort, "
        "linked cases and partial recovery. One seed and one synthetic world. See "
        "`docs/model_card.md`.",
        "",
    ]
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="demo")
    args = ap.parse_args()
    target = PROJECT / "reports" / "executive" / "executive_summary.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(args.env), encoding="utf-8", newline="\n")
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
