#!/usr/bin/env python3
# Super Memoria images for the MAME tests, written with tools/smfs/smfs.py: tests/out/files.bin (three texts,
# one too big for the editor, and a .BAS) and its copies with one data byte or one table byte changed.
# Copyright (c) 2026 Santiago Crespo. SPDX-License-Identifier: GPL-3.0-or-later
import os
import sys
here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(here, "..", "..", "..", "tools", "smfs"))
import smfs

out = os.path.join(here, "out")
os.makedirs(out, exist_ok=True)
fs = smfs.SMFS(bytes(0x8000))
fs.format()
fs.put("ALFA.TXT", b"primera\nlinea dos")
fs.put("PROG.BAS", bytes(range(200)))
fs.put("BETA.TXT", b"segundo texto\n" * 20)
fs.put("GRANDE.TXT", b"x" * 4000)
open(os.path.join(out, "files.bin"), "wb").write(fs.m)
e = fs.find("ALFA.TXT")
bad = bytearray(fs.m)
bad[fs.m[e + 16] * 256] ^= 0x01                  # first data byte of ALFA.TXT
open(os.path.join(out, "badcrc.bin"), "wb").write(bad)
bad = bytearray(fs.m)
bad[smfs.TAB + 0x7F] = 0x33                      # a table byte: metadata CRC wrong
open(os.path.join(out, "badmeta.bin"), "wb").write(bad)
