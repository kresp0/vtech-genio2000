#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Makes screens_mame.png from MAME (gl4000), headless, without VTech firmware."""
import os, shutil, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT.parent.parent / "cgrom" / "genio2000_cgrom_reconstructed.bin"

LUA = r'''
local cpu = manager.machine.devices[":maincpu"]
local io = cpu.spaces["io"]
local column = 0
wtap = io:install_write_tap(0x10, 0x10, "w", function(offset, data, mask) column = data end)
rtap = io:install_read_tap(0x10, 0x10, "r", function(offset, data, mask)
  local t = manager.machine.time:as_double()
  if column == 0x10 and t > 3 and t < 4 then return 0xfd end   -- key 7
end)
local todo = {2, 8, 60, 260}
emu.register_periodic(function()
  if todo[1] and manager.machine.time:as_double() > todo[1] then
    table.remove(todo, 1)
    manager.machine.video:snapshot()
  end
end)
'''

def main(mame="mame"):
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "roms" / "gl4000").mkdir(parents=True)
        bios = bytes([0xF3, 0x3E, 0x80, 0xD3, 0x03, 0xC3, 0x04, 0x80])
        (t / "roms" / "gl4000" / "27-5480-00").write_bytes(bios.ljust(0x40000, b"\xff"))
        shutil.copy(FONT, t / "roms" / "gl4000" / "hd44780_a00.bin")
        (t / "t.lua").write_text(LUA)
        env = dict(os.environ, SDL_VIDEODRIVER="dummy", SDL_AUDIODRIVER="dummy")
        env.pop("DISPLAY", None)
        subprocess.run([mame, "gl4000", "-rompath", str(t / "roms"), "-cart", str(ROOT / "build" / "clockdiag_8K.bin"),
                        "-autoboot_script", str(t / "t.lua"), "-autoboot_delay", "0", "-video", "none", "-sound", "none",
                        "-nothrottle", "-skip_gameinfo", "-seconds_to_run", "265", "-snapview", "native",
                        "-snapshot_directory", str(t / "snap"), "-nvram_directory", tmp, "-cfg_directory", tmp],
                       cwd=tmp, env=env, check=True)
        shots = sorted((t / "snap").rglob("*.png"))[:4]
        assert len(shots) == 4, shots
        sheet = Image.new("RGB", (980, 330), "white")
        for i, p in enumerate(shots):
            sheet.paste(Image.open(p).convert("RGB").resize((480, 160), Image.NEAREST), (i % 2 * 490, i // 2 * 170))
        sheet.save(ROOT / "screens_mame.png")

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "mame")
