# ruff: noqa: E501
"""Run the SDL Quality analytics (M4): rule and gate evaluation, association models, scenarios.

Ground truth is passed only to the evaluation functions and to `score_against_truth`, never to the
SPC rules, the capability gates, the association models or the scenario inputs. Output tables:
rule_evaluation, association (analytical_estimate) and scenario_run, scenario_kpi, scenario_delta
(scenario).
"""

from __future__ import annotations

import importlib.util
import sys
import warnings
from pathlib import Path

import pandas as pd

from sdl.scenario_engine import DataOrigin, tag_origin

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


ev = _load("sdl_quality_evaluation", HERE / "evaluation.py")
assoc = _load("sdl_quality_association", HERE / "association.py")
scen = _load("sdl_quality_scenarios", PROJECT / "src/simulation/scenarios.py")


def run_analytics(cfg, tables: dict, curated: dict, gt: dict):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        evaluation = ev.evaluation_summary(tables, curated, gt, cfg)
    est = assoc.association(curated, cfg)
    scored = assoc.score_against_truth(est, cfg)
    runs, inp = scen.run_scenarios(tables, curated, cfg)
    summary, deltas = scen.summarize(runs, cfg), scen.paired_deltas(runs, cfg)
    origin = DataOrigin.ANALYTICAL_ESTIMATE
    analytic = {
        "rule_evaluation": tag_origin(evaluation["detection"], origin),
        "association": est,
        "scenario_run": runs,
        "scenario_kpi": summary,
        "scenario_delta": deltas,
    }
    info = {**evaluation, "association": scored, "summary": summary, "deltas": deltas, "inp": inp}
    return analytic, info


def _pct(x, digits: int = 1) -> str:
    return "n/a" if pd.isna(x) else f"{x:.{digits}%}"


def _num(x, fmt: str = "{:.1f}") -> str:
    return "n/a" if pd.isna(x) else fmt.format(x)


def evaluation_markdown(env: str, cfg, info: dict) -> str:
    sc = cfg.raw["spc"]
    lines = [
        f"# SDL Quality: SPC, capability and association evaluation ({env})",
        "",
        "_Synthetic data. Special causes are injected by the generator; a signal is a reason to "
        "look, not a finding. The results show that the methods find planted patterns, not that "
        "they would work on a real line._",
        "",
        f"Phase I: subgroups up to {sc['phase1_end']} (at most {sc['phase1_max_iterations']} rounds of "
        "exclusion). Phase II from then on; special causes start only in Phase II. Methods: "
        "`we_rules` (Western Electric 1 to 4 on the location chart, 1 on the dispersion chart), "
        "`we1_only` (a point outside the 3-sigma limits), `spec_alarm` (a subgroup mean outside "
        "the specification).",
        "",
        "## Stream special causes: detection by method",
        "",
        "Delay in subgroups from the cause's first subgroup to the first signal. The last row of "
        "each method is the share of Phase II subgroups with no cause that signal.",
        "",
        "| Method | Cause class | Causes | Detected | Median delay | Signal share |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in info["detection"].iterrows():
        lines.append(
            f"| {r['method']} | {r['cause_class']} | {int(r['causes']):,d} | "
            f"{_pct(r['detection_rate'])} | {_num(r['median_delay'])} | "
            f"{_pct(r['signal_share'])} |"
        )
    a = info["attribute"]
    lines += [
        "",
        "## Attribute spikes (p or Laney p' chart per machine)",
        "",
        f"{int(a['detected'].sum())} of {len(a)} spikes detected; median delay "
        f"{_num(a['delay'].median())} batches. Clustered defect events make the chart act as an "
        "event detector, so clean batches also signal (see the model card).",
        "",
        "## Stability gate against injected causes in the capability window",
        "",
        "| Flagged and caused | Flagged, no cause | Missed | Not flagged, no cause | Precision "
        "| Recall |",
        "|---|---|---|---|---|---|",
    ]
    g = info["gate"].iloc[0]
    lines.append(
        f"| {int(g['flagged_and_caused'])} | {int(g['flagged_no_cause'])} | "
        f"{int(g['not_flagged_caused'])} | {int(g['not_flagged_no_cause'])} | {_pct(g['precision'])} | {_pct(g['recall'])} |"
    )
    lines += [
        "",
        "A flagged stream with no cause usually carries real common-cause instability (tool wear, "
        "thermal effects, batch offsets) that the gate is right to question.",
        "",
        "## Capability estimates against the true in-control Cpk",
        "",
        "| Group | Streams | Mean absolute error of Cpk | Agreement on Cpk >= 1.33 |",
        "|---|---|---|---|",
    ]
    for _, r in info["capability_eval"].iterrows():
        lines.append(
            f"| {r['group']} | {int(r['streams'])} | {r['mae_cpk']:.3f} | "
            f"{_pct(r['class_agreement'])} |"
        )
    s = info["association"]
    counts = s.groupby(["model", "verdict"]).size().unstack(fill_value=0)
    lines += [
        "",
        "## Association models against the generator's effects",
        "",
        "Fitted on 2024, checked on 2025. `found` = significant at 5% with the true sign; "
        "`missed` = true effect not found; `spurious` = significant where the generator has no "
        "effect. Coefficients are associations, not causal effects.",
        "",
        "| Model | Found | Missed | Spurious | Correct null |",
        "|---|---|---|---|---|",
    ]
    for model, r in counts.iterrows():
        lines.append(
            f"| {model} | {r.get('found', 0)} | {r.get('missed', 0)} | {r.get('spurious', 0)} | "
            f"{r.get('correct_null', 0)} |"
        )
    loc = s[s["model"] == "location_ols"].drop_duplicates("outcome")
    att = s[s["model"] == "attribute_logit"].drop_duplicates("outcome")
    lines += [
        "",
        f"Location models: test RMSE {loc['test_rmse'].mean():.3f} against "
        f"{loc['test_rmse_baseline'].mean():.3f} for the training mean (average over "
        f"{len(loc)} characteristics). Attribute models: test AUC "
        + ", ".join(f"{r['outcome']} {r['test_auc']:.2f}" for _, r in att.iterrows())
        + ". Process parameters explain little of the batch-to-batch variation; the value of the "
        "models is in the direction of the effects, not in prediction.",
        "",
        "| Model | Outcome | Term | Coefficient | p-value | Verdict |",
        "|---|---|---|---|---|---|",
    ]
    for _, r in s[s["verdict"] != "correct_null"].iterrows():
        lines.append(
            f"| {r['model']} | {r['outcome']} | {r['term']} | {r['coef']:+.4f} | "
            f"{r['p_value']:.2g} | {r['verdict']} |"
        )
    return "\n".join(lines) + "\n"


def write_reports(env: str, edir: Path, cfg, info: dict) -> None:
    """Evaluation and scenario reports and CSVs (reports/evaluation)."""
    edir.mkdir(parents=True, exist_ok=True)
    (edir / f"evaluation_{env}.md").write_text(
        evaluation_markdown(env, cfg, info), encoding="utf-8"
    )
    csv = {
        "rule_detection": info["detection"],
        "attribute_detection": info["attribute"],
        "gate_evaluation": info["gate"],
        "capability_evaluation": info["capability_eval"],
        "association": info["association"],
        "scenario_kpi": info["summary"],
        "scenario_delta": info["deltas"],
    }
    for name, df in csv.items():
        df.to_csv(edir / f"{name}_{env}.csv", index=False, float_format="%.6f")
    md = scen.report_markdown(env, cfg, info["summary"], info["deltas"], info["inp"])
    (edir / f"scenarios_{env}.md").write_text(md, encoding="utf-8")
