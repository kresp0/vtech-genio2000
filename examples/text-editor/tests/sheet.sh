#!/bin/sh
# Runs tests/shots.txt in headless MAME and joins its native LCD snapshots, x4, two per row, into screens_mame.png;
# the first, x3, is screen.png. GENIO_MAME and GENIO_ROMPATH as in tests/run_mame.sh.
# Copyright (c) 2026 Santiago Crespo. SPDX-License-Identifier: GPL-3.0-or-later
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
OUT=$HERE/tests/out/shots
"$HERE/tests/run_mame.sh" "$HERE/tests/shots.txt" "$OUT" 120 -snapview native
grep -q "fail=0" "$OUT/drive.log" || { cat "$OUT/drive.log"; exit 1; }
python3 - "$OUT" "$HERE/screens_mame.png" "$HERE/screen.png" <<'PY'
import glob, sys
from PIL import Image
fs = sorted(glob.glob(sys.argv[1] + "/genio2000/*.png"))
sheet = Image.new("RGB", (2 * 490, (len(fs) + 1) // 2 * 170), "white")
for i, f in enumerate(fs):
    sheet.paste(Image.open(f).convert("RGB").resize((480, 160), Image.NEAREST), ((i % 2) * 490, (i // 2) * 170))
sheet.save(sys.argv[2])
Image.open(fs[0]).convert("RGB").resize((360, 120), Image.NEAREST).save(sys.argv[3])
print("%d snapshots -> %s" % (len(fs), sys.argv[2]))
PY
