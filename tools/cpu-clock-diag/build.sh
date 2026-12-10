#!/bin/sh
# Needs: sdcc (sdasz80, sdldz80), python3. Never programs any chip.
set -eu
cd "$(dirname "$0")"
python3 firmware/gen.py build
cd build
sdasz80 -plosgff -o diag.rel diag.s
sdldz80 -n -i diag.ihx diag.rel
cd ..
python3 firmware/mkimage.py build/diag.ihx build
cp build/plan.json plan.json
