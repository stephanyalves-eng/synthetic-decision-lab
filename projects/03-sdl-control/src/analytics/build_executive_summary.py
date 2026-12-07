"""Write reports/executive/executive_summary.md from the pipeline outputs.

Usage (repository root, venv active; the demo dataset and scenario run must exist):
    python projects/03-sdl-control/src/analytics/build_executive_summary.py --env demo

Every number in the summary is computed here: KPIs from the curated tables (`kpis.compute_all`),
model results by re-running the M4 evaluation on the saved dataset (`run_analytics`, about 5 s),
scenario results from the scenario CSVs. The action brief, the case study and the README quote
these figures, and a test checks that the quoted figures still match. Synthetic data, analytical
estimates and simulated scenarios only.
"""

# ruff: noqa: E501  (long report strings)
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ROOT = PROJECT.parents[1]

NOTICE = (
    "*Synthetic data for portfolio demonstration. The supply network is simulated, not a real "
    "company. Segments, flags, forecasts and stockout risk are analytical estimates "
    "(`data_origin = analytical_estimate`); scenario results are simulations "
    "(`data_origin = scenario`). None of them is an observed fact or a validated probability.*"
)
SCENARIOS = [
    ("S1", "S1 Supplier outage"),
    ("S2", "S2 Lane congestion"),
    ("S3", "S3 Demand spike"),
    ("S4", "S4 Outage with mitigation"),
    ("S5", "S5 Combined"),
    ("S4_vs_S1", "S4 minus S1 (mitigation given the outage)"),
]
SEGMENTS = ["reliable", "chronically_late", "erratic", "short_shipper", "insufficient_data"]
PROBLEM = ["chronically_late", "erratic"]


def _load(name: str, path: Path):
    if name in sys.modules:
        return sys.modules[name]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}%"


def _pp(x: float) -> str:
    return f"{100 * x:+.2f} pp"


def _read(folder: str) -> dict[str, pd.DataFrame]:
    return {
        f.stem: pd.read_parquet(f) for f in sorted((PROJECT / "data" / folder).glob("*.parquet"))
    }


def compute(env: str = "demo") -> dict:
    """All figures used in the summary and in the documents that quote it."""
    from sdl.synthetic_core import load_config

    kp = _load("sdl_control_kpis_sum", PROJECT / "src/analytics/kpis.py")
    ra = _load("sdl_control_run_analytics_sum", PROJECT / "src/analytics/run_analytics.py")
    cfg = load_config(
        ROOT / "configs" / "base.yaml",
        ROOT / "configs" / "environments" / f"{env}.yaml",
        PROJECT / "config.yaml",
    )
    raw, cur, gt = _read("raw"), _read("curated"), _read("ground_truth")
    # ground truth is passed only to the evaluation functions, as in the pipeline
    _, ev = ra.run_analytics(cfg, raw, cur, gt)

    network = kp.compute_all(cur)
    names = raw["dim_warehouse"].set_index("warehouse_id")["warehouse_name"].to_dict()
    dcs = {names[w]: kp.compute_all(cur, warehouse=int(w)) for w in sorted(names)}
    cats = sorted(cur["po_line_fact"]["category"].unique())
    categories = {c: kp.compute_all(cur, category=c) for c in cats}

    flags = cur["exception_flag"]
    spikes = flags[flags["kind"] == "demand_spike"]
    spike_cat = spikes["entity"].mode().iloc[0]
    months = kp.months_of(cur)
    by_month = {m: kp.compute_all(cur, category=spike_cat, month=m) for m in months}
    worst_month = min(by_month, key=lambda m: by_month[m]["fill_rate_unit"])

    seg = cur["supplier_segment"]
    po = cur["po_line_fact"]
    po = po[po["in_scope"] & po["is_received"]].merge(
        seg[["supplier_id", "segment"]], on="supplier_id", how="left"
    )
    late = ~po["is_on_time"].astype(bool)
    seg_table = pd.DataFrame(
        {
            "suppliers": seg["segment"].value_counts(),
            "line_share": po["segment"].value_counts(normalize=True),
            "late_share": po.loc[late, "segment"].value_counts(normalize=True),
        }
    ).reindex(SEGMENTS)

    fc = pd.read_csv(PROJECT / "reports" / "evaluation" / f"forecast_eval_{env}.csv")
    delta = pd.read_csv(PROJECT / "reports" / "evaluation" / f"scenario_delta_{env}.csv")
    skpi = pd.read_csv(PROJECT / "reports" / "evaluation" / f"scenario_kpi_{env}.csv")
    return {
        "network": network,
        "dcs": dcs,
        "categories": categories,
        "spike_cat": spike_cat,
        "spike_flags": len(spikes),
        "spike_months": sorted(spikes["year_month"].unique()),
        "worst_month": worst_month,
        "worst_month_kpis": by_month[worst_month],
        "segments": seg_table,
        "suppliers_total": len(raw["dim_supplier"]),
        "ev": ev,
        "forecast": fc[fc["horizon_weeks"] == 1].set_index("model"),
        "delta": delta,
        "baseline": skpi[skpi["scenario_key"] == "A"].set_index("kpi"),
        "replications": int(delta["n"].iloc[0]),
        "n_weeks": int(cur["sku_dc_week"]["week_key"].nunique()),
    }


def _delta(delta: pd.DataFrame, key: str, kpi: str) -> pd.Series:
    return delta[(delta["scenario_key"] == key) & (delta["kpi"] == kpi)].iloc[0]


def _cell(r: pd.Series, days: bool = False) -> str:
    if days:
        txt = f"{r['delta_mean']:+.2f} d ({r['ci_low']:+.2f} to {r['ci_high']:+.2f})"
    else:
        lo, hi = 100 * r["ci_low"], 100 * r["ci_high"]
        txt = f"{_pp(r['delta_mean'])} ({lo:+.2f} to {hi:+.2f})"
    return f"**{txt}**" if r["excludes_zero"] else txt


def render(env: str = "demo") -> str:
    d = compute(env)
    n, dcs, cats, ev = d["network"], d["dcs"], d["categories"], d["ev"]
    seg, lr, st = ev["segmentation"], ev["late_risk"]["models"], ev["stockout"]["calibrated"]
    fc, delta, base = d["forecast"], d["delta"], d["baseline"]

    out = [
        f"# SDL Control executive summary (demo data, {d['n_weeks']} weeks)",
        "",
        NOTICE,
        "",
        "Generated by `src/analytics/build_executive_summary.py` from the pipeline outputs; "
        "do not edit by hand.",
        "",
        "## Network, whole window",
        "",
        "| KPI | Value |",
        "|---|---|",
        f"| OTIF, purchase-order lines | {_pct(n['otif_line'])} |",
        f"| On-time rate (supplier) | {_pct(n['on_time_rate'])} |",
        f"| In-full rate (supplier) | {_pct(n['in_full_rate'])} |",
        f"| Lead time, mean (days) | {n['lead_time_days']:.1f} |",
        f"| Lead time, P90 (days) | {n['lead_time_p90_days']:.0f} |",
        f"| Delayed shipments | {_pct(n['delayed_shipment_rate'])} |",
        f"| Customer fill rate (units) | {_pct(n['fill_rate_unit'])} |",
        f"| Backorder rate | {_pct(n['backorder_rate'])} |",
        f"| Days of supply | {n['days_of_supply']:.1f} |",
        f"| Stockout rate (SKU-DC weeks) | {_pct(n['stockout_rate'])} |",
        f"| Forecast accuracy, 1 week (estimate) | {_pct(n['forecast_accuracy'])} |",
        f"| Stockout risk, next 14 days (estimate) | {_pct(n['stockout_risk'])} |",
        "",
        f"Roughly one purchase-order line in four misses OTIF ({_pct(1 - n['otif_line'])}). "
        f"Most of the miss is timing: on-time is {_pct(n['on_time_rate'])}, in-full "
        f"{_pct(n['in_full_rate'])}.",
        "",
        "## By distribution centre",
        "",
        "| DC | OTIF (line) | Fill rate | Backorder | Exception rate | Days of supply | Stockout rate |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, k in dcs.items():
        out.append(
            f"| {name} | {_pct(k['otif_line'])} | {_pct(k['fill_rate_unit'])} | "
            f"{_pct(k['backorder_rate'])} | {_pct(k['exception_rate'])} | "
            f"{k['days_of_supply']:.1f} | {_pct(k['stockout_rate'])} |"
        )
    low = min(dcs, key=lambda x: dcs[x]["otif_line"])
    high_exc = max(dcs, key=lambda x: dcs[x]["exception_rate"])
    spread = max(k["otif_line"] for k in dcs.values()) - min(k["otif_line"] for k in dcs.values())
    out += [
        "",
        f"{low} has the lowest OTIF ({_pct(dcs[low]['otif_line'])}), the highest backorder rate "
        f"({_pct(dcs[low]['backorder_rate'])}) and the fewest days of supply. {high_exc} has the "
        f"highest exception rate ({_pct(dcs[high_exc]['exception_rate'])}). The OTIF spread "
        f"between DCs is {100 * spread:.1f} points: the network problem is mostly supplier-wide, "
        "not one DC.",
        "",
        "## By category",
        "",
        "| Category | OTIF (line) | Fill rate | Stockout rate | Forecast accuracy (estimate) |",
        "|---|---|---|---|---|",
    ]
    for c, k in cats.items():
        out.append(
            f"| {c} | {_pct(k['otif_line'])} | {_pct(k['fill_rate_unit'])} | "
            f"{_pct(k['stockout_rate'])} | {_pct(k['forecast_accuracy'])} |"
        )
    sc, wm, wk = d["spike_cat"], d["worst_month"], d["worst_month_kpis"]
    others = [k["fill_rate_unit"] for c, k in cats.items() if c != sc]
    out += [
        "",
        f"{sc} is the outlier: fill rate {_pct(cats[sc]['fill_rate_unit'])} against "
        f"{_pct(min(others))} to {_pct(max(others))} for the others, stockout rate "
        f"{_pct(cats[sc]['stockout_rate'])}, forecast accuracy {_pct(cats[sc]['forecast_accuracy'])}. "
        f"All {d['spike_flags']} demand-spike flags raised by the exception rule are in {sc} "
        f"(months {', '.join(d['spike_months'])}). In {wm} its fill rate fell to "
        f"{_pct(wk['fill_rate_unit'])}. Supplier OTIF in {sc} is normal "
        f"({_pct(cats[sc]['otif_line'])}): the service loss comes from demand, not from supply.",
        "",
        "## Suppliers (segments are estimates)",
        "",
        f"{d['suppliers_total']} suppliers; segments from observed delivery behaviour.",
        "",
        "| Segment | Suppliers | Share of received lines | Share of late lines |",
        "|---|---|---|---|",
    ]
    tab = d["segments"]
    for s, r in tab.iterrows():
        out.append(
            f"| {s} | {int(r['suppliers'])} | {_pct(r['line_share'])} | {_pct(r['late_share'])} |"
        )
    prob_sup = int(tab.loc[PROBLEM, "suppliers"].sum())
    prob_lines = tab.loc[PROBLEM, "line_share"].sum()
    prob_late = tab.loc[PROBLEM, "late_share"].sum()
    out += [
        "",
        f"Chronically late and erratic suppliers ({prob_sup}) carry {_pct(prob_lines)} of the "
        f"received lines and {_pct(prob_late)} of the late ones.",
        "",
        f"Checked against the simulated supplier profiles, the segments agree {_pct(seg['accuracy'])} "
        f"of the time over {seg['n']} suppliers with enough history. Flagging any non-reliable "
        f"segment finds {_pct(seg['candidate']['recall'])} of the problem suppliers, against "
        f"{_pct(seg['baseline']['recall'])} for a plain on-time threshold (below 80%).",
        "",
        "## Models (analytical estimates, checked on held-out weeks)",
        "",
        "| Model | Result | Baseline |",
        "|---|---|---|",
        f"| Late-delivery risk of a PO line (logistic) | AUC {lr['logistic (candidate)']['auc']:.3f} "
        f"| supplier history alone: AUC {lr['supplier history (baseline)']['auc']:.3f} |",
        f"| Demand forecast, 1 week ahead (exponential smoothing) | WAPE "
        f"{fc.loc['exponential_smoothing', 'wape']:.3f} | moving average "
        f"{fc.loc['moving_average_4', 'wape']:.3f}; naive {fc.loc['naive', 'wape']:.3f} |",
        f"| Stockout risk, next 14 days (calibrated) | AUC {st['auc_model']:.3f}, Brier "
        f"{st['brier_model']:.3f} | low days of supply: AUC {st['auc_baseline_dos']:.3f}; "
        f"constant: Brier {st['brier_constant']:.3f} |",
        "",
        "- The late-delivery model does not beat supplier history; it adds nothing and is not "
        "recommended for use.",
        "- Exponential smoothing beats both baselines at every horizon, but a 1-week WAPE of "
        f"{fc.loc['exponential_smoothing', 'wape']:.2f} is still high at SKU-DC-week level: plan "
        "on aggregates and safety stock, not on point forecasts per SKU.",
        "- Stockout risk ranks no better than days of supply; its value is calibration (a score "
        "whose level matches the simulated outcome rate), not better ranking.",
        "",
        "## What disruptions would do (simulated)",
        "",
        f"Difference from baseline A, mean and 95% interval over {d['replications']} paired "
        "replications on a reduced network; **bold** means the interval excludes zero. Baseline "
        f"A: OTIF {_pct(base.loc['otif_line', 'mean'], 2)}, fill rate "
        f"{_pct(base.loc['fill_rate_unit', 'mean'], 2)}, days of supply "
        f"{base.loc['days_of_supply', 'mean']:.2f}.",
        "",
        "| Scenario | OTIF (line) | Fill rate | Days of supply |",
        "|---|---|---|---|",
    ]
    for key, name in SCENARIOS:
        out.append(
            f"| {name} | {_cell(_delta(delta, key, 'otif_line'))} | "
            f"{_cell(_delta(delta, key, 'fill_rate_unit'))} | "
            f"{_cell(_delta(delta, key, 'days_of_supply'), days=True)} |"
        )
    s1f, s5f, s5o, s2o = (
        _delta(delta, "S1", "fill_rate_unit"),
        _delta(delta, "S5", "fill_rate_unit"),
        _delta(delta, "S5", "otif_line"),
        _delta(delta, "S2", "otif_line"),
    )
    mf, md = (
        _delta(delta, "S4_vs_S1", "fill_rate_unit"),
        _delta(delta, "S4_vs_S1", "days_of_supply"),
    )
    out += [
        "",
        f"- A 21-day outage of the five suppliers with the most SKUs (S1) costs {abs(100 * s1f['delta_mean']):.2f} "
        "points of fill rate.",
        f"- Lane congestion (S2) hits OTIF hardest of the single disruptions "
        f"({_pp(s2o['delta_mean'])}).",
        f"- All three together (S5): fill rate {_pp(s5f['delta_mean'])}, OTIF {_pp(s5o['delta_mean'])}.",
        f"- Three extra days of safety stock, given the outage (S4 minus S1), recover "
        f"{_pp(mf['delta_mean'])} of fill rate ({_pp(mf['ci_low'])} to {_pp(mf['ci_high'])}) at "
        f"{md['delta_mean']:+.2f} days of supply. The extra stock has a carrying cost that is not "
        "priced here.",
        "",
        "## Recommendations",
        "",
        f"1. Review the chronically late and erratic suppliers first: {_pct(prob_late)} of late "
        "lines come from them. Use the segment as a review list, not as a verdict.",
        f"2. Treat {sc} as a demand problem: watch its demand-spike flag and review its safety "
        "stock. Pressing its suppliers would not help; their OTIF is normal. (No scenario was "
        f"run for {sc} alone.)",
        f"3. Look at {low} for backorders and days of supply before the other DCs.",
        "4. Do not put the late-delivery model into use; supplier history ranks lines as well.",
        "5. Price the safety-stock option (S4) before adopting it: the simulation shows the "
        "service gain, not its cost.",
        "",
        "## What this does not show",
        "",
        "Synthetic data and models, not a real supply chain. Segments, flags and model scores were "
        "checked against truth from the same generator, so agreement shows the methods recover the "
        "planted structure. No cost or financial result is modelled. Scenario sizes (outage "
        "length, supplier choice, congestion days, spike size, safety-stock rule) are assumptions; "
        "scenarios ran on a reduced network with few replications. See `docs/model_card.md`.",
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
