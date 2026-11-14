# text-editor: a 4 x 20 text editor for the Spanish Genio 2000

A text editor with the functions of the physical keyboard, a built-in keyboard diagnostic, export of the text to a PC (UTF-8 with CRC) through the DB25 printer port, and **SAVE / LOAD on the Super Memoria RAM cartridge** in [SMFS](../../docs/SMFS.md). Built for VGLDK's `gl4000` target with the profile `-DGENIO_ES -DGENIO_NATIVE_CGROM` (see `../vgldk-genio`). **It does not modify the internal firmware and it does not write any EEPROM.**

![MAME snapshots](screens_mame.png)

*MAME, with the Lua model of the Super Memoria: a text, the help, the menu, the file name, the request to swap cartridges, the file picker, the result and the request to put the editor back, and the text loaded again.*

> **STATUS: SAVE / LOAD (menu 7 and 8) work on a real Genio 2000 (author, reported 2026-11-14), but taking the editor's cartridge out or putting it back sometimes hangs or resets the unit; swapping the Super Memoria never has** (see [SAVE and LOAD](#save-and-load-on-the-super-memoria)). They were developed and tested in MAME with a Lua model of the cartridge. The version before them was **tested on a real Genio 2000 by the author,** after being developed and tested on a PC and in the original project's Z80 simulator. The power-off sequence, the reading of OFF and the T642 serial transmission had already been validated on hardware in earlier ROMs. The checklist in [`docs/TESTING_ON_THE_UNIT.md`](docs/TESTING_ON_THE_UNIT.md) is the procedure for repeating the checks on a unit (results are not itemised here). A hardware test also confirmed that bit 5 of port 0x12 drives the caps-lock LED (`../../docs/firmware/HW_RESULTS_20261110.md`).

The on-screen texts (help pages, menus) are in Spanish on purpose: they match the legends printed on the Spanish unit's keys.

## Contents
| | |
|---|---|
| `src/` | `genio_text_editor_gl4000.c` plus the portable modules `ge_*.h` (keymap, key-state matrix, gap buffer, protocol, Unicode), and `sm_blob.s`, SAVE / LOAD in assembly |
| `tools/mkimage.py` | joins the editor and `sm_blob` into the image and checks the RAM layout |
| `tests/` | MAME tests of SAVE / LOAD with a model of the Super Memoria (`run_tests.sh`), and the screenshots (`sheet.sh`) |
| `receiver/` | `ge_rx.py`, the PC-side receiver (Python 3 + pyserial) |
| `docs/` | `PROTOCOL.md`, `MEMORY.md`, `LED_AND_POWEROFF.md`, `TESTING_ON_THE_UNIT.md` |
| `Makefile` | builds the 32 KiB AT28C256 image and a 64 KiB one for MAME (needs the VGLDK layer, see below) |

The original project also had a test suite (host tests, a full Z80 simulation and mutation tests), a generator for the complete keyboard table and a memory report. They depend on private data of the original working tree and are not included. The keyboard matrix and legends are documented in [`../../docs/hardware/KEYBOARD.md`](../../docs/hardware/KEYBOARD.md).

## Build
```bash
git clone https://github.com/hotkeymuc/vgldk && git -C vgldk checkout 6fbd389
cp -r ../vgldk-genio/include vgldk/ && (cd vgldk && patch -p1 < ../../vgldk-genio/vgldk-genio.patch)   # see ../vgldk-genio/README.md
make VGLDK=$PWD/vgldk        # -> genio_text_editor_gl4000_AT28C256_32K.bin
```
The AT28C256 image holds the editor in its first half (selector 0x80) and `sm_blob` in the second (selector 0x83, as the calculator's second page); `genio_text_editor_gl4000_mame_64K.bin` is the same twice for MAME, which maps selector `0x8n` to `n` x 16 KiB. The ready-made image is in `../../release/`. Check its SHA-256 before burning it yourself.

Tests (MAME with the `genio2000` driver; `GENIO_MAME` = its binary, `GENIO_ROMPATH` = your own ROMs): `tests/run_tests.sh` runs saving to a blank cartridge (which is formatted), loading back, the file picker, replacing a file, a text too big, a wrong CRC, damaged metadata (nothing written), cancelling, OFF and an EEPROM without the second half; it checks the cartridge images with `../../tools/smfs/smfs.py`. `tests/sheet.sh` makes the screenshots.

## Connection (Genio -> PC transmit only)
`DB25 DATA0 (pin 2) -> CP2102 RXD` and a common ground. **BUSY (pin 11) is not used and the CP2102's TXD is not connected** (it prevents the Genio from starting). 9600 8N1, T642 timing.
```bash
python3 -I receiver/ge_rx.py --port /dev/ttyUSB0 --outdir captures/run1
python3 -I receiver/ge_rx.py --input raw_capture.bin --outdir captures/run1     # without hardware
```
The receiver only receives; it saves `export_NNN.txt` (+ SHA256), `key_events.jsonl`, `modifier_events.jsonl`, `led_events.jsonl`, `protocol_errors.jsonl` and `raw_stream.bin`.

## Using the editor
| Key | Action |
|---|---|
| letters, digits, signs | according to the legends: no modifier (blue), **SHIFT** (red, left), **ALT** (red, right) |
| BLOQ. MAYUSCULAS | caps lock + **LED**; SHIFT inverts it for letters; ALT keeps working |
| ALT+vowel / SHIFT+ALT+vowel | á é í ó ú / Á É Í Ó Ú (also with BLOQ) |
| INTRO | new line |
| REPETIR/BORRAR | deletes the previous character; **SHIFT+** = REPETIR (repeats the last character) |
| JUGADOR DERECHA/DEL | deletes the next character |
| JUGADOR IZQUIERDA/INS | insert / overwrite (underline / blinking block cursor) |
| RETROCESO / AVANCE | cursor left / right (with SHIFT they type `<` `>`) |
| ALT+Ü / ALT+; | cursor up / down (with SHIFT: page); ALT+RETROCESO / ALT+AVANCE: start / end of line |
| AYUDA | 5-page help (left/right to turn pages; another key leaves); SHIFT+AYUDA: tab (to a multiple of 4) |
| SHIFT+PAUSA | status screen (PAUSA); PAUSA alone types `^` |
| RESPUESTA | menu: 1 export, 2 diagnostic, 3 status bar, 4 new, 5 redraw (reinstalls the accents), 6 help, **7 save, 8 load** (Super Memoria) |
| IMPRIMIR TEXTO (panel) | export the document to the PC |
| ALT+Ñ | clear everything (asks for INTRO) |
| ALT+Q / S / D / F / G | root + - x division; pi: ALT+BLOQ. MAYUS and then A (one use) |
| OFF (panel) | switches off (hold about 1.4 s; verified routine) |

**Diagnostic** (menu 2): for every press and release it shows the key identifier, position (col_out, row_in, matrix), left/right SHIFT, ALT, BLOQ and SYM state, logical code, Unicode and CGROM code / CGRAM slot, and sends it through the DB25 (one frame per change; LED changes too). Leave by **holding RESPUESTA about 1.5 s** (the document is not touched).

## SAVE and LOAD on the Super Memoria
The Super Memoria is a battery-backed RAM cartridge (32 KiB). The Genio has one cartridge slot, so the editor swaps cartridges while it runs from RAM:

1. **7 Guardar**: type the name (A-Z, 0-9, space, up to 12 characters; `.TXT` is added; the last name is offered again; BORRAR deletes, RESPUESTA cancels). **8 Cargar**: if the document is not empty, confirm that it will be replaced.
2. *Cambia el cartucho del editor por la SUPER MEMORIA: INTRO*: take the editor out, put the Super Memoria in, press INTRO. If the editor is still in, it says so.
3. Saving to a cartridge that is not in SMFS asks `FORMATEAR?` first (**everything on it is lost**, including the firmware's BASIC files). A name that exists asks `SUSTITUIR?`. Loading shows a picker of the `.TXT` files (RETROCESO / AVANCE, INTRO, RESPUESTA), with each file's size.
4. The result (`GUARDADO.`, `CARGADO.`, or an error) and *Pon el cartucho del editor y pulsa INTRO*. The editor returns only when its own cartridge is back (the 16-bit sum of its first half matches).

How it works: the code that runs while the editor is out, `src/sm_blob.s` (2.6 KiB), is kept in the second half of the EEPROM. The editor copies it to `D000` through a 20-byte stub at `DBEC` that selects page 0x83, copies, and selects 0x80 again. Then it calls it, with the text contiguous at the start of the buffer. `sm_blob` has its own LCD, keyboard and OFF code. A save writes new blocks before it frees the old file, then reads the file back and compares it (`docs/SMFS.md`). The document holds at most 3584 characters (6144 before) to leave `D000-DBFF` for it. Texts are stored as the editor keeps them: LCD codes, `0A` between lines. The firmware's text processor uses another format and cannot read them.

On the author's unit SAVE and LOAD work, but taking out or putting back the cartridge with the editor (the EEPROM) sometimes hangs or resets the Genio, and then the operation is lost; taking out or putting in the Super Memoria has never caused a problem. The same happens with another program of the author that swaps cartridges (not published), so the cause is most likely electrical and in the EEPROM cartridge, not in this code (HYP: not measured). Hot swapping is not known to be safe in general. The stack now has 1008 bytes (as the original build guaranteed), 1531 before.

## Decisions and findings
* **The matrix and the combinations come from the unit's original firmware** (four keyboard tables and the ALT table in the verified dump), not from a PC keyboard or from VGLDK. `keyboard_es.h` had `;` and `'` swapped.
* The two MAYUSCULAS keys are **the same intersection** of the matrix (the firmware reads only one): the diagnostic cannot tell left from right.
* The firmware ignores SHIFT with ALT; here `SHIFT+ALT+E = É` (an extension, still to be checked).
* Own keyboard layer (`ge_matrix.h`): it keeps the state of **every** key (13 rows x 8 columns), two-reading debounce, repeat (0.5 s + 0.1 s, only for the last non-modifier key) and ghost detection for matrix rectangles (no diodes).
* LED: VGLDK's `led.h` does `led_port |= 0x20` without protecting bit 0 of port 0x12 (the power-off bit). `ge_led_set()` does a read-modify-write like the firmware **forcing bit 0 to 0**. See `docs/LED_AND_POWEROFF.md`.
* Line wrap by characters (20 columns), no horizontal scrolling; see `docs/MEMORY.md`.
* Accented capitals: CGRAM slots 0-3 with a thin 2 px accent and row 7 empty, written raw (code 0x00 never goes through a C string or `lcd_putchar`). Everything else uses the native CGROM.

Licence: GPL-3.0-or-later (built against VGLDK, see `../README.md`).
