"""Build DAX queries that compare the Power BI measures with the Python reference values.

    python projects/07-sdl-inventory/powerbi/validation/build_parity_query.py [--env demo]

Writes validation/parity_<group>_<env>.dax for six groups. Run each query against the open model
(DAX query view in Power BI Desktop, or run_parity.ps1). A query returns one row: the number of
reference rows and, for each measure, the largest absolute difference across all of them. The
reference CSVs are written to 6 decimals, so a difference up to about 5e-7 times the value is an
exact match. A value that is undefined (NaN) in Python must be blank in DAX; that counts as 0 when
it is and as 1 when it is not. A Python 0 against a DAX blank counts as 0 (an empty count or sum).

Groups (reports/quality): year (every KPI x year, kpi_yearly), month (x month, kpi_monthly), window
(no filter, kpi_window), warehouse, category and segment (x member over the whole history).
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
    name = "sdl_inventory_kpis_parity"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, PROJECT / "src/analytics/kpis.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules[name] = mod
        spec.loader.exec_module(mod)
    return sys.modules[name].build_registry()


KPIS = [(k.key, k.name) for k in _registry()]  # the DAX measure carries the registry name
# context column -> (DAX type, filter evaluated per reference row). Reference columns are prefixed
# r_ so they cannot resolve to model columns of the same name.
CONTEXT = {
    "yr": ("INTEGER", "FILTER ( ALL ( Month[Year] ), Month[Year] = [r_yr] )"),
    "pk": ("INTEGER", "FILTER ( ALL ( Month[Period Key] ), Month[Period Key] = [r_pk] )"),
    "wh": (
        "INTEGER",
        "FILTER ( ALL ( Warehouse[Warehouse Id] ), Warehouse[Warehouse Id] = [r_wh] )",
    ),
    "cat": ("INTEGER", "FILTER ( ALL ( Category[Category Id] ), Category[Category Id] = [r_cat] )"),
    "seg": ("STRING", "FILTER ( ALL ( Segment[Segment Id] ), Segment[Segment Id] = [r_seg] )"),
}


def _num(s: str) -> float:
    return SENTINEL if s.strip().lower() in ("", "nan") else float(s)


def _ctx_value(c: str, v) -> str:
    return f'"{v}"' if CONTEXT[c][0] == "STRING" else str(int(v))


def build_query(ctx: list[str], measures: list[tuple[str, str]], rows: list[dict]) -> str:
    """rows: dicts holding each context column and each reference key."""
    cols = ", ".join(
        [f'"r_{c}", {CONTEXT[c][0]}' for c in ctx] + [f'"{k}", DOUBLE' for k, _ in measures]
    )
    data = []
    for r in rows:
        vals = [_ctx_value(c, r[c]) for c in ctx] + [repr(_num(str(r[k]))) for k, _ in measures]
        data.append("    { " + ", ".join(vals) + " }")
    filt = ",\n        ".join(CONTEXT[c][1] for c in ctx)
    if ctx:
        add = ",\n".join(
            f'    "m_{k}", CALCULATE ( [{name}],\n        {filt}\n    )' for k, name in measures
        )
    else:  # the whole window: no filter at all
        add = ",\n".join(f'    "m_{k}", CALCULATE ( [{name}] )' for k, name in measures)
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
    year = [{"yr": r["year"], **r} for r in _read(q / f"kpi_yearly_{env}.csv")]
    month = [{"pk": r["period_key"], **r} for r in _read(q / f"kpi_monthly_{env}.csv")]
    window = _read(q / f"kpi_window_{env}.csv")
    wh = [{"wh": r["warehouse_id"], **r} for r in _read(q / f"kpi_by_warehouse_{env}.csv")]
    cat = [{"cat": r["category_id"], **r} for r in _read(q / f"kpi_by_category_{env}.csv")]
    seg = [{"seg": r["segment_id"], **r} for r in _read(q / f"kpi_by_segment_{env}.csv")]
    return {
        "year": build_query(["yr"], KPIS, year),
        "month": build_query(["pk"], KPIS, month),
        "window": build_query([], KPIS, window),
        "warehouse": build_query(["wh"], KPIS, wh),
        "category": build_query(["cat"], KPIS, cat),
        "segment": build_query(["seg"], KPIS, seg),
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
