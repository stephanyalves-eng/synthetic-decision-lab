"""Loss analysis and bottleneck identification for SDL Flow.

Two rules are compared against the hidden structural bottleneck in data/ground_truth:

* naive baseline: the station with the highest utilization (busy share of planned production time);
* flow rule: the station whose neighbours show the blocking-starvation signature, scored as
  blocked share of the station upstream + starved share of the station downstream
  - the station's own starved and blocked shares.

Utilization alone is not accepted as evidence (docs/kpi_definitions.md section 5). The ground
truth is used only here, to score the rules; it never enters a score. Results are analytical
estimates on synthetic data, not findings about a real plant.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

LOSS_ORDER = ["starved", "blocked", "equipment_failure", "minor_stop", "setup", "speed", "scrap"]


def loss_waterfall(mp: pd.DataFrame) -> pd.DataFrame:
    """Planned production time split into good output at ideal speed and each loss (minutes).

    The parts add up to planned production time exactly: ideal time of good units + scrap loss
    + speed loss + setup + minor stops + failures + blocked + starved.
    """
    s = mp.sum(numeric_only=True)
    rows = {
        "good_output": s["ideal_good_min"],
        "scrap": s["ideal_min"] - s["ideal_good_min"],
        "speed": s["operating_min"] - s["ideal_min"],
        "setup": s["setup_min"],
        "minor_stop": s["min_minor_stop"],
        "equipment_failure": s["min_failure"],
        "blocked": s["min_blocked"],
        "starved": s["min_starved"],
    }
    out = pd.DataFrame({"minutes": pd.Series(rows)})
    out["share_of_ppt"] = out["minutes"] / s["ppt_min"]
    return out


def loss_pareto(mp: pd.DataFrame) -> pd.DataFrame:
    """Losses only, largest first, with cumulative share of total loss."""
    w = loss_waterfall(mp).drop(index="good_output").sort_values("minutes", ascending=False)
    w["cumulative_share"] = w["minutes"].cumsum() / w["minutes"].sum()
    return w


def station_table(
    curated: dict[str, pd.DataFrame], tables: dict[str, pd.DataFrame], month: str | None = None
) -> pd.DataFrame:
    """Per line x station: utilization, flow shares and queue wait."""
    mp = curated["machine_period"]
    if month is not None:
        mp = mp[mp["year_month"] == month]
    g = mp.groupby(["line_id", "station_type"], sort=False)[
        ["ppt_min", "work_min", "min_starved", "min_blocked", "operating_min"]
    ].sum()
    out = pd.DataFrame(
        {
            "utilization": g["work_min"] / g["ppt_min"],
            "starved_share": g["min_starved"] / g["ppt_min"],
            "blocked_share": g["min_blocked"] / g["ppt_min"],
        }
    ).reset_index()
    pos = tables["dim_work_center"].drop_duplicates(["line_id", "station_type"])[
        ["line_id", "station_type", "flow_position"]
    ]
    out = out.merge(pos, on=["line_id", "station_type"]).sort_values(["line_id", "flow_position"])
    ev = tables["production_event"].merge(
        tables["dim_machine"].merge(tables["dim_work_center"], on="work_center_id")[
            ["machine_id", "line_id", "station_type"]
        ],
        on="machine_id",
    )
    if month is not None:
        ev = ev[ev["start_ts"].dt.to_period("M").astype(str) == month]
    ev = ev.assign(wait_h=(ev["start_ts"] - ev["ready_ts"]).dt.total_seconds() / 3600.0)
    q = ev.groupby(["line_id", "station_type"])["wait_h"].mean().rename("queue_wait_hours")
    out = out.merge(q.reset_index(), on=["line_id", "station_type"], how="left")
    return out.reset_index(drop=True)


def flow_scores(st: pd.DataFrame) -> pd.DataFrame:
    """Add the blocking-starvation score per station, line by line in flow order."""
    parts = []
    for _, g in st.sort_values(["line_id", "flow_position"]).groupby("line_id", sort=False):
        g = g.copy()
        up_blocked = g["blocked_share"].shift(1).fillna(0.0)
        down_starved = g["starved_share"].shift(-1).fillna(0.0)
        g["flow_score"] = up_blocked + down_starved - g["starved_share"] - g["blocked_share"]
        parts.append(g)
    return pd.concat(parts, ignore_index=True)


def station_flow_reference(
    curated: dict[str, pd.DataFrame], tables: dict[str, pd.DataFrame]
) -> pd.DataFrame:
    """Utilization, flow shares, flow score and queue wait per line x station, for the whole
    window ('ALL') and for each month. The reference that the Power BI measures must reproduce."""
    months = [None, *sorted(curated["machine_period"]["year_month"].unique())]
    frames = []
    for month in months:
        st = flow_scores(station_table(curated, tables, month))
        st.insert(0, "year_month", "ALL" if month is None else month)
        frames.append(st)
    return pd.concat(frames, ignore_index=True)


def truth_by_line(tables: dict[str, pd.DataFrame], gt_machine: pd.DataFrame) -> dict[int, str]:
    flagged = gt_machine[gt_machine["is_structural_bottleneck"]]["machine_id"]
    m = tables["dim_machine"].merge(tables["dim_work_center"], on="work_center_id")
    m = m[m["machine_id"].isin(flagged)]
    return {int(r.line_id): r.station_type for r in m.drop_duplicates("line_id").itertuples()}


def identify(
    curated: dict[str, pd.DataFrame], tables: dict[str, pd.DataFrame], month: str | None = None
) -> pd.DataFrame:
    """Per line: station picked by the naive rule and by the flow rule (no ground truth used)."""
    st = flow_scores(station_table(curated, tables, month))
    rows = []
    for line, g in st.groupby("line_id"):
        rows.append(
            {
                "line_id": int(line),
                "naive_station": g.loc[g["utilization"].idxmax(), "station_type"],
                "flow_station": g.loc[g["flow_score"].idxmax(), "station_type"],
            }
        )
    return pd.DataFrame(rows)


def evaluate(
    curated: dict[str, pd.DataFrame], tables: dict[str, pd.DataFrame], gt_machine: pd.DataFrame
) -> dict:
    """Hit rate of both rules against the structural bottleneck, by line-month and for the year."""
    truth = truth_by_line(tables, gt_machine)
    months = sorted(curated["machine_period"]["year_month"].unique())
    rows = []
    for month in months:
        ident = identify(curated, tables, month)
        ident["month"] = month
        rows.append(ident)
    monthly = pd.concat(rows, ignore_index=True)
    monthly["truth"] = monthly["line_id"].map(truth)
    monthly["naive_hit"] = monthly["naive_station"] == monthly["truth"]
    monthly["flow_hit"] = monthly["flow_station"] == monthly["truth"]
    annual = identify(curated, tables, None)
    annual["truth"] = annual["line_id"].map(truth)
    annual["naive_hit"] = annual["naive_station"] == annual["truth"]
    annual["flow_hit"] = annual["flow_station"] == annual["truth"]
    return {
        "monthly": monthly,
        "annual": annual,
        "monthly_hit_rate": {
            "naive_utilization": float(monthly["naive_hit"].mean()),
            "flow_signature": float(monthly["flow_hit"].mean()),
        },
        "annual_hit_rate": {
            "naive_utilization": float(annual["naive_hit"].mean()),
            "flow_signature": float(annual["flow_hit"].mean()),
        },
        "n_line_months": int(len(monthly)),
        "chance_rate": float(np.mean([1.0 / 5] * len(truth))),
    }


def evaluation_markdown(ev: dict, env: str) -> str:
    n = ev["n_line_months"]
    lines = [
        f"# SDL Flow bottleneck evaluation ({env})",
        "",
        "Synthetic data. The reference is the hidden structural bottleneck (highest nominal station "
        "load per line); it is used only to score the rules, never as an input.",
        "",
        f"Chance level for picking one of five stations: {ev['chance_rate']:.0%}.",
        "",
        f"| Rule | Whole-window hit rate (3 lines) | Monthly hit rate ({n} line-months) |",
        "|---|---|---|",
    ]
    for key, label in (
        ("naive_utilization", "Highest utilization (baseline)"),
        ("flow_signature", "Blocking-starvation signature"),
    ):
        lines.append(
            f"| {label} | {ev['annual_hit_rate'][key]:.0%} | {ev['monthly_hit_rate'][key]:.0%} |"
        )
    lines += [
        "",
        "Whole-window picks:",
        "",
        "| Line | Reference | Utilization rule | Flow rule |",
        "|---|---|---|---|",
    ]
    for r in ev["annual"].itertuples():
        lines.append(f"| {r.line_id} | {r.truth} | {r.naive_station} | {r.flow_station} |")
    a, m = ev["annual_hit_rate"], ev["monthly_hit_rate"]
    if a["flow_signature"] > a["naive_utilization"] or m["flow_signature"] > m["naive_utilization"]:
        reading = "The flow rule beats the utilization baseline on at least one measure."
    elif (
        a["flow_signature"] == a["naive_utilization"]
        and m["flow_signature"] == m["naive_utilization"]
    ):
        reading = "The two rules agree on every measure, so accuracy cannot tell them apart."
    else:
        reading = (
            "The utilization baseline is at least as accurate as the flow rule here: the busiest "
            "station is also the structural bottleneck, so the baseline is not beaten."
        )
    lines += [
        "",
        f"Reading: {reading} Flow evidence still shows which stations are held back (blocked) or "
        "waiting (starved) because of the bottleneck, which utilization cannot. Small datasets "
        "(dev mode) give noisy results. See docs/model_card.md for limits.",
    ]
    return "\n".join(lines) + "\n"
