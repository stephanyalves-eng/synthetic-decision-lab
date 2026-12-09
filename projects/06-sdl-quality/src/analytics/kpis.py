"""SDL Quality KPI registry: definitions and reference implementations.

Definitions are in docs/kpi_definitions.md sections 4 and 7 and must not drift from this file.
Every aggregate is a count, a sum or a ratio of sums over the curated rows of the selection (never
an average of ratios). The Python values are the reference that the DAX measures must reproduce.

Selection: one month (`month`, a period key such as 202403) or one year (`year`), optionally a
machine, product, family or process. Stability and capability KPIs also accept a characteristic or
a stream; the batch-level KPIs ignore those two (a batch has every characteristic of its product).
Capability KPIs are NaN when a month or a year is selected (the capability window is fixed).
A signal is a possible process change, not a defect. Synthetic data.
"""

# ruff: noqa: E501  (the registry holds long definition strings)
from __future__ import annotations

import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry, safe_divide
from sdl.reporting_utils import kpi_catalog_markdown

NAN = float("nan")
ASSESSED = ("capable", "not_capable")
PROVISIONAL = ("provisional_unstable", "provisional_non_normal")


def _ratio(n, d) -> float:
    return float(safe_divide(float(n), float(d)))


def _period(df: pd.DataFrame, month, year, col: str = "period_key") -> pd.DataFrame:
    if month is not None:
        df = df[df[col] == month]
    if year is not None:
        df = df[df[col] // 100 == year]
    return df


def _scope(df: pd.DataFrame, **flt) -> pd.DataFrame:
    for col, val in flt.items():
        if val is not None:
            df = df[df[col] == val]
    return df


def prepare(curated: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Add the stream and batch context the selections need (done once per KPI run)."""
    if "_spc_point" in curated:
        return curated
    st = curated["spc_stream"][
        ["stream_id", "product_id", "characteristic_id", "machine_id", "family_id", "process_id"]
    ]
    pts = curated["spc_point"].drop(columns=["characteristic_id"]).merge(st, on="stream_id")
    bq = curated["batch_quality"][["batch_id", "product_id", "family_id", "process_id"]]
    att = curated["attribute_point"].merge(bq, on="batch_id")
    cal = curated["calibration_fact"]  # carries the machine's process_id
    return {**curated, "_spc_point": pts, "_attribute_point": att, "_calibration": cal}


def select(
    curated: dict[str, pd.DataFrame],
    month: int | None = None,
    year: int | None = None,
    machine: int | None = None,
    product: int | None = None,
    family: int | None = None,
    process: int | None = None,
    characteristic: int | None = None,
    stream: int | None = None,
) -> dict:
    """Rows of each curated table that belong to the selection."""
    c = prepare(curated)
    org = {"machine_id": machine, "product_id": product, "family_id": family, "process_id": process}
    var = {**org, "characteristic_id": characteristic, "stream_id": stream}
    cap = None
    if month is None and year is None and "capability" in c:
        cap = _scope(c["capability"].merge(
            c["spc_stream"][["stream_id", "family_id", "process_id"]], on="stream_id"), **var)  # fmt: skip
    return {
        "batch": _scope(_period(c["batch_quality"], month, year), **org),
        "defect": _scope(_period(c["defect_fact"], month, year), **org),
        "point": _scope(_period(c["_spc_point"], month, year), **var),
        "attribute": _scope(_period(c["_attribute_point"], month, year), **org),
        "calibration": _scope(
            _period(c["_calibration"], month, year), machine_id=machine, process_id=process
        ),
        "capability": cap,
    }


# ---------------------------------------------------------------- KPI functions
def batches(s) -> float:
    return float(len(s["batch"]))


def units_produced(s) -> float:
    return float(s["batch"]["units_produced"].sum())


def first_pass_yield(s) -> float:
    b = s["batch"]
    return _ratio(b["units_passed"].sum(), b["units_produced"].sum())


def defect_rate(s) -> float:
    b = s["batch"]
    return _ratio(b["units_defective"].sum(), b["units_inspected"].sum())


def scrap_rate(s) -> float:
    b = s["batch"]
    return _ratio(b["units_scrapped"].sum(), b["units_produced"].sum())


def rework_rate(s) -> float:
    b = s["batch"]
    return _ratio(b["units_reworked"].sum(), b["units_produced"].sum())


def customer_return_ppm(s) -> float:
    b = s["batch"]
    return _ratio(b["units_returned"].sum() * 1_000_000, b["units_produced"].sum())


def defect_events(s) -> float:
    return float(len(s["defect"]))


def scrap_cost(s) -> float:
    return float(s["batch"]["scrap_cost"].sum())


def rework_cost(s) -> float:
    return float(s["batch"]["rework_cost"].sum())


def external_failure_cost(s) -> float:
    return float(s["batch"]["external_cost"].sum())


def copq(s) -> float:
    return float(s["batch"]["copq"].sum())


def copq_rate(s) -> float:
    b = s["batch"]
    return _ratio(b["copq"].sum(), b["production_cost"].sum())


def appraisal_cost(s) -> float:
    return float(s["batch"]["inspection_cost"].sum())


def calibration_on_time_rate(s) -> float:
    c = s["calibration"]
    return _ratio(c["on_time"].sum(), len(c))


def subgroups_monitored(s) -> float:
    return float(s["point"]["monitored"].sum())


def stability_alerts(s) -> float:
    p = s["point"]
    return float((p["monitored"] & p["any_signal"]).sum())


def stability_alert_rate(s) -> float:
    return _ratio(stability_alerts(s), subgroups_monitored(s))


def attribute_alerts(s) -> float:
    return float(s["attribute"]["signal"].sum())


def _cap(s):
    return s["capability"]


def streams_assessed(s) -> float:
    c = _cap(s)
    return NAN if c is None else float(c["status"].isin(ASSESSED).sum())


def streams_capable(s) -> float:
    c = _cap(s)
    return NAN if c is None else float((c["status"] == "capable").sum())


def streams_provisional(s) -> float:
    c = _cap(s)
    return NAN if c is None else float(c["status"].isin(PROVISIONAL).sum())


def capable_share(s) -> float:
    c = _cap(s)
    return NAN if c is None else _ratio(streams_capable(s), streams_assessed(s))


def stream_cpk(s) -> float:
    c = _cap(s)
    if c is None or len(c) != 1 or c["status"].iloc[0] not in ASSESSED:
        return NAN
    return float(c["cpk"].iloc[0])


def stream_ppk(s) -> float:
    c = _cap(s)
    if c is None or len(c) != 1 or pd.isna(c["ppk"].iloc[0]):
        return NAN
    return float(c["ppk"].iloc[0])


# ---------------------------------------------------------------- registry
def build_registry() -> KpiRegistry:
    reg = KpiRegistry()

    def add(key, name, fn, definition, formula, grain, unit, better, folder, filters="", behavior=""):  # fmt: skip
        reg.register(
            KpiDefinition(
                key=key,
                name=name,
                definition=definition,
                formula=formula,
                grain=grain,
                unit=unit,
                higher_is_better=better,
                display_folder=folder,
                filters=filters,
                behavior=behavior,
                compute=fn,
            )
        )

    prod, qual, cost, stab, cap = (
        "Production",
        "Quality",
        "Cost of poor quality",
        "Process stability",
        "Capability",
    )
    f_b = "Production month or year (batch end); machine; product; family; process."
    add("batches", "Batches", batches,
        "Production batches completed.", "count(batch)", "batch", "count", None, prod, f_b)  # fmt: skip
    add("units_produced", "Units Produced", units_produced,
        "Units made in the batches of the selection.", "sum(quantity_produced)", "batch", "units", None, prod, f_b)  # fmt: skip
    add("first_pass_yield", "First Pass Yield", first_pass_yield,
        "Share of units that pass final inspection without scrap or rework.",
        "sum(units_passed) / sum(units_produced)", "batch", "ratio", True, qual, f_b,
        "Customer returns do not lower it: they passed inspection (see Customer Return PPM).")  # fmt: skip
    add("defect_rate", "Defect Rate", defect_rate,
        "Share of inspected units found defective at final inspection.",
        "sum(units_defective) / sum(units_inspected)", "batch", "ratio", False, qual, f_b)  # fmt: skip
    add("scrap_rate", "Scrap Rate", scrap_rate,
        "Share of units scrapped at final inspection.", "sum(units_scrapped) / sum(units_produced)", "batch", "ratio", False, qual, f_b)  # fmt: skip
    add("rework_rate", "Rework Rate", rework_rate,
        "Share of units reworked after final inspection.", "sum(units_reworked) / sum(units_produced)", "batch", "ratio", False, qual, f_b,
        "Rework is assumed to succeed; reworked units ship.")  # fmt: skip
    add("customer_return_ppm", "Customer Return PPM", customer_return_ppm,
        "Units returned by customers per million produced (defects that escaped final inspection).",
        "sum(units_returned) x 1,000,000 / sum(units_produced)", "batch", "ppm", False, qual, f_b,
        "Attributed to the production month; the last two months of 2025 are incomplete (returns arrive 7 to 60 days later).")  # fmt: skip
    add("defect_events", "Defect Events", defect_events,
        "Defect records (final inspection and customer returns) of the batches in the selection; one per batch, defect type and characteristic.",
        "count(defect_event)", "defect event", "count", False, qual, f_b,
        "Sliced by root cause or defect type it gives the Pareto of defects.")  # fmt: skip
    add("scrap_cost", "Scrap Cost", scrap_cost,
        "Cost of the scrapped units.", "sum(units_scrapped x unit_cost x 0.90)", "batch", "CU", False, cost, f_b)  # fmt: skip
    add("rework_cost", "Rework Cost", rework_cost,
        "Cost of reworking units.", "sum(units_reworked x unit_cost x 0.35)", "batch", "CU", False, cost, f_b)  # fmt: skip
    add("external_failure_cost", "External Failure Cost", external_failure_cost,
        "Cost of customer returns: replacement, freight, handling and credit.", "sum(units_returned x unit_cost x 4.00)", "batch", "CU", False, cost, f_b)  # fmt: skip
    add("copq", "Cost of Poor Quality", copq,
        "Internal and external failure costs.", "Scrap Cost + Rework Cost + External Failure Cost", "batch", "CU", False, cost, f_b,
        "Appraisal (inspection, calibration) and prevention costs are not part of it.")  # fmt: skip
    add("copq_rate", "COPQ Rate", copq_rate,
        "Cost of poor quality as a share of production cost.", "Cost of Poor Quality / sum(units_produced x unit_cost)", "batch", "ratio", False, cost, f_b)  # fmt: skip
    add("appraisal_cost", "Appraisal Cost", appraisal_cost,
        "Cost of final inspection.", "sum(units_inspected x 0.02)", "batch", "CU", None, cost, f_b,
        "Calibration cost (180 CU an event) is shown on the calibration measures, not here.")  # fmt: skip
    add("calibration_on_time_rate", "Calibration On-Time Rate", calibration_on_time_rate,
        "Share of gauge calibrations done on or before their due date.",
        "count(calibration where calibration_date <= due_date) / count(calibration)", "calibration", "ratio", True, stab,
        "Calibration month or year; machine; process. Product and family do not apply.")  # fmt: skip
    f_s = (
        "Month or year of the subgroup; machine; product; family; process; characteristic; stream."
    )
    add("subgroups_monitored", "Subgroups Monitored", subgroups_monitored,
        "Phase II subgroups plotted on a location chart.", "count(spc_point where monitored)", "subgroup", "count", None, stab, f_s)  # fmt: skip
    add("stability_alerts", "Stability Alerts", stability_alerts,
        "Monitored subgroups where a control-chart rule fires (WE1 to WE4 on the location chart, WE1 on the dispersion chart).",
        "count(spc_point where monitored and any_signal)", "subgroup", "count", False, stab, f_s,
        "A signal is a possible process change, not a defect; control limits are not specification limits.")  # fmt: skip
    add("stability_alert_rate", "Stability Alert Rate", stability_alert_rate,
        "Share of monitored subgroups with a signal.", "Stability Alerts / Subgroups Monitored", "subgroup", "ratio", False, stab, f_s,
        "With limits estimated from Phase I, about 3% of subgroups of a stable stream signal.")  # fmt: skip
    add("attribute_alerts", "Attribute Alerts", attribute_alerts,
        "Phase II batches whose p or Laney p' point is beyond its control limits.",
        "count(attribute_point where signal)", "batch", "count", False, stab,
        "Production month or year; machine; product; family; process.")  # fmt: skip
    f_c = "Machine; product; family; process; characteristic; stream. NaN with a month or year selected (fixed window 2025-H2)."
    add("streams_assessed", "Streams Assessed", streams_assessed,
        "Streams that pass the data, stability and normality gates.", "count(capability where status in capable, not_capable)", "stream", "count", None, cap, f_c)  # fmt: skip
    add("streams_capable", "Streams Capable", streams_capable,
        "Assessed streams with Cpk >= 1.33.", "count(capability where status = capable)", "stream", "count", True, cap, f_c)  # fmt: skip
    add("streams_provisional", "Streams Provisional", streams_provisional,
        "Streams with enough data that fail the stability or the normality gate: Pp and Ppk only, labelled provisional.",
        "count(capability where status in provisional_unstable, provisional_non_normal)", "stream", "count", False, cap, f_c,
        "Unstable streams need stabilization before any capability work.")  # fmt: skip
    add("capable_share", "Capable Share", capable_share,
        "Share of assessed streams that are capable.", "Streams Capable / Streams Assessed", "stream", "ratio", True, cap, f_c)  # fmt: skip
    add("stream_cpk", "Cpk", stream_cpk,
        "Within-subgroup capability index of the selected stream (one-sided: Cpu on the ln scale).",
        "min(USL - mean, mean - LSL) / (3 sigma_within)", "stream", "index", True, cap, f_c,
        "Shown only when exactly one assessed stream is selected; otherwise blank.")  # fmt: skip
    add("stream_ppk", "Ppk", stream_ppk,
        "Overall performance index of the selected stream.", "min(USL - mean, mean - LSL) / (3 sigma_overall)", "stream", "index", True, cap, f_c,
        "Shown when exactly one stream with enough data is selected; provisional unless the stream is assessed.")  # fmt: skip
    return reg


REGISTRY_KEYS = [k.key for k in build_registry()]


def compute_all(curated, **selection) -> dict[str, float]:
    sel = select(curated, **selection)
    return {k.key: k.compute(sel) for k in build_registry()}


def compute_monthly(curated, **selection) -> pd.DataFrame:
    c = prepare(curated)
    months = sorted(c["batch_quality"]["period_key"].unique())
    frame = pd.DataFrame({m: compute_all(c, month=int(m), **selection) for m in months}).T
    frame.index.name = "period_key"
    return frame


def compute_yearly(curated, **selection) -> pd.DataFrame:
    c = prepare(curated)
    years = sorted((c["batch_quality"]["period_key"] // 100).unique())
    frame = pd.DataFrame({y: compute_all(c, year=int(y), **selection) for y in years}).T
    frame.index.name = "year"
    return frame


def compute_by_machine(curated) -> pd.DataFrame:
    c = prepare(curated)
    rows = [
        {"machine_id": int(m), **compute_all(c, machine=int(m))}
        for m in sorted(c["batch_quality"]["machine_id"].unique())
    ]
    return pd.DataFrame(rows)


def compute_by_stream(curated) -> pd.DataFrame:
    c = prepare(curated)
    keys = (
        "subgroups_monitored",
        "stability_alerts",
        "stability_alert_rate",
        "stream_cpk",
        "stream_ppk",
    )
    rows = []
    for s in sorted(c["spc_stream"]["stream_id"]):
        sel = select(c, stream=int(s))
        rows.append(
            {"stream_id": int(s), **{k: build_registry().get(k).compute(sel) for k in keys}}
        )
    return pd.DataFrame(rows)


CATALOG_INTRO = """Every KPI is a count, a sum or a ratio of sums over the curated rows of the selection
(`batch_quality`, `defect_fact`, `calibration_fact`, `spc_point`, `attribute_point`, `capability`),
so a month, a machine or a product is always the sum of its parts. Control-chart rules, chart
selection and capability gates are in [kpi_definitions.md](kpi_definitions.md); the verification
tests are in `tests/unit/test_qual_kpis.py` (hand-computed fixtures) and
`tests/integration/test_qual_curated.py` (independent pandas rebuild of the curated layer from the
raw tables). A signal is a possible process change, not a defect; control limits are not
specification limits; capability is reported only where its assumptions hold."""


def render_catalog() -> str:
    return kpi_catalog_markdown(build_registry(), "SDL Quality: KPI catalog", CATALOG_INTRO)


__all__ = ["build_registry", "compute_all", "compute_monthly", "compute_yearly", "select"]
