"""Render KPI catalogs and the mandatory synthetic-data labelling for docs and Power BI."""

from __future__ import annotations

from sdl.analytics_core.kpi import KpiRegistry

BRAND = "SIGNAL & STRUCTURE | Synthetic Decision Lab"
SYNTHETIC_BANNER = (
    "Synthetic data for portfolio demonstration. Results are simulated and are not outcomes "
    "from any real organization."
)


def _direction(higher_is_better: bool | None) -> str:
    return {True: "higher is better", False: "lower is better", None: "neither (context)"}[
        higher_is_better
    ]


def kpi_catalog_markdown(registry: KpiRegistry, title: str = "KPI Catalog", intro: str = "") -> str:
    """Summary table plus one section per KPI: definition, formula, grain, filters, behavior."""
    lines = [f"# {title}", "", f"_{SYNTHETIC_BANNER}_", ""]
    if intro:
        lines += [intro.strip(), ""]
    lines += [
        "| Key | Name | Unit | Grain | Display folder |",
        "|---|---|---|---|---|",
    ]
    for k in registry:
        lines.append(f"| `{k.key}` | {k.name} | {k.unit} | {k.grain} | {k.display_folder} |")
    for k in registry:
        lines += [
            "",
            f"### {k.name} (`{k.key}`)",
            "",
            f"- **Definition:** {k.definition}",
            f"- **Formula:** {k.formula}",
            f"- **Grain:** {k.grain}. **Unit:** {k.unit}. "
            f"**Direction:** {_direction(k.higher_is_better)}.",
            f"- **Display folder:** {k.display_folder}",
        ]
        if k.filters:
            lines.append(f"- **Filters and scope:** {k.filters}")
        if k.behavior:
            lines.append(f"- **Expected behavior:** {k.behavior}")
    return "\n".join(lines) + "\n"
