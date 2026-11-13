#!/bin/sh
# Every MAME test of SAVE / LOAD, with the Super Memoria model, and the images they leave checked by
# tools/smfs/smfs.py. GENIO_MAME and GENIO_ROMPATH as in tests/run_mame.sh. Results in tests/out/<test>/drive.log.
# Copyright (c) 2026 Santiago Crespo. SPDX-License-Identifier: GPL-3.0-or-later
HERE=$(cd "$(dirname "$0")/.." && pwd)
cd "$HERE"
SMFS="python3 ../../tools/smfs/smfs.py"
O=tests/out
python3 tests/mkimages.py
fail=0
run() {   # name image [cartridge]
  n=$1
  SM_CART=${3:-} SM_INIT=${2:-blank} tests/run_mame.sh "tests/$n.txt" "$O/$n" 200
  r=$(tail -1 "$O/$n/drive.log")
  echo "$n: $r"
  case "$r" in *"fail=0"*) ;; *) fail=1; grep -A5 FAIL "$O/$n/drive.log" | head -20 ;; esac
}
run t01_save_load
$SMFS $O/t01_save_load/saved1.bin | grep -q "PRUEBA.TXT .* 10 bytes  ok" && echo "t01: PRUEBA.TXT ok" || fail=1
run t02_picker $HERE/$O/files.bin
$SMFS $O/t02_picker/replaced.bin > $O/t02_picker/smfs.txt || fail=1
grep -q "ALFA.TXT .* 285 bytes  ok" $O/t02_picker/smfs.txt && grep -q "^21 of 123" $O/t02_picker/smfs.txt \
  && echo "t02: ALFA.TXT replaced, old blocks freed" || { fail=1; cat $O/t02_picker/smfs.txt; }
run t03_errors $HERE/$O/badcrc.bin
run t04_badmeta $HERE/$O/badmeta.bin
cmp -s $O/t04_badmeta/sram_before.bin $O/t04_badmeta/sram_after.bin && echo "t04: nothing written" || fail=1
python3 -c "import sys; d = open(sys.argv[1], 'rb').read()[:16384]; open(sys.argv[2], 'wb').write(d * 4)" \
  genio_text_editor_gl4000_AT28C256_32K.bin $O/nopage2_64K.bin
run t05_nopage2 blank $HERE/$O/nopage2_64K.bin
[ $fail = 0 ] && echo "ALL PASS" || echo "SOME FAILED"
exit $fail
