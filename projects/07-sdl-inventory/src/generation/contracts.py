"""Executable data contracts for SDL Inventory, mirroring docs/data_dictionary.md.

Single-table rules are declarative (`TableContract`); the cross-table identities (stock flow,
non-negative stock, MOQ and pack rules, chronology of orders) are the checks below. Unit counts
are integers, so "reconciles" means exactly.
"""

# ruff: noqa: E501  (long check messages read better unwrapped)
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

ORDER_STATUS = ("received", "open", "cancelled")
EVENT_TYPES = ("obsolescence", "demand_spike", "supplier_degradation")
LABEL_HINTS = ("gt_", "true_", "event", "label", "obsolete", "degrad", "spike", "anomaly")

CONTRACTS: list[TableContract] = [
    TableContract(
        "dim_period",
        ("period_key",),
        required=("year", "quarter", "month", "month_label", "period_start", "period_end"),
        ranges=(RangeRule("month", 1, 12), RangeRule("quarter", 1, 4)),
        chronological=(("period_start", "period_end"),),
    ),
    TableContract("dim_warehouse", ("warehouse_id",), required=("warehouse_name", "region")),
    TableContract(
        "dim_category",
        ("category_id",),
        required=("category_name", "holding_rate", "markup"),
        ranges=(RangeRule("holding_rate", 0.0, 1.0), RangeRule("markup", 0.0, 5.0)),
    ),
    TableContract(
        "dim_service_policy",
        ("policy_id",),
        required=("policy_name", "target_fill_rate"),
        ranges=(RangeRule("target_fill_rate", 0.5, 1.0),),
    ),
    TableContract(
        "dim_supplier",
        ("supplier_id",),
        required=("supplier_name", "quoted_lead_time_days", "order_cost", "payment_terms_days"),
        ranges=(RangeRule("quoted_lead_time_days", 1, 120), RangeRule("order_cost", minimum=0.0)),
    ),
    TableContract(
        "dim_sku",
        ("sku_id",),
        required=(
            "sku_code",
            "category_id",
            "supplier_id",
            "policy_id",
            "unit_cost",
            "unit_price",
            "order_multiple",
            "moq_units",
        ),
        foreign_keys=(
            ForeignKey("category_id", "dim_category", "category_id"),
            ForeignKey("supplier_id", "dim_supplier", "supplier_id"),
            ForeignKey("policy_id", "dim_service_policy", "policy_id"),
        ),
        ranges=(
            RangeRule("unit_cost", minimum=0.01),
            RangeRule("order_multiple", minimum=1),
            RangeRule("moq_units", minimum=1),
        ),
        chronological=(("launch_date", "discontinued_date"),),
    ),
    TableContract(
        "dim_position",
        ("position_id",),
        required=("sku_id", "warehouse_id", "stocking_start"),
        foreign_keys=(
            ForeignKey("sku_id", "dim_sku", "sku_id"),
            ForeignKey("warehouse_id", "dim_warehouse", "warehouse_id"),
        ),
    ),
    TableContract(
        "policy_parameter",
        ("position_id", "effective_date"),
        required=("reorder_point", "order_quantity"),
        foreign_keys=(ForeignKey("position_id", "dim_position", "position_id"),),
        ranges=(RangeRule("reorder_point", minimum=0), RangeRule("order_quantity", minimum=1)),
    ),
    TableContract(
        "demand_history",
        ("position_id", "week_start"),
        required=("units_demanded", "units_fulfilled"),
        foreign_keys=(ForeignKey("position_id", "dim_position", "position_id"),),
        ranges=(RangeRule("units_demanded", minimum=0), RangeRule("units_fulfilled", minimum=0)),
    ),
    TableContract(
        "inventory_position",
        ("position_id", "week_start"),
        required=("on_hand_end", "on_hand_avg", "on_order_end", "units_received", "stockout_days"),
        foreign_keys=(ForeignKey("position_id", "dim_position", "position_id"),),
        ranges=(
            RangeRule("on_hand_end", minimum=0),
            RangeRule("on_hand_avg", minimum=0),
            RangeRule("on_order_end", minimum=0),
            RangeRule("stockout_days", 0, 7),
        ),
    ),
    TableContract(
        "replenishment_order",
        ("order_id",),
        required=(
            "position_id",
            "supplier_id",
            "order_date",
            "promised_date",
            "qty_ordered",
            "qty_received",
            "unit_cost_paid",
            "status",
        ),
        foreign_keys=(
            ForeignKey("position_id", "dim_position", "position_id"),
            ForeignKey("supplier_id", "dim_supplier", "supplier_id"),
        ),
        ranges=(
            RangeRule("qty_ordered", minimum=1),
            RangeRule("qty_received", minimum=0),
            RangeRule("unit_cost_paid", minimum=0.0),
        ),
        chronological=(("order_date", "promised_date"), ("order_date", "receipt_date")),
        allowed={"status": ORDER_STATUS},
    ),
]

GT_CONTRACTS: list[TableContract] = [
    TableContract(
        "gt_event",
        ("event_id",),
        required=("event_type", "entity", "entity_id", "start_week", "end_week", "magnitude"),
        allowed={"event_type": EVENT_TYPES},
    ),
    TableContract(
        "gt_position_truth",
        ("position_id",),
        required=("true_weekly_demand_2025", "true_line_quantity"),
    ),
    TableContract(
        "gt_supplier_truth",
        ("supplier_id",),
        required=("true_lead_time_mean", "true_lead_time_cv", "true_short_ship_prob"),
    ),
]


def _res(name: str, table: str, bad: int, ok: str, bad_msg: str, **details) -> CheckResult:
    return CheckResult(
        name,
        table,
        bad == 0,
        ok if bad == 0 else f"{bad:,d} {bad_msg}",
        details={"bad": int(bad), **details},
    )


def _target(name: str, table: str, actual: int, target: int, tol: float) -> CheckResult:
    ok = abs(actual - target) <= tol * target
    return CheckResult(
        name,
        table,
        ok,
        f"{actual:,d} rows against a target of {target:,d} (tolerance {tol:.0%})",
        severity=WARNING,
        details={"actual": int(actual), "target": int(target)},
    )


def context_checks(t: dict[str, pd.DataFrame], cfg) -> list[CheckResult]:
    """Stock-flow identities and business rules that hold by construction (docs/data_dictionary.md)."""
    out: list[CheckResult] = []
    sku, pos = t["dim_sku"], t["dim_position"]
    dem, inv, orders = t["demand_history"], t["inventory_position"], t["replenishment_order"]
    pol = t["policy_parameter"]

    # one demand row and one stock row per position and active week, same keys
    k_d = dem[["position_id", "week_start"]].to_records(index=False).tolist()
    k_i = inv[["position_id", "week_start"]].to_records(index=False).tolist()
    out.append(
        _res(
            "demand_and_stock_same_weeks",
            "inventory_position",
            int(len(set(k_d) ^ set(k_i))),
            "demand and stock snapshots cover the same position-weeks",
            "position-weeks present in only one of demand_history and inventory_position",
        )
    )

    bad = int((dem["units_fulfilled"] > dem["units_demanded"]).sum())
    out.append(
        _res(
            "fulfilled_within_demand",
            "demand_history",
            bad,
            "no more units fulfilled than demanded",
            "rows fulfilling more than demanded",
        )
    )

    # lost sales are not backordered: stock cannot be negative and every unit leaving stock is fulfilled demand
    out.append(
        _res(
            "stock_never_negative",
            "inventory_position",
            int((inv[["on_hand_end", "on_hand_avg", "on_order_end"]] < 0).any(axis=1).sum()),
            "on-hand and on-order are never negative (lost sales are not backordered)",
            "rows with negative stock",
        )
    )

    # stock balance per position: on_hand_end(w) = on_hand_end(w-1) + received(w) - fulfilled(w)
    m = inv.merge(dem, on=["position_id", "week_start"]).sort_values(["position_id", "week_start"])
    prev = m.groupby("position_id")["on_hand_end"].shift(1)
    expected = prev + m["units_received"] - m["units_fulfilled"]
    cont = prev.notna()
    bad = int((expected[cont] != m.loc[cont, "on_hand_end"]).sum())
    out.append(
        _res(
            "stock_balance_week_to_week",
            "inventory_position",
            bad,
            "closing stock = opening stock + received - fulfilled in every week",
            "position-weeks that break the stock balance",
        )
    )

    # receipts of positions that exist from the first week equal the quantities of their received
    # orders (positions launched later also receive an opening delivery, so they are left out)
    start = pos.loc[pos["stocking_start"] == dem["week_start"].min(), "position_id"]
    snap = inv[inv["position_id"].isin(start)].groupby("position_id")["units_received"].sum()
    got = orders[orders["position_id"].isin(start)].groupby("position_id")["qty_received"].sum()
    diff = snap.sub(got.reindex(snap.index).fillna(0)).abs()
    out.append(
        _res(
            "receipts_reconcile_with_orders",
            "replenishment_order",
            int((diff > 0).sum()),
            "units received in the stock snapshots equal the received order quantities (positions stocked from week 1)",
            "positions whose stock receipts differ from their received orders",
        )
    )

    # MOQ and pack size
    o = orders.merge(pos[["position_id", "sku_id"]], on="position_id").merge(
        sku[["sku_id", "moq_units", "order_multiple", "unit_cost"]], on="sku_id"
    )
    out.append(
        _res(
            "orders_respect_moq",
            "replenishment_order",
            int((o["qty_ordered"] < o["moq_units"]).sum()),
            "every order is at least the SKU's MOQ",
            "orders below the MOQ",
        )
    )
    out.append(
        _res(
            "orders_respect_pack_size",
            "replenishment_order",
            int((o["qty_ordered"] % o["order_multiple"] != 0).sum()),
            "every order is a multiple of the SKU's pack size",
            "orders that are not a multiple of the pack size",
        )
    )
    out.append(
        _res(
            "moq_is_multiple_of_pack",
            "dim_sku",
            int((sku["moq_units"] % sku["order_multiple"] != 0).sum()),
            "every MOQ is a multiple of its pack size",
            "SKUs whose MOQ is not a multiple of the pack size",
        )
    )
    pp = pol.merge(
        sku[["sku_id", "moq_units"]].merge(pos[["position_id", "sku_id"]], on="sku_id"),
        on="position_id",
    )
    out.append(
        _res(
            "policy_quantity_respects_moq",
            "policy_parameter",
            int((pp["order_quantity"] < pp["moq_units"]).sum()),
            "the legacy order quantity is never below the MOQ",
            "policy rows with an order quantity below the MOQ",
        )
    )

    # order status and receipts
    rec = orders["status"] == "received"
    bad = int(
        orders.loc[rec, "receipt_date"].isna().sum()
        + orders.loc[~rec, "receipt_date"].notna().sum()
    )
    bad += int((orders.loc[~rec, "qty_received"] != 0).sum()) + int(
        (orders.loc[rec, "qty_received"] > orders.loc[rec, "qty_ordered"]).sum()
    )
    out.append(
        _res(
            "order_status_consistent",
            "replenishment_order",
            bad,
            "only received orders have a receipt date and quantity, never above the ordered quantity",
            "orders with an inconsistent status, receipt date or quantity",
        )
    )

    # launch and discontinuation bound the history
    first = dem.groupby("position_id")["week_start"].min()
    stocking = pos.set_index("position_id")["stocking_start"]
    out.append(
        _res(
            "history_starts_at_launch",
            "demand_history",
            int((first != stocking.reindex(first.index)).sum()),
            "a position's history starts in its stocking_start week",
            "positions whose history does not start at stocking_start",
        )
    )

    # keys do not reveal events: the generator ids are time-ordered, not event-ordered (checked in tests)
    out.append(
        _target(
            "demand_observation_target",
            "demand_history",
            len(dem),
            cfg.count(cfg.raw["entities_demo"]["demand_observations"]),
            0.25,
        )
    )
    out.append(
        _target("sku_target", "dim_sku", len(sku), cfg.count(cfg.raw["entities_demo"]["skus"]), 0.0)
    )
    return out


def ground_truth_checks(t, gt, cfg) -> list[CheckResult]:
    out: list[CheckResult] = []
    leak = []
    for name, df in t.items():
        leak += [f"{name}.{c}" for c in df.columns if c.lower().startswith(LABEL_HINTS)]
    out.append(
        _res(
            "no_label_in_published_tables",
            "ground_truth",
            len(leak),
            "no published table has a label or truth column",
            f"label-like columns in published tables {leak}",
        )
    )
    out.append(
        _res(
            "tables_and_truth_disjoint",
            "ground_truth",
            len(set(t) & set(gt)),
            "published tables and ground-truth tables share no name",
            "shared table names",
        )
    )
    ev = gt["gt_event"]
    out.append(
        _res(
            "events_present",
            "gt_event",
            int(set(EVENT_TYPES) - set(ev["event_type"]) != set()),
            "every event class has at least one labelled event",
            "event classes without a labelled event",
        )
    )
    sup = gt["gt_supplier_truth"]
    bad = int((~np.isfinite(sup["true_lead_time_mean"])).sum())
    out.append(
        _res(
            "true_lead_times_finite",
            "gt_supplier_truth",
            bad,
            "true lead-time means are finite",
            "non-finite true lead times",
        )
    )
    return out


def validate_inventory_dataset(t, gt, cfg) -> QualityReport:
    report = validate_dataset(CONTRACTS, t, "07-sdl-inventory")
    report.extend(validate_dataset(GT_CONTRACTS, gt, "07-sdl-inventory").results)
    report.extend(context_checks(t, cfg))
    report.extend(ground_truth_checks(t, gt, cfg))
    return report


def curated_checks(
    t: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], cfg
) -> list[CheckResult]:
    """The curated layer reconciles with the raw tables."""
    out: list[CheckResult] = []
    pw, of, seg = curated["position_week"], curated["order_fact"], curated["position_segment"]
    dem, inv, orders = t["demand_history"], t["inventory_position"], t["replenishment_order"]
    bad = int(len(pw) != len(dem)) + int(pw["units_demanded"].sum() != dem["units_demanded"].sum())
    bad += int(pw["units_fulfilled"].sum() != dem["units_fulfilled"].sum()) + int(
        pw["on_hand_end"].sum() != inv["on_hand_end"].sum()
    )
    out.append(
        _res(
            "position_week_reconciles",
            "position_week",
            bad,
            "position_week has the rows and unit totals of demand_history and inventory_position",
            "reconciliation differences",
        )
    )
    bad = (
        int(len(of) != len(orders))
        + int(of["qty_ordered"].sum() != orders["qty_ordered"].sum())
        + int(of["qty_received"].sum() != orders["qty_received"].sum())
    )
    out.append(
        _res(
            "order_fact_reconciles",
            "order_fact",
            bad,
            "order_fact has the rows and quantities of replenishment_order",
            "reconciliation differences",
        )
    )
    bad = int(len(seg) != len(t["dim_position"])) + int(seg["position_id"].duplicated().sum())
    bad += int((~seg["abc_class"].isin(["A", "B", "C"])).sum()) + int(
        (~seg["xyz_class"].isin(["X", "Y", "Z", "N"])).sum()
    )
    out.append(
        _res(
            "segment_covers_every_position",
            "position_segment",
            bad,
            "every position has exactly one ABC and one XYZ class",
            "positions without a unique segment",
        )
    )
    parts = pw["excess_value"] + pw["slow_moving_value"]
    out.append(
        _res(
            "exposure_within_inventory",
            "position_week",
            int((parts > pw["end_inventory_value"] + 1e-6).sum()),
            "excess plus slow-moving value never exceeds the inventory value of the row",
            "rows with exposure above inventory value",
        )
    )
    leak = [c for c in pw.columns if c.lower().startswith(LABEL_HINTS)]
    out.append(
        _res(
            "features_without_labels",
            "position_week",
            len(leak),
            "the curated fact holds no label or truth column",
            f"forbidden columns {leak}",
        )
    )
    return out


__all__ = ["CONTRACTS", "context_checks", "curated_checks", "validate_inventory_dataset"]
