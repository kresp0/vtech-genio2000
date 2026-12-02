# HIDDEN_FEATURES: candidates (none activated or verified on hardware)

| Candidate | Evidence | Status |
|---|---|---|
| Support for **"GA" machine-code cartridges** from the menu (besides `YE` at start-up) | `B0:11B6-11C6` | CONFIRMED in the bytes and on HW with Trivial Catala (2026-12-02); commercial GA cartridges are now verified |
| **RST 30h = restart to the menu** | `B0:0030` | CONFIRMED |
| **RAM for RST/statement hooks** (D000.., D152..) and the ISR hook pointer (`DFF5`) | `B0:0FF5`, `B7:6F32` | CONFIRMED; allows extending BASIC *from machine code* |
| **BASIC with removed statements**: 55 keywords blanked (no PEEK/POKE/CALL/USR/OUT/INP/DEF/ON/...); their handlers go to `SYNTAX ERROR` | `B7:5650..`, `B7:5822..` | CONFIRMED: **there is no route to machine code from BASIC**. The 5 commands `FORMAT LOAD SAVE DIR ERASE` and `LPRINT` do exist |
| **Storage (BASIC `LOAD/SAVE/DIR/ERASE/FORMAT`)**: messages `FORMATEAR? (S/N)`, `ERROR DE DATOS`, `MEMORIA LLENA`... | `B7:79BA-7A70`, `B7:7994`, `B7:794B`, `B7:3A86` | **HW + FW: the Super Memoria RAM cartridge, format in `SUPER_MEMORIA.md`.** Earlier reading (code only): they check `55 AA EE` at `8000-8002` and `BB 46` at `8006-8007`, **write and read back** that signature when formatting (`ld (hl),a ; cp (hl)`), directory at `8050` (16-byte entries, 0x70 at most), data at `8800` and `9000` selecting pages with `OUT (03),80/81`. This implies the connector accepts `/WR` towards the cartridge (which `hwtest` stage K probes on the EEPROM cartridge). It replaces the earlier hypothesis of an "external floppy". |
| Ports `0x02`, `0x04`, `0x05`, `0x06` written only at reset | `B0:0FB8-0FE7` | UNKNOWN (ASIC registers? for example 0x06=0x40). **HW (reads, 2026-11-10):** `IN` of 0x00-0x09 returns `FF` (3 reads; 0x04 sometimes `7F`); their function cannot be deduced from the reads |
| `IN A,(00)`/`OUT (00),A` in bank 7 (earlier reports) | do not appear in the decoded code | probably a false positive from data |
| **Key -> id dispatch** (the menu decision tree) | `B0:10E0-117E` (see `BOOT_SEQUENCE.md` "Key dispatch") | CONFIRMED (static): ids `<0x18/19/1F` -> the 25-pair bank-5 dispatcher (ids `01..17`, `19`, `1F`; id `18` absent); `18,1A-1E` -> PROGRAM menu; `20/21/22` -> BASIC/wordproc/editor; `23` -> cartridge menu; the high keys `B0..B3` normalise to ids `20..23` (`SUB 90`) |
| **CARTUCHOS ADICIONALES key** = `0xB3` (MAME keymap col 1 / row 4, port `INE` bit `0x10`) -> id `0x23` -> cartridge menu `118E` | `B0:114D-1152`, `118E-11E5` | CONFIRMED (static) + EMU (the three branches, with 32 KiB test carts) |
| Factory test modes / hidden key sequences beyond the dispatch above | the dispatch is now fully decoded; nothing else is gated on key combinations | UNKNOWN (none found) |
| Bank 5 dispatcher ids with no associated key | all 25 ids `01..17, 19, 1F` come from the low matrix keys (`DB01 < 0x20` stored as-is); the id -> physical-key table is the keymap in `KEYBOARD_INTERNALS` (tables `B0:03AD..054D`) | CONFIRMED (static); no extra id is reachable from a key |
| **`HALT` = switch off** | only `HALT` in the firmware at `B0:018B` (farewell) | **HW (by difference, 2026-11-10):** executing `HALT` in a cartridge switches the unit off even if bit 0 of 0x12 is not written and the ISR is healthy. A "hidden function" in reverse: an instruction that cannot be used. PROBABLE |
| **ISR hooks** (`DFF4/DFF5`) | `B0:018E` | HW: `DFF5` can be replaced by an own routine in RAM (the firmware ISR still provides keyboard, LCD and the `DB28/29` counter); used by `hwtest` to measure the IRQ (46.76 Hz). CONFIRMED |

Rule applied: no "unreachable" code is declared a hidden function without a reference plus an activation condition.
