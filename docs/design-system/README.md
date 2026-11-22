# Design system

**Status: tokens imported (2026-11-22).** Source of truth is the personal brand "Stephany Alves Design System" (concept SIGNAL & STRUCTURE, direction B "Strategic Systems"). The earlier "SA Portfolio" system (`Portfolio_Dados\identidade_visual\tokens.css`, teal `#147366` family) was discarded by the owner in October 2026 and is **not** used.

## Imported files (verbatim copies, do not edit)

| File | Content | SHA-256 (first 16) |
|---|---|---|
| [tokens.json](tokens.json) | Conceptual tokens v1.0.0: palette, semantic aliases (light and dark), type scale, spacing, shape, data-viz | `74172E1F02F3D68F` |
| [colors.md](colors.md) | Color spec with HEX/RGB/contrast, extended palette v1.1, proportion rule | `297EA80A550604E7` |
| [colors.css](colors.css) | CSS custom properties, including extended teal/apricot/stone | `33568D17F42EECC5` |
| [dataviz.css](dataviz.css) | Categorical, sequential, diverging and performance-meaning colors | `C41671EDD308B5B1` |

Source: `Downloads\Stephany Alves Design System.zip` (dated 2026-10-23; the owner's official artifact is `claude.ai/artifact/J2KNDV4KhP1VZq1e7s9Lm2`). The newer `stephany-alves-design-system.html` (2026-11-09) was spot-checked and uses the same palette values. To update, replace the files and the hashes above; `tests/unit/test_design_tokens.py` will flag structural breakage.

## Rules that bind Power BI work (from the system's readme)

- Proportion 60% warm neutrals, 25% forest, 10% sage, at most 5% Signal Green. Signal 500 only on dark grounds; Signal 700 for text or icons on light.
- Page ground Ivory `#F5F4EC`; cards White with 1px `#D6D8D2` border, 4px radius, no shadows, no colored left-border accents. Charts, images, frames: 0 radius.
- Data viz: rows-only gridlines, labelled axes, zero baseline, direct labels, one highlighted series with others in `--dv-context`. Color by business meaning (`--dv-favorable` / `--dv-unfavorable`), never by sign, and never color alone: add an arrow glyph or word.
- Categorical series use `--dv-cat-1..8` in order without skipping.
- Type: IBM Plex Sans for UI/data, IBM Plex Mono for eyebrows and axis labels, Newsreader only for statements. No emoji, no exclamation marks, no promotional adjectives.
- Illustrative data must be labelled as such (matches DATA_GOVERNANCE.md).

## Verified finding

Recomputing WCAG contrast from the hex values: Signal 700 `#16804F` on Ivory `#F5F4EC` is **4.495:1**, which the brand's `colors.md` rounds to 4.5:1. It is a hair below AA for body text. In reports, place Signal 700 text on White or Paper cards (both pass), or use it only for large text on Ivory. This is a note for the brand owner, not something this project changes.

## Power BI considerations

- Power BI Desktop does not bundle IBM Plex. Reports must either rely on the viewer having it installed or accept the fallback `Segoe UI`. Decide when the theme is built; record in DECISIONS.md.
- The theme JSON is not generated yet. It will be derived mechanically from `tokens.json` (data colors from `dv-cat-*`, good/neutral/bad from `dv-favorable` / `dv-neutral` / `dv-unfavorable`, backgrounds from the light semantic aliases) so no new hex values are introduced.
- The system has no Power BI platform guide (`platforms.md` covers Tableau, Looker Studio and others), so Power BI mappings are our own interpretation and must be reviewed visually in Power BI Desktop before being called aligned.
