# WAD → `.map.bin` + wall TIM cooker

## Maps (DPM1 v3)

```bash
python3 tools/cook_map.py --wad path/to/freedoom1.wad --map E1M1 \
  --scale 8 --max-sectors 16 \
  -o assets/maps/freedoom_e1m1.map.bin --embed src/resources/map_embedded.c
```

**Budgets (fail the cook if exceeded):** 24 sectors, 384 walls, 32 things, 12288 bytes.

**LOD soft caps:** cooker marks far sectors (`lod=1` at hop≥3, tightened if needed; farthest hop ring when depth≥2) and **fails** if a portal flood can submit more than ~160 near walls without LOD. Shallow floods under the soft wall cap may warn with zero far sectors.

**Bugfix:** map geometry lumps (`VERTEXES`, etc.) are resolved by directory order per map marker — not a name→last dict (that made every map cook the same geometry).

**v2 adds:** things (enemies/pickups/exit), exit marker, far LOD flags, door + atlas tex bits in wall flags.

**v3 adds:** relative floor heights, flat_floor/flat_ceil tile ids, elev sector flag, lift trigger bit on walls (`WALL_FLAG_LIFT`). Runtime still loads v2 fail-soft.

## Wall TIM atlas

```bash
python3 tools/cook_wad_textures.py --wad path/to/freedoom1.wad \
  --textures BRICK7 BROWN1 STARTAN2 METAL1 \
  -o assets/tex/wall_atlas.tim
```

Produces a 256×64 4bpp TIM (four 64×64 tiles, shared CLUT) + `wall_atlas.txt` tile map.
Cooked TIM outputs are committed under `assets/tex/`; the FreeDoom IWAD is **not** vendored.

## Flat TIM atlas

```bash
python3 tools/cook_wad_textures.py --wad path/to/freedoom1.wad --flats \
  -o assets/tex/flats.tim
# or host-gen (no IWAD):
python3 tools/gen_flat_tim.py assets/tex/flats.tim
```

VRAM strip at (320,192); four 64×64 tiles for floor/ceil `POLY_GT4` (G4 fallback if `FLAT_NONE`).

## One-shot

```bash
./scripts/cook-freedoom-maps.sh /path/to/freedoom1.wad
```

Cooks wall + flat atlases + E1M1–E1M5 subsets into `assets/maps/` and `assets/disc/`.
