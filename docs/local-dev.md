# Local PC handoff (DuckStation)

Cloud agents build the `.cue` here; **you** run DuckStation + BIOS on your machine.

## 1. Get the repo

```bash
git clone https://github.com/strejf79/doomps1.git
cd doomps1
git checkout engine
git pull
```

Canonical trunk is **`engine`**. Do not merge legacy `master` (old PSXDOOM-RE tree) into it.

## 2. Toolchain

### Git Bash / MinGW64 (Windows) — what you are on if the prompt is `MINGW64`

Needs: `curl`, `unzip`, **cmake ≥ 3.21**, **ninja**, `python3` (optional cook).

```bash
# one-time host tools (PowerShell as Admin is fine):
#   winget install Kitware.CMake Ninja-build.Ninja

./scripts/setup-psn00bsdk.sh      # downloads Windows SDK + toolchain
source third_party/psn00bsdk/env.sh
echo "$PSN00BSDK_LIBS"            # must end with .../lib/libpsn00b
make doctor                       # should say Ready
make
```

If `make` says `PSN00BSDK_LIBS` is unset, you skipped `source …/env.sh` or setup never finished. Re-run both lines above.

**Do not** reuse a Linux `env.sh` / Linux SDK tree on MinGW — paths and `.exe` names differ. Delete `third_party/psn00bsdk` and re-run setup if unsure.

### Linux or WSL2

```bash
./scripts/setup-psn00bsdk.sh
source third_party/psn00bsdk/env.sh
make
./scripts/verify-disc-layout.sh
```

### PowerShell (native Windows)

After `./scripts/setup-psn00bsdk.sh` from Git Bash:

```powershell
. .\third_party\psn00bsdk\env.ps1
cmake --preset default .
cmake --build build
```

## 3. DuckStation

1. Settings → BIOS → your PS1 BIOS (not in this repo).
2. Console region **PAL** (framebuffer **320×256**).
3. File → Boot CD Image → `build/doomps1.cue`.
4. Optional: enable TTY for boot `printf` lines.

### Controls

| Input | Action |
|-------|--------|
| D-pad | Move / tank turn |
| L1 / L2 / R2 | Strafe |
| Cross / Square | Fire |
| Circle | Next weapon |
| Triangle | Use door / elevator |
| Select | Next map (E1M1→E1M2→E1M3) |

## 4. After you play

Paste what broke + any TTY lines. Fixes land as PRs into `engine`.

## 5. Optional host cook

```bash
./scripts/cook-freedoom-maps.sh /path/to/freedoom1.wad
make
```
