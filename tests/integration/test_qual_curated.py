"""SDL Quality curated layer: an independent pandas rebuild of the DuckDB SQL from the raw tables.

Quality facts, subgroup statistics, Phase I limits with their exclusion rounds, Western Electric
signals and the p / Laney p' chart are recomputed here without SQL and must agree.
"""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "06-sdl-quality"
_spec = importlib.util.spec_from_file_location(
    "sdl_quality_build_c", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
contracts = bd._load("contracts")
cur = bd._load_path("sdl_quality_curated", PROJECT / "src/transformations/curated.py")
spc = bd._load_path("sdl_quality_spc", PROJECT / "src/analytics/spc.py")
kp = bd._load_path("sdl_quality_kpis_c", PROJECT / "src/analytics/kpis.py")


@pytest.fixture(scope="module")
def demo(qual_demo_build):
    cfg, result, report, curated, out = qual_demo_build
    return cfg, result.tables, curated


# ---------------------------------------------------------------- independent rebuild
def rebuild_points(cfg, t) -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = cfg.raw
    m = spc.charted_values(t)
    key = ["batch_id", "characteristic_id", "subgroup_no"]
    g = (
        m.groupby([*key, "product_id", "machine_id"])
        .agg(
            subgroup_ts=("measured_ts", "min"),
            n=("charted_value", "size"),
            mean=("charted_value", "mean"),
            mx=("charted_value", "max"),
            mn=("charted_value", "min"),
            sd=("charted_value", "std"),
        )
        .reset_index()
    )
    g["range"] = g["mx"] - g["mn"]
    ch = t["dim_characteristic"].set_index("characteristic_id")
    g["size"] = g["characteristic_id"].map(ch["subgroup_size"])
    streams = g[["product_id", "characteristic_id", "machine_id"]].drop_duplicates()
    streams = streams.sort_values(
        ["product_id", "characteristic_id", "machine_id"], ignore_index=True
    )
    streams["stream_id"] = np.arange(1, len(streams) + 1)
    g = g.merge(streams).sort_values(
        ["stream_id", "subgroup_ts", "batch_id", "subgroup_no"], ignore_index=True
    )
    g["seq"] = g.groupby("stream_id").cumcount() + 1
    mr = g.groupby("stream_id")["mean"].diff().abs()
    g["disp"] = np.where(g["size"] == 1, mr, np.where(g["size"] <= 9, g["range"], g["sd"]))
    k = cur.spc_constants().set_index("n")
    nk = g["size"].clip(lower=2)
    g["cf"] = np.where(g["size"] > 9, k.loc[nk, "c4"].to_numpy(), k.loc[nk, "d2"].to_numpy())
    g["sf"] = np.where(
        g["size"] > 9, np.sqrt(1 - k.loc[nk, "c4"].to_numpy() ** 2), k.loc[nk, "d3"].to_numpy()
    )
    p1_end = pd.Timestamp(raw["spc"]["phase1_end"]) + pd.Timedelta(days=1)
    minn = raw["spc"]["phase1_min_subgroups"]
    sizes = g.groupby("stream_id").agg(
        total=("seq", "size"), early=("subgroup_ts", lambda s: (s < p1_end).sum())
    )
    sizes["p1"] = np.where(sizes["total"] < minn, np.nan, np.maximum(sizes["early"], minn))
    g["p1"] = g["stream_id"].map(sizes["p1"])
    limits = {}
    for s, gg in g.groupby("stream_id"):
        if np.isnan(gg["p1"].iloc[0]):
            continue
        ph = gg[gg["seq"] <= gg["p1"].iloc[0]]
        keep = np.ones(len(ph), bool)
        cf, sf, n = ph["cf"].iloc[0], ph["sf"].iloc[0], ph["size"].iloc[0]
        for _ in range(raw["spc"]["phase1_max_iterations"] + 1):
            cl, dbar = ph.loc[keep, "mean"].mean(), ph.loc[keep, "disp"].mean()
            sw = dbar / cf
            hw = 3 * sw / np.sqrt(n)
            lcl_d, ucl_d = max(0.0, dbar - 3 * sf * sw), dbar + 3 * sf * sw
            r = ph["disp"]
            out = (np.abs(ph["mean"] - cl) > hw) | (
                r.notna() & ((r > ucl_d) | ((lcl_d > 0) & (r < lcl_d)))
            )
            new = keep & out.to_numpy()
            if _ == raw["spc"]["phase1_max_iterations"]:
                break
            keep &= ~new
        limits[s] = (cl, hw, lcl_d, ucl_d, sw, int(len(ph) - keep.sum()))
    lim = pd.DataFrame.from_dict(
        limits, orient="index", columns=["cl", "hw", "lcl_d", "ucl_d", "sw", "excl"]
    )
    g = g.join(lim, on="stream_id")
    g["z"] = (g["mean"] - g["cl"]) / (g["hw"] / 3)
    grp = g.groupby("stream_id")["z"]

    def roll(cond, w):
        return (
            cond.astype(float)
            .groupby(g["stream_id"])
            .transform(lambda x: x.rolling(w, min_periods=1).sum())
        )

    z = g["z"]
    g["mon"] = g["p1"].notna() & (g["seq"] > g["p1"])
    we1 = z.abs() > 3
    we2 = ((z > 2) & (roll(z > 2, 3) >= 2)) | ((z < -2) & (roll(z < -2, 3) >= 2))
    we3 = ((z > 1) & (roll(z > 1, 5) >= 4)) | ((z < -1) & (roll(z < -1, 5) >= 4))
    we4 = (roll(z > 0, 8) == 8) | (roll(z < 0, 8) == 8)
    disp = (g["disp"] > g["ucl_d"]) | ((g["lcl_d"] > 0) & (g["disp"] < g["lcl_d"]))
    for name, v in (("we1", we1), ("we2", we2), ("we3", we3), ("we4", we4), ("disp_sig", disp)):
        g[name] = g["mon"] & v.fillna(False).astype(bool)
    del grp
    return g, lim


def test_batch_quality_rebuilds_from_raw(demo):
    cfg, t, c = demo
    costs = cfg.raw["costs"]
    d = (
        t["defect_event"]
        .merge(t["production_batch"][["batch_id", "product_id"]])
        .merge(t["dim_product"][["product_id", "unit_cost"]])
    )
    d["cost"] = (
        d["units_scrapped"] * d["unit_cost"] * costs["scrap_factor"]
        + d["units_reworked"] * d["unit_cost"] * costs["rework_factor"]
        + d["units_returned"] * d["unit_cost"] * costs["external_factor"]
    )
    n_def = d.groupby("batch_id").size()
    copq = d.groupby("batch_id")["cost"].sum()
    bq = c["batch_quality"].set_index("batch_id")
    # each defect's three costs are rounded to the cent in SQL: at most 1.5 cents per defect apart
    diff = (bq["copq"] - copq.reindex(bq.index).fillna(0)).abs()
    assert (diff <= 0.015 * n_def.reindex(bq.index).fillna(0) + 1e-9).all()
    assert bq["copq"].sum() == pytest.approx(copq.sum(), rel=1e-5)
    end = t["production_batch"].set_index("batch_id")["end_ts"]
    assert (bq["period_key"] == end.dt.year * 100 + end.dt.month).all()
    assert (bq["units_passed"] == bq["units_produced"] - bq["units_defective"]).all()


def test_phase_one_limits_and_signals_match_the_pandas_rebuild(demo):
    cfg, t, c = demo
    g, lim = rebuild_points(cfg, t)
    pts = c["spc_point"].sort_values(["stream_id", "seq"], ignore_index=True)
    assert len(pts) == len(g)
    assert (pts["batch_id"].to_numpy() == g["batch_id"].to_numpy()).all()
    assert np.allclose(pts["location_value"], g["mean"], rtol=1e-12)
    dv, gv = (
        pts["dispersion_value"].fillna(-1).to_numpy(),
        pd.Series(g["disp"]).fillna(-1).to_numpy(),
    )
    bad = ~np.isclose(dv, gv, rtol=1e-9, atol=1e-12)
    assert not bad.any(), (
        bad.sum(),
        dv[bad][:5],
        gv[bad][:5],
        g.loc[bad, ["stream_id", "seq", "size"]].head(),
    )
    cl = c["control_limit"]
    loc = cl[cl["chart"] == "location"].set_index("stream_id")
    dsp = cl[cl["chart"] == "dispersion"].set_index("stream_id")
    assert set(loc.index) == set(lim.index)
    assert np.allclose(loc["center_line"], lim.loc[loc.index, "cl"], rtol=1e-9)
    assert np.allclose(loc["ucl"] - loc["center_line"], lim.loc[loc.index, "hw"], rtol=1e-9)
    assert np.allclose(dsp["ucl"], lim.loc[dsp.index, "ucl_d"], rtol=1e-9)
    assert (loc["phase1_excluded"] == lim.loc[loc.index, "excl"]).all()
    for a, b in (
        ("we1", "we1"),
        ("we2", "we2"),
        ("we3", "we3"),
        ("we4", "we4"),
        ("dispersion_signal", "disp_sig"),
    ):
        assert (pts[a].to_numpy() == g[b].to_numpy()).all(), a
    assert (pts["monitored"].to_numpy() == g["mon"].to_numpy()).all()


def test_attribute_chart_matches_the_pandas_rebuild(demo):
    cfg, t, c = demo
    b = t["production_batch"].merge(
        t["inspection"][["batch_id", "units_inspected", "units_defective"]]
    )
    b = b.sort_values(["machine_id", "end_ts", "batch_id"], ignore_index=True)
    b["p"] = b["units_defective"] / b["units_inspected"]
    p1 = b["end_ts"] < pd.Timestamp(cfg.raw["spc"]["phase1_end"]) + pd.Timedelta(days=1)
    rows = {}
    for mid, gg in b.groupby("machine_id"):
        ph = gg[p1[gg.index]]
        pbar = ph["units_defective"].sum() / ph["units_inspected"].sum()
        z = (ph["p"] - pbar) / np.sqrt(pbar * (1 - pbar) / ph["units_inspected"])
        sz = z.diff().abs().iloc[1:].mean() / 1.128
        rows[mid] = (pbar, sz)
    ac = c["attribute_chart"].set_index("machine_id")
    ref = pd.DataFrame.from_dict(rows, orient="index", columns=["pbar", "sz"])
    assert np.allclose(ac["p_bar"], ref.loc[ac.index, "pbar"], rtol=1e-9)
    assert np.allclose(ac["sigma_z"], ref.loc[ac.index, "sz"], rtol=1e-9)
    assert (ac["chart_type"] == np.where(ref.loc[ac.index, "sz"] > 1.2, "p'", "p")).all()
    assert (ac["chart_type"] == "p'").any()  # clustered defects are overdispersed


def test_capability_gates_and_spec_separation(demo):
    cfg, t, c = demo
    cap = c["capability"]
    assert set(cap["status"]) <= set(spc.STATUSES)
    assert cap.loc[~cap["status"].isin(spc.ASSESSED), "cpk"].isna().all()
    assert cap.loc[cap["status"] == "insufficient_data", "ppk"].isna().all()
    a = cap[cap["status"].isin(spc.ASSESSED)]
    assert (a["stable"] & a["normal"]).all()
    assert ((a["cpk"] >= 1.33) == (a["status"] == "capable")).all()
    for col in ("lsl", "usl", "target"):
        assert col not in cap.columns and col not in c["control_limit"].columns


def test_kpi_parts_add_up_by_month_and_machine(demo):
    cfg, t, c = demo
    cc = kp.prepare(c)
    whole = kp.compute_all(cc)
    monthly = kp.compute_monthly(cc)
    machine = kp.compute_by_machine(cc)
    for k in ("units_produced", "copq", "defect_events", "stability_alerts", "subgroups_monitored"):
        assert monthly[k].sum() == pytest.approx(whole[k], rel=1e-9)
        assert machine[k].sum() == pytest.approx(whole[k], rel=1e-9)
    assert whole["units_produced"] == t["production_batch"]["quantity_produced"].sum()


def test_broken_curated_tables_fail_the_checks(demo):
    cfg, t, c = demo
    bad = {k: v.copy() for k, v in c.items()}
    bad["batch_quality"].loc[0, "copq"] += 1.0
    bad["control_limit"]["usl"] = 1.0
    bad["spc_stream"].loc[0, "chart_type"] = (
        "Xbar-S" if c["spc_stream"].loc[0, "chart_type"] != "Xbar-S" else "I-MR"
    )
    failed = {r.name for r in contracts.curated_checks(t, bad, cfg) if not r.passed}
    assert {
        "batch_quality_reconciles",
        "control_and_spec_limits_apart",
        "chart_follows_decision_table",
    } <= failed
