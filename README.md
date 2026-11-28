# doomps1

From-scratch **PlayStation 1** Doom-*style* engine by Johannes Brorsson.

**Not a port of Doom. Not PSXDOOM-RE. Not psyq.** Clean-room C99 engine targeting real hardware and DuckStation.

| | |
|---|---|
| Toolchain | **PSn00bSDK + Nugget** (`mipsel-none-elf`) |
| Video | **PAL 320×256**, dither off |
| License | **Proprietary / All Rights Reserved** — see `LICENSE` |
| Canonical branch | **`engine`** (GitHub default when set; `master` is legacy archive only) |

## Current tip

Plan milestones **M0–M6** are on `engine`. Demo polish: **title splash** (Press Start / Cross), **HUD status face** (health + pain), elevators/lifts, textured flats, capped dyn lights, TIM sprites + rocket, FreeDoom wall atlas, E1M1–E1M5.

## Local PC (you + DuckStation)

Playtest is **on your machine** (BIOS stays local). **Git Bash / MinGW:**

```bash
git clone https://github.com/strejf79/doomps1.git && cd doomps1
git checkout engine && git pull
./scripts/setup-psn00bsdk.sh          # picks Windows or Linux zips
source third_party/psn00bsdk/env.sh
make doctor && make
./scripts/verify-disc-layout.sh
# DuckStation PAL → build/doomps1.cue
```

Need `cmake` + `ninja` on PATH (`winget install Kitware.CMake Ninja-build.Ninja`).  
Full handoff: **[docs/local-dev.md](docs/local-dev.md)**.

**Tip:** Circle / use near a lift linedef (or stand on a tagged platform) to ride elevators; muzzle/rocket blasts add a short warm vertex tint — static sector bake stays primary. Floor/ceil TIMs live in `assets/tex/flats.tim` (re-cook with the IWAD script below).

Optional re-cook (host IWAD, not vendored — FreeDoom is free/libre):

```bash
# IWAD not in git; cooked TIM + .map.bin under assets/ are committed
./scripts/cook-freedoom-maps.sh /path/to/freedoom1.wad
make
```


## Layout

```
include/engine/   public headers
src/platform/     boot / VSync / disc
src/render/       GPU OT + GTE world submit
src/world/        sectors, portals, doors, elevators
src/player/       tank + strafe movement
src/entities/     monsters
src/weapons/      hitscan + rocket projectile
src/items/        pickups
src/audio/        SPU ADPCM + music stub
src/fx/           muzzle / blast particles + dyn lights
tools/            WAD cooker + TIM generators (host)
assets/disc/      CD DATA payloads
assets/maps/      cooked FreeDoom subsets (DPM1 v3)
assets/tex/       cooked 4bpp TIM atlases (walls/flats/sprites/weapons/hud face)
```

