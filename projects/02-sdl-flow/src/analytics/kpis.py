"""SDL Flow KPI registry: definitions and reference implementations.

Definitions are in docs/kpi_definitions.md and must not drift from this file. Every KPI is a
ratio of sums over the selected machine x day, order or line x day rows (never an average of
ratios). The Python values are the reference that the DAX measures must reproduce.

Selection: a calendar month (`year_month`, 'YYYY-MM'), optionally one line, one station type or
one machine. Order and WIP KPIs only exist at plant or line level; they are NaN for a station or
machine selection. Synthetic data only; results are not outcomes from a real plant.
"""

from __future__ import annotations

import pandas as pd

from sdl.analytics_core import KpiDefinition, KpiRegistry, safe_divide
from sdl.reporting_utils import kpi_catalog_markdown

NAN = float("nan")


def _ratio(n, d) -> float:
    return float(safe_divide(float(n), float(d)))


# ------------------------------------------------------------------------------ selection
def _month_of(series: pd.Series) -> pd.Series:
    return pd.to_datetime(series).dt.to_period("M").astype(str)


def select(
    curated: dict[str, pd.DataFrame],
    month: str | None = None,
    line: int | None = None,
    station: str | None = None,
    machine: int | None = None,
) -> dict[str, pd.DataFrame | None]:
    """Rows of each curated table that belong to the selection."""
    mp = curated["machine_period"]
    if month is not None:
        mp = mp[mp["year_month"] == month]
    if line is not None:
        mp = mp[mp["line_id"] == line]
    if station is not None:
        mp = mp[mp["station_type"] == station]
    if machine is not None:
        mp = mp[mp["machine_id"] == machine]
    sub_machine = station is not None or machine is not None
    of = curated.get("order_flow")
    ld = curated.get("line_day")
    sel_orders = sel_days = None
    if not sub_machine and of is not None and ld is not None:
        sel_days = ld if month is None else ld[ld["year_month"] == month]
        sel_orders = of
        if line is not None:
            sel_days = sel_days[sel_days["line_id"] == line]
            sel_orders = sel_orders[sel_orders["line_id"] == line]
    return {"mp": mp, "orders": sel_orders, "line_day": sel_days, "month": month}


def _completed(sel) -> pd.DataFrame:
    o = sel["orders"]
    o = o[o["status"] == "completed"]
    if sel["month"] is not None:
        o = o[_month_of(o["completed_ts"]) == sel["month"]]
    return o


def _due(sel) -> pd.DataFrame:
    o = sel["orders"]
    if sel["month"] is not None:
        o = o[_month_of(o["due_ts"]) == sel["month"]]
    return o


# ------------------------------------------------------------------------------ KPIs
def _s(sel, col) -> float:
    return float(sel["mp"][col].sum())


def availability(sel) -> float:
    return _ratio(_s(sel, "operating_min"), _s(sel, "ppt_min"))


def performance(sel) -> float:
    return min(1.0, _ratio(_s(sel, "ideal_min"), _s(sel, "operating_min")))


def quality(sel) -> float:
    """Ideal-time-weighted good share. Equals good/total for one product at one station; weighting
    by ideal time keeps Availability x Performance x Quality exactly equal to
    ideal time of good units / planned production time when products and stations are mixed."""
    return _ratio(_s(sel, "ideal_good_min"), _s(sel, "ideal_min"))


def oee(sel) -> float:
    return availability(sel) * performance(sel) * quality(sel)


def availability_equipment(sel) -> float:
    flow = _s(sel, "min_starved") + _s(sel, "min_blocked")
    return _ratio(_s(sel, "operating_min"), _s(sel, "ppt_min") - flow)


def oee_equipment(sel) -> float:
    return availability_equipment(sel) * performance(sel) * quality(sel)


def capacity_utilization(sel) -> float:
    return _ratio(_s(sel, "ideal_min"), _s(sel, "ppt_min"))


def scrap_rate(sel) -> float:
    return _ratio(_s(sel, "scrap_count"), _s(sel, "total_count"))


def mtbf_hours(sel) -> float:
    return _ratio(_s(sel, "operating_min") / 60.0, _s(sel, "failure_count"))


def mttr_minutes(sel) -> float:
    return _ratio(_s(sel, "failure_minutes"), _s(sel, "failure_count"))


def avg_setup_minutes(sel) -> float:
    return _ratio(_s(sel, "setup_min"), _s(sel, "setup_count"))


def _plant_order_kpi(sel, fn) -> float:
    return NAN if sel["orders"] is None else fn(sel)


def first_pass_yield(sel) -> float:
    def f(s):
        o = _completed(s)
        return _ratio(o["final_good"].sum(), o["planned_qty"].sum())

    return _plant_order_kpi(sel, f)


def lead_time_hours(sel) -> float:
    def f(s):
        o = _completed(s)
        return float(o["lead_time_hours"].mean()) if len(o) else NAN

    return _plant_order_kpi(sel, f)


def plan_adherence(sel) -> float:
    def f(s):
        o = _due(s)
        return _ratio(o["attained_qty"].sum(), o["planned_qty"].sum())

    return _plant_order_kpi(sel, f)


def on_time_rate(sel) -> float:
    def f(s):
        o = _due(s)
        return _ratio(o["on_time"].sum(), len(o))

    return _plant_order_kpi(sel, f)


def throughput_per_line_hour(sel) -> float:
    def f(s):
        d = s["line_day"]
        return _ratio(
            d["good_units_out"].sum(), d["line_id"].nunique() * d["date_key"].nunique() * 24.0
        )

    return _plant_order_kpi(sel, f)


def wip_units(sel) -> float:
    def f(s):
        d = s["line_day"]
        return _ratio(d["wip_units"].sum(), d["date_key"].nunique())

    return _plant_order_kpi(sel, f)


def build_registry() -> KpiRegistry:
    reg = KpiRegistry()
    K = KpiDefinition

    def add(
        key, name, definition, formula, grain, unit, better, folder, fn, filters="", behavior=""
    ):
        reg.register(
            K(key, name, definition, formula, grain, unit, better, folder, filters, behavior, fn)
        )

    mach = "machine x day (ratio of sums)"
    add("oee", "Overall Equipment Effectiveness",
        "Share of planned production time that produced good units at ideal speed.",
        "Availability x Performance x Quality = sum(ideal time of good units) / sum(planned production time)",
        mach, "ratio (0 to 1)", True, "OEE",
        oee, "Planned production time excludes breaks and planned maintenance. Starved and blocked time "
        "count as availability losses.",
        "Low at plant level mostly because machines wait (starved); compare Equipment OEE.")  # fmt: skip
    add("availability", "Availability",
        "Share of planned production time the machine was running (not set up, failed, stopped, starved or blocked).",
        "operating time / planned production time", mach, "ratio (0 to 1)", True, "OEE", availability)  # fmt: skip
    add("performance", "Performance",
        "Ideal processing time of everything produced over operating time; never above 1.",
        "min(1, sum(ideal cycle time x total count) / operating time)", mach, "ratio (0 to 1)", True,
        "OEE", performance, "", "Wear, shift and machine speed push it below 1.")  # fmt: skip
    add(
        "quality",
        "Quality (good share)",
        "Good share of what was processed, weighted by ideal processing time. No rework loop in model v1.",
        "sum(ideal time of good units) / sum(ideal time of all units); equals good / (good + scrap) for one product",
        mach,
        "ratio (0 to 1)",
        True,
        "OEE",
        quality,
    )
    add("oee_equipment", "Equipment OEE (excluding flow losses)",
        "OEE with starved and blocked time removed from planned production time: what the machines "
        "do when they are neither waiting for work nor held by a full buffer.",
        "operating time / (PPT - starved - blocked) x Performance x Quality", mach,
        "ratio (0 to 1)", True, "OEE", oee_equipment, "",
        "Companion to OEE, not a replacement: it hides the flow losses that reveal the bottleneck.")  # fmt: skip
    add("availability_equipment", "Equipment Availability (excluding flow losses)",
        "Availability with starved and blocked time removed from the denominator.",
        "operating time / (PPT - starved - blocked)", mach, "ratio (0 to 1)", True, "OEE",
        availability_equipment)  # fmt: skip
    add("capacity_utilization", "Capacity Utilization",
        "Ideal processing time of everything produced over planned production time. Equals Availability x Performance.",
        "sum(ideal cycle time x total count) / planned production time", mach, "ratio (0 to 1)",
        None, "Capacity", capacity_utilization, "",
        "Not loading, and not a bottleneck test by itself (see docs/model_card.md).")  # fmt: skip
    add("scrap_rate", "Scrap Rate", "Scrapped units over all units processed.",
        "scrap count / (good + scrap)", mach, "ratio (0 to 1)", False, "Quality", scrap_rate)  # fmt: skip
    add("mtbf_hours", "MTBF (operating hours per failure)",
        "Operating time per equipment failure. Failures only; minor stops, setups, starved and blocked do not count.",
        "operating hours / failure count", "machine x day (ratio of sums)", "hours", True,
        "Reliability", mtbf_hours, "", "Undefined (NaN) with zero failures, never infinite.")  # fmt: skip
    add("mttr_minutes", "MTTR (repair minutes per failure)",
        "Mean duration of equipment failures, from stop to restart.",
        "failure minutes / failure count", "failure", "minutes", False, "Reliability", mttr_minutes,
        "Failures booked on the day they start, with their full duration.")  # fmt: skip
    add("avg_setup_minutes", "Average Setup Time",
        "Mean changeover minutes per changeover (family change only).",
        "setup minutes / number of changeovers", "job", "minutes", False, "Flow", avg_setup_minutes,
        "Setup is booked on the day the job starts (excess over that day's work moves to the next day).")  # fmt: skip
    add("first_pass_yield", "First Pass Yield (order level)",
        "Good units leaving the last station over units released, for orders completed in the period. Equals the product of station quality.",
        "sum(final good) / sum(planned quantity)", "order", "ratio (0 to 1)", True, "Quality",
        first_pass_yield, "Plant or line only. Orders attributed to their completion month.")  # fmt: skip
    add("throughput_per_line_hour", "Throughput (good units per line-hour)",
        "Good units leaving the last station per scheduled line-hour.",
        "sum(good units out) / (lines x days x 24)", "line x day", "units per hour", True, "Flow",
        throughput_per_line_hour, "Plant or line only.")  # fmt: skip
    add("wip_units", "Work-in-Process",
        "Units released and not yet finished at day end, averaged over the days of the period (planned quantity of orders in the plant).",
        "sum(daily WIP units) / days", "line x day", "units", False, "Flow", wip_units,
        "Plant or line only. Plant value is the sum over lines of the daily average.")  # fmt: skip
    add("lead_time_hours", "Manufacturing Lead Time",
        "Hours from release to completion at the last station, for orders completed in the period.",
        "mean(completion - release)", "order", "hours", False, "Flow", lead_time_hours,
        "Plant or line only. Orders attributed to their completion month.")  # fmt: skip
    add("plan_adherence", "Production Plan Adherence",
        "Good quantity, capped at the planned quantity, over planned quantity, for orders due in the period.",
        "sum(min(good, planned)) / sum(planned)", "order", "ratio (0 to 1)", True, "Plan",
        plan_adherence, "Plant or line only. Orders attributed to their due month; in-process orders count as 0 good.")  # fmt: skip
    add("on_time_rate", "On-Time Order Rate",
        "Orders completed on or before the due date over orders due in the period.",
        "orders completed by due date / orders due", "order", "ratio (0 to 1)", True, "Plan",
        on_time_rate, "Plant or line only.")  # fmt: skip
    return reg


def compute_all(curated, **selection) -> dict[str, float]:
    sel = select(curated, **selection)
    return {k.key: k.compute(sel) for k in build_registry()}


def compute_monthly(curated, **selection) -> pd.DataFrame:
    """All KPIs for every month of the window (rows = 'YYYY-MM')."""
    months = sorted(curated["machine_period"]["year_month"].unique())
    return pd.DataFrame({m: compute_all(curated, month=m, **selection) for m in months}).T


def compute_by(curated, dim: str = "line") -> pd.DataFrame:
    """KPIs by month x one of: line, station, machine (long format for Power BI parity)."""
    col = {"line": "line_id", "station": "station_type", "machine": "machine_id"}
    mp = curated["machine_period"]
    rows = []
    for value in sorted(mp[col[dim]].unique()):
        frame = compute_monthly(curated, **{dim: value})
        rows.append(frame.assign(**{col[dim]: value}))
    out = pd.concat(rows)
    out.index.name = "year_month"
    return out.reset_index()


CATALOG_INTRO = (
    "Reference implementations are in `src/analytics/kpis.py`, tested against hand-computed "
    "fixtures. Definitions of time, losses and failures are in `kpi_definitions.md`. All KPIs are "
    "ratios of sums over the selected machine x day, order or line x day rows. Rates are "
    "fractions (0 to 1). Monthly attribution: machine KPIs by calendar day, failures by start "
    "day, quantities by the day a job ends, orders by completion month (lead time, yield) or due "
    "month (plan adherence, on-time)."
)


def render_catalog() -> str:
    return kpi_catalog_markdown(build_registry(), "SDL Flow: KPI catalog", CATALOG_INTRO)


if __name__ == "__main__":  # regenerate docs/kpi_catalog.md (a test fails if it drifts)
    from pathlib import Path

    out = Path(__file__).resolve().parents[2] / "docs" / "kpi_catalog.md"
    out.write_text(render_catalog(), encoding="utf-8")
    print(f"wrote {out}")


__all__ = ["build_registry", "compute_all", "compute_by", "compute_monthly", "select"]
