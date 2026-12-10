# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the real 8 KiB image on the kosarev/z80 emulator (independent T-state counter).

Records every change of DATA0 with its T-state time and decodes the serial line at the
tick level, so the host tool can be fed with exactly what the firmware would emit.
No wait states, no analog effects: it validates code and cycle counts, not hardware.
"""
from pathlib import Path
import z80

ROOT = Path(__file__).resolve().parent.parent
ARM = 4_000_000_000

def symbol(name):
    for line in (ROOT / "build" / "diag.lst").read_text().splitlines():
        f = line.split()
        if len(f) >= 3 and name + ":" in f:
            return int(f[0], 16)
    raise KeyError(name)

class Emu:
    def __init__(self, image=None):
        image = image or (ROOT / "build" / "clockdiag_8K.bin").read_bytes()
        m = self.m = z80.Z80Machine()
        m.set_memory_block(0x8000, image)
        m.set_memory_block(0xA000, image)
        m.pc = 0x8004
        m.set_output_callback(self.out)
        m.set_input_callback(self.inp)
        self.base = 0            # T-states before the last breakpoint
        # Breakpoints give stop points without losing T-states. A breakpoint does not let
        # the CPU past it, so each one alternates between an instruction and the next.
        d, h = symbol("delay"), symbol("off_h")
        self.next_bp = {d: d + 3, d + 3: d, h: h + 1, h + 1: h}
        m.set_breakpoint(d)
        m.set_breakpoint(h)
        m.ticks_to_stop = ARM
        self.level = 0           # DATA0 port bit (1 = wire low)
        self.edges = []          # (T, level)
        self.ports = set()
        self.key = None          # "7", "9" or "off"
        self.column = 0
        self.power_off = False

    def now(self):
        return self.base + ARM - self.m.ticks_to_stop

    def out(self, addr, v):
        port = addr & 0xFF
        self.ports.add(port)
        if port == 0x10:
            self.column = v
            if (v & 1) != self.level:
                self.level = v & 1
                self.edges.append((self.now(), self.level))
        elif port == 0x12 and v & 1:
            self.power_off = True

    def inp(self, addr):
        port = addr & 0xFF
        if port == 0x10 and ((self.key == "7" and self.column == 0x10) or (self.key == "9" and self.column == 0x20)):
            return 0xFD
        if port == 0x11 and self.key == "off" and self.column == 0x80:
            return 0xFD
        return 0xFF

    def run(self, t):
        end = self.now() + t
        while self.now() < end and not self.power_off:
            events = self.m.run()
            if not events & self.m._BREAKPOINT_HIT:
                assert events == self.m._END_OF_FRAME, events
                continue
            self.m.clear_breakpoint(self.m.pc)
            self.m.set_breakpoint(self.next_bp[self.m.pc])
            self.base = self.now()
            self.m.ticks_to_stop = ARM

    def uart(self, clock=6131790, baud=9600):
        """-> list of (T of start bit edge, byte)."""
        bit = clock / baud
        out, i, e = [], 0, self.edges
        while i < len(e):
            t0, lv = e[i]
            if lv != 1:
                i += 1
                continue
            if t0 + 9.5 * bit > self.now():
                break                      # byte still being transmitted
            j, level, byte = i, 1, 0
            for k in range(10):
                ts = t0 + (k + 0.5) * bit
                while j + 1 < len(e) and e[j + 1][0] <= ts:
                    j += 1
                level = e[j][1]
                wire = 0 if level else 1
                if k == 0:
                    assert wire == 0
                elif k < 9:
                    byte |= wire << (k - 1)
                else:
                    assert wire == 1, "framing error at T=%d" % t0
            out.append((t0, byte))
            end = t0 + 9.5 * bit
            while i < len(e) and e[i][0] < end:
                i += 1
        return out
