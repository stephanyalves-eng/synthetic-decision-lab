"""Builds the Signal & Structure portfolio media: narrated videos, subtitles, GIFs, thumbnails, covers.

Run with the system Python (needs playwright + Chromium and Pillow; ffmpeg comes from PATH or imageio_ffmpeg):

    python docs/media/video/src/build_media.py video 01      # one project video + SRT/VTT
    python docs/media/video/src/build_media.py gif 01
    python docs/media/video/src/build_media.py thumb 01
    python docs/media/video/src/build_media.py covers
    python docs/media/video/src/build_media.py scripts       # narration scripts (markdown)

The narration audio (docs/media/video/audio/NN-*.mp3) was generated once from the texts in storyboards.py
with the ElevenLabs voice "Stephany's clone" and is committed, so rendering needs no account or credits.
All visuals are real captures from projects/*/powerbi/screenshots and the committed result cards.
Brand: Stephany Alves Design System 2.0 tokens (forest, sage, ivory, bronze), Newsreader and IBM Plex.
"""

from __future__ import annotations

import html as htmlmod
import io
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from PIL import Image, ImageDraw
from storyboards import PROJECTS

ROOT = Path(__file__).resolve().parents[4]
OUT = ROOT / "docs" / "media" / "video"
FONTS = ROOT / "templates" / "readme-result-card" / "fonts"
MONO_SVG = (ROOT / "templates" / "readme-result-card" / "sa-monogram-c2-forest.svg").read_text(
    encoding="utf-8"
)
W, H, FPS = 1920, 1080, 30
LEAD, TAIL = 0.6, 1.5
XF = 0.45  # cross fade between scenes and shots, seconds

C = {
    "forest": "#06402B",
    "sage": "#8FAF9E",
    "ivory": "#F6F3E8",
    "bronze": "#C97A3A",
    "ivory2": "#FBF9F4",
    "stone": "#E7E2D9",
    "graphite": "#2B2F2E",
    "mist": "#A6B0A9",
    "muted": "#4F615A",
    "border": "#6F857A",
}
RGB = {k: tuple(int(v[i : i + 2], 16) for i in (1, 3, 5)) for k, v in C.items()}

# Crops of the captures to the report canvas (the project 7 and 8 captures include app chrome).
CROPS = {"02": (10, 8, 1410, 832), "07": (0, 0, 800, 462), "08": (38, 120, 1033, 672)}
# The result card is shown whole: its charts run to the card edge, so any side zoom would cut labels.
CARD_REGIONS = [(0, 0, 1, 1)]


def ffmpeg() -> str:
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg

    return imageio_ffmpeg.get_ffmpeg_exe()


# --------------------------------------------------------------------------------------- timing
def audio_duration(mp3: Path) -> float:
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(mp3)], capture_output=True, text=True)
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def norm(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


@dataclass
class Tok:
    text: str
    norm: str
    para: int
    start: float = 0.0
    end: float = 0.0
    mark: int | None = None


@dataclass
class Mark:
    value: str
    label: str
    kind: str
    first: int
    last: int
    t0: float = 0.0
    t1: float = 0.0


@dataclass
class Cue:
    start: float
    end: float
    para: int
    text: str
    html: str


@dataclass
class Timeline:
    toks: list[Tok]
    cues: list[Cue]
    marks: list[Mark]
    para_start: dict[int, float]
    para_end: dict[int, float]
    total: float


def align_tokens(toks: list[Tok], words: list[dict], dur: float) -> int:
    """Gives every narration token the start and end the speech recognizer measured for that word.

    Tokens the recognizer wrote differently (numbers, hyphens) are placed between their matched
    neighbours in proportion to their length. Returns how many tokens matched exactly."""
    sw = [norm(w["text"]) for w in words]
    sm = SequenceMatcher(None, [t.norm for t in toks], sw, autojunk=False)
    known: dict[int, tuple[float, float]] = {}
    for a, b, n in sm.get_matching_blocks():
        for k in range(n):
            known[a + k] = (float(words[b + k]["start"]), float(words[b + k]["end"]))
    i, n_tok, prev_end = 0, len(toks), 0.0
    while i < n_tok:
        if i in known:
            toks[i].start, toks[i].end = known[i]
            prev_end = known[i][1]
            i += 1
            continue
        j = i
        while j < n_tok and j not in known:
            j += 1
        nxt = known[j][0] if j < n_tok else dur
        span, t = max(nxt - prev_end, 0.0), prev_end
        wts = [len(toks[k].norm) + 1 for k in range(i, j)]
        for k, wt in zip(range(i, j), wts, strict=True):
            toks[k].start = t
            t += span * wt / sum(wts)
            toks[k].end = t
        i = j
    for k in range(1, n_tok):
        toks[k].start = max(toks[k].start, toks[k - 1].start)
        toks[k].end = max(toks[k].end, toks[k].start)
    return len(known)


def find_phrase(toks: list[Tok], phrase: str, lo: int = 0) -> int:
    want = [norm(w) for w in phrase.split()]
    have = [t.norm for t in toks]
    for k in range(lo, len(have) - len(want) + 1):
        if have[k : k + len(want)] == want:
            return k
    raise ValueError(f"phrase not in the narration after token {lo}: {phrase!r}")


def split_lines(words: list[str]) -> list[list[int]]:
    if len(" ".join(words)) <= 52:
        return [list(range(len(words)))]
    best = min(
        range(1, len(words)),
        key=lambda k: max(len(" ".join(words[:k])), len(" ".join(words[k:]))),
    )
    return [list(range(best)), list(range(best, len(words)))]


def make_cue(toks: list[Tok], idx: list[int]) -> Cue:
    words = [toks[k].text for k in idx]
    lines = split_lines(words)
    text = "\n".join(" ".join(words[i] for i in ln) for ln in lines)

    def one(i: int) -> str:
        w = htmlmod.escape(words[i])
        return f'<span class="hl">{w}</span>' if toks[idx[i]].mark is not None else w

    html = "<br>".join(" ".join(one(i) for i in ln) for ln in lines)
    first, last = toks[idx[0]], toks[idx[-1]]
    return Cue(
        first.start + LEAD - 0.15,
        min(last.end, last.start + 1.2) + LEAD + 0.25,
        first.para,
        text,
        html,
    )


def build_cues(toks: list[Tok]) -> list[Cue]:
    phrases: list[list[int]] = []
    cur: list[int] = []
    for k, t in enumerate(toks):
        cur.append(k)
        if k + 1 == len(toks) or toks[k + 1].para != t.para or t.text[-1] in ".?:;,":
            phrases.append(cur)
            cur = []

    def size(idx: list[int]) -> int:
        return len(" ".join(toks[k].text for k in idx))

    groups: list[list[int]] = []
    for ph in phrases:
        g = groups[-1] if groups else None
        if (
            g
            and toks[g[-1]].para == toks[ph[0]].para
            and size(g + ph) <= 88
            and not (toks[g[-1]].text[-1] in ".?" and size(g) >= 45)
        ):
            g += ph
        else:
            groups.append(list(ph))
    cues: list[Cue] = []
    for g in groups:
        if size(g) > 100:
            parts = math.ceil(size(g) / 80)
            per = math.ceil(len(g) / parts)
            cues += [make_cue(toks, g[x : x + per]) for x in range(0, len(g), per)]
        else:
            cues.append(make_cue(toks, g))
    for a, b in zip(cues, cues[1:], strict=False):
        a.end = min(a.end, b.start - 0.03)
    return cues


def build_timeline(pid: str) -> Timeline:
    p = PROJECTS[pid]
    toks = [Tok(w, norm(w), pi) for pi, para in enumerate(p["sentences"]) for w in para.split()]
    raw = json.loads((OUT / "timing" / f"{p['dir']}.words.json").read_text(encoding="utf-8"))
    words = [w for w in raw if w.get("type", "word") == "word"]
    dur = audio_duration(OUT / "audio" / f"{p['dir']}.mp3")
    matched = align_tokens(toks, words, dur)
    print(pid, "words matched to the recognizer", matched, "of", len(toks), flush=True)
    marks: list[Mark] = []
    pos = 0
    for mi, (phrase, value, label, kind) in enumerate(p["marks"]):
        k = find_phrase(toks, phrase, pos)
        n = len(phrase.split())
        for t in toks[k : k + n]:
            t.mark = mi
        marks.append(Mark(value, label, kind, k, k + n - 1))
        pos = k + n
    for m in marks:
        a, b = toks[m.first], toks[m.last]
        m.t0 = a.start + LEAD - 0.06
        m.t1 = max(min(b.end, b.start + 1.0) + LEAD + 1.6, m.t0 + 2.6)
    for m, nxt in zip(marks, marks[1:], strict=False):
        m.t1 = max(min(m.t1, nxt.t0), m.t0 + 0.5)
    para_start: dict[int, float] = {}
    para_end: dict[int, float] = {}
    for t in toks:
        para_start.setdefault(t.para, t.start + LEAD)
        para_end[t.para] = t.end + LEAD
    return Timeline(toks, build_cues(toks), marks, para_start, para_end, dur + LEAD + TAIL)


def srt_time(t: float, vtt: bool = False) -> str:
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{'.' if vtt else ','}{ms:03d}"


def write_subtitles(pid: str, cues: list[Cue]) -> None:
    p = PROJECTS[pid]
    (OUT / "subtitles").mkdir(exist_ok=True)
    srt, vtt = [], ["WEBVTT", ""]
    for n, c in enumerate(cues, 1):
        srt += [str(n), f"{srt_time(c.start)} --> {srt_time(c.end)}", c.text, ""]
        vtt += [f"{srt_time(c.start, True)} --> {srt_time(c.end, True)}", c.text, ""]
    (OUT / "subtitles" / f"{p['dir']}.en.srt").write_text("\n".join(srt), encoding="utf-8")
    (OUT / "subtitles" / f"{p['dir']}.en.vtt").write_text("\n".join(vtt), encoding="utf-8")


# --------------------------------------------------------------------------------------- html layers
def css() -> str:
    faces = "".join(
        f"@font-face{{font-family:'{fam}';font-weight:{w};src:url('{(FONTS / fn).as_uri()}')}}"
        for fam, w, fn in [
            ("Newsreader", 300, "newsreader-latin-300-normal.woff2"),
            ("Newsreader", 400, "newsreader-latin-400-normal.woff2"),
            ("IBM Plex Sans", 400, "ibm-plex-sans-latin-400-normal.woff2"),
            ("IBM Plex Sans", 500, "ibm-plex-sans-latin-500-normal.woff2"),
            ("IBM Plex Sans", 600, "ibm-plex-sans-latin-600-normal.woff2"),
            ("IBM Plex Mono", 400, "ibm-plex-mono-latin-400-normal.woff2"),
            ("IBM Plex Mono", 500, "ibm-plex-mono-latin-500-normal.woff2"),
        ]
    )
    return (
        faces
        + f"""
*{{box-sizing:border-box;margin:0;padding:0}}
html,body{{width:{W}px;height:{H}px;overflow:hidden}}
body{{font-family:'IBM Plex Sans',sans-serif;color:{C["graphite"]};background:var(--bg);position:relative}}
body.light{{--bg:{C["ivory"]}}} body.dark{{--bg:{C["forest"]};color:{C["ivory"]}}}
.abs{{position:absolute}}
.mono{{font-family:'IBM Plex Mono',monospace;letter-spacing:.14em;text-transform:uppercase}}
.serif{{font-family:'Newsreader',serif;font-weight:300}}
body.light .hl{{color:{C["forest"]}}} body.dark .hl{{color:{C["ivory"]}}}
.hl{{font-weight:600;text-decoration:underline;text-decoration-color:{C["bronze"]};text-decoration-thickness:4px;text-underline-offset:7px}}
html.fxmode body{{background:transparent}} html.fxmode .bg{{visibility:hidden}} html.basemode .fx{{visibility:hidden}}
"""
    )


def mono_uri(color: str) -> str:
    import base64

    svg = MONO_SVG.replace("#0B302B", color).encode()
    return "data:image/svg+xml;base64," + base64.b64encode(svg).decode()


def header(pid: str, dark: bool) -> str:
    p = PROJECTS[pid]
    line = "rgba(246,243,232,.28)" if dark else C["stone"]
    sub = C["sage"] if dark else C["muted"]
    ink = C["ivory"] if dark else C["forest"]
    return f"""
<div class="bg abs" style="left:80px;top:24px;display:flex;align-items:center;gap:16px">
 <img src="{mono_uri(C["ivory"] if dark else C["forest"])}" style="width:52px;height:52px">
 <div><div style="font-size:24px;font-weight:500;color:{ink}">Stephany Alves</div>
 <div class="mono" style="font-size:13px;color:{sub};margin-top:3px">Signal &amp; Structure</div></div></div>
<div class="bg abs mono" style="right:80px;top:36px;font-size:15px;color:{ink};border:1px solid {line};padding:9px 16px">Synthetic Decision Lab &middot; Project {pid} of 08 &middot; {p["name"]}</div>
<div class="bg abs" style="left:80px;right:80px;top:92px;height:1px;background:{line}"></div>"""


@dataclass
class Fx:
    img: Image.Image
    x: int
    y: int
    delay: float = 0.0


def snap(page, body_class: str, inner: str, tmp: Path) -> tuple[Image.Image, list[Fx]]:
    tmp.write_text(
        f"<!doctype html><html><head><meta charset=utf-8><style>{css()}</style></head><body class='{body_class}'>{inner}</body></html>",
        encoding="utf-8",
    )
    page.goto(tmp.as_uri())
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(150)
    page.evaluate("document.documentElement.className='basemode'")
    base = Image.open(io.BytesIO(page.screenshot())).convert("RGB")
    page.evaluate("document.documentElement.className='fxmode'")
    fx: list[Fx] = []
    for el in page.query_selector_all(".fx"):
        bb = el.bounding_box()
        x0, y0 = math.floor(bb["x"]), math.floor(bb["y"])
        x1, y1 = math.ceil(bb["x"] + bb["width"]), math.ceil(bb["y"] + bb["height"])
        png = page.screenshot(
            clip=dict(x=x0, y=y0, width=x1 - x0, height=y1 - y0), omit_background=True
        )
        fx.append(
            Fx(
                Image.open(io.BytesIO(png)).convert("RGBA"),
                x0,
                y0,
                float(el.get_attribute("data-delay") or 0),
            )
        )
    return base, fx


# --------------------------------------------------------------------------------------- scenes
@dataclass
class Item:
    img: Image.Image
    regions: list[tuple[float, float, float, float]]
    label: Fx
    win: tuple[int, int, int, int] = (0, 0, 0, 0)  # x, y, w, h


@dataclass
class Scene:
    kind: str
    base: Image.Image
    fx: list[Fx] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    dark: bool = False
    start: float = 0.0
    end: float = 0.0
    item_starts: list[float] | None = None  # local start of each item; None means equal parts


def load_shot(pid: str, name: str) -> Image.Image:
    p = PROJECTS[pid]
    im = Image.open(ROOT / "projects" / p["dir"] / "powerbi" / "screenshots" / name).convert("RGB")
    return im.crop(CROPS[pid]) if pid in CROPS else im


def label_html(eyebrow: str, title: str, delay: float = 0.0) -> str:
    return (
        f'<div class="fx abs" data-delay="{delay}" style="left:80px;top:104px;display:flex;align-items:baseline;gap:22px">'
        f'<span class="mono" style="font-size:15px;color:{C["bronze"]}">{eyebrow}</span>'
        f'<span class="serif" style="font-size:40px;color:{C["forest"]};font-weight:400">{title}</span></div>'
    )


def icon_svg(name: str) -> str:
    """Small pictograms for the method cards: forest strokes with one bronze accent."""
    f, b = C["forest"], C["bronze"]
    parts = {
        "grid": "".join(
            f'<rect x="{8 + c * 24}" y="{8 + r * 24}" width="20" height="20" rx="2"'
            + (f' fill="{b}" stroke="{b}"' if (r, c) == (1, 1) else "")
            + "/>"
            for r in range(3)
            for c in range(3)
        ),
        "gauge": f'<path d="M10 58 A32 32 0 0 1 74 58"/><path d="M10 68H74"/><path d="M42 58L60 36" stroke="{b}" stroke-width="4"/><circle cx="42" cy="58" r="4" fill="{b}" stroke="{b}"/>',
        "layers": f'<rect x="10" y="12" width="64" height="14" fill="{b}" stroke="{b}"/><rect x="10" y="35" width="46" height="14"/><rect x="10" y="58" width="28" height="14"/>',
        "ranked": f'<circle cx="14" cy="18" r="6" fill="{b}" stroke="{b}"/><path d="M28 18H72"/><circle cx="14" cy="42" r="6"/><path d="M28 42H58"/><circle cx="14" cy="66" r="6"/><path d="M28 66H46"/>',
        "line": f'<path d="M8 74H76"/><path d="M8 64L26 42L42 52L60 22L76 30"/><circle cx="60" cy="22" r="5" fill="{b}" stroke="{b}"/>',
        "nodes": f'<path d="M16 42L42 16M16 42L42 68M42 16L70 42M42 68L70 42"/><circle cx="16" cy="42" r="7" fill="{C["ivory2"]}"/><circle cx="42" cy="16" r="7" fill="{C["ivory2"]}"/><circle cx="42" cy="68" r="7" fill="{C["ivory2"]}"/><circle cx="70" cy="42" r="7" fill="{b}" stroke="{b}"/>',
        "branch": f'<path d="M8 42H34M34 42L60 18M34 42H60M34 42L60 66"/><circle cx="66" cy="18" r="5"/><circle cx="66" cy="42" r="5" fill="{b}" stroke="{b}"/><circle cx="66" cy="66" r="5"/>',
        "gate": f'<path d="M42 8L76 42L42 76L8 42Z"/><path d="M30 42L39 51L56 32" stroke="{b}" stroke-width="4"/>',
        "bars": f'<path d="M8 76H76"/><rect x="12" y="46" width="16" height="30"/><rect x="34" y="30" width="16" height="46"/><rect x="56" y="12" width="16" height="64" fill="{b}" stroke="{b}"/>',
        "target": f'<circle cx="42" cy="42" r="32"/><circle cx="42" cy="42" r="20"/><circle cx="42" cy="42" r="7" fill="{b}" stroke="{b}"/>',
        "ledger": f'<rect x="16" y="8" width="52" height="68" rx="4"/><path d="M26 24H58M26 36H58M26 48H46"/><path d="M28 62L36 69L52 56" stroke="{b}" stroke-width="4"/>',
    }[name]
    return f'<svg viewBox="0 0 84 84" width="84" height="84" fill="none" stroke="{f}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round">{parts}</svg>'


WIN_MAX_W, WIN_MAX_H, WIN_Y = 1400, 640, 172
CHIP_Y = 834  # band for the data callouts, between the dashboard window and the subtitles


def make_item(
    page, pid: str, img: Image.Image, eyebrow: str, title: str, regions, tmp: Path
) -> Item:
    asp = img.width / img.height
    w = min(WIN_MAX_W, int(WIN_MAX_H * asp))
    h = int(w / asp)
    x, y = (W - w) // 2, WIN_Y + (WIN_MAX_H - h) // 2
    _, fx = snap(page, "light", label_html(eyebrow, title), tmp)
    return Item(img, regions, fx[0], (x, y, w, h))


def build_scenes(
    pid: str,
    page,
    tmp: Path,
    durs: list[float] | None = None,
    reveals: list[list[float]] | None = None,
) -> list[Scene]:
    p = PROJECTS[pid]
    scenes: list[Scene] = []
    n = len(p["scenes"])
    for si, sc in enumerate(p["scenes"]):
        kind = sc["kind"]
        dur = durs[si] if durs else 20.0
        rv = reveals[si] if reveals else None
        if kind == "title":
            inner = (
                header(pid, True)
                + f"""
<div class="fx abs mono" data-delay="0.2" style="left:160px;top:300px;font-size:20px;color:{C["sage"]}">Synthetic Decision Lab &middot; Project {pid} of 08 &middot; {p["domain"]}</div>
<div class="fx abs" data-delay="0.2" style="left:160px;top:352px;width:120px;height:4px;background:{C["bronze"]}"></div>
<div class="fx abs serif" data-delay="0.55" style="left:160px;top:392px;width:1500px;font-size:104px;line-height:1.08;color:{C["ivory"]}">{p["question"]}</div>
<div class="fx abs" data-delay="1.4" style="left:160px;top:760px;font-size:34px;font-weight:500;color:{C["ivory"]}">{p["name"]}
 <span style="color:{C["sage"]};font-weight:400">&nbsp;&nbsp;Synthetic data portfolio project</span></div>"""
            )
            base, fx = snap(page, "dark", inner, tmp)
            scenes.append(Scene(kind, base, fx, dark=True))
        elif kind == "method":
            steps = sc["steps"]
            n_st = len(steps)
            gap = 50
            bw = 380 if n_st == 4 else 500
            x0 = (W - (n_st * bw + (n_st - 1) * gap)) // 2
            boxes = ""
            for i, (title, desc, icon, _at) in enumerate(steps):
                d = rv[i] if rv else 0.9 + i * 2.0
                left = x0 + i * (bw + gap)
                boxes += (
                    f'<div class="fx abs" data-delay="{d}" style="left:{left}px;top:396px;width:{bw}px;height:410px;background:{C["ivory2"]};border:1px solid {C["stone"]};border-top:5px solid {C["bronze"]};padding:28px 32px">'
                    f"{icon_svg(icon)}"
                    f'<div class="mono" style="font-size:16px;color:{C["muted"]};margin-top:18px">Step 0{i + 1}</div>'
                    f'<div class="serif" style="font-size:40px;line-height:1.1;margin-top:10px;color:{C["forest"]};font-weight:400">{title}</div>'
                    f'<div style="font-size:24px;line-height:1.35;margin-top:16px;color:{C["graphite"]}">{desc}</div></div>'
                )
                if i:
                    boxes += (
                        f'<div class="fx abs" data-delay="{d}" style="left:{left - gap + 10}px;top:581px">'
                        f'<svg viewBox="0 0 30 40" width="30" height="40" fill="none" stroke="{C["bronze"]}" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"><path d="M6 6 L24 20 L6 34"/></svg></div>'
                    )
            inner = (
                header(pid, False)
                + f"""
<div class="fx abs mono" data-delay="0.1" style="left:{x0}px;top:196px;font-size:18px;color:{C["bronze"]}">Method</div>
<div class="fx abs serif" data-delay="0.3" style="left:{x0}px;top:230px;font-size:72px;color:{C["forest"]};font-weight:400">From synthetic data to a decision</div>
<div class="fx abs" data-delay="0.6" style="left:{x0}px;top:326px;font-size:24px;color:{C["muted"]}">Every number in this video comes from the project's generated executive summary. Data origin stays labeled.</div>
{boxes}"""
            )
            base, fx = snap(page, "light", inner, tmp)
            scenes.append(Scene(kind, base, fx))
        elif kind == "shots":
            base, _ = snap(page, "light", header(pid, False), tmp)
            items = []
            for k, (fname, title, region) in enumerate(sc["shots"], 1):
                items.append(
                    make_item(
                        page,
                        pid,
                        load_shot(pid, fname),
                        f"Dashboard page {k} of {len(sc['shots'])}",
                        title,
                        [(0, 0, 1, 1), region],
                        tmp,
                    )
                )
            scenes.append(Scene(kind, base, items=items))
        elif kind == "card":
            base, _ = snap(page, "light", header(pid, False), tmp)
            card = Image.open(
                ROOT / "projects" / p["dir"] / "assets" / "readme" / "result-card.png"
            ).convert("RGB")
            scenes.append(
                Scene(
                    kind,
                    base,
                    items=[
                        make_item(
                            page,
                            pid,
                            card,
                            "Main result",
                            "One page summary of the analysis",
                            CARD_REGIONS,
                            tmp,
                        )
                    ],
                )
            )
        elif kind == "benefit":
            slots = "".join(
                f'<div class="abs" style="left:{160 + i * 540}px;top:340px;width:500px;height:330px;border:2px dashed {C["mist"]};box-sizing:border-box;opacity:.7"></div>'
                for i in range(len(sc["tiles"]))
            )
            tiles = slots + "".join(
                f'<div class="fx abs" data-delay="{rv[i] if rv else 0.9 + i * max(1.0, (dur - 4.5) / 2.6)}" style="left:{160 + i * 540}px;top:340px;width:500px;height:330px;background:{C["ivory2"]};border:1px solid {C["stone"]};border-top:5px solid {C["bronze"]};padding:36px 36px">'
                f'<div class="serif" style="font-size:{104 if len(v) < 8 else 84}px;line-height:1;color:{C["forest"]};font-weight:300;white-space:nowrap">{v}</div>'
                f'<div style="font-size:31px;line-height:1.32;margin-top:34px;color:{C["graphite"]}">{cap}</div></div>'
                for i, (v, cap) in enumerate(sc["tiles"])
            )
            inner = (
                header(pid, False)
                + f"""
<div class="fx abs mono" data-delay="0.1" style="left:160px;top:176px;font-size:18px;color:{C["bronze"]}">What it means for the operation</div>
<div class="fx abs serif" data-delay="0.3" style="left:160px;top:212px;font-size:64px;color:{C["forest"]};font-weight:400">Where to look first, in numbers</div>
{tiles}
<div class="fx abs" data-delay="{max(3.2, dur - 3.0)}" style="left:160px;top:730px;font-size:24px;color:{C["muted"]}">Synthetic demo data. Estimates and simulations are not forecasts or realized business results.</div>"""
            )
            base, fx = snap(page, "light", inner, tmp)
            scenes.append(Scene(kind, base, fx))
        elif kind == "close":
            inner = f"""
<div class="fx abs" data-delay="0.1" style="left:160px;top:250px"><img src="{mono_uri(C["ivory"])}" style="width:150px;height:150px"></div>
<div class="fx abs mono" data-delay="0.4" style="left:160px;top:440px;font-size:20px;color:{C["sage"]}">Synthetic Decision Lab &middot; Project {pid} of 08 &middot; {p["domain"]}</div>
<div class="fx abs serif" data-delay="0.6" style="left:160px;top:480px;font-size:150px;line-height:1.05;color:{C["ivory"]}">{p["name"]}</div>
<div class="fx abs" data-delay="1.0" style="left:160px;top:690px;width:120px;height:4px;background:{C["bronze"]}"></div>
<div class="fx abs" data-delay="1.1" style="left:160px;top:722px;font-size:36px;font-weight:500">Stephany Alves
 <span style="color:{C["sage"]};font-weight:400">&nbsp;&nbsp;Signal &amp; Structure</span></div>
<div class="fx abs" data-delay="1.5" style="left:160px;top:790px;font-size:26px;color:{C["sage"]}">Synthetic data. Simulations, not forecasts.</div>"""
            base, fx = snap(page, "dark", inner, tmp)
            scenes.append(Scene(kind, base, fx, dark=True))
    assert len(scenes) == n
    return scenes


# --------------------------------------------------------------------------------------- compositing
def ease(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def easeo(x: float) -> float:
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def paste_fx(canvas: Image.Image, fx: Fx, t: float, rise: int = 26) -> None:
    a = easeo((t - fx.delay) / 0.7)
    if a <= 0:
        return
    mask = fx.img.getchannel("A")
    if a < 1:
        mask = mask.point(lambda v: int(v * a))
    canvas.paste(fx.img.convert("RGB"), (fx.x, fx.y + int((1 - a) * rise)), mask)


def view_box(img: Image.Image, region, asp: float) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = region
    vw = max((x1 - x0) * img.width, (y1 - y0) * img.height * asp)
    vw = min(vw, img.width)
    vh = vw / asp
    if vh > img.height:
        vh = img.height
        vw = vh * asp
    cx, cy = (x0 + x1) / 2 * img.width, (y0 + y1) / 2 * img.height
    bx = min(max(cx - vw / 2, 0), img.width - vw)
    by = min(max(cy - vh / 2, 0), img.height - vh)
    return bx, by, bx + vw, by + vh


def lerp_box(a, b, k):
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(4))


def outline(
    frame: Image.Image, box: tuple[float, float, float, float], alpha: float
) -> Image.Image:
    """Draws a bronze outline around box, faded in by alpha."""
    if alpha <= 0.02:
        return frame
    ov = frame.copy()
    x0, y0, x1, y1 = (int(v) for v in box)
    if x1 <= x0 + 6 or y1 <= y0 + 6:  # the figure is outside the visible part
        return frame
    ImageDraw.Draw(ov).rectangle((x0, y0, x1, y1), outline=RGB["bronze"], width=5)
    return Image.blend(frame, ov, min(alpha, 1.0))


def item_frame(scene: Scene, it: Item, lt: float, seg: float, view=None) -> Image.Image:
    f = scene.base.copy()
    x, y, w, h = it.win
    asp = it.img.width / it.img.height
    if view is not None:
        box, rects = view
    else:
        rects = []
        boxes = [view_box(it.img, r, asp) for r in it.regions]
        per = seg / len(boxes)
        j = min(int(lt / per), len(boxes) - 1)
        u = lt - j * per
        box = boxes[j]
        if j > 0:
            tr = min(1.2, per * 0.55)
            box = lerp_box(boxes[j - 1], boxes[j], ease(u / tr))
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        s = 1 - (0.025 * min(lt / seg, 1) if len(boxes) > 1 else 0)  # slow push in
        vw, vh = (box[2] - box[0]) * s, (box[3] - box[1]) * s
        box = (cx - vw / 2, cy - vh / 2, cx + vw / 2, cy + vh / 2)
    ImageDraw.Draw(f).rectangle((x - 3, y - 3, x + w + 2, y + h + 2), fill=RGB["stone"])
    f.paste(it.img.resize((w, h), Image.BICUBIC, box=box), (x, y))
    paste_fx(f, it.label, lt, rise=14)
    bw, bh = box[2] - box[0], box[3] - box[1]
    for fx0, fy0, fx1, fy1, al in rects:  # outline the data itself, not the whole picture
        px = [fx0 * it.img.width, fy0 * it.img.height, fx1 * it.img.width, fy1 * it.img.height]
        sx0 = x + (px[0] - box[0]) / bw * w - 12
        sx1 = x + (px[2] - box[0]) / bw * w + 12
        sy0 = y + (px[1] - box[1]) / bh * h - 10
        sy1 = y + (px[3] - box[1]) / bh * h + 10
        f = outline(f, (max(sx0, x), max(sy0, y), min(sx1, x + w), min(sy1, y + h)), al)
    return f


@dataclass
class ZSeg:
    t0: float
    t1: float
    region: tuple[float, float, float, float]
    focus: tuple[float, float, float, float]


def focus_box(img: Image.Image, region, asp: float) -> tuple[float, float, float, float]:
    """The view that brings a region of the picture close to the viewer."""
    x0, y0, x1, y1 = region
    vw = min(max((x1 - x0) * img.width * 2.4, 0.60 * img.width), 0.80 * img.width)
    vh = vw / asp
    cx, cy = (x0 + x1) / 2 * img.width, (y0 + y1) / 2 * img.height
    bx = min(max(cx - vw / 2, 0), img.width - vw)
    by = min(max(cy - vh / 2, 0), img.height - vh)
    return bx, by, bx + vw, by + vh


def shrink(box, k: float):
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    hw, hh = (box[2] - box[0]) / 2 * (1 - k), (box[3] - box[1]) / 2 * (1 - k)
    return cx - hw, cy - hh, cx + hw, cy + hh


def card_view(segs: list[ZSeg], full, t: float):
    """View box and outlines of the result card at video time t: a slow move in on the figure being
    spoken, with its outline, then back out once it has been said."""
    idx = [i for i, sg in enumerate(segs) if sg.t0 <= t]
    if not idx:
        return full, []
    i = idx[-1]
    sg = segs[i]
    if t < sg.t1:
        src = full
        if i:
            gap = sg.t0 - segs[i - 1].t1
            prev_end = shrink(segs[i - 1].focus, 0.07)
            src = (
                prev_end
                if gap <= 0.05
                else lerp_box(prev_end, full, ease(gap / 0.9))
                if gap < 0.9
                else full
            )
        u = t - sg.t0
        box = lerp_box(src, sg.focus, ease(u / 0.9))
        box = shrink(box, 0.07 * easeo(u / max(sg.t1 - sg.t0, 0.1)) * ease(u / 0.9))
        return box, [(*sg.region, min(1.0, u / 0.35))]
    u = (t - sg.t1) / 0.9
    if u >= 1:
        return full, []
    return lerp_box(shrink(sg.focus, 0.07), full, ease(u)), [(*sg.region, 1 - ease(min(u * 2, 1)))]


def item_index(scene: Scene, t: float, dur: float) -> tuple[int, float, float]:
    """Returns the item on screen at local time t with the local start and end of its part."""
    n = len(scene.items)
    starts = scene.item_starts or [k * dur / n for k in range(n)]
    i = max(k for k, st in enumerate(starts) if st <= t + 1e-9)
    return i, starts[i], starts[i + 1] if i + 1 < n else dur


def render_scene(scene: Scene, t: float, dur: float, view=None) -> Image.Image:
    if scene.items:
        i, a, b = item_index(scene, t, dur)
        lt = t - a
        cur = item_frame(scene, scene.items[i], lt, b - a, view if i == 0 else None)
        if i > 0 and lt < XF:
            pa = (
                scene.item_starts or [k * dur / len(scene.items) for k in range(len(scene.items))]
            )[i - 1]
            prev = item_frame(scene, scene.items[i - 1], a - pa, a - pa)
            return Image.blend(prev, cur, ease(lt / XF))
        return cur
    f = scene.base.copy()
    for fx in scene.fx:
        paste_fx(f, fx, t)
    return f


def render_cues(cues: list[Cue], page, tmp: Path) -> list[tuple[Fx, Fx]]:
    out = []
    for c in cues:
        pair = []
        for dark in (False, True):
            col = C["ivory"] if dark else C["graphite"]
            inner = (
                f'<div class="fx abs" style="left:210px;top:948px;width:1500px;text-align:center;font-size:40px;'
                f'line-height:1.32;font-weight:500;color:{col}">{c.html}</div>'
            )
            _, fx = snap(page, "dark" if dark else "light", inner, tmp)
            pair.append(fx[0])
        out.append((pair[0], pair[1]))
    return out


def render_marks(marks: list[Mark], page, tmp: Path) -> list[tuple[Fx, Fx]]:
    """One callout per figure, in a light-page and a dark-page variant, centered above the subtitles."""
    out = []
    for m in marks:
        pair = []
        tag = "Simulation on synthetic data" if m.kind == "sim" else "Synthetic data"
        size = 64 if len(m.value) <= 8 else 52 if len(m.value) <= 14 else 44
        for dark in (False, True):
            bg, fg = (C["ivory"], C["forest"]) if dark else (C["forest"], C["ivory"])
            sub = C["muted"] if dark else C["sage"]
            inner = (
                f'<div class="fx abs" style="left:0;top:{CHIP_Y}px;display:flex;align-items:center;gap:28px;'
                f'padding:12px 30px 12px 26px;background:{bg};color:{fg};border-left:8px solid {C["bronze"]}">'
                f'<span class="serif" style="font-size:{size}px;line-height:1;font-weight:400;white-space:nowrap">{htmlmod.escape(m.value)}</span>'
                f'<span style="font-size:28px;line-height:1.2;font-weight:500;max-width:720px">{htmlmod.escape(m.label)}</span>'
                f'<span class="mono" style="font-size:13px;line-height:1.5;color:{sub};border-left:1px solid {sub};padding-left:20px;max-width:170px">{tag}</span></div>'
            )
            _, fx = snap(page, "dark" if dark else "light", inner, tmp)
            f = fx[0]
            f.x = (W - f.img.width) // 2
            pair.append(f)
        out.append((pair[0], pair[1]))
    return out


def mark_alpha(m: Mark, t: float) -> float:
    return min(easeo((t - m.t0) / 0.3), 1 - ease((t - (m.t1 - 0.2)) / 0.2))


def build_video(pid: str) -> None:
    from playwright.sync_api import sync_playwright

    p = PROJECTS[pid]
    tl = build_timeline(pid)
    total = tl.total
    write_subtitles(pid, tl.cues)
    (OUT / "mp4").mkdir(exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp(prefix=f"sdlmedia{pid}_"))
    sc_list = p["scenes"]
    starts = [0.0 if i == 0 else tl.para_start[min(sc["s"])] - 0.12 for i, sc in enumerate(sc_list)]
    ends = starts[1:] + [total]
    durs = [e - b for b, e in zip(starts, ends, strict=True)]
    reveals: list[list[float]] = []
    for i, sc in enumerate(sc_list):
        n = {"method": len(sc.get("steps", [])), "benefit": 3}.get(sc["kind"], 0)
        a0, a1 = tl.para_start[min(sc["s"])], tl.para_end[max(sc["s"])]
        # boxes and tiles come in across the spoken paragraph, one share each
        times = [a0 + (a1 - a0) * k / n - 0.1 for k in range(n)]
        if sc["kind"] == "method":  # a card comes in when the narration says what it is about
            lo = next(k for k, t in enumerate(tl.toks) if t.para == min(sc["s"]))
            times = [
                tl.toks[find_phrase(tl.toks, step[3], lo)].start + LEAD - 0.35
                for step in sc["steps"]
            ]
        if sc["kind"] == "benefit":  # a tile comes in when the narration says its figure
            lo = next(k for k, t in enumerate(tl.toks) if t.para == min(sc["s"]))
            times = [
                tl.toks[find_phrase(tl.toks, ph, lo)].start + LEAD - 0.35 for ph in sc["tile_at"]
            ]
        reveals.append([max(0.5, t - starts[i]) for t in times])
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        tmp = tmpdir / "layer.html"
        scenes = build_scenes(pid, page, tmp, durs, reveals)
        cue_fx = render_cues(tl.cues, page, tmp)
        mark_fx = render_marks(tl.marks, page, tmp)
        browser.close()
    for i, s in enumerate(scenes):
        s.start, s.end = starts[i], ends[i]
        at = sc_list[i].get("at")
        if at:  # each dashboard page comes in when the narration names it
            lo = next(k for k, t in enumerate(tl.toks) if t.para == min(sc_list[i]["s"]))
            loc = [0.0]
            for ph in at[1:]:
                k = find_phrase(tl.toks, ph, lo)
                loc.append(max(tl.toks[k].start + LEAD - 0.35 - s.start, loc[-1] + 2.5))
            s.item_starts = loc
    regions = load_card_regions(pid)
    segs: list[ZSeg] = []
    card = next((s for s in scenes if s.kind == "card"), None)
    if card is not None:
        img = card.items[0].img
        asp = img.width / img.height
        for m, spec in zip(tl.marks, p["marks"], strict=True):
            box = regions.get(spec[0])
            if box and card.start <= m.t0 < card.end - 1.0:
                segs.append(
                    ZSeg(m.t0, min(m.t1, card.end - 0.6), tuple(box), focus_box(img, box, asp))
                )
    full_box = (0.0, 0.0, 1600.0, 900.0)
    print(
        pid,
        "scenes",
        [(s.kind, round(s.start, 1), round(s.end, 1)) for s in scenes],
        "total",
        round(total, 1),
        "marks",
        len(tl.marks),
        "cues",
        len(tl.cues),
        flush=True,
    )

    out = OUT / "mp4" / f"{p['dir']}-walkthrough.mp4"
    cmd = [
        ffmpeg(),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-i",
        str(OUT / "audio" / f"{p['dir']}.mp3"),
        "-af",
        f"adelay={int(LEAD * 1000)}|{int(LEAD * 1000)},apad",
        "-t",
        f"{total:.3f}",
        "-c:v",
        "libx264",
        "-preset",
        "slow",
        "-crf",
        "23",
        "-pix_fmt",
        "yuv420p",
        "-profile:v",
        "high",
        "-c:a",
        "aac",
        "-b:a",
        "160k",
        "-movflags",
        "+faststart",
        str(out),
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    nframes = int(round(total * FPS))
    bar_y = H - 6
    for n in range(nframes):
        t = n / FPS
        idx = max(i for i, s in enumerate(scenes) if s.start <= t + 1e-6)
        sc = scenes[idx]
        lt = t - sc.start
        view = card_view(segs, full_box, t) if sc.kind == "card" and segs else None
        frame = render_scene(sc, lt, sc.end - sc.start, view)
        if idx > 0 and lt < XF:
            prv = scenes[idx - 1]
            frame = Image.blend(
                render_scene(prv, prv.end - prv.start, prv.end - prv.start), frame, ease(lt / XF)
            )
        dark = sc.dark and not (lt < XF / 2 and idx > 0 and not scenes[idx - 1].dark)
        if sc.kind == "benefit":  # outline the tile whose figure is being said
            tt = [sc.start + r + 0.35 for r in reveals[idx]]
            for k, tk in enumerate(tt):
                end = min(tk + 2.8, tt[k + 1] if k + 1 < len(tt) else 1e9)
                if tk - 0.05 <= t < end:
                    al = min((t - tk + 0.05) / 0.3, (end - t) / 0.3, 1.0)
                    frame = outline(frame, (160 + k * 540 - 8, 332, 160 + k * 540 + 508, 678), al)
        for mk, (lf, df) in zip(tl.marks, mark_fx, strict=True):
            if mk.t0 <= t < mk.t1:
                al = mark_alpha(mk, t)
                fx = df if dark else lf
                if al > 0:
                    mask = fx.img.getchannel("A").point(lambda v, a_=al: int(v * a_))
                    frame.paste(
                        fx.img.convert("RGB"), (fx.x, fx.y + int((1 - min(al, 1)) * 16)), mask
                    )
                break
        for c, (lf, df) in zip(tl.cues, cue_fx, strict=True):
            if c.start <= t < c.end:
                fx = df if dark else lf
                paste_fx(frame, Fx(fx.img, fx.x, fx.y, c.start), t, rise=8)
                break
        ImageDraw.Draw(frame).rectangle((0, bar_y, int(W * t / total), H), fill=RGB["bronze"])
        proc.stdin.write(frame.tobytes())
    proc.stdin.close()
    proc.wait()
    shutil.rmtree(tmpdir, ignore_errors=True)
    print(pid, "video done", out.name, round(out.stat().st_size / 1e6, 1), "MB", flush=True)


# --------------------------------------------------------------------------------------- gif
def build_gif(pid: str) -> None:
    from playwright.sync_api import sync_playwright

    p = PROJECTS[pid]
    tmpdir = Path(tempfile.mkdtemp(prefix=f"sdlgif{pid}_"))
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": W, "height": H}, device_scale_factor=1)
        scenes = build_scenes(pid, page, tmpdir / "layer.html")
        browser.close()
    shots = next(s for s in scenes if s.kind == "shots")
    card = next(s for s in scenes if s.kind == "card")
    plan = [(shots, 2.6 * len(shots.items)), (card, 4.0)]
    (OUT / "gifs").mkdir(exist_ok=True)
    gif_fps = 8
    out = OUT / "gifs" / f"{p['dir']}-preview.gif"
    pal = tmpdir / "pal.png"
    frames_dir = tmpdir / "f"
    frames_dir.mkdir()
    k = 0
    for sc, dur in plan:
        for n in range(int(dur * gif_fps)):
            t = n / gif_fps
            fr = render_scene(sc, t, dur)
            if t < XF and sc is card:
                fr = Image.blend(
                    render_scene(shots, 2.6 * len(shots.items), 2.6 * len(shots.items)),
                    fr,
                    ease(t / XF),
                )
            fr.resize((800, 450), Image.LANCZOS).save(frames_dir / f"{k:04d}.png")
            k += 1
    inp = ["-framerate", str(gif_fps), "-i", str(frames_dir / "%04d.png")]
    subprocess.run(
        [
            ffmpeg(),
            "-y",
            "-loglevel",
            "error",
            *inp,
            "-vf",
            "palettegen=stats_mode=diff:max_colors=96",
            str(pal),
        ],
        check=True,
    )
    subprocess.run(
        [
            ffmpeg(),
            "-y",
            "-loglevel",
            "error",
            *inp,
            "-i",
            str(pal),
            "-lavfi",
            "paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle",
            "-loop",
            "0",
            str(out),
        ],
        check=True,
    )
    shutil.rmtree(tmpdir, ignore_errors=True)
    print(pid, "gif", out.name, round(out.stat().st_size / 1e6, 1), "MB", flush=True)


# --------------------------------------------------------------------------------------- thumbnails and covers
def data_uri(img: Image.Image, fmt: str = "JPEG") -> str:
    import base64

    b = io.BytesIO()
    img.save(b, fmt, quality=92) if fmt == "JPEG" else img.save(b, fmt)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(b.getvalue()).decode()


def shoot(html: str, w: int, h: int, out: Path) -> None:
    from playwright.sync_api import sync_playwright

    tmp = Path(tempfile.mkdtemp(prefix="sdlthumb_")) / "t.html"
    tmp.write_text(
        f"<!doctype html><html><head><meta charset=utf-8><style>{css().replace(f'{W}px', f'{w}px').replace(f'{H}px', f'{h}px')}</style></head><body class='dark'>{html}</body></html>",
        encoding="utf-8",
    )
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
        pg.goto(tmp.as_uri())
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(200)
        out.parent.mkdir(exist_ok=True)
        pg.screenshot(path=str(out))
        b.close()
    shutil.rmtree(tmp.parent, ignore_errors=True)
    print("wrote", out.relative_to(ROOT), flush=True)


def build_thumb(pid: str) -> None:
    p = PROJECTS[pid]
    fname, _, region = p["scenes"][2]["shots"][0] if False else p["scenes"][2]["shots"][0]
    shot = load_shot(pid, fname)
    mm, ss = divmod(int(round(build_timeline(pid).total - TAIL)), 60)
    html = f"""
<div class="abs" style="left:80px;top:64px;display:flex;align-items:center;gap:16px">
 <img src="{mono_uri(C["ivory"])}" style="width:60px;height:60px">
 <div><div style="font-size:26px;font-weight:500">Stephany Alves</div><div class="mono" style="font-size:14px;color:{C["sage"]};margin-top:3px">Signal &amp; Structure</div></div></div>
<div class="abs mono" style="left:80px;top:218px;width:780px;line-height:1.45;font-size:20px;color:{C["sage"]}">Synthetic Decision Lab &middot; Project {pid} of 08 &middot; {p["domain"]}</div>
<div class="abs" style="left:80px;top:310px;width:120px;height:5px;background:{C["bronze"]}"></div>
<div class="abs serif" style="left:80px;top:336px;font-size:64px;line-height:1;color:{C["sage"]}">SDL</div>
<div class="abs serif" style="left:80px;top:400px;width:800px;font-size:{152 if len(p["name"].split(" ", 1)[1]) <= 10 else 124}px;line-height:1.02;color:{C["ivory"]}">{p["name"].split(" ", 1)[1]}</div>
<div class="abs" style="left:80px;top:640px;width:780px;font-size:42px;line-height:1.3;color:{C["ivory"]}">{p["question"]}</div>
<div class="abs mono" style="left:80px;top:930px;font-size:18px;color:{C["sage"]};display:flex;gap:14px">
 <span style="border:1px solid {C["border"]};padding:9px 16px">Synthetic data</span><span style="border:1px solid {C["border"]};padding:9px 16px">Power BI</span>
 <span style="border:1px solid {C["bronze"]};color:{C["bronze"]};padding:9px 16px">Narrated walkthrough {mm}:{ss:02d}</span></div>
<div class="abs" style="left:900px;top:170px;width:960px;height:{int(960 * shot.height / shot.width)}px;background:{C["stone"]};padding:6px">
 <img src="{data_uri(shot)}" style="width:948px;display:block"></div>
<div class="abs" style="left:1320px;top:{170 + int(960 * shot.height / shot.width) - 60}px;width:120px;height:120px;border-radius:60px;background:{C["bronze"]};box-shadow:0 8px 30px rgba(0,0,0,.35)">
 <div style="position:absolute;left:46px;top:34px;width:0;height:0;border-left:44px solid {C["ivory"]};border-top:26px solid transparent;border-bottom:26px solid transparent"></div></div>"""
    shoot(html, W, H, OUT / "thumbnails" / f"{p['dir']}-thumbnail-1920x1080.png")


def build_covers() -> None:
    cards = [
        data_uri(
            Image.open(ROOT / "projects" / v["dir"] / "assets" / "readme" / "result-card.png")
            .convert("RGB")
            .resize((800, 450), Image.LANCZOS)
        )
        for v in PROJECTS.values()
    ]
    for w, h, tag in ((1000, 420, "devto-1000x420"), (1400, 788, "medium-1400x788")):
        k = min(w / 1000, h / 420)
        oy = int((h - 420 * k) / 2)
        gw = int(560 * k)  # grid width
        cw = (gw - 3 * int(12 * k)) // 4
        ch = int(cw * 9 / 16)
        gap = int(12 * k)
        grid = "".join(
            f'<img src="{c}" style="position:absolute;left:{(i % 4) * (cw + gap)}px;top:{(i // 4) * (ch + gap)}px;width:{cw}px;height:{ch}px;border:1px solid {C["border"]}">'
            for i, c in enumerate(cards)
        )
        gh = 2 * ch + gap
        html = f"""<div class="abs" style="left:0;top:{oy}px;width:{w}px;height:{int(420 * k)}px">
<div class="abs" style="left:{int(44 * k)}px;top:{int(40 * k)}px;display:flex;align-items:center;gap:{int(12 * k)}px">
 <img src="{mono_uri(C["ivory"])}" style="width:{int(44 * k)}px;height:{int(44 * k)}px">
 <div><div style="font-size:{int(18 * k)}px;font-weight:500">Stephany Alves</div><div class="mono" style="font-size:{int(10 * k)}px;color:{C["sage"]}">Signal &amp; Structure</div></div></div>
<div class="abs mono" style="left:{int(44 * k)}px;top:{int(150 * k)}px;font-size:{int(11 * k)}px;color:{C["sage"]}">Synthetic Decision Lab</div>
<div class="abs" style="left:{int(44 * k)}px;top:{int(176 * k)}px;width:{int(70 * k)}px;height:{int(3 * k)}px;background:{C["bronze"]}"></div>
<div class="abs serif" style="left:{int(44 * k)}px;top:{int(192 * k)}px;width:{int(380 * k)}px;font-size:{int(40 * k)}px;line-height:1.06">Eight analytics projects, one pipeline</div>
<div class="abs" style="left:{int(44 * k)}px;top:{int(322 * k)}px;width:{int(350 * k)}px;font-size:{int(14 * k)}px;line-height:1.35;color:{C["sage"]}">From synthetic data to a decision, in risk, flow, control, performance, integrity, quality, inventory and liquidity.</div>
<div class="abs" style="left:{int(420 * k)}px;top:{int((420 * k - gh) / 2)}px;width:{gw}px;height:{gh}px">{grid}</div></div>"""
        shoot(html, w, h, OUT / "covers" / f"signal-structure-cover-{tag}.png")


def load_card_regions(pid: str) -> dict[str, list[float]]:
    path = OUT / "timing" / "card_regions.json"
    return json.loads(path.read_text(encoding="utf-8")).get(pid, {}) if path.exists() else {}


FIND_REGION_JS = (Path(__file__).parent / "find_region.js").read_text(encoding="utf-8")


def mark_keys(value: str) -> list[str]:
    keys = [n.rstrip(".,") for n in re.findall(r"\d[\d,]*\.?\d*", value)]
    keys += [k.replace(",", "") for k in keys if "," in k]
    return keys or [value.split()[0]]


def build_regions() -> None:
    """Finds where each narrated figure sits on the result card (rendered from its HTML) and stores
    the boxes as fractions of the card, so the video can outline the data and move in on it."""
    from playwright.sync_api import sync_playwright

    sys.path.insert(0, str(ROOT / "scripts"))
    import build_result_images as cards

    tpl = ROOT / "templates" / "readme-result-card"
    result: dict[str, dict[str, list[float] | None]] = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=1)
        for pid, p in PROJECTS.items():
            tmpf = tpl / f"_regions_{pid}.html"
            tmpf.write_text(cards.build_html(cards.CARDS[pid]), encoding="utf-8")
            try:
                page.goto(tmpf.as_uri())
                page.evaluate("document.fonts.ready")
                page.wait_for_timeout(300)
                result[pid] = {}
                for spec in p["marks"]:
                    found = page.evaluate(FIND_REGION_JS, mark_keys(spec[1]))
                    result[pid][spec[0]] = found
            finally:
                tmpf.unlink(missing_ok=True)
        browser.close()
    (OUT / "timing" / "card_regions.json").write_text(
        json.dumps(result, indent=1), encoding="utf-8"
    )
    for pid, d in result.items():
        print(
            pid, f"{sum(v is not None for v in d.values())} of {len(d)} figures found on the card"
        )


def build_scripts() -> None:
    (OUT / "narration").mkdir(exist_ok=True)
    for pid, p in PROJECTS.items():
        tl = build_timeline(pid)
        para_start, total = tl.para_start, tl.total
        body = [
            f"# {p['name']}: narration script",
            "",
            f'Project {pid} of 8 | {p["domain"]} | video length {int(total // 60)}:{int(total % 60):02d} | voice: ElevenLabs, "Stephany\'s clone", model eleven_v4 | audio: `audio/{p["dir"]}.mp3`',
            "",
            "All figures come from `projects/"
            + p["dir"]
            + "/reports/executive/executive_summary.md` and the project README. "
            "Data is synthetic; simulation results are not forecasts and imply no realized business impact.",
            "",
            "## Script",
            "",
        ]
        labels = [
            "Opening: the business question",
            "Method",
            "Demonstration: the report pages",
            "Findings: documented results",
            "Why it matters",
            "Closing",
        ]
        for i, para in enumerate(p["sentences"]):
            body += [
                f"**{labels[i] if i < len(labels) else 'Scene'}** ({srt_time(para_start.get(i, 0.0))[:-4]})",
                "",
                para,
                "",
            ]
        body += [
            "## Callouts on screen, synced to the spoken word",
            "",
            "Each callout appears when the narrator says the figure (word times measured with ElevenLabs Scribe, `timing/"
            + p["dir"]
            + ".words.json`). The dashboard page outline lights up with it.",
            "",
            "| Time | Figure | Meaning | Origin |",
            "| --- | --- | --- | --- |",
        ]
        for m in tl.marks:
            origin = "simulation on synthetic data" if m.kind == "sim" else "synthetic data"
            body.append(f"| {srt_time(m.t0)[3:-4]} | {m.value} | {m.label} | {origin} |")
        body += ["", "## Scene plan", ""]
        for sc in p["scenes"]:
            if sc["kind"] == "shots":
                body.append(
                    "- Dashboard pages: " + "; ".join(f"`{f}` ({t})" for f, t, _ in sc["shots"])
                )
            elif sc["kind"] == "card":
                body.append(f"- Result card: `projects/{p['dir']}/assets/readme/result-card.png`")
            elif sc["kind"] == "method":
                body.append("- Method steps: " + ", ".join(sc["steps"]))
            elif sc["kind"] == "benefit":
                body.append(
                    "- Figures on screen: " + "; ".join(f"{v} ({c})" for v, c in sc["tiles"])
                )
        (OUT / "narration" / f"{p['dir']}.md").write_text("\n".join(body) + "\n", encoding="utf-8")
        print("script", p["dir"])


if __name__ == "__main__":
    cmd = sys.argv[1]
    ids = sys.argv[2:] or list(PROJECTS)
    if cmd == "video":
        for i in ids:
            build_video(i)
    elif cmd == "gif":
        for i in ids:
            build_gif(i)
    elif cmd == "thumb":
        for i in ids:
            build_thumb(i)
    elif cmd == "covers":
        build_covers()
    elif cmd == "scripts":
        build_scripts()
    elif cmd == "regions":
        build_regions()
