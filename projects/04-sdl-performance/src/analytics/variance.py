"""EBITDA variance against budget, attributed to its drivers (analytical estimate, M4).

For a business unit and a period, EBITDA actual - budget = contribution margin change + fixed cost
variance, and the contribution margin change is split by price-volume-mix (pvm_component,
actual_vs_budget): volume, mix, price, variable cost and new/lost products. Positive is always
favorable. The components sum to the EBITDA variance without residual.

`evaluate_events` checks the attribution against the injected events of data/ground_truth (read
only there): an input-cost shock should show as an adverse variable-cost effect in the unit's
event months, a price war as an adverse price effect, a volume loss as an adverse volume effect
and a one-off expense as an adverse fixed-cost variance, more often and more strongly than in the
unit's other months. `evaluate_bias` relates the volume effect to the hidden planning bias.
Synthetic data only; a variance driver is an accounting decomposition, not a proven cause.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

COMPONENTS = ("volume", "mix", "price", "variable_cost", "new_lost", "fixed_cost")
EVENT_COMPONENT = {
    "input_cost_shock": "variable_cost",
    "price_war": "price",
    "volume_loss": "volume",
    "one_off_expense": "fixed_cost",
}


def attribution(pnl: pd.DataFrame, pvm: pd.DataFrame) -> pd.DataFrame:
    """EBITDA variance vs budget by unit (blank = company) for every month and year."""
    cm = pvm[(pvm["comparison"] == "actual_vs_budget") & (pvm["measure"] == "contribution_margin")]
    cm = cm.rename(columns={"cost": "variable_cost", "change": "cm_variance"})
    above = pnl[pnl["is_above_ebitda"]]
    rows = []
    for kind, col in (("month", "period_key"), ("year", "fiscal_year")):
        for unit in [None, *sorted(above["business_unit_id"].unique())]:
            d = above if unit is None else above[above["business_unit_id"] == unit]
            g = d.groupby(col)
            fixed = d[d["behavior"] == "fixed"].groupby(col)[["actual", "budget"]].sum()
            frame = pd.DataFrame(
                {
                    "period_type": kind,
                    "business_unit_id": unit,
                    "ebitda_actual": g["actual"].sum(),
                    "ebitda_budget": g["budget"].sum(),
                    "fixed_cost": (fixed["actual"] - fixed["budget"]).reindex(
                        g.size().index, fill_value=0.0
                    ),
                }
            )
            frame.index.name = "period"
            rows.append(frame.reset_index())
    out = pd.concat(rows, ignore_index=True)
    out["business_unit_id"] = pd.array(out["business_unit_id"], dtype="Int64")
    key = ["period_type", "period", "business_unit_id"]
    comps = cm[[*key, "cm_variance", "volume", "mix", "price", "variable_cost", "new_lost"]]
    out = out.merge(comps, on=key, how="left")
    for c in ("cm_variance", "volume", "mix", "price", "variable_cost", "new_lost"):
        out[c] = out[c].fillna(0.0)  # Corporate has no sales: its variance is all fixed cost
    out["ebitda_variance"] = out["ebitda_actual"] - out["ebitda_budget"]
    out["residual"] = out["ebitda_variance"] - out[list(COMPONENTS)].sum(axis=1)
    comp = out[list(COMPONENTS)]
    out["main_adverse_driver"] = np.where(comp.min(axis=1) < 0, comp.idxmin(axis=1), "none")
    return out


def _event_months(ev: pd.Series) -> list[int]:
    p, out = int(ev["start_period"]), []
    while p <= int(ev["end_period"]):
        out.append(p)
        p = p + 1 if p % 100 < 12 else (p // 100 + 1) * 100 + 1
    return out


def evaluate_events(att: pd.DataFrame, events: pd.DataFrame, pnl: pd.DataFrame) -> pd.DataFrame:
    """Per injected event: the matching component in the unit's event months vs its other months,
    in % of the unit's monthly budget net revenue (or budget EBITDA cost base for Corporate)."""
    monthly = att[(att["period_type"] == "month") & att["business_unit_id"].notna()].copy()
    rev = pnl[pnl["pnl_line"].isin(["gross_revenue", "deductions"])]
    base = rev.groupby(["business_unit_id", "period_key"])["budget"].sum()
    cost = pnl[pnl["is_above_ebitda"] & (pnl["behavior"] == "fixed")]
    cost_base = -cost.groupby(["business_unit_id", "period_key"])["budget"].sum()
    rows = []
    for _, ev in events.iterrows():
        comp = EVENT_COMPONENT.get(ev["kind"])
        if comp is None:
            continue
        unit = int(ev["business_unit_id"])
        m = monthly[monthly["business_unit_id"] == unit].set_index("period")
        b = base.get(unit, pd.Series(dtype=float)).reindex(m.index)
        if comp == "fixed_cost" or b.isna().all() or (b == 0).all():
            b = cost_base.get(unit, pd.Series(dtype=float)).reindex(m.index)
        share = m[comp] / b
        in_ev = m.index.isin(_event_months(ev))
        others = share[~in_ev]
        rows.append(
            {
                "event_id": int(ev["event_id"]),
                "kind": ev["kind"],
                "business_unit_id": unit,
                "months": int(in_ev.sum()),
                "component": comp,
                "adverse_share_event": float((share[in_ev] < 0).mean()),
                "adverse_share_other": float((others < 0).mean()),
                "mean_pct_event": float(share[in_ev].mean()),
                "mean_pct_other": float(others.mean()),
                "main_driver_share_event": float(
                    (m.loc[in_ev, "main_adverse_driver"] == comp).mean()
                ),
                "main_driver_share_other": float(
                    (m.loc[~in_ev, "main_adverse_driver"] == comp).mean()
                ),
            }
        )
    out = pd.DataFrame(rows)
    # the event shows when its component is more adverse in the event months than in the others
    out["separated"] = (out["mean_pct_event"] < out["mean_pct_other"]) & (
        out["adverse_share_event"] > out["adverse_share_other"]
    )
    return out


def evaluate_bias(att: pd.DataFrame, bias: pd.DataFrame, pnl: pd.DataFrame) -> dict:
    """Spearman correlation across unit x year between the volume effect (% of budget net
    revenue) and the hidden planning bias (an optimistic plan should show an adverse volume
    effect). Five units x three years: indicative only."""
    yearly = att[(att["period_type"] == "year") & att["business_unit_id"].notna()]
    rev = pnl[pnl["pnl_line"].isin(["gross_revenue", "deductions"])]
    base = rev.groupby(["business_unit_id", "fiscal_year"])["budget"].sum().rename("base")
    d = yearly.merge(
        base.reset_index(),
        left_on=["business_unit_id", "period"],
        right_on=["business_unit_id", "fiscal_year"],
    )
    d = d[d["base"] > 0].merge(bias, on="business_unit_id")
    d["volume_pct"] = d["volume"] / d["base"]
    rho = d["volume_pct"].rank().corr(d["planning_bias"].rank())
    return {
        "n": len(d),
        "spearman": float(rho),
        "points": d[["business_unit_id", "period", "volume_pct", "planning_bias"]],
    }
