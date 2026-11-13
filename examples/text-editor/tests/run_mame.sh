#!/bin/sh
# Headless MAME run: run_mame.sh <script.txt> <outdir> [seconds] [extra mame args...]
# Environment for tests/drive.lua: SM_INIT (blank by default here), SM_A14, SM_FAULT; SM_CART = another image. GENIO_MAME = MAME binary with the
# genio2000 driver, GENIO_ROMPATH = your own ROMs. Never opens a window: no display, dummy SDL drivers, no video, no sound.
# Copyright (c) 2026 Santiago Crespo. SPDX-License-Identifier: GPL-3.0-or-later
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
MAME=${GENIO_MAME:-mame}
ROMPATH=$(realpath -m "${GENIO_ROMPATH:-roms}")
SCRIPT=$(realpath "$1"); OUT=$(realpath -m "$2"); SECS=${3:-120}; shift 3 || shift $#
rm -rf "$OUT"; mkdir -p "$OUT"
unset DISPLAY WAYLAND_DISPLAY
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
export SM_SCRIPT="$SCRIPT" SM_DIR="$OUT" SM_INIT=${SM_INIT:-blank}
"$MAME" genio2000 -rompath "$ROMPATH" -cart "${SM_CART:-$HERE/genio_text_editor_gl4000_mame_64K.bin}" \
  -skip_gameinfo -nothrottle -seconds_to_run "$SECS" -snapshot_directory "$OUT" \
  -cfg_directory "$OUT/cfg" -nvram_directory "$OUT/nvram" \
  -autoboot_script "$HERE/tests/drive.lua" -video none -sound none "$@" > "$OUT/mame.out" 2>&1 || true
rm -rf "$OUT/cfg" "$OUT/nvram"
