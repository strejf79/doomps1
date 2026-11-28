# Convenience wrapper around CMake + PSn00bSDK.
# Copyright (c) 2026 Johannes Brorsson. All Rights Reserved.
#
# Prerequisites: PSN00BSDK_LIBS set (or SDK under third_party/psn00bsdk),
# mipsel-none-elf-gcc + cmake + ninja on PATH.
# See docs/local-dev.md and scripts/setup-psn00bsdk.sh.

.PHONY: all configure build clean iso help doctor

BUILD_DIR := build
ROOT := $(abspath .)

# Auto-discover SDK if the shell forgot to export it (common on fresh MinGW).
ifeq ($(strip $(PSN00BSDK_LIBS)),)
  PSN00BSDK_LIBS := $(shell find "$(ROOT)/third_party/psn00bsdk" \
	-path '*/lib/libpsn00b/cmake/sdk.cmake' 2>/dev/null \
	| head -n 1 \
	| sed 's|/cmake/sdk.cmake||')
  ifneq ($(strip $(PSN00BSDK_LIBS)),)
    export PSN00BSDK_LIBS
  endif
endif

all: build

help:
	@echo "Targets:"
	@echo "  make doctor     - check SDK / cmake / ninja / gcc"
	@echo "  make configure  - cmake --preset default"
	@echo "  make / make build - build .exe + .cue/.bin"
	@echo "  make iso        - same as build (CD image target)"
	@echo "  make clean      - remove build/"
	@echo ""
	@echo "PSN00BSDK_LIBS=$(PSN00BSDK_LIBS)"

doctor:
	@bash scripts/doctor-sdk.sh

configure:
	@if [ -z "$(PSN00BSDK_LIBS)" ]; then \
		echo "ERROR: PSN00BSDK_LIBS is not set and no SDK was found under third_party/psn00bsdk."; \
		echo ""; \
		echo "On Git Bash / MinGW (Windows):"; \
		echo "  ./scripts/setup-psn00bsdk.sh"; \
		echo "  source third_party/psn00bsdk/env.sh"; \
		echo "  echo \$$PSN00BSDK_LIBS"; \
		echo "  make"; \
		echo ""; \
		echo "See docs/local-dev.md"; \
		exit 1; \
	fi
	@if [ ! -f "$(PSN00BSDK_LIBS)/cmake/sdk.cmake" ]; then \
		echo "ERROR: missing $(PSN00BSDK_LIBS)/cmake/sdk.cmake"; \
		echo "Re-run: ./scripts/setup-psn00bsdk.sh && source third_party/psn00bsdk/env.sh"; \
		exit 1; \
	fi
	cmake --preset default .

build: configure
	cmake --build $(BUILD_DIR)

iso: build

clean:
	rm -rf $(BUILD_DIR)
