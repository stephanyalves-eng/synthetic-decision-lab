# Color specification

CMYK values are mathematical approximations from sRGB — validate against your print profile (e.g. FOGRA39 / GRACoL) before production print. Contrast ratios computed per WCAG 2.x.

| Name | Token | HEX | RGB | HSL | CMYK (approx.) | Family | vs Ivory | vs Deep Forest |
|---|---|---|---|---|---|---|---|---|
| Deep Forest | --sa-forest-900 | #0B302B | 11, 48, 43 | 172° 63% 12% | 77 0 10 81 | Primary | 12.9:1 | 1.0:1 |
| Dark Green | --sa-forest-800 | #123D35 | 18, 61, 53 | 169° 54% 15% | 70 0 13 76 | Primary | 10.9:1 | 1.2:1 |
| Forest 700 | --sa-forest-700 | #1E5246 | 30, 82, 70 | 166° 46% 22% | 63 0 15 68 | Primary | 8.1:1 | 1.6:1 |
| Forest 600 | --sa-forest-600 | #2F6B5B | 47, 107, 91 | 164° 39% 30% | 56 0 15 58 | Primary | 5.6:1 | 2.3:1 |
| Forest 500 | --sa-forest-500 | #4A8574 | 74, 133, 116 | 163° 29% 41% | 44 0 13 48 | Primary | 3.9:1 | 3.3:1 |
| Forest 950 | --sa-forest-950 | #082420 | 8, 36, 32 | 171° 64% 9% | 78 0 11 86 | Primary | 14.8:1 | 1.1:1 |
| Sage 600 | --sa-sage-600 | #6E8A7E | 110, 138, 126 | 154° 11% 49% | 20 0 9 46 | Secondary | 3.4:1 | 3.8:1 |
| Muted Sage | --sa-sage-500 | #8FA99D | 143, 169, 157 | 152° 13% 61% | 15 0 7 34 | Secondary | 2.3:1 | 5.7:1 |
| Sage 300 | --sa-sage-300 | #B8C9C0 | 184, 201, 192 | 148° 14% 75% | 8 0 4 21 | Secondary | 1.6:1 | 8.3:1 |
| Sage 200 | --sa-sage-200 | #D2DED7 | 210, 222, 215 | 145° 15% 85% | 5 0 3 13 | Secondary | 1.3:1 | 10.3:1 |
| Sage 100 | --sa-sage-100 | #E4ECE7 | 228, 236, 231 | 142° 17% 91% | 3 0 2 7 | Secondary | 1.1:1 | 11.9:1 |
| Signal Green | --sa-signal-500 | #35D58A | 53, 213, 138 | 152° 66% 52% | 75 0 35 16 | Accent | 1.7:1 | 7.5:1 |
| Signal 600 | --sa-signal-600 | #22B472 | 34, 180, 114 | 153° 68% 42% | 81 0 37 29 | Accent | 2.4:1 | 5.3:1 |
| Signal 700 | --sa-signal-700 | #16804F | 22, 128, 79 | 152° 71% 29% | 83 0 38 50 | Accent | 4.5:1 | 2.9:1 |
| Soft Mint | --sa-mint-300 | #B9E8CF | 185, 232, 207 | 148° 51% 82% | 20 0 11 9 | Accent | 1.2:1 | 10.5:1 |
| Warm White | --sa-paper | #FBFAF6 | 251, 250, 246 | 48° 38% 97% | 0 0 2 2 | Neutral | 1.1:1 | 13.7:1 |
| Warm Ivory | --sa-ivory | #F5F4EC | 245, 244, 236 | 53° 31% 94% | 0 0 4 4 | Neutral | 1.0:1 | 12.9:1 |
| Soft Gray | --sa-gray-100 | #E8E9E5 | 232, 233, 229 | 75° 8% 91% | 0 0 2 9 | Neutral | 1.1:1 | 11.7:1 |
| Gray 200 | --sa-gray-200 | #D6D8D2 | 214, 216, 210 | 80° 7% 84% | 1 0 3 15 | Neutral | 1.3:1 | 9.9:1 |
| Mid Gray | --sa-gray-500 | #858B86 | 133, 139, 134 | 130° 3% 53% | 4 0 4 45 | Neutral | 3.2:1 | 4.1:1 |
| Dark Gray | --sa-gray-700 | #454C48 | 69, 76, 72 | 146° 5% 28% | 9 0 5 70 | Neutral | 8.0:1 | 1.6:1 |
| Charcoal | --sa-charcoal | #262D2A | 38, 45, 42 | 154° 8% 16% | 16 0 7 82 | Neutral | 12.8:1 | 1.0:1 |
| Near Black | --sa-near-black | #101714 | 16, 23, 20 | 154° 18% 8% | 30 0 13 91 | Neutral | 16.5:1 | 1.3:1 |
| Success | --sa-success-600 | #1F7A4F | 31, 122, 79 | 152° 59% 30% | 75 0 35 52 | Semantic | 4.8:1 | 2.7:1 |
| Warning | --sa-warning-600 | #9A6412 | 154, 100, 18 | 36° 79% 34% | 0 35 88 40 | Semantic | 4.5:1 | 2.9:1 |
| Error | --sa-error-600 | #A63A2A | 166, 58, 42 | 8° 60% 41% | 0 65 75 35 | Semantic | 5.8:1 | 2.2:1 |
| Info | --sa-info-600 | #2E5F80 | 46, 95, 128 | 204° 47% 34% | 64 26 0 50 | Semantic | 6.2:1 | 2.1:1 |

## Extended palette (v1.1)

| Name | Token | HEX | vs Ivory | vs Near Black | Use |
|---|---|---|---|---|---|
| Teal | --sa-teal-600 | #00705E | 5.5:1 | 3.0:1 | Large color fields, covers, section grounds. Ivory text. |
| Teal 700 | --sa-teal-700 | #005A4C | 7.4:1 | 2.2:1 | Teal hover/press, teal text on light. |
| Apricot | --sa-apricot-200 | #F6D7A7 | 1.3:1 | 13.2:1 | One focal module/stage per view. Near-black text. |
| Apricot 400 | --sa-apricot-400 | #E8B878 | 1.6:1 | 10.0:1 | Apricot borders, hover. |
| Stone | --sa-stone-200 | #E4E0D1 | 1.2:1 | 13.8:1 | Warm module fill: diagram nodes, steps, chips. |
| Stone 300 | --sa-stone-300 | #D3CEBC | 1.4:1 | 11.5:1 | Stone borders, hover. |

Added from reference 6 — only hues not already covered (deep forest, ivory and near-black already existed). Proportion: teal and apricot come out of the forest and signal budgets, not on top of them. Apricot is a *focus* color, not a status color.

## Usage & background compatibility

- **Deep Forest / Dark Green** — brand anchor, dark surfaces, primary buttons on light, headline ink. Use Ivory or Signal 500 on top.
- **Forest 700/600/500** — hover states, chart primary series, secondary dark panels. 700+ carries Ivory text (AA).
- **Sage family** — surfaces (100/200), structural lines and secondary series (300/500). Sage 500 text only on Deep Forest (large text or labels).
- **Signal 500** — the single highlight: active node, key data point, focus ring, one CTA on dark. Never as body text on light grounds (fails contrast).
- **Signal 700** — the light-ground version of Signal for text/links/icons.
- **Soft Mint** — selection, subtle highlight fill behind text on light; hover for signal button.
- **Neutrals** — Ivory is the default page; Warm White for raised areas; pure White only for cards inside dashboards. Near Black is the body ink (not pure #000).
- **Semantic** — always pair with an icon and words. Tints (100) for backgrounds; 600 for text/icons on light; 300 for text on dark.

## Proportion
60% warm neutrals · 25% forest · 10% sage · ≤5% signal. Dark-led compositions (covers, hero) may invert neutrals and forest.
