"""Price-volume-mix decomposition (docs/kpi_definitions.md section 6).

Compares an actual set A with a reference B (budget, forecast or the prior year) at product level:
segments are summed inside a product first, so segment mix shows in the price effect. Products
sold in both are "continuing"; the others form the new/lost component. Components sum exactly to
the total change (no residual), on net revenue and on contribution margin (which adds a cost
effect). Synthetic data only.
"""

from __future__ import annotations

import pandas as pd

COMPONENTS = ("volume", "mix", "price", "cost", "new_lost")


def by_product(rows: pd.DataFrame, prefix: str) -> pd.DataFrame:
    """Sum quantity, net revenue and variable cost (signed, negative) per product."""
    cols = {f"{prefix}_quantity": "q", f"{prefix}_net_revenue": "r", f"{prefix}_variable_cost": "v"}
    return rows.groupby("product_id")[list(cols)].sum().rename(columns=cols)


def decompose(a: pd.DataFrame, b: pd.DataFrame) -> dict[str, float]:
    """PVM of A against B; both are per-product frames with q, r (net revenue) and v (signed).

    Returns totals and components for revenue (`rev_*`) and contribution margin (`cm_*`).
    """
    j = a.add_suffix("_a").join(b.add_suffix("_b"), how="outer").fillna(0.0)
    cont = (j["q_a"] > 0) & (j["q_b"] > 0)
    c = j[cont]
    out: dict[str, float] = {}
    for measure in ("rev", "cm"):
        if measure == "rev":
            val_a, val_b = j["r_a"], j["r_b"]
        else:
            val_a, val_b = j["r_a"] + j["v_a"], j["r_b"] + j["v_b"]
        q_a, q_b = c["q_a"].sum(), c["q_b"].sum()
        unit_b = val_b[cont] / c["q_b"]  # P_B,i or m_B,i
        avg_b = val_b[cont].sum() / q_b if q_b else 0.0
        price = (c["q_a"] * (c["r_a"] / c["q_a"] - c["r_b"] / c["q_b"])).sum()
        volume = (q_a - q_b) * avg_b
        mix = (c["q_a"] * unit_b).sum() - q_a * avg_b
        cost = 0.0
        if measure == "cm":
            cost = -(c["q_a"] * (-c["v_a"] / c["q_a"] + c["v_b"] / c["q_b"])).sum()
        new_lost = val_a[~cont].sum() - val_b[~cont].sum()
        out[f"{measure}_actual"] = float(val_a.sum())
        out[f"{measure}_reference"] = float(val_b.sum())
        out[f"{measure}_change"] = float(val_a.sum() - val_b.sum())
        out[f"{measure}_volume"] = float(volume)
        out[f"{measure}_mix"] = float(mix)
        out[f"{measure}_price"] = float(price)
        out[f"{measure}_cost"] = float(cost)
        out[f"{measure}_new_lost"] = float(new_lost)
    return out


def residual(d: dict[str, float], measure: str) -> float:
    """Change minus the sum of the components (0 up to floating point)."""
    return d[f"{measure}_change"] - sum(d[f"{measure}_{c}"] for c in COMPONENTS)


def pvm_table(psm: pd.DataFrame) -> pd.DataFrame:
    """Standard comparisons: actual vs budget (every year and month) and actual vs prior year
    (FY2024 and FY2025, and their months), for the company and each business unit."""
    rows = []
    units = [None, *sorted(psm["business_unit_id"].unique())]
    years = sorted(psm["fiscal_year"].unique())
    months = sorted(psm["period_key"].unique())
    periods = [("year", y) for y in years] + [("month", m) for m in months]
    for unit in units:
        d = psm if unit is None else psm[psm["business_unit_id"] == unit]
        for kind, p in periods:
            col = "fiscal_year" if kind == "year" else "period_key"
            cur = d[d[col] == p]
            comps = [("actual_vs_budget", by_product(cur, "bud"))]
            prior = d[d[col] == (p - 1 if kind == "year" else p - 100)]
            if len(prior):
                comps.append(("actual_vs_prior_year", by_product(prior, "act")))
            a = by_product(cur, "act")
            for name, ref in comps:
                res = decompose(a, ref)
                for measure, label in (("rev", "net_revenue"), ("cm", "contribution_margin")):
                    row = {
                        "comparison": name,
                        "period_type": kind,
                        "period": int(p),
                        "business_unit_id": unit,
                        "measure": label,
                        "actual": res[f"{measure}_actual"],
                        "reference": res[f"{measure}_reference"],
                        "change": res[f"{measure}_change"],
                    }
                    row.update({c: res[f"{measure}_{c}"] for c in COMPONENTS})
                    rows.append(row)
    out = pd.DataFrame(rows)
    out["business_unit_id"] = pd.array(out["business_unit_id"], dtype="Int64")
    num = ["actual", "reference", "change", *COMPONENTS]
    out[num] = out[num].round(6)
    return out
