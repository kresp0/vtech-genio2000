#!/usr/bin/env python3
# Builds the cartridge from the linked out/supermem.ihx: the loader (8000-80FF) followed by the RAM program
# (linked at C000) from offset 0x100; a 16 KiB image and the same repeated to 32 KiB for an AT28C256.
#   mkcart.py out/supermem.ihx out/supermem.map NAME
# Copyright (C) 2026 Santiago Crespo
# SPDX-License-Identifier: 0BSD
import re
import sys

PAYLOAD = 0x100          # ROM offset of the RAM program
RAM_TOP = 0xD000         # the CRC tables start here (D000-D1FF); nothing is written from DB00 up but the stack


def ihx(path):
    mem = {}
    for line in open(path):
        line = line.strip()
        if not line.startswith(":"):
            continue
        b = bytes.fromhex(line[1:])
        n, addr, typ = b[0], b[1] << 8 | b[2], b[3]
        if typ == 0:
            for i in range(n):
                mem[addr + i] = b[4 + i]
    return mem


def area(mapfile, name):
    """(start, length) of an area in the sdld map."""
    for line in open(mapfile):
        m = re.match(r"^%s\s+([0-9A-F]{8})\s+([0-9A-F]{8})" % name, line)
        if m:
            return int(m.group(1), 16), int(m.group(2), 16)
    raise SystemExit("area %s not in %s" % (name, mapfile))


def main():
    mem, mapfile, name = ihx(sys.argv[1]), sys.argv[2], sys.argv[3]
    cs, cl = area(mapfile, "CODE")
    ds, dl = area(mapfile, "DATA")
    assert cs == 0xC000 and ds >= cs + cl, (cs, cl, ds)
    assert ds + dl <= RAM_TOP, "RAM program and variables end at %04X, past %04X" % (ds + dl, RAM_TOP)
    rom = bytearray(b"\xFF" * 0x4000)
    loader = [a for a in mem if 0x8000 <= a < 0xC000]
    assert loader and max(loader) < 0x8000 + PAYLOAD, "loader too long"
    for a in loader:
        rom[a - 0x8000] = mem[a]
    for a in range(cs, cs + cl):
        rom[PAYLOAD + a - cs] = mem.get(a, 0)
    assert PAYLOAD + cl <= len(rom)
    assert not [a for a in mem if a >= ds and a < ds + dl], "initialised data in DATA"
    assert rom[:4] == b"\x55\xAA\x59\x45"
    open(name + "_16K.bin", "wb").write(rom)
    open(name + "_mirrored_AT28C256_32K.bin", "wb").write(rom * 2)
    used = PAYLOAD + cl
    with open("out/usage.txt", "w") as f:
        f.write("ROM: loader %d B + RAM program %d B = %d of 16384 B (%.0f %%)\n"
                % (max(loader) - 0x7FFF, cl, used, 100.0 * used / 0x4000))
        f.write("RAM: code C000-%04X, variables %04X-%04X, CRC tables D000-D1FF, stack below DFF0\n"
                % (cs + cl - 1, ds, ds + dl - 1))


if __name__ == "__main__":
    main()
