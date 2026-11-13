# The Super Memoria cartridge and the firmware's file system

The "Super Memoria PC 2000 & Genio 2000" is a RAM cartridge. The firmware's BASIC (`LOAD`, `SAVE`, `DIR`, `ERASE`, `FORMAT`) and its text processor (the IMPRIMIR TEXTO activity: menu NUEVO / CARGAR / SALVAR / DIR / FORMAT / BORRAR / IMPRIMIR) keep files on it. This page describes the cartridge and the format the firmware writes on it. The cartridge programs in this repository do **not** use this format; they use [SMFS](../SMFS.md).

Evidence: **HW** = the owner's unit and cartridge (`examples/supermem-test`, 2026-11-13); **FW** = read in the firmware (bank 7, `7827`-`7F2D`); **EMU** = observed in MAME with the cartridge model of `examples/supermem-test/tests/drive.lua`.

## Hardware
| | | |
|---|---|---|
| Memory | one Sharp LH52256AN-70LL, 32 K x 8 static RAM, kept by a battery in the lid (a diode and a capacitor on the POWER pads) | photographs, markings only |
| Writes | the system drives `/WR` towards the cartridge: writes to 8000-BFFF reach the RAM | HW |
| Pages | **bit 0 of the port 0x03 selector picks the 16 KiB half**: 80 and 81 are different, 83 = 81. On the RevD EEPROM board bit 1 moves A14 instead | HW |
| Lines | A0-A13 decoded; every cell of both halves good | HW |
| Hot swap | taken out and put back with the unit on, four times in one session: no reset, contents unchanged | HW (one session) |

## Layout
Page 80 holds the header, the directory and the block table. Data blocks are 256 bytes long and live in both pages.

| Page 80 | Contents | |
|---|---|---|
| `8000-8002` | `55 AA EE` | FW, HW |
| `8003` | carry count of the checksum | FW, HW |
| `8004-8005` | 16-bit checksum (little endian) | FW, HW |
| `8006-8044` | 7 copies of a 9-byte pattern, `BB 46`, the word `ERROR`, `BC 00`: the firmware checks `BB 46` at `8006` | FW, HW |
| `8048` | number of free blocks (0x70 after FORMAT) | FW, HW |
| `8050-874F` | directory: 0x70 entries of 16 bytes | FW, HW |
| `8800-886F` | block table: one byte per block | FW, HW |
| `9000-BFFF` | blocks 00-2F | FW |
| page 81 `8000-BFFF` | blocks 30-6F | FW |

The other bytes are never written by FORMAT. 112 blocks give 28 KiB for files.

**Directory entry** (16 bytes): bytes 0-11 hold the name, upper case, at most 11 characters followed by a 0; the bytes after the 0 are left over from earlier entries. A 0 in byte 0 marks a free entry. Byte 12 is the type: 0 for a BASIC program, 1 for a text processor document (FW; EMU for the documents). Byte 13 is the first block. Bytes 14-15 hold the length in bytes, **big endian**.

**Block table**: 00 = free, FF = last block of its file, any other value = the next block. A file's blocks are taken from the lowest free one upwards.

**Checksum**: bytes are added into a 16-bit sum. Each carry out of the sum is counted in an 8-bit counter, which is stored at `8003`. The bytes added are 16127 bytes of page 81 from `8000` (to `BEFE`), then 16112 bytes of page 80 from `8006` (to `BEF5`). The sum stored on the owner's cartridge matched this computation exactly (HW). The firmware recomputes it after every SAVE, ERASE and FORMAT.

**What the firmware does** (FW):
* **Unformatted cartridge** (`8000-8002` not `55 AA EE`): it writes `55` to `8000`. If the byte reads back, it **formats the cartridge without asking**. In MAME, SALVAR in the text processor formatted a blank cartridge this way (EMU).
* **Wrong checksum**: it shows `ERROR DE DATOS` and offers `FORMATEAR? (S/N)`.
* **`55 AA EE` without `BB 46`**: it stops with an error and writes nothing. SMFS relies on this.
* **SAVE** replaces a file of the same name of any type: it frees the old blocks first, then writes the new ones.
* **LOAD** in BASIC refuses type 1; the text processor refuses type 0. **DIR** lists every name, without the type.

**Text processor documents** (EMU): one byte per character in LCD codes (ñ = `9B`), lines ended by `0D`, and the exact length in the entry. In MAME the text processor reported 3828 bytes free in an empty document.
