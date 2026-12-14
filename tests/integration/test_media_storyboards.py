"""Checks the portfolio video media (docs/media/video).

Every figure that is narrated or shown on screen must be in the project's own documents, a documented
rounding of one, or a plain count word. Files must exist and meet the technical brief
(1920x1080, 30 fps, 60 to 120 seconds, no dashes in the text, subtitles in order).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
VIDEO = ROOT / "docs" / "media" / "video"
sys.path.insert(0, str(VIDEO / "src"))

from storyboards import PROJECTS  # noqa: E402

# Figures that are rounded from a documented value (value in the documents -> value spoken or shown).
ROUNDINGS = {
    "06": {"1.93"},  # 1,926,308 CU of cost of poor quality
    "07": {"4.35"},  # 4,347,158 CU current policy total cost
    "08": {
        "8.2",
        "1.91",
        "4.15",
        "6.9",
        "9.3",
        "1.9",
        "4.2",
    },  # 8,219,773; 1,910,352; 4,153,219; 6,878,355; 9,281,922
}
# Numbers that are not results: years, counts of pages or steps, scenario ids, percentages of the narration style.
NOT_RESULTS = {
    "01",
    "02",
    "03",
    "04",
    "05",
    "06",
    "07",
    "08",
    "2024",
    "2025",
    "2026",
    "10",
    "95",
    "1",
    "2",
    "3",
    "5",
}


# Counts the narration spells out in words (Seventeen KPIs, nine events, ...), shown as digits in a callout.
COUNT_WORDS = {
    "4",
    "9",
    "12",
    "15",
    "17",
    "20",
    "21",
    "27",
    "80",
    "180",
    "500",
    "400",
    "300",
    "52",
    "6",
    "3",
}


def _docs(project_dir: str) -> str:
    base = ROOT / "projects" / project_dir
    files = (
        list((base / "reports").rglob("*.md"))
        + [base / "README.md"]
        + list((base / "docs").rglob("*.md"))
    )
    return "\n".join(
        f.read_text(encoding="utf-8", errors="ignore") for f in files if f.exists()
    ).replace(",", "")


def _numbers(pid: str) -> set[str]:
    p = PROJECTS[pid]
    text = " ".join(p["sentences"])
    for sc in p["scenes"]:
        if sc["kind"] == "benefit":
            text += " " + " ".join(f"{v} {c}" for v, c in sc["tiles"])
        if sc["kind"] == "method":
            text += " " + " ".join(f"{t} {d}" for t, d, _icon, _at in sc["steps"])
    return {n.rstrip(".,").replace(",", "") for n in re.findall(r"\d[\d,]*\.?\d*", text)}


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_figures_come_from_project_documents(pid: str) -> None:
    docs = _docs(PROJECTS[pid]["dir"])
    allowed = ROUNDINGS.get(pid, set()) | NOT_RESULTS
    missing = [n for n in sorted(_numbers(pid)) if n not in docs and n not in allowed]
    assert not missing, f"figures not found in the project documents: {missing}"


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_text_has_no_dashes_and_labels_synthetic_data(pid: str) -> None:
    p = PROJECTS[pid]
    text = " ".join(p["sentences"])
    assert not re.search("[—–]", text)
    assert "synthetic" in text.lower() or "simulat" in text.lower()
    assert text.rstrip().endswith(
        f"project {['one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight'][int(pid) - 1]} of the Synthetic Decision Lab."
    )


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_media_files_exist(pid: str) -> None:
    d = PROJECTS[pid]["dir"]
    for rel in (
        f"subtitles/{d}.en.srt",
        f"subtitles/{d}.en.vtt",
        f"thumbnails/{d}-thumbnail-1920x1080.png",
        f"gifs/{d}-preview.gif",
        f"narration/{d}.md",
    ):
        assert (VIDEO / rel).is_file(), rel


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_release_media_is_valid_when_present(pid: str) -> None:
    """The MP4 and MP3 files are release assets (media-v1), not committed: check them if downloaded."""
    d = PROJECTS[pid]["dir"]
    files = [VIDEO / "audio" / f"{d}.mp3", VIDEO / "mp4" / f"{d}-walkthrough.mp4"]
    if not all(f.is_file() for f in files):
        pytest.skip("MP4 and MP3 are release assets (media-v1); download them to check")
    assert all(f.stat().st_size > 50_000 for f in files)


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_subtitles_are_ordered_and_inside_the_video(pid: str) -> None:
    srt = (VIDEO / "subtitles" / f"{PROJECTS[pid]['dir']}.en.srt").read_text(encoding="utf-8")
    times = re.findall(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", srt)
    assert len(times) >= 10
    prev_end = 0.0
    for t in times:
        a = int(t[0]) * 3600 + int(t[1]) * 60 + int(t[2]) + int(t[3]) / 1000
        b = int(t[4]) * 3600 + int(t[5]) * 60 + int(t[6]) + int(t[7]) / 1000
        assert a >= prev_end - 0.001 and b > a
        prev_end = b
    assert 60 <= prev_end <= 120
    assert not re.search("[—–]", srt)


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_mp4_meets_the_brief(pid: str) -> None:
    import subprocess

    try:
        import imageio_ffmpeg

        ff = imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        pytest.skip("imageio_ffmpeg not installed")
    mp4 = VIDEO / "mp4" / f"{PROJECTS[pid]['dir']}-walkthrough.mp4"
    if not mp4.is_file():
        pytest.skip("MP4 is a release asset (media-v1); download it to check")
    out = subprocess.run(
        [ff, "-hide_banner", "-i", str(mp4)],
        capture_output=True,
        text=True,
    ).stderr
    assert "1920x1080" in out and "30 fps" in out and "h264" in out and "aac" in out
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", out)
    seconds = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    assert 60 <= seconds <= 120


def _tokens(pid: str) -> list[str]:
    return [
        re.sub(r"[^a-z0-9]", "", w.lower()) for s in PROJECTS[pid]["sentences"] for w in s.split()
    ]


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_callouts_are_spoken_in_order_and_come_from_the_documents(pid: str) -> None:
    toks, pos, docs = _tokens(pid), 0, _docs(PROJECTS[pid]["dir"])
    allowed = ROUNDINGS.get(pid, set()) | NOT_RESULTS | COUNT_WORDS
    for phrase, value, label, kind in PROJECTS[pid]["marks"]:
        want = [re.sub(r"[^a-z0-9]", "", w.lower()) for w in phrase.split()]
        hits = [k for k in range(pos, len(toks) - len(want) + 1) if toks[k : k + len(want)] == want]
        assert hits, f"callout phrase not spoken after the previous callout: {phrase!r}"
        pos = hits[0] + len(want)
        assert kind in {"s", "sim"} and label
        bad = [
            n
            for n in re.findall(r"\d[\d,]*\.?\d*", value)
            if n.rstrip(".,").replace(",", "") not in docs
            and n.rstrip(".,").replace(",", "") not in allowed
        ]
        assert not bad, f"callout figure not in the project documents: {value!r} {bad}"


@pytest.mark.parametrize("pid", sorted(PROJECTS))
def test_word_timings_cover_the_narration(pid: str) -> None:
    import json

    words = json.loads(
        (VIDEO / "timing" / f"{PROJECTS[pid]['dir']}.words.json").read_text(encoding="utf-8")
    )
    spoken = [re.sub(r"[^a-z0-9]", "", w["text"].lower()) for w in words]
    assert abs(len(spoken) - len(_tokens(pid))) <= 2
    starts = [w["start"] for w in words]
    assert starts == sorted(starts)


def test_covers_exist() -> None:
    for name in (
        "signal-structure-cover-devto-1000x420.png",
        "signal-structure-cover-medium-1400x788.png",
    ):
        assert (VIDEO / "covers" / name).is_file()
