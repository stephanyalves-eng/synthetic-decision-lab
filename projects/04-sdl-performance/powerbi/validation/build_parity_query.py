"""Build DAX queries that compare the Power BI measures with the Python reference values.

    python projects/04-sdl-performance/powerbi/validation/build_parity_query.py [--env demo]

Writes validation/parity_<group>_<env>.dax for five groups. Run each query against the open model
(DAX query view in Power BI Desktop, or run_parity.ps1). A query returns one row: the number of
reference rows and, for each measure, the largest absolute difference across all of them. The
reference CSVs are written to 6 decimals, so a difference up to about 5e-7 times the value is an
exact match. A value that is undefined (NaN) in Python must be blank in DAX; that counts as 0 when
it is and as 1 when it is not. A Python 0 against a DAX blank counts as 0 (an empty sum).

Groups: year (27 KPIs x fiscal year), month (x month), unit (x business unit x fiscal year),
segment (x customer segment x fiscal year: the P&L KPIs must be blank), forecast (WAPE and bias of
the four methods at product x month, by horizon and pooled; reports/evaluation/forecast_eval).
"""

from __future__ import annotations

import argparse
import csv
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SENTINEL = -999  # stands for NaN inside the DAX DATATABLE


def _registry():
    name = "sdl_performance_kpis_parity"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, PROJECT / "src/analytics/kpis.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name].build_registry()


KPIS = [(k.key, k.name) for k in _registry()]  # the DAX measure carries the registry name
FORECAST = [  # (reference key, DAX measure); method and statistic from forecast_eval
    ("wape_driver", "WAPE Driver"),
    ("wape_company_budget", "WAPE Company Budget"),
    ("wape_seasonal_naive", "WAPE Seasonal Naive"),
    ("wape_company_forecast", "WAPE Company Forecast"),
    ("bias_driver", "Bias Driver"),
    ("bias_company_budget", "Bias Company Budget"),
]
# context filters, evaluated per reference row (reference columns are prefixed r_ so they cannot
# resolve to model columns of the same name)
FILTERS = {
    "yr": "FILTER ( ALL ( Month[Fiscal Year] ), Month[Fiscal Year] = [r_yr] )",
    "pk": "FILTER ( ALL ( Month[Period Key] ), Month[Period Key] = [r_pk] )",
    "bu": "FILTER ( ALL ( BusinessUnit[Business Unit Id] ), "
    "BusinessUnit[Business Unit Id] = [r_bu] )",
    "seg": "FILTER ( ALL ( Segment[Segment Id] ), Segment[Segment Id] = [r_seg] )",
    # -1 = every horizon pooled ("all" in the evaluation file)
    "hz": "FILTER ( ALL ( Forecast[Horizon (months)] ), "
    "[r_hz] = -1 || Forecast[Horizon (months)] = [r_hz] )",
}


def _num(s: str) -> float:
    return SENTINEL if s.strip().lower() in ("", "nan") else float(s)


def build_query(ctx: list[str], measures: list[tuple[str, str]], rows: list[dict]) -> str:
    """rows: dicts holding each context column (integers) and each reference key."""
    cols = ", ".join([f'"r_{c}", INTEGER' for c in ctx] + [f'"{k}", DOUBLE' for k, _ in measures])
    data = []
    for r in rows:
        vals = [str(int(r[c])) for c in ctx] + [repr(_num(str(r[k]))) for k, _ in measures]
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


def forecast_rows(env: str) -> list[dict]:
    ev = _read(PROJECT / "reports" / "evaluation" / f"forecast_eval_{env}.csv")
    rows: dict[str, dict] = {}
    for r in ev:
        if r["grain"] != "product_month" or r["measure"] != "net_revenue":
            continue
        hz = -1 if r["horizon"] == "all" else int(r["horizon"])
        row = rows.setdefault(r["horizon"], {"hz": hz})
        row[f"wape_{r['method']}"] = r["wape"]
        row[f"bias_{r['method']}"] = r["bias"]
    return list(rows.values())


def groups(env: str) -> dict[str, str]:
    q = PROJECT / "reports" / "quality"
    year = [{"yr": r["fiscal_year"], **r} for r in _read(q / f"kpi_yearly_{env}.csv")]
    month = [{"pk": r["period_key"], **r} for r in _read(q / f"kpi_monthly_{env}.csv")]
    unit = [
        {"yr": r["fiscal_year"], "bu": r["business_unit_id"], **r}
        for r in _read(q / f"kpi_yearly_by_unit_{env}.csv")
    ]
    seg = [
        {"yr": r["fiscal_year"], "seg": r["segment_id"], **r}
        for r in _read(q / f"kpi_yearly_by_segment_{env}.csv")
    ]
    return {
        "year": build_query(["yr"], KPIS, year),
        "month": build_query(["pk"], KPIS, month),
        "unit": build_query(["yr", "bu"], KPIS, unit),
        "segment": build_query(["yr", "seg"], KPIS, seg),
        "forecast": build_query(["hz"], FORECAST, forecast_rows(env)),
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
