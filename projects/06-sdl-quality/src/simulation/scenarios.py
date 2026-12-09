# ruff: noqa: E501
"""SDL Quality COPQ scenarios for 2026 (docs/kpi_definitions.md section 10).

Every input is an estimate from the observed tables in the capability window (2025-H2), never the
generator's ground truth:

- per stream: window mean, sigma within and sigma overall on the charted scale (`capability`),
  Phase I centre line and sigma (`control_limit`), spec limits (`specification`, ln for one-sided
  characteristics), units produced per (product, machine) and unit cost (`batch_quality`);
- per defect mode: observed cost per affected unit as a share of unit cost (`defect_fact`);
- per (machine, attribute mode): defect events per batch and the observed costs of those events.

The window is annualised (x 365 / window days). Each replication draws dimensional defective units
per stream (binomial on the out-of-spec fraction) and attribute events per machine and mode
(Poisson, event costs resampled from the window). Scenarios change only the inputs they name and
share the random numbers of a replication (common random numbers), so differences are paired.
Results are simulations of the synthetic plant (`data_origin = scenario`), not forecasts.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from sdl.scenario_engine import DataOrigin, tag_origin
from sdl.synthetic_core import SeedFactory

ATTR_MODES = ("burr", "surface_damage", "crack", "contamination")
KPIS = ("copq", "dimensional_cost", "attribute_cost", "defective_units", "defect_ppm", "copq_rate")
KPI_LABELS = {
    "copq": "COPQ (CU)",
    "dimensional_cost": "Dimensional COPQ (CU)",
    "attribute_cost": "Attribute COPQ (CU)",
    "defective_units": "Dimensional defective units",
    "defect_ppm": "Dimensional defective PPM",
    "copq_rate": "COPQ rate",
}


def _window(cfg):
    w = cfg.raw["capability"]
    start, end = pd.Timestamp(w["window_start"]), pd.Timestamp(w["window_end"])
    return start, end, 365.0 / ((end - start).days + 1)


def _window_key(df, cfg, col="period_key"):
    start, end, _ = _window(cfg)
    k0, k1 = start.year * 100 + start.month, end.year * 100 + end.month
    return df[(df[col] >= k0) & (df[col] <= k1)]


def estimate_inputs(tables, curated, cfg) -> dict:
    """Stream, mode and machine parameters estimated from the window (no ground truth)."""
    sc = cfg.raw["scenario"]
    _, _, annual = _window(cfg)
    cap = curated["capability"]
    ss = curated["spc_stream"][["stream_id", "subgroup_size", "center_factor"]]
    cl = curated["control_limit"].pivot(index="stream_id", columns="chart", values="center_line")
    spec = tables["specification"][["product_id", "characteristic_id", "target", "lsl", "usl"]]
    s = cap.merge(ss, on="stream_id").merge(spec, on=["product_id", "characteristic_id"])
    s["phase1_mean"] = s["stream_id"].map(cl["location"])
    s["phase1_sigma"] = s["stream_id"].map(cl["dispersion"]) / s["center_factor"]
    ln = s["scale"] == "ln"
    s["lsl_c"] = np.where(ln, np.nan, s["lsl"])
    s["usl_c"] = np.where(ln, np.log(s["usl"]), s["usl"])
    s["target_c"] = np.where(ln, np.nan, s["target"])

    bq = _window_key(curated["batch_quality"], cfg)
    vol = bq.groupby(["product_id", "machine_id"]).agg(
        units=("units_produced", "sum"),
        cost=("production_cost", "sum"),
        batches=("batch_id", "size"),
    )
    vol["unit_cost"] = vol["cost"] / vol["units"]
    s = s.merge(vol[["units", "unit_cost"]], left_on=["product_id", "machine_id"], right_index=True)
    s["units_year"] = np.round(s["units"] * annual).astype(np.int64)

    df = _window_key(curated["defect_fact"], cfg)
    uc = bq.set_index("batch_id")["production_cost"] / bq.set_index("batch_id")["units_produced"]
    df = df.assign(
        cost=df["scrap_cost"] + df["rework_cost"] + df["external_cost"],
        value=df["units_affected"] * df["batch_id"].map(uc),
    )
    by_mode = df.groupby("defect_type")[["cost", "value"]].sum()
    cost_ratio = (by_mode["cost"] / by_mode["value"]).to_dict()

    mach = bq.groupby("machine_id").agg(batches=("batch_id", "size"))
    att = df[df["defect_type"].isin(ATTR_MODES)]
    events = att.groupby(["machine_id", "defect_type"]).size().unstack(fill_value=0)
    events = events.reindex(index=mach.index, columns=list(ATTR_MODES), fill_value=0)
    rate = events.div(mach["batches"], axis=0)
    costs = {
        (m, mode): g["cost"].to_numpy(float)
        for (m, mode), g in att.groupby(["machine_id", "defect_type"])
    }
    fallback = {
        mode: att.loc[att["defect_type"] == mode, "cost"].to_numpy(float) for mode in ATTR_MODES
    }
    attr_cost = att.groupby("machine_id")["cost"].sum().reindex(mach.index, fill_value=0.0)
    top = attr_cost.sort_values(ascending=False).index[: sc["top_machines"]].tolist()
    return {
        "streams": s.reset_index(drop=True),
        "cost_ratio": cost_ratio,
        "batches_year": (mach["batches"] * annual).round().astype(np.int64),
        "rate": rate,
        "event_costs": costs,
        "fallback_costs": fallback,
        "top_machines": top,
        "units_year": int(np.round(bq["units_produced"].sum() * annual)),
        "production_cost_year": float(bq["production_cost"].sum() * annual),
        "annual_factor": annual,
    }


def scenario_parameters(inp: dict, cfg, key: str) -> tuple[pd.DataFrame, pd.DataFrame, int]:
    """(stream mean and sigma, attribute rates, number of changed items) for one scenario."""
    sc = cfg.raw["scenario"]
    s = inp["streams"]
    mu, so = s["mean"].to_numpy(float).copy(), s["sigma_overall"].to_numpy(float).copy()
    sw = s["sigma_within"].to_numpy(float)
    rate = inp["rate"].copy()
    stable = s["stable"].to_numpy(bool)
    changed = np.zeros(len(s), bool)
    if key == "Q2":
        changed = ~stable & s["phase1_sigma"].notna().to_numpy()
        mu[changed] = s.loc[changed, "phase1_mean"]
        so[changed] = s.loc[changed, "phase1_sigma"]
    elif key == "Q3":
        off = np.abs(mu - s["target_c"].to_numpy(float)) / sw
        changed = stable & (off > sc["center_threshold_sigma"])
        mu[changed] = s.loc[changed, "target_c"]
    elif key == "Q4":
        changed = stable & (
            s["cpk_unchecked"].to_numpy(float) < cfg.raw["capability"]["capable_cpk"]
        )
        between = np.maximum(so**2 - sw**2, 0.0)
        so[changed] = np.sqrt(between + ((1 - sc["variation_reduction"]) * sw) ** 2)[changed]
    elif key == "Q5":
        median = inp["rate"].median()
        for m in inp["top_machines"]:
            rate.loc[m] = np.minimum(rate.loc[m], median)
        return pd.DataFrame({"mean": mu, "sigma": so}), rate, len(inp["top_machines"])
    return pd.DataFrame({"mean": mu, "sigma": so}), rate, int(changed.sum())


def out_of_spec(mean, sigma, lsl, usl) -> np.ndarray:
    lo = np.where(np.isnan(lsl), 0.0, stats.norm.cdf((lsl - mean) / sigma))
    return np.clip(lo + stats.norm.sf((usl - mean) / sigma), 0.0, 1.0)


def run_scenarios(tables, curated, cfg) -> tuple[pd.DataFrame, dict]:
    sc = cfg.raw["scenario"]
    inp = estimate_inputs(tables, curated, cfg)
    s = inp["streams"]
    lsl, usl = s["lsl_c"].to_numpy(float), s["usl_c"].to_numpy(float)
    units = s["units_year"].to_numpy(np.int64)
    dim_unit_cost = s["unit_cost"].to_numpy(float) * inp["cost_ratio"].get("dimensional", 0.0)
    params = {key: scenario_parameters(inp, cfg, key) for key in cfg.raw["scenarios"]}
    probs = {
        key: out_of_spec(p[0]["mean"].to_numpy(), p[0]["sigma"].to_numpy(), lsl, usl)
        for key, p in params.items()
    }
    batches = inp["batches_year"]
    cells = [(m, mode) for m in batches.index for mode in ATTR_MODES]
    lam = {
        key: np.array([p[1].at[m, mode] * batches[m] for m, mode in cells])
        for key, p in params.items()
    }
    lam_max = np.max(np.vstack(list(lam.values())), axis=0)
    cap = np.where(lam_max > 0, stats.poisson.ppf(1 - 1e-9, lam_max), 0).astype(int) + 1
    pools = [inp["event_costs"].get(c, inp["fallback_costs"][c[1]]) for c in cells]
    seeds = SeedFactory(cfg.seed)
    rows = []
    for r in range(sc["replications"]):
        rng = seeds.rng(f"scenario:{r * sc['seed_step']}")
        u_dim = rng.random(len(s))
        u_att = rng.random(len(cells))
        # cumulative cost of the first k resampled events of each cell, shared by all scenarios
        cum = [
            np.concatenate([[0.0], np.cumsum(pool[rng.integers(0, len(pool), n)])])
            if len(pool)
            else np.zeros(n + 1)
            for pool, n in zip(pools, cap, strict=True)
        ]
        for key, (_, _, n_changed) in params.items():
            # inverse-CDF draws from shared uniforms keep the replications paired
            defective = stats.binom.ppf(u_dim, units, probs[key]).astype(np.int64)
            dim_cost = float((defective * dim_unit_cost).sum())
            k = stats.poisson.ppf(u_att, lam[key]).astype(int)
            k = np.minimum(np.where(lam[key] > 0, k, 0), cap)
            att_cost = float(sum(c[n] for c, n in zip(cum, k, strict=True)))
            att_units = int(k.sum())
            copq = dim_cost + att_cost
            rows.append(
                {
                    "scenario_key": key,
                    "replication": r,
                    "items_changed": n_changed,
                    "dimensional_cost": round(dim_cost, 2),
                    "attribute_cost": round(att_cost, 2),
                    "copq": round(copq, 2),
                    "defective_units": int(defective.sum()),
                    "attribute_events": att_units,
                    "defect_ppm": defective.sum() / inp["units_year"] * 1e6,
                    "copq_rate": copq / inp["production_cost_year"],
                }
            )
    return _tag(pd.DataFrame(rows)), inp


def summarize(runs: pd.DataFrame, cfg) -> pd.DataFrame:
    rows = []
    for key, d in runs.groupby("scenario_key", sort=False):
        s = cfg.raw["scenarios"][key]
        for kpi in KPIS:
            x = d[kpi].to_numpy(float)
            n = len(x)
            half = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
            rows.append(
                {
                    "scenario_key": key,
                    "scenario_name": s["name"],
                    "items_changed": int(d["items_changed"].iloc[0]),
                    "kpi": kpi,
                    "kpi_label": KPI_LABELS[kpi],
                    "mean": x.mean(),
                    "ci_low": x.mean() - half,
                    "ci_high": x.mean() + half,
                    "p05": np.quantile(x, 0.05),
                    "p95": np.quantile(x, 0.95),
                }
            )
    return _tag(pd.DataFrame(rows))


def paired_deltas(runs: pd.DataFrame, cfg) -> pd.DataFrame:
    base = cfg.raw["scenario"]["baseline"]
    b = runs[runs["scenario_key"] == base].set_index("replication")
    rows = []
    for key, d in runs.groupby("scenario_key", sort=False):
        if key == base:
            continue
        d = d.set_index("replication")
        for kpi in KPIS:
            x = (d[kpi] - b[kpi]).to_numpy(float)
            n = len(x)
            half = stats.t.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)
            rows.append(
                {
                    "scenario_key": key,
                    "scenario_name": cfg.raw["scenarios"][key]["name"],
                    "kpi": kpi,
                    "kpi_label": KPI_LABELS[kpi],
                    "baseline_mean": float(b[kpi].mean()),
                    "delta_mean": x.mean(),
                    "ci_low": x.mean() - half,
                    "ci_high": x.mean() + half,
                    "share_better": float((x < 0).mean()),
                }
            )
    return _tag(pd.DataFrame(rows))


def report_markdown(env: str, cfg, summary: pd.DataFrame, deltas: pd.DataFrame, inp: dict) -> str:
    sc = cfg.raw["scenario"]
    lines = [
        f"# SDL Quality: COPQ scenarios for 2026 ({env})",
        "",
        "_Synthetic data. 2026 is simulated from parameters estimated on 2025-H2 (window means, "
        "sigmas, Phase I limits, attribute event rates and costs), not from the generator's truth. "
        "Results compare levers in a synthetic plant and are not forecasts._",
        "",
        f"{sc['replications']} paired replications (common random numbers). Window annualised "
        f"x{inp['annual_factor']:.3f}; {inp['units_year']:,d} units a year. Top attribute "
        f"machines (Q5): {', '.join(str(m) for m in inp['top_machines'])}.",
        "",
        "## Mean per scenario",
        "",
        "| Scenario | Items changed | "
        + " | ".join(KPI_LABELS[k] for k in KPIS)
        + " | COPQ 5th to 95th pct |",
        "|---|---|" + "---|" * (len(KPIS) + 1),
    ]
    for key, d in summary.groupby("scenario_key", sort=False):
        d = d.set_index("kpi")
        cells = []
        for k in KPIS:
            fmt = "{:.2%}" if k == "copq_rate" else "{:,.0f}"
            cells.append(fmt.format(d.loc[k, "mean"]))
        lines.append(
            f"| {key} {d['scenario_name'].iloc[0]} | {int(d['items_changed'].iloc[0])} | "
            + " | ".join(cells)
            + f" | {d.loc['copq', 'p05']:,.0f} to {d.loc['copq', 'p95']:,.0f} |"
        )
    lines += [
        "",
        f"## Difference to {sc['baseline']} (paired, 95% interval of the mean)",
        "",
        "| Scenario | KPI | Difference | 95% interval | Replications better |",
        "|---|---|---|---|---|",
    ]
    for _, r in deltas[deltas["kpi"].isin(["copq", "defective_units"])].iterrows():
        fmt = "{:+,.0f}"
        lines.append(
            f"| {r['scenario_key']} {r['scenario_name']} | {r['kpi_label']} | "
            f"{fmt.format(r['delta_mean'])} | {fmt.format(r['ci_low'])} to "
            f"{fmt.format(r['ci_high'])} | {r['share_better']:.0%} |"
        )
    return "\n".join(lines) + "\n"


def _tag(df: pd.DataFrame) -> pd.DataFrame:
    """tag_origin without losing the per-row scenario key."""
    out = tag_origin(df, DataOrigin.SCENARIO)
    out["scenario_key"] = df["scenario_key"].to_numpy()
    return out
