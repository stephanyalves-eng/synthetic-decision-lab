"""SDL Integrity detection: rules against an Isolation Forest, with imbalance-aware evaluation.

Protocol (docs/kpi_definitions.md section 7, docs/model_card.md):
- unit: the invoice; label: touched by an injected scheme (ground truth, evaluation only);
- chronological split by posting date: train 2024, validation 2025-H1, test 2025-H2;
- Isolation Forest fitted on training features only, without labels; its threshold flags as many
  validation invoices as the rules do (equal alert budget) and is then applied unchanged;
- methods: rules_any, rules_high, iforest, combined (rules_any or iforest) and two baselines with
  the rules' alert budget per split: random and top_amount;
- metrics: confusion counts, precision, recall, false positive rate, F1, prevalence, exposure
  capture, average precision (scored methods), recall by anomaly class, precision-recall curve.

A flag is a suspicion that deserves a look; the label is a synthetic scheme, not a fraud finding.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, precision_recall_curve

from sdl.evaluation import assert_chronological_order, assert_no_label_leakage, confusion

FEATURES = (
    "log_amount",
    "has_po",
    "amount_vs_supplier",
    "log_supplier_prior_invoices",
    "supplier_age_days",
    "days_since_bank_change",
    "is_weekend",
    "posting_hour",
    "is_round_100",
    "amount_vs_level1",
    "days_invoice_to_post",
    "days_po_to_invoice",
    "invoiced_vs_po",
    "excess_vs_received",
    "no_receipt",
    "same_amount_prior",
    "same_amount_30d",
    "same_number_prior",
    "approval_gap",
    "self_approved",
)
# Columns that must never be a feature: labels, alerts and their roll-ups, case outcomes.
FORBIDDEN = (
    "anomaly_class",
    "scheme_id",
    "exposure",
    "is_labelled",
    "rule_count",
    "rule_score",
    "risk_tier",
    "rule_ids",
    "match_status",
    "outcome",
    "is_high_risk",
    "has_policy_exception",
)
SPLITS = ("train", "validation", "test")
METHODS = ("rules_any", "rules_high", "iforest", "combined", "random", "top_amount")
POLICY_CLASSES = ("split_purchase", "approval_bypass")


def split_of(posted: pd.Series, cfg) -> pd.Series:
    m = cfg.raw["model"]
    d = pd.to_datetime(posted)
    return pd.Series(
        np.where(
            d <= pd.Timestamp(m["train_end"]),
            "train",
            np.where(d <= pd.Timestamp(m["validation_end"]), "validation", "test"),
        ),
        index=posted.index,
    )


def invoice_labels(invoice_ids: pd.Series, amounts: pd.Series, gt: dict) -> pd.DataFrame:
    """Label, class and exposure per invoice from the ground truth (evaluation only)."""
    lab = gt["gt_document_label"]
    lab = lab[lab["document_type"] == "invoice"]
    sc = gt["gt_scheme"].set_index("scheme_id")
    first = lab.drop_duplicates("document_id").set_index("document_id")
    out = pd.DataFrame({"invoice_id": invoice_ids.to_numpy(), "amount": amounts.to_numpy()})
    out["anomaly_class"] = out["invoice_id"].map(first["anomaly_class"])
    out["is_labelled"] = out["anomaly_class"].notna()
    scheme = out["invoice_id"].map(first["scheme_id"])
    exp = np.where(out["is_labelled"], out["amount"], 0.0)
    over = out["anomaly_class"].eq("overbilling").to_numpy()
    exp[over] = scheme[over].map(sc["exposure"]).to_numpy()
    exp[out["anomaly_class"].isin(POLICY_CLASSES).to_numpy()] = 0.0
    out["exposure"] = exp
    return out.drop(columns="amount")


def fit_iforest(feats: pd.DataFrame, split: pd.Series, cfg, seeds) -> np.ndarray:
    """Anomaly score (higher = more unusual) for every invoice, fitted on training rows only."""
    p = cfg.raw["model"]["isolation_forest"]
    assert_no_label_leakage(FEATURES, FORBIDDEN)
    x = feats[list(FEATURES)].astype(float).to_numpy()
    train = (split == "train").to_numpy()
    model = IsolationForest(
        n_estimators=p["n_estimators"],
        max_samples=min(p["max_samples"], int(train.sum())),
        random_state=int(seeds.child_seed(p["random_state_stream"]) % (2**31)),
    )
    model.fit(x[train])
    return -model.score_samples(x)


def _budget_flags(score: np.ndarray, split: np.ndarray, budget: dict, rng) -> np.ndarray:
    """Flag the `budget[s]` highest-scoring invoices of each split (ties broken at random)."""
    flags = np.zeros(len(score), dtype=bool)
    tie = rng.random(len(score))
    for s, n in budget.items():
        idx = np.flatnonzero(split == s)
        order = idx[np.lexsort((tie[idx], -score[idx]))]
        flags[order[:n]] = True
    return flags


def score_invoices(curated: dict, gt: dict, cfg, seeds) -> tuple[pd.DataFrame, pd.DataFrame]:
    """model_score (no labels) and an evaluation frame (with labels, kept in memory only)."""
    risk = curated["invoice_risk"].sort_values("invoice_id").reset_index(drop=True)
    feats = (
        curated["invoice_features"].set_index("invoice_id").loc[risk["invoice_id"]].reset_index()
    )
    split = split_of(risk["posted_date"], cfg)
    for a, b in (("train", "validation"), ("validation", "test")):
        assert_chronological_order(
            risk.loc[split == a, ["posted_date"]],
            risk.loc[split == b, ["posted_date"]],
            "posted_date",
        )
    score = fit_iforest(feats, split, cfg, seeds)
    rules_any = (risk["rule_count"] > 0).to_numpy()
    val = (split == "validation").to_numpy()
    k_val = int(rules_any[val].sum())
    threshold = float(np.sort(score[val])[::-1][k_val - 1]) if k_val else float("inf")
    iforest = score >= threshold
    budget = {s: int(rules_any[(split == s).to_numpy()].sum()) for s in SPLITS}
    rng = seeds.rng("baselines")
    random_flag = _budget_flags(rng.random(len(risk)), split.to_numpy(), budget, rng)
    top_amount = _budget_flags(risk["amount"].to_numpy(), split.to_numpy(), budget, rng)
    ms = pd.DataFrame(
        {
            "invoice_id": risk["invoice_id"],
            "period_key": risk["period_key"],
            "posted_date": risk["posted_date"],
            "split": split.to_numpy(),
            "amount": risk["amount"],
            "rule_score": risk["rule_score"],
            "iforest_score": np.round(score, 6),
            "iforest_flag": iforest,
            "rules_flag": rules_any,
            "combined_flag": rules_any | iforest,
        }
    )
    ev = ms.merge(invoice_labels(risk["invoice_id"], risk["amount"], gt), on="invoice_id")
    ev["flag_rules_any"] = rules_any
    ev["flag_rules_high"] = (risk["risk_tier"] == "high").to_numpy()
    ev["flag_iforest"] = iforest
    ev["flag_combined"] = rules_any | iforest
    ev["flag_random"] = random_flag
    ev["flag_top_amount"] = top_amount
    ev.attrs["threshold"] = threshold
    return ms, ev


def _scores(ev: pd.DataFrame, method: str) -> np.ndarray | None:
    return {
        "rules_any": ev["rule_score"].to_numpy(float),
        "rules_high": ev["rule_score"].to_numpy(float),
        "iforest": ev["iforest_score"].to_numpy(float),
        "combined": (ev["rule_score"] + ev["iforest_flag"]).to_numpy(float),
        "top_amount": ev["amount"].to_numpy(float),
    }.get(method)


def evaluate(ev: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for s in SPLITS:
        d = ev[ev["split"] == s]
        y = d["is_labelled"].to_numpy()
        for method in METHODS:
            f = d[f"flag_{method}"].to_numpy()
            c = confusion(y, f)
            sc = _scores(d, method)
            ap = (
                float(average_precision_score(y, sc))
                if sc is not None and y.any()
                else float("nan")
            )
            rows.append(
                {
                    "method": method,
                    "split": s,
                    "invoices": len(d),
                    "positives": int(y.sum()),
                    "prevalence": float(y.mean()),
                    "flagged": int(f.sum()),
                    "tp": c.tp,
                    "fp": c.fp,
                    "tn": c.tn,
                    "fn": c.fn,
                    "precision": c.precision,
                    "recall": c.recall,
                    "false_positive_rate": c.false_positive_rate,
                    "f1": c.f1,
                    "exposure_flagged": float(d.loc[f, "exposure"].sum()),
                    "exposure_total": float(d["exposure"].sum()),
                    "average_precision": ap,
                }
            )
    out = pd.DataFrame(rows)
    out["exposure_capture"] = out["exposure_flagged"] / out["exposure_total"]
    return out


def recall_by_class(ev: pd.DataFrame) -> pd.DataFrame:
    rows = []
    pos = ev[ev["is_labelled"]]
    for (s, cls), d in pos.groupby(["split", "anomaly_class"]):
        for method in METHODS:
            f = d[f"flag_{method}"]
            rows.append(
                {
                    "method": method,
                    "split": s,
                    "anomaly_class": cls,
                    "labelled": len(d),
                    "flagged": int(f.sum()),
                    "recall": float(f.mean()),
                }
            )
    return pd.DataFrame(rows)


def pr_curve(ev: pd.DataFrame, points: int = 50) -> pd.DataFrame:
    rows = []
    for s in SPLITS:
        d = ev[ev["split"] == s]
        y = d["is_labelled"].to_numpy()
        for method in ("rules_any", "iforest", "top_amount"):
            p, r, _ = precision_recall_curve(y, _scores(d, method))
            p, r = p[:-1], r[:-1]  # drop the (precision 1, recall 0) end point sklearn appends
            keep = np.unique(np.linspace(0, len(r) - 1, min(points, len(r))).round().astype(int))
            for i, j in enumerate(keep):
                rows.append(
                    {
                        "method": method,
                        "split": s,
                        "point": i,
                        "recall": float(r[j]),
                        "precision": float(p[j]),
                    }
                )
    return pd.DataFrame(rows)


def rule_precision(ev: pd.DataFrame, hits: pd.DataFrame, split: str = "validation") -> pd.DataFrame:
    """Per rule and for the model on one split: invoices flagged, precision, and exposure yield
    (injected exposure on the flagged invoices / their amount). Orders the combined queue."""
    d = ev[ev["split"] == split][
        ["invoice_id", "is_labelled", "iforest_flag", "exposure", "amount"]
    ]
    h = hits.merge(d, on="invoice_id")
    g = h.groupby("rule_id")
    out = pd.DataFrame(
        {
            "hits": g.size(),
            "precision": g["is_labelled"].mean(),
            "exposure_yield": g["exposure"].sum() / g["amount"].sum(),
        }
    )
    m = d[d["iforest_flag"]]
    out.loc["IF"] = [len(m), m["is_labelled"].mean(), m["exposure"].sum() / m["amount"].sum()]
    out["hits"] = out["hits"].astype(int)
    return out.reset_index().rename(columns={"index": "rule_id"})


def combined_priority(ms: pd.DataFrame, hits: pd.DataFrame, prec: pd.DataFrame) -> pd.Series:
    """Expected exposure: the best validation exposure yield among an invoice's sources x amount."""
    y = prec.set_index("rule_id")["exposure_yield"]
    best = hits.assign(y=hits["rule_id"].map(y)).groupby("invoice_id")["y"].max()
    ry = ms["invoice_id"].map(best).fillna(0.0)
    ify = np.where(ms["iforest_flag"], y.get("IF", 0.0), 0.0)
    return np.maximum(ry, ify) * ms["amount"]
