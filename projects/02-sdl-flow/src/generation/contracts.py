"""Executable data contracts for SDL Flow, mirroring docs/data_dictionary.md."""

from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.data_quality import (
    CheckResult,
    ForeignKey,
    QualityReport,
    RangeRule,
    TableContract,
    check_reconciliation,
    validate_dataset,
)

STATIONS = ("CUT", "MACHINE", "ASSEMBLE", "TEST", "PACK")
CATEGORIES = (
    "equipment_failure",
    "minor_stop",
    "planned_maintenance",
    "break",
    "starved",
    "blocked",
)
PLANNED = ("planned_maintenance", "break")

CONTRACTS: list[TableContract] = [
    TableContract("dim_calendar", ("date_key",)),
    TableContract("dim_shift", ("shift_id",), required=("shift_name", "hours")),
    TableContract("dim_production_line", ("line_id",), required=("line_name",)),
    TableContract(
        "dim_work_center",
        ("work_center_id",),
        required=("line_id", "station_type", "flow_position", "operators_per_shift"),
        foreign_keys=(ForeignKey("line_id", "dim_production_line", "line_id"),),
        ranges=(RangeRule("operators_per_shift", minimum=1), RangeRule("buffer_capacity_jobs", 1)),
        allowed={"station_type": STATIONS},
    ),
    TableContract(
        "dim_machine",
        ("machine_id",),
        required=("work_center_id", "nominal_cycle_factor", "preventive_interval_hours"),
        foreign_keys=(ForeignKey("work_center_id", "dim_work_center", "work_center_id"),),
        ranges=(RangeRule("nominal_cycle_factor", minimum=1.0),),
    ),
    TableContract("dim_routing", ("routing_id",), required=("n_steps",)),
    TableContract(
        "dim_routing_step",
        ("routing_id", "step_seq"),
        required=("station_type",),
        foreign_keys=(ForeignKey("routing_id", "dim_routing", "routing_id"),),
        allowed={"station_type": STATIONS},
    ),
    TableContract(
        "dim_product",
        ("product_id",),
        required=("product_name", "family_code", "routing_id", "standard_batch_units"),
        foreign_keys=(ForeignKey("routing_id", "dim_routing", "routing_id"),),
        ranges=(RangeRule("ideal_ct_multiplier", minimum=0.01),),
    ),
    TableContract(
        "production_order",
        ("order_id",),
        required=("product_id", "line_id", "release_ts", "due_ts", "planned_qty", "status"),
        foreign_keys=(
            ForeignKey("product_id", "dim_product", "product_id"),
            ForeignKey("line_id", "dim_production_line", "line_id"),
        ),
        ranges=(RangeRule("planned_qty", minimum=1),),
        chronological=(("release_ts", "due_ts"), ("release_ts", "completed_ts")),
        allowed={"status": ("completed", "in_process")},
    ),
    TableContract(
        "production_event",
        ("event_id",),
        required=("order_id", "step_seq", "machine_id", "shift_id", "start_ts", "end_ts", "qty_in"),
        foreign_keys=(
            ForeignKey("order_id", "production_order", "order_id"),
            ForeignKey("machine_id", "dim_machine", "machine_id"),
            ForeignKey("shift_id", "dim_shift", "shift_id"),
        ),
        ranges=(
            RangeRule("qty_in", minimum=1),
            RangeRule("qty_good", minimum=0),
            RangeRule("qty_scrap", minimum=0),
            RangeRule("setup_minutes", minimum=0),
            RangeRule("run_minutes", minimum=0),
            RangeRule("interruption_minutes", minimum=0),
        ),
        chronological=(("ready_ts", "start_ts"), ("start_ts", "end_ts")),
    ),
    TableContract(
        "downtime_event",
        ("downtime_id",),
        required=("machine_id", "start_ts", "end_ts", "category", "is_planned"),
        foreign_keys=(ForeignKey("machine_id", "dim_machine", "machine_id"),),
        ranges=(RangeRule("duration_minutes", minimum=0),),
        chronological=(("start_ts", "end_ts"),),
        allowed={"category": CATEGORIES},
    ),
    TableContract(
        "maintenance_event",
        ("maintenance_id",),
        required=("machine_id", "type", "start_ts", "end_ts"),
        foreign_keys=(
            ForeignKey("machine_id", "dim_machine", "machine_id"),
            ForeignKey("downtime_id", "downtime_event", "downtime_id", allow_null=True),
        ),
        chronological=(("start_ts", "end_ts"),),
        allowed={"type": ("preventive", "corrective")},
    ),
    TableContract(
        "quality_inspection",
        ("inspection_id",),
        required=("event_id", "inspected_qty", "defect_qty"),
        foreign_keys=(ForeignKey("event_id", "production_event", "event_id"),),
        ranges=(RangeRule("inspected_qty", minimum=1), RangeRule("defect_qty", minimum=0)),
    ),
]


def _result(name: str, table: str, bad: int, ok_msg: str, bad_msg: str, **details) -> CheckResult:
    return CheckResult(
        name,
        table,
        bad == 0,
        ok_msg if bad == 0 else f"{bad} {bad_msg}",
        details={"violations": bad, **details},
    )


def reconciliation_checks(
    tables: dict[str, pd.DataFrame], process: dict | None = None
) -> list[CheckResult]:
    """Cross-table physical and flow rules that single-table contracts cannot express."""
    out: list[CheckResult] = []
    pe = tables["production_event"].sort_values(["order_id", "step_seq"])
    done = pe[pe["is_complete"]]
    machines = tables["dim_machine"].merge(tables["dim_work_center"], on="work_center_id")
    st = machines.set_index("machine_id")["station_type"]
    pe_line = pe.merge(
        tables["production_order"][["order_id", "line_id", "product_id"]], on="order_id"
    )

    # 1. quantity balance inside an event
    bad = int((done["qty_good"] + done["qty_scrap"] != done["qty_in"]).sum())
    out.append(
        _result(
            "qty_balance",
            "production_event",
            bad,
            "good + scrap = quantity in",
            "events where good + scrap differs from quantity in",
        )
    )

    # 2. station-to-station reconciliation: qty_in(step n+1) = qty_good(step n)
    nxt = pe.groupby("order_id").shift(-1)
    both = pe["is_complete"] & nxt["step_seq"].notna()
    bad = int((nxt.loc[both, "qty_in"] != pe.loc[both, "qty_good"]).sum())
    out.append(
        _result(
            "station_reconciliation",
            "production_event",
            bad,
            "quantity in of each step equals good quantity of the previous step",
            "steps whose quantity in differs from the previous step's good quantity",
        )
    )
    first = pe[pe["step_seq"] == 1].merge(tables["production_order"], on="order_id")
    bad = int((first["qty_in"] != first["planned_qty"]).sum())
    out.append(
        _result(
            "release_quantity",
            "production_event",
            bad,
            "first step receives the planned quantity",
            "orders whose first step differs from planned quantity",
        )
    )

    # 3. routing validity: each order's station sequence is a prefix of its routing
    prod = tables["dim_product"].set_index("product_id")["routing_id"]
    rsteps = tables["dim_routing_step"].sort_values(["routing_id", "step_seq"])
    route = rsteps.groupby("routing_id")["station_type"].apply(tuple).to_dict()
    pe_line = pe_line.assign(station=pe_line["machine_id"].map(st))
    seqs = pe_line.groupby("order_id").agg(
        stations=("station", tuple), steps=("step_seq", tuple), product=("product_id", "first")
    )
    bad = 0
    for stations, steps, product in zip(
        seqs["stations"], seqs["steps"], seqs["product"], strict=True
    ):
        expect = route[prod[product]]
        if stations != expect[: len(stations)] or steps != tuple(range(1, len(steps) + 1)):
            bad += 1
    out.append(
        _result(
            "routing_valid",
            "production_event",
            bad,
            "every order follows its routing in order",
            "orders that do not follow their routing",
        )
    )

    # 4. line eligibility and machines on the order's line
    mline = machines.set_index("machine_id")["line_id"]
    bad = int((pe_line["machine_id"].map(mline) != pe_line["line_id"]).sum())
    out.append(
        _result(
            "machine_on_order_line",
            "production_event",
            bad,
            "events run on machines of the order's line",
            "events on a machine of another line",
        )
    )

    # 5. physical plausibility
    bad = int((pe.groupby("order_id")["end_ts"].shift(1) > pe["start_ts"]).sum())
    out.append(
        _result(
            "step_chronology",
            "production_event",
            bad,
            "a step never starts before the previous step ends",
            "steps that start before the previous step ends",
        )
    )
    ev = pe.sort_values(["machine_id", "start_ts"])
    bad = int((ev.groupby("machine_id")["end_ts"].shift(1) > ev["start_ts"]).sum())
    out.append(
        _result(
            "machine_no_overlap",
            "production_event",
            bad,
            "no machine runs two jobs at once",
            "overlapping jobs on one machine",
        )
    )
    span = (pe["end_ts"] - pe["start_ts"]).dt.total_seconds() / 60.0
    gap = (span - pe["setup_minutes"] - pe["run_minutes"] - pe["interruption_minutes"]).abs()
    bad = int((gap > 1e-3).sum())
    out.append(
        _result(
            "job_time_partition",
            "production_event",
            bad,
            "job span = setup + run + interruptions",
            "jobs whose span is not setup + run + interruptions",
        )
    )
    ideal_min = done["ideal_cycle_seconds"] * done["qty_in"] / 60.0
    bad = int((done["run_minutes"] < ideal_min * (1 - 1e-9)).sum())
    out.append(
        _result(
            "performance_not_above_one",
            "production_event",
            bad,
            "no job runs faster than its ideal cycle time",
            "jobs faster than the ideal cycle time",
        )
    )
    bad = int(
        (
            tables["quality_inspection"]["defect_qty"]
            > tables["quality_inspection"]["inspected_qty"]
        ).sum()
    )
    out.append(
        _result(
            "defects_within_inspected",
            "quality_inspection",
            bad,
            "defects never exceed inspected quantity",
            "inspections with more defects than inspected units",
        )
    )

    # 6. downtime: category/planned flag agree, timeline partition per machine
    dt = tables["downtime_event"]
    bad = int((dt["is_planned"] != dt["category"].isin(PLANNED)).sum())
    out.append(
        _result(
            "planned_flag",
            "downtime_event",
            bad,
            "is_planned agrees with category",
            "downtime rows whose is_planned disagrees with the category",
        )
    )
    flow_machine = dt.assign(station=dt["machine_id"].map(st))
    bad = int(
        (
            (flow_machine["category"].isin(["starved", "blocked"]))
            & flow_machine["cause_code"].notna()
        ).sum()
    )
    out.append(
        _result(
            "flow_loss_has_no_equipment_cause",
            "downtime_event",
            bad,
            "starved and blocked rows carry no equipment cause code",
            "flow-loss rows with an equipment cause code",
        )
    )
    d = dt.sort_values(["machine_id", "start_ts"])
    bad = int(
        (
            d.groupby("machine_id")["end_ts"].shift(1)
            > d["start_ts"] + pd.Timedelta(microseconds=1)
        ).sum()
    )
    out.append(
        _result(
            "downtime_no_overlap",
            "downtime_event",
            bad,
            "downtime rows of a machine never overlap",
            "overlapping downtime rows on one machine",
        )
    )
    horizon_min = None
    cal = tables["dim_calendar"]
    horizon_min = len(cal) * 1440.0
    per = pd.concat(
        [
            pe.groupby("machine_id")[["setup_minutes", "run_minutes"]]
            .sum()
            .sum(axis=1)
            .rename("work"),
            dt.groupby("machine_id")["duration_minutes"].sum().rename("down"),
        ],
        axis=1,
    ).fillna(0.0)
    # interruptions are downtime rows inside a job, so they are counted once, in `down`
    total = per["work"] + per["down"]
    worst = float((total - horizon_min).abs().max())
    out.append(
        CheckResult(
            "machine_time_partition",
            "downtime_event",
            worst <= 0.5,
            "setup + run + downtime = scheduled time for every machine"
            if worst <= 0.5
            else f"a machine's time is off by {worst:.2f} min",
            details={"max_abs_gap_minutes": worst, "scheduled_minutes": horizon_min},
        )
    )
    # 7. maintenance and downtime link
    mt = tables["maintenance_event"]
    link = mt.merge(dt, on="downtime_id", suffixes=("", "_dt"))
    want = np.where(link["type"] == "preventive", "planned_maintenance", "equipment_failure")
    bad = int((link["category"] != want).sum()) + int(len(mt) - len(link))
    out.append(
        _result(
            "maintenance_links_downtime",
            "maintenance_event",
            bad,
            "preventive events link to planned maintenance and corrective ones to failures",
            "maintenance rows linked to the wrong downtime",
        )
    )
    fail = int((dt["category"] == "equipment_failure").sum())
    corr = int((mt["type"] == "corrective").sum())
    out.append(
        check_reconciliation(
            "maintenance_event", "corrective maintenance vs failures", corr, fail, 0
        )
    )
    return out


def curated_checks(
    tables: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame]
) -> list[CheckResult]:
    """The curated layer must reproduce the raw facts exactly (no minute or unit lost in SQL)."""
    mp, of, ld = curated["machine_period"], curated["order_flow"], curated["line_day"]
    pe, dt, po = tables["production_event"], tables["downtime_event"], tables["production_order"]
    out = [
        check_reconciliation(
            "machine_period",
            "run minutes vs production events",
            mp["operating_min"].sum(),
            pe["run_minutes"].sum(),
            0.01,
        ),
        check_reconciliation(
            "machine_period",
            "setup minutes vs production events",
            mp["setup_min"].sum(),
            pe["setup_minutes"].sum(),
            1.0,
        ),
        check_reconciliation(
            "machine_period",
            "good units vs production events",
            mp["good_count"].sum(),
            pe["qty_good"].sum(),
            0,
        ),
        check_reconciliation(
            "machine_period",
            "scrap units vs production events",
            mp["scrap_count"].sum(),
            pe["qty_scrap"].sum(),
            0,
        ),
        check_reconciliation(
            "machine_period",
            "failures vs downtime rows",
            mp["failure_count"].sum(),
            (dt["category"] == "equipment_failure").sum(),
            0,
        ),
        check_reconciliation(
            "machine_period",
            "scheduled minutes vs calendar",
            mp["scheduled_min"].sum(),
            len(tables["dim_calendar"]) * 1440.0 * tables["dim_machine"].shape[0],
            0.01,
        ),
        check_reconciliation("order_flow", "orders vs production_order", len(of), len(po), 0),
        check_reconciliation(
            "line_day",
            "units out vs order_flow",
            ld["good_units_out"].sum(),
            of["final_good"].sum(),
            0,
        ),
    ]
    out.append(
        _result(
            "operating_time_not_negative",
            "machine_period",
            int((mp["operating_min"] < -1e-6).sum()),
            "no machine-day has negative run time",
            "machine-days with negative run time",
        )
    )
    out.append(
        _result(
            "planned_time_positive",
            "machine_period",
            int((mp["ppt_min"] <= 0).sum()),
            "planned production time is positive everywhere",
            "machine-days without planned production time",
        )
    )
    out.append(
        _result(
            "wip_not_negative",
            "line_day",
            int((ld["wip_units"] < 0).sum()),
            "work in process is never negative",
            "line-days with negative WIP",
        )
    )
    return out


def validate_flow_dataset(
    tables: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame] | None = None
) -> QualityReport:
    present = [c for c in CONTRACTS if c.name in tables]
    report = validate_dataset(present, tables, project="02-sdl-flow")
    report.extend(reconciliation_checks(tables))
    if curated is not None:
        report.extend(curated_checks(tables, curated))
    return report
