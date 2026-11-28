# Disc payload (plan M5 + FreeDoom E1M1–E1M5)

Files here are packaged into the CD image by `iso.xml`:

| ISO path | Source | Role |
|----------|--------|------|
| `DATA/MAP.BIN` | `freedoom_e1m1.map.bin` | Slot 0 (also embedded) |
| `DATA/MAP2.BIN` | `freedoom_e1m2.map.bin` | Slot 1 |
| `DATA/MAP3.BIN` | `freedoom_e1m3.map.bin` | Slot 2 |
| `DATA/MAP4.BIN` | `freedoom_e1m4.map.bin` | Slot 3 |
| `DATA/MAP5.BIN` | `freedoom_e1m5.map.bin` | Slot 4 |
| `DATA/PREFETC.TOC` | `prefetch.toc.txt` | Prefetch adjacency list |
| `DATA/SFX.BIN` | placeholder bank header | Reserved streamed ADPCM |

Wall textures: FreeDoom 4bpp atlas at `assets/tex/wall_atlas.tim` (embedded in EXE).

Recook: `./scripts/cook-freedoom-maps.sh /path/to/freedoom1.wad`

Real hardware smoke is **out of scope** in this VM. Use DuckStation + BIOS as the proxy; see `docs/disc-layout.md`.
