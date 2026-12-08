"""Investigation triage scenarios (hypothetical; data_origin = scenario).

Which alerts should a team of analysts investigate first? Over the test months, alerted invoices
join a weekly queue on their alert date (posting, or payment for invoices whose only hits are
payment rules). Each week the team closes a Poisson number of investigations, taken from the top of
the queue by the policy's priority; alerts older than `max_age_weeks` leave the queue unworked. An
investigation of a scheme invoice finds it with probability `find_prob`.

Policies (config.yaml `scenarios`): rules by score then amount; Isolation Forest by anomaly score;
both alert sets by expected exposure (validation precision x amount); and the latter with more
capacity. Every random draw (weekly capacities as uniforms, one finding draw per invoice) is made
per replication before any policy runs, so all scenarios share them (common random numbers).
Results are simulations of a synthetic world: they rank policies, they do not forecast a real team.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from sdl.scenario_engine import DataOrigin, tag_origin
from sdl.synthetic_core import SeedFactory

KPIS = (
    "investigated",
    "true_hits",
    "false_positives",
    "hit_rate",
    "exposure_found",
    "exposure_found_share",
    "scheme_invoices_found_share",
    "expired",
    "backlog_end",
)
KPI_LABELS = {
    "investigated": "Investigations",
    "true_hits": "Scheme invoices found",
    "false_positives": "Investigations of clean invoices",
    "hit_rate": "Hit rate of investigations",
    "exposure_found": "Exposure found (CU)",
    "exposure_found_share": "Share of test exposure found",
    "scheme_invoices_found_share": "Share of test scheme invoices found",
    "expired": "Alerts expired unworked",
    "backlog_end": "Queue at the end",
}


def build_queues(ev: pd.DataFrame, rule_arrival: pd.Series, priority_combined: pd.Series) -> dict:
    """Queue items of each policy over the test split: week, priority, label, exposure.

    A rule alert joins the queue on its alert date (posting, or payment when only payment rules
    hit); a model alert on the posting date; a combined alert on the earlier of the two.
    """
    d = ev[ev["split"] == "test"].copy()
    posted = pd.to_datetime(d["posted_date"])
    start = posted.min().normalize()
    rule_at = pd.to_datetime(d["invoice_id"].map(rule_arrival))
    comb_at = rule_at.where(~d["iforest_flag"] | (rule_at < posted), posted)
    d["prio_combined"] = d["invoice_id"].map(priority_combined).fillna(0.0)

    def weeks(t: pd.Series) -> pd.Series:
        return ((t - start).dt.days // 7).astype(int)

    q = {}
    r = d[d["rules_flag"]].assign(week=weeks(rule_at[d["rules_flag"]]))
    q["rules"] = (r, r["rule_score"].to_numpy(float) * 1e9 + r["amount"].to_numpy(float))
    m = d[d["iforest_flag"]].assign(week=weeks(posted[d["iforest_flag"]]))
    q["model"] = (m, m["iforest_score"].to_numpy(float))
    c = d[d["combined_flag"]].assign(week=weeks(comb_at[d["combined_flag"]]))
    q["combined"] = (c, c["prio_combined"].to_numpy(float))
    n_weeks = int(max(x[0]["week"].max() for x in q.values())) + 1
    return {
        "queues": q,
        "n_weeks": n_weeks,
        "positives": int(d["is_labelled"].sum()),
        "exposure": float(d["exposure"].sum()),
        "all_ids": d["invoice_id"].to_numpy(),
    }


def run_policy(
    items: pd.DataFrame,
    prio: np.ndarray,
    n_weeks: int,
    capacity: np.ndarray,
    u_find: pd.Series,
    p: dict,
    totals: dict,
) -> dict:
    week = items["week"].to_numpy()
    y = items["is_labelled"].to_numpy()
    exposure = items["exposure"].to_numpy(float)
    found_draw = items["invoice_id"].map(u_find).to_numpy() < p["find_prob"]
    status = np.zeros(len(items), dtype=np.int8)  # 0 queued, 1 investigated, 2 expired
    for w in range(n_weeks):
        waiting = (status == 0) & (week <= w)
        old = waiting & (w - week > p["max_age_weeks"])
        status[old] = 2
        idx = np.flatnonzero(waiting & ~old)
        c = int(capacity[w])
        if len(idx) > c:
            idx = idx[np.argsort(-prio[idx], kind="stable")[:c]]
        status[idx] = 1
    done = status == 1
    hits = done & y & found_draw
    out = {
        "investigated": int(done.sum()),
        "true_hits": int(hits.sum()),
        "false_positives": int((done & ~y).sum()),
        "exposure_found": float(exposure[hits].sum()),
        "expired": int((status == 2).sum()),
        "backlog_end": int((status == 0).sum()),
    }
    out["hit_rate"] = (
        out["true_hits"] / out["investigated"] if out["investigated"] else float("nan")
    )
    out["exposure_found_share"] = (
        out["exposure_found"] / totals["exposure"] if totals["exposure"] else float("nan")
    )
    out["scheme_invoices_found_share"] = (
        out["true_hits"] / totals["positives"] if totals["positives"] else float("nan")
    )
    return out


def run_scenarios(cfg, queues: dict) -> pd.DataFrame:
    tr, scen = cfg.raw["triage"], cfg.raw["scenarios"]
    seeds = SeedFactory(cfg.seed)
    rows = []
    for r in range(tr["replications"]):
        rng = seeds.rng(f"triage:{r * tr['seed_step']}")
        u_cap = rng.random(queues["n_weeks"])
        ids = queues["all_ids"]
        u_find = pd.Series(rng.random(len(ids)), index=ids)
        for key, s in scen.items():
            lam = tr["capacity_per_week"] * s.get("capacity_factor", 1.0)
            capacity = stats.poisson.ppf(u_cap, lam).astype(int)
            items, prio = queues["queues"][s["policy"]]
            res = run_policy(items, prio, queues["n_weeks"], capacity, u_find, tr, queues)
            rows.append({"scenario_key": key, "replication": r, **res})
    runs = pd.DataFrame(rows)
    return _tag(runs)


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
    base = cfg.raw["triage"]["baseline"]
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
                }
            )
    return _tag(pd.DataFrame(rows))


def report_markdown(env: str, cfg, summary: pd.DataFrame, deltas: pd.DataFrame) -> str:
    tr = cfg.raw["triage"]
    lines = [
        f"# SDL Integrity: investigation triage scenarios ({env})",
        "",
        "_Synthetic data. Simulated investigation queues over the test months "
        "(2025-07 to 2025-12); "
        "results compare policies in a synthetic world and are not forecasts._",
        "",
        f"{tr['replications']} paired replications (common random numbers); capacity "
        f"{tr['capacity_per_week']} investigations a week (Poisson), "
        f"find probability {tr['find_prob']}, "
        f"alerts expire after {tr['max_age_weeks']} weeks.",
        "",
        "## Mean per scenario (95% interval of the mean; 5th to 95th percentile of replications)",
        "",
        "| Scenario | " + " | ".join(KPI_LABELS[k] for k in KPIS) + " |",
        "|---|" + "---|" * len(KPIS),
    ]
    for key, d in summary.groupby("scenario_key", sort=False):
        d = d.set_index("kpi")
        cells = []
        for k in KPIS:
            fmt = "{:.1%}" if k.endswith(("share", "rate")) else "{:,.0f}"
            cells.append(fmt.format(d.loc[k, "mean"]))
        lines.append(f"| {key} {d['scenario_name'].iloc[0]} | " + " | ".join(cells) + " |")
    lines += [
        "",
        f"## Difference to {tr['baseline']} (paired, 95% interval)",
        "",
        "| Scenario | KPI | Difference | 95% interval |",
        "|---|---|---|---|",
    ]
    for _, r in deltas.iterrows():
        fmt = "{:+.1%}" if r["kpi"].endswith(("share", "rate")) else "{:+,.0f}"
        lines.append(
            f"| {r['scenario_key']} | {r['kpi_label']} | {fmt.format(r['delta_mean'])} | "
            f"{fmt.format(r['ci_low'])} to {fmt.format(r['ci_high'])} |"
        )
    return "\n".join(lines) + "\n"


def _tag(df: pd.DataFrame) -> pd.DataFrame:
    """tag_origin without losing the per-row scenario key."""
    out = tag_origin(df, DataOrigin.SCENARIO)
    out["scenario_key"] = df["scenario_key"].to_numpy()
    return out
