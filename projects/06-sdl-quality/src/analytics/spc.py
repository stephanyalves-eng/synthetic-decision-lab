"""SDL Quality SPC helpers: chart selection, normality test and gated capability.

docs/kpi_definitions.md sections 5 and 6. Control limits and signals are computed in DuckDB
(sql/30_spc.sql); this module adds what needs scipy: the Anderson-Darling test and the capability
indices with their gates (QUAL-16). Specification limits are read from the raw `specification`
table here and are never written into a control-limit table (QUAL-17). Synthetic data.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

STATUSES = (
    "capable",
    "not_capable",
    "provisional_unstable",
    "provisional_non_normal",
    "insufficient_data",
)
ASSESSED = ("capable", "not_capable")
PROVISIONAL = ("provisional_unstable", "provisional_non_normal")


# ---------------------------------------------------------------- chart selection (QUAL-15)
def chart_for(data_type: str, subgroup_size: int | None = None, *, kind: str | None = None,
              constant_size: bool = True, sigma_z: float | None = None,
              laney_threshold: float = 1.2) -> str:  # fmt: skip
    """Control chart from the decision table of kpi_definitions.md section 5.

    Variable data: subgroup_size 1 -> I-MR, 2-9 -> Xbar-R, 10+ -> Xbar-S.
    Attribute data: kind 'defectives' -> p (varying n; p' when sigma_z > threshold) or np
    (constant n); kind 'defects' -> u (varying area) or c (constant area).
    """
    if data_type == "variable":
        if subgroup_size is None or subgroup_size < 1:
            raise ValueError("variable data needs a subgroup size >= 1")
        if subgroup_size == 1:
            return "I-MR"
        return "Xbar-R" if subgroup_size <= 9 else "Xbar-S"
    if data_type == "attribute":
        if kind == "defectives":
            if constant_size:
                return "np"
            return "p'" if sigma_z is not None and sigma_z > laney_threshold else "p"
        if kind == "defects":
            return "c" if constant_size else "u"
        raise ValueError("attribute data needs kind 'defectives' or 'defects'")
    raise ValueError(f"unknown data type {data_type!r}")


# ---------------------------------------------------------------- normality
def anderson_darling(x) -> tuple[float, float]:
    """A^2 of a normal fit with estimated mean and sd, and its p-value (D'Agostino and Stephens
    approximation on A*^2 = A^2 (1 + 0.75 / n + 2.25 / n^2))."""
    x = np.sort(np.asarray(x, dtype=float))
    n = len(x)
    if n < 8:
        return float("nan"), float("nan")
    sd = x.std(ddof=1)
    if sd == 0:
        return float("inf"), 0.0
    z = (x - x.mean()) / sd
    i = np.arange(1, n + 1)
    a2 = -n - np.sum((2 * i - 1) * (stats.norm.logcdf(z) + stats.norm.logsf(z[::-1]))) / n
    a = a2 * (1 + 0.75 / n + 2.25 / n**2)
    if a >= 0.6:
        p = np.exp(1.2937 - 5.709 * a + 0.0186 * a**2)
    elif a >= 0.34:
        p = np.exp(0.9177 - 4.279 * a - 1.38 * a**2)
    elif a >= 0.2:
        p = 1 - np.exp(-8.318 + 42.796 * a - 59.938 * a**2)
    else:
        p = 1 - np.exp(-13.436 + 101.14 * a - 223.73 * a**2)
    return float(a2), float(min(max(p, 0.0), 1.0))


# ---------------------------------------------------------------- capability
def indices(mu: float, s_within: float, s_overall: float, lsl: float | None, usl: float):
    """(Cp, Cpk, Pp, Ppk) for two-sided limits; (NaN, Cpu, NaN, Ppu) when lsl is None/NaN."""
    nan = float("nan")
    if lsl is None or np.isnan(lsl):
        return nan, (usl - mu) / (3 * s_within), nan, (usl - mu) / (3 * s_overall)
    cp = (usl - lsl) / (6 * s_within)
    pp = (usl - lsl) / (6 * s_overall)
    cpk = min(usl - mu, mu - lsl) / (3 * s_within)
    ppk = min(usl - mu, mu - lsl) / (3 * s_overall)
    return cp, cpk, pp, ppk


def gate_status(has_limits: bool, n_subgroups: int, n_values: int, signal_share: float,
                ad_p: float, cpk: float, cfg_cap: dict) -> str:  # fmt: skip
    """First failing gate sets the status (kpi_definitions.md section 6)."""
    if not has_limits or n_subgroups < cfg_cap["min_subgroups"] or n_values < cfg_cap["min_values"]:
        return "insufficient_data"
    if signal_share > cfg_cap["stability_max_signal_share"]:
        return "provisional_unstable"
    if not ad_p >= cfg_cap["normality_alpha"]:
        return "provisional_non_normal"
    return "capable" if cpk >= cfg_cap["capable_cpk"] else "not_capable"


def charted_values(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Measurements with their charted value (ln for one-sided characteristics), as in
    sql/10_staging.sql."""
    ch = tables["dim_characteristic"].set_index("characteristic_id")
    m = tables["measurement"].merge(
        tables["production_batch"][["batch_id", "product_id", "machine_id"]], on="batch_id"
    )
    one = ch.loc[m["characteristic_id"], "one_sided"].to_numpy().astype(bool)
    half = 0.5 * 10.0 ** (-ch.loc[m["characteristic_id"], "decimals"].to_numpy().astype(float))
    m["charted_value"] = np.where(one, np.log(np.maximum(m["value"].to_numpy(), half)), m["value"])
    return m


def capability(tables: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], cfg):
    """Gated capability per stream over the capability window, and the window histogram.

    Returns (capability, capability_histogram), both data_origin = analytical_estimate.
    """
    cap_cfg = cfg.raw["capability"]
    streams = curated["spc_stream"]
    pts = curated["spc_point"]
    win = pts[pts["in_window"] & pts["monitored"]]
    vals = charted_values(tables)
    key = ["batch_id", "characteristic_id", "subgroup_no"]
    wv = vals.merge(win[[*key, "stream_id"]], on=key)
    spec = tables["specification"].set_index(["product_id", "characteristic_id"])
    has_limits = set(curated["control_limit"]["stream_id"])
    rows, hist = [], []
    by_pt = win.groupby("stream_id").indices
    by_val = wv.groupby("stream_id").indices
    empty = np.array([], dtype=int)
    for s in streams.itertuples(index=False):
        p = win.iloc[by_pt.get(s.stream_id, empty)]
        sv = wv.iloc[by_val.get(s.stream_id, empty)]
        x = sv["charted_value"].to_numpy()
        n_sub, n_val = len(p), len(x)
        sp = spec.loc[(s.product_id, s.characteristic_id)]
        lsl = float(sp["lsl"]) if pd.notna(sp["lsl"]) else float("nan")
        usl = float(np.log(sp["usl"])) if s.one_sided else float(sp["usl"])
        if n_sub > 0 and n_val > 1:
            disp = p["dispersion_value"].dropna()
            s_within = float(disp.mean() / s.center_factor) if len(disp) else float("nan")
            s_overall = float(np.std(x, ddof=1))
            mu = float(np.mean(x))
            cp, cpk, pp, ppk = indices(mu, s_within, s_overall, lsl, usl)
            share = float(p["any_signal"].mean())
            a2, ad_p = anderson_darling(x)
        else:
            mu = s_within = s_overall = cp = cpk = pp = ppk = share = a2 = ad_p = float("nan")
        status = gate_status(s.stream_id in has_limits, n_sub, n_val, share, ad_p, cpk, cap_cfg)
        assessed = status in ASSESSED
        reported = status != "insufficient_data"
        rows.append(
            {
                "stream_id": s.stream_id,
                "product_id": s.product_id,
                "characteristic_id": s.characteristic_id,
                "machine_id": s.machine_id,
                "chart_type": s.chart_type,
                "scale": s.scale,
                "window_subgroups": n_sub,
                "window_values": n_val,
                "mean": mu,
                "sigma_within": s_within,
                "sigma_overall": s_overall,
                "signal_share": share,
                "stable": bool(share <= cap_cfg["stability_max_signal_share"]),
                "ad_statistic": a2,
                "ad_p_value": ad_p,
                "normal": bool(ad_p >= cap_cfg["normality_alpha"]),
                "status": status,
                "cp": cp if assessed else np.nan,
                "cpk": cpk if assessed else np.nan,
                "pp": pp if reported else np.nan,
                "ppk": ppk if reported else np.nan,
                "cpk_unchecked": cpk,
                "data_origin": "analytical_estimate",
            }
        )
        # histogram in natural units (values as measured)
        raw_x = sv["value"].to_numpy()
        if len(raw_x):
            lo, hi = float(raw_x.min()), float(raw_x.max())
            if hi == lo:
                hi = lo + 1e-9
            edges = np.linspace(lo, hi, int(cap_cfg["histogram_bins"]) + 1)
            counts, _ = np.histogram(raw_x, bins=edges)
            for i, c in enumerate(counts):
                hist.append(
                    {
                        "stream_id": s.stream_id,
                        "bin_no": i + 1,
                        "bin_low": edges[i],
                        "bin_high": edges[i + 1],
                        "bin_mid": (edges[i] + edges[i + 1]) / 2,
                        "value_count": int(c),
                        "data_origin": "analytical_estimate",
                    }
                )
    return pd.DataFrame(rows), pd.DataFrame(hist)
