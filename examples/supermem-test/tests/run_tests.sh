#!/bin/sh
# Runs every tests/t*.txt in headless MAME with its Super Memoria model, checks the serial dump against
# the model's SRAM, and that the tests left the SRAM as it was. Results in out/<test>/drive.log.
# Copyright (C) 2026 Santiago Crespo
# SPDX-License-Identifier: 0BSD
HERE=$(cd "$(dirname "$0")/.." && pwd)
cd "$HERE"
fail=0
run() {   # name env...
  n=$1; shift
  env "$@" tests/run_mame.sh "tests/$n.txt" "out/$n" 200
  r=$(tail -1 "out/$n/drive.log")
  echo "$n: $r"
  case "$r" in *"fail=0"*) ;; *) fail=1; grep -A5 FAIL "out/$n/drive.log" | head -20 ;; esac
}
run t01_full
python3 supermem.py --file out/t01_full/serial.txt --out out/t01_full/pc > out/t01_full/pc.txt || fail=1
cmp out/t01_full/pc/supermem_80_81_32K.bin out/t01_full/sram_before.bin && echo "t01_full: dump = SRAM" || fail=1
cmp out/t01_full/sram_before.bin out/t01_full/sram_after.bin && echo "t01_full: SRAM unchanged" || fail=1
run t02_a14bit1 SM_A14=bit1
cmp out/t02_a14bit1/sram_before.bin out/t02_a14bit1/sram_after.bin && echo "t02_a14bit1: SRAM unchanged" || fail=1
run t03_nowrite SM_FAULT=nowr
run t04_stuck SM_FAULT=stuck
run t05_a13 SM_FAULT=a13
run t06_nocart
[ $fail = 0 ] && echo "ALL PASS" || echo "SOME FAILED"
exit $fail
