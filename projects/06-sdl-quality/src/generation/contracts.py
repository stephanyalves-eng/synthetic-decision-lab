"""Executable data contracts for SDL Quality, mirroring docs/data_dictionary.md.

Single-table rules are declarative (`TableContract`); the production-context and reconciliation
identities of docs/kpi_definitions.md section 3 are cross-table checks below. Unit counts are
integers, so "reconciles" means exactly. The defect -> inspection -> batch -> machine chain is
checked as a whole (QUAL-18).
"""

# ruff: noqa: E501  (long check messages and table rows read better unwrapped)
from __future__ import annotations

import pandas as pd

from sdl.data_quality import (
    CheckResult,
    ForeignKey,
    QualityReport,
    RangeRule,
    TableContract,
    validate_dataset,
)
from sdl.data_quality.report import WARNING

CAUSE_CLASSES = (
    "mean_shift",
    "drift",
    "variance_increase",
    "gauge_bias",
    "attribute_spike",
    "recording_error",
)
DEFECT_TYPES = ("dimensional", "burr", "surface_damage", "crack", "contamination")
STAGES = ("final_inspection", "customer")
ROOT_CAUSES = ("machine", "method", "material", "measurement", "man", "environment")
LABEL_HINTS = ("gt_", "true_", "cause", "label", "special", "anomaly", "escaped")

CONTRACTS: list[TableContract] = [
    TableContract(
        "dim_period",
        ("period_key",),
        required=("year", "quarter", "month", "month_label", "period_start", "period_end"),
        ranges=(RangeRule("month", 1, 12), RangeRule("quarter", 1, 4)),
        chronological=(("period_start", "period_end"),),
    ),
    TableContract(
        "dim_process",
        ("process_id",),
        required=("process_name", "rate_per_hour"),
        ranges=(RangeRule("rate_per_hour", minimum=1),),
    ),
    TableContract(
        "dim_family",
        ("family_id",),
        required=("family_name", "process_id"),
        foreign_keys=(ForeignKey("process_id", "dim_process", "process_id"),),
    ),
    TableContract(
        "dim_characteristic",
        ("characteristic_id",),
        required=(
            "family_id",
            "characteristic_name",
            "unit",
            "subgroup_size",
            "subgroups_per_batch",
            "one_sided",
            "decimals",
            "data_type",
        ),
        foreign_keys=(ForeignKey("family_id", "dim_family", "family_id"),),
        ranges=(RangeRule("subgroup_size", 1, 25), RangeRule("subgroups_per_batch", 1, 5)),
        allowed={"data_type": ("variable",)},
    ),
    TableContract(
        "dim_process_parameter",
        ("parameter_id",),
        required=("parameter_name", "unit", "window_low", "window_high"),
        chronological=(("window_low", "window_high"),),
    ),
    TableContract(
        "dim_machine",
        ("machine_id",),
        required=("machine_code", "process_id", "line", "install_year"),
        foreign_keys=(ForeignKey("process_id", "dim_process", "process_id"),),
        ranges=(RangeRule("install_year", 1990, 2025),),
    ),
    TableContract(
        "dim_product",
        ("product_id",),
        required=("product_code", "family_id", "product_name", "unit_cost"),
        foreign_keys=(ForeignKey("family_id", "dim_family", "family_id"),),
        ranges=(RangeRule("unit_cost", minimum=0.01),),
    ),
    TableContract(
        "specification",
        ("spec_id",),
        required=("product_id", "characteristic_id", "usl", "revision", "effective_from"),
        foreign_keys=(
            ForeignKey("product_id", "dim_product", "product_id"),
            ForeignKey("characteristic_id", "dim_characteristic", "characteristic_id"),
        ),
        ranges=(RangeRule("usl", minimum=0.0),),
    ),
    TableContract(
        "production_batch",
        ("batch_id",),
        required=(
            "product_id",
            "machine_id",
            "shift",
            "start_ts",
            "end_ts",
            "quantity_produced",
        ),
        foreign_keys=(
            ForeignKey("product_id", "dim_product", "product_id"),
            ForeignKey("machine_id", "dim_machine", "machine_id"),
        ),
        ranges=(RangeRule("quantity_produced", 1, 10_000),),
        chronological=(("start_ts", "end_ts"),),
        allowed={"shift": ("A", "B", "C")},
    ),
    TableContract(
        "parameter_reading",
        ("batch_id", "parameter_id"),
        required=("value",),
        foreign_keys=(
            ForeignKey("batch_id", "production_batch", "batch_id"),
            ForeignKey("parameter_id", "dim_process_parameter", "parameter_id"),
        ),
    ),
    TableContract(
        "measurement",
        ("measurement_id",),
        required=(
            "batch_id",
            "characteristic_id",
            "subgroup_no",
            "sample_no",
            "measured_ts",
            "value",
        ),
        foreign_keys=(
            ForeignKey("batch_id", "production_batch", "batch_id"),
            ForeignKey("characteristic_id", "dim_characteristic", "characteristic_id"),
        ),
        ranges=(RangeRule("subgroup_no", 1, 5), RangeRule("sample_no", 1, 25)),
    ),
    TableContract(
        "inspection",
        ("inspection_id",),
        required=(
            "batch_id",
            "inspection_type",
            "inspection_ts",
            "units_inspected",
            "units_defective",
            "units_passed",
        ),
        foreign_keys=(ForeignKey("batch_id", "production_batch", "batch_id"),),
        ranges=(RangeRule("units_defective", minimum=0), RangeRule("units_passed", minimum=0)),
        allowed={"inspection_type": ("final",)},
    ),
    TableContract(
        "defect_event",
        ("defect_id",),
        required=(
            "batch_id",
            "defect_type",
            "root_cause",
            "detected_stage",
            "detected_ts",
            "units_affected",
            "units_scrapped",
            "units_reworked",
            "units_returned",
        ),
        foreign_keys=(
            ForeignKey("batch_id", "production_batch", "batch_id"),
            ForeignKey("inspection_id", "inspection", "inspection_id", allow_null=True),
            ForeignKey(
                "characteristic_id", "dim_characteristic", "characteristic_id", allow_null=True
            ),
        ),
        ranges=(
            RangeRule("units_affected", minimum=1),
            RangeRule("units_scrapped", minimum=0),
            RangeRule("units_reworked", minimum=0),
            RangeRule("units_returned", minimum=0),
        ),
        allowed={
            "defect_type": DEFECT_TYPES,
            "detected_stage": STAGES,
            "root_cause": ROOT_CAUSES,
        },
    ),
    TableContract(
        "calibration_event",
        ("calibration_id",),
        required=("machine_id", "due_date", "calibration_date", "as_found_error_pct", "result"),
        foreign_keys=(ForeignKey("machine_id", "dim_machine", "machine_id"),),
        allowed={"result": ("pass", "adjusted")},
    ),
]

GT_CONTRACTS: list[TableContract] = [
    TableContract(
        "gt_special_cause",
        ("cause_id",),
        required=("cause_class", "machine_id", "start_ts", "end_ts", "magnitude", "affects"),
        chronological=(("start_ts", "end_ts"),),
        allowed={"cause_class": CAUSE_CLASSES},
    ),
    TableContract(
        "gt_batch_truth",
        ("batch_id",),
        required=("true_defective_units", "escaped_units", "unreported_escapes"),
        ranges=(RangeRule("escaped_units", minimum=0), RangeRule("unreported_escapes", minimum=0)),
    ),
]


def _res(name: str, table: str, bad: int, ok: str, bad_msg: str, **details) -> CheckResult:
    return CheckResult(
        name,
        table,
        bad == 0,
        ok if bad == 0 else f"{bad:,d} {bad_msg}",
        details={"bad": int(bad), **details},
    )


def _target(name: str, table: str, actual: int, target: int, tol: float) -> CheckResult:
    ok = abs(actual - target) <= tol * target
    return CheckResult(
        name,
        table,
        ok,
        f"{actual:,d} rows against a target of {target:,d} (tolerance {tol:.0%})",
        severity=WARNING,
        details={"actual": int(actual), "target": int(target)},
    )


def context_checks(t: dict[str, pd.DataFrame], cfg) -> list[CheckResult]:
    """Every quality record sits in a valid production context (QUAL-18)."""
    out: list[CheckResult] = []
    mach = t["dim_machine"].set_index("machine_id")
    fam = t["dim_family"].set_index("family_id")
    prod = t["dim_product"].set_index("product_id")
    ch = t["dim_characteristic"].set_index("characteristic_id")
    b = t["production_batch"]
    bi = b.set_index("batch_id")

    # specification: one per product x characteristic of its family, limits ordered
    sp = t["specification"]
    fam_ok = ch.loc[sp["characteristic_id"], "family_id"].to_numpy() == (
        prod.loc[sp["product_id"], "family_id"].to_numpy()
    )
    expected = sum(int((ch["family_id"] == f).sum()) for f in prod["family_id"])
    one = ch.loc[sp["characteristic_id"], "one_sided"].to_numpy().astype(bool)
    two_ok = (sp["lsl"] < sp["target"]) & (sp["target"] < sp["usl"])
    bad = int((~fam_ok).sum()) + abs(len(sp) - expected)
    bad += int(sp.duplicated(["product_id", "characteristic_id"]).sum())
    bad += int((~two_ok[~one]).sum()) + int(
        (sp.loc[one, ["lsl", "target"]].notna()).any(axis=1).sum()
    )
    out.append(
        _res(
            "specification_complete",
            "specification",
            bad,
            "one specification per product and characteristic of its family; LSL < target < USL, "
            "one-sided limits have only a USL",
            "specifications missing, duplicated, of another family or with disordered limits",
        )
    )

    # batch: machine's process = product family's process (route)
    proc_m = mach.loc[b["machine_id"], "process_id"].to_numpy()
    proc_p = fam.loc[prod.loc[b["product_id"], "family_id"], "process_id"].to_numpy()
    out.append(
        _res(
            "batch_on_capable_machine",
            "production_batch",
            int((proc_m != proc_p).sum()),
            "every batch runs on a machine of its product family's process",
            "batches on a machine of another process",
        )
    )
    s = b.sort_values(["machine_id", "start_ts"])
    overlap = (s["start_ts"].to_numpy()[1:] < s["end_ts"].to_numpy()[:-1]) & (
        s["machine_id"].to_numpy()[1:] == s["machine_id"].to_numpy()[:-1]
    )
    out.append(
        _res(
            "batches_do_not_overlap",
            "production_batch",
            int(overlap.sum()),
            "a machine runs one batch at a time",
            "overlapping batches on a machine",
        )
    )
    end = pd.Timestamp(cfg.raw["generation"]["end_date"]) + pd.Timedelta(days=1)
    start = pd.Timestamp(cfg.raw["generation"]["start_date"])
    bad = int(((b["start_ts"] < start) | (b["end_ts"] >= end)).sum())
    out.append(
        _res(
            "batches_in_window",
            "production_batch",
            bad,
            "every batch starts and ends inside the window",
            "batches outside the window",
        )
    )

    # parameters: four readings per batch inside the operating window
    pr = t["parameter_reading"]
    win = t["dim_process_parameter"].set_index("parameter_id")
    lo = win.loc[pr["parameter_id"], "window_low"].to_numpy()
    hi = win.loc[pr["parameter_id"], "window_high"].to_numpy()
    bad = int(((pr["value"] < lo) | (pr["value"] > hi)).sum())
    bad += int((pr.groupby("batch_id").size().reindex(b["batch_id"]).fillna(0) != len(win)).sum())
    out.append(
        _res(
            "parameters_per_batch",
            "parameter_reading",
            bad,
            "every batch has one reading per parameter inside its window",
            "missing readings or readings outside the window",
        )
    )

    # measurements: characteristic of the product's family, inside the batch, by sampling plan
    m = t["measurement"]
    mb = bi.loc[m["batch_id"]]
    bad = int(
        (
            ch.loc[m["characteristic_id"], "family_id"].to_numpy()
            != prod.loc[mb["product_id"], "family_id"].to_numpy()
        ).sum()
    )
    out.append(
        _res(
            "measurement_characteristic_of_product",
            "measurement",
            bad,
            "every measurement is of a characteristic of the batch's product",
            "measurements of a characteristic the product does not have",
        )
    )
    inside = (m["measured_ts"].to_numpy() >= mb["start_ts"].to_numpy()) & (
        m["measured_ts"].to_numpy() <= mb["end_ts"].to_numpy()
    )
    out.append(
        _res(
            "measurement_during_batch",
            "measurement",
            int((~inside).sum()),
            "every measurement is taken while its batch runs",
            "measurements outside their batch's run",
        )
    )
    sg = (
        m.groupby(["batch_id", "characteristic_id", "subgroup_no"]).size().rename("n").reset_index()
    )
    sg = sg.join(ch[["subgroup_size", "subgroups_per_batch"]], on="characteristic_id")
    bad = int((sg["n"] != sg["subgroup_size"]).sum())
    bad += int((sg["subgroup_no"] > sg["subgroups_per_batch"]).sum())
    per_batch = sg.groupby(["batch_id", "characteristic_id"]).size().rename("k").reset_index()
    per_batch = per_batch.join(ch["subgroups_per_batch"], on="characteristic_id")
    bad += int((per_batch["k"] != per_batch["subgroups_per_batch"]).sum())
    exp_pairs = sum(
        int((ch["family_id"] == f).sum()) for f in prod.loc[b["product_id"], "family_id"]
    )
    bad += abs(len(per_batch) - exp_pairs)
    out.append(
        _res(
            "measurement_follows_plan",
            "measurement",
            bad,
            "every batch has the planned subgroups of every characteristic, each of the planned size",
            "subgroups missing, extra or of the wrong size",
        )
    )
    one_m = ch.loc[m["characteristic_id"], "one_sided"].to_numpy().astype(bool)
    out.append(
        _res(
            "one_sided_values_non_negative",
            "measurement",
            int((m.loc[one_m, "value"] < 0).sum()),
            "form errors (one-sided characteristics) are never negative",
            "negative form errors",
        )
    )

    # inspection: one final inspection per batch, after it, all units
    ins = t["inspection"]
    ib = bi.loc[ins["batch_id"]]
    bad = int(ins["batch_id"].duplicated().sum()) + len(set(b["batch_id"]) ^ set(ins["batch_id"]))
    bad += int((ins["inspection_ts"].to_numpy() < ib["end_ts"].to_numpy()).sum())
    bad += int((ins["units_inspected"].to_numpy() != ib["quantity_produced"].to_numpy()).sum())
    bad += int((ins["units_passed"] + ins["units_defective"] != ins["units_inspected"]).sum())
    out.append(
        _res(
            "inspection_per_batch",
            "inspection",
            bad,
            "one final inspection per batch, after the batch, of every unit; passed + defective = inspected",
            "inspections missing, early, partial or not adding up",
        )
    )

    # defects: chain defect -> inspection -> batch -> machine (QUAL-18)
    d = t["defect_event"]
    db = bi.loc[d["batch_id"]]
    fin = (d["detected_stage"] == "final_inspection").to_numpy()
    ins_b = ins.set_index("inspection_id")["batch_id"]
    bad = int(d.loc[fin, "inspection_id"].isna().sum()) + int(
        d.loc[~fin, "inspection_id"].notna().sum()
    )
    linked = d.loc[fin & d["inspection_id"].notna().to_numpy()]
    bad += int(
        (
            ins_b.reindex(linked["inspection_id"].astype(int)).to_numpy()
            != linked["batch_id"].to_numpy()
        ).sum()
    )
    mach_ok = db["machine_id"].isin(mach.index).to_numpy()
    bad += int((~mach_ok).sum())
    proc_d = mach.loc[db["machine_id"], "process_id"].to_numpy()
    fam_d = fam.loc[prod.loc[db["product_id"], "family_id"], "process_id"].to_numpy()
    bad += int((proc_d != fam_d).sum())
    out.append(
        _res(
            "defect_chain_valid",
            "defect_event",
            bad,
            "every defect points to its batch's inspection (final) or none (customer), and the batch "
            "to a machine of its product's process",
            "defects with a broken defect -> inspection -> batch -> machine chain",
        )
    )
    bad = int((d["detected_ts"].to_numpy() < db["end_ts"].to_numpy()).sum())
    out.append(
        _res(
            "defect_after_production",
            "defect_event",
            bad,
            "every defect is found after its batch ends",
            "defects found before their batch ends",
        )
    )
    dim = (d["defect_type"] == "dimensional").to_numpy()
    bad = int(d.loc[dim, "characteristic_id"].isna().sum()) + int(
        d.loc[~dim, "characteristic_id"].notna().sum()
    )
    dd = d.loc[dim & d["characteristic_id"].notna().to_numpy()]
    bad += int(
        (
            ch.loc[dd["characteristic_id"].astype(int), "family_id"].to_numpy()
            != prod.loc[bi.loc[dd["batch_id"], "product_id"], "family_id"].to_numpy()
        ).sum()
    )
    out.append(
        _res(
            "dimensional_defect_has_characteristic",
            "defect_event",
            bad,
            "dimensional defects, and only they, name a characteristic of the batch's product",
            "defects with a missing, spurious or foreign characteristic",
        )
    )
    bad = int(
        (
            d["units_scrapped"] + d["units_reworked"] + d["units_returned"] != d["units_affected"]
        ).sum()
    )
    bad += int((d.loc[~fin, "units_returned"] != d.loc[~fin, "units_affected"]).sum())
    bad += int((d.loc[fin, "units_returned"] != 0).sum())
    out.append(
        _res(
            "defect_units_add_up",
            "defect_event",
            bad,
            "affected = scrapped + reworked + returned; customer events are returns only",
            "defects whose dispositions do not add up",
        )
    )
    units = d[fin].groupby("batch_id")["units_affected"].sum()
    rec = ins.set_index("batch_id")["units_defective"]
    bad = int((units.reindex(rec.index).fillna(0).astype(int) != rec).sum())
    out.append(
        _res(
            "inspection_reconciles_defects",
            "inspection",
            bad,
            "units defective at final inspection = units of the batch's final-inspection defects",
            "inspections whose defective units differ from their defects",
        )
    )
    bad = int(
        (
            d.groupby("batch_id")["units_affected"].sum()
            > bi["quantity_produced"].reindex(d["batch_id"].unique()).to_numpy()
        ).sum()
    )
    out.append(
        _res(
            "defects_within_batch_size",
            "defect_event",
            bad,
            "a batch never has more defective units than it produced",
            "batches with more defective units than produced",
        )
    )

    # calibration: result follows the as-found error; dates in order per machine
    c = t["calibration_event"]
    thr = 100 * float(cfg.raw["calibration"]["adjust_threshold"])
    bad = int(((c["as_found_error_pct"].abs() > thr) != (c["result"] == "adjusted")).sum())
    cs = c.sort_values(["machine_id", "calibration_date"])
    same = cs["machine_id"].to_numpy()[1:] == cs["machine_id"].to_numpy()[:-1]
    bad += int(
        (cs["due_date"].to_numpy()[1:][same] <= cs["calibration_date"].to_numpy()[:-1][same]).sum()
    )
    out.append(
        _res(
            "calibration_consistent",
            "calibration_event",
            bad,
            "adjusted exactly when the as-found error exceeds the threshold; each due date follows "
            "the previous calibration",
            "calibrations with an inconsistent result or due date",
        )
    )
    # volume targets (warnings: consequences of the sampling plans and defect mechanisms)
    out.append(
        _target(
            "measurement_volume",
            "measurement",
            len(m),
            cfg.count(cfg.raw["entities_demo"]["measurements"]),
            0.10,
        )
    )
    out.append(
        _target(
            "defect_volume",
            "defect_event",
            len(d),
            cfg.count(cfg.raw["entities_demo"]["defect_events"]),
            0.25,
        )
    )
    return out


def ground_truth_checks(
    t: dict[str, pd.DataFrame], gt: dict[str, pd.DataFrame], cfg
) -> list[CheckResult]:
    out: list[CheckResult] = []
    rep = validate_dataset(GT_CONTRACTS, gt, "06-sdl-quality")
    out += rep.results
    lab, sc = gt["gt_batch_label"], gt["gt_special_cause"]
    bad = int((~lab["batch_id"].isin(t["production_batch"]["batch_id"])).sum())
    bad += int((~lab["cause_id"].isin(sc["cause_id"])).sum())
    out.append(
        _res(
            "labels_point_to_batches",
            "gt_batch_label",
            bad,
            "every label names an existing batch and cause",
            "labels with an unknown batch or cause",
        )
    )
    t0 = pd.Timestamp(cfg.raw["special_causes"]["start_after"])
    out.append(
        _res(
            "causes_in_phase_two",
            "gt_special_cause",
            int((sc["start_ts"] < t0).sum()),
            "special causes start after the Phase I baseline",
            "special causes inside Phase I",
        )
    )
    leak = [
        f"{n}.{c}" for n, df in t.items() for c in df.columns if c.lower().startswith(LABEL_HINTS)
    ]
    out.append(
        _res(
            "no_label_columns_in_tables",
            "tables",
            len(leak),
            "no published table holds a label or truth column",
            f"label-like columns {leak}",
        )
    )
    return out


def validate_quality_dataset(t, gt, cfg) -> QualityReport:
    report = validate_dataset(CONTRACTS, t, "06-sdl-quality")
    report.extend(context_checks(t, cfg))
    report.extend(ground_truth_checks(t, gt, cfg))
    return report


__all__ = ["CONTRACTS", "context_checks", "validate_quality_dataset"]


def curated_checks(
    t: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], cfg
) -> list[CheckResult]:
    """The curated layer reconciles with the raw tables; limits and specifications stay apart."""
    out: list[CheckResult] = []
    bq = curated["batch_quality"]
    d = t["defect_event"]
    fin = d[d["detected_stage"] == "final_inspection"]
    bad = int(len(bq) != len(t["production_batch"]))
    bad += int(bq["units_produced"].sum() != t["production_batch"]["quantity_produced"].sum())
    bad += int(bq["units_scrapped"].sum() != fin["units_scrapped"].sum())
    bad += int(bq["units_reworked"].sum() != fin["units_reworked"].sum())
    bad += int(bq["units_returned"].sum() != d["units_returned"].sum())
    cents = (bq[["scrap_cost", "rework_cost", "external_cost"]].sum(axis=1) * 100).round()
    bad += int((cents != (bq["copq"] * 100).round()).sum())
    out.append(
        _res(
            "batch_quality_reconciles",
            "batch_quality",
            bad,
            "one row per batch; units and dispositions equal the raw tables; COPQ = scrap + rework + external to the cent",
            "differences between batch_quality and the raw tables",
        )
    )
    cl = curated["control_limit"]
    forbidden = {"lsl", "usl", "target", "spec_id"}
    bad = len(forbidden & set(cl.columns)) + len(
        {"ucl", "lcl", "center_line"} & set(t["specification"].columns)
    )
    out.append(
        _res(
            "control_and_spec_limits_apart",
            "control_limit",
            bad,
            "control limits hold no specification column and specifications no control-limit column",
            "columns that mix control and specification limits",
        )
    )
    loc = cl[cl["chart"] == "location"]
    disp = cl[cl["chart"] == "dispersion"]
    bad = int(((loc["lcl"] >= loc["center_line"]) | (loc["center_line"] >= loc["ucl"])).sum())
    bad += int(
        (
            (disp["lcl"] < 0)
            | (disp["lcl"] > disp["center_line"])
            | (disp["center_line"] >= disp["ucl"])
        ).sum()
    )
    bad += int((cl.groupby("stream_id").size() != 2).sum())
    out.append(
        _res(
            "control_limits_ordered",
            "control_limit",
            bad,
            "two charts per stream with LCL < CL < UCL (dispersion LCL >= 0)",
            "streams with disordered or missing limits",
        )
    )
    st = curated["spc_stream"]
    expected = st["subgroup_size"].map(
        lambda n: "I-MR" if n == 1 else ("Xbar-R" if n <= 9 else "Xbar-S")
    )
    bad = int((expected != st["chart_type"]).sum())
    bad += int((st["one_sided"] != (st["scale"] == "ln")).sum())
    out.append(
        _res(
            "chart_follows_decision_table",
            "spc_stream",
            bad,
            "every stream's chart follows the decision table (n = 1 I-MR, 2 to 9 X-bar R, 10+ X-bar S)",
            "streams with a chart against the decision table",
        )
    )
    pts = curated["spc_point"]
    n_sub = len(t["measurement"].drop_duplicates(["batch_id", "characteristic_id", "subgroup_no"]))
    bad = abs(len(pts) - n_sub) + int(
        pts.duplicated(["batch_id", "characteristic_id", "subgroup_no"]).sum()
    )
    bad += int((pts["any_signal"] & ~pts["monitored"]).sum()) + int(
        (pts["monitored"] != (pts["phase"] == "II")).sum()
    )
    out.append(
        _res(
            "spc_points_complete",
            "spc_point",
            bad,
            "one point per subgroup; signals only on monitored Phase II points",
            "missing, duplicated or wrongly flagged points",
        )
    )
    sig = curated["spc_signal"]
    n_sig = int(pts[["we1", "we2", "we3", "we4", "dispersion_signal"]].sum().sum())
    out.append(
        _res(
            "signals_match_points",
            "spc_signal",
            abs(len(sig) - n_sig),
            "one signal row per fired rule on a point",
            "signal rows differing from the points' rule flags",
        )
    )
    ap = curated["attribute_point"]
    bad = abs(len(ap) - len(t["inspection"])) + int(ap["batch_id"].duplicated().sum())
    out.append(
        _res(
            "attribute_points_complete",
            "attribute_point",
            bad,
            "one attribute point per inspected batch",
            "missing or duplicated attribute points",
        )
    )
    leak = [c for c in curated["batch_features"].columns if c.lower().startswith(LABEL_HINTS)]
    out.append(
        _res(
            "features_without_labels",
            "batch_features",
            len(leak),
            "association features hold no label or truth column",
            f"forbidden feature columns {leak}",
        )
    )
    return out
