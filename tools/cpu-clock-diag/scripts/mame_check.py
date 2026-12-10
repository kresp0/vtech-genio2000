#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Runs the cartridge in MAME (machine gl4000) and checks the T-states between marks.

No VTech firmware is used: a 6-instruction stand-in selects the cartridge and jumps to it,
as the real firmware does. MAME will report a wrong ROM checksum; that is expected.
This validates code and instruction timing in a second emulator, never the hardware.
"""
import json, os, re, subprocess, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "host")]

LUA = r'''
local cpu = manager.machine.devices[":maincpu"]
local io = cpu.spaces["io"]
local out = assert(_G.io.open(os.getenv("EDGES"), "w"))
local column, level = 0, 0
wtap = io:install_write_tap(0x10, 0x10, "w", function(offset, data, mask)
  column = data
  if (data & 1) ~= level then
    level = data & 1
    out:write(string.format("%.0f %d\n", manager.machine.time:as_double() * 4000000, level))
  end
end)
rtap = io:install_read_tap(0x10, 0x10, "r", function(offset, data, mask)
  local t = manager.machine.time:as_double()
  if column == 0x10 and t > 2 and t < 4 then return 0xfd end
end)
'''

def main(seconds=330, mame="mame"):
    import emu
    plan = json.loads((ROOT / "plan.json").read_text())
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "roms" / "gl4000").mkdir(parents=True)
        bios = bytes([0xF3, 0x3E, 0x80, 0xD3, 0x03, 0xC3, 0x04, 0x80])   # di; out (3),0x80; jp 0x8004
        (t / "roms" / "gl4000" / "27-5480-00").write_bytes(bios.ljust(0x40000, b"\xff"))
        (t / "roms" / "gl4000" / "hd44780_a00.bin").write_bytes(bytes(4096))   # blank font
        (t / "t.lua").write_text(LUA)
        env = dict(os.environ, EDGES=str(t / "edges"), SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        subprocess.run([mame, "gl4000", "-rompath", str(t / "roms"), "-cart", str(ROOT / "build" / "clockdiag_8K.bin"),
                        "-autoboot_script", str(t / "t.lua"), "-autoboot_delay", "0", "-video", "none", "-sound", "none",
                        "-nothrottle", "-skip_gameinfo", "-seconds_to_run", str(seconds), "-nvram_directory", tmp,
                        "-cfg_directory", tmp], cwd=tmp, env=env, check=True)
        e = emu.Emu.__new__(emu.Emu)
        e.edges = [(int(a), int(b)) for a, b in (l.split() for l in (t / "edges").read_text().split("\n") if l)]
        e.now = lambda: e.edges[-1][0]
        marks = [(a, b) for a, b in e.uart() if b in (0xF1, 0xF2)]
    keys = plan["schedules"]["quick"]
    worst = 0
    n = 0
    for i, k in enumerate(keys[:len(marks) // 2]):
        d = marks[2 * i + 1][0] - marks[2 * i][0] - plan["runs"][k]["T"]
        v = plan["variants"][plan["runs"][k]["variant"]]
        print("%-6s %s %2ds  T=%d  MAME-expected=%+d" % (v["pattern"], v["where"], plan["runs"][k]["dur"], plan["runs"][k]["T"], d))
        worst = max(worst, abs(d))
        n += 1
    print("%d of %d runs checked, largest difference %d T" % (n, len(keys), worst))
    return 0 if n == len(keys) and worst <= 2 else 1

if __name__ == "__main__":
    sys.exit(main(mame=sys.argv[1] if len(sys.argv) > 1 else "mame"))
