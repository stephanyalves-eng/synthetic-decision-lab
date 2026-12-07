"""Executable data contracts for SDL Control, mirroring docs/data_dictionary.md."""

from __future__ import annotations

import numpy as np
import pandas as pd

from sdl.data_quality import (
    CheckResult,
    ForeignKey,
    QualityReport,
    RangeRule,
    TableContract,
    validate_dataset,
)
from sdl.data_quality.report import WARNING

MODES = ("road", "ocean", "air")
EVENT_TYPES = ("departed", "arrived", "delay", "customs_hold", "damage", "reroute")
MOVES = ("opening", "receipt", "issue_first_pass", "issue_backorder", "adjustment")

CONTRACTS: list[TableContract] = [
    TableContract("dim_calendar", ("date_key",)),
    TableContract("dim_warehouse", ("warehouse_id",), required=("warehouse_name", "demand_share")),
    TableContract(
        "dim_supplier",
        ("supplier_id",),
        required=("supplier_name", "promised_lead_days", "shipping_mode"),
        ranges=(RangeRule("promised_lead_days", minimum=1),),
        allowed={"shipping_mode": MODES, "supplier_size": ("small", "medium", "large")},
    ),
    TableContract(
        "dim_sku",
        ("sku_id",),
        required=("sku_name", "category", "abc_class", "unit_cost", "primary_supplier_id"),
        foreign_keys=(ForeignKey("primary_supplier_id", "dim_supplier", "supplier_id"),),
        ranges=(RangeRule("unit_cost", minimum=0.01), RangeRule("unit_price", minimum=0.01)),
        allowed={"abc_class": ("A", "B", "C")},
    ),
    TableContract(
        "dim_sku_dc",
        ("sku_id", "warehouse_id"),
        foreign_keys=(
            ForeignKey("sku_id", "dim_sku", "sku_id"),
            ForeignKey("warehouse_id", "dim_warehouse", "warehouse_id"),
        ),
        ranges=(
            RangeRule("reorder_point_days", minimum=0),
            RangeRule("safety_stock_days", minimum=0),
        ),
    ),
    TableContract(
        "purchase_order",
        ("po_id",),
        required=(
            "supplier_id",
            "warehouse_id",
            "po_date",
            "promised_date",
            "status",
            "line_count",
        ),
        foreign_keys=(
            ForeignKey("supplier_id", "dim_supplier", "supplier_id"),
            ForeignKey("warehouse_id", "dim_warehouse", "warehouse_id"),
        ),
        ranges=(RangeRule("line_count", minimum=1),),
        chronological=(("po_date", "promised_date"),),
        allowed={"status": ("received", "partially_received", "open")},
    ),
    TableContract(
        "purchase_order_line",
        ("po_id", "line_no"),
        required=("sku_id", "ordered_qty", "promised_date", "received_qty"),
        foreign_keys=(
            ForeignKey("po_id", "purchase_order", "po_id"),
            ForeignKey("sku_id", "dim_sku", "sku_id"),
        ),
        ranges=(RangeRule("ordered_qty", minimum=1), RangeRule("received_qty", minimum=0)),
    ),
    TableContract(
        "shipment",
        ("shipment_id",),
        required=("po_id", "carrier_mode", "ready_date", "planned_transit_days"),
        foreign_keys=(ForeignKey("po_id", "purchase_order", "po_id"),),
        ranges=(RangeRule("planned_transit_days", minimum=1), RangeRule("dock_lag_days", 0, 1)),
        chronological=(("ready_date", "departure_date"), ("departure_date", "arrival_date")),
        allowed={"carrier_mode": MODES},
    ),
    TableContract(
        "shipment_event",
        ("event_id",),
        required=("shipment_id", "event_type", "event_date"),
        foreign_keys=(ForeignKey("shipment_id", "shipment", "shipment_id"),),
        allowed={"event_type": EVENT_TYPES},
    ),
    TableContract(
        "sales_order",
        ("sales_order_id",),
        required=("warehouse_id", "order_date", "customer_segment", "line_count"),
        foreign_keys=(ForeignKey("warehouse_id", "dim_warehouse", "warehouse_id"),),
        ranges=(RangeRule("line_count", minimum=1),),
        allowed={"customer_segment": ("retail", "wholesale", "online")},
    ),
    TableContract(
        "sales_order_line",
        ("sales_order_id", "line_no"),
        required=("sku_id", "ordered_qty", "requested_date", "filled_qty_first_pass"),
        foreign_keys=(
            ForeignKey("sales_order_id", "sales_order", "sales_order_id"),
            ForeignKey("sku_id", "dim_sku", "sku_id"),
        ),
        ranges=(
            RangeRule("ordered_qty", minimum=1),
            RangeRule("filled_qty_first_pass", minimum=0),
            RangeRule("backordered_qty", minimum=0),
            RangeRule("cancelled_qty", minimum=0),
            RangeRule("cleared_backorder_qty", minimum=0),
        ),
        chronological=(("requested_date", "backorder_cleared_date"),),
    ),
    TableContract(
        "inventory_ledger",
        ("movement_id",),
        required=("sku_id", "warehouse_id", "movement_date", "movement_type", "qty"),
        foreign_keys=(
            ForeignKey("sku_id", "dim_sku", "sku_id"),
            ForeignKey("warehouse_id", "dim_warehouse", "warehouse_id"),
        ),
        allowed={"movement_type": MOVES},
    ),
    TableContract(
        "inventory_snapshot",
        ("sku_id", "warehouse_id", "week_key"),
        required=("snapshot_date", "on_hand_qty", "on_order_qty", "backorder_qty"),
        foreign_keys=(ForeignKey("sku_id", "dim_sku", "sku_id"),),
        ranges=(
            RangeRule("on_hand_qty", minimum=0),
            RangeRule("on_order_qty", minimum=0),
            RangeRule("backorder_qty", minimum=0),
        ),
    ),
    TableContract(
        "demand_history",
        ("sku_id", "warehouse_id", "week_key"),
        required=("ordered_qty", "filled_qty_first_pass", "stockout_days"),
        foreign_keys=(ForeignKey("sku_id", "dim_sku", "sku_id"),),
        ranges=(RangeRule("ordered_qty", minimum=0), RangeRule("stockout_days", 0, 7)),
    ),
]


def _res(name: str, table: str, bad: int, ok: str, bad_msg: str, **details) -> CheckResult:
    return CheckResult(
        name,
        table,
        bad == 0,
        ok if bad == 0 else f"{bad} {bad_msg}",
        details={"violations": bad, **details},
    )


def _day_index(dates: pd.Series, start: pd.Timestamp) -> np.ndarray:
    return (pd.to_datetime(dates) - start).dt.days.to_numpy()


def reconciliation_checks(
    t: dict[str, pd.DataFrame], raw: dict, start: pd.Timestamp, end: pd.Timestamp
) -> list[CheckResult]:
    """Cross-table rules that single-table contracts cannot express."""
    out: list[CheckResult] = []
    po, pol, sh, ev = (
        t["purchase_order"],
        t["purchase_order_line"],
        t["shipment"],
        t["shipment_event"],
    )
    so, sol = t["sales_order"], t["sales_order_line"]
    led, snap, dh = t["inventory_ledger"], t["inventory_snapshot"], t["demand_history"]
    n_days = (end - start).days + 1

    # 1. order lines aggregate into orders
    cnt = pol.groupby("po_id").size().reindex(po["po_id"]).to_numpy()
    out.append(
        _res(
            "po_line_count",
            "purchase_order",
            int((cnt != po["line_count"].to_numpy()).sum()),
            "line_count equals the number of lines of every PO",
            "POs whose line_count differs from their lines",
        )
    )
    m = pol.merge(po[["po_id", "promised_date"]], on="po_id", suffixes=("", "_po"))
    out.append(
        _res(
            "po_line_promised_date",
            "purchase_order_line",
            int((m["promised_date"] != m["promised_date_po"]).sum()),
            "every line carries its PO's promised date",
            "lines with another promised date than their PO",
        )
    )
    cnt = sol.groupby("sales_order_id").size().reindex(so["sales_order_id"]).to_numpy()
    out.append(
        _res(
            "sales_line_count",
            "sales_order",
            int((cnt != so["line_count"].to_numpy()).sum()),
            "line_count equals the number of lines of every sales order",
            "sales orders whose line_count differs from their lines",
        )
    )

    # 2. receipts vs shipments
    m = pol.merge(sh[["po_id", "arrival_date", "dock_lag_days"]], on="po_id")
    rec = m["received_date"].notna()
    out.append(
        _res(
            "received_iff_quantity",
            "purchase_order_line",
            int((rec != (m["received_qty"] > 0)).sum()),
            "a line has a received date exactly when it received quantity",
            "lines where received date and received quantity disagree",
        )
    )
    exp = m["arrival_date"] + pd.to_timedelta(m["dock_lag_days"], unit="D")
    bad = int((rec & (m["received_date"] != exp)).sum())
    out.append(
        _res(
            "received_after_arrival",
            "purchase_order_line",
            bad,
            "received date = arrival date + dock lag",
            "lines whose received date is not arrival + dock lag",
        )
    )
    window_end_open = m["arrival_date"].isna() & rec
    out.append(
        _res(
            "no_receipt_without_arrival",
            "purchase_order_line",
            int(window_end_open.sum()),
            "no line is received before its shipment arrived",
            "lines received without an arrival",
        )
    )
    got = (
        pol.groupby("po_id")["received_date"]
        .apply(lambda s: s.notna().all())
        .reindex(po["po_id"])
        .to_numpy()
    )
    full = (
        (pol["received_qty"] >= pol["ordered_qty"])
        .groupby(pol["po_id"])
        .all()
        .reindex(po["po_id"])
        .to_numpy()
    )
    want = np.where(~got, "open", np.where(full, "received", "partially_received"))
    out.append(
        _res(
            "po_status",
            "purchase_order",
            int((want != po["status"].to_numpy()).sum()),
            "PO status follows its lines",
            "POs whose status disagrees with their lines",
        )
    )

    # 3. shipments and events
    d = sh["departure_date"]
    bad = int(
        (
            sh["planned_arrival_date"] != d + pd.to_timedelta(sh["planned_transit_days"], unit="D")
        ).sum()
    ) - int(d.isna().sum())
    out.append(
        _res(
            "planned_arrival",
            "shipment",
            max(bad, 0),
            "planned arrival = departure + planned transit",
            "shipments with a wrong planned arrival",
        )
    )
    k = (
        ev.groupby(["shipment_id", "event_type"])
        .size()
        .unstack(fill_value=0)
        .reindex(sh["shipment_id"])
        .fillna(0)
    )
    for col in ("departed", "arrived", "delay", "customs_hold", "damage", "reroute"):
        if col not in k:
            k[col] = 0
    dep_bad = int(((k["departed"] > 0).to_numpy() != sh["departure_date"].notna().to_numpy()).sum())
    arr_bad = int(((k["arrived"] > 0).to_numpy() != sh["arrival_date"].notna().to_numpy()).sum())
    out.append(
        _res(
            "departed_event",
            "shipment_event",
            dep_bad,
            "a departed event exists exactly when the shipment departed",
            "shipments whose departed event disagrees with departure_date",
        )
    )
    out.append(
        _res(
            "arrived_event",
            "shipment_event",
            arr_bad,
            "an arrived event exists exactly when the shipment arrived",
            "shipments whose arrived event disagrees with arrival_date",
        )
    )
    delay = (sh["arrival_date"] - sh["planned_arrival_date"]).dt.days
    want_delay = (delay > 1).fillna(False).to_numpy()
    out.append(
        _res(
            "delay_event_exact",
            "shipment_event",
            int(((k["delay"] > 0).to_numpy() != want_delay).sum()),
            "delay events exist exactly for shipments more than 1 day late",
            "shipments whose delay event disagrees with the delay",
        )
    )
    x = ev.merge(sh[["shipment_id", "departure_date", "arrival_date"]], on="shipment_id")
    inside = (x["event_date"] >= x["departure_date"]) & (
        x["arrival_date"].isna() | (x["event_date"] <= x["arrival_date"])
    )
    bad = int((~inside & (x["event_type"] != "departed")).sum())
    out.append(
        _res(
            "event_within_transit",
            "shipment_event",
            bad,
            "exception events fall between departure and arrival",
            "events outside the transit window",
        )
    )

    # 4. sales lines: fill + backorder + cancelled identity
    bal = sol["filled_qty_first_pass"] + sol["backordered_qty"] + sol["cancelled_qty"]
    out.append(
        _res(
            "fill_backorder_cancel_identity",
            "sales_order_line",
            int((bal != sol["ordered_qty"]).sum()),
            "filled + backordered + cancelled = ordered on every line",
            "lines where filled + backordered + cancelled differs from ordered",
        )
    )
    out.append(
        _res(
            "cleared_within_backordered",
            "sales_order_line",
            int((sol["cleared_backorder_qty"] > sol["backordered_qty"]).sum()),
            "cleared backorder never exceeds backordered quantity",
            "lines clearing more than they backordered",
        )
    )
    closed = sol["cleared_backorder_qty"] == sol["backordered_qty"]
    want_date = closed & (sol["backordered_qty"] > 0)
    out.append(
        _res(
            "backorder_clearance_date",
            "sales_order_line",
            int((sol["backorder_cleared_date"].notna() != want_date).sum()),
            "a clearance date exists exactly for fully cleared backorders",
            "lines whose clearance date disagrees with their quantities",
        )
    )

    # 5. demand history = weekly sum of sales lines
    w = sol.assign(week_key=_iso_week(sol["requested_date"])).merge(
        t["dim_sku_dc"][["sku_id", "warehouse_id"]], on="sku_id"
    )
    agg = (
        w.groupby(["sku_id", "warehouse_id", "week_key"])[["ordered_qty", "filled_qty_first_pass"]]
        .sum()
        .reset_index()
    )
    mm = dh.merge(
        agg,
        on=["sku_id", "warehouse_id", "week_key"],
        how="outer",
        suffixes=("", "_s"),
        indicator=True,
    )
    bad = int(
        ((mm["_merge"] == "right_only") & (mm["ordered_qty_s"] > 0)).sum()
        + (
            (mm["_merge"] == "both")
            & (
                (mm["ordered_qty"] != mm["ordered_qty_s"])
                | (mm["filled_qty_first_pass"] != mm["filled_qty_first_pass_s"])
            )
        ).sum()
        + ((mm["_merge"] == "left_only") & (mm["ordered_qty"] != 0)).sum()
    )
    out.append(
        _res(
            "demand_history_equals_sales",
            "demand_history",
            bad,
            "weekly demand equals the sum of sales order lines",
            "SKU-weeks where demand history differs from sales lines",
        )
    )

    # 6. ledger vs documents
    r = led[led["movement_type"] == "receipt"].groupby(["ref_id", "ref_line_no"])["qty"].sum()
    rl = pol[pol["received_date"].notna() & (pol["received_date"] >= start)].set_index(
        ["po_id", "line_no"]
    )["received_qty"]
    out.append(
        _res(
            "ledger_receipts",
            "inventory_ledger",
            int((r.sort_index().to_numpy() != rl.sort_index().to_numpy()).sum())
            + abs(len(r) - len(rl)),
            "ledger receipts equal received quantities of the PO lines",
            "receipts that differ from PO line quantities",
        )
    )
    f1 = led[led["movement_type"] == "issue_first_pass"]["qty"].sum()
    out.append(
        CheckResult(
            "ledger_issues_first_pass",
            "inventory_ledger",
            int(f1) == -int(sol["filled_qty_first_pass"].sum()),
            "first-pass issues equal filled quantities"
            if int(f1) == -int(sol["filled_qty_first_pass"].sum())
            else "first-pass issues differ from filled quantities",
            details={"ledger": int(f1), "sales": int(sol["filled_qty_first_pass"].sum())},
        )
    )
    f2 = led[led["movement_type"] == "issue_backorder"]["qty"].sum()
    out.append(
        CheckResult(
            "ledger_issues_backorder",
            "inventory_ledger",
            int(f2) == -int(sol["cleared_backorder_qty"].sum()),
            "backorder issues equal cleared backorder quantities"
            if int(f2) == -int(sol["cleared_backorder_qty"].sum())
            else "backorder issues differ from cleared quantities",
            details={"ledger": int(f2), "sales": int(sol["cleared_backorder_qty"].sum())},
        )
    )

    # 7. stock balance reconciliation (the ledger rebuilds every weekly snapshot exactly)
    n_sku = int(t["dim_sku"]["sku_id"].max())
    net = np.zeros((n_sku, n_days), dtype=np.int64)
    np.add.at(
        net,
        (led["sku_id"].to_numpy() - 1, _day_index(led["movement_date"], start)),
        led["qty"].to_numpy(),
    )
    balance = np.cumsum(net, axis=1)
    out.append(
        _res(
            "balance_never_negative",
            "inventory_ledger",
            int((balance < 0).sum()),
            "stock on hand never goes below zero",
            "SKU-days with negative stock",
        )
    )
    sd = _day_index(snap["snapshot_date"], start)
    got_bal = balance[snap["sku_id"].to_numpy() - 1, sd]
    out.append(
        _res(
            "snapshot_reconciliation",
            "inventory_snapshot",
            int((got_bal != snap["on_hand_qty"].to_numpy()).sum()),
            "opening + ledger movements = on-hand balance in every snapshot",
            "snapshots that do not reconcile to the ledger",
        )
    )
    # on order: ordered quantity of lines placed and not yet received
    pk = pol.merge(po[["po_id", "po_date"]], on="po_id")
    placed = np.zeros((n_sku, n_days), dtype=np.int64)
    np.add.at(
        placed,
        (pk["sku_id"].to_numpy() - 1, np.clip(_day_index(pk["po_date"], start), 0, None)),
        pk["ordered_qty"].to_numpy(),
    )
    rr = pk[pk["received_date"].notna()]
    recd = np.zeros((n_sku, n_days), dtype=np.int64)
    np.add.at(
        recd,
        (rr["sku_id"].to_numpy() - 1, np.clip(_day_index(rr["received_date"], start), 0, None)),
        rr["ordered_qty"].to_numpy(),
    )
    on_order = np.cumsum(placed - recd, axis=1)
    out.append(
        _res(
            "snapshot_on_order",
            "inventory_snapshot",
            int(
                (
                    on_order[snap["sku_id"].to_numpy() - 1, sd] != snap["on_order_qty"].to_numpy()
                ).sum()
            ),
            "on-order quantity equals open PO lines at the snapshot date",
            "snapshots whose on-order differs from the open PO lines",
        )
    )
    # open backorder: shortfall so far - cleared so far - cancelled so far
    patience = int(raw["replenishment"]["backorder_patience_days"])
    td = _day_index(sol["requested_date"], start)
    short = np.zeros((n_sku, n_days), dtype=np.int64)
    np.add.at(
        short,
        (sol["sku_id"].to_numpy() - 1, td),
        (sol["ordered_qty"] - sol["filled_qty_first_pass"]).to_numpy(),
    )
    canc = np.zeros((n_sku, n_days + patience + 2), dtype=np.int64)
    np.add.at(
        canc, (sol["sku_id"].to_numpy() - 1, td + patience + 1), sol["cancelled_qty"].to_numpy()
    )
    clr = np.zeros((n_sku, n_days), dtype=np.int64)
    bo = led[led["movement_type"] == "issue_backorder"]
    np.add.at(
        clr,
        (bo["sku_id"].to_numpy() - 1, _day_index(bo["movement_date"], start)),
        -bo["qty"].to_numpy(),
    )
    open_bo = np.cumsum(short - clr - canc[:, :n_days], axis=1)
    out.append(
        _res(
            "snapshot_backorder",
            "inventory_snapshot",
            int(
                (
                    open_bo[snap["sku_id"].to_numpy() - 1, sd] != snap["backorder_qty"].to_numpy()
                ).sum()
            ),
            "open backorder equals shortfall - cleared - cancelled at the snapshot date",
            "snapshots whose backorder differs from the sales lines",
        )
    )
    return out


def _iso_week(dates: pd.Series) -> np.ndarray:
    iso = pd.to_datetime(dates).dt.isocalendar()
    return (iso["year"].astype(int) * 100 + iso["week"].astype(int)).to_numpy()


def volume_checks(t: dict[str, pd.DataFrame], cfg, start: pd.Timestamp) -> list[CheckResult]:
    """Counts against the config targets (warning level: calibrated, not forced)."""
    demo = cfg.raw["entities_demo"]
    po = t["purchase_order"]
    actual = {
        "purchase_orders": int((po["po_date"] >= start).sum()),
        "logistics_events": len(t["shipment_event"]),
        "demand_observations": len(t["demand_history"]),
        "sales_orders": len(t["sales_order"]),
        "sales_order_lines": len(t["sales_order_line"]),
    }
    tol = {
        "purchase_orders": 0.10,
        "logistics_events": 0.20,
        "demand_observations": 0.10,
        "sales_orders": 0.10,
        "sales_order_lines": 0.10,
    }
    out = []
    for key, n in actual.items():
        target = cfg.count(demo[key])
        rel = abs(n - target) / target
        ok = rel <= tol[key]
        out.append(
            CheckResult(
                "volume_vs_target",
                key,
                ok,
                f"{n:,} vs target {target:,} ({rel:+.1%})"
                if ok
                else f"{n:,} vs target {target:,}, off by {rel:.1%} (tolerance {tol[key]:.0%})",
                severity=WARNING,
                details={"actual": n, "target": target, "relative_gap": rel},
            )
        )
    return out


def validate_control_dataset(t: dict[str, pd.DataFrame], cfg) -> QualityReport:
    start, end = pd.Timestamp(cfg.start_date), pd.Timestamp(cfg.end_date)
    report = validate_dataset(CONTRACTS, t, project="03-sdl-control")
    report.extend(reconciliation_checks(t, cfg.raw, start, end))
    report.extend(volume_checks(t, cfg, start))
    return report


def curated_checks(
    t: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame]
) -> list[CheckResult]:
    """The curated layer must reproduce the raw facts exactly (no row or unit lost in SQL)."""
    pol, sol, sh = t["purchase_order_line"], t["sales_order_line"], t["shipment"]
    pf, sf, shf, sw = (
        curated["po_line_fact"],
        curated["sales_line_fact"],
        curated["shipment_fact"],
        curated["sku_dc_week"],
    )

    def eq(table: str, label: str, a, b) -> CheckResult:
        ok = float(a) == float(b)
        return CheckResult(
            "curated_reconciles",
            table,
            ok,
            f"{label} reconcile ({float(a):,.0f})" if ok else f"{label} differ: {a} vs {b}",
            details={"curated": float(a), "raw": float(b)},
        )

    out = [
        eq("po_line_fact", "row counts", len(pf), len(pol)),
        eq("po_line_fact", "ordered units", pf["ordered_qty"].sum(), pol["ordered_qty"].sum()),
        eq("po_line_fact", "received units", pf["received_qty"].sum(), pol["received_qty"].sum()),
        eq(
            "po_line_fact",
            "received lines",
            pf["is_received"].sum(),
            pol["received_date"].notna().sum(),
        ),
        eq("shipment_fact", "row counts", len(shf), len(sh)),
        eq(
            "shipment_fact",
            "arrived shipments",
            shf["is_arrived"].sum(),
            sh["arrival_date"].notna().sum(),
        ),
        eq("sales_line_fact", "row counts", len(sf), len(sol)),
        eq("sales_line_fact", "ordered units", sf["ordered_qty"].sum(), sol["ordered_qty"].sum()),
        eq(
            "sales_line_fact",
            "filled units",
            sf["filled_qty"].sum(),
            sol["filled_qty_first_pass"].sum(),
        ),
        eq(
            "sales_line_fact",
            "backordered units",
            sf["backordered_qty"].sum(),
            sol["backordered_qty"].sum(),
        ),
        eq(
            "sales_line_fact",
            "cancelled units",
            sf["cancelled_qty"].sum(),
            sol["cancelled_qty"].sum(),
        ),
        eq("sku_dc_week", "row counts", len(sw), len(t["inventory_snapshot"])),
        eq(
            "sku_dc_week",
            "on-hand units",
            sw["on_hand_qty"].sum(),
            t["inventory_snapshot"]["on_hand_qty"].sum(),
        ),
        eq(
            "sku_dc_week",
            "weekly demand units",
            sw["ordered_qty"].sum(),
            t["demand_history"]["ordered_qty"].sum(),
        ),
        eq(
            "sku_dc_week",
            "COGS units (first-pass fills + cleared backorders)",
            sw["cogs_qty"].sum(),
            sol["filled_qty_first_pass"].sum() + sol["cleared_backorder_qty"].sum(),
        ),
    ]
    return out
