# UNRESOLVED_QUESTIONS (prioritised)

## Software / analysis
| ID | Question | What is missing |
|---|---|---|
| Q1 | Banks 1 and 4: **format solved** (T-D1a) and content classified by topic (DATA_FORMATS). Pending (T-D1b): which activity/key uses each group (in the 51 MAME traces selector 03 never took the values 1 or 2: the bank 1 questions and bank 2 were not exercised). Bank 2 and bank 3: own format, not deciphered; bank 6 = code | Compare with MAME screens per activity (SYNONYMS, ANTONYMS, PLURALS...); locate the readers of banks 2/3/6 with `exec_trace.lua` (`OUT (03)` = 02/03/06) |
| Q2 | Complete map of the BASIC RAM variables (D0xx-D3xx) and of the activity ones (DBxx/DDxx) | access-driven analysis; compare with MAME RAM dumps in different states |
| Q3 | Dispatch table of numeric functions (`B7:5608`/`58A5`) and handlers of `SGN...MID$`, operators | trace the evaluation of each function in MAME (`PRINT SGN(...)`, etc.) to fix the token->address map |
| Q4 | Representation of tokenised lines, variables, strings, arrays; memory and precision limits | RAM dumps with example programs; read `B7:5B49 (NEW)`, `5BF6...`, `6BC6 (DELETE)` |
| Q5 | `LOAD/SAVE/DIR/ERASE/FORMAT/LPRINT`: which device they use. **CLUE (PROBABLE, code reading)**: a cartridge with RAM; `7:79BA` requires the signature `55 AA EE` at `8000` (+`BB 46` at `8006`), writes and reads back `8000-8002`, directory at `8050` (16-byte entries, up to 112) and data at `8800`/`9000` with `OUT (03),80/81`. **Answered**: the Super Memoria RAM cartridge; its format is in `SUPER_MEMORIA.md` (FW, checksum checked on a real cartridge, HW). `LPRINT` is not covered | - |
| Q6 | Control codes of `lcd_putc` (`3572/351D/3528/34E8`) and scrolling | disassemble and EMU tests with CHR$ |
| Q7 | **Answered (CONFIRMED, static decode):** `0098` (123D) = sound-melody play; `004D` (3767) = key read (returns A=key code, A=FF if none); `004A` (375B) = key-scan reset (`DB5C=0`, `DB00=C0`). See FIRMWARE_API.md | - |
| Q8 | Keyboard debounce/repeat/combinations (`DB04-DB06`, `02DA...03xx`) | analysis of 0x0211-0x03AC |
| Q9 | **Answered (CONFIRMED, static decode):** bank 5 dispatcher is the `CP`/`JP` chain at `b5:0000-0086` over `DB23` (**25 pairs**: ids `01..17`, `19`, `1F`; id `18` absent); an unmatched id -> `JP 0030` (window 0). The `JP` targets (window `4087`-`79BD`) are the activity handler code within bank 5. See FUNCTION_CATALOG.md | remaining: which of the 39+ physical keys maps to which activity id (needs MAME per-key trace) |
| Q10 | Anomaly row 1 col 0 of the DDRAM map (`A8`): **backed by the DDRAM table and EMU (E14)** — the cell at row 1, col 0 reads `A8` rather than the expected `20`. Kept as an open anomaly (root cause unknown: display-controller quirk vs buffer mapping) | confirm on HW with the existing LCD test ROM to rule out an EMU-only artefact |
| Q11 | **Answered (CONFIRMED, static decode):** two length conventions coexist. `007D` `putn` takes `B` = exact number of characters to print (clipped to `20-col`). `007A` `puts` and `00AD-00B6` / `00C8` take a length-prefixed string whose prefix byte = `len+1`, so they print `prefix-1` characters. They are different, deliberate conventions, not a bug | - |
| Q12 | Regions of code not reached (about 50 % of the "expectable" code in 5/6/7) | more MAME scenarios (all activities with all answers; full calculator; editor; printing) |
| Q13 | First key lost when entering BASIC (EMU) | read the BASIC entry routine at 7:6EDF... and compare with HW |
| Q14 | Identical tails between banks in unit 1 (2=5: 1,095 B; 0=1: 401 B): **absent in unit 2**, so padding of that production run (PROBABLE) | close after decoding banks 2/3 of both units |
| Q15 | Which of the two revisions is the later one? What changes in banks 2 and 3? | chip labels/dates; decode 2 and 3 |

## Hardware (experiments on the real unit)
**Partly executed on 2026-11-10 (HW_RESULTS_20261110): E2 and E6-clock done, E4 partial, E1 partial (no `/WR` signal on the EEPROM); IRQ (E6) measured: 46.76 Hz (batch 2); `HALT` switches the unit off. E3/GA, F (matrix) and the photographs of G pending.** Originally prepared: `tools/hwtest/`, a cartridge + receiver that cover E2, E3 (GA variant), E4 partial, E1 partial (does /WR arrive? stage K), E6 and the LCD/keyboard/port 03 questions below; see `tools/hwtest/README.md`. E1, full E4, E5 and E7 remain outside.

| ID | Experiment | Reason |
|---|---|---|
| E1 | Cartridge with RAM at 8000-BFFF: write and read back | decides whether a cartridge with RAM/own latch is feasible (`/WR`). **Answered (HW, 2026-11-13)**: writes reach the Super Memoria RAM cartridge (`examples/supermem-test`, `SUPER_MEMORIA.md`). The stage K probe saw no write cycle on the EEPROM because that board's `/WE` is not connected |
| E2 | Read port 0x00 (`IN` only) and 0x02-0x06 (read only) | confirm they are not readable / what is there. **DONE (HW 2026-11-10)**: 00-09 give FF; 0x11/0x12 repeat every 0x20. |
| E3 | Cartridge signatures `47 41` and `11` in the menu | **Partial (HW, 2026-12-02):** original GA cartridge Trivial Catala works through CARTUCHOS ADICIONALES; physical testing of the 11 data-cartridge format remains pending |
| E4 | Pages 2-7 of a cartridge | **Partial (HW, 2026-12-02):** four distinct 16 KiB banks verified, mirrored across selectors 80-8F on Trivial Catala. Eight distinct pages and maximum capacity remain unverified |
| E5 | Self-starting cartridge without `CALL 05CF` | confirm that the LCD stays uninitialised on HW as in EMU |
| E6 | CPU and IRQ frequency (T7) | **DONE (HW 2026-11-10)**: CPU about 6.10-6.13 MHz, IRQ 46.76 Hz |
| E7 | RX through the printer port (read 0x10/0x11) | **DONE (HW 2026-11-13)**: BUSY (0x11 bit 5, inverted) receives a soft UART from a USB-serial adapter at 2400-76800 baud reliably and 115200-128000 with a recording receiver (`examples/pc-link`, `docs/hardware/PRINTER_PORT.md`). Open: the electrical side of BUSY and the other status lines |
| E8 | Press key combinations at start-up ("service mode" style) after the Q8/Q9 analysis | hidden functions |

## New questions (2026-12-02)

- Full hardware decoding of port 01 cartridge selectors.
- Does port 00 also support cartridge mapping?
- Is cartridge mirroring entirely determined by external ROM wiring?
- Maximum physical cartridge ROM capacity.
- Physical validation of the 11 signature.

See [HW_RESULTS_20261202](HW_RESULTS_20261202.md).
