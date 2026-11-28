#!/usr/bin/env python3
"""Generate a lean 4bpp TIM strip for the Doom-like status face.

Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.

  python3 tools/gen_hud_tim.py

Writes:
  assets/tex/hud_face.tim  — 192×32 strip (6×32 slots)
  assets/tex/hud_face.txt  — slot map

Slots:
  0 healthy  1 mid  2 low  3 critical  4 ouch/pain  5 dead
VRAM: (320,256) below flats; CLUT at (48,480).
"""
from __future__ import annotations

import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FACE_W = 32
FACE_H = 32
SLOTS = 6
ATLAS_W = FACE_W * SLOTS  # 192
ATLAS_H = FACE_H


def rgb15(r: int, g: int, b: int, stp: int = 0) -> int:
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10) | (stp << 15)


def write_tim_4bpp(
    path: Path,
    clut: list[int],
    pixels_w: int,
    pixels_h: int,
    indexed_rows: list[list[int]],
    vram_x: int,
    vram_y: int,
    clut_x: int,
    clut_y: int,
) -> int:
    assert pixels_w % 4 == 0
    assert len(clut) == 16
    pix_bytes = bytearray()
    for y in range(pixels_h):
        row = indexed_rows[y]
        for x in range(0, pixels_w, 2):
            lo = row[x] & 0xF
            hi = row[x + 1] & 0xF
            pix_bytes.append(lo | (hi << 4))
    mode = 0x08
    clut_data = b"".join(struct.pack("<H", c) for c in clut)
    clut_body = struct.pack("<IHHHH", 12 + len(clut_data), clut_x, clut_y, 16, 1) + clut_data
    pix_body = struct.pack(
        "<IHHHH", 12 + len(pix_bytes), vram_x, vram_y, pixels_w // 4, pixels_h
    ) + pix_bytes
    tim = struct.pack("<II", 0x10, mode) + clut_body + pix_body
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(tim)
    return len(tim)


def blank(w: int, h: int) -> list[list[int]]:
    return [[0] * w for _ in range(h)]


def fill_rect(pix: list[list[int]], x0: int, y0: int, w: int, h: int, c: int) -> None:
    H = len(pix)
    W = len(pix[0])
    for y in range(y0, min(y0 + h, H)):
        row = pix[y]
        for x in range(x0, min(x0 + w, W)):
            if 0 <= x < W:
                row[x] = c


def fill_ellipse(pix: list[list[int]], cx: int, cy: int, rx: int, ry: int, c: int) -> None:
    H = len(pix)
    W = len(pix[0])
    for y in range(cy - ry, cy + ry + 1):
        if y < 0 or y >= H:
            continue
        for x in range(cx - rx, cx + rx + 1):
            if x < 0 or x >= W:
                continue
            dx = (x - cx) / max(rx, 1)
            dy = (y - cy) / max(ry, 1)
            if dx * dx + dy * dy <= 1.0:
                pix[y][x] = c


FACE_CLUT = [
    0,  # 0 transparent
    rgb15(220, 180, 140),  # 1 skin
    rgb15(180, 120, 90),  # 2 skin shadow
    rgb15(40, 40, 48),  # 3 eye white / dark
    rgb15(20, 20, 24),  # 4 pupil / outline
    rgb15(200, 40, 40),  # 5 blood / ouch
    rgb15(140, 30, 30),  # 6 dark blood
    rgb15(255, 220, 180),  # 7 highlight
    rgb15(90, 60, 40),  # 8 hair / brow
    rgb15(60, 40, 30),  # 9 dark hair
    rgb15(255, 80, 60),  # 10 pain flush
    rgb15(30, 90, 40),  # 11 (spare)
    rgb15(200, 200, 210),  # 12 (spare)
    rgb15(120, 120, 130),  # 13
    rgb15(255, 240, 120),  # 14
    rgb15(16, 16, 20),  # 15
]


def make_face(kind: str) -> list[list[int]]:
    """Procedural Marine-ish mug for HUD."""
    p = blank(FACE_W, FACE_H)
    # helmet rim
    fill_ellipse(p, 16, 17, 13, 14, 8)
    fill_ellipse(p, 16, 18, 12, 13, 1)
    fill_ellipse(p, 16, 20, 10, 10, 2)

    if kind == "dead":
        fill_ellipse(p, 16, 18, 12, 13, 2)
        # X eyes
        fill_rect(p, 9, 14, 5, 1, 4)
        fill_rect(p, 11, 12, 1, 5, 4)
        fill_rect(p, 18, 14, 5, 1, 4)
        fill_rect(p, 20, 12, 1, 5, 4)
        # slack mouth
        fill_ellipse(p, 16, 24, 4, 3, 4)
        fill_rect(p, 8, 10, 4, 2, 5)
        fill_rect(p, 20, 22, 5, 3, 6)
        return p

    if kind == "ouch":
        fill_ellipse(p, 16, 18, 12, 13, 10)
        fill_ellipse(p, 16, 20, 10, 9, 1)
        # squeezed eyes
        fill_rect(p, 9, 15, 5, 2, 4)
        fill_rect(p, 18, 15, 5, 2, 4)
        # open yell
        fill_ellipse(p, 16, 24, 5, 4, 4)
        fill_rect(p, 14, 23, 4, 3, 5)
        fill_rect(p, 6, 12, 3, 3, 5)
        return p

    # brows + eyes
    brow_y = 12
    eye_y = 15
    mouth_y = 23
    if kind == "mid":
        brow_y = 13
        mouth_y = 24
    elif kind == "low":
        brow_y = 14
        eye_y = 16
        mouth_y = 24
    elif kind == "crit":
        brow_y = 15
        eye_y = 16
        mouth_y = 25

    fill_rect(p, 8, brow_y, 6, 1, 8)
    fill_rect(p, 18, brow_y, 6, 1, 8)
    fill_rect(p, 9, eye_y, 5, 3, 7)
    fill_rect(p, 18, eye_y, 5, 3, 7)
    fill_rect(p, 11, eye_y + 1, 2, 2, 4)
    fill_rect(p, 20, eye_y + 1, 2, 2, 4)

    if kind == "healthy":
        # slight smile
        fill_rect(p, 11, mouth_y, 10, 1, 4)
        fill_rect(p, 10, mouth_y - 1, 1, 1, 4)
        fill_rect(p, 21, mouth_y - 1, 1, 1, 4)
    elif kind == "mid":
        fill_rect(p, 11, mouth_y, 10, 1, 4)
    elif kind == "low":
        fill_rect(p, 11, mouth_y, 10, 1, 4)
        fill_rect(p, 10, mouth_y + 1, 1, 1, 4)
        fill_rect(p, 21, mouth_y + 1, 1, 1, 4)
        fill_rect(p, 7, 20, 3, 2, 5)
    else:  # crit
        fill_ellipse(p, 16, mouth_y, 4, 2, 4)
        fill_rect(p, 6, 11, 4, 3, 5)
        fill_rect(p, 22, 19, 4, 4, 6)
        fill_rect(p, 12, 10, 2, 2, 5)

    return p


def build_atlas() -> tuple[list[list[int]], list[str]]:
    atlas = blank(ATLAS_W, ATLAS_H)
    names = ["healthy", "mid", "low", "crit", "ouch", "dead"]
    makers = [make_face(k) for k in names]
    for i, src in enumerate(makers):
        ox = i * FACE_W
        for y in range(FACE_H):
            for x in range(FACE_W):
                c = src[y][x]
                if c:
                    atlas[y][ox + x] = c
    return atlas, names


def main() -> int:
    tex = ROOT / "assets" / "tex"
    atlas, names = build_atlas()
    n = write_tim_4bpp(
        tex / "hud_face.tim",
        FACE_CLUT,
        ATLAS_W,
        ATLAS_H,
        atlas,
        vram_x=320,
        vram_y=256,
        clut_x=48,
        clut_y=480,
    )
    (tex / "hud_face.txt").write_text(
        "# hud face strip: u0 = slot*32, each 32×32\n"
        + "\n".join(f"{i}\t{n}" for i, n in enumerate(names))
        + "\n"
    )
    print(f"wrote {tex / 'hud_face.tim'} ({n} bytes) slots={names}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
