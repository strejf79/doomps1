#!/usr/bin/env python3
"""Generate a 4×64 host flat atlas TIM (floors/ceilings) — no IWAD required.

Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.

  python3 tools/gen_flat_tim.py

Writes assets/tex/flats.tim (256×64 4bpp) + flats.txt.
VRAM: pixels (320,192) below weapons; CLUT (32,480).
Prefer FreeDoom flats via cook_wad_textures.py --flats when an IWAD is available.
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TILE = 64
ATLAS_W = 256
ATLAS_H = 64


def rgb15(r: int, g: int, b: int) -> int:
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


def write_tim(
    path: Path,
    palette: list[tuple[int, int, int]],
    indexed_rows: list[list[int]],
) -> int:
    clut = [rgb15(*c) for c in palette]
    while len(clut) < 16:
        clut.append(0)
    pix_bytes = bytearray()
    for y in range(ATLAS_H):
        row = indexed_rows[y]
        for x in range(0, ATLAS_W, 2):
            lo = row[x] & 0xF
            hi = row[x + 1] & 0xF
            pix_bytes.append(lo | (hi << 4))
    mode = 0x08
    clut_data = b"".join(struct.pack("<H", c) for c in clut)
    clut_body = struct.pack("<IHHHH", 12 + len(clut_data), 32, 480, 16, 1) + clut_data
    pix_body = struct.pack(
        "<IHHHH", 12 + len(pix_bytes), 320, 192, ATLAS_W // 4, ATLAS_H
    ) + pix_bytes
    tim = struct.pack("<II", 0x10, mode) + clut_body + pix_body
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(tim)
    return len(tim)


def tile_checker(base: int, a: int, b: int) -> list[list[int]]:
    pix = [[0] * TILE for _ in range(TILE)]
    for y in range(TILE):
        for x in range(TILE):
            cell = ((x // 8) ^ (y // 8)) & 1
            pix[y][x] = a if cell else b
            if (x % 8) == 0 or (y % 8) == 0:
                pix[y][x] = base
    return pix


def tile_noise(seed: int, lo: int, hi: int) -> list[list[int]]:
    pix = [[0] * TILE for _ in range(TILE)]
    s = seed * 1103515245 + 12345
    for y in range(TILE):
        for x in range(TILE):
            s = (s * 1103515245 + 12345) & 0x7FFFFFFF
            pix[y][x] = lo + (s % (hi - lo + 1))
            if ((x + y) & 15) == 0:
                pix[y][x] = lo
    return pix


def tile_ribs(lo: int, hi: int) -> list[list[int]]:
    pix = [[0] * TILE for _ in range(TILE)]
    for y in range(TILE):
        for x in range(TILE):
            band = (y // 4) & 1
            pix[y][x] = hi if band else lo
            if (x % 16) < 2:
                pix[y][x] = lo
    return pix


def tile_slime(lo: int, mid: int, hi: int) -> list[list[int]]:
    pix = [[0] * TILE for _ in range(TILE)]
    for y in range(TILE):
        for x in range(TILE):
            v = ((x * 3 + y * 5) ^ (x * y)) & 15
            if v < 4:
                pix[y][x] = lo
            elif v < 10:
                pix[y][x] = mid
            else:
                pix[y][x] = hi
    return pix


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "assets/tex/flats.tim")
    # Shared 16-color flat palette (stone / rust / ceiling / slime).
    palette = [
        (28, 24, 22),
        (70, 62, 54),
        (110, 100, 88),
        (150, 138, 120),
        (90, 70, 50),
        (130, 95, 60),
        (170, 130, 80),
        (60, 60, 70),
        (100, 100, 115),
        (140, 140, 155),
        (40, 70, 40),
        (60, 110, 50),
        (90, 150, 70),
        (50, 40, 30),
        (200, 180, 140),
        (20, 20, 20),
    ]
    tiles = [
        tile_checker(0, 1, 2),  # FLOOR0-ish
        tile_noise(7, 4, 6),  # FLOOR4 rust
        tile_ribs(7, 9),  # CEIL panel
        tile_slime(10, 11, 12),  # NUKAGE / goo
    ]
    names = ["FLOOR0_1", "FLOOR4_8", "CEIL1_1", "FLAT5_7"]
    rows = []
    for y in range(TILE):
        row = []
        for ti in range(4):
            row.extend(tiles[ti][y])
        rows.append(row)
    n = write_tim(out, palette, rows)
    manifest = out.with_suffix(".txt")
    manifest.write_text(
        "# flat atlas tile map (u0 = tile*64); VRAM (320,192)\n"
        + "\n".join(f"{i}\t{n}" for i, n in enumerate(names))
        + "\n"
    )
    print(f"wrote {out} ({n} bytes) tiles={names}")
    print(f"wrote {manifest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
