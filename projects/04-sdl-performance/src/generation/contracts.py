"""Executable data contracts for SDL Performance, mirroring docs/data_dictionary.md.

Single-table rules are declarative (`TableContract`); the reconciliation identities of
docs/kpi_definitions.md section 8 are cross-table checks below. Money is compared in integer
cents, so "reconciles" means exactly, not approximately.
"""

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

DOC_TYPES = ("vendor_invoice", "payroll", "accrual", "accrual_reversal", "depreciation")
PNL_LINES = (
    "gross_revenue",
    "deductions",
    "cogs",
    "selling_expense",
    "operating_expense",
    "depreciation_amortization",
)
SALES_COLUMN = {
    4000: ("gross_amount", 1),
    4100: ("discount_amount", -1),
    5000: ("material_cost", -1),
    5100: ("labor_cost", -1),
    6000: ("freight_cost", -1),
    6050: ("commission_cost", -1),
}
PLAN_AMOUNT = {
    "gross_revenue": 4000,
    "discounts": 4100,
    "materials": 5000,
    "labor": 5100,
    "freight": 6000,
    "commissions": 6050,
}
MANUFACTURING_ACCOUNTS = (5000, 5100)
FORECAST_VERSIONS = ("3+9", "6+6", "9+3")


def _sales_plan_contract(name: str, versions: tuple[str, ...]) -> TableContract:
    return TableContract(
        name,
        ("plan_version", "period_key", "product_id", "segment_id"),
        required=("fiscal_year", "quantity", "list_price", "discount_rate", "gross_revenue"),
        foreign_keys=(
            ForeignKey("period_key", "dim_period", "period_key"),
            ForeignKey("product_id", "dim_product", "product_id"),
            ForeignKey("segment_id", "dim_customer_segment", "segment_id"),
        ),
        ranges=(
            RangeRule("quantity", minimum=0),
            RangeRule("list_price", minimum=0.01),
            RangeRule("discount_rate", 0.0, 0.5),
            RangeRule("gross_revenue", minimum=0),
            RangeRule("discounts", maximum=0),
            RangeRule("materials", maximum=0),
            RangeRule("labor", maximum=0),
            RangeRule("freight", maximum=0),
            RangeRule("commissions", maximum=0),
        ),
        allowed={"plan_version": versions},
    )


def _fixed_plan_contract(name: str, versions: tuple[str, ...]) -> TableContract:
    return TableContract(
        name,
        ("plan_version", "period_key", "cost_center_id", "account_id"),
        required=("fiscal_year", "business_unit_id", "amount"),
        foreign_keys=(
            ForeignKey("period_key", "dim_period", "period_key"),
            ForeignKey("cost_center_id", "dim_cost_center", "cost_center_id"),
            ForeignKey("account_id", "dim_account", "account_id"),
        ),
        ranges=(RangeRule("amount", maximum=0),),
        allowed={"plan_version": versions},
    )


CONTRACTS: list[TableContract] = [
    TableContract(
        "dim_period",
        ("period_key",),
        required=("fiscal_year", "fiscal_quarter", "month", "period_start", "period_end"),
        ranges=(RangeRule("month", 1, 12), RangeRule("fiscal_quarter", 1, 4)),
        chronological=(("period_start", "period_end"),),
    ),
    TableContract(
        "dim_business_unit", ("business_unit_id",), required=("business_unit_name", "is_operating")
    ),
    TableContract(
        "dim_cost_center",
        ("cost_center_id",),
        required=("cost_center_name", "function", "business_unit_id"),
        foreign_keys=(ForeignKey("business_unit_id", "dim_business_unit", "business_unit_id"),),
        allowed={"function": ("manufacturing", "sales", "marketing", "corporate")},
    ),
    TableContract(
        "dim_account",
        ("account_id",),
        required=("account_name", "pnl_line", "behavior", "is_above_ebitda", "natural_sign"),
        allowed={
            "pnl_line": PNL_LINES,
            "behavior": ("variable", "fixed"),
            "natural_sign": (1, -1),
            "subledger": ("sales", "cost"),
        },
    ),
    TableContract("dim_customer_segment", ("segment_id",), required=("segment_name",)),
    TableContract(
        "dim_product",
        ("product_id",),
        required=("product_name", "business_unit_id", "product_family"),
        foreign_keys=(
            ForeignKey("business_unit_id", "dim_business_unit", "business_unit_id"),
            ForeignKey("launch_period", "dim_period", "period_key", allow_null=True),
            ForeignKey("discontinue_period", "dim_period", "period_key", allow_null=True),
        ),
    ),
    TableContract(
        "product_price_list",
        ("product_id", "fiscal_year"),
        required=("list_price",),
        foreign_keys=(ForeignKey("product_id", "dim_product", "product_id"),),
        ranges=(RangeRule("list_price", minimum=0.01), RangeRule("fiscal_year", 2022, 2025)),
    ),
    TableContract(
        "input_cost_index",
        ("business_unit_id", "period_key"),
        required=("material_index",),
        foreign_keys=(
            ForeignKey("business_unit_id", "dim_business_unit", "business_unit_id"),
            ForeignKey("period_key", "dim_period", "period_key"),
        ),
        ranges=(RangeRule("material_index", minimum=0.5, maximum=2.0),),
    ),
    TableContract(
        "sales_transaction",
        ("invoice_id", "line_no"),
        required=(
            "invoice_date",
            "period_key",
            "product_id",
            "business_unit_id",
            "segment_id",
            "quantity",
            "list_price",
            "discount_rate",
            "gross_amount",
            "discount_amount",
            "net_amount",
            "material_cost",
            "labor_cost",
            "freight_cost",
            "commission_cost",
        ),
        foreign_keys=(
            ForeignKey("period_key", "dim_period", "period_key"),
            ForeignKey("product_id", "dim_product", "product_id"),
            ForeignKey("segment_id", "dim_customer_segment", "segment_id"),
            ForeignKey("business_unit_id", "dim_business_unit", "business_unit_id"),
        ),
        ranges=(
            RangeRule("quantity", minimum=1),
            RangeRule("list_price", minimum=0.01),
            RangeRule("discount_rate", 0.0, 0.5),
            RangeRule("gross_amount", minimum=0.01),
            RangeRule("discount_amount", minimum=0),
            RangeRule("net_amount", minimum=0),
            RangeRule("material_cost", minimum=0),
            RangeRule("labor_cost", minimum=0),
            RangeRule("freight_cost", minimum=0),
            RangeRule("commission_cost", minimum=0),
            RangeRule("commission_rate", 0.0, 0.2),
        ),
    ),
    TableContract(
        "cost_transaction",
        ("document_id",),
        required=(
            "posting_date",
            "period_key",
            "cost_center_id",
            "business_unit_id",
            "account_id",
            "document_type",
            "amount_abs",
        ),
        foreign_keys=(
            ForeignKey("period_key", "dim_period", "period_key"),
            ForeignKey("cost_center_id", "dim_cost_center", "cost_center_id"),
            ForeignKey("account_id", "dim_account", "account_id"),
            ForeignKey("reverses_document_id", "cost_transaction", "document_id", allow_null=True),
        ),
        ranges=(RangeRule("amount_abs", minimum=0.01),),
        allowed={"document_type": DOC_TYPES},
    ),
    TableContract(
        "gl_journal_line",
        ("journal_line_id",),
        required=(
            "period_key",
            "account_id",
            "cost_center_id",
            "business_unit_id",
            "source",
            "amount",
        ),
        foreign_keys=(
            ForeignKey("period_key", "dim_period", "period_key"),
            ForeignKey("account_id", "dim_account", "account_id"),
            ForeignKey("cost_center_id", "dim_cost_center", "cost_center_id"),
            ForeignKey("business_unit_id", "dim_business_unit", "business_unit_id"),
            ForeignKey("product_id", "dim_product", "product_id", allow_null=True),
            ForeignKey("segment_id", "dim_customer_segment", "segment_id", allow_null=True),
        ),
        ranges=(RangeRule("source_row_count", minimum=1),),
        allowed={"source": ("sales", "cost")},
    ),
    _sales_plan_contract("budget_sales", ("budget",)),
    _sales_plan_contract("forecast_sales", FORECAST_VERSIONS),
    _fixed_plan_contract("budget_fixed_cost", ("budget",)),
    _fixed_plan_contract("forecast_fixed_cost", FORECAST_VERSIONS),
]


def cents(x) -> np.ndarray:
    return np.rint(np.asarray(x, dtype=float) * 100).astype(np.int64)


def _res(name: str, table: str, bad: int, ok: str, bad_msg: str, **details) -> CheckResult:
    return CheckResult(
        name,
        table,
        bad == 0,
        ok if bad == 0 else f"{bad} {bad_msg}",
        details={"violations": int(bad), **details},
    )


def _mismatch(a: pd.Series, b: pd.Series) -> int:
    """Keys missing on either side or with different values (both are integer cents)."""
    j = pd.concat([a.rename("a"), b.rename("b")], axis=1)
    return int((j["a"].isna() | j["b"].isna() | (j["a"] != j["b"])).sum())


def sales_checks(t: dict[str, pd.DataFrame]) -> list[CheckResult]:
    """Identity 1: line arithmetic, price list, product life and unit."""
    s = t["sales_transaction"]
    out = []
    qty = s["quantity"].to_numpy()
    gross = cents(s["gross_amount"])
    disc = cents(s["discount_amount"])
    net = cents(s["net_amount"])
    rules = {
        "sales_gross": gross != np.rint(qty * s["list_price"].to_numpy() * 100),
        "sales_discount": disc != np.rint(gross * s["discount_rate"].to_numpy()),
        "sales_net": net != gross - disc,
        "sales_variable_costs": (
            (cents(s["material_cost"]) != np.rint(qty * s["unit_material_cost"].to_numpy() * 100))
            | (cents(s["labor_cost"]) != np.rint(qty * s["unit_labor_cost"].to_numpy() * 100))
            | (cents(s["freight_cost"]) != np.rint(qty * s["unit_freight_cost"].to_numpy() * 100))
        ),
        "sales_commission": cents(s["commission_cost"])
        != np.rint(net * s["commission_rate"].to_numpy()),
    }
    for name, bad in rules.items():
        out.append(
            _res(name, "sales_transaction", int(bad.sum()), "holds on every line", "lines break it")
        )
    pl = t["product_price_list"].set_index(["product_id", "fiscal_year"])["list_price"]
    key = pd.MultiIndex.from_arrays([s["product_id"], s["period_key"] // 100])
    listed = pl.reindex(key).to_numpy()
    out.append(
        _res(
            "sales_list_price",
            "sales_transaction",
            int((listed != s["list_price"].to_numpy()).sum()),
            "every line uses the product's list price for its year",
            "lines with another price than the price list",
        )
    )
    d = pd.to_datetime(s["invoice_date"])
    out.append(
        _res(
            "sales_period_matches_date",
            "sales_transaction",
            int(((d.dt.year * 100 + d.dt.month) != s["period_key"]).sum()),
            "period_key is the invoice date's month",
            "lines whose period differs from the invoice date",
        )
    )
    prod = t["dim_product"].set_index("product_id")
    launch = prod["launch_period"].reindex(s["product_id"]).fillna(0).to_numpy()
    stop = prod["discontinue_period"].reindex(s["product_id"]).fillna(999999).to_numpy()
    pk = s["period_key"].to_numpy()
    out.append(
        _res(
            "sales_within_product_life",
            "sales_transaction",
            int(((pk < launch) | (pk >= stop)).sum()),
            "products are sold only between launch and discontinuation",
            "lines outside the product's life",
        )
    )
    bu = prod["business_unit_id"].reindex(s["product_id"]).to_numpy()
    out.append(
        _res(
            "sales_business_unit",
            "sales_transaction",
            int((bu != s["business_unit_id"].to_numpy()).sum()),
            "business_unit_id is the product's unit",
            "lines with another unit than their product",
        )
    )
    return out


def ledger_checks(t: dict[str, pd.DataFrame], raw: dict) -> list[CheckResult]:
    """Identities 2, 3, 4, 8 and the sign rule."""
    out = []
    s, c, gl = t["sales_transaction"], t["cost_transaction"], t["gl_journal_line"]
    acct = t["dim_account"].set_index("account_id")
    ccd = t["dim_cost_center"].set_index("cost_center_id")
    glc = gl.assign(c=cents(gl["amount"]))

    # 2a. sales postings, both ways, at period x product x segment x account
    keys = ["period_key", "product_id", "segment_id", "account_id"]
    parts = []
    for account, (col, sign) in SALES_COLUMN.items():
        g = s.assign(c=sign * cents(s[col])).groupby(keys[:3])["c"].sum().reset_index()
        g["account_id"] = account
        parts.append(g)
    sub = pd.concat(parts).set_index(keys)["c"]
    led = glc[glc["source"] == "sales"].astype({"product_id": "int64", "segment_id": "int64"})
    out.append(
        _res(
            "ledger_sales_postings",
            "gl_journal_line",
            _mismatch(sub, led.groupby(keys)["c"].sum()),
            "the ledger equals the sales subledger by period, product, segment and account",
            "keys differ between the ledger and the sales subledger",
        )
    )
    # 2b. cost postings, both ways, at period x cost center x account
    keys = ["period_key", "cost_center_id", "account_id"]
    sign = np.where(c["document_type"] == "accrual_reversal", 1, -1)
    sub = c.assign(c=sign * cents(c["amount_abs"])).groupby(keys)["c"].sum()
    led = glc[glc["source"] == "cost"].groupby(keys)["c"].sum()
    out.append(
        _res(
            "ledger_cost_postings",
            "gl_journal_line",
            _mismatch(sub, led),
            "the ledger equals the cost subledger by period, cost center and account",
            "keys differ between the ledger and the cost subledger",
        )
    )
    # 3. statement from the ledger = statement from the subledgers (period x P&L line)
    sales_pl = []
    for account, (col, sign_) in SALES_COLUMN.items():
        sales_pl.append(
            s.assign(c=sign_ * cents(s[col]), pnl_line=acct.loc[account, "pnl_line"])[
                ["period_key", "pnl_line", "c"]
            ]
        )
    cost_pl = c.assign(c=sign * cents(c["amount_abs"]))
    cost_pl["pnl_line"] = acct["pnl_line"].reindex(cost_pl["account_id"]).to_numpy()
    sub_pl = (
        pd.concat(sales_pl + [cost_pl[["period_key", "pnl_line", "c"]]])
        .groupby(["period_key", "pnl_line"])["c"]
        .sum()
    )
    led_pl = (
        glc.assign(pnl_line=acct["pnl_line"].reindex(glc["account_id"]).to_numpy())
        .groupby(["period_key", "pnl_line"])["c"]
        .sum()
    )
    out.append(
        _res(
            "statement_reconciles",
            "gl_journal_line",
            _mismatch(sub_pl, led_pl),
            "the P&L from the ledger equals the P&L from the subledgers, every line and month",
            "period x P&L line cells differ",
        )
    )
    # 4. units add up: every ledger line belongs to its cost center's unit (and product's unit)
    cc_bu = ccd["business_unit_id"].reindex(gl["cost_center_id"]).to_numpy()
    prod_bu = t["dim_product"].set_index("product_id")["business_unit_id"]
    sales_rows = gl["source"] == "sales"
    p_bu = prod_bu.reindex(gl.loc[sales_rows, "product_id"].astype("int64")).to_numpy()
    bad = int((cc_bu != gl["business_unit_id"].to_numpy()).sum())
    bad += int((p_bu != gl.loc[sales_rows, "business_unit_id"].to_numpy()).sum())
    out.append(
        _res(
            "ledger_units_consistent",
            "gl_journal_line",
            bad,
            "each ledger line carries the unit of its cost center and product, so units add up",
            "lines with an inconsistent unit",
        )
    )
    # 8. classification: sales accounts on the right function, fixed accounts on allowed ones
    func = ccd["function"].reindex(gl["cost_center_id"]).to_numpy()
    account = gl["account_id"].to_numpy()
    is_sales_acct = np.isin(account, list(SALES_COLUMN))
    want = np.where(np.isin(account, MANUFACTURING_ACCOUNTS), "manufacturing", "sales")
    bad = int((is_sales_acct & (func != want)).sum())
    bad += int((is_sales_acct != (gl["source"] == "sales").to_numpy()).sum())
    out.append(
        _res(
            "ledger_sales_cost_centers",
            "gl_journal_line",
            bad,
            "sales accounts come only from sales, on the unit's sales or manufacturing center",
            "lines break the posting rule",
        )
    )
    allowed = allowed_accounts(t["dim_cost_center"], raw)
    pairs = set(zip(c["cost_center_id"], c["account_id"], strict=True))
    bad_pairs = [p for p in pairs if p[1] not in allowed[p[0]]]
    out.append(
        _res(
            "cost_account_allowed",
            "cost_transaction",
            len(bad_pairs),
            "every cost document uses an account allowed for its cost center",
            "cost center x account pairs are not allowed",
            examples=sorted(bad_pairs)[:5],
        )
    )
    beh = acct["behavior"].reindex(c["account_id"]).to_numpy()
    out.append(
        _res(
            "cost_fixed_accounts_only",
            "cost_transaction",
            int((beh != "fixed").sum()),
            "cost documents carry fixed accounts only (variable costs come from invoice lines)",
            "cost documents on variable accounts",
        )
    )
    # sign rule (kpi_definitions.md section 1)
    nat = acct["natural_sign"].reindex(gl["account_id"]).to_numpy()
    out.append(
        _res(
            "ledger_sign_convention",
            "gl_journal_line",
            int((gl["amount"].to_numpy() * nat < 0).sum()),
            "revenue lines are positive and every other line negative",
            "ledger lines against the natural sign",
        )
    )
    # the chart of accounts is the configured one
    cfg_acct = pd.DataFrame(raw["accounts"]).set_index("account_id")
    same = (
        list(acct.index) == list(cfg_acct.index)
        and (acct["pnl_line"] == cfg_acct["pnl_line"]).all()
        and (acct["behavior"] == cfg_acct["behavior"]).all()
        and (acct["natural_sign"] == cfg_acct["natural_sign"]).all()
        and (acct["is_above_ebitda"] == cfg_acct["ebitda"]).all()
    )
    out.append(
        _res(
            "chart_of_accounts",
            "dim_account",
            0 if same else 1,
            "dim_account equals the configured chart of accounts",
            "difference between dim_account and config.yaml",
        )
    )
    return out


def allowed_accounts(dim_cost_center: pd.DataFrame, raw: dict) -> dict[int, set[int]]:
    fc = raw["fixed_costs"]
    out = {}
    for row in dim_cost_center.itertuples():
        key = (
            row.cost_center_name.removeprefix("Corporate ")
            if row.function == "corporate"
            else row.function
        )
        out[row.cost_center_id] = {int(a) for a in fc[key]} | {6700}
    return out


def accrual_checks(t: dict[str, pd.DataFrame]) -> list[CheckResult]:
    """Identity 7: each accrual reverses once, in the next period, for the same amount."""
    c = t["cost_transaction"]
    last = int(t["dim_period"]["period_key"].max())
    acc = c[c["document_type"] == "accrual"].set_index("document_id")
    rev = c[c["document_type"] == "accrual_reversal"]
    out = []
    n_rev = rev.groupby("reverses_document_id").size().reindex(acc.index, fill_value=0)
    expect = np.where(acc["period_key"] == last, 0, 1)
    out.append(
        _res(
            "accrual_reversed_once",
            "cost_transaction",
            int((n_rev.to_numpy() != expect).sum()),
            "every accrual has one reversal (none for accruals of the last month, left open)",
            "accruals without exactly one reversal",
            open_accruals=int((acc["period_key"] == last).sum()),
        )
    )
    src = acc.reindex(rev["reverses_document_id"].astype("int64"))
    nxt = src["period_key"].to_numpy()
    nxt = np.where(nxt % 100 == 12, (nxt // 100 + 1) * 100 + 1, nxt + 1)
    bad = (
        src["period_key"].isna().to_numpy()
        | (nxt != rev["period_key"].to_numpy())
        | (cents(src["amount_abs"]) != cents(rev["amount_abs"]))
        | (src["cost_center_id"].to_numpy() != rev["cost_center_id"].to_numpy())
        | (src["account_id"].to_numpy() != rev["account_id"].to_numpy())
    )
    out.append(
        _res(
            "accrual_reversal_matches",
            "cost_transaction",
            int(bad.sum()),
            "each reversal is in the next period with the accrual's amount, center and account",
            "reversals that do not match their accrual",
        )
    )
    other = c[c["document_type"] != "accrual_reversal"]["reverses_document_id"].notna().sum()
    out.append(
        _res(
            "reversal_link_only_on_reversals",
            "cost_transaction",
            int(other),
            "only reversals point to another document",
            "non-reversal documents point to another document",
        )
    )
    return out


def plan_checks(t: dict[str, pd.DataFrame], raw: dict) -> list[CheckResult]:
    """Identity 9: plan amounts equal their drivers; versions cover the right months."""
    out = []
    cutoff = {v["version"]: v["cutoff_month"] for v in raw["company_forecast"]["versions"]}
    for name in ("budget_sales", "forecast_sales"):
        p = t[name]
        qty = p["quantity"].to_numpy()
        gross = cents(p["gross_revenue"])
        disc = -cents(p["discounts"])
        net = gross - disc
        bad = (
            (gross != np.rint(qty * p["list_price"].to_numpy() * 100))
            | (disc != np.rint(gross * p["discount_rate"].to_numpy()))
            | (-cents(p["materials"]) != np.rint(qty * p["unit_material_cost"].to_numpy() * 100))
            | (-cents(p["labor"]) != np.rint(qty * p["unit_labor_cost"].to_numpy() * 100))
            | (-cents(p["freight"]) != np.rint(qty * p["unit_freight_cost"].to_numpy() * 100))
            | (-cents(p["commissions"]) != np.rint(net * p["commission_rate"].to_numpy()))
        )
        out.append(
            _res(
                "plan_amounts_match_drivers",
                name,
                int(bad.sum()),
                "every plan amount equals its drivers (same arithmetic as invoice lines)",
                "plan rows whose amounts differ from their drivers",
            )
        )
        pl = t["product_price_list"].set_index(["product_id", "fiscal_year"])["list_price"]
        listed = pl.reindex(pd.MultiIndex.from_arrays([p["product_id"], p["fiscal_year"]]))
        out.append(
            _res(
                "plan_list_price",
                name,
                int((listed.to_numpy() != p["list_price"].to_numpy()).sum()),
                "plans use the price list of their year",
                "plan rows with another list price",
            )
        )
    for name in ("budget_sales", "budget_fixed_cost", "forecast_sales", "forecast_fixed_cost"):
        p = t[name]
        month = p["period_key"].to_numpy() % 100
        bad = int((p["period_key"].to_numpy() // 100 != p["fiscal_year"].to_numpy()).sum())
        if name.startswith("forecast"):
            cut = p["plan_version"].map(cutoff).to_numpy()
            bad += int((month <= cut).sum())
        out.append(
            _res(
                "plan_months_in_version",
                name,
                bad,
                "rows lie in their fiscal year and, for a forecast, after its cutoff month",
                "rows outside their version's months",
            )
        )
    fb = t["budget_fixed_cost"].groupby(["fiscal_year", "cost_center_id", "account_id"]).size()
    out.append(
        _res(
            "fixed_budget_full_year",
            "budget_fixed_cost",
            int((fb != 12).sum()),
            "each planned cost center x account has 12 budget months per year",
            "cost center x account x year with another number of months",
        )
    )
    prod = t["dim_product"].set_index("product_id")
    for name in ("budget_sales", "forecast_sales"):
        p = t[name]
        launch = prod["launch_period"].reindex(p["product_id"]).fillna(0).to_numpy()
        stop = prod["discontinue_period"].reindex(p["product_id"]).fillna(999999).to_numpy()
        pk = p["period_key"].to_numpy()
        out.append(
            _res(
                "plan_within_product_life",
                name,
                int(((pk < launch) | (pk >= stop)).sum()),
                "products are planned only inside their life",
                "plan rows outside the product's life",
            )
        )
    return out


def volume_checks(t: dict[str, pd.DataFrame], cfg) -> list[CheckResult]:
    """Counts against the config targets (warning level: calibrated, not forced)."""
    demo = cfg.raw["entities_demo"]
    actual = {
        "sales_transactions": len(t["sales_transaction"]),
        "cost_transactions": len(t["cost_transaction"]),
    }
    out = []
    for key, n in actual.items():
        target = cfg.count(demo[key])
        rel = abs(n - target) / target
        ok = rel <= 0.10
        out.append(
            CheckResult(
                "volume_vs_target",
                key,
                ok,
                f"{n:,} vs target {target:,} ({rel:+.1%})"
                if ok
                else f"{n:,} vs target {target:,}, off by {rel:.1%} (tolerance 10%)",
                severity=WARNING,
                details={"actual": n, "target": target, "relative_gap": rel},
            )
        )
    return out


def validate_performance_dataset(t: dict[str, pd.DataFrame], cfg) -> QualityReport:
    report = validate_dataset(CONTRACTS, t, project="04-sdl-performance")
    report.extend(sales_checks(t))
    report.extend(ledger_checks(t, cfg.raw))
    report.extend(accrual_checks(t))
    report.extend(plan_checks(t, cfg.raw))
    report.extend(volume_checks(t, cfg))
    return report


def curated_checks(
    t: dict[str, pd.DataFrame], curated: dict[str, pd.DataFrame], cfg
) -> list[CheckResult]:
    """The curated layer must reproduce the raw facts and plans to the cent (nothing lost in SQL),
    and price-volume-mix must decompose every change without residual."""
    pnl, psm = curated["pnl_month"], curated["product_segment_month"]
    gl, st = t["gl_journal_line"], t["sales_transaction"]
    out: list[CheckResult] = []

    def diff(x: pd.Series, y: pd.Series) -> int:
        """Keys whose values differ, a key missing on one side counting as zero."""
        j = pd.concat([x.rename("x"), y.rename("y")], axis=1).fillna(0)
        return int((j["x"] != j["y"]).sum())

    def by(df, keys, col):
        return (
            pd.Series(cents(df[col].fillna(0.0)), index=df.index)
            .groupby([df[k] for k in keys])
            .sum()
        )

    keys = ["period_key", "cost_center_id", "account_id"]
    out.append(
        _res(
            "curated_reconciles",
            "pnl_month",
            diff(by(pnl, keys, "actual"), by(gl, keys, "amount")),
            "month x cost center x account actuals reconcile with the ledger",
            "month x cost center x account actuals differ from the ledger",
        )
    )

    fixed = pnl[pnl["behavior"] == "fixed"]
    for scen, plan in (("budget", "budget_fixed_cost"), ("forecast", "forecast_fixed_cost")):
        p = t[plan]
        if scen == "forecast":  # only the reference version of each month reaches pnl_month
            ref = pnl.drop_duplicates("period_key").set_index("period_key")["forecast_version"]
            p = p[p["plan_version"].to_numpy() == p["period_key"].map(ref).to_numpy()]
        out.append(
            _res(
                "curated_reconciles",
                "pnl_month",
                diff(by(fixed, keys, scen), by(p, keys, "amount")),
                f"fixed-cost {scen} reconciles with {plan}",
                f"fixed-cost {scen} values differ from {plan}",
            )
        )

    k2 = ["period_key", "product_id", "segment_id"]
    st_net = st.assign(net=st["net_amount"])
    bad = diff(by(psm, k2, "act_net_revenue"), by(st_net, k2, "net"))
    bad += int(psm["act_quantity"].sum() != st["quantity"].sum())
    bad += int(psm["bud_quantity"].sum() != t["budget_sales"]["quantity"].sum())
    out.append(
        _res(
            "curated_reconciles",
            "product_segment_month",
            bad,
            "net revenue and units reconcile with the invoice lines and the budget",
            "product x segment x month values differ from the invoices or the budget",
        )
    )

    rev_lines = pnl["pnl_line"].isin(["gross_revenue", "deductions"])
    rev = pnl[rev_lines]
    var = pnl[(pnl["behavior"] == "variable") & ~rev_lines]
    pk = ["period_key"]
    pairs = [
        (by(rev, pk, "actual"), by(psm, pk, "act_net_revenue")),
        (by(var, pk, "actual"), by(psm, pk, "act_variable_cost")),
        (by(rev, pk, "budget"), by(psm, pk, "bud_net_revenue")),
    ]
    gap = pd.concat([(x - y).abs() for x, y in pairs], axis=1).fillna(0).max(axis=1)
    # each product x segment row is rounded to the cent: a month may differ by half a cent a row
    tol = (psm.groupby("period_key").size() / 2).reindex(gap.index, fill_value=0)
    out.append(
        _res(
            "curated_tables_agree",
            "pnl_month",
            int((gap > tol).sum()),
            "monthly net revenue and variable costs agree between pnl_month and "
            f"product_segment_month (max gap {int(gap.max())} cents)",
            "month(s): pnl_month and product_segment_month disagree beyond rounding",
        )
    )

    months = pnl.drop_duplicates("period_key")
    first = cfg.raw["company_forecast"]["versions"][0]["cutoff_month"]
    blank = months["forecast_version"].isna()
    bad = int((blank != (months["month"] <= first)).sum())
    bad += int(pnl.loc[pnl["forecast_version"].isna(), "forecast"].notna().sum())
    out.append(
        _res(
            "forecast_reference_months",
            "pnl_month",
            bad,
            "only January to March have no reference forecast, and their forecast is blank",
            "rows break the reference forecast rule",
        )
    )

    pv = curated.get("pvm_component")
    if pv is not None:
        resid = (
            pv["change"] - pv[["volume", "mix", "price", "cost", "new_lost"]].sum(axis=1)
        ).abs()
        out.append(
            _res(
                "pvm_reconciles",
                "pvm_component",
                int((resid > 1e-4).sum()),
                f"every price-volume-mix row sums to its change ({len(pv)} rows)",
                "price-volume-mix rows leave a residual",
            )
        )
    return out
