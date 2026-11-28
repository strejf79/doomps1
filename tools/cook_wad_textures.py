#!/usr/bin/env python3
"""Cook FreeDoom (or Doom-format) wall textures → 4bpp TIM atlas pages.

Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.

Host-only. IWAD is not vendored — pass a local path:

  python3 tools/cook_wad_textures.py --wad third_party/iwads/freedoom1.wad \\
    -o assets/tex/wall_atlas.tim

Produces a 256×64 4bpp TIM (four 64×64 tiles, shared CLUT) for POLY_GT4 walls.
Keeps cook budgets tiny: one VRAM page strip + 16-color CLUT.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

# Default FreeDoom Phase-1 wall set (variety without huge pages).
DEFAULT_TEX = ("BRICK7", "BROWN1", "STARTAN2", "METAL1")
DEFAULT_FLATS = ("FLOOR0_1", "FLOOR4_8", "CEIL1_1", "FLAT5_7")
TILE = 64
ATLAS_W = 256  # 4 tiles × 64
ATLAS_H = 64


def read_wad_lumps(data: bytes):
    if data[0:4] not in (b"IWAD", b"PWAD"):
        raise ValueError("not a WAD")
    num, dir_ofs = struct.unpack_from("<II", data, 4)
    lumps = {}
    order = []
    for i in range(num):
        off, size, name = struct.unpack_from("<II8s", data, dir_ofs + i * 16)
        name = name.split(b"\0", 1)[0].decode("ascii", "replace").upper()
        lumps[name] = data[off : off + size]
        order.append(name)
    return lumps, order


def parse_playpal(lumps) -> list[tuple[int, int, int]]:
    raw = lumps.get("PLAYPAL")
    if not raw or len(raw) < 768:
        raise SystemExit("missing PLAYPAL")
    return [(raw[i], raw[i + 1], raw[i + 2]) for i in range(0, 768, 3)]


def parse_pnames(lumps) -> list[str]:
    raw = lumps["PNAMES"]
    n = struct.unpack_from("<I", raw, 0)[0]
    names = []
    for i in range(n):
        nm = raw[4 + i * 8 : 4 + i * 8 + 8].split(b"\0", 1)[0].decode("ascii", "replace").upper()
        names.append(nm)
    return names


def parse_textures(lumps) -> dict[str, dict]:
    """TEXTURE1 (+ TEXTURE2 if present) → name → {w,h,patches[]}."""
    out = {}
    for lump_name in ("TEXTURE1", "TEXTURE2"):
        raw = lumps.get(lump_name)
        if not raw:
            continue
        n = struct.unpack_from("<I", raw, 0)[0]
        for i in range(n):
            off = struct.unpack_from("<I", raw, 4 + i * 4)[0]
            name = raw[off : off + 8].split(b"\0", 1)[0].decode("ascii", "replace").upper()
            w, h = struct.unpack_from("<HH", raw, off + 12)
            patchcount = struct.unpack_from("<H", raw, off + 20)[0]
            patches = []
            for p in range(patchcount):
                base = off + 22 + p * 10
                ox, oy, patch = struct.unpack_from("<hhH", raw, base)
                patches.append((ox, oy, patch))
            out[name] = {"w": w, "h": h, "patches": patches}
    return out


def decode_patch(raw: bytes) -> tuple[int, int, list[list[int | None]]]:
    """Return (w, h, pixels[y][x]) with None = transparent."""
    w, h, _lo, _to = struct.unpack_from("<hhhh", raw, 0)
    colofs = [struct.unpack_from("<I", raw, 8 + i * 4)[0] for i in range(w)]
    pix = [[None] * w for _ in range(h)]
    for x in range(w):
        o = colofs[x]
        while o < len(raw):
            top = raw[o]
            o += 1
            if top == 0xFF:
                break
            length = raw[o]
            o += 2  # length + unused
            for dy in range(length):
                y = top + dy
                if 0 <= y < h:
                    pix[y][x] = raw[o + dy]
            o += length + 1  # pixels + unused
    return w, h, pix


def compose_texture(tex: dict, pnames: list[str], lumps, playpal):
    """Compose a Doom texture into RGB pixels (transparent → dark gray)."""
    tw, th = tex["w"], tex["h"]
    rgba = [[(32, 28, 24)] * tw for _ in range(th)]
    for ox, oy, pidx in tex["patches"]:
        if pidx < 0 or pidx >= len(pnames):
            continue
        pname = pnames[pidx]
        raw = lumps.get(pname)
        if not raw:
            continue
        pw, ph, pp = decode_patch(raw)
        for y in range(ph):
            ty = oy + y
            if ty < 0 or ty >= th:
                continue
            for x in range(pw):
                tx = ox + x
                if tx < 0 or tx >= tw:
                    continue
                c = pp[y][x]
                if c is None:
                    continue
                rgba[ty][tx] = playpal[c]
    return rgba


def nearest_resize(src, dw: int, dh: int):
    sh = len(src)
    sw = len(src[0]) if sh else 0
    out = []
    for y in range(dh):
        sy = min(sh - 1, (y * sh) // dh) if sh else 0
        row = []
        for x in range(dw):
            sx = min(sw - 1, (x * sw) // dw) if sw else 0
            row.append(src[sy][sx])
        out.append(row)
    return out


def quantize_shared(tiles: list[list[list[tuple[int, int, int]]]], ncolors: int = 16):
    """Median-cut-ish: pick palette from sampled pixels, map each tile."""
    samples = []
    for tile in tiles:
        for y in range(0, TILE, 2):
            for x in range(0, TILE, 2):
                samples.append(tile[y][x])
    # Seed palette with extremes + frequency buckets
    palette = [(40, 28, 24)]  # index 0 dark mortar-ish
    # Simple octree-lite: sort by luminance buckets
    buckets: dict[int, list] = {}
    for r, g, b in samples:
        key = ((r >> 5) << 6) | ((g >> 5) << 3) | (b >> 5)
        buckets.setdefault(key, []).append((r, g, b))
    ranked = sorted(buckets.values(), key=len, reverse=True)
    for group in ranked:
        if len(palette) >= ncolors:
            break
        # mean color
        n = len(group)
        r = sum(c[0] for c in group) // n
        g = sum(c[1] for c in group) // n
        b = sum(c[2] for c in group) // n
        palette.append((r, g, b))
    while len(palette) < ncolors:
        palette.append((0, 0, 0))

    def nearest(rgb):
        best, bd = 0, 1 << 30
        for i, p in enumerate(palette):
            dr, dg, db = rgb[0] - p[0], rgb[1] - p[1], rgb[2] - p[2]
            d = dr * dr + dg * dg + db * db
            if d < bd:
                bd, best = d, i
        return best

    indexed = []
    for tile in tiles:
        idx = [[0] * TILE for _ in range(TILE)]
        for y in range(TILE):
            for x in range(TILE):
                idx[y][x] = nearest(tile[y][x])
        indexed.append(idx)
    return palette[:ncolors], indexed


def rgb15(r: int, g: int, b: int) -> int:
    return (r >> 3) | ((g >> 3) << 5) | ((b >> 3) << 10)


def write_tim_4bpp(
    path: Path,
    palette,
    pixels_w,
    pixels_h,
    indexed_rows,
    vram_x: int = 320,
    vram_y: int = 0,
    clut_x: int = 0,
    clut_y: int = 480,
):
    """indexed_rows: list of h rows, each length w, values 0..15."""
    clut = [rgb15(*c) for c in palette]
    while len(clut) < 16:
        clut.append(0)
    pix_bytes = bytearray()
    for y in range(pixels_h):
        row = indexed_rows[y]
        for x in range(0, pixels_w, 2):
            lo = row[x] & 0xF
            hi = row[x + 1] & 0xF
            pix_bytes.append(lo | (hi << 4))
    mode = 0x08  # 4bpp + CLUT
    clut_data = b"".join(struct.pack("<H", c) for c in clut)
    clut_body = struct.pack(
        "<IHHHH", 12 + len(clut_data), clut_x, clut_y, 16, 1
    ) + clut_data
    # Pixel rect: w in 16-bit words = pixels/4 for 4bpp
    pix_body = struct.pack(
        "<IHHHH", 12 + len(pix_bytes), vram_x, vram_y, pixels_w // 4, pixels_h
    ) + pix_bytes
    tim = struct.pack("<II", 0x10, mode) + clut_body + pix_body
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(tim)
    return len(tim)


def decode_flat(raw: bytes) -> list[list[tuple[int, int, int]]]:
    """64×64 paletted flat → RGB via caller playpal mapping later."""
    if len(raw) < TILE * TILE:
        raise ValueError("flat too small")
    return [[raw[y * TILE + x] for x in range(TILE)] for y in range(TILE)]


def cook(wad_path: Path, names: list[str], out: Path) -> None:
    data = wad_path.read_bytes()
    lumps, _order = read_wad_lumps(data)
    playpal = parse_playpal(lumps)
    pnames = parse_pnames(lumps)
    textures = parse_textures(lumps)

    tiles_rgb = []
    used = []
    for name in names:
        key = name.upper()
        if key not in textures:
            # fuzzy: first texture starting with name
            alt = next((k for k in textures if k.startswith(key)), None)
            if not alt:
                raise SystemExit(f"texture {name} not in WAD")
            key = alt
        rgba = compose_texture(textures[key], pnames, lumps, playpal)
        # Sample a 64×64 window from upper-left (typical wall face)
        cropped = [row[: max(TILE, textures[key]["w"])] for row in rgba[: max(TILE, textures[key]["h"])]]
        tile = nearest_resize(cropped, TILE, TILE)
        tiles_rgb.append(tile)
        used.append(key)

    palette, indexed = quantize_shared(tiles_rgb, 16)

    # Pack left→right into 256×64 atlas
    rows = []
    for y in range(ATLAS_H):
        row = []
        for ti in range(4):
            row.extend(indexed[ti][y])
        rows.append(row)

    nbytes = write_tim_4bpp(out, palette, ATLAS_W, ATLAS_H, rows)
    manifest = out.with_suffix(".txt")
    manifest.write_text(
        "# wall atlas tile map (u0 = tile*64)\n"
        + "\n".join(f"{i}\t{n}" for i, n in enumerate(used))
        + "\n"
    )
    print(f"wrote {out} ({nbytes} bytes) tiles={used}")
    print(f"wrote {manifest}")


def cook_flats(wad_path: Path, names: list[str], out: Path) -> None:
    """Cook four 64×64 flats into a TIM atlas at VRAM (320,192)."""
    data = wad_path.read_bytes()
    lumps, _order = read_wad_lumps(data)
    playpal = parse_playpal(lumps)

    tiles_rgb = []
    used = []
    for name in names:
        key = name.upper()
        raw = lumps.get(key)
        if not raw:
            alt = next((k for k in lumps if k.startswith(key)), None)
            if not alt:
                raise SystemExit(f"flat {name} not in WAD")
            key = alt
            raw = lumps[key]
        idx = decode_flat(raw)
        rgb = [[playpal[idx[y][x]] for x in range(TILE)] for y in range(TILE)]
        tiles_rgb.append(rgb)
        used.append(key)

    palette, indexed = quantize_shared(tiles_rgb, 16)
    rows = []
    for y in range(ATLAS_H):
        row = []
        for ti in range(4):
            row.extend(indexed[ti][y])
        rows.append(row)

    nbytes = write_tim_4bpp(
        out, palette, ATLAS_W, ATLAS_H, rows,
        vram_x=320, vram_y=192, clut_x=32, clut_y=480,
    )
    manifest = out.with_suffix(".txt")
    manifest.write_text(
        "# flat atlas tile map (u0 = tile*64); VRAM (320,192)\n"
        + "\n".join(f"{i}\t{n}" for i, n in enumerate(used))
        + "\n"
    )
    print(f"wrote {out} ({nbytes} bytes) flats={used}")
    print(f"wrote {manifest}")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--wad", type=Path, required=True)
    ap.add_argument(
        "--textures",
        nargs="+",
        default=list(DEFAULT_TEX),
        help="exactly 4 texture names (default: BRICK7 BROWN1 STARTAN2 METAL1)",
    )
    ap.add_argument(
        "--flats",
        nargs="*",
        default=None,
        help="cook floor/ceil flats instead of walls (default set if flag alone)",
    )
    ap.add_argument("-o", "--output", type=Path, default=None)
    args = ap.parse_args()
    if not args.wad.is_file():
        raise SystemExit(f"missing IWAD: {args.wad}")
    if args.flats is not None:
        names = args.flats if args.flats else list(DEFAULT_FLATS)
        if len(names) != 4:
            raise SystemExit("need exactly 4 flat names")
        out = args.output or Path("assets/tex/flats.tim")
        cook_flats(args.wad, names, out)
        return 0
    if len(args.textures) != 4:
        raise SystemExit("need exactly 4 texture names for the 256×64 atlas")
    out = args.output or Path("assets/tex/wall_atlas.tim")
    cook(args.wad, args.textures, out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
