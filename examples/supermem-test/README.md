# supermem-test: a test cartridge for the Super Memoria (VTech Genio 2000)

A 16 KiB cartridge for the Genio 2000 (Z80 at about 6.13 MHz). It tests the **"Super Memoria PC 2000 & Genio 2000"** RAM cartridge and keeps whatever is stored on it. The goal is to learn what SAVE/LOAD for programs such as the text editor or EBASIC can rely on. When the cartridge starts (autostart `55 AA 59 45`), it copies itself to the internal RAM and asks you to **swap cartridges while the unit stays on**. From then on it runs from RAM, with interrupts off, and probes the Super Memoria:

1. **Read only**: shows the signature at `8000` (the firmware's BASIC treats `55 AA EE` there and `BB 46` at `8006` as a formatted cartridge) and a CRC-16 of each page (`80`, `81`, `83`).
2. **Dump to the PC** (optional): sends all three pages over the serial port (printer DATA0, 57600 8N1) as text lines with a CRC for each line. `supermem.py` rebuilds them into `.bin` files. Do this first if the cartridge holds anything you want to keep.
3. **Does a write reach the cartridge?** It reads the byte at `81:BFFF`, writes its complement, reads it back and writes the original back.
4. **Address lines and page bits**: for each window line A0-A13, and for the page pairs 80/81, 80/83 and 81/83, it writes `5A` and `A5` to the two addresses, checks whether they reach the same cell, and puts both bytes back. The size it reports is 16 KiB times the number of distinct pages.
5. **Every cell of every distinct page**: each byte *x* is overwritten with ~*x*, checked, then written back as *x* and checked again.
6. **Contents unchanged**: the CRCs of step 1 are computed again and compared.
7. **Hot swap**: you take the Super Memoria out, put it back in, and the program compares the CRCs again. Press REPETIR to do it again.
8. **Back to the test cartridge**: you put the test cartridge back. If its header and CRC match the copy taken at start-up, the program jumps into code in the cartridge ROM ("Running from ROM: OK"). Step 8 is the round trip a SAVE routine in a cartridge program would make.

Each test asks first (INTRO = yes, N = no), and you can skip any of them. A summary screen ends the run, and REPETIR starts it again. Holding OFF for about 1.2 s switches the unit off while the program waits for a key.

![MAME snapshots](screens_mame.png)

*MAME, with the Lua model of the Super Memoria described below: start screen, signature and CRCs, dump in progress, write probe, address lines and pages, cell test, back in the ROM, summary.*

**Machines.** The code is written for the Genio 2000. It will most likely also run on the Genius 4000, Genius LEADER 4000 Quadro, Genius LEADER 4004 Quadro L and PreComputer Power Pad, but it has not been tried on them, and their keys have other legends. Whether a Super Memoria (or another model's RAM cartridge) is decoded the same way on those machines is unknown.

## What it is meant to answer
| Question | Where the answer appears |
|---|---|
| Does the system generate `/WR` towards the cartridge, so a RAM cartridge works? (experiment E1 in [`docs/firmware/UNRESOLVED_QUESTIONS.md`](../../docs/firmware/UNRESOLVED_QUESTIONS.md)) | step 3: `Writes work.` / `NO WRITE seen.` |
| Which bit of the port 0x03 selector picks the second 16 KiB of the SRAM? The firmware uses `OUT (03),80/81` for this cartridge (FW, code reading only), but on the RevD EEPROM board only bit 1 moves A14 (HW). | step 4: `80=81?`, `80=83?`, `81=83?`, size |
| Are all 32 KiB of the Sharp LH52256 usable, and is every bit good? | steps 4 and 5 |
| Do the tests, a hot swap and the trip back to the program cartridge leave the stored data alone? | steps 6, 7 and 8, summary `Kept/Swap/ROM` |
| Does the battery keep the data while the cartridge is out of the unit? | compare the CRCs of step 1 (or the dumps) between two sessions |

## Hardware
* The Super Memoria in the photos ([`photos/cartridge/`](../../photos/cartridge/)) has one **Sharp LH52256AN-70LL** (32 K x 8 static RAM, 70 ns) and a battery holder in the lid. The battery holder is wired to the board's POWER pads, which also carry a diode and a capacitor. The parts were identified from their markings only; the circuit was not traced.
* Serial output: USB-serial adapter **RXD to DB25 pin 2** (DATA0) and GND to pins 18-25. The program only transmits, so leave the adapter's TXD **unconnected**. Connected to BUSY (pin 11), as [`pc-link`](../pc-link/) wires it, it can keep the unit powered when it should be off (see Status). Without a cable it works the same way, and the log simply goes nowhere.

## Running it on the unit
1. Burn `supermem_gl2000_mirrored_AT28C256_32K.bin` to an AT28C256 and insert it. Start the PC side first:
   ```bash
   python3 supermem.py /dev/ttyUSB0
   ```
2. Switch on. When the screen says *Swap: insert SUPER MEMORIA*, take the test cartridge out and push the Super Memoria in, firmly and in one movement. Then press INTRO.
3. Answer INTRO to "Send the 3 pages to the PC". With pages 80, 81 and 83 this takes about 30 s. `supermem.py` prints `page 80: 512/512 lines, CRC xxxx ok` for each page and writes `page_80.bin`, `page_81.bin`, `page_83.bin` and `supermem_80_81_32K.bin` to a new `supermem_<date>/` folder, together with `log.txt`, the whole session.
4. Go on through the tests. Write down the summary screen, or keep `log.txt`.

Reading a saved capture works too: `python3 supermem.py --file capture.txt --out DIR`.

### Serial format
Every line the LCD shows is also sent as `# text`. Results go in `R` lines: `R romcrc`, `R head` (the first 16 bytes), `R lines <alias mask> <error mask>`, `R page 80 81 Y|N|?`, and `R summary` with six characters (writes, cells, number of pages, kept, swap, ROM; `Y`, `N`, `-` = not run, `?` = odd answer). The dump is `D pp aaaa <32 bytes in hex> cccc` and, after each page, `E pp cccc`. All CRCs are CRC-16/CCITT (polynomial 1021, initial value FFFF) and are printed in hex, like every number on the screen.

## How it works
* **Loader** (`8000-803A` of the ROM): `DI`, stack at `DFF0`, copies the program from ROM offset `0100` to `C000` (3.4 KiB), and jumps there. Only `rom_back` stays in the ROM, and it runs only after step 8 has checked that the test cartridge is back. Once the program is in RAM, nothing reads `8000-BFFF` while you swap cartridges: the program sits in its key loop, which touches only ports 0x10 and 0x11. Port 0x03 stays at `80`.
* **No firmware**: interrupts stay off the whole time, and the program has its own LCD driver (gl4000 DDRAM map, a fixed wait of about 85 us after each write), keyboard scan and OFF handling. RAM use: code `C000-CD78`, variables up to `CE31`, CRC tables built at start-up in `D000-D1FF`, stack below `DFF0`. Nothing is written from `DB00` up except the stack. That area holds the firmware's variables, and the RAM keeps its contents through a short power-off.
* **Keyboard**: the program selects only columns 1-7. Column 0 (AYUDA, PAUSA) would pull DATA0 low, and that would show up as garbage on the serial line. Every key the program uses (INTRO, N, REPETIR, OFF) is in columns 1-7.
* **Serial**: `gen_serial.py` writes `out/serial.s`, an unrolled transmitter that writes the same ports in the same order as the transmitters tested on the unit (`OUT (10h)`, then `OUT (11h),FFh` after every bit). It asserts that every bit edge is within 3 T-states of its ideal time at 6,131,790 Hz. At 57600 baud a bit is 106.45 T and the edges fall at 0, 106, 213, 319, 426, 532, 639, 745, 852 and 958 T. `make BAUD=9600` builds a slower version, and `supermem.py --baud 9600` reads it.
* **Writes that keep the data**: every write is followed by a write that puts back the byte read just before, and the restore is checked. The program never writes a pattern across a whole page. If the unit loses power during a test, at most one byte (steps 3 and 5) or two bytes (step 4) are left changed. A cell with a stuck bit is "restored" to the value it reads, which may differ from what was stored.

## Building and testing
```bash
make                  # out/, supermem_gl2000_16K.bin and supermem_gl2000_mirrored_AT28C256_32K.bin
make test             # every tests/t*.txt in headless MAME (about 5 s)
tests/sheet.sh        # screens_mame.png
```
Needs `sdasz80`/`sdldz80` (SDCC 4.5), Python 3 (PIL for the sheet) and MAME with the `genio2000` driver (`docs/DEVELOPING.md`): set `GENIO_MAME` to its binary and `GENIO_ROMPATH` to your own ROMs. The build does not use VGLDK. `mkcart.py` checks that the RAM program and its variables end below the CRC tables, and that the loader fits in `8000-80FF`.

MAME emulates neither the Super Memoria nor the printer port, so `tests/drive.lua` models them:
* **Super Memoria**: 32 KiB of SRAM behind read and write taps on `8000-BFFF`, which apply only while port 0x03 has bit 7 set. By default the SRAM half follows bit 0 of the selector (`SM_A14=bit1` makes it follow bit 1). Its contents are pseudo-random with the BASIC signature, or `SM_INIT=blank|<file>`. The `cart rom|none|sm` script command swaps what the slot answers. An empty slot reads `FF`.
* **Faults**: `SM_FAULT=nowr` (writes are lost), `stuck` (bit 3 of `80:9234` reads 1), `a13` (the two 8 KiB halves of the window are the same cells).
* **Serial receiver**: decodes the writes to DATA0 as 8N1 into `out/<test>/serial.txt`.

| Test | Model | Checks |
|---|---|---|
| `t01_full` | default | the whole flow with every step; then `supermem.py` decodes the capture: dump = model SRAM, SRAM unchanged at the end, 0 framing errors |
| `t02_a14bit1` | `SM_A14=bit1` | `80=81? Y`, `80=83? N`, cells on pages 80 and 83, SRAM unchanged |
| `t03_nowrite` | `SM_FAULT=nowr` | `NO WRITE seen.`, the write tests stop |
| `t04_stuck` | `SM_FAULT=stuck` | `80 bad 0001 @9234` |
| `t05_a13` | `SM_FAULT=a13` | `A 2000 0000` (A13 alias) |
| `t06_nocart` | empty slot, then the test cartridge left in | `Sig FFFFFF FFFF none`, `Same byte: no cart?`, `This is still the test cartridge`, OFF held 2 s requests the power-off |

## Status
**Verified in MAME (EMU):** the build is reproducible (rebuilt from scratch, same SHA-256). The ROM uses 3,705 of 16,384 bytes. The six tests above pass, and the 125 KB of serial output decode with no framing error. No 64-byte window of the image matches the firmware.

**Run on the unit (HW, owner's Genio 2000 and Super Memoria, 2026-11-13), one session:** all eight steps passed, with summary `R summary YY2YYY`:
* The cartridge was formatted (`55 AA EE` at 8000, `BB 46` at 8006). The dump of pages 80, 81 and 83 arrived complete at 57600 baud (1536 lines, every line and page CRC good). The dump stays with the owner and is not published.
* **Writes reach the cartridge** (`/WR` is on the connector and the system drives it): experiment E1 is answered for this cartridge.
* **Bit 0 of the port 0x03 selector picks the 16 KiB half of the SRAM**: 80 ≠ 81, 83 = 81, so 32 KiB as two pages, 80 and 81, as the firmware uses them. On the RevD EEPROM board it is bit 1 instead, so the line that bit 0 drives on the connector is not the one that board takes for A14.
* A0-A13 decoded, every cell of pages 80 and 81 good, contents unchanged by the tests, unchanged by one hot swap (out and back in with the unit on), and the program went back to running from the test cartridge after the second swap.

Caveats and risks:
* **Swapping cartridges with the unit on** worked in this one session: four swaps, no reset, contents unchanged. A single session is not proof that it is always safe. A slow or crooked insertion may still reset the unit or corrupt a byte, so dump anything valuable first.
* **Battery retention**: not measured yet. Compare the CRCs of step 1 with those of an earlier session after the cartridge has spent some time out of the unit.
* **An empty slot** reads `FF` in the model. The real open bus may read something else, so `Same byte: no cart?` may not appear on the unit. The CRC comparison with the test cartridge (`This is still the test cartridge`) does not depend on that.
* **LCD timing**: about 85 us after each write, with no busy-flag read, like the other cartridges that were tested on the unit.
* **The serial cable can keep the unit powered.** On the first try on the unit, the screen showed only two rows and the unit hung, even without a cartridge. Neither ON nor removing the batteries helped; only unplugging the USB-serial adapter did (HW, owner's unit). The most likely cause is that the adapter powered the Genio through the printer port, so the unit never got a clean power-on reset. This program only transmits, so wire **only RXD (pin 2) and GND**, plug the adapter in after the Genio is on, and unplug it before switching the unit off and on again. The build also stopped writing to the firmware's variables (`DB00` and up): the CRC tables used to sit at `DC00-DDFF`. That change does not explain the hang.
* **OFF** is read only while the program waits for a key. During the 30-s dump and the cell test it is not read.
* No undocumented opcodes. No `HALT` except in the verified power-off sequence (`OUT (12h),01h; HALT`). Ports written: 0x03 (80, 81, 83 only), 0x0A/0x0B, 0x10, 0x11 (FF, as the tested transmitters do), and 0x12 only to switch off.

## Licence
Code (`src/`, `gen_serial.py`, `mkcart.py`, `supermem.py`, `tests/`): 0BSD. This README: CC0 1.0. It does not use VGLDK.
