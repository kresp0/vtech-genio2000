# FINAL_REPORT (partial, honest): answers to the 11 questions

1. **Internal operation**: Z80 + 8 banks of 16 KiB ROM (bank 0 fixed; windows 4000 and 8000 switched through ports 01/03) + 8 KiB RAM; HD44780 4x20 LCD refreshed by the ISR from a RAM buffer; 8x(8+5) matrix keyboard scanned by the ISR; cartridges in the 8000 window (HW), and the 4000 window (commercial ROM analysis + EMU). See FIRMWARE_OVERVIEW. *Partial*: clock about 6.1 MHz and IRQ 46.76 Hz measured on HW (HW_RESULTS_20261110); the physical source of the IRQ and the function of ports 02/04/05/06 are still unknown (`IN` returns the floating bus).
2. **What each region does**: ROM_MAP (banks 0, 5, 6, 7 with a clear role; 1 and 4 = question and word databases already extracted; 2 and 3 not deciphered). 36 % of the ROM is disassembled and verified.
3. **Start-up and execution**: BOOT_SEQUENCE (complete up to the key wait). Program execution: bank 5 dispatcher, bank 6 editor/calculator, bank 7 BASIC.
4. **Display, keyboard, cartridges**: LCD_INTERNALS, KEYBOARD_INTERNALS, CARTRIDGE_INTERFACE (signatures `YE`, `GA`, `11` shown in the bytes; `YE` tested in EMU and on HW with `hwtest`; `GA` now tested on HW with Trivial Catala; `11` remains untested on HW).
5. **BASIC**: BASIC_INTERNALS/TOKENS (tables resolved; no PEEK/POKE/CALL/USR; 55 words removed). *Missing*: data format and functions.
6. **Reusable routines**: FIRMWARE_API (74 entry points; about 25 identified; example verified in EMU). Key reading and sound are still to be documented.
7. **Maximum demonstrable expansion**: **64 KiB verified (HW, Trivial Catala, 2026-12-02)**: four distinct 16 KiB banks. 128 KiB remains PROBABLE from the connector pinout (A0-A16). Earlier measurements on the 32 KiB EEPROM board found only selector bit 1 changing the content (HW_RESULTS_20261110). Maximum capacity remains unresolved (E4). RAM in the cartridge: the Super Memoria works, writes included (HW, `SUPER_MEMORIA.md`).
8. **Cartridge with Wi-Fi**: CARTRIDGE_DEVELOPMENT; the path with the most evidence is loader ROM + 8 KiB internal RAM + link through the printer port (E); dual-port SRAM (D) is feasible but needs E1.
9. **Undocumented functions** (and now two ROM revisions: ROM_REVISIONS; BASIC storage points to a cartridge with RAM): HIDDEN_FEATURES (`GA` signature, RST 30h, RAM hooks, non-volatile storage support). No factory mode found (not explored in depth).
10. **Improvements for MAME**: MAME_VALIDATION: commercial cartridge mapping through port 01 and ROM mirroring corrected in genio2000-dev (af6cb5ea); other outstanding differences remain.
11. **Missing / experiments**: UNRESOLVED_QUESTIONS (15 software questions, 8 hardware experiments: E1, E2, E6 and E7 answered; E3 and E4 partially answered; see the current question table for remaining work).

## Commercial cartridge update (2026-12-02)

Four distinct 16 KiB ROM banks have been verified on hardware
using Trivial Catala. Port 01 cartridge mapping has been
identified by reverse engineering and validated in MAME.

See [HW_RESULTS_20261202](HW_RESULTS_20261202.md).
