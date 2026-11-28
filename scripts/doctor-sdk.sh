#!/usr/bin/env bash
# Print whether the local PSn00bSDK / cmake / ninja / gcc setup can build.
# Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ok=0
bad=0

check() {
	local label="$1"
	shift
	if "$@"; then
		echo "OK   $label"
		ok=$((ok + 1))
	else
		echo "FAIL $label"
		bad=$((bad + 1))
	fi
}

echo "doomps1 SDK doctor"
echo "  shell uname: $(uname -s 2>/dev/null || echo unknown)  OSTYPE=${OSTYPE:-}"
echo "  PSN00BSDK_LIBS=${PSN00BSDK_LIBS:-<unset>}"

if [[ -z "${PSN00BSDK_LIBS:-}" ]]; then
	found="$(find "${ROOT}/third_party/psn00bsdk" -path '*/lib/libpsn00b/cmake/sdk.cmake' 2>/dev/null | head -n 1 || true)"
	if [[ -n "${found}" ]]; then
		export PSN00BSDK_LIBS="$(cd "$(dirname "${found}")/.." && pwd)"
		echo "  (auto) PSN00BSDK_LIBS=${PSN00BSDK_LIBS}"
	fi
fi

check "PSN00BSDK_LIBS/cmake/sdk.cmake" test -f "${PSN00BSDK_LIBS:-/nope}/cmake/sdk.cmake"
check "mipsel-none-elf-gcc on PATH" bash -c 'command -v mipsel-none-elf-gcc >/dev/null || command -v mipsel-none-elf-gcc.exe >/dev/null'
check "cmake on PATH" bash -c 'command -v cmake >/dev/null'
check "ninja on PATH" bash -c 'command -v ninja >/dev/null'

if command -v cmake >/dev/null; then
	echo "  cmake: $(cmake --version | head -n 1)"
fi
if command -v mipsel-none-elf-gcc >/dev/null; then
	echo "  gcc:   $(mipsel-none-elf-gcc --version | head -n 1)"
elif command -v mipsel-none-elf-gcc.exe >/dev/null; then
	echo "  gcc:   $(mipsel-none-elf-gcc.exe --version | head -n 1)"
fi

echo
if [[ "${bad}" -gt 0 ]]; then
	echo "Fix:"
	echo "  ./scripts/setup-psn00bsdk.sh"
	echo "  source third_party/psn00bsdk/env.sh"
	echo "  # Windows also needs: cmake + ninja on PATH (winget install Kitware.CMake Ninja-build.Ninja)"
	echo "  make doctor"
	exit 1
fi
echo "Ready for: make"
