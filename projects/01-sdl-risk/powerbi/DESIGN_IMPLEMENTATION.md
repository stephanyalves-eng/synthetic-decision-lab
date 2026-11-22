# SDL Risk: report redesign (header, navigation, Home page)

Implemented 2026-11-22 against the approved reference image and the Stephany Alves Design System tokens in `docs/design-system/`. It is a visual and navigation change only: the semantic model, the DAX, the relationships and the KPI logic were not touched (checked by a test, see "Regression"). Synthetic data only.

## What changed

| Area | Change | Where |
|---|---|---|
| Header | 56 px Deep Forest band on every page that is the page-title text box itself (full width, title centered in Newsreader), with the official monogram, "Stephany Alves / SIGNAL & STRUCTURE" and a Home button on top of it | `build_chrome.py` `header()` |
| Navigation | Five-tab row under the header (Executive Overview, Risk Matrix, Due Diligence, Audit & Remediation, Supplier Detail), current page highlighted, with the data-status chip beside it | `build_chrome.py` `header()` |
| Home page | New first page and the page the report opens on: hero text, four capability labels, "Navigate the solution" with five cards that open pages, and a data / coverage / model strip read from the configuration | `build_chrome.py` `home_page()` |
| Page names | "Supplier Risk Segmentation" became "Supplier Risk Matrix" and "Audit Findings & Remediation" became "Audit & Remediation", to match the brief | `report/pages.yaml` |
| Layout | Slicers, KPI cards and charts moved down to make room for the header (frame below); KPI cards 80 px tall; methodology text boxes resized | `report/pages.yaml` |
| Tables | Alternating rows in Ivory 2 (`sa-paper`) and Sage 100, headers in Deep Forest, horizontal row lines only | `build_pages.py` (table objects) |
| Charts | Month axis title removed (the chart title names it), smaller month labels; theme data colors reordered so the four risk bands read forest, sage, ochre, red | `build_pages.py`, `build_theme.py` |
| Cards | Card fill is Ivory 2 and corner radius 6 (the `radius-md` token) | `build_theme.py` |

Page frame (1280 x 720): header 0 to 56, navigation 58 to 88, slicers 104 to 152, KPI row 160 to 240, primary charts 250 to 456, secondary row 468 to 684, footer 692 to 716.

## Colors: tokens, not the values pasted in the brief

`CLAUDE.md` rule 7 says Power BI colors come only from the imported tokens, and the brief says to use production tokens where they differ. They do. Every color in the new files is looked up in `docs/design-system/tokens.json`.

| Name in the brief | Brief | Used (token) |
|---|---|---|
| Deep Forest | `#06402B` | `#0B302B` (`sa-forest-900`) |
| Muted Sage | `#8FAF9E` | `#8FA99D` (`sa-sage-500`) |
| Warm Ivory | `#F6F3E8` | `#F5F4EC` (`sa-ivory`) |
| Ivory 2 | `#FBF9F4` | `#FBFAF6` (`sa-paper`) |
| Stone | `#E7E2D9` | `#D6D8D2` (`sa-gray-200`) |
| Graphite | `#2B2F2E` | `#101714` (`sa-near-black`) |
| Mist | `#A6B0A9` | `#BDC1BB` (`sa-gray-300`, not used on screen) |
| Light-green table row | `#E4F0E6` suggested | `#E4ECE7` (`sa-sage-100`) |
| Mineral Bronze | `#C9733A` | no token; the only bronze on screen is the one inside the official logo (`#A56B45`) |

Risk bands use the theme's first four data colors in band order: Low `#1E5246` (forest 700), Medium `#8FA99D` (sage), High `#C49A45` (data-viz ochre), Critical `#A63A2A` (error 600). Band names stay in the legend, so color is not the only cue. Contrast ratios for these were not computed in this change.

## Cover image

The Home page cover uses `assets/brand/Checklist de Compliance com Escudo Verde.png` (1774 x 887, supplied by the project owner): a compliance checklist, a green shield with a check mark and a gavel. `build_cover.py` writes a copy, `compliance-checklist-shield-blended.png`, whose left, top and bottom-left edges fade to the Ivory token (the original stays untouched beside it). The copy is registered as `compliance-checklist-shield.png` byte for byte (a test compares the files) and placed at x 640, y 56, 640 x 320, with its cream left half fading into the page background beside the text. It replaces the earlier Deep Forest panel with the large monogram. Inspected in Desktop 2.159: the image renders at that position and the text beside it stays legible. The supplied image's cream was slightly warmer than the page Ivory and left a faint edge; the blended copy removes it (checked on screen). The screenshot `screenshots/01-home.jpg` shows it.

## Logo

The monogram is the project's own vector, `assets/brand/sa-monogram-c2-forest.svg` (copied from the Cockpit project, which says to use the file as is). The SVG has two fills, forest `#0B302B` and bronze `#A56B45`. On the dark header only the forest fill is replaced with the ivory token; paths and the bronze accent are untouched (a test compares the two files). The PNG "Exemplos de logo SA" in Downloads was not used: it is an AI draft with a watermark and garbled text.

## Fonts

Newsreader (titles), IBM Plex Sans (interface) and IBM Plex Mono (labels) are installed on the author's machine and render in Desktop. Power BI does not bundle them, so a viewer without them sees a fallback. The Segoe UI theme variant is generated but was not imported or inspected.

## Navigation

- Buttons use real page-navigation actions; each Home card is one rounded text box (title and description) with the icon and a transparent button laid over it, so the whole card is clickable (a filled button on top hid the text and icon).
- **Supplier Detail.** It is a hidden drill-through page: opened without a supplier it would show all suppliers combined. Its Home card and its navigation tab therefore open the Risk Matrix, whose tables drill through (right-click a supplier, then Drill through). On the Detail page itself the tab shows as the current page. This is a deviation from "five cards that open the five pages", by design.
- Bookmarks and reset buttons: none existed before and none were added.

## Not done, and why

- **KPI-card and navigation-tab icons.** Not added: they would be extra visuals laid over cards and tabs. Home uses line icons (drawn for this report, 24 px, stroke 1.6) on the capability row, the cards and the metadata strip.
- Header decoration, gradients and shadows: none, by the brief's own rule against decoration without function.
- Mobile layouts (RISK-28) and the Power BI service were not touched.

## File formats learned from Desktop

Hand-written formats were checked against Desktop, as in ADR-013. Findings that mattered: an image visual refers to `RegisteredResources` through `ResourcePackageItem` (PackageType 1) and the files sit under `StaticResources/RegisteredResources`; a button stores `show` in an entry without a selector and its text, fill and outline values in a second entry under `selector: {id: default}` (without that, text and fill were ignored and the buttons rendered as empty boxes); button fill needs `transparency: 0`; empty text boxes serve as rectangles; a text box needs about 14 px of inner padding, or Desktop shows a scroll thumb.

## Regression

`tests/integration/test_risk_powerbi_spec.py` compares the generated project with `validation/baseline_pre_redesign.json`, captured before editing: all 17 semantic-model files, `measures.dax` and `model_spec.yaml` hash identically, and each of the 91 original visuals still exists with the same type, fields and filter count (tooltip fields added earlier are the only additions). The supplier-name card on Supplier Detail changed id (its old id is now the page title) and is matched by type and field. A backup of the earlier pages, theme and generators is in `.backup/pre-redesign-2026-11-22` (git-ignored; the repository has no commits yet).

Screenshots: [screenshots/](screenshots). They are captures of Power BI Desktop 2.159 in edit mode on the demo data (cropped to the report canvas). Verification results are in `validation/VALIDATION_LOG.md` (run 7).
