# Cartridge images

Ready-to-burn images for an AT28C256 EEPROM (32 KiB) in a Genio 2000 cartridge, and for MAME's `-cart`.

| Image | What it is | Source | Tested |
|---|---|---|---|
| `kepler_demo_gl2000_mirrored_AT28C256_32K.bin` | A music and animation demo | `examples/kepler-demo` | Real unit (VGLDK `poweroff()` build; this image has the same code with its own power-off), MAME |
| `readysetgo_gl2000_mirrored_AT28C256_32K.bin` | READY, SET, GO!, a demo with sprites and music | `examples/readysetgo` | Real unit, MAME |
| `calc_gl2000_AT28C256_32K.bin` | A scientific calculator. **Two different 16 KiB halves** (program, then data), not a mirror | `examples/calculator` | Real unit (both halves, selector 0x83), MAME |
| `calc_gl2000_mame_64K.bin` | The same calculator, 32 KiB twice, for MAME's `-cart` (MAME maps selector `0x8n` to `n` x 16 KiB without mirroring) | `examples/calculator` | MAME only |
| `diag_gl2000_mirrored_AT28C256_32K.bin` | A diagnostic cartridge: CPU, RAM, ROM, interrupt, LCD, keyboard, sound, LED | `examples/diagnostics` | Real unit, MAME |
| `pclink_gl2000_mirrored_AT28C256_32K.bin` | A serial link from a PC through the printer port, for `examples/pc-link/pclink.py`. Starts at 76800 baud | `examples/pc-link` | Real unit (2400-128000 baud; the build before this one, which differs only in start-up rate and version), MAME |
| `supermem_gl2000_mirrored_AT28C256_32K.bin` | A test of the Super Memoria RAM cartridge, swapped in while the program runs from RAM | `examples/supermem-test` | Real unit (all steps passed), MAME with a Lua model of the cartridge |
| `genio_text_editor_gl4000_AT28C256_32K.bin` | A text editor with serial export and SAVE / LOAD on the Super Memoria. **Two different 16 KiB halves**: the editor (0x80) and the SAVE / LOAD code (0x83) | `examples/text-editor` | Real unit, SAVE / LOAD included; swapping the editor's cartridge sometimes hangs or resets the unit |
| `genio_text_editor_gl4000_mame_64K.bin` | The same editor, 32 KiB twice, for MAME's `-cart` | `examples/text-editor` | MAME only |
| `hwtest_YE_autostart_AT28C256_32K.bin` | The hardware test cartridge, autostart | `tools/hwtest` | Real unit (two runs in `tools/hwtest/results`) |
| `hwtest_GA_menu_AT28C256_32K.bin` | The same, started from the CARTUCHOS ADICIONALES menu | `tools/hwtest` | Real unit (results not itemised) |
| `clockdiag_AT28C256_32K.bin` | CPU clock diagnostic (8 KiB repeated) | `tools/cpu-clock-diag` | MAME; real unit (see below) |
| `clockdiag_M27C512_64K.bin` | The same, for an M27C512 EPROM | `tools/cpu-clock-diag` | MAME (the 8 KiB image); real unit (see below) |

Read `tools/hwtest/README.md` before running `hwtest`: its last stage writes values never tried before to port 0x03, and `HALT` switches the unit off.

The clock diagnostic ran on one unit (7 sessions, `tools/cpu-clock-diag/results`) with this 8 KiB program; which of the two images was burnt is not recorded.

## How they were built
* SDCC 4.5.0, `makebin`, Python 3; VGLDK at commit `6fbd389ace4c7bf156cb2c3fafafb1acf4a2a857`, with `examples/vgldk-genio` applied for the text editor.
* The Kepler, READY, SET, GO!, diagnostic, calculator, PC link, text editor and Super Memoria test images are rebuilt exactly from the sources in this repository; the example sources rebuild them exactly (`make VGLDK=/path/to/vgldk` in each directory; `make` alone for `supermem-test`, which does not use VGLDK). `hwtest` is built with `tools/hwtest/build.sh`, `clockdiag` with `tools/cpu-clock-diag/build.sh` (no VGLDK).
* Layout: the 16 KiB (or 8 KiB) of code repeated up to 32 KiB, so that it works whichever page selector the firmware uses (`docs/firmware/HW_RESULTS_20261110.md` #3). Exceptions: the calculator and the text editor use both halves (page 1 at selector `0x80`, page 2 at `0x83`, bit 1 of the selector driving A14 on the RevD board); they assume the firmware starts the cartridge with that bit at 0. The calculator says "Page 2 (0x83) of the cartridge is missing" if the second half does not answer, and the editor shows `FALTA LA PAGINA 0x83` instead of saving or loading.

## Licence
`supermem_gl2000_mirrored_AT28C256_32K.bin` is built from 0BSD sources without VGLDK. The `clockdiag` images are GPL-3.0-or-later without VGLDK. The other images are built from GPL-3.0-or-later sources (they link VGLDK headers and the VGLDK start-up code), so they are distributed under **GPL-3.0-or-later**; their corresponding source is in this repository plus the unmodified VGLDK commit above. Copyright (c) 2026 Santiago Crespo; VGLDK is by Bernhard "HotKey" Slawik and others.
