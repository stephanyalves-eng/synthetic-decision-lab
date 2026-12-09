# ruff: noqa: E501
"""SDL Quality evaluation: control-chart rules, stability gate and capability against ground truth.

docs/kpi_definitions.md section 8. The ground truth (special causes and the in-control stream
truth) is read here only to score methods; nothing computed here is fed back into limits, gates,
KPIs or the report's facts. Methods compared on the same Phase II subgroups:

- `we_rules`: WE1 to WE4 on the location chart and WE1 on the dispersion chart (the project's rule);
- `we1_only`: WE1 on both charts (baseline 1);
- `spec_alarm`: a subgroup mean outside the specification limits (baseline 2, the mistake of
  using specification limits as control limits).

Synthetic data; a detected cause is a synthetic label, not a real process event.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

STREAM_CLASSES = ("mean_shift", "drift", "variance_increase")
METHODS = ("we_rules", "we1_only", "spec_alarm")


def method_flags(tables, curated) -> pd.DataFrame:
    """Monitored points with one boolean column per method."""
    pts = curated["spc_point"]
    st = curated["spc_stream"][
        ["stream_id", "product_id", "characteristic_id", "machine_id", "scale"]
    ]
    p = pts[pts["monitored"]].drop(columns=["characteristic_id"]).merge(st, on="stream_id")
    spec = tables["specification"][["product_id", "characteristic_id", "lsl", "usl"]]
    p = p.merge(spec, on=["product_id", "characteristic_id"])
    natural = np.where(p["scale"] == "ln", np.exp(p["location_value"]), p["location_value"])
    p["we_rules"] = p["any_signal"]
    p["we1_only"] = p["we1"] | p["dispersion_signal"]
    p["spec_alarm"] = (natural > p["usl"]) | (p["lsl"].notna() & (natural < p["lsl"]))
    return p


def _positives(p: pd.DataFrame, gt) -> pd.DataFrame:
    lab = gt["gt_batch_label"]
    sc = gt["gt_special_cause"]
    var = lab[lab["characteristic_id"].notna()].astype({"characteristic_id": int})
    rec = var[var["cause_class"] == "recording_error"]
    var = var[var["cause_class"] != "recording_error"]
    key = ["batch_id", "characteristic_id"]
    out = p[[*key, "subgroup_no", "machine_id", "stream_id", "seq"]].copy()
    out = out.merge(var[[*key, "cause_id"]], on=key, how="left")
    r = (
        rec[[*key, "subgroup_no", "cause_id"]]
        .astype({"subgroup_no": int})
        .rename(columns={"cause_id": "rec_cause"})
    )
    out = out.merge(r, on=[*key, "subgroup_no"], how="left")
    gb = sc[sc["cause_class"] == "gauge_bias"]
    gbl = lab[lab["cause_class"] == "gauge_bias"][["batch_id", "cause_id"]].rename(
        columns={"cause_id": "gauge_cause"}
    )
    out = out.merge(gbl.drop_duplicates("batch_id"), on="batch_id", how="left")
    del gb
    return out


def detection_table(tables, curated, gt) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Per cause and method: detected and delay; and per method: summary by class and false alarms."""
    p = method_flags(tables, curated)
    pos = _positives(p, gt)
    p = p.merge(
        pos[
            ["batch_id", "characteristic_id", "subgroup_no", "cause_id", "rec_cause", "gauge_cause"]
        ],
        on=["batch_id", "characteristic_id", "subgroup_no"],
        how="left",
    )
    p = p.drop_duplicates(["stream_id", "seq", "cause_id"])
    sc = gt["gt_special_cause"].set_index("cause_id")
    rows = []
    for m in METHODS:
        # stream causes: detection and delay (subgroups of the cause before the first signal)
        for cid, g in p[p["cause_id"].notna()].groupby("cause_id"):
            g = g.sort_values("seq")
            hit = np.flatnonzero(g[m].to_numpy())
            rows.append(
                {
                    "method": m,
                    "cause_id": int(cid),
                    "cause_class": sc.loc[int(cid), "cause_class"],
                    "subgroups": len(g),
                    "detected": bool(len(hit)),
                    "delay": int(hit[0]) if len(hit) else np.nan,
                    "signal_share": float(g[m].mean()),
                }
            )
        for cid, g in p[p["rec_cause"].notna()].groupby("rec_cause"):
            rows.append(
                {
                    "method": m,
                    "cause_id": int(cid),
                    "cause_class": "recording_error",
                    "subgroups": len(g),
                    "detected": bool(g[m].any()),
                    "delay": 0 if g[m].any() else np.nan,
                    "signal_share": float(g[m].mean()),
                }
            )
        for cid, g in p[p["gauge_cause"].notna()].groupby("gauge_cause"):
            g = g.sort_values("subgroup_ts")
            hit = np.flatnonzero(g[m].to_numpy())
            rows.append(
                {
                    "method": m,
                    "cause_id": int(cid),
                    "cause_class": "gauge_bias",
                    "subgroups": len(g),
                    "detected": bool(len(hit)),
                    "delay": int(hit[0]) if len(hit) else np.nan,
                    "signal_share": float(g[m].mean()),
                }
            )
    per_cause = pd.DataFrame(rows)
    clean = p["cause_id"].isna() & p["rec_cause"].isna() & p["gauge_cause"].isna()
    summary = []
    for m in METHODS:
        pc = per_cause[per_cause["method"] == m]
        for cls, g in pc.groupby("cause_class"):
            summary.append(
                {
                    "method": m,
                    "cause_class": cls,
                    "causes": len(g),
                    "detection_rate": float(g["detected"].mean()),
                    "median_delay": float(g["delay"].median()),
                    "signal_share": float(
                        (g["signal_share"] * g["subgroups"]).sum() / g["subgroups"].sum()
                    ),
                }
            )
        summary.append(
            {
                "method": m,
                "cause_class": "none (false alarm rate)",
                "causes": int(clean.sum()),
                "detection_rate": np.nan,
                "median_delay": np.nan,
                "signal_share": float(p.loc[clean, m].mean()),
            }
        )
    return per_cause, pd.DataFrame(summary)


def attribute_detection(curated, gt) -> pd.DataFrame:
    """Attribute spikes on the machine's p / p' chart: detected and delay in batches."""
    ap = curated["attribute_point"]
    sc = gt["gt_special_cause"]
    lab = gt["gt_batch_label"]
    rows = []
    spikes = sc[sc["cause_class"] == "attribute_spike"]
    for s in spikes.itertuples(index=False):
        b = set(lab.loc[lab["cause_id"] == s.cause_id, "batch_id"])
        g = ap[ap["batch_id"].isin(b)].sort_values("seq")
        hit = np.flatnonzero(g["signal"].to_numpy())
        rows.append(
            {
                "cause_id": int(s.cause_id),
                "machine_id": int(s.machine_id),
                "affects": s.affects,
                "batches": len(g),
                "detected": bool(len(hit)),
                "delay": int(hit[0]) if len(hit) else np.nan,
            }
        )
    out = pd.DataFrame(rows)
    labelled = set(lab.loc[lab["cause_class"] == "attribute_spike", "batch_id"])
    ph2 = ap[ap["phase"] == "II"]
    out.attrs["false_alarm_rate"] = float(ph2.loc[~ph2["batch_id"].isin(labelled), "signal"].mean())
    return out


def gate_evaluation(tables, curated, gt, cfg) -> pd.DataFrame:
    """Stability gate against the truth: did a process or measurement cause touch the window?"""
    cap = curated["capability"]
    lab = gt["gt_batch_label"]
    pts = curated["spc_point"]
    w = pts[pts["in_window"] & pts["monitored"]][["stream_id", "batch_id", "characteristic_id"]]
    var = lab[lab["characteristic_id"].notna() & lab["cause_class"].isin(STREAM_CLASSES)]
    hit = w.merge(
        var.astype({"characteristic_id": int})[["batch_id", "characteristic_id"]].drop_duplicates()
    )
    gauge = w[w["batch_id"].isin(lab.loc[lab["cause_class"] == "gauge_bias", "batch_id"])]
    touched = set(hit["stream_id"]) | set(gauge["stream_id"])
    c = cap[cap["status"] != "insufficient_data"].copy()
    c["cause_in_window"] = c["stream_id"].isin(touched)
    c["flagged_unstable"] = c["status"] == "provisional_unstable"
    return c[["stream_id", "status", "signal_share", "cause_in_window", "flagged_unstable"]]


def capability_evaluation(curated, gt) -> pd.DataFrame:
    """Estimated Cpk against the true in-control Cpk: gated (assessed) and unchecked."""
    cap = curated["capability"].merge(
        gt["gt_stream_truth"], on=["product_id", "characteristic_id", "machine_id"]
    )
    cap["abs_error_unchecked"] = (cap["cpk_unchecked"] - cap["true_cpk"]).abs()
    cap["abs_error_reported"] = (cap["cpk"] - cap["true_cpk"]).abs()
    cap["true_capable"] = cap["true_cpk"] >= 1.33
    return cap


def evaluation_summary(tables, curated, gt, cfg) -> dict:
    per_cause, summary = detection_table(tables, curated, gt)
    attr = attribute_detection(curated, gt)
    gate = gate_evaluation(tables, curated, gt, cfg)
    capev = capability_evaluation(curated, gt)
    has = capev[capev["status"] != "insufficient_data"]
    assessed = capev[capev["status"].isin(("capable", "not_capable"))]
    prov = capev[capev["status"].str.startswith("provisional")]
    cap_rows = pd.DataFrame(
        [
            {"group": "assessed (gated)", "streams": len(assessed),
             "mae_cpk": float(assessed["abs_error_reported"].mean()),
             "class_agreement": float(((assessed["cpk"] >= 1.33) == assessed["true_capable"]).mean())},
            {"group": "provisional (Cpk not reported)", "streams": len(prov),
             "mae_cpk": float(prov["abs_error_unchecked"].mean()),
             "class_agreement": float(((prov["cpk_unchecked"] >= 1.33) == prov["true_capable"]).mean())},
            {"group": "all with data, unchecked", "streams": len(has),
             "mae_cpk": float(has["abs_error_unchecked"].mean()),
             "class_agreement": float(((has["cpk_unchecked"] >= 1.33) == has["true_capable"]).mean())},
        ]
    )  # fmt: skip
    g = gate
    tp = int((g["flagged_unstable"] & g["cause_in_window"]).sum())
    fp = int((g["flagged_unstable"] & ~g["cause_in_window"]).sum())
    fn = int((~g["flagged_unstable"] & g["cause_in_window"]).sum())
    tn = int((~g["flagged_unstable"] & ~g["cause_in_window"]).sum())
    gate_rows = pd.DataFrame(
        [
            {
                "flagged_and_caused": tp,
                "flagged_no_cause": fp,
                "not_flagged_caused": fn,
                "not_flagged_no_cause": tn,
                "precision": tp / (tp + fp) if tp + fp else np.nan,
                "recall": tp / (tp + fn) if tp + fn else np.nan,
            }
        ]  # fmt: skip
    )
    return {
        "per_cause": per_cause,
        "detection": summary,
        "attribute": attr,
        "gate": gate_rows,
        "gate_streams": gate,
        "capability_eval": cap_rows,
        "capability_streams": capev,
    }
