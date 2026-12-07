"""Build DAX queries that compare the Power BI measures with the Python reference values.

    python projects/02-sdl-flow/powerbi/validation/build_parity_query.py [--env demo]

Writes validation/parity_<group>_<env>.dax for five groups. Run each query against the open model
(DAX query view in Power BI Desktop, or the Power BI modeling tools). A query returns one row: the
number of reference rows and, for each measure, the largest absolute difference across all of them.
The reference CSVs are written to 6 decimals, so a difference up to about 5e-7 times the value is an
exact match. A value that is undefined (NaN) in Python must be blank in DAX; that counts as 0 when
it is and as 1 when it is not.

Groups: plant (17 KPIs x month), line (KPIs x line x month), station (KPIs x station x month),
flow (utilization, starved and blocked share, flow score, queue wait x line x station x month or
whole window), loss (loss minutes by category, whole window).
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SENTINEL = -999  # stands for NaN inside the DAX DATATABLE

KPIS = [  # (python key, DAX measure)
    ("oee", "OEE"),
    ("availability", "Availability"),
    ("performance", "Performance"),
    ("quality", "Quality"),
    ("oee_equipment", "Equipment OEE"),
    ("availability_equipment", "Equipment Availability"),
    ("capacity_utilization", "Capacity Utilization"),
    ("scrap_rate", "Scrap Rate"),
    ("mtbf_hours", "MTBF (h)"),
    ("mttr_minutes", "MTTR (min)"),
    ("avg_setup_minutes", "Avg Setup (min)"),
    ("first_pass_yield", "First Pass Yield"),
    ("throughput_per_line_hour", "Throughput per Line-Hour"),
    ("wip_units", "WIP (units)"),
    ("lead_time_hours", "Lead Time (h)"),
    ("plan_adherence", "Plan Adherence"),
    ("on_time_rate", "On-Time Rate"),
]
FLOW = [
    ("utilization", "Utilization"),
    ("starved_share", "Starved Share"),
    ("blocked_share", "Blocked Share"),
    ("flow_score", "Flow Score"),
    ("queue_wait_hours", "Avg Queue Wait (h)"),
]
LOSSES = {  # loss_pareto index -> Loss[Loss]
    "starved": "Starved",
    "blocked": "Blocked",
    "equipment_failure": "Equipment failure",
    "minor_stop": "Minor stops",
    "setup": "Setup",
    "speed": "Speed loss",
    "scrap": "Scrap",
}
# context filters, evaluated per reference row (reference columns are prefixed r_ because a bare
# [line] or [station] would resolve to the model columns Line[Line] and Machine[Station]).
# "ALL" (or 0) leaves the column unfiltered
FILTERS = {
    "ym": "FILTER ( ALL ( 'Date'[Year-Month] ), [r_ym] = \"ALL\" || 'Date'[Year-Month] = [r_ym] )",
    "line": "FILTER ( ALL ( Line[Line Id] ), [r_line] = 0 || Line[Line Id] = [r_line] )",
    "station": (
        'FILTER ( ALL ( Machine[Station] ), [r_station] = "ALL" || Machine[Station] = [r_station] )'
    ),
    "loss": "FILTER ( ALL ( Loss[Loss] ), Loss[Loss] = [r_loss] )",
}
NO_NAN = {"loss_minutes"}


def _num(s: str) -> float:
    return SENTINEL if s.strip().lower() in ("", "nan") else float(s)


def _lit(col: str, v) -> str:
    return str(int(v)) if col == "line" else '"' + str(v) + '"'


def build_query(ctx: list[str], measures: list[tuple[str, str]], rows: list[dict]) -> str:
    """rows: dicts holding each context column and each reference key."""
    types = {c: ("INTEGER" if c == "line" else "STRING") for c in ctx}
    cols = ", ".join(
        [f'"r_{c}", {types[c]}' for c in ctx] + [f'"{k}", DOUBLE' for k, _ in measures]
    )
    data = []
    for r in rows:
        vals = [_lit(c, r[c]) for c in ctx] + [repr(_num(str(r[k]))) for k, _ in measures]
        data.append("    { " + ", ".join(vals) + " }")
    filt = ",\n        ".join(FILTERS[c] for c in ctx)
    add = ",\n".join(
        f'    "m_{k}", CALCULATE ( [{name}],\n        {filt}\n    )' for k, name in measures
    )
    diffs = ",\n".join(
        f'    "maxdiff_{k}", MAXX ( T, IF ( [{k}] = {SENTINEL}, '
        f"IF ( ISBLANK ( [m_{k}] ), 0, 1 ), ABS ( [m_{k}] - [{k}] ) ) )"
        for k, _ in measures
    )
    return (
        "EVALUATE\n"
        f"VAR Ref = DATATABLE ( {cols}, {{\n" + ",\n".join(data) + "\n} )\n"
        f"VAR T = ADDCOLUMNS (\n    Ref,\n{add}\n)\n"
        f'RETURN\nROW (\n    "rows", COUNTROWS ( T ),\n{diffs}\n)\n'
    )


def _read(path: Path) -> list[dict]:
    return list(csv.DictReader(path.open(encoding="utf-8")))


def groups(env: str) -> dict[str, str]:
    q = PROJECT / "reports" / "quality"
    plant = [{"ym": r["year_month"], **r} for r in _read(q / f"kpi_monthly_{env}.csv")]
    by_line = [
        {"ym": r["year_month"], "line": int(r["line_id"]), **r}
        for r in _read(q / f"kpi_monthly_by_line_{env}.csv")
    ]
    by_station = [
        {"ym": r["year_month"], "station": r["station_type"], **r}
        for r in _read(q / f"kpi_monthly_by_station_{env}.csv")
    ]
    flow = [
        {"ym": r["year_month"], "line": int(r["line_id"]), "station": r["station_type"], **r}
        for r in _read(q / f"station_flow_{env}.csv")
    ]
    pareto = _read(PROJECT / "reports" / "evaluation" / f"loss_pareto_{env}.csv")
    loss = [{"loss": LOSSES[r[""]], "loss_minutes": r["minutes"]} for r in pareto]
    return {
        "plant": build_query(["ym"], KPIS, plant),
        "line": build_query(["ym", "line"], KPIS, by_line),
        "station": build_query(["ym", "station"], KPIS, by_station),
        "flow": build_query(["ym", "line", "station"], FLOW, flow),
        "loss": build_query(["loss"], [("loss_minutes", "Loss Minutes")], loss),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="demo")
    args = ap.parse_args()
    for name, text in groups(args.env).items():
        out = HERE / f"parity_{name}_{args.env}.dax"
        out.write_text(text, encoding="utf-8", newline="\n")
        print(f"wrote {out.name}")


if __name__ == "__main__":
    main()
