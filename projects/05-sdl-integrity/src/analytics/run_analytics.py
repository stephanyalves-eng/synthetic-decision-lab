"""Run the SDL Integrity analytics: detection evaluation (M4) and the triage scenarios.

Ground truth is passed only to the evaluation functions (labels per invoice, exposure), never to
the model or the rules. Output tables: model_score, model_evaluation, recall_by_class, pr_curve,
rule_precision (analytical_estimate) and triage_run, scenario_kpi, scenario_delta (scenario).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd

from sdl.scenario_engine import DataOrigin, tag_origin
from sdl.synthetic_core import SeedFactory

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


det = _load("sdl_integrity_detection", HERE / "detection.py")
tri = _load("sdl_integrity_triage", PROJECT / "src/simulation/triage.py")


def rule_arrival(tables: dict, curated: dict) -> pd.Series:
    """Alert date of each alerted invoice: posting when an invoice or PO rule hits, else payment."""
    hits = curated["invoice_rule_hit"]
    level = {r["rule_id"]: r["level"] for r in _rules(curated)}
    h = hits.assign(level=hits["rule_id"].map(level))
    early = set(h.loc[h["level"] != "payment", "invoice_id"])
    risk = curated["invoice_risk"].set_index("invoice_id")
    pay = tables["payment"].set_index("payment_id")["payment_date"]
    out = {}
    for inv in h["invoice_id"].unique():
        if inv in early:
            out[inv] = risk.at[inv, "posted_date"]
        else:
            out[inv] = pay.get(int(risk.at[inv, "payment_id"]), risk.at[inv, "posted_date"])
    return pd.Series(out)


def _rules(curated) -> list[dict]:
    a = curated["alert"][["rule_id", "document_type"]].drop_duplicates()
    return [{"rule_id": r, "level": d} for r, d in a.itertuples(index=False)]


def run_analytics(cfg, tables: dict, curated: dict, gt: dict):
    seeds = SeedFactory(cfg.seed)
    ms, ev = det.score_invoices(curated, gt, cfg, seeds)
    evaluation = det.evaluate(ev)
    rbc = det.recall_by_class(ev)
    pr = det.pr_curve(ev, cfg.raw["model"]["pr_curve_points"])
    prec = det.rule_precision(ev, curated["invoice_rule_hit"])
    ms["priority"] = det.combined_priority(ms, curated["invoice_rule_hit"], prec).round(4)
    queues = tri.build_queues(
        ev, rule_arrival(tables, curated), ms.set_index("invoice_id")["priority"]
    )
    runs = tri.run_scenarios(cfg, queues)
    summary, deltas = tri.summarize(runs, cfg), tri.paired_deltas(runs, cfg)
    est = DataOrigin.ANALYTICAL_ESTIMATE
    analytic = {
        "model_score": tag_origin(ms, est),
        "model_evaluation": tag_origin(evaluation, est),
        "recall_by_class": tag_origin(rbc, est),
        "pr_curve": tag_origin(pr, est),
        "rule_precision": tag_origin(prec, est),
        "triage_run": runs,
        "scenario_kpi": summary,
        "scenario_delta": deltas,
    }
    info = {
        "threshold": ev.attrs["threshold"],
        "evaluation": evaluation,
        "rbc": rbc,
        "prec": prec,
        "summary": summary,
        "deltas": deltas,
        "ev": ev,
    }
    return analytic, info


def _pct(x) -> str:
    return "n/a" if pd.isna(x) else f"{x:.1%}"


def evaluation_markdown(env: str, cfg, info: dict) -> str:
    e = info["evaluation"]
    lines = [
        f"# SDL Integrity: detection evaluation ({env})",
        "",
        "_Synthetic data. Labels are injected synthetic schemes, not fraud findings; a flag is a "
        "suspicion. Results show that the methods find planted patterns, not that they would work "
        "on a real ledger._",
        "",
        "Protocol: invoice level; train 2024 (Isolation Forest fitted without labels), validation "
        "2025-01 to 2025-06 (threshold: as many flags as the rules raise), "
        "test 2025-07 to 2025-12. "
        f"Isolation Forest threshold (anomaly score): {info['threshold']:.4f}.",
        "",
    ]
    for split in ("test", "validation", "train"):
        d = e[e["split"] == split]
        lines += [
            f"## {split.capitalize()} ({int(d['invoices'].iloc[0]):,d} invoices, "
            f"{int(d['positives'].iloc[0]):,d} in a scheme, "
            f"prevalence {_pct(d['prevalence'].iloc[0])})",
            "",
            "| Method | Flagged | TP | FP | FN | Precision | Recall | False positive rate | F1 "
            "| Exposure capture | Average precision |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for _, r in d.iterrows():
            ap = "" if pd.isna(r["average_precision"]) else f"{r['average_precision']:.3f}"
            lines.append(
                f"| {r['method']} | {r['flagged']:,d} | {r['tp']:,d} | {r['fp']:,d} "
                f"| {r['fn']:,d} | "
                f"{_pct(r['precision'])} | {_pct(r['recall'])} | {r['false_positive_rate']:.2%} | "
                f"{r['f1']:.3f} | {_pct(r['exposure_capture'])} | {ap} |"
            )
        lines.append("")
    rb = info["rbc"]
    rb = rb[rb["split"] == "test"].pivot(index="anomaly_class", columns="method", values="recall")
    labelled = (
        info["rbc"]
        .query("split == 'test' and method == 'rules_any'")
        .set_index("anomaly_class")["labelled"]
    )
    cols = ["rules_any", "iforest", "combined", "random", "top_amount"]
    lines += [
        "## Recall by anomaly class (test)",
        "",
        "| Class | Invoices | " + " | ".join(cols) + " |",
        "|---|---|" + "---|" * len(cols),
    ]
    for cls, r in rb.iterrows():
        lines.append(
            f"| {cls} | {int(labelled.get(cls, 0)):,d} | "
            + " | ".join(_pct(r[c]) for c in cols)
            + " |"
        )
    p = info["prec"]
    lines += [
        "",
        "## Precision of each rule and of the model on validation (orders the combined queue)",
        "",
        "| Source | Invoices flagged | Precision | Exposure yield |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {r['rule_id']} | {int(r['hits']):,d} | {_pct(r['precision'])} "
        f"| {_pct(r['exposure_yield'])} |"
        for _, r in p.iterrows()
    ]
    return "\n".join(lines) + "\n"
