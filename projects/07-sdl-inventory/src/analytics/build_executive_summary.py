"""Write the M6 documents of SDL Inventory from the pipeline outputs.

Usage (repository root, venv active; the demo dataset must exist):
    python projects/07-sdl-inventory/src/analytics/build_executive_summary.py --env demo

Writes reports/executive/executive_summary.md and a3_improvement_report.md and the drafts
assets/publication/case_study.md and linkedin_post_draft.md (drafts, never published by this
script). Every figure is computed here from the reference files the build writes
(reports/quality/kpi_*, reports/evaluation/*.csv) and the curated category labels; no ground-truth
table is read. The other documents quote the figures of the summary and a test checks that they
match. Synthetic data, analytical estimates and simulated scenarios only.
"""

# ruff: noqa: E501  (long report strings)
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]

NOTICE = (
    "*Synthetic data for portfolio demonstration. The network, its SKUs and its suppliers are "
    "simulated; money is in currency units (CU). Forecast errors are analytical estimates "
    "(`data_origin = analytical_estimate`); the policy recommendation and every 2026 result are "
    "simulations (`data_origin = scenario`), not forecasts and not validated risk probabilities. "
    "Excess and slow-moving stock are exposure, not a loss.*"
)
REPORT_URL = "https://app.powerbi.com/view?r=eyJrIjoiYmM0MzMyOWMtYWE5Ni00NDM3LWE2OTItYjMzNzQxYTcyMzg2IiwidCI6ImQ2OTBkMjc5LTMyY2YtNDFhMi04NGI5LTVjYWNmNWQxZTNkOSJ9"
SCEN = {
    "I2": "I2 Optimized policy",
    "I3": "I3 Reduce stock only",
    "I4": "I4 Higher service targets",
    "I5": "I5 Faster suppliers",
}


def _cu(x: float) -> str:
    return f"{x:,.0f}"


def _pct(x: float, d: int = 1) -> str:
    return f"{x * 100:.{d}f}%"


def figures(env: str) -> dict:
    q, e = PROJECT / "reports" / "quality", PROJECT / "reports" / "evaluation"
    yr = pd.read_csv(q / f"kpi_yearly_{env}.csv", index_col=0)
    cat = pd.read_csv(q / f"kpi_by_category_{env}.csv")
    names = pd.read_parquet(PROJECT / "data" / "raw" / "dim_category.parquet")
    cat = cat.merge(names[["category_id", "category_name"]], on="category_id")
    seg = pd.read_csv(q / f"kpi_by_segment_{env}.csv")
    sk = pd.read_csv(e / f"scenario_kpi_{env}.csv")
    sd = pd.read_csv(e / f"scenario_delta_{env}.csv")
    sv = pd.read_csv(e / f"savings_{env}.csv")
    fr = pd.read_csv(e / f"frontier_{env}.csv")
    fe = pd.read_csv(e / f"forecast_evaluation_{env}.csv")
    pc = pd.read_csv(e / f"policy_calibration_{env}.csv")
    last = yr.index.max()
    y = yr.loc[last]
    f: dict = {"env": env, "year": int(last), "kpi": y.to_dict(), "prev": yr.iloc[0].to_dict()}
    f["top_exposure"] = (
        cat.sort_values("working_capital_exposure", ascending=False)
        .iloc[0][["category_name", "working_capital_exposure", "exposure_share"]]
        .to_dict()
    )
    f["lowest_service_cat"] = (
        cat.sort_values("service_level").iloc[0][["category_name", "service_level"]].to_dict()
    )
    a = seg[seg["segment_id"].str.startswith("A")]
    f["a_share_inventory"] = float(a["inventory_value"].sum() / seg["inventory_value"].sum())
    tc = sk[sk["kpi"] == "total_cost"].set_index("scenario")
    f["i1_cost"] = float(tc.loc["I1", "mean"])
    f["i1_fill"] = float(sk[(sk.scenario == "I1") & (sk.kpi == "fill_rate")]["mean"].iloc[0])
    f["i1_inv"] = float(
        sk[(sk.scenario == "I1") & (sk.kpi == "avg_inventory_value")]["mean"].iloc[0]
    )
    f["scen"] = {}
    for s in SCEN:
        d = sd[(sd.scenario == s)].set_index("kpi")
        f["scen"][s] = {
            "saving": -float(d.loc["total_cost", "mean_delta"]),
            "lo": -float(d.loc["total_cost", "ci_high"]),
            "hi": -float(d.loc["total_cost", "ci_low"]),
            "better": float(d.loc["total_cost", "share_better"]),
            "fill": float(d.loc["fill_rate", "mean_delta"]),
            "inv": float(d.loc["avg_inventory_value", "mean_delta"]),
            "lost": float(d.loc["lost_margin", "mean_delta"]),
            "order": float(d.loc["ordering_cost", "mean_delta"]),
        }
    for _, r in sv.iterrows():
        f.setdefault("sav", {})[f"{r['scenario']}_{r['basis']}"] = {
            "net": float(r["net_saving"]),
            "inv": float(r["inventory_reduction"]),
        }
    best = fr.loc[fr["is_cost_minimum"]].iloc[0]
    f["frontier_best"] = {
        "target": float(best["target_fill_rate"]),
        "cost": float(best["total_cost"]),
        "fill": float(best["fill_rate"]),
    }
    f["frontier_lo"] = {
        "target": float(fr.iloc[0]["target_fill_rate"]),
        "cost": float(fr.iloc[0]["total_cost"]),
        "fill": float(fr.iloc[0]["fill_rate"]),
    }
    allr = fe[fe["demand_class"] == "all"].set_index("method")["wape"]
    f["wape_naive"] = float(allr.iloc[0])
    f["wape_best"] = float(allr.min())
    f["wape_best_method"] = str(allr.idxmin())
    pl = fe[fe["method"].str.startswith("Planning")].set_index("demand_class")["wape"]
    f["wape_smooth"], f["wape_inter"] = float(pl["smooth"]), float(pl["intermittent"])
    cal = pc[pc["demand_class"] == "all"].iloc[0]
    f["cal_target"], f["cal_opt"], f["cal_cur"] = (
        float(cal["target_fill_rate"]),
        float(cal["simulated_fill_optimized"]),
        float(cal["simulated_fill_current"]),
    )
    return f


def summary(f: dict) -> str:
    k, p = f["kpi"], f["prev"]
    s2, s5, s3, s4 = (f["scen"][x] for x in ("I2", "I5", "I3", "I4"))
    th2, si2 = f["sav"]["I2_theoretical"], f["sav"]["I2_simulated"]
    return f"""# SDL Inventory: executive summary ({f["env"]})

{NOTICE}

## Headline

A synthetic distribution network of 5,000 SKUs at four warehouses serves {_pct(k["service_level"])} of demanded units from stock in {f["year"]} with {k["inventory_turnover"]:.1f} inventory turns ({k["days_of_inventory"]:.0f} days of inventory). Working capital exposure (excess plus slow-moving stock) is {_cu(k["working_capital_exposure"])} CU, {_pct(k["exposure_share"])} of inventory value, up from {_pct(p["exposure_share"])} in the first year. An optimized policy (safety stock for each position's fill-rate target with lead-time variance, EOQ order quantity under MOQ and pack size) lowers the simulated annual total cost by {_cu(s2["saving"])} CU against the current policy ({_cu(f["i1_cost"])} CU), mostly through fewer orders, and costs {abs(s2["fill"]) * 100:.1f} points of fill rate.

## Key figures ({f["year"]})

| KPI | Value |
|---|---|
| Service level (fill rate) | {_pct(k["service_level"])} |
| Inventory turnover | {k["inventory_turnover"]:.2f} |
| Days of inventory | {k["days_of_inventory"]:.1f} |
| Inventory value at year end (CU) | {_cu(k["inventory_value"])} |
| Working capital exposure (CU) | {_cu(k["working_capital_exposure"])} |
| Exposure share | {_pct(k["exposure_share"])} |
| On-time rate | {_pct(k["on_time_rate"])} |
| OTIF rate | {_pct(k["otif_rate"])} |
| Lost margin (CU) | {_cu(k["lost_margin"])} |

## Where the capital is

- A-class positions hold {_pct(f["a_share_inventory"], 0)} of the inventory value.
- {f["top_exposure"]["category_name"]} has the largest exposure, {_cu(f["top_exposure"]["working_capital_exposure"])} CU ({_pct(f["top_exposure"]["exposure_share"])} of its stock); {f["lowest_service_cat"]["category_name"]} has the lowest service level, {_pct(f["lowest_service_cat"]["service_level"])}.
- Exposure is the stock that the last 26 weeks of demand do not need (or that turns less than once a year). Part of it may still sell.

## Policy scenarios (simulated 2026, 30 paired replications, 95% intervals)

| Scenario | Total-cost saving (CU) | 95% interval | Fill-rate change | Average inventory change (CU) |
|---|---|---|---|---|
| I2 Optimized policy | {_cu(s2["saving"])} | {_cu(s2["lo"])} to {_cu(s2["hi"])} | {s2["fill"] * 100:+.1f} pt | {_cu(s2["inv"])} |
| I3 Reduce stock only | {_cu(s3["saving"])} | {_cu(s3["lo"])} to {_cu(s3["hi"])} | {s3["fill"] * 100:+.1f} pt | {_cu(s3["inv"])} |
| I4 Higher service targets | {_cu(s4["saving"])} | {_cu(s4["lo"])} to {_cu(s4["hi"])} | {s4["fill"] * 100:+.1f} pt | {_cu(s4["inv"])} |
| I5 Faster suppliers | {_cu(s5["saving"])} | {_cu(s5["lo"])} to {_cu(s5["hi"])} | {s5["fill"] * 100:+.1f} pt | {_cu(s5["inv"])} |

- Only reducing stock (I3) does not pay: inventory falls by {_cu(abs(s3["inv"]))} CU but lost margin rises by {_cu(s3["lost"])} CU, so the total cost changes by {_cu(s3["saving"])} CU.
- The theoretical saving of I2 ({_cu(th2["net"])} CU, holding plus ordering, no stockouts) is larger than the simulated one ({_cu(si2["net"])} CU, including lost margin). They are different quantities and are never added.
- Cost against service: with one fill-rate target for every position the simulated cost is lowest at a {_pct(f["frontier_best"]["target"])} target ({_cu(f["frontier_best"]["cost"])} CU, fill {_pct(f["frontier_best"]["fill"])}); the curve is nearly flat because lot sizes and MOQs already protect most demand, and the lost-margin assumption favours high service.

## Forecast and safety-stock evidence

- Holdout WAPE (weeks 79 to 104): naive {_pct(f["wape_naive"])}, best method {_pct(f["wape_best"])} ({f["wape_best_method"]}). By class the planning rule gives {_pct(f["wape_smooth"])} for smooth and {_pct(f["wape_inter"])} for intermittent demand: the forecast is weak where demand is sporadic.
- The optimized policy targets a {_pct(f["cal_target"])} fill rate and the simulation delivers {_pct(f["cal_opt"])}; the current policy delivers {_pct(f["cal_cur"])} in the same simulation.

## Limitations

- Synthetic data and one seed; no result transfers to a real network.
- The simulated current policy serves more demand ({_pct(f["i1_fill"])}) than the {f["year"]} history ({_pct(k["service_level"])}), so absolute savings are optimistic; compare scenarios with each other.
- No seasonality in the forecast; the normal approximation is weak for intermittent and lumpy demand.
- Excess and slow-moving values depend on the 26-week cover and turnover thresholds in `config.yaml`.
"""


def a3(f: dict) -> str:
    k, s2, s3, s5 = f["kpi"], f["scen"]["I2"], f["scen"]["I3"], f["scen"]["I5"]
    return f"""# A3 improvement report: working capital and service in the distribution network ({f["env"]})

{NOTICE}

| | |
|---|---|
| **1. Background** | The network holds {_cu(k["inventory_value"])} CU of stock with {k["inventory_turnover"]:.1f} turns and a {_pct(k["service_level"])} fill rate. Exposure to excess and slow-moving stock reached {_pct(k["exposure_share"])} of inventory value. |
| **2. Current condition** | {_cu(f["i1_cost"])} CU simulated annual cost of the current policy (holding, ordering and lost margin). On-time rate {_pct(k["on_time_rate"])}, OTIF {_pct(k["otif_rate"])}. |
| **3. Goal** | Lower the total cost of the replenishment policy without giving up more than one point of fill rate. |
| **4. Root-cause analysis** | Reorder points and order quantities were set by a fixed rule (about 2 weeks of safety stock, 8 weeks of cover per order), blind to each position's demand variability, supplier lead-time variability and fill-rate target. {f["top_exposure"]["category_name"]} carries the most exposure ({_cu(f["top_exposure"]["working_capital_exposure"])} CU). |
| **5. Countermeasures (simulated)** | I2: fill-rate-based safety stock with the lead-time variance term and EOQ lots under MOQ and pack size. I5: suppliers {20}% faster (hypothetical). I3 and I4 were tested as alternatives. |
| **6. Expected effect** | I2 lowers total cost by {_cu(s2["saving"])} CU ({_cu(s2["lo"])} to {_cu(s2["hi"])}, 95%) and fill rate by {abs(s2["fill"]) * 100:.1f} pt. I5 adds {_cu(s5["saving"])} CU. Reducing stock only (I3) changes cost by {_cu(s3["saving"])} CU: it does not pay. |
| **7. Plan** | Pilot I2 on the A and B classes of one warehouse; review the weekly service and the order count; extend if the fill rate stays above target. |
| **8. Follow-up** | Track service level, turnover, exposure share, on-time rate and orders placed monthly in the Power BI report; re-estimate lead-time statistics quarterly. |

Limitations: simulated results from one synthetic world and one seed; the simulated current policy is more generous than the {f["year"]} history, so absolute savings are optimistic.
"""


def case_study(f: dict) -> str:
    k, s2, s3 = f["kpi"], f["scen"]["I2"], f["scen"]["I3"]
    return f"""# Case study: inventory optimization and working capital (draft)

{NOTICE}

## The question

Where can stock fall without hurting service? A synthetic network of 5,000 SKUs, four warehouses and 200 suppliers, two years of weekly data, and a legacy reorder-point policy.

## What was built

A generator with planted events (obsolescence, demand spikes, supplier degradation), a curated DuckDB layer, 27 KPIs with a DAX twin checked to 1e-6, a demand forecast (Syntetos-Boylan classes, SES and Croston-SBA, chronological holdout), a safety-stock model for fill-rate targets with the lead-time variance term, a day-by-day simulator with MOQ and pack lots, and five policy scenarios.

## What it found

- Service {_pct(k["service_level"])}, turnover {k["inventory_turnover"]:.2f}, exposure {_pct(k["exposure_share"])} of inventory value ({_cu(k["working_capital_exposure"])} CU).
- The optimized policy saves {_cu(s2["saving"])} CU of simulated annual cost ({_cu(s2["lo"])} to {_cu(s2["hi"])}) for {abs(s2["fill"]) * 100:.1f} points of fill rate.
- Reducing stock only changes the cost by {_cu(s3["saving"])} CU: less inventory, more lost margin.
- Holdout WAPE {_pct(f["wape_best"])} overall and {_pct(f["wape_inter"])} for intermittent demand.

Published report (Publish to web, synthetic data): {REPORT_URL}

## What it does not show

Everything is synthetic and one seed. The simulated current policy beats the history, there is no seasonality, and theoretical and simulated savings differ and are never added.
"""


def post(f: dict) -> str:
    k, s2 = f["kpi"], f["scen"]["I2"]
    return f"""# LinkedIn post draft (not published)

Synthetic data, portfolio project.

Where can stock fall without hurting service?

I built a synthetic distribution network (5,000 SKUs, 4 warehouses, 200 suppliers) and tested reorder policies in a day-by-day simulation.

- Service {_pct(k["service_level"])}, {k["inventory_turnover"]:.1f} turns, {_pct(k["exposure_share"])} of stock exposed to excess or slow movement.
- A fill-rate-based safety stock with lead-time variance cut the simulated annual cost by {_cu(s2["saving"])} CU.
- Only reducing stock did not pay: less inventory, more lost sales.

Simulations, not forecasts, and all data is synthetic.

Report: {REPORT_URL}

#InventoryOptimization #SupplyChain #PowerBI #Python
"""


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="demo")
    f = figures(ap.parse_args().env)
    out = PROJECT / "reports" / "executive"
    pub = PROJECT / "assets" / "publication"
    out.mkdir(parents=True, exist_ok=True)
    pub.mkdir(parents=True, exist_ok=True)
    (out / "executive_summary.md").write_text(summary(f), encoding="utf-8")
    (out / "a3_improvement_report.md").write_text(a3(f), encoding="utf-8")
    (pub / "case_study.md").write_text(case_study(f), encoding="utf-8")
    (pub / "linkedin_post_draft.md").write_text(post(f), encoding="utf-8")
    print("wrote executive_summary, a3_improvement_report, case_study, linkedin_post_draft")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
