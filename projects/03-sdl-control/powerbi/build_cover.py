"""Blend the Home hero image into the page background.

    python projects/03-sdl-control/powerbi/build_cover.py

The image supplied by the project owner (assets/brand/control-hero-original.png, converted from the
attached WebP) has a cream background a few levels off the Ivory token of the page, which leaves a
faint rectangle. This cuts the empty cream margins above and below the drawing and writes a copy,
assets/brand/control-hero-blended.png, whose four edges fade to the Ivory token. The original is
not modified; the facilities, trucks and charts are left as they are.
"""

from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SRC = HERE / "assets" / "brand" / "control-hero-original.png"
OUT = HERE / "assets" / "brand" / "control-hero-blended.png"
CROP_TOP, CROP_BOTTOM = 200, 900
IVORY = json.loads((ROOT / "docs" / "design-system" / "tokens.json").read_text(encoding="utf-8"))[
    "light"
]["sa-ivory"]


def read_png_rgb(path: Path) -> np.ndarray:
    data = path.read_bytes()
    pos, idat, header = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos : pos + 8])
        body = data[pos + 8 : pos + 8 + n]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    w, h, depth, ctype, _, _, interlace = header
    assert (depth, ctype, interlace) == (8, 2, 0), "expected 8-bit RGB, not interlaced"
    raw = zlib.decompress(idat)
    stride, bpp = w * 3, 3
    out = np.zeros((h, stride), dtype=np.uint8)
    prev = bytearray(stride)
    for y in range(h):
        ft = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1 : (y + 1) * (stride + 1)])
        if ft == 1:
            for i in range(bpp, stride):
                line[i] = (line[i] + line[i - bpp]) & 255
        elif ft == 2:
            for i in range(stride):
                line[i] = (line[i] + prev[i]) & 255
        elif ft == 3:
            for i in range(stride):
                left = line[i - bpp] if i >= bpp else 0
                line[i] = (line[i] + ((left + prev[i]) >> 1)) & 255
        elif ft == 4:
            for i in range(stride):
                a = line[i - bpp] if i >= bpp else 0
                b = prev[i]
                c = prev[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                pred = a if pa <= pb and pa <= pc else (b if pb <= pc else c)
                line[i] = (line[i] + pred) & 255
        out[y] = np.frombuffer(bytes(line), dtype=np.uint8)
        prev = line
    return out.reshape(h, w, 3)


def write_png_rgb(path: Path, img: np.ndarray) -> None:
    h, w, _ = img.shape
    raw = b"".join(b"\x00" + img[y].tobytes() for y in range(h))

    def chunk(kind: bytes, body: bytes) -> bytes:
        crc = zlib.crc32(kind + body) & 0xFFFFFFFF
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", crc)

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def smooth(t: np.ndarray) -> np.ndarray:
    t = np.clip(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


def main() -> None:
    img = read_png_rgb(SRC).astype(np.float64)
    # the drawing occupies rows 224 to 873 of 941; the cream margins above and below are cut so
    # the network fills the Home column (nothing drawn is removed)
    img = img[CROP_TOP:CROP_BOTTOM]
    h, w, _ = img.shape
    ivory = np.array([int(IVORY[i : i + 2], 16) for i in (1, 3, 5)], dtype=np.float64)
    x = np.arange(w)[None, :] / w
    y = np.arange(h)[:, None] / h
    left = smooth(1 - x / 0.04) * np.ones((h, 1))  # the factories reach the left edge
    right = smooth(1 - (1 - x) / 0.04) * np.ones((h, 1))
    top = smooth(1 - y / 0.06) * np.ones((1, w))
    bottom = smooth(1 - (1 - y) / 0.06) * np.ones((1, w))
    alpha = np.maximum.reduce([left, right, top, bottom])[..., None]
    out = img * (1 - alpha) + ivory * alpha
    write_png_rgb(OUT, np.clip(np.rint(out), 0, 255).astype(np.uint8))
    print(f"wrote {OUT.name} ({OUT.stat().st_size // 1024} KB), ivory {IVORY}")


if __name__ == "__main__":
    main()
