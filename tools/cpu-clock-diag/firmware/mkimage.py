#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""diag.ihx -> 8 KiB cartridge image, mirrored to M27C512 (64 KiB) and AT28C256 (32 KiB)."""
import hashlib, sys
from pathlib import Path

def load_ihx(path):
    mem = {}
    for line in open(path):
        raw = bytes.fromhex(line.strip()[1:])
        assert sum(raw) & 0xFF == 0, "bad ihx checksum"
        n, addr, typ = raw[0], raw[1] << 8 | raw[2], raw[3]
        if typ == 0:
            for i, b in enumerate(raw[4:4 + n]):
                assert addr + i not in mem, "overlapping bytes at %04X" % (addr + i)
                mem[addr + i] = b
    return mem

def main(ihx, outdir):
    mem = load_ihx(ihx)
    rom = {a: b for a, b in mem.items() if 0x8000 <= a < 0xC000}
    ram = {a: b for a, b in mem.items() if 0xC000 <= a < 0xE000}
    assert len(rom) + len(ram) == len(mem)
    assert max(rom) < 0x9800, "ROM code overlaps the RAM kernel image: %04X" % max(rom)
    ramlen = max(ram) - 0xC000 + 1
    assert ramlen <= 0x800 and len(ram) == ramlen
    img = bytearray(b"\xff" * 0x2000)
    for a, b in rom.items():
        img[a - 0x8000] = b
    for a, b in ram.items():
        img[0x1800 + a - 0xC000] = b
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    for name, data in (("clockdiag_8K.bin", bytes(img)), ("clockdiag_M27C512_64K.bin", bytes(img) * 8),
                       ("clockdiag_AT28C256_32K.bin", bytes(img) * 4)):
        (out / name).write_bytes(data)
        print(hashlib.sha256(data).hexdigest(), name)
    print("ROM used %d B, RAM kernels %d B" % (max(rom) - 0x8000 + 1, ramlen))

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
