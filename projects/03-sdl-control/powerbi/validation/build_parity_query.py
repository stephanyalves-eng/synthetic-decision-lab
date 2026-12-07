"""Build DAX queries that compare the Power BI measures with the Python reference values.

    python projects/03-sdl-control/powerbi/validation/build_parity_query.py [--env demo]

Writes validation/parity_<group>_<env>.dax for five groups. Run each query against the open model
(DAX query view in Power BI Desktop, or run_parity.ps1). A query returns one row: the number of
reference rows and, for each measure, the largest absolute difference across all of them. The
reference CSVs are written to 6 decimals, so a difference up to about 5e-7 times the value is an
exact match. A value that is undefined (NaN) in Python must be blank in DAX; that counts as 0 when
it is and as 1 when it is not.

Groups: whole (21 KPIs, no filter: includes shipments that arrived in the warm-up, as Python does),
month (21 KPIs x month), warehouse (x DC x month), category (x category x month; shipment KPIs must
be blank), supplier (x the first 20 suppliers, whole window).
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
    name = "sdl_control_kpis_parity"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, PROJECT / "src/analytics/kpis.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name].build_registry()


KPIS = [(k.key, k.name) for k in _registry()]  # the DAX measure carries the registry name
# context filters, evaluated per reference row (reference columns are prefixed r_ so they cannot
# resolve to model columns of the same name)
FILTERS = {
    "ym": "FILTER ( ALL ( Month[Year-Month] ), Month[Year-Month] = [r_ym] )",
    "wh": "FILTER ( ALL ( Warehouse[Warehouse Id] ), Warehouse[Warehouse Id] = [r_wh] )",
    "cat": "FILTER ( ALL ( Category[Category] ), Category[Category] = [r_cat] )",
    "sup": "FILTER ( ALL ( Supplier[Supplier Id] ), Supplier[Supplier Id] = [r_sup] )",
}
INTS = {"wh", "sup"}


def _num(s: str) -> float:
    return SENTINEL if s.strip().lower() in ("", "nan") else float(s)


def _lit(col: str, v) -> str:
    return str(int(v)) if col in INTS else '"' + str(v) + '"'


def build_query(ctx: list[str], measures: list[tuple[str, str]], rows: list[dict]) -> str:
    """rows: dicts holding each context column and each reference key."""
    cols = ", ".join(
        [f'"r_{c}", {"INTEGER" if c in INTS else "STRING"}' for c in ctx]
        + [f'"{k}", DOUBLE' for k, _ in measures]
    )
    if not ctx:  # DATATABLE needs at least one column besides the values: add a row label
        cols = '"r_row", STRING, ' + cols
    data = []
    for r in rows:
        vals = [_lit(c, r[c]) for c in ctx] + [repr(_num(str(r[k]))) for k, _ in measures]
        if not ctx:
            vals = ['"all"', *vals]
        data.append("    { " + ", ".join(vals) + " }")
    if ctx:
        filt = ",\n        ".join(FILTERS[c] for c in ctx)
        add = ",\n".join(
            f'    "m_{k}", CALCULATE ( [{name}],\n        {filt}\n    )' for k, name in measures
        )
    else:
        add = ",\n".join(f'    "m_{k}", [{name}]' for k, name in measures)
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
    whole = _read(q / f"kpi_whole_{env}.csv")
    month = [{"ym": r["year_month"], **r} for r in _read(q / f"kpi_monthly_{env}.csv")]
    wh = [
        {"ym": r["year_month"], "wh": int(r["warehouse"]), **r}
        for r in _read(q / f"kpi_monthly_by_warehouse_{env}.csv")
    ]
    cat = [
        {"ym": r["year_month"], "cat": r["category"], **r}
        for r in _read(q / f"kpi_monthly_by_category_{env}.csv")
    ]
    sup = [
        {"sup": int(r["supplier_id"]), **r} for r in _read(q / f"kpi_by_supplier_sample_{env}.csv")
    ]
    return {
        "whole": build_query([], KPIS, whole),
        "month": build_query(["ym"], KPIS, month),
        "warehouse": build_query(["ym", "wh"], KPIS, wh),
        "category": build_query(["ym", "cat"], KPIS, cat),
        "supplier": build_query(["sup"], KPIS, sup),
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
