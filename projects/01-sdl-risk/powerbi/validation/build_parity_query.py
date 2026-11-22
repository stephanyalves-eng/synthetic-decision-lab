"""Build one DAX query that compares every KPI measure with the Python reference series.

    python projects/01-sdl-risk/powerbi/validation/build_parity_query.py [--env demo]

Writes validation/parity_<env>.dax. Run that query against the open model (DAX query view in
Power BI Desktop, or the Power BI modeling tools). The single result row holds, for each KPI,
the largest absolute difference across all month-ends. The reference CSV is written to 6
decimals, so a difference up to about 5e-7 means an exact match. A KPI that is undefined
(NaN) in Python must be blank in DAX; it counts as 0 if so and 1 if not.
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
SENTINEL = -999  # stands for NaN inside the DAX DATATABLE

KPIS = [
    ("supplier_risk_score", "Avg Risk Score"),
    ("high_risk_supplier_pct", "High-Risk Supplier %"),
    ("dd_completion_rate", "Due Diligence Completion Rate"),
    ("overdue_dd_rate", "Overdue Due Diligence Rate"),
    ("critical_supplier_coverage", "Critical Supplier Coverage"),
    ("open_critical_findings", "Open Critical Findings"),
    ("ca_closure_days", "Corrective Action Closure Days"),
    ("risk_weighted_exposure_usd", "Risk-Weighted Spend Exposure"),
    ("risk_weighted_exposure_pct", "Risk-Weighted Exposure Rate"),
    ("risk_migration_up_pct", "Suppliers Worsened vs 12M Ago"),
]


def _num(s: str) -> float:
    return SENTINEL if s.strip().lower() in ("", "nan") else float(s)


def build_query(csv_path: Path) -> str:
    rows = list(csv.DictReader(csv_path.open(encoding="utf-8")))
    cols = ", ".join(f'"{k}", DOUBLE' for k, _ in KPIS)
    data = []
    for r in rows:
        y, m, d = r["as_of_date"][:10].split("-")
        vals = ", ".join(repr(_num(r[k])) for k, _ in KPIS)
        data.append(f"    {{{int(y)}, {int(m)}, {int(d)}, {vals}}}")
    at = "TREATAS ( { DATE ( [y], [mo], [dd] ) }, 'Date'[Date] )"
    add = ",\n".join(f'    "m_{k}", CALCULATE ( [{name}], {at} )' for k, name in KPIS)
    diffs = ",\n".join(
        f'    "maxdiff_{k}", MAXX ( T, IF ( [{k}] = {SENTINEL}, '
        f"IF ( ISBLANK ( [m_{k}] ), 0, 1 ), ABS ( [m_{k}] - [{k}] ) ) )"
        for k, _ in KPIS
    )
    return (
        "EVALUATE\n"
        f'VAR Ref = DATATABLE ( "y", INTEGER, "mo", INTEGER, "dd", INTEGER, {cols}, {{\n'
        + ",\n".join(data)
        + "\n} )\n"
        f"VAR T = ADDCOLUMNS (\n    Ref,\n{add}\n)\n"
        f'RETURN\nROW (\n    "rows", COUNTROWS ( T ),\n{diffs}\n)\n'
    )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--env", default="demo")
    args = ap.parse_args()
    src = PROJECT / "reports" / "quality" / f"kpi_monthly_{args.env}.csv"
    out = HERE / f"parity_{args.env}.dax"
    out.write_text(build_query(src), encoding="utf-8", newline="\n")
    print(f"wrote {out} from {src.name}")


if __name__ == "__main__":
    main()
