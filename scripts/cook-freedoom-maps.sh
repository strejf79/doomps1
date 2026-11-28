#!/usr/bin/env bash
# Cook FreeDoom Phase-1 subsets + wall TIM atlas into assets/.
# IWAD is host-local (not vendored). Example:
#   ./scripts/cook-freedoom-maps.sh third_party/iwads/freedoom1.wad
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
WAD="${1:-$ROOT/third_party/iwads/freedoom1.wad}"
if [[ ! -f "$WAD" ]]; then
  echo "missing IWAD: $WAD" >&2
  echo "Download FreeDoom (BSD/ISC free/libre), e.g.:" >&2
  echo "  curl -L -o /tmp/fd.zip https://github.com/freedoom/freedoom/releases/download/v0.13.0/freedoom-0.13.0.zip" >&2
  echo "  unzip -j /tmp/fd.zip 'freedoom-0.13.0/freedoom1.wad' -d third_party/iwads" >&2
  exit 1
fi
mkdir -p "$ROOT/assets/maps" "$ROOT/assets/disc" "$ROOT/assets/tex"

# Wall atlas (4×64² FreeDoom textures → 4bpp TIM). Commit outputs under assets/tex/.
python3 "$ROOT/tools/cook_wad_textures.py" --wad "$WAD" \
  --textures BRICK7 BROWN1 STARTAN2 METAL1 \
  -o "$ROOT/assets/tex/wall_atlas.tim"

# Floor/ceil flat atlas (VRAM below weapons). Falls back to host-gen if cook fails.
if python3 "$ROOT/tools/cook_wad_textures.py" --wad "$WAD" --flats \
  -o "$ROOT/assets/tex/flats.tim"; then
  :
else
  python3 "$ROOT/tools/gen_flat_tim.py" "$ROOT/assets/tex/flats.tim"
fi

# Keep procedural brick as a fallback / unit tile for tooling.
python3 "$ROOT/tools/gen_wall_tim.py" "$ROOT/assets/tex/wall64.tim"

# Map subsets under sector/wall/thing budgets (cooker fails if LOD soft caps break).
python3 "$ROOT/tools/cook_map.py" --wad "$WAD" --map E1M1 --scale 8 --max-sectors 10 \
  -o "$ROOT/assets/maps/freedoom_e1m1.map.bin" --embed "$ROOT/src/resources/map_embedded.c"
python3 "$ROOT/tools/cook_map.py" --wad "$WAD" --map E1M2 --scale 10 --max-sectors 12 \
  -o "$ROOT/assets/maps/freedoom_e1m2.map.bin"
python3 "$ROOT/tools/cook_map.py" --wad "$WAD" --map E1M3 --scale 8 --max-sectors 12 \
  -o "$ROOT/assets/maps/freedoom_e1m3.map.bin"
python3 "$ROOT/tools/cook_map.py" --wad "$WAD" --map E1M4 --scale 10 --max-sectors 12 \
  -o "$ROOT/assets/maps/freedoom_e1m4.map.bin"
python3 "$ROOT/tools/cook_map.py" --wad "$WAD" --map E1M5 --scale 10 --max-sectors 10 \
  -o "$ROOT/assets/maps/freedoom_e1m5.map.bin"

cp "$ROOT/assets/maps/freedoom_e1m1.map.bin" "$ROOT/assets/disc/map.bin"
cp "$ROOT/assets/maps/freedoom_e1m2.map.bin" "$ROOT/assets/disc/map2.bin"
cp "$ROOT/assets/maps/freedoom_e1m3.map.bin" "$ROOT/assets/disc/map3.bin"
cp "$ROOT/assets/maps/freedoom_e1m4.map.bin" "$ROOT/assets/disc/map4.bin"
cp "$ROOT/assets/maps/freedoom_e1m5.map.bin" "$ROOT/assets/disc/map5.bin"
echo "disc maps ready: MAP.BIN MAP2.BIN MAP3.BIN MAP4.BIN MAP5.BIN + wall_atlas.tim"
