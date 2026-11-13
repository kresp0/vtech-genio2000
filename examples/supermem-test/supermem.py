#!/usr/bin/env python3
# Receives the serial log of supermem-test and rebuilds the dump of the Super Memoria.
#   supermem.py /dev/ttyUSB0 [--baud 57600] [--out DIR]     live, from a USB-serial adapter (Ctrl+C to stop)
#   supermem.py --file serial.txt [--out DIR]                a capture (for example MAME's out/*/serial.txt)
# Prints the "#" and "R" lines, checks the CRC of every "D" line and of every page ("E" line), and writes
# DIR/log.txt, DIR/page_80.bin, page_81.bin, page_83.bin and, when pages 80 and 81 are complete,
# DIR/supermem_80_81_32K.bin. CRC-16/CCITT (poly 0x1021, init 0xFFFF), as in the cartridge.
# Copyright (C) 2026 Santiago Crespo
# SPDX-License-Identifier: 0BSD
import argparse
import os
import sys
import termios
import time


def crc16(data, crc=0xFFFF):
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


class Receiver:
    def __init__(self, out):
        self.out = out
        os.makedirs(out, exist_ok=True)
        self.log = open(os.path.join(out, "log.txt"), "a")
        self.pages = {}            # page -> bytearray(16384)
        self.have = {}             # page -> set of line offsets received good
        self.bad = 0

    def line(self, s):
        s = s.strip("\r\n")
        if not s:
            return
        self.log.write(s + "\n")
        self.log.flush()
        f = s.split()
        if s[0] in "#R":
            print(s)
        elif f[0] == "D" and len(f) == 5:
            try:
                page, addr, data, crc = int(f[1], 16), int(f[2], 16), bytes.fromhex(f[3]), int(f[4], 16)
            except ValueError:
                self.bad += 1
                print("bad line: %r" % s)
                return
            if len(data) != 32 or crc16(data) != crc or not 0x8000 <= addr <= 0xBFE0:
                self.bad += 1
                print("bad line: %r" % s)
                return
            buf = self.pages.setdefault(page, bytearray(0x4000))
            buf[addr - 0x8000:addr - 0x8000 + 32] = data
            self.have.setdefault(page, set()).add(addr)
        elif f[0] == "E" and len(f) == 3:
            page, crc = int(f[1], 16), int(f[2], 16)
            n = len(self.have.get(page, ()))
            ok = n == 512 and crc16(self.pages[page]) == crc
            print("page %02X: %d/512 lines, CRC %04X %s" % (page, n, crc, "ok" if ok else "MISMATCH"))
            if ok:
                path = os.path.join(self.out, "page_%02X.bin" % page)
                open(path, "wb").write(self.pages[page])
                print("  -> %s" % path)
                if page == 0x81 and all(len(self.have.get(p, ())) == 512 for p in (0x80, 0x81)):
                    path = os.path.join(self.out, "supermem_80_81_32K.bin")
                    open(path, "wb").write(self.pages[0x80] + self.pages[0x81])
                    print("  -> %s" % path)
        else:
            print("? %r" % s)


def open_tty(dev, baud):
    fd = os.open(dev, os.O_RDONLY | os.O_NOCTTY)
    a = termios.tcgetattr(fd)
    speed = getattr(termios, "B%d" % baud)
    a[0] = 0                                   # iflag: raw
    a[1] = 0                                   # oflag
    a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
    a[3] = 0                                   # lflag: no echo, not canonical
    a[4] = a[5] = speed
    a[6][termios.VMIN], a[6][termios.VTIME] = 0, 2
    termios.tcsetattr(fd, termios.TCSANOW, a)
    termios.tcflush(fd, termios.TCIFLUSH)
    return fd


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("device", nargs="?")
    ap.add_argument("--baud", type=int, default=57600)
    ap.add_argument("--file")
    ap.add_argument("--out", default="supermem_" + time.strftime("%Y%m%d_%H%M%S"))
    a = ap.parse_args()
    if not a.device and not a.file:
        ap.error("give a serial device or --file")
    r = Receiver(a.out)
    if a.file:
        for l in open(a.file, "rb").read().decode("latin-1").splitlines():
            r.line(l)
    else:
        fd = open_tty(a.device, a.baud)
        print("listening on %s at %d baud, Ctrl+C to stop" % (a.device, a.baud))
        pend = b""
        try:
            while True:
                pend += os.read(fd, 4096)
                while b"\n" in pend:
                    l, pend = pend.split(b"\n", 1)
                    r.line(l.decode("latin-1"))
        except KeyboardInterrupt:
            pass
    if r.bad:
        print("%d bad lines" % r.bad)
    return 1 if r.bad else 0


if __name__ == "__main__":
    sys.exit(main())
