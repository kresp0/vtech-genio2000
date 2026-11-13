#!/usr/bin/env python3
# SMFS (docs/SMFS.md): reads, checks and writes 32 KiB images of a Super Memoria cartridge in SMFS
# (pages 80 then 81, as examples/supermem-test/supermem.py writes them: supermem_80_81_32K.bin).
#   smfs.py IMAGE                     list the files and check every CRC (exit 1 on any error)
#   smfs.py IMAGE get NAME [OUT]      extract a file
#   smfs.py IMAGE new                 write an empty SMFS image
#   smfs.py IMAGE put NAME FILE       add or replace a file (written as the cartridge programs do)
#   smfs.py IMAGE rm NAME             erase a file
# Copyright (C) 2026 Santiago Crespo
# SPDX-License-Identifier: 0BSD
import sys

MAGIC = bytes([0x55, 0xAA, 0xEE]) + b"SMFS" + bytes([1])
TAB, DIR, NENT, ESIZE, NBLK, FIRST = 0x80, 0x100, 32, 32, 128, 5
FREE, END, SYS = 0x00, 0xFF, 0xFE


def crc16(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


class SMFS:
    def __init__(self, img):
        assert len(img) == 0x8000, "a Super Memoria image is 32768 bytes"
        self.m = bytearray(img)

    def meta_crc(self):
        return crc16(self.m[TAB:DIR + NENT * ESIZE])

    def check_header(self):
        if self.m[:8] != MAGIC:
            return "not SMFS (header %s)" % self.m[:8].hex(" ")
        stored = self.m[0x0C] | self.m[0x0D] << 8
        if stored != self.meta_crc():
            return "metadata CRC %04X, stored %04X" % (self.meta_crc(), stored)
        return None

    def entries(self):
        for i in range(NENT):
            e = DIR + i * ESIZE
            if self.m[e]:
                yield i, e

    def name(self, e):
        return bytes(self.m[e:e + 16]).rstrip(b"\0").decode("latin-1")

    def chain(self, first):
        out, b = [], first
        while b != END:
            if not FIRST <= b < NBLK or b in out:
                raise ValueError("broken chain at block %02X" % b)
            out.append(b)
            b = self.m[TAB + b]
        return out

    def read(self, e):
        n = self.m[e + 18] | self.m[e + 19] << 8
        data = b"".join(bytes(self.m[b * 256:(b + 1) * 256]) for b in self.chain(self.m[e + 16]))[:n]
        if len(data) != n:
            raise ValueError("chain too short for %d bytes" % n)
        want = self.m[e + 20] | self.m[e + 21] << 8
        return data, crc16(data) == want

    def find(self, name):
        for _, e in self.entries():
            if self.name(e) == name.upper():
                return e
        return None

    def format(self):
        self.m[:0x500] = bytes(0x500)
        self.m[:8] = MAGIC
        self.m[TAB:TAB + FIRST] = bytes([SYS]) * FIRST
        self.store_meta()

    def store_meta(self):
        c = self.meta_crc()
        self.m[0x0C], self.m[0x0D] = c & 0xFF, c >> 8

    def put(self, name, data):
        """Like the cartridge programs: new blocks first, then the entry, then the old chain is freed."""
        name = name.upper().encode("latin-1")
        assert 0 < len(name) <= 16 and len(data) < 0x10000
        need = max(1, (len(data) + 255) // 256)
        free = [b for b in range(FIRST, NBLK) if self.m[TAB + b] == FREE][:need]
        if len(free) < need:
            raise ValueError("full")
        old = self.find(name.decode("latin-1"))
        e = old if old is not None else next((DIR + i * ESIZE for i in range(NENT) if not self.m[DIR + i * ESIZE]), None)
        if e is None:
            raise ValueError("directory full")
        oldfirst = self.m[e + 16] if old is not None else END
        for i, b in enumerate(free):
            part = data[i * 256:(i + 1) * 256]
            self.m[b * 256:(b + 1) * 256] = part + bytes(256 - len(part))
            self.m[TAB + b] = free[i + 1] if i + 1 < need else END
        c = crc16(data)
        self.m[e:e + ESIZE] = name.ljust(16, b"\0") + bytes([free[0], 0, len(data) & 0xFF, len(data) >> 8,
                                                             c & 0xFF, c >> 8]) + bytes(10)
        self.free_chain(oldfirst)
        self.store_meta()

    def free_chain(self, b):
        while FIRST <= b < NBLK:
            nxt = self.m[TAB + b]
            self.m[TAB + b] = FREE
            b = nxt

    def rm(self, name):
        e = self.find(name)
        if e is None:
            raise ValueError("no file %s" % name)
        self.free_chain(self.m[e + 16])
        self.m[e:e + ESIZE] = bytes(ESIZE)
        self.store_meta()


def main():
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__ or "usage: smfs.py IMAGE [get|new|put|rm] ...")
    path = a[0]
    if a[1:2] == ["new"]:
        fs = SMFS(bytes(0x8000))
        fs.format()
        open(path, "wb").write(fs.m)
        return 0
    fs = SMFS(open(path, "rb").read())
    err = fs.check_header()
    if err:
        print(err)
        return 1
    if a[1:2] == ["get"]:
        e = fs.find(a[2])
        data, ok = fs.read(e)
        open(a[3] if len(a) > 3 else a[2], "wb").write(data)
        return 0 if ok else 1
    if a[1:2] in (["put"], ["rm"]):
        fs.put(a[2], open(a[3], "rb").read()) if a[1] == "put" else fs.rm(a[2])
        open(path, "wb").write(fs.m)
        return 0
    bad = 0
    used = sum(1 for b in range(FIRST, NBLK) if fs.m[TAB + b] != FREE)
    for i, e in fs.entries():
        try:
            data, ok = fs.read(e)
            state = "ok" if ok else "CRC WRONG"
        except ValueError as x:
            ok, state, data = False, str(x).upper(), b""
        bad += not ok
        print("%2d  %-16s %5d bytes  %s" % (i, fs.name(e), len(data), state))
    print("%d of %d data blocks used" % (used, NBLK - FIRST))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
