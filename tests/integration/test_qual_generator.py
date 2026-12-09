"""SDL Quality generator: contracts, reproducibility, process causality, special causes, leakage guards."""

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "projects" / "06-sdl-quality"
_spec = importlib.util.spec_from_file_location(
    "sdl_quality_build_t", PROJECT / "src" / "generation" / "build_dataset.py"
)
bd = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = bd
_spec.loader.exec_module(bd)
contracts = bd._load("contracts")


@pytest.fixture(scope="module")
def dev(tmp_path_factory):
    out = tmp_path_factory.mktemp("qual_dev")
    cfg, result, report, curated = bd.build("dev", out=out)
    return cfg, result, report, out


@pytest.fixture(scope="module")
def demo(qual_demo_build):
    cfg, result, report, curated, out = qual_demo_build
    return cfg, result, report, out


def _labelled(result, *classes):
    lab = result.ground_truth["gt_batch_label"]
    return lab[lab["cause_class"].isin(classes)]


def test_dev_passes_every_contract(dev):
    _, _, report, _ = dev
    assert report.passed, [f.message for f in report.failures]
    assert len(report.results) >= 95


def test_demo_passes_every_contract_and_volume_target(demo):
    _, result, report, _ = demo
    assert report.passed, [f.message for f in report.failures]
    assert not report.warnings, [w.message for w in report.warnings]
    t = result.tables
    assert len(t["production_batch"]) == len(t["inspection"]) == 30_000
    assert 450_000 <= len(t["measurement"]) <= 550_000
    assert 11_250 <= len(t["defect_event"]) <= 18_750
    assert (len(t["dim_machine"]), len(t["dim_product"]), len(t["specification"])) == (20, 40, 120)


def test_files_are_written_with_ground_truth_in_its_own_folder(dev):
    out = dev[3]
    assert (out / "raw" / "measurement.parquet").is_file()
    assert (out / "ground_truth" / "gt_batch_label.parquet").is_file()
    assert not (out / "raw" / "gt_batch_label.parquet").exists()
    assert (out / "provenance.json").is_file()


def test_ground_truth_never_reaches_the_tables(dev):
    _, result, _, _ = dev
    assert not set(result.tables) & set(result.ground_truth)
    for name, df in result.tables.items():
        for c in df.columns:
            assert not c.lower().startswith(contracts.LABEL_HINTS), (name, c)


def test_same_seed_gives_identical_content_and_other_seed_differs():
    _, a, _ = bd.generate("dev")
    _, b, _ = bd.generate("dev")
    _, c, _ = bd.generate("dev", seed=7)
    assert a.provenance.content_hash() == b.provenance.content_hash()
    assert a.provenance.content_hash() != c.provenance.content_hash()


def test_broken_chain_and_reconciliation_fail_the_contracts(dev):
    cfg, result, _, _ = dev
    t = {k: v.copy() for k, v in result.tables.items()}
    d = t["defect_event"]
    fin = d.index[d["detected_stage"] == "final_inspection"]
    other = t["inspection"]["inspection_id"].iloc[0]
    d.loc[fin[0], "inspection_id"] = other if other != d.loc[fin[0], "inspection_id"] else other + 1
    d.loc[fin[1], "units_scrapped"] += 1
    t["production_batch"].loc[0, "machine_id"] = (
        t["dim_machine"].loc[t["dim_machine"]["process_id"] != 1, "machine_id"].iloc[0]
        if t["production_batch"].loc[0, "machine_id"]
        in set(t["dim_machine"].loc[t["dim_machine"]["process_id"] == 1, "machine_id"])
        else t["dim_machine"].loc[t["dim_machine"]["process_id"] == 1, "machine_id"].iloc[0]
    )
    rep = contracts.validate_quality_dataset(t, result.ground_truth, cfg)
    failed = {f.name for f in rep.failures}
    assert {"defect_chain_valid", "defect_units_add_up", "batch_on_capable_machine"} <= failed


def test_spec_limits_and_measurement_plan(demo):
    _, result, _, _ = demo
    t = result.tables
    sp = t["specification"].merge(t["dim_characteristic"][["characteristic_id", "one_sided"]])
    assert sp.loc[sp["one_sided"], ["lsl", "target"]].isna().all().all()
    two = sp[~sp["one_sided"]]
    assert ((two["lsl"] < two["target"]) & (two["target"] < two["usl"])).all()


def test_tool_wear_moves_wear_sensitive_dimensions(demo):
    """Within each stream, subgroup means rise with wear for OD (+) and fall for the bore (-)."""
    _, result, _, _ = demo
    t = result.tables
    m = t["measurement"].merge(t["production_batch"][["batch_id", "product_id", "machine_id"]])
    sg = m.groupby(["batch_id", "characteristic_id", "product_id", "machine_id"])["value"].mean()
    sg = sg.rename("mean").reset_index()
    wear = t["parameter_reading"].query("parameter_id == 3").set_index("batch_id")["value"]
    sg["wear"] = sg["batch_id"].map(wear)
    sg["z"] = sg.groupby(["characteristic_id", "product_id", "machine_id"])["mean"].transform(
        lambda x: (x - x.mean()) / x.std()
    )
    slope = {c: np.polyfit(g["wear"], g["z"], 1)[0] for c, g in sg.groupby("characteristic_id")}
    assert slope[1] > 0.001 and slope[10] > 0.001  # outer diameter, hole spacing
    assert slope[4] < -0.001 and slope[7] < -0.001  # bore, inner diameter
    assert abs(slope[2]) < abs(slope[1])  # length is not wear-sensitive


def test_process_special_causes_raise_dimensional_defects(demo):
    _, result, _, _ = demo
    t = result.tables
    lab = _labelled(result, "mean_shift", "drift", "variance_increase")
    d = t["defect_event"].query("defect_type == 'dimensional'")
    key = ["batch_id", "characteristic_id"]
    units = d.groupby(key)["units_affected"].sum()
    q = t["production_batch"].set_index("batch_id")["quantity_produced"]
    lab = lab.astype({"characteristic_id": int}).drop_duplicates(key)
    in_cause = (
        units.reindex(pd.MultiIndex.from_frame(lab[key])).fillna(0).sum()
        / q.loc[lab["batch_id"]].sum()
    )
    # the same streams outside their cause periods
    b = t["production_batch"][["batch_id", "product_id", "machine_id"]]
    s = lab.merge(b, on="batch_id")[
        ["product_id", "machine_id", "characteristic_id"]
    ].drop_duplicates()
    pairs = b.merge(s, on=["product_id", "machine_id"])
    pairs = pairs[~pairs.set_index(key).index.isin(pd.MultiIndex.from_frame(lab[key]))]
    out_cause = (
        units.reindex(pd.MultiIndex.from_frame(pairs[key])).fillna(0).sum()
        / q.loc[pairs["batch_id"]].sum()
    )
    assert in_cause > 2 * out_cause


def test_gauge_bias_moves_measurements_but_not_defects(demo):
    _, result, _, _ = demo
    t = result.tables
    gt = result.ground_truth
    gb = gt["gt_special_cause"].query("cause_class == 'gauge_bias'")
    assert len(gb) == 4 and (gb["affects"] == "measurement").all()
    truth = gt["gt_batch_truth"].set_index("batch_id")
    q = t["production_batch"].set_index("batch_id")["quantity_produced"]
    lab = _labelled(result, "gauge_bias")["batch_id"].unique()
    others = t["production_batch"].loc[
        t["production_batch"]["machine_id"].isin(gb["machine_id"])
        & ~t["production_batch"]["batch_id"].isin(lab),
        "batch_id",
    ]
    rate_in = truth.loc[lab, "true_defective_units"].sum() / q.loc[lab].sum()
    rate_out = truth.loc[others, "true_defective_units"].sum() / q.loc[others].sum()
    assert rate_in < 2 * rate_out  # no extra real defects from a measurement cause
    c = t["calibration_event"]
    late = (c["calibration_date"] - c["due_date"]).dt.days
    assert (late >= 80).sum() >= 4  # the missed calibrations show as very late events


def test_attribute_mechanisms_night_shift_and_spikes(demo):
    _, result, _, _ = demo
    t = result.tables
    d = t["defect_event"].query(
        "defect_type != 'dimensional' and detected_stage == 'final_inspection'"
    )
    b = t["production_batch"].set_index("batch_id")
    hit = b.index.isin(d["batch_id"])
    night = (b["shift"] == "C").to_numpy()
    assert hit[night].mean() > 1.1 * hit[~night].mean()
    spike = _labelled(result, "attribute_spike")["batch_id"].unique()
    assert b.index.isin(spike).sum() > 0
    assert hit[b.index.isin(spike)].mean() > 1.5 * hit[~b.index.isin(spike)].mean()


def test_less_capable_streams_make_more_dimensional_defects(demo):
    _, result, _, _ = demo
    t = result.tables
    st = result.ground_truth["gt_stream_truth"]
    d = (
        t["defect_event"]
        .query("defect_type == 'dimensional'")
        .merge(t["production_batch"][["batch_id", "product_id", "machine_id"]])
    )
    d["characteristic_id"] = d["characteristic_id"].astype(int)
    key = ["product_id", "characteristic_id", "machine_id"]
    units = d.groupby(key)["units_affected"].sum()
    made = t["production_batch"].groupby(["product_id", "machine_id"])["quantity_produced"].sum()
    st = st.assign(
        rate=units.reindex(pd.MultiIndex.from_frame(st[key])).fillna(0).to_numpy()
        / made.reindex(pd.MultiIndex.from_frame(st[["product_id", "machine_id"]])).to_numpy()
    )
    rho = stats.spearmanr(st["true_cpk"], st["rate"]).statistic
    assert rho < -0.6


def test_escapes_and_customer_returns_are_consistent(demo):
    _, result, _, _ = demo
    t, gt = result.tables, result.ground_truth
    d = t["defect_event"]
    cus = d[d["detected_stage"] == "customer"]
    b = t["production_batch"].set_index("batch_id")
    lag = (
        cus["detected_ts"].to_numpy() - b.loc[cus["batch_id"], "end_ts"].to_numpy()
    ) / np.timedelta64(1, "D")
    assert lag.min() >= 7 and lag.max() <= 60
    truth = gt["gt_batch_truth"].set_index("batch_id")
    ret = cus.groupby("batch_id")["units_returned"].sum().reindex(truth.index).fillna(0)
    fin = d[d["detected_stage"] == "final_inspection"].groupby("batch_id")["units_affected"].sum()
    fin = fin.reindex(truth.index).fillna(0)
    assert (truth["escaped_units"] == truth["true_defective_units"] - fin).all()
    assert (truth["unreported_escapes"] == truth["escaped_units"] - ret).all()
    assert (truth["unreported_escapes"] >= 0).all()
