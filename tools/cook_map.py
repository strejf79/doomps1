#!/usr/bin/env python3
"""Cook intermediate JSON or Doom WAD → DPM1 v2 .map.bin (+ C embed).

Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
Hardens FreeDoom subsets under RAM budgets; emits things + exit.
"""
from __future__ import annotations

import argparse
import json
import struct
import sys
from collections import deque
from pathlib import Path

MAGIC = 0x314D5044  # DPM1
VERSION = 3

BUDGET_SECTORS = 24
BUDGET_WALLS = 384
BUDGET_THINGS = 32
BUDGET_BYTES = 12288

# Soft caps for a single portal flood without far LOD (runtime MAX_VIS=24).
# Cooker fails if any flood from a non-LOD sector can exceed these without LOD.
SOFT_VIS_WALLS = 160
SOFT_VIS_SECTORS = 16
LOD_HOP = 3  # sectors at hop >= LOD_HOP get lod=1

HDR_FMT = "<IHHHH hhhh hhh HH"  # magic ver sec wall thing | spawnxyz yaw sec | exitxyz sec | flags reserved
# Actually: I H H H H  h h h h  h h h  H H
HDR_FMT = "<IHHHH hhhh hhh HH".replace(" ", "")
# v3: + flat_floor, flat_ceil, elev, reserved
SEC_FMT = "<hhBBBBBBhhhhHHBBBB"
WALL_FMT = "<hhhhhBBBB"
THING_FMT = "<HhhhHH"

FLAT_NONE = 0xFF

# Vanilla / FreeDoom lift & platform linedef specials (tag → sector).
LIFT_SPECIALS = {
    10, 21, 62, 88, 120, 121, 122, 123,
    18, 20, 22, 95, 47, 53, 54, 87, 89,
    5, 19, 36, 37, 38, 56, 70, 71, 98, 101,
}

# Flat name → atlas tile (tools/gen_flat_tim.py / cook flats).
FLAT_TEX = {
    "FLOOR0_1": 0,
    "FLOOR0_3": 0,
    "FLOOR0_6": 0,
    "FLAT5_4": 0,
    "FLOOR4_8": 1,
    "FLOOR5_1": 1,
    "FLOOR5_2": 1,
    "FLAT5_5": 1,
    "CEIL1_1": 2,
    "CEIL1_2": 2,
    "CEIL3_5": 2,
    "FLAT20": 2,
    "FLAT5_7": 3,
    "FLAT5_8": 3,
    "NUKAGE1": 3,
    "LAVA1": 3,
    "GATE1": 3,
}

THING_PLAYER = 1
THING_EXIT = 999
THING_ZOMBIE = 3004
THING_IMP = 3001
THING_SHOTGUN = 2001
THING_AMMO = 2007
THING_HEALTH = 2014
THING_CHAINGUN = 2002

ENEMY_TYPES = {3004, 3001, 9, 3002, 3003, 3005, 3006}
PICKUP_TYPES = {2001, 2002, 2007, 2014, 2011, 2012, 2018}
EXIT_LINE_SPECIALS = {11, 51, 52, 124}

# FreeDoom wall names → atlas tile (tools/cook_wad_textures.py defaults).
ATLAS_TEX = {
    "BRICK7": 0,
    "BRICK": 0,
    "BRICK1": 0,
    "BRICK2": 0,
    "BRICK3": 0,
    "BRICK4": 0,
    "BRICK5": 0,
    "BRICK6": 0,
    "BRICK8": 0,
    "BRICK9": 0,
    "BROWN1": 1,
    "BROWN144": 1,
    "BROWN96": 1,
    "BROWNGRN": 1,
    "BROWNHUG": 1,
    "BROWNPIP": 1,
    "STARTAN1": 2,
    "STARTAN2": 2,
    "STARTAN3": 2,
    "METAL1": 3,
    "METAL": 3,
    "METAL2": 3,
    "METAL3": 3,
    "SUPPORT": 3,
    "STEPTOP": 3,
}

WALL_FLAG_DOOR = 0x01
# bits 1-2 = atlas tile 0..3
WALL_TEX_SHIFT = 1
WALL_FLAG_LIFT = 0x08


def shade(rgb, brightness: int):
    return tuple(min(255, (c * brightness) // 255) for c in rgb)


def flat_tile_for_name(name: str) -> int:
    if not name:
        return FLAT_NONE
    key = name.upper().rstrip("\0")
    if key in FLAT_TEX:
        return FLAT_TEX[key]
    for prefix, tile in FLAT_TEX.items():
        if key.startswith(prefix):
            return tile
    # Stable 0..3 from name; still textured (host atlas always has 4 tiles).
    return sum(ord(c) for c in key) & 3


def write_mapbin(path: Path, sectors, walls, things, spawn, exit_info, flags=0) -> bytes:
    buf = bytearray()
    buf += struct.pack(
        HDR_FMT,
        MAGIC,
        VERSION,
        len(sectors),
        len(walls),
        len(things),
        spawn["x"],
        spawn["z"],
        spawn.get("yaw", 0),
        spawn["sector"],
        exit_info.get("x", 0),
        exit_info.get("z", 0),
        exit_info.get("sector", -1),
        flags,
        0,
    )
    for s in sectors:
        light = s.get("light") or shade(s.get("rgb", (255, 255, 255)), s.get("brightness", 255))
        buf += struct.pack(
            SEC_FMT,
            s["floor_y"],
            s["ceil_y"],
            s.get("color_id", 0),
            s.get("brightness", 255),
            light[0],
            light[1],
            light[2],
            s.get("lod", 0),
            s["min_x"],
            s["max_x"],
            s["min_z"],
            s["max_z"],
            s["wall_begin"],
            s["wall_count"],
            s.get("flat_floor", FLAT_NONE),
            s.get("flat_ceil", FLAT_NONE),
            s.get("elev", 0),
            0,
        )
    for w in walls:
        buf += struct.pack(
            WALL_FMT,
            w["x0"],
            w["z0"],
            w["x1"],
            w["z1"],
            w.get("portal_to", -1),
            w.get("ar", 180),
            w.get("ag", 180),
            w.get("ab", 180),
            w.get("flags", 0),
        )
    for t in things:
        buf += struct.pack(
            THING_FMT,
            t["type"],
            t["x"],
            t["z"],
            t.get("angle", 0),
            t.get("sector", 0),
            t.get("flags", 0),
        )

    if len(buf) > BUDGET_BYTES:
        raise SystemExit(f"BUDGET FAIL: map is {len(buf)} bytes > {BUDGET_BYTES}")
    if len(sectors) > BUDGET_SECTORS:
        raise SystemExit(f"BUDGET FAIL: {len(sectors)} sectors > {BUDGET_SECTORS}")
    if len(walls) > BUDGET_WALLS:
        raise SystemExit(f"BUDGET FAIL: {len(walls)} walls > {BUDGET_WALLS}")
    if len(things) > BUDGET_THINGS:
        raise SystemExit(f"BUDGET FAIL: {len(things)} things > {BUDGET_THINGS}")

    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(buf)
    print(
        f"wrote {path} ({len(buf)} bytes, {len(sectors)} secs, {len(walls)} walls, "
        f"{len(things)} things, exit_sec={exit_info.get('sector', -1)})"
    )
    return bytes(buf)


def emit_c_embed(bin_path: Path, c_path: Path, symbol: str = "g_mapbin_blob") -> None:
    data = bin_path.read_bytes()
    lines = [
        "/* Auto-generated by tools/cook_map.py — do not edit. */",
        '#include "engine/types.h"',
        "",
        f"const u8 {symbol}[] = {{",
    ]
    for i in range(0, len(data), 12):
        chunk = data[i : i + 12]
        lines.append("\t" + ", ".join(f"0x{b:02x}" for b in chunk) + ",")
    lines += [ "};", "", f"const u32 {symbol}_size = {len(data)};", "" ]
    c_path.parent.mkdir(parents=True, exist_ok=True)
    c_path.write_text("\n".join(lines))
    print(f"wrote {c_path}")


def from_json(path: Path):
    doc = json.loads(path.read_text())
    things = doc.get("things", [])
    exit_info = doc.get("exit", {"x": 0, "z": 500, "sector": 1})
    return doc["sectors"], doc["walls"], things, doc["spawn"], exit_info


def read_wad_lumps(data: bytes):
    """Return (by_name, order, by_index).

    by_name keeps the *last* lump of each name (global lumps like PLAYPAL).
    Map geometry must use by_index / order — VERTEXES etc. repeat per map.
    """
    if data[0:4] not in (b"IWAD", b"PWAD"):
        raise ValueError("not a WAD")
    num, dir_ofs = struct.unpack_from("<II", data, 4)
    by_name = {}
    order = []
    by_index = []
    for i in range(num):
        off, size, name = struct.unpack_from("<II8s", data, dir_ofs + i * 16)
        name = name.split(b"\0", 1)[0].decode("ascii", "replace").upper()
        blob = data[off : off + size]
        by_name[name] = blob
        order.append(name)
        by_index.append(blob)
    return by_name, order, by_index


def find_map_marker(order, mapname: str):
    mapname = mapname.upper()
    try:
        return order.index(mapname)
    except ValueError as e:
        raise SystemExit(f"map {mapname} not found") from e


def parse_map(order, by_index, marker_idx: int):
    """Parse one map's lumps from directory order (not the name→last dict)."""
    names = []
    indices = {}
    i = marker_idx + 1
    while i < len(order):
        n = order[i]
        if (len(n) == 4 and n[0] == "E" and n[2] == "M") or (
            n.startswith("MAP") and len(n) > 3 and n[3:].isdigit()
        ):
            break
        names.append(n)
        indices[n] = i
        i += 1

    for n in ("VERTEXES", "LINEDEFS", "SIDEDEFS", "SECTORS"):
        if n not in indices:
            raise SystemExit(f"missing lump {n} after map marker")

    verts = []
    raw = by_index[indices["VERTEXES"]]
    for i in range(0, len(raw), 4):
        x, y = struct.unpack_from("<hh", raw, i)
        verts.append((x, y))

    sides = []
    raw = by_index[indices["SIDEDEFS"]]
    for i in range(0, len(raw), 30):
        upper = raw[i + 4 : i + 12].split(b"\0", 1)[0].decode("ascii", "replace").upper()
        lower = raw[i + 12 : i + 20].split(b"\0", 1)[0].decode("ascii", "replace").upper()
        mid = raw[i + 20 : i + 28].split(b"\0", 1)[0].decode("ascii", "replace").upper()
        sector = struct.unpack_from("<h", raw, i + 28)[0]
        sides.append({"sector": sector, "upper": upper, "lower": lower, "mid": mid})

    sectors = []
    raw = by_index[indices["SECTORS"]]
    for i in range(0, len(raw), 26):
        floor_h, ceil_h = struct.unpack_from("<hh", raw, i)
        floor_flat = raw[i + 4 : i + 12].split(b"\0", 1)[0].decode("ascii", "replace").upper()
        ceil_flat = raw[i + 12 : i + 20].split(b"\0", 1)[0].decode("ascii", "replace").upper()
        light = struct.unpack_from("<h", raw, i + 16)[0]
        special = struct.unpack_from("<h", raw, i + 18)[0]
        tag = struct.unpack_from("<h", raw, i + 20)[0]
        sectors.append(
            {
                "floor": floor_h,
                "ceil": ceil_h,
                "floor_flat": floor_flat,
                "ceil_flat": ceil_flat,
                "light": light,
                "special": special,
                "tag": tag,
            }
        )

    lines = []
    raw = by_index[indices["LINEDEFS"]]
    for i in range(0, len(raw), 14):
        v0, v1, flags, special, tag, rside, lside = struct.unpack_from("<hhhhhhh", raw, i)
        lines.append((v0, v1, flags, special, tag, rside, lside))

    things = []
    if "THINGS" in indices:
        raw = by_index[indices["THINGS"]]
        for i in range(0, len(raw), 10):
            x, y, angle, typ, flags = struct.unpack_from("<hhHHH", raw, i)
            things.append((x, y, angle, typ, flags))

    return verts, sides, sectors, lines, things


def atlas_tile_for_name(name: str) -> int:
    if not name or name == "-" or name.startswith("-"):
        return 0
    if name in ATLAS_TEX:
        return ATLAS_TEX[name]
    for prefix, tile in ATLAS_TEX.items():
        if name.startswith(prefix):
            return tile
    # Stable hash across unknown FreeDoom names → 0..3
    return sum(ord(c) for c in name) & 3


def pick_wall_tex(side: dict | None, two_sided: bool) -> int:
    if not side:
        return 0
    mid = side.get("mid") or ""
    if mid and mid != "-":
        return atlas_tile_for_name(mid)
    if two_sided:
        for key in ("upper", "lower"):
            n = side.get(key) or ""
            if n and n != "-":
                return atlas_tile_for_name(n)
    return 0


def validate_lod_flood(out_secs, out_walls, soft_walls=SOFT_VIS_WALLS, soft_secs=SOFT_VIS_SECTORS):
    """Return None on ok, or an error string if flood soft caps need more LOD.

    Far sectors (lod!=0) contribute 0 wall prims at runtime; they still consume a
    vis-sector slot, so we count them toward the sector soft cap.
    """
    n = len(out_secs)
    adj = [[] for _ in range(n)]
    for si, s in enumerate(out_secs):
        for wi in range(s["wall_begin"], s["wall_begin"] + s["wall_count"]):
            dest = out_walls[wi].get("portal_to", -1)
            if dest >= 0:
                adj[si].append(dest)

    worst_walls = 0
    worst_secs = 0
    worst_from = 0
    for start in range(n):
        if out_secs[start].get("lod", 0) != 0:
            continue
        seen = []
        seen_set = {start}
        q = deque([start])
        seen.append(start)
        while q and len(seen) < soft_secs + 4:
            cur = q.popleft()
            for dest in adj[cur]:
                if dest not in seen_set:
                    seen_set.add(dest)
                    seen.append(dest)
                    q.append(dest)
        vis = seen[:soft_secs]
        wall_cost = 0
        for si in vis:
            if out_secs[si].get("lod", 0) == 0:
                wall_cost += out_secs[si]["wall_count"]
        if wall_cost > worst_walls:
            worst_walls = wall_cost
            worst_secs = len(vis)
            worst_from = start
        if wall_cost > soft_walls:
            return (
                f"flood from sector {start} can submit {wall_cost} near walls "
                f"(soft cap {soft_walls}) across {len(vis)} vis sectors"
            )

    lod_n = sum(1 for s in out_secs if s.get("lod", 0) != 0)
    # Only *require* far markers when a full near flood would blow the soft wall cap.
    near_all = sum(s["wall_count"] for s in out_secs)
    if lod_n == 0 and near_all > soft_walls:
        return (
            f"cooked {n} sectors, 0 far LOD, but all-near wall total {near_all} "
            f"> soft cap {soft_walls}"
        )
    if lod_n == 0 and n >= 8:
        print(
            f"lod warn: {n} sectors with no far LOD (near walls={near_all} ≤ soft {soft_walls}) "
            f"— shallow flood; OK"
        )
    print(
        f"lod check ok: {lod_n}/{n} far sectors; worst near-wall flood="
        f"{worst_walls} from sec {worst_from} (vis≈{worst_secs})"
    )
    return None


def cook_wad_subset(wad_path: Path, mapname: str, scale: int, max_sectors: int):
    data = wad_path.read_bytes()
    _by_name, order, by_index = read_wad_lumps(data)
    idx = find_map_marker(order, mapname)
    verts, sides, doom_secs, lines, doom_things = parse_map(order, by_index, idx)

    spawn_x = spawn_z = 0
    spawn_angle = 0
    for x, y, angle, typ, _flags in doom_things:
        if typ == 1:
            spawn_x, spawn_z, spawn_angle = x, y, angle
            break

    sec_lines = {i: [] for i in range(len(doom_secs))}
    exit_candidates = []
    lift_tags: set[int] = set()
    for v0, v1, flags, special, tag, rside, lside in lines:
        if special in LIFT_SPECIALS and tag:
            lift_tags.add(tag)
    for v0, v1, flags, special, tag, rside, lside in lines:
        if rside < 0 or rside >= len(sides):
            continue
        rs = sides[rside]["sector"]
        ls = sides[lside]["sector"] if 0 <= lside < len(sides) else -1
        x0, z0 = verts[v0]
        x1, z1 = verts[v1]
        two_sided = ls >= 0 and ls != rs
        door_flag = WALL_FLAG_DOOR if (flags & 0x20) or special in (1, 26, 27, 28, 31, 32, 33, 34) else 0
        lift_flag = WALL_FLAG_LIFT if special in LIFT_SPECIALS else 0
        tex_r = pick_wall_tex(sides[rside], two_sided)
        tex_l = pick_wall_tex(sides[lside] if 0 <= lside < len(sides) else None, two_sided)
        flag_r = door_flag | lift_flag | ((tex_r & 3) << WALL_TEX_SHIFT)
        flag_l = door_flag | lift_flag | ((tex_l & 3) << WALL_TEX_SHIFT)
        sec_lines[rs].append((x0, z0, x1, z1, ls if ls != rs else -1, flag_r, special))
        if ls >= 0 and ls != rs:
            sec_lines[ls].append((x1, z1, x0, z0, rs, flag_l, special))
        if special in EXIT_LINE_SPECIALS:
            exit_candidates.append(((x0 + x1) // 2, (z0 + z1) // 2, rs))

    def aabb_for(si):
        xs, zs = [], []
        for x0, z0, x1, z1, _p, _f, _s in sec_lines[si]:
            xs += [x0, x1]
            zs += [z0, z1]
        if not xs:
            return 0, 0, 0, 0
        return min(xs), max(xs), min(zs), max(zs)

    start_sec = 0
    for si in range(len(doom_secs)):
        minx, maxx, minz, maxz = aabb_for(si)
        if minx <= spawn_x <= maxx and minz <= spawn_z <= maxz:
            start_sec = si
            break

    # BFS with hard cap (stop enqueueing when full)
    seen = []
    seen_set = set()
    q = deque([start_sec])
    seen_set.add(start_sec)
    seen.append(start_sec)
    while q and len(seen) < max_sectors:
        cur = q.popleft()
        for _x0, _z0, _x1, _z1, dest, _fl, _sp in sec_lines[cur]:
            if dest >= 0 and dest not in seen_set and len(seen) < max_sectors:
                seen_set.add(dest)
                seen.append(dest)
                q.append(dest)

    remap = {old: new for new, old in enumerate(seen)}

    palette = [
        (255, 72, 48),
        (48, 160, 255),
        (255, 200, 80),
        (120, 255, 140),
        (200, 120, 255),
        (255, 255, 220),
    ]

    def S(v):
        return int(v / scale)

    out_secs = []
    out_walls = []
    hop = {seen[0]: 0}
    q2 = deque([seen[0]])
    while q2:
        c = q2.popleft()
        for _a, _b, _c, _d, dest, _fl, _sp in sec_lines[c]:
            if dest in remap and dest not in hop:
                hop[dest] = hop[c] + 1
                q2.append(dest)

    # Adaptive LOD: prefer hop>=LOD_HOP; tighten only if soft wall flood fails.
    # Also mark the farthest hop ring so shallow maps still get ≥1 far sector when deep enough.
    max_hop = max(hop.get(s, 0) for s in seen) if seen else 0
    lod_err = "LOD not applied"
    for lod_hop in range(LOD_HOP, 0, -1):
        out_secs = []
        out_walls = []
        for old in seen:
            ds = doom_secs[old]
            minx, maxx, minz, maxz = aabb_for(old)
            wall_begin = len(out_walls)
            for x0, z0, x1, z1, dest, wflags, _sp in sec_lines[old]:
                portal = remap[dest] if dest in remap else -1
                if dest >= 0 and dest not in remap:
                    portal = -1
                out_walls.append(
                    {
                        "x0": S(x0),
                        "z0": S(z0),
                        "x1": S(x1),
                        "z1": S(z1),
                        "portal_to": portal,
                        "ar": 180,
                        "ag": 180,
                        "ab": 180,
                        "flags": wflags,
                    }
                )
            bri = max(32, min(255, int(ds["light"])))
            rgb = palette[remap[old] % len(palette)]
            light = shade(rgb, bri)
            # Relative floors (Y-down): higher Doom floor → more negative floor_y.
            base_floor = doom_secs[start_sec]["floor"]
            floor_y = -S(ds["floor"] - base_floor)
            # Keep gap ≥ eye height (80) + headroom so the camera stays in-room.
            gap = S(ds["ceil"] - ds["floor"]) or 120
            gap = max(120, min(220, gap))
            ceil_y = floor_y - gap
            h = hop.get(old, 0)
            lod = 1 if h >= lod_hop or (max_hop >= 2 and h == max_hop and h >= 2) else 0
            elev = 1 if (ds.get("tag") in lift_tags and ds.get("tag")) else 0
            out_secs.append(
                {
                    "floor_y": floor_y,
                    "ceil_y": ceil_y,
                    "color_id": (remap[old] % 250) + 1,
                    "brightness": bri,
                    "light": light,
                    "lod": lod,
                    "flat_floor": flat_tile_for_name(ds.get("floor_flat", "")),
                    "flat_ceil": flat_tile_for_name(ds.get("ceil_flat", "")),
                    "elev": elev,
                    "min_x": S(minx),
                    "max_x": S(maxx),
                    "min_z": S(minz),
                    "max_z": S(maxz) - (1 if remap[old] == remap[start_sec] else 0),
                    "wall_begin": wall_begin,
                    "wall_count": len(out_walls) - wall_begin,
                }
            )
        lod_err = validate_lod_flood(out_secs, out_walls)
        if lod_err is None:
            if lod_hop != LOD_HOP:
                print(f"lod: using hop>={lod_hop} (max_hop={max_hop})")
            break
        print(f"lod: tightening hop→{lod_hop - 1} after: {lod_err}")
    else:
        raise SystemExit(f"LOD BUDGET FAIL: {lod_err}")

    # Lift walls → mark portal / lower-neighbor sectors as elevator platforms.
    for w in out_walls:
        if not (w.get("flags", 0) & WALL_FLAG_LIFT):
            continue
        dest = w.get("portal_to", -1)
        if dest >= 0:
            out_secs[dest]["elev"] = 1
    # Height-delta platforms (raised/lowered vs any portal neighbor).
    for si, s in enumerate(out_secs):
        for wi in range(s["wall_begin"], s["wall_begin"] + s["wall_count"]):
            dest = out_walls[wi].get("portal_to", -1)
            if dest < 0:
                continue
            if out_secs[dest]["floor_y"] != s["floor_y"]:
                # The lower of the pair is the rideable lift pad in Doom-ish maps.
                if s["floor_y"] > out_secs[dest]["floor_y"]:
                    s["elev"] = 1
                else:
                    out_secs[dest]["elev"] = 1
    elev_n = sum(1 for s in out_secs if s.get("elev"))
    lift_w = sum(1 for w in out_walls if w.get("flags", 0) & WALL_FLAG_LIFT)
    print(f"movers cook: {elev_n} elev sectors, {lift_w} lift linedefs, {len(lift_tags)} doom tags")

    def find_sector_scaled(sx, sz):
        for si, s in enumerate(out_secs):
            if s["min_x"] <= sx <= s["max_x"] and s["min_z"] <= sz <= s["max_z"]:
                return si
        return remap[start_sec]

    out_things = []
    for x, y, angle, typ, flags in doom_things:
        if typ == 1:
            continue
        sx, sz = S(x), S(y)
        # Only keep things inside cooked AABB flood
        inside = False
        for s in out_secs:
            if s["min_x"] - 8 <= sx <= s["max_x"] + 8 and s["min_z"] - 8 <= sz <= s["max_z"] + 8:
                inside = True
                break
        if not inside:
            continue
        if typ in ENEMY_TYPES or typ in PICKUP_TYPES:
            out_type = typ
            if typ == 9:
                out_type = THING_ZOMBIE
            out_things.append(
                {
                    "type": out_type,
                    "x": sx,
                    "z": sz,
                    "angle": int(((90 - angle) * 4096) / 360) & 4095,
                    "sector": find_sector_scaled(sx, sz),
                    "flags": flags,
                }
            )
        if len(out_things) >= BUDGET_THINGS - 1:
            break

    # Exit from linedef specials inside subset
    exit_info = {"x": 0, "z": 0, "sector": -1}
    for ex, ez, rs in exit_candidates:
        if rs in remap:
            exit_info = {"x": S(ex), "z": S(ez), "sector": remap[rs]}
            out_things.append(
                {
                    "type": THING_EXIT,
                    "x": exit_info["x"],
                    "z": exit_info["z"],
                    "angle": 0,
                    "sector": exit_info["sector"],
                    "flags": 0,
                }
            )
            break
    if exit_info["sector"] < 0 and out_secs:
        # Fallback: farthest sector centroid as exit goal
        far = max(seen, key=lambda s: hop.get(s, 0))
        s = out_secs[remap[far]]
        exit_info = {
            "x": (s["min_x"] + s["max_x"]) // 2,
            "z": (s["min_z"] + s["max_z"]) // 2,
            "sector": remap[far],
        }
        out_things.append(
            {
                "type": THING_EXIT,
                "x": exit_info["x"],
                "z": exit_info["z"],
                "angle": 0,
                "sector": exit_info["sector"],
                "flags": 0,
            }
        )

    yaw = int(((90 - spawn_angle) * 4096) / 360) & 4095
    spawn = {"x": S(spawn_x), "z": S(spawn_z), "yaw": yaw, "sector": remap[start_sec]}

    # Cap enemies for RAM
    enemies = [t for t in out_things if t["type"] in ENEMY_TYPES or t["type"] in (THING_ZOMBIE, THING_IMP)]
    others = [t for t in out_things if t not in enemies]
    enemies = enemies[:16]
    out_things = others + enemies
    out_things = out_things[:BUDGET_THINGS]

    return out_secs, out_walls, out_things, spawn, exit_info


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--json", type=Path)
    ap.add_argument("--wad", type=Path)
    ap.add_argument("--map", default="E1M1")
    ap.add_argument("--scale", type=int, default=8)
    ap.add_argument("--max-sectors", type=int, default=16)
    ap.add_argument("-o", "--output", type=Path, required=True)
    ap.add_argument("--embed", type=Path)
    args = ap.parse_args()

    if args.max_sectors > BUDGET_SECTORS:
        raise SystemExit(f"--max-sectors cannot exceed budget {BUDGET_SECTORS}")

    if args.json:
        sectors, walls, things, spawn, exit_info = from_json(args.json)
    elif args.wad:
        sectors, walls, things, spawn, exit_info = cook_wad_subset(
            args.wad, args.map, args.scale, args.max_sectors
        )
    else:
        ap.error("need --json or --wad")

    write_mapbin(args.output, sectors, walls, things, spawn, exit_info)
    if args.embed:
        emit_c_embed(args.output, args.embed)


if __name__ == "__main__":
    main()
