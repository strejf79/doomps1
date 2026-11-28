#!/usr/bin/env python3
"""Generate host-cooked 4bpp TIM sheets for sprites + weapon viewmodels.

Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.

No IWAD required — procedural silhouettes kept tiny for VRAM budgets:

  python3 tools/gen_sprite_tim.py

Writes:
  assets/tex/sprites.tim   — 256×64 actor/item/projectile atlas (8×32 slots)
  assets/tex/weapons.tim   — 256×64 viewmodel strip (4×64 slots)
  assets/tex/sprites.txt / weapons.txt — slot maps
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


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
    mode = 0x08  # 4bpp + CLUT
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


def stamp_slot(dst: list[list[int]], ox: int, src: list[list[int]]) -> None:
    for y, row in enumerate(src):
        for x, c in enumerate(row):
            if c:
                dst[y][ox + x] = c


def make_zombie(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    # legs
    fill_rect(p, 10, 40, 5, 20, 3)
    fill_rect(p, 17, 40, 5, 20, 3)
    # torso
    fill_rect(p, 9, 22, 14, 20, 2)
    # arms
    fill_rect(p, 4, 24, 5, 14, 2)
    fill_rect(p, 23, 24, 5, 14, 2)
    # head
    fill_ellipse(p, 16, 14, 6, 7, 1)
    # eyes
    fill_rect(p, 13, 13, 2, 2, 4)
    fill_rect(p, 18, 13, 2, 2, 4)
    return p


def make_imp(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 9, 38, 5, 22, 6)
    fill_rect(p, 18, 38, 5, 22, 6)
    fill_rect(p, 8, 20, 16, 20, 5)
    fill_rect(p, 3, 22, 5, 12, 5)
    fill_rect(p, 24, 22, 5, 12, 5)
    fill_ellipse(p, 16, 12, 7, 7, 5)
    # horns
    fill_rect(p, 9, 4, 3, 6, 7)
    fill_rect(p, 20, 4, 3, 6, 7)
    fill_rect(p, 13, 12, 2, 2, 4)
    fill_rect(p, 18, 12, 2, 2, 4)
    return p


def make_corpse(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    # flattened body near floor
    fill_ellipse(p, 16, 54, 14, 6, 3)
    fill_ellipse(p, 10, 52, 5, 4, 1)
    fill_rect(p, 18, 50, 10, 4, 2)
    return p


def make_health(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 6, 36, 20, 18, 8)
    fill_rect(p, 14, 38, 4, 14, 1)
    fill_rect(p, 10, 42, 12, 4, 1)
    return p


def make_ammo(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 8, 40, 16, 14, 9)
    fill_rect(p, 10, 42, 4, 10, 10)
    fill_rect(p, 16, 42, 4, 10, 10)
    fill_rect(p, 22, 42, 1, 10, 7)
    return p


def make_shotgun_item(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 4, 46, 24, 4, 11)
    fill_rect(p, 20, 42, 8, 4, 3)
    fill_rect(p, 6, 50, 6, 6, 2)
    return p


def make_chaingun_item(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 8, 40, 16, 12, 12)
    fill_rect(p, 10, 38, 4, 4, 10)
    fill_rect(p, 18, 38, 4, 4, 10)
    fill_rect(p, 12, 52, 8, 4, 3)
    return p


def make_rocket_proj(w: int = 32, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_ellipse(p, 16, 40, 5, 10, 13)
    fill_rect(p, 14, 30, 4, 10, 10)
    fill_rect(p, 13, 48, 6, 4, 4)  # exhaust glow
    return p


def make_pistol_vm(w: int = 64, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    # grip
    fill_rect(p, 28, 40, 10, 20, 3)
    # slide / barrel
    fill_rect(p, 18, 28, 28, 12, 11)
    fill_rect(p, 40, 30, 14, 6, 10)
    fill_rect(p, 22, 24, 8, 6, 2)
    return p


def make_shotgun_vm(w: int = 64, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 8, 36, 44, 8, 11)
    fill_rect(p, 40, 32, 18, 6, 10)
    fill_rect(p, 10, 44, 14, 14, 2)
    fill_rect(p, 24, 44, 6, 10, 3)
    return p


def make_chaingun_vm(w: int = 64, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 16, 30, 28, 18, 12)
    fill_rect(p, 40, 34, 16, 8, 10)
    fill_rect(p, 18, 26, 8, 6, 11)
    fill_rect(p, 28, 26, 8, 6, 11)
    fill_rect(p, 20, 48, 16, 10, 3)
    return p


def make_rocket_vm(w: int = 64, h: int = 64) -> list[list[int]]:
    p = blank(w, h)
    fill_rect(p, 12, 34, 36, 14, 13)
    fill_ellipse(p, 48, 40, 8, 6, 10)
    fill_rect(p, 14, 48, 12, 12, 2)
    fill_rect(p, 18, 28, 10, 8, 11)
    return p


SPRITE_CLUT = [
    0,  # 0 transparent / black
    rgb15(220, 180, 140),  # 1 skin
    rgb15(40, 90, 50),  # 2 zombie suit
    rgb15(30, 30, 40),  # 3 dark pants
    rgb15(255, 60, 40),  # 4 eyes / glow
    rgb15(180, 70, 40),  # 5 imp body
    rgb15(120, 40, 20),  # 6 imp legs
    rgb15(255, 200, 80),  # 7 horns / tip
    rgb15(40, 200, 60),  # 8 health box
    rgb15(200, 180, 40),  # 9 ammo box
    rgb15(180, 180, 190),  # 10 metal light
    rgb15(90, 90, 100),  # 11 metal dark
    rgb15(200, 100, 40),  # 12 chaingun body
    rgb15(60, 120, 60),  # 13 rocket body
    rgb15(255, 240, 120),  # 14 highlight
    rgb15(20, 20, 24),  # 15 outline
]

WEAPON_CLUT = [
    0,
    rgb15(40, 40, 48),
    rgb15(90, 70, 50),  # wood
    rgb15(50, 40, 30),
    rgb15(255, 80, 40),
    rgb15(200, 60, 30),
    rgb15(160, 50, 20),
    rgb15(255, 200, 80),
    rgb15(40, 200, 60),
    rgb15(200, 180, 40),
    rgb15(200, 200, 210),  # 10 metal
    rgb15(110, 110, 120),  # 11
    rgb15(180, 90, 40),  # 12
    rgb15(50, 100, 50),  # 13 rocket green
    rgb15(255, 240, 160),
    rgb15(16, 16, 20),
]


def build_sprites() -> tuple[list[list[int]], list[str]]:
    atlas = blank(256, 64)
    makers = [
        ("zombie", make_zombie),
        ("imp", make_imp),
        ("corpse", make_corpse),
        ("health", make_health),
        ("ammo", make_ammo),
        ("shotgun", make_shotgun_item),
        ("chaingun", make_chaingun_item),
        ("rocket", make_rocket_proj),
    ]
    names = []
    for i, (name, fn) in enumerate(makers):
        stamp_slot(atlas, i * 32, fn())
        names.append(name)
    return atlas, names


def build_weapons() -> tuple[list[list[int]], list[str]]:
    atlas = blank(256, 64)
    makers = [
        ("pistol", make_pistol_vm),
        ("shotgun", make_shotgun_vm),
        ("chaingun", make_chaingun_vm),
        ("rocket", make_rocket_vm),
    ]
    names = []
    for i, (name, fn) in enumerate(makers):
        src = fn()
        for y in range(64):
            for x in range(64):
                c = src[y][x]
                if c:
                    atlas[y][i * 64 + x] = c
        names.append(name)
    return atlas, names


def main() -> int:
    tex = ROOT / "assets" / "tex"

    sprites, snames = build_sprites()
    # Wall atlas occupies VRAM (320,0) h=64; sprites sit directly below.
    n = write_tim_4bpp(
        tex / "sprites.tim",
        SPRITE_CLUT,
        256,
        64,
        sprites,
        vram_x=320,
        vram_y=64,
        clut_x=0,
        clut_y=481,
    )
    (tex / "sprites.txt").write_text(
        "# sprite atlas: u0 = slot*32, each 32×64\n"
        + "\n".join(f"{i}\t{n}" for i, n in enumerate(snames))
        + "\n"
    )
    print(f"wrote {tex / 'sprites.tim'} ({n} bytes) slots={snames}")

    weapons, wnames = build_weapons()
    n = write_tim_4bpp(
        tex / "weapons.tim",
        WEAPON_CLUT,
        256,
        64,
        weapons,
        vram_x=320,
        vram_y=128,
        clut_x=16,
        clut_y=480,
    )
    (tex / "weapons.txt").write_text(
        "# weapon viewmodel strip: u0 = slot*64, each 64×64\n"
        + "\n".join(f"{i}\t{n}" for i, n in enumerate(wnames))
        + "\n"
    )
    print(f"wrote {tex / 'weapons.tim'} ({n} bytes) slots={wnames}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
