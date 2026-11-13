# SMFS: the file system of the cartridge programs on the Super Memoria

SMFS is the format the programs in this repository use to keep files on the Super Memoria RAM cartridge (32 KiB, `docs/firmware/SUPER_MEMORIA.md`). It is not the firmware's format. It has named files with an extension, a CRC for each file and one for the metadata, and an order of writes that never leaves a half-written file in place of a good one. Its operations map one to one onto VGLDK's `fileio/fs.h`: `opendir` / `readdir` list the directory, `fopen` + `fread` load a file, and `fopen` + `fwrite` + `fclose` save one.

`tools/smfs/smfs.py` reads, checks and writes SMFS images on a PC (for example the 32 KiB dump that `examples/supermem-test` sends). The text editor (`examples/text-editor`) implements SMFS in `src/sm_blob.s`.

## Addresses
The 32 KiB are 128 blocks of 256 bytes. Block *b* is in page 80 at `8000 + b * 256` for *b* < 64, and in page 81 at `8000 + (b - 64) * 256` for the others. Page 80 or 81 is selected by writing the selector to port 0x03, and the cartridge picks its half with bit 0 of the selector (HW). Blocks 0-4 hold the metadata, all in page 80.

| Address (page 80) | Size | Contents |
|---|---|---|
| `8000` | 8 | `55 AA EE 53 4D 46 53 01`: `55 AA EE`, `"SMFS"`, version 1 |
| `8008` | 4 | 0 (reserved) |
| `800C` | 2 | CRC of `8080-84FF` (the block table and the directory), little endian |
| `800E` | 114 | 0 (reserved) |
| `8080` | 128 | block table: one byte per block |
| `8100` | 1024 | directory: 32 entries of 32 bytes |
| blocks 5-127 | 31488 | data |

**Block table**: `00` = free; `FE` = metadata (blocks 0-4); `FF` = last block of a file; `05`-`7F` = the next block of the same file.

**Directory entry** (32 bytes):

| Offset | Size | Contents |
|---|---|---|
| 0 | 16 | name, zero-padded; a 0 in byte 0 marks a free entry |
| 16 | 1 | first block |
| 17 | 1 | attributes, 0 |
| 18 | 2 | length in bytes, little endian |
| 20 | 2 | CRC of the data, little endian |
| 22 | 10 | 0 (reserved) |

**Names**: up to 16 bytes, upper case, with an extension: `.TXT` for a text and `.BAS` for an EBASIC program. Names are compared byte by byte, so programs write them in upper case. Valid characters are `A-Z`, `0-9`, space (never first or last), `.`, `-` and `_`.

**Texts (`.TXT`)**: one byte per character in the LCD's codes, as the text editor keeps them (`docs/hardware/CGROM.md`; codes 0-3 are the editor's accented capitals in CGRAM), with `0A` between lines.

**CRC**: CRC-16/CCITT (polynomial `1021`, initial value `FFFF`, no final XOR), the same CRC as the serial protocols of the examples.

## Why `55 AA EE` and not the firmware's format
The firmware's BASIC and text processor treat any cartridge without `55 AA EE` at `8000` as unformatted, and **format it without asking**. A cartridge that starts with `55 AA EE` but lacks the firmware's second signature (`BB 46` at `8006`) only makes them stop with an error. SMFS therefore starts with those three bytes and puts `S` at `8006`. Even so, using the firmware's file menus on an SMFS cartridge is not recommended.

## Operations
* **Check**: the 8 header bytes and the metadata CRC. A program writes nothing to a cartridge whose metadata CRC is wrong; it reports the error instead.
* **FORMAT**: zero `8000-84FF` (checking that each byte reads back), write the header, mark blocks 0-4 with `FE`, and store the metadata CRC.
* **SAVE** of *n* bytes (*n* / 256 blocks rounded up, at least 1):
  1. Find the *n* lowest free blocks. A file of the same name keeps its blocks until step 4, so it does **not** count as free space.
  2. Write the data, padding the last block with zeros, and chain the blocks in the table (the last one gets `FF`).
  3. Write the entry: the old file's entry if there is one, otherwise the first free entry.
  4. Free the old file's chain and store the metadata CRC.
  5. Read the file back and compare it with what was written. The editor does this.

  If the power fails before step 3, the old file is intact and the new blocks are lost: the table marks them, but no entry refers to them. If it fails during steps 3-4, the metadata CRC no longer matches.
* **LOAD**: follow the chain from the first block for *length* bytes, checking that every block is in 5-127, then compare the CRC. A wrong CRC is reported, and the data read is kept.
* **ERASE**: free the chain, zero the entry, store the metadata CRC.
* **DIR**: the entries with a non-zero first byte, in directory order.

## Swapping cartridges
A program cannot read the Super Memoria from its own cartridge, because there is only one slot. The editor's way, which also suits EBASIC:
1. Copy the SMFS code, its LCD and keyboard routines, and the data to save into RAM. Everything runs from there with interrupts off.
2. Ask for the swap: "Cambia el cartucho ... SUPER MEMORIA: INTRO", with RESPUESTA to cancel.
3. Do the operation, show the result, and ask for the program's cartridge again.
4. Return only when page 80 has the same 16-bit sum as before the swap, so the program's cartridge is really back.

Hot swapping worked in one session on the owner's unit (`docs/firmware/SUPER_MEMORIA.md`). It is not known to be safe in general.
