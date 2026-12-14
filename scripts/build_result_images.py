"""Build the README result image of each SDL project (1600 x 900 PNG).

One card per project, in the SA Design System 2.0 (docs/design-system/v2/tokens.json): Ivory 2 canvas,
Warm Ivory panel, Deep Forest as the one highlighted series, Mist for context, Newsreader / IBM Plex.
Every figure on a card comes from the project's generated executive summary (or KPI snapshot); the test
tests/integration/test_readme_result_images.py checks each quoted figure against those files.
The Project 8 chart is read from its committed scenario CSV.

    python scripts/build_result_images.py            # all eight
    python scripts/build_result_images.py 04 08      # some

Output: projects/NN-sdl-<name>/assets/readme/result-card.png
"""

from __future__ import annotations

import html
import json
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TPL = REPO / "templates" / "readme-result-card"
TOKENS = json.loads((REPO / "docs/design-system/v2/tokens.json").read_text(encoding="utf-8"))
P = TOKENS["primitives"]
D = TOKENS["derived"]
W, H = 1600, 900

# Token colours only (docs/design-system/v2/tokens.json).
C = {
    "canvas": P["ivory-2"],
    "surface": P["warm-ivory"],
    "stone": P["stone"],
    "text": P["graphite"],
    "muted": D["text-muted"],
    "forest": P["deep-forest"],
    "sage": P["muted-sage"],
    "mist": P["mist"],
    "bronze": P["mineral-bronze"],
    "border": D["border-strong"],
}

NOTE = "Synthetic data, demo build. Estimates and simulations are not forecasts."


def mil(x: float) -> str:
    return f"{x / 1e6:.2f} M".replace("-", "−")


def scenario_bars() -> list[dict]:
    import pandas as pd

    path = REPO / "projects/08-sdl-liquidity/reports/evaluation/scenario_kpi_demo.csv"
    df = pd.read_csv(path)
    mean = df[df.kpi_key == "min_cash"].set_index("run_key")["mean"]
    names = {
        "S0": "S0 Baseline",
        "S1": "S1 Customers pay later",
        "S2": "S2 Top customers slip",
        "S3": "S3 Revenue shock",
        "S4": "S4 Supplier terms",
        "S5": "S5 Severe combined",
        "S5+L1": "S5+L1 Collect faster",
        "S5+L2": "S5+L2 Defer capex",
        "S5+L3": "S5+L3 Stretch payables",
        "S5+L4": "S5+L4 All three levers",
    }
    out = []
    for k, label in names.items():
        cls = "ctx" if k == "S0" else ("alt" if "+L" in k else "hi")
        out.append(
            {"label": label, "value": float(mean[k]), "text": mil(float(mean[k])), "cls": cls}
        )
    return out


# facts: exact strings that must appear in the project's executive summary / KPI snapshot.
CARDS: dict[str, dict] = {
    "01": {
        "dir": "01-sdl-risk",
        "tag": "Project 01 · Risk and compliance",
        "name": "SDL Risk",
        "statement": "Open critical findings more than doubled in two years.",
        "lead": "Average supplier risk score moved from 22.1 to 23.1, and 11.2% of suppliers sit in the High or Critical bands.",
        "chart_title": "Open critical findings",
        "chart": {
            "kind": "v",
            "items": [
                {"label": "Jan 2024", "value": 25, "text": "25", "cls": "ctx"},
                {"label": "Dec 2025", "value": 59, "text": "59", "cls": "hi"},
            ],
        },
        "tiles": [
            ("23.1", "Average risk score, from 22.1 in Jan 2024"),
            ("11.2%", "Suppliers in High or Critical"),
            ("USD 65.4 M", "Risk weighted spend exposure, 22.9% of spend"),
        ],
        "foot": "A high score is a reason to look closer, not proof of misconduct. " + NOTE,
        "facts": ["59", "25", "23.1", "22.1", "11.2%", "65.4", "22.9%"],
    },
    "02": {
        "dir": "02-sdl-flow",
        "tag": "Project 02 · Manufacturing",
        "name": "SDL Flow",
        "statement": "Line 3 loses the most time: 31.6% OEE and 72.3% of orders on time.",
        "lead": "Starved time is the largest loss, 40.7% of planned production time. ASSEMBLE is the constraint on Line 3.",
        "chart_title": "OEE by line, whole 12 month window",
        "chart": {
            "kind": "h",
            "max": 60,
            "items": [
                {"label": "Plant", "value": 42.4, "text": "42.4%", "cls": "ctx"},
                {"label": "Line 1", "value": 50.1, "text": "50.1%", "cls": "ctx"},
                {"label": "Line 2", "value": 44.0, "text": "44.0%", "cls": "ctx"},
                {"label": "Line 3", "value": 31.6, "text": "31.6%", "cls": "hi"},
            ],
        },
        "tiles": [
            ("72.3%", "Line 3 orders on time, against 98.0% and 97.4% on Lines 1 and 2"),
            ("77.6%", "ASSEMBLE utilization on Line 3, with one machine"),
            ("7.8 h", "Shorter lead time with one more ASSEMBLE machine (simulated)"),
        ],
        "foot": NOTE,
        "facts": [
            "42.4%",
            "50.1%",
            "44.0%",
            "31.6%",
            "72.3%",
            "98.0%",
            "97.4%",
            "40.7%",
            "77.6%",
            "7.8",
        ],
    },
    "03": {
        "dir": "03-sdl-control",
        "tag": "Project 03 · Supply chain",
        "name": "SDL Control",
        "statement": "About a third of supplier lines cause two thirds of late deliveries.",
        "lead": "Chronically late and erratic suppliers, an estimated segment, carry 31.6% of received lines and 68.0% of the late ones.",
        "chart_title": "Chronically late and erratic suppliers (estimate)",
        "chart": {
            "kind": "h",
            "max": 100,
            "items": [
                {"label": "Share of received lines", "value": 31.6, "text": "31.6%", "cls": "ctx"},
                {"label": "Share of late lines", "value": 68.0, "text": "68.0%", "cls": "hi"},
            ],
        },
        "tiles": [
            ("74.0%", "Purchase order OTIF: on time 79.2%, in full 93.4%"),
            ("72.6%", "OTIF at DC South, the weakest of four distribution centres"),
            (
                "2.10 pp",
                "Fill rate gained from three extra days of safety stock in an outage (simulated)",
            ),
        ],
        "foot": "The segment is a review list, not a verdict. " + NOTE,
        "facts": ["74.0%", "79.2%", "93.4%", "31.6%", "68.0%", "72.6%", "2.10"],
    },
    "04": {
        "dir": "04-sdl-performance",
        "tag": "Project 04 · Finance and FP&A",
        "name": "SDL Performance",
        "statement": "Volume, not price, explains most of the EBITDA miss against budget.",
        "lead": "Over FY2023 to FY2025 EBITDA came in 5.44 M CU under budget. Volume accounts for 88.6% of the variance.",
        "chart_title": "EBITDA against budget, M CU",
        "chart": {
            "kind": "h",
            "items": [
                {"label": "Volume", "value": -4.82, "text": "−4.82", "cls": "hi"},
                {"label": "Variable cost per unit", "value": -1.22, "text": "−1.22", "cls": "ctx"},
                {"label": "Price", "value": -0.38, "text": "−0.38", "cls": "ctx"},
                {"label": "Fixed costs", "value": -0.14, "text": "−0.14", "cls": "ctx"},
                {"label": "Mix", "value": 0.43, "text": "+0.43", "cls": "ctx"},
                {"label": "New and lost products", "value": 0.68, "text": "+0.68", "cls": "ctx"},
            ],
        },
        "tiles": [
            ("13.9%", "EBITDA margin in FY2025, from 15.1% in FY2023"),
            ("3.76 M", "EBITDA lost in FY2026 if input costs rise 10% (simulated)"),
            ("1.30 M", "Recovered by a 3% price increase on top (simulated)"),
        ],
        "foot": "Total EBITDA against budget: 5.44 M CU under. " + NOTE,
        "facts": [
            "5.44 M",
            "88.6%",
            "4.82 M",
            "1.22 M",
            "0.38 M",
            "0.14 M",
            "0.43 M",
            "0.68 M",
            "13.9%",
            "15.1%",
            "3.76",
            "1.30",
        ],
    },
    "05": {
        "dir": "05-sdl-integrity",
        "tag": "Project 05 · Risk and compliance",
        "name": "SDL Integrity",
        "statement": "Rules catch most planted patterns, and the model adds the ghost vendors.",
        "lead": "Alerts cover 5.4% of invoices. Cases on alerted invoices end with a finding in 71.1% of cases, against 10.5% on the rest.",
        "chart_title": "Detection on test months, % (estimate)",
        "chart": {
            "kind": "h",
            "max": 100,
            "row": 42,
            "items": [
                {"head": "Recall"},
                {"label": "Rules", "value": 87.3, "text": "87.3%", "cls": "hi"},
                {"label": "Isolation Forest", "value": 53.8, "text": "53.8%", "cls": "alt"},
                {"head": "Precision"},
                {"label": "Rules", "value": 23.3, "text": "23.3%", "cls": "hi"},
                {"label": "Isolation Forest", "value": 16.8, "text": "16.8%", "cls": "alt"},
                {"head": "Ghost vendor invoices"},
                {"label": "Rules", "value": 58.8, "text": "58.8%", "cls": "hi"},
                {"label": "Isolation Forest", "value": 100.0, "text": "100.0%", "cls": "alt"},
            ],
        },
        "tiles": [
            ("5.4%", "Invoices alerted: 13,562 of 252,129"),
            ("71.1%", "Cases on alerted invoices that end with a finding"),
            ("78.2%", "Test exposure found by rules ranked by severity (simulated)"),
        ],
        "foot": "Suspicion is not fraud; labels come from the generator. " + NOTE,
        "facts": [
            "5.4%",
            "13,562",
            "252,129",
            "71.1%",
            "10.5%",
            "23.3%",
            "87.3%",
            "16.8%",
            "53.8%",
            "100.0%",
            "58.8%",
            "78.2%",
        ],
    },
    "06": {
        "dir": "06-sdl-quality",
        "tag": "Project 06 · Manufacturing quality",
        "name": "SDL Quality",
        "statement": "Stabilizing unstable processes removes the most cost of poor quality.",
        "lead": "First pass yield is 98.94%. Cost of poor quality is 1,926,308 CU, 0.67% of production cost.",
        "chart_title": "Cost of poor quality removed per year by lever, CU (simulated)",
        "chart": {
            "kind": "h",
            "items": [
                {
                    "label": "Stabilize unstable streams",
                    "value": 119038,
                    "text": "119,038",
                    "cls": "hi",
                },
                {"label": "Reduce variation", "value": 68085, "text": "68,085", "cls": "ctx"},
                {"label": "Centre the process", "value": 10543, "text": "10,543", "cls": "ctx"},
            ],
        },
        "tiles": [
            ("51", "Capable streams, of 84 that pass every statistical gate (180 in all)"),
            ("99.0%", "Planted process changes found by Western Electric rules, 3.4% false alarms"),
            ("79.9%", "Of the cost comes from attribute defects"),
        ],
        "foot": NOTE,
        "facts": [
            "98.94%",
            "1,926,308",
            "0.67%",
            "84 streams pass every gate",
            "51 of them are capable",
            "180 streams",
            "99.0%",
            "3.4%",
            "119,038",
            "68,085",
            "10,543",
            "79.9%",
        ],
    },
    "07": {
        "dir": "07-sdl-inventory",
        "tag": "Project 07 · Supply chain",
        "name": "SDL Inventory",
        "statement": "A better replenishment policy lowers simulated annual cost by 413,100 CU.",
        "lead": "Service level is 98.8% with 5.0 inventory turns. Working capital exposure is 5.7% of inventory value.",
        "chart_title": "Simulated annual total cost, CU",
        "chart": {
            "kind": "v",
            "items": [
                {"label": "Current policy", "value": 4347158, "text": "4,347,158", "cls": "ctx"},
                {
                    "label": "Optimized policy",
                    "value": 4347158 - 413100,
                    "text": "3,934,058",
                    "cls": "hi",
                },
            ],
            "note": "413,100 CU lower, 95% interval 399,500 to 426,700",
        },
        "tiles": [
            ("98.8%", "Service level in 2025, with 5.0 inventory turns"),
            ("653,402 CU", "Working capital exposure, 5.7% of inventory value"),
            ("86.7%", "Holdout error for intermittent demand, against 30.7% overall"),
        ],
        "foot": "The 721,968 CU theoretical saving is a different quantity and is not added. "
        + NOTE,
        "facts": [
            "98.8%",
            "5.0",
            "653,402",
            "5.7%",
            "413,100",
            "4,347,158",
            "399,500",
            "426,700",
            "86.7%",
            "30.7%",
            "721,968",
        ],
    },
    "08": {
        "dir": "08-sdl-liquidity",
        "tag": "Project 08 · Finance and FP&A",
        "name": "SDL Liquidity",
        "statement": "Customers paying ten days later cut mean lowest cash from 6.88 M to 1.91 M.",
        "lead": "The severe combined stress opens a funding gap of 9.28 M CU. All three levers together cut it to 4.15 M.",
        "chart_title": "Mean lowest cash, next 13 weeks, M CU",
        "chart": {"kind": "h", "items": scenario_bars, "row": 33},
        "tiles": [
            (
                "4.5%",
                "Thirteen week forecast error in the backtest, against 13.3% and 10.4% for two baselines",
            ),
            ("95.2%", "Simulations that breach the minimum cash policy when customers pay later"),
            ("8.22 M", "Closing cash at the end of 2025: 2.4 weeks of cover, no revolver drawn"),
        ],
        "foot": "A funding gap is a shortfall against the minimum cash policy. " + NOTE,
        "facts": [
            "2.4 weeks",
            "8,219,773",
            "6,878,355",
            "1,910,352",
            "95.2%",
            "9,281,922",
            "4,153,219",
            "4.5%",
            "13.3%",
            "10.4%",
        ],
    },
}


def esc(s: str) -> str:
    s = re.sub(r"(\d) (M|CU|pp|h)\b", "\\1\u00a0\\2", s)
    return html.escape(s, quote=True)


def hbars(items: list[dict], vmax: float | None, row: int = 46, width: int = 792) -> str:
    longest = max(len(i["label"]) for i in items if "label" in i)
    label_w = max(150, min(360, int(longest * 13.2) + 28))
    vals = [i["value"] for i in items if "value" in i]
    lo, hi = min(0.0, min(vals)), (vmax if vmax else max(vals))
    hi = max(hi, max(vals))
    value_w = 110
    plot_w = width - label_w - value_w * (1 if lo >= 0 else 2)
    left = label_w + (value_w if lo < 0 else 0)
    scale = plot_w / (hi - lo)
    x0 = left + (-lo) * scale
    y = 0
    parts = []
    segs: list[list[int]] = []
    for it in items:
        if "head" in it:
            parts.append(f'<text x="0" y="{y + 30}" class="grp">{esc(it["head"])}</text>')
            y += 42
            segs.append([])
            continue
        if not segs:
            segs.append([])
        if not segs[-1]:
            segs[-1] = [y, y]
        segs[-1][1] = y + row
        w = abs(it["value"]) * scale
        x = x0 if it["value"] >= 0 else x0 - w
        bh = max(row - 16, 14)
        parts.append(f'<text x="0" y="{y + row / 2 + 8}" class="lab">{esc(it["label"])}</text>')
        parts.append(
            f'<rect x="{x:.1f}" y="{y + 8}" width="{w:.1f}" height="{bh}" class="bar {it["cls"]}"/>'
        )
        if it["value"] >= 0:
            parts.append(
                f'<text x="{x + w + 10:.1f}" y="{y + row / 2 + 8}" class="val">{esc(it["text"])}</text>'
            )
        else:
            parts.append(
                f'<text x="{x - 10:.1f}" y="{y + row / 2 + 8}" class="val" text-anchor="end">{esc(it["text"])}</text>'
            )
        y += row
    for a, b in segs:
        if b > a:
            parts.append(f'<line x1="{x0:.1f}" x2="{x0:.1f}" y1="{a}" y2="{b}" class="zero"/>')
    return f'<svg viewBox="0 0 {width} {y}" width="{width}" height="{y}">{"".join(parts)}</svg>'


def vbars(items: list[dict], note: str | None, width: int = 792, height: int = 330) -> str:
    top, bottom = 90, 44
    ph = height - top - bottom
    vmax = max(i["value"] for i in items)
    n = len(items)
    slot = width / n
    bw = min(220, slot * 0.5)
    parts = []
    for k, it in enumerate(items):
        h = it["value"] / vmax * ph
        x = k * slot + (slot - bw) / 2
        y = top + ph - h
        parts.append(
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw:.1f}" height="{h:.1f}" class="bar {it["cls"]}"/>'
        )
        parts.append(
            f'<text x="{x + bw / 2:.1f}" y="{y - 12:.1f}" class="val" text-anchor="middle">{esc(it["text"])}</text>'
        )
        parts.append(
            f'<text x="{x + bw / 2:.1f}" y="{height - 10}" class="lab" text-anchor="middle">{esc(it["label"])}</text>'
        )
    parts.append(f'<line x1="0" x2="{width}" y1="{top + ph}" y2="{top + ph}" class="zero"/>')
    if note:
        parts.append(f'<text x="{width}" y="22" class="note" text-anchor="end">{esc(note)}</text>')
    return f'<svg viewBox="0 0 {width} {height}" width="{width}" height="{height}">{"".join(parts)}</svg>'


def build_html(card: dict) -> str:
    chart = card["chart"]
    items = chart["items"]() if callable(chart["items"]) else chart["items"]
    if chart["kind"] == "h":
        n = len(items)
        row = chart.get("row") or (
            92 if n <= 2 else 80 if n == 3 else 68 if n == 4 else 52 if n <= 6 else 46
        )
        svg = hbars(items, chart.get("max"), row)
    else:
        svg = vbars(items, chart.get("note"))
    tiles = "".join(
        f'<div class="tile"><span class="v">{esc(v)}</span><span class="l">{esc(label)}</span></div>'
        for v, label in card["tiles"]
    )
    fonts = TPL / "fonts"
    css = f"""
@font-face{{font-family:'Newsreader';font-weight:300;src:url('{(fonts / "newsreader-latin-300-normal.woff2").as_uri()}')}}
@font-face{{font-family:'Newsreader';font-weight:400;src:url('{(fonts / "newsreader-latin-400-normal.woff2").as_uri()}')}}
@font-face{{font-family:'IBM Plex Sans';font-weight:400;src:url('{(fonts / "ibm-plex-sans-latin-400-normal.woff2").as_uri()}')}}
@font-face{{font-family:'IBM Plex Sans';font-weight:500;src:url('{(fonts / "ibm-plex-sans-latin-500-normal.woff2").as_uri()}')}}
@font-face{{font-family:'IBM Plex Sans';font-weight:600;src:url('{(fonts / "ibm-plex-sans-latin-600-normal.woff2").as_uri()}')}}
@font-face{{font-family:'IBM Plex Mono';font-weight:400;src:url('{(fonts / "ibm-plex-mono-latin-400-normal.woff2").as_uri()}')}}
@font-face{{font-family:'IBM Plex Mono';font-weight:500;src:url('{(fonts / "ibm-plex-mono-latin-500-normal.woff2").as_uri()}')}}
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;background:{C["canvas"]}}}
body{{font-family:'IBM Plex Sans',sans-serif;color:{C["text"]};-webkit-font-smoothing:antialiased}}
.card{{width:{W}px;height:{H}px;padding:56px 72px 44px;display:flex;flex-direction:column;background:{C["canvas"]}}}
header{{display:flex;align-items:center;justify-content:space-between;height:64px}}
.brand{{display:flex;align-items:center;gap:18px}}
.brand img{{width:58px;height:58px}}
.brand .n{{font-size:26px;font-weight:500;line-height:1.1}}
.mono{{font-family:'IBM Plex Mono',monospace;font-weight:500;letter-spacing:.08em;text-transform:uppercase}}
.brand .s{{font-size:20px;color:{C["muted"]}}}
.tag{{font-size:22px;color:{C["forest"]};border:1.5px solid {C["border"]};border-radius:2px;padding:8px 16px}}
.rule{{height:1.5px;background:{C["stone"]};margin:18px 0 0}}
main{{flex:1;display:grid;grid-template-columns:560px minmax(0,1fr);gap:56px;padding-top:30px;min-height:0}}
.eyebrow{{font-size:22px;color:{C["muted"]};margin-bottom:20px}}
.statement{{font-family:'Newsreader',serif;font-weight:300;font-size:52px;line-height:1.12;color:{C["forest"]};letter-spacing:-.01em}}
.lead{{font-size:27px;line-height:1.38;color:{C["muted"]};margin-top:28px}}
main > div:first-child{{display:flex;flex-direction:column}}
.src{{margin-top:auto;font-size:20px;color:{C["muted"]};line-height:1.5}}
.src span{{text-transform:none;letter-spacing:0;font-weight:400;font-size:21px}}
.panel{{background:{C["surface"]};border:1.5px solid {C["stone"]};border-radius:4px;padding:26px 32px 28px;display:flex;flex-direction:column;min-height:0}}
.cap{{font-size:22px;color:{C["muted"]};margin-bottom:18px}}
.chart{{flex:1;display:flex;flex-direction:column;justify-content:center}}
.chart svg{{width:100%;height:auto}}
svg text{{font-family:'IBM Plex Sans',sans-serif;fill:{C["text"]}}}
svg .lab{{font-size:25px}}
svg .val{{font-family:'IBM Plex Mono',monospace;font-weight:500;font-size:24px}}
svg .grp{{font-family:'IBM Plex Mono',monospace;font-weight:500;font-size:22px;letter-spacing:.08em;text-transform:uppercase;fill:{C["muted"]}}}
svg .note{{font-size:24px;fill:{C["muted"]}}}
svg .zero{{stroke:{C["text"]};stroke-width:1.5}}
svg .bar.hi{{fill:{C["forest"]}}}
svg .bar.ctx{{fill:{C["mist"]}}}
svg .bar.alt{{fill:{C["sage"]}}}
.tiles{{display:grid;grid-template-columns:repeat(3,1fr);gap:20px;border-top:1.5px solid {C["stone"]};padding-top:20px;margin-top:16px}}
.tile{{display:flex;flex-direction:column;gap:6px}}
.tile .v{{font-family:'IBM Plex Sans',sans-serif;font-weight:600;font-size:38px;color:{C["forest"]};font-variant-numeric:tabular-nums;line-height:1.1}}
.tile .l{{font-size:22px;line-height:1.28;color:{C["muted"]}}}
footer{{display:flex;justify-content:space-between;align-items:flex-end;margin-top:20px;font-size:21px;color:{C["muted"]}}}
footer .bz{{display:inline-block;width:12px;height:12px;background:{C["bronze"]};margin-right:12px}}
"""
    body = f"""
<section class="card">
  <header>
    <div class="brand"><img src="{(TPL / "sa-monogram-c2-forest.svg").as_uri()}" alt="">
      <div><div class="n">Stephany Alves</div><div class="s mono">Signal &amp; Structure</div></div></div>
    <div class="tag mono">{esc(card["tag"])}</div>
  </header>
  <div class="rule"></div>
  <main>
    <div>
      <p class="eyebrow mono">{esc(card["name"])} · main result</p>
      <h1 class="statement">{esc(card["statement"])}</h1>
      <p class="lead">{esc(card["lead"])}</p>
      <p class="src mono">Source<br><span>reports/executive/executive_summary.md</span></p>
    </div>
    <div class="panel">
      <p class="cap mono">{esc(card["chart_title"])}</p>
      <div class="chart">{svg}</div>
      <div class="tiles">{tiles}</div>
    </div>
  </main>
  <footer><span><span class="bz"></span>{esc(card["foot"])}</span></footer>
</section>"""
    return f"<!doctype html><html><head><meta charset='utf-8'><style>{css}</style></head><body>{body}</body></html>"


def out_path(key: str) -> Path:
    return REPO / "projects" / CARDS[key]["dir"] / "assets" / "readme" / "result-card.png"


def render(keys: list[str]) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        for key in keys:
            html_text = build_html(CARDS[key])
            with tempfile.NamedTemporaryFile(
                "w", suffix=".html", delete=False, encoding="utf-8", dir=TPL
            ) as fh:
                fh.write(html_text)
                tmp = Path(fh.name)
            try:
                page.goto(tmp.as_uri())
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(300)
                issues = page.evaluate(
                    """() => { const out=[]; const c=document.querySelector('.card').getBoundingClientRect();
                    document.querySelectorAll('.card *').forEach(e=>{const r=e.getBoundingClientRect();
                    if(r.width&&(r.right>c.right-40||r.bottom>c.bottom-20||r.left<c.left+40)) out.push(e.tagName+' '+(e.className.baseVal??e.className)+' '+(e.textContent||'').slice(0,30));});
                    const p=document.querySelector('.panel'); if(p.scrollHeight>p.clientHeight+2) out.push('panel overflow '+(p.scrollHeight-p.clientHeight));
                    const l=document.querySelector('main > div'); if(l.scrollHeight>l.clientHeight+2) out.push('left overflow');
                    return out; }"""
                )
                dest = out_path(key)
                dest.parent.mkdir(parents=True, exist_ok=True)
                page.screenshot(path=str(dest))
                print(
                    key, dest.relative_to(REPO), "ISSUES: " + "; ".join(issues) if issues else "ok"
                )
            finally:
                tmp.unlink(missing_ok=True)
        browser.close()


if __name__ == "__main__":
    wanted = sys.argv[1:] or sorted(CARDS)
    render(wanted)
