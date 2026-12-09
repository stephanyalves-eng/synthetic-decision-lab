"""Write reports/executive/executive_summary.md from the pipeline outputs.

Usage (repository root, venv active; the demo dataset must exist):
    python projects/06-sdl-quality/src/analytics/build_executive_summary.py --env demo

Every number in the summary is computed here: KPIs from the reference files the build writes
(`reports/quality/kpi_*`), COPQ by defect type and capability statuses from the curated tables,
detection and association results from the evaluation files (`reports/evaluation/`), scenario
results from the scenario CSVs. No ground-truth table is read. The A3 report, the case study, the
post draft and the README quote these figures, and a test checks that the quoted figures still
match. Synthetic data, analytical estimates and simulated scenarios only; a control-chart signal is
a reason to look, not a defect.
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
    "*Synthetic data for portfolio demonstration. The plant, its machines and its products are "
    "simulated; money is in currency units (CU). A control-chart signal is a reason to look, not a "
    "defect, and control limits are not specification limits. Special causes are injected synthetic "
    "patterns used only to evaluate the methods; capability, detection and association results are "
    "analytical estimates (`data_origin = analytical_estimate`) and the 2026 results are simulations "
    "(`data_origin = scenario`), not forecasts.*"
)
TYPES = {
    "burr": "Burr",
    "contamination": "Contamination",
    "crack": "Crack",
    "dimensional": "Dimensional (out of specification)",
    "surface_damage": "Surface damage",
}
STATUS = [
    ("capable", "Capable (Cpk at least 1.33)"),
    ("not_capable", "Not capable"),
    ("provisional_unstable", "Provisional: unstable"),
    ("provisional_non_normal", "Provisional: not normal"),
    ("insufficient_data", "Insufficient data"),
]
METHODS = [
    ("we_rules", "Western Electric rules"),
    ("we1_only", "Beyond 3 sigma only"),
    ("spec_alarm", "Outside specification (baseline)"),
]
SCENARIOS = ["Q1", "Q2", "Q3", "Q4", "Q5"]


def _cu(x: float) -> str:
    return f"{x:,.0f}"


def _pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def _n(x: float) -> str:
    return f"{x:,.0f}"


def _signed(x: float) -> str:
    return f"{x:+,.0f}"


def compute(env: str = "demo") -> dict:
    """All figures used in the summary and in the documents that quote it."""
    q, e = PROJECT / "reports" / "quality", PROJECT / "reports" / "evaluation"
    cur, raw = PROJECT / "data" / "curated", PROJECT / "data" / "raw"
    years = pd.read_csv(q / f"kpi_yearly_{env}.csv").set_index("year")
    window = pd.read_csv(q / f"kpi_window_{env}.csv").iloc[0]

    # COPQ by defect type: synthetic facts from the defect log
    defects = pd.read_parquet(cur / "defect_fact.parquet")
    by_type = defects.groupby("defect_type")[["scrap_cost", "rework_cost", "external_cost"]].sum()
    by_type["copq"] = by_type.sum(axis=1)
    by_type = by_type.sort_values("copq", ascending=False)

    machines = pd.read_csv(q / f"kpi_by_machine_{env}.csv")
    dim_m = pd.read_parquet(raw / "dim_machine.parquet")
    dim_p = pd.read_parquet(raw / "dim_process.parquet").set_index("process_id")["process_name"]
    machines = machines.merge(dim_m, on="machine_id", validate="one_to_one")
    machines["process"] = machines["process_id"].map(dim_p)
    proc = machines.groupby("process").agg(
        units=("units_produced", "sum"),
        copq=("copq", "sum"),
        alerts=("stability_alerts", "sum"),
        monitored=("subgroups_monitored", "sum"),
    )
    cap = pd.read_parquet(cur / "capability.parquet")
    status = cap["status"].value_counts()

    cfg = yaml.safe_load((PROJECT / "config.yaml").read_text(encoding="utf-8"))
    return {
        "years": years,
        "window": window,
        "by_type": by_type,
        "machines": machines.sort_values("copq", ascending=False),
        "proc": proc,
        "bq": pd.read_parquet(
            cur / "batch_quality.parquet", columns=["process_id", "production_cost", "copq"]
        ),
        "dim_p": dim_p,
        "cap": cap,
        "status": status,
        "rules": pd.read_csv(e / f"rule_detection_{env}.csv"),
        "attr": pd.read_csv(e / f"attribute_detection_{env}.csv"),
        "gate": pd.read_csv(e / f"gate_evaluation_{env}.csv").iloc[0],
        "capev": pd.read_csv(e / f"capability_evaluation_{env}.csv").set_index("group"),
        "assoc": pd.read_csv(e / f"association_{env}.csv"),
        "skpi": pd.read_csv(e / f"scenario_kpi_{env}.csv"),
        "delta": pd.read_csv(e / f"scenario_delta_{env}.csv"),
        "scenario_cfg": cfg["scenario"],
        "capability_cfg": cfg["capability"],
        "counts": {
            t: len(pd.read_parquet(raw / f"{t}.parquet"))
            for t in (
                "dim_machine",
                "dim_product",
                "production_batch",
                "measurement",
                "defect_event",
            )
        },
    }


def _s(skpi: pd.DataFrame, key: str, kpi: str) -> pd.Series:
    return skpi[(skpi["scenario_key"] == key) & (skpi["kpi"] == kpi)].iloc[0]


def _d(delta: pd.DataFrame, key: str, kpi: str) -> pd.Series:
    return delta[(delta["scenario_key"] == key) & (delta["kpi"] == kpi)].iloc[0]


def _overall_detection(rules: pd.DataFrame, method: str) -> tuple[float, float, int]:
    """Share of injected causes detected (all classes), false alarm rate, number of causes."""
    r = rules[rules["method"] == method]
    causes = r[r["detection_rate"].notna()]
    rate = float((causes["causes"] * causes["detection_rate"]).sum() / causes["causes"].sum())
    fa = float(r[r["detection_rate"].isna()]["signal_share"].iloc[0])
    return rate, fa, int(causes["causes"].sum())


def render(env: str = "demo") -> str:
    d = compute(env)
    y, w, sk, dl = d["years"], d["window"], d["skpi"], d["delta"]
    yrs = [int(i) for i in y.index]
    first, last = yrs[0], yrs[-1]

    def row(label: str, col: str, fmt) -> str:
        return f"| {label} | " + " | ".join(fmt(y.loc[i, col]) for i in yrs) + f" | {fmt(w[col])} |"

    bt = d["by_type"]
    total = float(bt["copq"].sum())
    attr_share = 1 - float(bt.loc["dimensional", "copq"]) / total
    bq = d["bq"]
    rate_by_proc = (
        bq.groupby("process_id")["copq"].sum() / bq.groupby("process_id")["production_cost"].sum()
    ).rename(index=d["dim_p"])
    proc = d["proc"].assign(copq_rate=rate_by_proc).sort_values("copq", ascending=False)
    proc["alert_rate"] = proc["alerts"] / proc["monitored"]
    top_proc_share = float(proc["copq"].iloc[0] / proc["copq"].sum())
    mach = d["machines"]
    top3 = mach.head(3)
    top3_share = float(top3["copq"].sum() / mach["copq"].sum())

    cap, st = d["cap"], d["status"]
    streams = len(cap)
    assessed = int(st.get("capable", 0) + st.get("not_capable", 0))
    provisional = int(st.get("provisional_unstable", 0) + st.get("provisional_non_normal", 0))

    det = {k: _overall_detection(d["rules"], k) for k, _ in METHODS}
    r = d["rules"]
    delay = r.set_index(["method", "cause_class"])["median_delay"]
    attr = d["attr"]
    gate, capev = d["gate"], d["capev"]
    assoc = d["assoc"]
    verdicts = assoc.groupby(["model", "verdict"]).size().unstack(fill_value=0)

    saving = {k: -_d(dl, k, "copq")["delta_mean"] for k in SCENARIOS[1:]}
    mean = {k: _s(sk, k, "copq")["mean"] for k in SCENARIOS}
    attr_cost = _s(sk, "Q1", "attribute_cost")["mean"]

    # the narrative below states these; fail rather than print a sentence the data contradicts
    assert attr_share > 0.5
    assert max(saving, key=saving.get) == "Q2" and min(saving, key=saving.get) == "Q3"
    assert det["we_rules"][0] > det["we1_only"][0] > det["spec_alarm"][0]
    assert det["we_rules"][1] > det["we1_only"][1]
    assert delay[("we_rules", "drift")] < delay[("we1_only", "drift")]
    assert all(_d(dl, k, "copq")["ci_high"] < 0 for k in SCENARIOS[1:])
    assert (
        capev.loc["assessed (gated)", "mae_cpk"]
        < capev.loc["provisional (Cpk not reported)", "mae_cpk"]
    )
    assert verdicts.loc["location_ols"].get("missed", 0) == 0

    sc, cc, c = d["scenario_cfg"], d["capability_cfg"], d["counts"]
    out = [
        f"# SDL Quality executive summary (demo data, {first} to {last})",
        "",
        NOTICE,
        "",
        "Generated by `src/analytics/build_executive_summary.py` from the pipeline outputs; "
        "do not edit by hand.",
        "",
        f"Data: {c['dim_machine']} machines, {c['dim_product']} products, "
        f"{_n(c['production_batch'])} batches, {_n(c['measurement'])} measurements and "
        f"{_n(c['defect_event'])} defect events over {first} and {last}, with "
        f"{det['we_rules'][2] + len(attr)} injected special causes ({det['we_rules'][2]} on "
        f"dimensional streams, {len(attr)} attribute spikes).",
        "",
        "## Plant quality, by year",
        "",
        "| KPI | " + " | ".join(str(i) for i in yrs) + " | Both years |",
        "|---|" + "---|" * (len(yrs) + 1),
        row("Batches", "batches", _n),
        row("Units produced", "units_produced", _n),
        row("First pass yield", "first_pass_yield", lambda v: _pct(v, 2)),
        row("Defect rate", "defect_rate", lambda v: _pct(v, 2)),
        row("Scrap rate", "scrap_rate", lambda v: _pct(v, 2)),
        row("Rework rate", "rework_rate", lambda v: _pct(v, 2)),
        row("Customer return PPM", "customer_return_ppm", _n),
        row("Scrap cost (CU)", "scrap_cost", _cu),
        row("Rework cost (CU)", "rework_cost", _cu),
        row("External failure cost (CU)", "external_failure_cost", _cu),
        row("Cost of poor quality (CU)", "copq", _cu),
        row("COPQ rate (of production cost)", "copq_rate", lambda v: _pct(v, 2)),
        row("Appraisal cost (CU)", "appraisal_cost", _cu),
        row("Calibration on-time rate", "calibration_on_time_rate", _pct),
        row("Stability alert rate", "stability_alert_rate", _pct),
        "",
        f"The plant made {_n(w['units_produced'])} units in {_n(w['batches'])} batches; "
        f"{_pct(w['first_pass_yield'], 2)} passed final inspection first time. The cost of poor "
        f"quality was {_cu(w['copq'])} CU, {_pct(w['copq_rate'], 2)} of production cost. The "
        f"stability alert rate rose from {_pct(y.loc[first, 'stability_alert_rate'])} to "
        f"{_pct(y.loc[last, 'stability_alert_rate'])} as the planted special causes accumulate in "
        "Phase II.",
        "",
        "## Where the cost of poor quality comes from (both years)",
        "",
        "| Defect type | Scrap (CU) | Rework (CU) | External failure (CU) | COPQ (CU) | Share |",
        "|---|---|---|---|---|---|",
    ]
    for t, rr in bt.iterrows():
        out.append(
            f"| {TYPES.get(t, t)} | {_cu(rr['scrap_cost'])} | {_cu(rr['rework_cost'])} | "
            f"{_cu(rr['external_cost'])} | {_cu(rr['copq'])} | {_pct(rr['copq'] / total)} |"
        )
    out += [
        "",
        f"Attribute defects (surface damage, burr, contamination, crack) carry {_pct(attr_share)} of "
        "the cost of poor quality. Control charts on the dimensions address the rest, the "
        "dimensional defects.",
        "",
        "| Process | Units produced | COPQ (CU) | COPQ rate | Stability alert rate |",
        "|---|---|---|---|---|",
    ]
    for p, rr in proc.iterrows():
        out.append(
            f"| {p} | {_n(rr['units'])} | {_cu(rr['copq'])} | {_pct(rr['copq_rate'], 2)} | "
            f"{_pct(rr['alert_rate'])} |"
        )
    out += [
        "",
        f"{proc.index[0]} holds {_pct(top_proc_share)} of the cost of poor quality. The three "
        f"machines with the highest cost ({', '.join(top3['machine_code'])}) hold "
        f"{_pct(top3_share)} of it.",
        "",
        f"## Capability, {cc['window_start'][:7]} to {cc['window_end'][:7]} (analytical estimates)",
        "",
        f"{streams} streams (product, characteristic and machine). Cp and Cpk are reported only "
        f"for streams with enough data that are stable (at most {_pct(cc['stability_max_signal_share'], 0)} of "
        f"subgroups signalling) and normal (Anderson-Darling p at least {cc['normality_alpha']}); "
        "the others get Pp and Ppk, marked provisional.",
        "",
        "| Status | Streams |",
        "|---|---|",
    ]
    for k, label in STATUS:
        out.append(f"| {label} | {int(st.get(k, 0))} |")
    out += [
        "",
        f"- {assessed} streams pass every gate; {int(st.get('capable', 0))} of them are capable "
        f"({_pct(w['capable_share'])}). {provisional} are provisional, most of them because they "
        f"are unstable ({int(st.get('provisional_unstable', 0))}).",
        f"- The gates make the reported Cpk more trustworthy: against the true in-control Cpk the "
        f"mean absolute error is {capev.loc['assessed (gated)', 'mae_cpk']:.3f} for assessed "
        f"streams and {capev.loc['provisional (Cpk not reported)', 'mae_cpk']:.3f} for the "
        "provisional ones, whose Cpk is not reported.",
        f"- The stability gate flags {_pct(gate['recall'])} of the streams with an injected cause "
        f"in the window (precision {_pct(gate['precision'])}); a flagged stream with no injected "
        "cause usually carries real common-cause instability.",
        "",
        "## Control-chart rules against injected special causes (analytical estimates)",
        "",
        f"{det['we_rules'][2]} special causes were planted in Phase II (shifts, drifts, variance "
        "increases, gauge bias, recording errors).",
        "",
        "| Method | Causes detected | Median delay on drifts (subgroups) | False alarm rate |",
        "|---|---|---|---|",
    ]
    for k, label in METHODS:
        rate, fa, _ = det[k]
        dd = delay.get((k, "drift"))
        out.append(
            f"| {label} | {_pct(rate)} | {'n/a' if pd.isna(dd) else f'{dd:.0f}'} | {_pct(fa)} |"
        )
    detected = int(attr["detected"].sum())
    out += [
        "",
        f"- The zone rules find {_pct(det['we_rules'][0])} of the causes and catch drifts after "
        f"{delay[('we_rules', 'drift')]:.0f} subgroups against {delay[('we1_only', 'drift')]:.0f} "
        f"for the 3-sigma rule alone, at the price of more false alarms ({_pct(det['we_rules'][1])} "
        f"against {_pct(det['we1_only'][1])}).",
        f"- Waiting for a part outside the specification finds {_pct(det['spec_alarm'][0])}: the "
        "process moves long before it makes bad parts.",
        f"- Attribute charts per machine detect {detected} of {len(attr)} planted defect spikes.",
        "",
        "## Process parameters (associations, not causes)",
        "",
        f"Location models fitted on {first} and checked on {last}: {verdicts.loc['location_ols', 'found']} "
        f"true effects found, {verdicts.loc['location_ols'].get('missed', 0)} missed, "
        f"{verdicts.loc['location_ols'].get('spurious', 0)} spurious. Coolant temperature and tool "
        f"wear move the dimensions. Attribute models: {verdicts.loc['attribute_logit', 'found']} "
        f"found, {verdicts.loc['attribute_logit'].get('missed', 0)} missed, "
        f"{verdicts.loc['attribute_logit'].get('spurious', 0)} spurious (tool wear and burrs, "
        "humidity and contamination, night shift and surface damage). The parameters explain the "
        "direction of the effects, not individual batches.",
        "",
        "## Improvement scenarios for 2026 (simulated)",
        "",
        f"2026 simulated from parameters estimated on the capability window, {sc['replications']} "
        "paired replications; means, and the difference to Q1 with its 95% interval.",
        "",
        "| Scenario | Items changed | COPQ (CU) | Difference to Q1 (CU) | 95% interval |",
        "|---|---|---|---|---|",
    ]
    for k in SCENARIOS:
        s = _s(sk, k, "copq")
        if k == "Q1":
            diff, ci = "reference", f"{_cu(s['p05'])} to {_cu(s['p95'])} (5th to 95th pct)"
        else:
            dd = _d(dl, k, "copq")
            diff, ci = (
                _signed(dd["delta_mean"]),
                f"{_signed(dd['ci_low'])} to {_signed(dd['ci_high'])}",
            )
        out.append(
            f"| {k} {s['scenario_name']} | {int(s['items_changed'])} | {_cu(s['mean'])} | {diff} | {ci} |"
        )
    out += [
        "",
        f"- Stabilizing the unstable streams (Q2) saves the most: {_cu(saving['Q2'])} CU a year, "
        f"{_pct(saving['Q2'] / mean['Q1'])} of the simulated COPQ.",
        f"- Reducing variation on the streams below Cpk 1.33 (Q4) saves {_cu(saving['Q4'])} CU; "
        f"centring the off-target streams (Q3) only {_cu(saving['Q3'])} CU.",
        f"- Bringing the three machines with the most attribute defects to the median (Q5) saves "
        f"{_cu(saving['Q5'])} CU; attribute defects stay {_cu(attr_cost)} CU a year in every "
        "scenario that only works on the dimensions.",
        "",
        "## Recommendations",
        "",
        "1. Stabilize first: find the special causes on the unstable streams before any capability "
        "project, using the zone rules on the control charts.",
        "2. Report Cpk only for streams that pass the stability and normality gates; publish the "
        "others as provisional Ppk.",
        "3. Reduce variation on the assessed streams below Cpk 1.33; centring alone is worth little.",
        "4. Start a separate attribute defect programme (surface damage, burr, contamination): it "
        "is most of the cost of poor quality and control charts on the dimensions do not reach it.",
        "5. Check tool-wear and coolant-temperature control first; they are the parameters with a "
        "consistent effect on the dimensions.",
        "",
        "## What this does not show",
        "",
        "Synthetic data, not a real plant. The special causes and the methods have the same author, "
        "so detection rates are an upper bound. Capability indices are estimates for a synthetic "
        "process, not validated capability; the scenarios use a normal approximation and estimated "
        "rates, and assume a stabilized stream runs at its Phase I sigma. Association models show "
        "directions, not causes. One seed and one synthetic world. See `docs/model_card.md`.",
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
