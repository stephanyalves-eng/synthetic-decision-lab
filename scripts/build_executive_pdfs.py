# ruff: noqa: E501
"""Build the PDF of each project's executive summary and A3 improvement report.

The PDFs are typeset from the committed Markdown (`projects/NN-sdl-<name>/reports/executive/`) in the
SA Design System 2.0 (docs/design-system/v2/tokens.json), following the layout of the one-page briefs:
a Deep Forest header band with the C2 monogram, Ivory canvas, Warm Ivory cards, Mineral Bronze section
marks, Newsreader and IBM Plex. No figure is typed here: every number comes from the Markdown, which is
itself generated from the project outputs. The executive summary is A4 portrait; the A3 report is A3
landscape with the eight boxes in two columns.

    python scripts/build_executive_pdfs.py            # all projects
    python scripts/build_executive_pdfs.py 07 08      # some

Output: projects/NN-sdl-<name>/reports/executive/executive_summary.pdf and a3_improvement_report.pdf
(project 01 has no A3 report). Needs Playwright (Chromium) in the Python that runs this script.
"""

from __future__ import annotations

import html
import json
import re
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
FONTS = REPO / "templates" / "readme-result-card" / "fonts"
SYMBOL = (REPO / "templates" / "executive-pdf" / "sa-monogram-c2-reversed.svg").read_text(
    encoding="utf-8"
)
TOKENS = json.loads((REPO / "docs/design-system/v2/tokens.json").read_text(encoding="utf-8"))
P = TOKENS["primitives"]
D = TOKENS["derived"]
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

PROJECTS = {
    "01": ("01-sdl-risk", "Project 01 · Risk and compliance"),
    "02": ("02-sdl-flow", "Project 02 · Manufacturing"),
    "03": ("03-sdl-control", "Project 03 · Supply chain"),
    "04": ("04-sdl-performance", "Project 04 · Finance and FP&A"),
    "05": ("05-sdl-integrity", "Project 05 · Risk and compliance"),
    "06": ("06-sdl-quality", "Project 06 · Manufacturing quality"),
    "07": ("07-sdl-inventory", "Project 07 · Supply chain"),
    "08": ("08-sdl-liquidity", "Project 08 · Finance and FP&A"),
}
NUMERIC = re.compile(r"^[-+−~]?\s?[\d][\d.,]*\s?(%|M|K|h|pt|pts|pp|CU|days|x)?$")


def esc(s: str) -> str:
    return html.escape(s, quote=False)


def inline(s: str) -> str:
    s = esc(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", s)
    return s


def split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse(md: str) -> list[tuple]:
    """Markdown subset used by the executive documents: headings, paragraphs, quotes, lists, tables."""
    lines = md.replace("\r\n", "\n").split("\n")
    blocks: list[tuple] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif line.startswith("# "):
            blocks.append(("h1", line[2:].strip()))
            i += 1
        elif line.startswith("## "):
            blocks.append(("h2", line[3:].strip()))
            i += 1
        elif line.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").strip())
                i += 1
            blocks.append(("note", " ".join(buf)))
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                rows.append(lines[i])
                i += 1
            cells = [split_row(r) for r in rows if not re.match(r"^\|[\s:|-]+\|?$", r)]
            blocks.append(("table", cells[0], cells[1:]))
        elif re.match(r"^- ", line):
            items = []
            while i < len(lines) and re.match(r"^- ", lines[i]):
                items.append(lines[i][2:].strip())
                i += 1
            blocks.append(("ul", items))
        elif re.match(r"^\d+\. ", line):
            items = []
            while i < len(lines) and re.match(r"^\d+\. ", lines[i]):
                items.append(re.sub(r"^\d+\. ", "", lines[i]).strip())
                i += 1
            blocks.append(("ol", items))
        else:
            buf = []
            while (
                i < len(lines)
                and lines[i].strip()
                and not re.match(r"^(#|\||>|- |\d+\. )", lines[i])
            ):
                buf.append(lines[i].strip())
                i += 1
            text = " ".join(buf)
            kind = "note" if text.startswith("*Synthetic") else "p"
            blocks.append((kind, text.strip("*") if kind == "note" else text))
    return blocks


def font_faces() -> str:
    spec = [
        ("Newsreader", 300, "newsreader-latin-300-normal.woff2"),
        ("Newsreader", 400, "newsreader-latin-400-normal.woff2"),
        ("IBM Plex Sans", 400, "ibm-plex-sans-latin-400-normal.woff2"),
        ("IBM Plex Sans", 500, "ibm-plex-sans-latin-500-normal.woff2"),
        ("IBM Plex Sans", 600, "ibm-plex-sans-latin-600-normal.woff2"),
        ("IBM Plex Mono", 400, "ibm-plex-mono-latin-400-normal.woff2"),
        ("IBM Plex Mono", 500, "ibm-plex-mono-latin-500-normal.woff2"),
    ]
    return "".join(
        f"@font-face{{font-family:'{fam}';font-weight:{wt};src:url('{(FONTS / f).as_uri()}')}}\n"
        for fam, wt, f in spec
    )


def symbol_html(size_mm: float) -> str:
    art = SYMBOL[SYMBOL.find("<svg") :]
    art = re.sub(r'\s(width|height)="\d+"', "", art, count=2)
    return f'<span class="sym" style="width:{size_mm}mm;height:{size_mm}mm">{art}</span>'


BASE_CSS = f"""
{font_faces()}
*{{box-sizing:border-box}}
html,body{{margin:0;background:{C["canvas"]}}}
body{{font-family:'IBM Plex Sans',Arial,sans-serif;color:{C["text"]};font-feature-settings:'tnum' 1;
  -webkit-print-color-adjust:exact;print-color-adjust:exact}}
.sym{{display:inline-block;flex:none;line-height:0}}
.sym svg{{width:100%;height:100%;display:block}}
.hdr{{background:{C["forest"]};color:{C["canvas"]};border-radius:2mm;display:flex;gap:5mm;align-items:flex-start}}
.eyebrow{{font-family:'IBM Plex Mono',monospace;font-weight:500;letter-spacing:.08em;text-transform:uppercase;
  color:#C5D3CB;display:flex;align-items:center;gap:2mm}}
.eyebrow i{{width:1.7mm;height:1.7mm;background:{C["bronze"]};display:inline-block}}
.hdr h1{{font-family:'Newsreader',Georgia,serif;font-weight:400;letter-spacing:-.005em;margin:2mm 0 0;line-height:1.15}}
.hdr .side{{margin-left:auto;text-align:right;flex:none;font-family:'IBM Plex Mono',monospace;letter-spacing:.08em;
  text-transform:uppercase;color:#C5D3CB}}
.hdr .side b{{display:block;font-family:'Newsreader',Georgia,serif;font-weight:400;text-transform:none;
  letter-spacing:0;color:{C["canvas"]};margin-top:1mm}}
.note{{background:{C["surface"]};border:1px solid {C["stone"]};border-left:2px solid {C["bronze"]};
  border-radius:1.5mm;color:{C["muted"]};line-height:1.45}}
code{{font-family:'IBM Plex Mono',monospace;font-size:.9em;color:{C["forest"]}}}
strong{{font-weight:600}}
.foot{{display:flex;gap:5mm;align-items:center;border-top:1px solid {C["stone"]};color:{C["muted"]}}}
.foot .wm,.foot .ss{{white-space:nowrap}}
.foot .wm{{font-family:'Newsreader',Georgia,serif;font-size:11pt;color:{C["forest"]}}}
.foot .ss{{font-family:'IBM Plex Mono',monospace;font-weight:500;letter-spacing:.12em;border-left:1px solid {C["stone"]};
  padding-left:2.5mm;color:{C["muted"]}}}
.foot img,.foot .sym{{flex:none}}
"""

LOGO_FOREST = (REPO / "templates" / "readme-result-card" / "sa-monogram-c2-forest.svg").read_text(
    encoding="utf-8"
)


def logo_forest(size_mm: float) -> str:
    art = LOGO_FOREST[LOGO_FOREST.find("<svg") :]
    art = re.sub(r'\s(width|height)="\d+"', "", art, count=2)
    return f'<span class="sym" style="width:{size_mm}mm;height:{size_mm}mm">{art}</span>'


def footer_html(src: str, size_mm: float = 5.5) -> str:
    return (
        f'<div class="foot">{logo_forest(size_mm)}<span class="wm">Stephany Alves</span>'
        f'<span class="ss">SIGNAL &amp; STRUCTURE</span><span style="font-size:6pt;line-height:1.35">{esc(src)}</span></div>'
    )


SUMMARY_CSS = f"""
@page{{size:A4;margin:0}}
body{{font-size:var(--fs,8pt);line-height:1.34}}
.page{{width:210mm;height:297mm;padding:8mm 9mm 6mm;display:flex;flex-direction:column;gap:2.6mm;overflow:hidden}}
.page>*{{flex:none}}
.hdr{{padding:3.6mm 5mm 4mm}}
.hdr .sym{{width:9mm;height:9mm}}
.eyebrow{{font-size:6.2pt}}
.hdr h1{{font-size:14pt;margin-top:1.2mm}}
.hdr .side{{font-size:5.8pt}}
.hdr .side b{{font-size:10pt}}
.note{{font-size:calc(var(--fs,8pt) - .7pt);padding:1.8mm 3mm}}
.cols{{column-count:2;column-gap:5mm;column-fill:balance}}
.sec{{position:relative;border-top:1px solid {C["stone"]};padding-top:1.4mm;margin:2.6mm 0 1.4mm;display:flex;
  align-items:baseline;gap:2mm;break-after:avoid}}
.cols>.sec:first-child{{margin-top:0}}
.sec::before{{content:'';position:absolute;top:-1px;left:0;width:10mm;height:2px;background:{C["bronze"]}}}
.sec .no{{font-family:'IBM Plex Mono',monospace;font-weight:500;font-size:5.8pt;letter-spacing:.08em;color:#8A4A1C}}
.sec h2{{margin:0;font-family:'Newsreader',Georgia,serif;font-size:calc(var(--fs,8pt) + 2.4pt);font-weight:400;line-height:1.2}}
p{{margin:0 0 1.4mm}}
ul,ol{{margin:0 0 1.6mm;padding-left:3.8mm}}
li{{margin-bottom:.8mm}}
li::marker{{font-family:'IBM Plex Mono',monospace;color:#8A4A1C;font-weight:500}}
.kpis{{display:grid;grid-template-columns:repeat(2,1fr);gap:1.6mm;margin:0 0 1.8mm;break-inside:avoid}}
.kpi{{background:{C["surface"]};border:1px solid {C["stone"]};border-radius:1.6mm;padding:1.4mm 2mm}}
.kpi .lb{{font-family:'IBM Plex Mono',monospace;font-size:5pt;letter-spacing:.05em;text-transform:uppercase;
  color:{C["muted"]};line-height:1.25}}
.kpi .v{{font-size:calc(var(--fs,8pt) + 3pt);font-weight:500;letter-spacing:-.02em;margin-top:.6mm;line-height:1.1;
  color:{C["forest"]}}}
table.t{{width:100%;border-collapse:collapse;font-size:calc(var(--fs,8pt) - 1.2pt);margin:0 0 1.8mm}}
table.t tr{{break-inside:avoid}}
table.t th{{font-family:'IBM Plex Mono',monospace;font-weight:500;font-size:4.8pt;letter-spacing:.04em;
  text-transform:uppercase;color:{C["muted"]};text-align:left;padding:.7mm .9mm;border-bottom:1.2px solid {C["forest"]};
  vertical-align:bottom}}
table.t td{{padding:.7mm .9mm;border-bottom:1px solid {C["stone"]};vertical-align:top}}
table.t .n{{text-align:right}}
table.t th.n{{text-align:right}}
.foot{{margin-top:auto;padding-top:1.8mm}}
"""


def render_table(head: list[str], rows: list[list[str]]) -> str:
    ncol = len(head)
    if ncol == 2 and head[0].upper().startswith("KPI") and len(rows) >= 4:
        cards = "".join(
            f'<div class="kpi"><div class="lb">{inline(r[0])}</div><div class="v">{inline(r[1])}</div></div>'
            for r in rows
        )
        return f'<div class="kpis">{cards}</div>'
    numeric_cols = [
        all(NUMERIC.match(r[c].strip()) for r in rows if c < len(r) and r[c].strip())
        and any(r[c].strip() for r in rows if c < len(r))
        for c in range(ncol)
    ]
    th = "".join(
        f'<th class="{"n" if numeric_cols[c] and c else ""}">{inline(h)}</th>'
        for c, h in enumerate(head)
    )
    body = ""
    for r in rows:
        r = r + [""] * (ncol - len(r))
        tds = "".join(
            f'<td class="{"n" if numeric_cols[c] and c else ""}">{inline(v)}</td>'
            for c, v in enumerate(r)
        )
        body += f"<tr>{tds}</tr>"
    return f'<table class="t"><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table>'


def build_summary(key: str, md: str, src: str, fs: float = 8.0) -> str:
    folder, tag = PROJECTS[key]
    blocks = parse(md)
    title = next(b[1] for b in blocks if b[0] == "h1")
    title = re.sub(r"\s*\(demo\)\s*$", "", title)
    name, sep, kind = title.partition(":")
    heading = f"{name}: {kind.strip().capitalize()}" if sep else title
    out = []
    note = ""
    n = 0
    for b in blocks:
        if b[0] == "h1":
            continue
        if b[0] == "note":
            note = note or b[1]
        elif b[0] == "h2":
            n += 1
            out.append(
                f'<div class="sec"><span class="no">{n:02d}</span><h2>{inline(b[1])}</h2></div>'
            )
        elif b[0] in ("p", "ul", "ol", "table"):
            out.append(block_html(b))
    header = (
        f'<div class="hdr">{symbol_html(9)}<div><div class="eyebrow"><i></i>{esc(tag)}</div>'
        f"<h1>{esc(heading)}</h1></div>"
        f'<div class="side">Synthetic data<b>Demo build</b></div></div>'
    )
    foot = footer_html(
        f"Source: {src}. Synthetic data for portfolio demonstration; estimates and simulations are not forecasts.",
        5,
    )
    note_html = f'<div class="note">{inline(note)}</div>' if note else ""
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>'
        f'<style>{BASE_CSS}{SUMMARY_CSS}:root{{--fs:{fs}pt}}</style></head><body><div class="page">'
        f'{header}{note_html}<div class="cols">{"".join(out)}</div>{foot}</div></body></html>'
    )


A3_CSS = f"""
@page{{size:420mm 297mm;margin:0}}
body{{font-size:var(--fs,9pt);line-height:1.38}}
.page{{width:420mm;height:297mm;padding:11mm 13mm 8mm;display:flex;flex-direction:column;gap:4mm;overflow:hidden}}
.page>*{{flex:none}}
.hdr{{padding:5mm 7mm 5.5mm}}
.hdr .sym{{width:14mm;height:14mm}}
.eyebrow{{font-size:8pt}}
.hdr h1{{font-size:22pt}}
.hdr .side{{font-size:7.5pt}}
.hdr .side b{{font-size:14pt}}
.note{{font-size:calc(var(--fs,9pt) - .8pt);padding:2.2mm 3.6mm}}
.meta{{display:grid;grid-template-columns:1.1fr 1.6fr .6fr;gap:4mm}}
.meta>div{{background:{C["surface"]};border:1px solid {C["stone"]};border-radius:2mm;padding:2.4mm 3.6mm}}
.meta .k{{font-family:'IBM Plex Mono',monospace;font-weight:500;font-size:6.6pt;letter-spacing:.08em;
  text-transform:uppercase;color:#8A4A1C}}
.cols.two{{column-count:2}}
.cols{{column-count:3;column-gap:5mm;column-fill:balance}}
.box{{break-inside:avoid;background:{C["surface"]};border:1px solid {C["stone"]};border-radius:2mm;
  padding:3mm 4mm 2.4mm;margin:0 0 3.6mm;position:relative}}
.box::before{{content:'';position:absolute;top:0;left:0;width:12mm;height:2px;background:{C["bronze"]}}}
.box .no{{font-family:'IBM Plex Mono',monospace;font-weight:500;font-size:7pt;letter-spacing:.08em;color:#8A4A1C}}
.box h2{{font-family:'Newsreader',Georgia,serif;font-weight:400;font-size:calc(var(--fs,9pt) + 4.5pt);margin:.4mm 0 1.6mm;
  color:{C["forest"]};line-height:1.15}}
.box p{{margin:0 0 1.6mm}}
.box ul,.box ol{{margin:0 0 1.6mm;padding-left:4.2mm}}
.box li{{margin-bottom:.9mm}}
.box li::marker{{font-family:'IBM Plex Mono',monospace;color:#8A4A1C;font-weight:500}}
.box table.t{{font-size:calc(var(--fs,9pt) - 1.3pt);margin:0 0 1.8mm;width:100%;border-collapse:collapse}}
.box table.t th{{font-family:'IBM Plex Mono',monospace;font-weight:500;font-size:5.6pt;letter-spacing:.05em;
  text-transform:uppercase;color:{C["muted"]};text-align:left;padding:.8mm 1mm;border-bottom:1.3px solid {C["forest"]}}}
.box table.t td{{padding:.9mm 1mm;border-bottom:1px solid {C["stone"]};vertical-align:top}}
.box table.t .n{{text-align:right;white-space:nowrap}}
.box table.t th.n{{text-align:right}}
.box .src{{font-size:calc(var(--fs,9pt) - 1.4pt);color:{C["muted"]}}}
.limit{{border-top:1px solid {C["stone"]};padding-top:2.5mm;font-size:calc(var(--fs,9pt) - .6pt);color:{C["muted"]}}}
.foot{{margin-top:auto;padding-top:2.4mm}}
"""


def block_html(b: tuple) -> str:
    if b[0] == "p":
        t = b[1]
        return (
            f'<p class="src">{inline(t)}</p>' if t.startswith("Sources:") else f"<p>{inline(t)}</p>"
        )
    if b[0] in ("ul", "ol"):
        return f"<{b[0]}>" + "".join(f"<li>{inline(i)}</li>" for i in b[1]) + f"</{b[0]}>"
    if b[0] == "table":
        return render_table(b[1], b[2])
    return ""


def a3_sections(blocks: list[tuple]) -> list[tuple[str, str, list[tuple]]]:
    """Return (number, heading, content blocks) per box; both A3 layouts (## sections or one table)."""
    secs: list[tuple[str, str, list[tuple]]] = []
    if any(b[0] == "h2" for b in blocks):
        cur = None
        for b in blocks:
            if b[0] == "h2":
                m = re.match(r"^(\d+)\.\s*(.*)$", b[1])
                cur = (m.group(1), m.group(2) if m else b[1], [])
                secs.append(cur)
            elif cur is not None and b[0] not in ("h1", "note"):
                cur[2].append(b)
        return secs
    table = next(b for b in blocks if b[0] == "table")
    for r in [table[1]] + table[2]:
        if r and r[0]:
            m = re.match(r"^(\d+)\.\s*(.*)$", re.sub(r"\*\*", "", r[0]))
            if m:
                secs.append((m.group(1), m.group(2), [("p", r[1])]))
    return secs


def build_a3(key: str, md: str, src: str, fs: float = 9.0) -> str:
    folder, tag = PROJECTS[key]
    blocks = parse(md)
    title = next(b[1] for b in blocks if b[0] == "h1")
    title = re.sub(r"\s*\(demo\)\s*$", "", title)
    note = next((b[1] for b in blocks if b[0] == "note"), "")
    # header table of three rows (Title, Scope, Report type), present in the long A3 layout
    meta_rows = {}
    first_table = next((b for b in blocks if b[0] == "table"), None)
    if first_table and any(b[0] == "h2" for b in blocks):
        for r in [first_table[1]] + first_table[2]:
            if len(r) > 1 and r[0]:
                meta_rows[re.sub(r"\*\*", "", r[0])] = r[1]
    secs = a3_sections(blocks)
    limit = ""
    if not any(b[0] == "h2" for b in blocks):
        limit = next((b[1] for b in blocks if b[0] == "p"), "")
    boxes = "".join(
        f'<div class="box"><div class="no">{int(n):02d}</div><h2>{esc(h)}</h2>'
        + "".join(block_html(b) for b in content)
        + "</div>"
        for n, h, content in secs
    )
    meta = ""
    if meta_rows:
        meta = (
            '<div class="meta">'
            + "".join(
                f'<div><div class="k">{esc(k)}</div>{inline(v)}</div>' for k, v in meta_rows.items()
            )
            + "</div>"
        )
    header = (
        f'<div class="hdr">{symbol_html(14)}<div><div class="eyebrow"><i></i>{esc(tag)} · A3 report</div>'
        f"<h1>{esc(title)}</h1></div>"
        f'<div class="side">Synthetic data<b>Demo build</b></div></div>'
    )
    foot = footer_html(
        f"Source: {src}. Synthetic data for portfolio demonstration; simulations are not forecasts.",
        7,
    )
    limit_html = f'<div class="limit">{inline(limit)}</div>' if limit else ""
    return (
        f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>'
        f'<style>{BASE_CSS}{A3_CSS}:root{{--fs:{fs}pt}}</style></head><body><div class="page">{header}'
        f'<div class="note">{inline(note)}</div>{meta}<div class="cols{" two" if not meta_rows else ""}">{boxes}</div>'
        f"{limit_html}{foot}</div></body></html>"
    )


def footer_template(label: str) -> str:
    return (
        '<div style="width:100%;font-size:7px;font-family:monospace;color:#4F615A;letter-spacing:.06em;'
        f'padding:0 12mm;display:flex;justify-content:space-between"><span>{esc(label)}</span>'
        '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>'
    )


def pdf_paths(key: str) -> dict[str, Path]:
    folder = PROJECTS[key][0]
    base = REPO / "projects" / folder / "reports" / "executive"
    return {
        "summary": base / "executive_summary.pdf",
        "a3": base / "a3_improvement_report.pdf",
    }


def render(keys: list[str]) -> None:
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page()
        for key in keys:
            folder = PROJECTS[key][0]
            base = REPO / "projects" / folder / "reports" / "executive"
            jobs = [("summary", "executive_summary")]
            if (base / "a3_improvement_report.md").exists():
                jobs.append(("a3", "a3_improvement_report"))
            for kind, stem in jobs:
                md_path = base / f"{stem}.md"
                src = md_path.relative_to(REPO).as_posix()
                md = md_path.read_text(encoding="utf-8")
                doc = build_summary(key, md, src) if kind == "summary" else build_a3(key, md, src)
                with tempfile.NamedTemporaryFile(
                    "w", suffix=".html", delete=False, encoding="utf-8", dir=base
                ) as fh:
                    fh.write(doc)
                    tmp = Path(fh.name)
                try:
                    page.goto(tmp.as_uri())
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(300)
                    dest = pdf_paths(key)[kind]
                    if kind == "summary":
                        dest = pdf_paths(key)[kind]
                        fs = 8.5
                        while True:
                            tmp.write_text(build_summary(key, md, src, fs), encoding="utf-8")
                            page.goto(tmp.as_uri())
                            page.evaluate("document.fonts.ready")
                            page.wait_for_timeout(200)
                            fits = page.evaluate(
                                "(() => { const p=document.querySelector('.page');"
                                " const c=document.querySelector('.cols');"
                                " return p.scrollHeight <= p.clientHeight + 1"
                                " && c.scrollWidth <= c.clientWidth + 1; })()"
                            )
                            if fits or fs <= 4.5:
                                break
                            fs -= 0.1
                        page.pdf(
                            path=str(dest),
                            width="210mm",
                            height="297mm",
                            print_background=True,
                            prefer_css_page_size=True,
                        )
                        print(
                            key,
                            dest.relative_to(REPO).as_posix(),
                            f"font {fs:.1f}pt" + ("" if fits else " OVERFLOW"),
                        )
                    else:
                        dest = pdf_paths(key)[kind]
                        fs = (
                            12.5
                            if (base / "a3_improvement_report.md")
                            .read_text(encoding="utf-8")
                            .count("\n## ")
                            else 17.0
                        )
                        while True:
                            tmp.write_text(build_a3(key, md, src, fs), encoding="utf-8")
                            page.goto(tmp.as_uri())
                            page.evaluate("document.fonts.ready")
                            page.wait_for_timeout(200)
                            fits = page.evaluate(
                                "(() => { const p=document.querySelector('.page');"
                                " return p.scrollHeight <= p.clientHeight + 1"
                                " && document.querySelector('.cols').scrollWidth"
                                " <= document.querySelector('.cols').clientWidth + 1; })()"
                            )
                            if fits or fs <= 6.5:
                                break
                            fs -= 0.25
                        page.pdf(
                            path=str(dest),
                            width="420mm",
                            height="297mm",
                            print_background=True,
                            prefer_css_page_size=True,
                        )
                        print(
                            key,
                            dest.relative_to(REPO).as_posix(),
                            f"font {fs}pt" + ("" if fits else " OVERFLOW"),
                        )
                finally:
                    tmp.unlink(missing_ok=True)
        browser.close()


if __name__ == "__main__":
    wanted = sys.argv[1:] or sorted(PROJECTS)
    render(wanted)
