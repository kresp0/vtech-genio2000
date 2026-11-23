# FIRMWARE_API: reusable routines (bank 0)

## Overview

The firmware's stable external surface is a jump table in **bank 0** (always
visible, no bank switch needed): **74 contiguous 3-byte `JP` thunks** at
`B0:003B-0118` (222 bytes). The entry for id `N` is the 3-byte `JP` located
at bank-0 address `N` itself, so the API is invoked as a plain **`CALL N`**
from any window. **All 74 targets are in bank 0** (CONFIRMED: every opcode is
`C3`; `test_api_jump_table` in `tools/analysis-tests/test_findings.py` checks
all 74 opcodes and two targets). The entries are thunks, so they stay stable
even if the internal code they jump to is revised (the two known unit
revisions differ by one byte elsewhere, not in this table — see
[ROM_REVISIONS.md](ROM_REVISIONS.md)).

**Calling convention (PROBABLE, from the code pattern):** the routines
preserve the registers they use (`PUSH AF/BC/DE/HL` on entry, `POP` on
exit), return in `A` and/or the carry flag, and take **no stack parameters**.
Where a routine clobbers a register the convention would not cover, the
table below says so explicitly.

**Register convention for the cursor (CONFIRMED in the bytes).** The cursor
position is carried in **`D`=column, `E`=row** at every level. The persistent
cursor is `DCF4` (col) / `DCF5` (row). Public API: `006B` returns `D`=col,
`E`=row; `006E` takes `D`=col, `E`=row and writes `DCF4=D`, `DCF5=E` (bytes
`LD A,D; LD (DCF4),A; LD A,E; LD (DCF5),A`; the MAME trace `ld d,#3; ld
e,#1; call 006E` → `dcf4=03 dcf5=01` matches). `D`=col/`E`=row is the same
pair everywhere; there is no second convention to reconcile.

**Display buffer (CONFIRMED).** The firmware keeps a shadow buffer at
`DCA0-DCEF`: **4 rows × 20 columns, stride 20** (`0x14` is **20 decimal**;
the buffer address of (col,row) is `DCA0 + row*20 + col`, computed by the
internal helper `3528`). `DCF0-DCF3` are the per-row dirty flags the ISR
flushes; `DCF7` is a **command-mode selector** for the ISR (not a refresh
gate): `DCF7=0` → the ISR sends the display-control command `0x0C`
(0065's effect), `DCF7≠0` → it sends the DDRAM cursor-position command plus
cursor-on (blink per `DCF6`). Details in [LCD_INTERNALS.md](LCD_INTERNALS.md).
Bounds helper `351D` rejects `col ≥ 20` or `row ≥ 4`.

**Evidence labels.** Each row is labelled: **CONFIRMED** = static (bytes/flow
read from the ROM); **EMU** = verified in MAME (never on hardware);
**PROBABLE** = consistent with all evidence but not directly observed;
**UNKNOWN** = not determined. Machine behaviour (ports, timing) that is only
known from MAME is always labelled EMU, per the repo's rules.

The names below are **proposals** (the ROM has no symbols); keep the
`lcd_*` / `kbd_*` / `snd_*` prefix convention.

## Complete API reference (74 entries, ascending)

The 74 entries are listed in ascending order of entry id (the address that
is `CALL`ed). The `Group` column classifies each entry; the two shared-body
families (`00A1-00AA` → body `06D3`, `00AD-00B6` → body `06FE`) appear as
separate rows, one per entry.

| Entry | Target | Group | Name | Input → Output | Evidence (code) | Conf. |
|---|---|---|---|---|---|---|
| 003B | 36EE | LCD | `fw_flag58_set` | `DB58=1; EI`. Arms the tick-overflow compare `3720` used during key waits | `LD A,1; LD (DB58),A; EI` | CONFIRMED (effect); purpose PROBABLE |
| 003E | 36F7 | LCD | `fw_flag58_clr` | `DB58=0` (disarms the same compare) | `XOR A; LD (DB58),A` | CONFIRMED (effect); purpose PROBABLE |
| 0041 | 36FE | Flags/state | `key_state_save` | saves the key-scan state: `DB58→DB5B`, `DB56:57→DB59:5A`; all registers preserved | `PUSH AF/HL; LD A,(DB58); LD (DB5B),A; LD HL,(DB56); LD (DB59),HL; POP` | CONFIRMED (static); purpose UNKNOWN (paired with 0044) |
| 0044 | 370F | Flags/state | `key_state_restore` | restores the key-scan state: `DB58←DB5B`, `DB56:57←DB59:5A` (called at every 004D exit) | mirror of 0041 | CONFIRMED (static); purpose UNKNOWN |
| 0047 | 36D9 | Flags/state | `pos3x_store` | `DB56:57 ← 3×HL` (16-bit: `HL←2×HL` via `SLA H; SLA L; A=0; ADC A,H; H=A`, then `ADD HL,DE` with the saved original in DE — i.e. `2×HL+HL`); **all caller registers preserved** (HL is pushed twice) | `PUSH AF/DE/HL/HL; SLA H; SLA L; LD A,0; ADC A,H; LD H,A; POP DE; ADD HL,DE; LD (DB56),HL; POP HL/DE/AF` | CONFIRMED (static); purpose UNKNOWN |
| 004A | 375B | Keyboard | `kbd_scan_reset` | `DB5C=0` (release the key latch), `DB00=C0` (force idle) — clears a pending key and arms the scan | `PUSH AF; XOR A; LD (DB5C),A; LD A,C0; LD (DB00),A; POP AF` | CONFIRMED (effect); purpose PROBABLE |
| 004D | 3767 | Keyboard | `kbd_read` | **blocking key read with round-trip**: input `A` = mode/expected char. Fast path: `A=0` **or** the latch `DB5C` is already set → returns immediately with `A` = the input `A`. Otherwise it stores `DB56/57←(H,C)` (**clobbers the caller's `H`**; this is also the overflow limit for 3720), arms 003B (tick-overflow compare), then waits for a key (0053): `A=FF` (timeout) → exit; the key is classified by 0113 — `C=1` (control key, `B0-B3`, `≥B8`) → **soft reset** via `3C11` (`DB00=D0; JP 0030`); keys `B5/B6/B7` → exit without latching; if the repeat flag `DB5D` is set, re-waits; else latches (`DB00=D0`, `DB5C=1`). On exit, `A` is always the **input** `A` (not the key); the key itself was consumed internally. `C` clobbered | `PUSH BC/HL; LD C,A; fast path...; CALL 37D1; ...; CALL 37BF; JP C,3C11; ...; 37AB: CALL 370F; LD A,C; POP HL/BC; RET` | CONFIRMED (static); heavily used by the firmware's own menu/answer paths; EMU: E14 (used by the menu) |
| 0050 | 37B2 | Keyboard | `kbd_read_n` | waits for `A` keypresses: loop `A`× `LD A,#32; CALL 004D` (each iteration blocks in 0053); `A` preserved | `PUSH AF/BC; LD B,A; loop: LD A,#32; CALL 004D; DJNZ; POP` | CONFIRMED (static); the mode byte 0x32 is ROM data (UNKNOWN semantics) |
| 0053 | 37D1 | Keyboard | `kbd_wait` | **blocking**: `EI`, then polls until a key is present (`DB00==D0`): marks it consumed (`DB00=C0`), clears the latch (`DB5C=0`), returns the key in `A` (`A=DB01`). If the text-mode flag `DB58` is set, a "too long" overflow (3720) aborts with `A=FF` | `EI; poll: CALL 3720; JR NC,re-poll; LD A,FF; RET / LD A,C0; LD (DB00),A; LD A,(DB01); RET` | CONFIRMED (static); all registers preserved |
| 0056 | 38A6 | Strings/fmt | `fmt_render` | `HL`→length-prefixed string; saves the cursor (`DB65/66`), copies `len` bytes into `DC00` (padding with the fill char `DB67`), sets the fetch pointers (00F5), then renders each character through 0116 with the `DB6A` hook; the per-character dispatch (38F0) handles the escape codes F1/F0/F5/FC/F8/F9/FF/FA/FD, B5/B6/B7, and 20→fill char; ends with 007D (putn) | `CALL 006B; DB65←D; DB66←E; ... LDIR into DC00; ... per-char: CALL 0116; CALL 383D (the hook wrapper: CALL (DB6A); RET C; CALL 0113; JP C,3C11)` | CONFIRMED (static); the escape map is ROM data (PROBABLE per escape) |
| 0059 | 3A3D | Strings/fmt | `hook_install_default` (thunk) | installs the default hook: `CALL 3896` (00F2) then `RET` | `CALL 3896; RET` | CONFIRMED (static) |
| 005C | 3A41 | Strings/fmt | `hook_install_special_keys` | installs the hook `JP 3A4A` (fixed address, **not** caller-provided): the body beeps tone 5 and returns `C=1` (skip) for FA/FD/B5/B6/B7; for any other key it returns the 0113 classify carry, so a control key propagates `C=1` (and the `383D` wrapper then soft-resets) without a beep | `PUSH HL; LD HL,#3A4A; CALL 3892; POP HL; RET` | CONFIRMED (static) |
| 005F | 3A6C | Strings/fmt | `fmt_fillchar_set` | `A` → `DB67` (the fill character used by 0056/0116 padding) | `LD (DB67),A` | CONFIRMED (static) |
| 0062 | 34F1 | LCD | `lcd_cursor_on` | `DCF7=1`: the ISR then sends the DDRAM cursor-position command with cursor on | `LD A,1; LD (DCF7),A` | CONFIRMED (effect); purpose PROBABLE |
| 0065 | 34F9 | LCD | `lcd_cursor_off` | `DCF7=0`: the ISR sends display-control `0x0C` (display on, cursor off) | `XOR A; LD (DCF7),A` | CONFIRMED (effect); purpose PROBABLE |
| 0068 | 3500 | LCD | `lcd_home` | cursor to (0,0) | `LD D,0; LD E,D; CALL 006E` | CONFIRMED |
| 006B | 3548 | LCD | `lcd_get_cursor` | → `D`=col (from `DCF4`), `E`=row (from `DCF5`) | `LD A,(DCF5); LD E,A; LD A,(DCF4); LD D,A` | CONFIRMED |
| 006E | 3553 | LCD | `lcd_set_cursor` | `D`=col, `E`=row → writes `DCF4=D`, `DCF5=E` | `LD A,D; LD (DCF4),A; LD A,E; LD (DCF5),A` | CONFIRMED; EMU: E14 s2 (`ld d,#3; ld e,#1; call 006E` → `dcf4=03 dcf5=01`) |
| 0071 | 355E | LCD | `lcd_cursor_right` | col `+= 1` (get; `INC D`; set; no wrap, no bounds check) | `CALL 006B; INC D; CALL 006E` | CONFIRMED |
| 0074 | 3568 | LCD | `lcd_cursor_left` | col `-= 1` (no wrap, no bounds check) | `CALL 006B; DEC D; CALL 006E` | CONFIRMED |
| 0077 | 3572 | LCD | `lcd_putc` | `A`=character, `D`=col, `E`=row; writes the character into the buffer at (col,row); **does not advance the cursor**; out of bounds → no-op; returns the character in `A`; `B` clobbered | `LD B,A; CALL 351D; JR C,exit; PUSH HL; CALL 3528; LD (HL),B; POP HL; CALL 34E8; LD A,B` | CONFIRMED (static); EMU: E14 s3 |
| 007A | 35AE | LCD | `lcd_puts` | `HL`→length-prefixed string (prefix byte = number of characters + 1); prints `prefix-1` characters via 007D at the current `D`/`E`; cursor unchanged, `HL` restored | `PUSH BC; LD B,(HL); DEC B; INC HL; CALL 007D; DEC HL; POP BC; RET` | CONFIRMED (static); EMU: E14 s7/s9 |
| 007D | 3585 | LCD | `lcd_putn` | `HL`=text, `B`=number of characters, `D`=col, `E`=row; `B=0` or out of bounds → no-op; clipped to `B=min(B, 20−D)` (the `LD A,#14` at 3591 is the **20-column buffer width**, not a 14-column display); no wrap, no cursor advance; `DI`/`EI` around the `LDIR`; `B`/`C` clobbered, `HL` restored | `LD A,B; AND A; JR Z,no; CALL 351D; JR C,no; LD A,#14; SUB D; CP B; JR NC,keep; LD B,A; ... LDIR` | CONFIRMED (static); clip verified in EMU (E14 s8: D=5, B=20 → 15 bytes) |
| 0080 | 35B8 | LCD | `lcd_putc_advance` | `A`=character; prints at the current cursor, then advances the cursor one column right; `D`/`E` preserved | `PUSH DE; CALL 006B; CALL 0077; CALL 0071; POP DE` | CONFIRMED (static) |
| 0083 | 35C4 | LCD | `lcd_puts_skip` | `HL`→length-prefixed string; prints `prefix−1` characters via the putn clip (007D) at the current cursor, then sets the cursor col to `col + (prefix−1)` (row unchanged) | `PUSH AF/BC/DE; CALL 3548 (get cursor); CALL 35AE (007A puts); LD B,(HL); DEC B; ADD A,D; LD D,A; CALL 3553 (set cursor); POP` | CONFIRMED (static) |
| 0086 | 3603 | LCD | `lcd_print_fields` | `HL`→length-prefixed string, `A`=mode; for each of `prefix−1` characters: print it (007A with a 1-char string), then a **blocking key read** (004D with the mode), then fill the remainder of the row with spaces (00EC) — a guided field-by-field input helper | `PUSH AF/BC; LD B,(HL); DEC B; LD C,A; loop: LD A,#0F; CALL 007A; CALL 004D; INC HL; CALL 00EC; DEC HL; CALL 004D; DEC C; JR NZ` | CONFIRMED (static); the exact UX semantics (what the key reads do) are UNKNOWN — it blocks, that is certain |
| 0089 | 35D9 | LCD | `lcd_getc_at` | `D`=col, `E`=row → `A` = buffer character at (col,row) | `PUSH HL; CALL 3528; LD A,(HL); POP HL` | CONFIRMED (static) |
| 008C | 35EF | LCD | `lcd_clear_row` | clears row `E` (col 0) to 0x20 (spaces, 20 bytes) and marks the row dirty | `PUSH DE/HL; LD D,0; CALL 3528; PUSH BC; LD B,0x14(20); CALL 34E0; POP BC; CALL 34E8; POP HL/DE` | CONFIRMED (static); EMU: E14 s6 |
| 008F | 3509 | LCD | `lcd_buf_fill` | fills the whole buffer `DCA0-DCEF` (0x50 = 80 bytes) with 0x20 (under `DI`), marks all rows dirty (34E8), then homes the cursor (0068) | `PUSH BC/HL; LD B,0x50; LD HL,DCA0; DI; CALL 34E0; CALL 34E8; CALL 3500; POP HL/BC` | CONFIRMED (static) |
| 0092 | 361E | LCD | `lcd_scroll_row_up` | scrolls the content of row `E` **up** by one (each column of row `E` is written to row `E-1`, 20 columns; the top row, `E=0`, targets `E=255` which the bounds check rejects, so it is a no-op); used in the `0092;008C` "shift then clear" idiom | `PUSH AF/BC/DE; LD B,0x14(20); LD D,0; loop(20): CALL 0089 (getc D,E); DEC E; CALL 0077 (putc D,E); INC E; INC D; DJNZ; POP DE/BC/AF` | CONFIRMED (static); EMU: E14 s12 (E=0 no-op), s13 (scroll) |
| 0095 | 3634 | LCD | `lcd_scroll_screen_up` | scrolls the whole screen up: 0092 for `E=1,2,3` (rows 1-3 move up into rows 0-2), then 008C to clear the now-empty bottom row 3 | `PUSH BC/DE; LD B,0x04; DEC B; LD E,1; loop(3): CALL 0092; INC E; DJNZ; DEC E; CALL 008C; POP DE/BC` | CONFIRMED (static); EMU: E14 s13 |
| 0098 | 123D | Sound | `snd_play` | `A`=tone id (0..8); plays the id's note sequence from the 16-word table at `12E6` (addressed `12E6 + A*2`), **blocking** until the sequence ends (terminator byte `0x0D`) or a key is pressed (key-stop polls `DB00`: `DB01 < 0x20` or `0xB3..0xB4` → soft reset via `JP 0030`); all registers preserved | `LD HL,#12E6; SLA A; ADD A,L; ...; CALL 1258 (player)`; notes step through the 9-entry handler table `1352`; speaker on/off written to port `0x12` at `1371/1383`; no `DI` in the player (IRQs interleave) | CONFIRMED (static); id 0 = boot melody (15 note bytes at `129E`); ids 9-15 point at data, not `0x0D`-terminated sequences (UNPROVEN as tones); **durations are NOT documented** (the z80sim duration log is not portable evidence — see [UNRESOLVED_QUESTIONS.md](UNRESOLVED_QUESTIONS.md) Q7) |
| 009B | 06AC | LCD | `lcd_clear` | fills the buffer `DCA0-DCEF` (80 bytes) with 0x20, sets `DCF7=0` (cursor off), then marks all 4 rows dirty (009E) | `LD HL,DCA0; LD A,20; LD B,0x50; fill; LD (DCF7),0; CALL 069B` | CONFIRMED (static) |
| 009E | 069B | LCD | `lcd_refresh_all` | sets `DCF0-DCF3=1` (marks all 4 rows dirty so the ISR flushes them; the flags are cleared per row by the ISR after each flush) | `LD A,1; LD (DCF0..3),A` | CONFIRMED (static) |
| 00A1 | 06C5 | LCD | `lcd_clear_row0..3` | clears row `n` (cols 0-13) to spaces; each entry sets `E=n` then falls into the shared body `06D3` | `LD E,n; JR 06D3` → body: row base + `LD (HL),#20` + 13-byte `LDIR` of spaces | CONFIRMED (static) |
| 00A4 | 06C9 | LCD | `lcd_clear_row0..3` | clears row `n` (cols 0-13) to spaces; each entry sets `E=n` then falls into the shared body `06D3` | `LD E,n; JR 06D3` → body: row base + `LD (HL),#20` + 13-byte `LDIR` of spaces | CONFIRMED (static) |
| 00A7 | 06CD | LCD | `lcd_clear_row0..3` | clears row `n` (cols 0-13) to spaces; each entry sets `E=n` then falls into the shared body `06D3` | `LD E,n; JR 06D3` → body: row base + `LD (HL),#20` + 13-byte `LDIR` of spaces | CONFIRMED (static) |
| 00AA | 06D1 | LCD | `lcd_clear_row0..3` | clears row `n` (cols 0-13) to spaces; each entry sets `E=n` then falls into the shared body `06D3` | `LD E,n; JR 06D3` → body: row base + `LD (HL),#20` + 13-byte `LDIR` of spaces | CONFIRMED (static) |
| 00AD | 06F0 | LCD | `lcd_puts_centered_row0..3` | `HL`→length-prefixed string (prefix=len+1); **centres** it on row `n`: clears the row (06D3), computes start = row base + `(20−len)/2`, copies the string (`LDIR`, `B=0` guard), marks the row dirty (069B) | each sets `E=n` then falls into the shared centered body `06FE` | CONFIRMED (static); the centered puts observed in the title screens are these (E14, EMU) |
| 00B0 | 06F4 | LCD | `lcd_puts_centered_row0..3` | `HL`→length-prefixed string (prefix=len+1); **centres** it on row `n`: clears the row (06D3), computes start = row base + `(20−len)/2`, copies the string (`LDIR`, `B=0` guard), marks the row dirty (069B) | each sets `E=n` then falls into the shared centered body `06FE` | CONFIRMED (static); the centered puts observed in the title screens are these (E14, EMU) |
| 00B3 | 06F8 | LCD | `lcd_puts_centered_row0..3` | `HL`→length-prefixed string (prefix=len+1); **centres** it on row `n`: clears the row (06D3), computes start = row base + `(20−len)/2`, copies the string (`LDIR`, `B=0` guard), marks the row dirty (069B) | each sets `E=n` then falls into the shared centered body `06FE` | CONFIRMED (static); the centered puts observed in the title screens are these (E14, EMU) |
| 00B6 | 06FC | LCD | `lcd_puts_centered_row0..3` | `HL`→length-prefixed string (prefix=len+1); **centres** it on row `n`: clears the row (06D3), computes start = row base + `(20−len)/2`, copies the string (`LDIR`, `B=0` guard), marks the row dirty (069B) | each sets `E=n` then falls into the shared centered body `06FE` | CONFIRMED (static); the centered puts observed in the title screens are these (E14, EMU) |
| 00B9 | 068F | LCD | `delay_long` | busy-wait: 16-bit countdown `HL=03F0` (inner loop on `L`, outer on `H`), `HL` restored | `PUSH HL; LD HL,#03F0; jr loop` | CONFIRMED |
| 00BC | 0689 | LCD | `delay_short` | busy-wait: `HL=0120` countdown, `HL` restored; also the settle delay used between LCD port writes | `PUSH HL; LD HL,#0120; jr loop` | CONFIRMED |
| 00BF | 0728 | LCD | `lcd_load_cgram` | `A`=character number, `HL`→8 pattern bytes; loads the CGRAM slot `A` (CGRAM address `0x40 + A*8` is written to port `0x0A`, the 8 bytes to port `0x0B`, with 00BC delays, under `DI`…`EI`) | `LD E,8; CALL 1485; LD A,#40; ADD A,L; DI; loop(8): OUT (0A),C; OUT (0B),(HL++); EI` | CONFIRMED (static); called 10× in the ROM: `1719`/`1726` (the 00E9 main body and its `171D` helper), `178C`/`18D3`/`266C` (bank-0 activity paths), and 5 sites in banks 5-6 |
| 00C2 | 0784 | Strings/fmt | `str_copy` | copies a length-prefixed string from `HL` to `DE`: `C=(HL)` (len), `HL++`, `C−=1`, then the guarded `LDIR` helper `1E2A` (skipped when `C=0`); `DE` is the destination, clobbered by the copy | `LD C,(HL); INC HL; DEC C; LD B,0; CALL 1E2A` | CONFIRMED (static) |
| 00C5 | 01A8 | Keyboard | `kbd_scan` | the matrix scan itself (the ISR's own routine, called directly): returns immediately if `DB00==D0` (previous key not consumed); else drives the 8-column loop on ports `0x11`/`0x10` and decodes the matrix into `DB00`/`DB01` | `LD A,(DB00); CP D0; RET Z; ...; OUT (11),A; ...` | CONFIRMED (static); mechanism in [KEYBOARD_INTERNALS.md](KEYBOARD_INTERNALS.md) |
| 00C8 | 074E | LCD | `lcd_puts_row` | `E`=row+1 (1-4), `HL`→length-prefixed string; a short `INC IX` delay loop (`E` iterations), then **centres** the string on row `E−1` (start = row base + `(20−len)/2`) and writes it one character at a time (0077) with a 00DD key-aware delay between characters; marks that row dirty each step (`LD (IX),1`, `IX=DCEF+E` → flag `DCEF+E`) | `LD B,E; IX=DCEF; loop(E): INC IX; DEC E; ...; per char: CALL 3572 (putc); LD (IX),1; CALL 1564 (00DD delay)` | CONFIRMED (static); the per-char delays make this a slow, typewriter-style print (the boot menu `13B9` uses it for its 4 lines, `E=1..4`) |
| 00CB | 1567 | Tick wait | `tick_wait` | the shared body directly (no preloaded `B`) | `PUSH AF/HL; LD HL,0; LD (DB28),HL; LD A,C0; LD (DB00),A; LD A,(DD03); AND A; JR Z,exit; loop...` | CONFIRMED (static) |
| 00CE | 387F | Strings/fmt | `str_set_ptr` | `HL`→(len byte): stores `DB62←(HL)` (length), `DB63←HL+1` (data pointer); `HL` restored | `PUSH AF; LD A,(HL); LD (DB62),A; INC HL; LD (DB63),HL; DEC HL; POP AF` | CONFIRMED (static); purpose PROBABLE (format-string housekeeping) |
| 00D1 | 388B | Strings/fmt | `str_clr_ptr` | `DB62=0` (clears the length stored by 00CE) | `PUSH AF; XOR A; LD (DB62),A; POP AF` | CONFIRMED (effect); purpose PROBABLE |
| 00D4 | 3748 | Keyboard | `kbd_repeat_on` | `DB5D=1` (the key-repeat flag used by 004D's re-wait loop) plus 004A's reset | `PUSH AF; CALL 375B (004A); LD A,1; LD (DB5D),A; POP AF` | CONFIRMED (effect); purpose PROBABLE |
| 00D7 | 3753 | Keyboard | `kbd_repeat_off` | `DB5D=0` | `PUSH AF; LD A,0; LD (DB5D),A; POP AF` | CONFIRMED (effect); purpose PROBABLE |
| 00DA | 062D | LCD | `lcd_ddram_addr` | sends the DDRAM cursor-position command for the *persistent* cursor: `OUT (0A), 07EE[20·DCF5+DCF4]` (the DDRAM table at `07EE`), then a 00BC settle delay; not a row flush, not a scroll | `DE←20·(DCF5)+DCF4; A←(07EE+DE); OUT (0A),A; CALL 0689` | CONFIRMED (static); see the DDRAM table in [LCD_INTERNALS.md](LCD_INTERNALS.md) |
| 00DD | 1564 | Tick wait | `tick_wait_8` | as 00CB with `B=0x08` ticks preloaded (≈170 ms) | `PUSH BC; LD B,#08; JR 1567` | CONFIRMED (static) |
| 00E0 | 155F | Tick wait | `tick_wait_16` | `B=0x10` ticks (≈340 ms) | `PUSH BC; LD B,#10; JR 1567` | CONFIRMED (static) |
| 00E3 | 155A | Tick wait | `tick_wait_96` | `B=0x60` ticks (≈2.0 s) | `PUSH BC; LD B,#60; JR 1567` | CONFIRMED (static) |
| 00E6 | 1555 | Tick wait | `tick_wait_160` | `B=0xA0` ticks (≈3.4 s) | `PUSH BC; LD B,#A0; JR 1567` | CONFIRMED (static) |
| 00E9 | 16F9 | LCD | `congratulations_screen` | the "¡Bien hecho!" celebration: prints the string `19CE` ("¡Bien hecho!") centred on rows 2 **and** 3 (00B3/00AA — the shared body restores `HL`, so the same string is printed twice), calls the star-animation helper `171D` (separate routine, not a table entry: sets `DD03=1`, loads glyph 0 from `1A04` (00BF), arms the 14-byte star pattern `19DB` into the row-1 buffer `DCB4` via `LDIR`, then loops 10× shifting the star row one cell right (13-byte `LDIR` + tail) with a 00DD key-aware delay between steps), then plays tone 4 (0098), clears row 1 (00A4), marks all rows dirty (009E), loads the star CGRAM glyph (00BF @ `07D2`) | `LD HL,#19CE; CALL 00B3; CALL 00AA; LD A,1; LD (DCF3),A; CALL 171D; LD A,4; CALL 0098; CALL 00A4; CALL 009E; LD HL,#07D2; XOR A; CALL 00BF; RET` | CONFIRMED (static); called as `CALL 00E9` (entry form) from 8 sites: `2BD4` in bank 0 and 7 in banks 5-6 — all the same activity idiom (`CALL 009B` clear + `CALL 2625` + an answer check, then the praise screen); no code calls the target `16F9` directly (the boot splash is `1399` and the menu is `13B9`, both CONFIRMED at `10D9`/`10DC`) |
| 00EC | 35E0 | LCD | `lcd_fill_spaces` | `B`=count, `D`=col, `E`=row: writes `B` spaces at (D,E) advancing col (each through 0077, so out-of-bounds writes are silently skipped); `D` ends at col+`B` | `PUSH AF/BC/DE; loop(B): LD A,#20; CALL 3572; INC D; DJNZ; POP` | CONFIRMED (static) |
| 00EF | 3892 | Strings/fmt | `hook_set_body` | `HL` (16-bit) → `DB6B:DB6C` (the `JP` operand of the per-character hook; `DB6A` is set separately to `C3`) | `LD (DB6B),HL; RET` | CONFIRMED (static) |
| 00F2 | 3896 | Strings/fmt | `hook_install_default` | installs the default hook: `DB6A=C3`, `DB6B:6C=382F` (i.e. hook = `JP 382F`, the default per-character handler) | `LD A,C3; LD (DB6A),A; LD HL,#382F; CALL 3892` | CONFIRMED (static) |
| 00F5 | 37EF | Strings/fmt | `str_store_pair` | `HL`→(len byte): `DB5E←HL` (pointer to the length byte), `DB60←HL+1` (pointer to the data); `HL` restored | `LD (DB5E),HL; INC HL; LD (DB60),HL; DEC HL; RET` | CONFIRMED (static) |
| 00F8 | 37F8 | Strings/fmt | `str_init_default` | sets the fetch pointers to the default format buffer: `HL=36BE` → 00F5 (i.e. `DB5E/60 ← 36BE/36BF`) | `PUSH HL; LD HL,#36BE; CALL 37EF; POP HL` | CONFIRMED (static) |
| 00FB | 36BF | Strings/fmt | `fmt_init` | resets the format subsystem: 00D1 (len=0), 0059 + 00F2 (default hook), fill char `DB67=1` (via 005F with `A=1`), default pointers (00F8), `DB68=0`; all registers preserved | `PUSH AF/HL; CALL 00D1; CALL 0059; CALL 00F2; LD A,1; CALL 005F; CALL 37F8; XOR A; LD (DB68),A; POP` | CONFIRMED (static) |
| 00FE | 1E49 | Char-class | `char_is_upper_or_special` | `C=1` for `A ∈ {9A, A5}` or `A < 0x5B` (i.e. `00..5A` incl. A-Z) — upper-case/Spanish-cap test | `CP 9A; RET Z; CP A5; RET Z; CP 41; RET C; CP 5B; CCF; RET` | CONFIRMED (static); meaning PROBABLE |
| 0101 | 1E56 | Char-class | `char_is_lower_or_special` | `C=1` for `A ∈ {81, A4}` or `A < 0x7B` (i.e. `00..7A` incl. a-z) — lower-case test | `CP 81; RET Z; CP A4; RET Z; CP 61; RET C; CP 7B; CCF; RET` | CONFIRMED (static); meaning PROBABLE |
| 0104 | 1E63 | Char-class | `char_is_digitish` | `C=1` iff `A` is one of the 9 special codes (82/89/A0/84/A1/8B/A2/94/A3) **or** 00FE returns `C=1` (upper-case/Spanish-cap class, which includes `30-39`) **or** 0101 returns `C=1` (lower-case class, `00..7A` + 81/A4) — a composite "digit-ish or special" class test, **not** a pure digit test | `CP 82; RET Z; ... ×9; CALL 1E49 (00FE); RET NC; CALL 1E56 (0101); RET` | CONFIRMED (static); the "digit" naming is a proposal — the composite semantics are PROBABLE |
| 0107 | 1EB0 | Char-class | `char_special_swap` | if 0101 says "upper" (C=0), `A=9A→A5`, `A=81→A4` (special-code swap); else `A−=0x20` (lower→upper) | `CALL 1E56; RET C; CP 81; JR NZ; LD A,#9A; RET / ...; SUB 20; RET` | CONFIRMED (static); purpose PROBABLE |
| 010A | 1E86 | Char-class | `char_is_lower_comp` | composite: `CALL 1E56; RET C` (same class as 0101, separate entry point) | `CALL 1E56; RET C` | CONFIRMED (static) |
| 010D | 1E9B | Char-class | `char_is_upper_comp` | composite: `CALL 1E49; RET C` (same class as 00FE, separate entry point) | `CALL 1E49; RET C` | CONFIRMED (static) |
| 0110 | 3C19 | Flags/state | `str6E_set` | `DB6E←2`, `DB6F←A`, and `DB5E/60←HL` (via 00F5); `HL` preserved | `PUSH HL; LD HL,#DB6E; LD (HL),#02; INC HL; LD (HL),A; DEC HL; CALL 37EF; POP HL` | CONFIRMED (effect); purpose UNKNOWN |
| 0113 | 37BF | Keyboard | `key_classify` | `A`=key/char → carry: `C=1` for `A ≤ 0x20`, `0xB0 ≤ A ≤ 0xB3`, `A ≥ 0xB8`; `C=0` for `0x21..0xAF` and `A ∈ {B4,B5,B6,B7}`; `A` preserved | `CP 20; RET C; CP B0; CCF; RET NC; CP B4; RET C; CP B7; CCF; RET NC; CP B7; RET C; RET` | CONFIRMED (static); 6 CP/CCF/RET steps |
| 0116 | 3801 | Strings/fmt | `fmt_get_char` | the per-character fetch used by 0056: from `DB5E` (len ptr) / `DB60` (data ptr) returns the next character in `A`; a corrupt length guard jumps to the tone-5 forever loop (`1E37`); at end-of-count it calls 0053 (blocking key wait); `HL` restored | `PUSH HL; LD HL,(DB5E); LD A,(HL); DEC A; JR Z,end; ...; LD A,(data); INC data; POP HL; RET / end: CALL 37D1; RET` | CONFIRMED (static); internal to 0056 (no other call sites) |

### Group notes

**Keyboard.** The key matrix is scanned in the ISR (see
[KEYBOARD_INTERNALS.md](KEYBOARD_INTERNALS.md)); `DB00` is the key-state
byte (`C0`=idle, `D0`=new press pending) and `DB01` the last key id. The
keyboard entries are the public wrappers.

**Tick waits.** All five share the body at `1567`: it resets the tick
counter `DB28=0` and arms `DB00=C0`; if the repeat flag `DD03` is **0** it
returns immediately; otherwise it waits until the ISR has incremented
`DB28` to `B` (the ISR adds 1 per interrupt — ≈46.76 Hz on HW, 50 Hz in
MAME) **or** a key is pressed (`DB00==D0` → sets `DD03=0` and exits early).
So these are *key-aware* waits, not precise timers. `DD03` is set to 1 by
many bank-0 routines (e.g. the 00E9 star-animation helper at `171D` and the
routine at `1751`) and is cleared to 0 by the shared body itself on a key
exit (`1589`).

**Strings and the format renderer.** The firmware has a small "format
string" subsystem used by the title screens and the menu: a length-prefixed
source (prefix = len+1) is copied into the work area `DC00`, then rendered
character by character with a **per-character hook** (`DB6A-6C` holding a
3-byte `JP nn`): the parser calls the hook for each character and skips the
character if the hook returns carry.

## Detailed calling contracts

The summary table above is the reference; this section expands the
established functions that a cartridge is likely to call, with the exact
register contract and the internal flow (no full disassembly — see
[DISASSEMBLY.md](DISASSEMBLY.md) for the tooling).

### LCD cursor

- **`CALL 006E` (set)**: `D`=col (0-19), `E`=row (0-3). Writes the
  persistent cursor `DCF4/DCF5`. Does **not** flush the LCD and does **not**
  bounds-check (a later 0077/007D will silently ignore an out-of-range
  write). `A` and flags are clobbered; `B`/`C`/`HL` preserved.
- **`CALL 006B` (get)**: returns `D`=col, `E`=row. `AF` preserved, `DE`
  clobbered.
- **`CALL 0071` / `CALL 0074` (col ±1)**: each is `get; INC/DEC D; set`. No
  wrap and no bounds check — moving right past col 19 leaves the cursor
  there, and the next 0077/007D is a no-op for that column.

### LCD printing

- **`CALL 0077` (putc)**: `A`=char, `D`=col, `E`=row. Bounds-checked
  (351D); on success writes one byte to `DCA0 + row*20 + col` and marks the
  row dirty (34E8 → 009E + `EI`). Returns the char in `A`; **does not
  advance the cursor**. `B` clobbered.
- **`CALL 007D` (putn)**: `B`=count, `HL`=pointer to `B` raw characters,
  `D`/`E`=position. `B=min(B, 20−D)` (clip at the right edge; no wrap).
  `B=0` or out-of-bounds start → no-op. `DI`/`EI` around the `LDIR`. `HL`
  restored; `B`/`C` consumed.
- **`CALL 007A` (puts)**: `HL`→length-prefixed string (prefix byte =
  characters + 1); prints `prefix−1` characters via 007D at the current
  `D`/`E`. `HL` restored.
- **`CALL 0080` (putc+advance)**: 0077 at the cursor, then 0071. `DE`
  preserved.
- **`CALL 00AD/00B0/00B3/00B6` (centered puts, row 0-3)**: `HL`→
  length-prefixed string; clears the row, centres the string (start = row
  base + `(20−len)/2`), copies it, marks the row dirty. This is what the
  firmware's own title screens use.
- **`CALL 00C8` (puts row, centred)**: `E`=row+1 (1-4), `HL`→length-prefixed
  string; centres on row `E−1` with a per-character 00DD (key-aware) delay
  and marks the row dirty each step. Used by the boot menu (`13B9`) to stack
  its 4 lines.

### LCD rows

- **`CALL 009B` (clear all)**: fills the 80-byte buffer with spaces, cursor
  off (`DCF7=0`), marks all rows dirty.
- **`CALL 008C` (clear row E)**: 20 spaces at row `E`, row marked dirty.
- **`CALL 00A1/00A4/00A7/00AA` (clear row n, cols 0-13)**: the row-clear
  thunks (only the first 14 columns; no dirty marking); the firmware
  dispatches to them by the current row (`DCF5`) at `3110-3135`.
- **`CALL 0092` (scroll row E up)**: copies row `E` to row `E−1` (20
  columns). `E=0` is a no-op (target row 255 fails the bounds check).
- **`CALL 0095` (scroll screen up)**: 0092 for rows 1,2,3 then 008C on row
  3 — the whole display shifts up one row.
- **`CALL 008F` (fill buffer + home)**: the 009B equivalent *without*
  turning the cursor off: 80 spaces, all rows dirty, cursor home.
- **`CALL 009E` (mark all dirty)**: only sets `DCF0-DCF3=1`; the ISR does
  the actual flushing and clears each flag after its row.

### Keyboard

- **`CALL 00C5` (scan)**: one matrix scan; updates `DB00`/`DB01`. Normally
  the ISR already does this — call it directly only with interrupts off.
- **`CALL 0053` (wait for a key)**: blocking; returns the key id in `A`
  (or `A=FF` on overflow timeout when `DB58` is set). Clears the pending
  flag. Use this for a simple "press any key".
- **`CALL 004D` (read with round-trip)**: the firmware's own key-read.
  `A=0` or an already-latched key → returns immediately with the input `A`.
  Otherwise blocks; **soft-resets** (`JP 0030`) on a control key (0113
  `C=1`), returns without latching on `B5/B6/B7`, and always returns the
  **input** `A`. Clobbers `H` and `C`. Prefer 0053 from cartridge code
  unless you need the reset/round-trip behaviour.
- **`CALL 004A` / `00D4` / `00D7` (reset / repeat on / repeat off)**: the
  `DB5C` latch and the `DB5D` repeat flag used by 004D.
- **`CALL 0113` (classify)**: carry test for "special" keys (see table).

### Sound

- **`CALL 0098` (play tone)**: `A`=tone id 0..8 (ids 9-15 point at data,
  not `0x0D`-terminated sequences). **Blocks** for the whole sequence; a key
  press stops it (and `JP 0030` soft-resets on `DB01 < 0x20` or `0xB3/B4`).
  The player runs with interrupts enabled (no `DI`), so the LCD keeps
  refreshing while a tone plays. Do not rely on exact durations — they are
  machine-time dependent and not documented here.

### Strings / format renderer

- **`CALL 00C2` (str_copy)**: length-prefixed `HL` → raw copy to `DE`
  (prefix − 1 bytes). `DE` clobbered.
- **`CALL 00FB` (fmt_init)** then **`CALL 0056` (render)**: the title-screen
  path. 0056 takes a length-prefixed string and renders it through the
  per-character hook (0116 fetch + the `383D` wrapper: `CALL (DB6A); RET C;
  CALL 0113; JP C,3C11` — a classify-carry key soft-resets). 00F2/0059
  install the default hook (`JP 382F`), 005C installs the special-keys beep
  hook (`JP 3A4A`, fixed — the caller's `HL` is ignored).
- **`CALL 005F` (fill char)**: sets the padding character `DB67`.

### Character-class tests

- **00FE / 0101 / 0104**: upper / lower / digit-ish classifiers (carry out).
  00FE and 0101 also accept the special codes `9A/A5` and `81/A4`
  respectively (BASIC token range); 0104 is a composite (9 special codes +
  the 00FE class + the 0101 class), **not** a pure digit test.
- **0107**: special-code swap / lower→upper transform.
- **010A / 010D**: separate entry points that are composites of 0101 / 00FE
  (kept distinct because they are distinct table entries with distinct
  targets).

## Known internal helpers (not a stable API)

Not table entries — addresses may move between revisions. Listed because the
contracts above reference them: `1485` multiply `A×E→HL` (the `row×20`
helper), `14B0` multiply `A×B→HL`, `3528` row-address `DCA0 + E*20 + D`,
`353B` row-offset `20*A→DE`, `1590` 16-bit add `DE←DE+A`, `1E2A` guarded
`LDIR` (skipped when `B=0`), `06D3` clear-row helper (row `E`, cols 0-13),
`34D1` fill `B` bytes of `A` at `HL` (returns `A`), `34E0` fill spaces at
`HL` (`A=0x20` forced, `B`=count from caller), `34E8` mark-row-dirty
(calls 009E + `EI`), `3500` cursor-home (0068), `1564-158F` the
tick/key-aware wait bodies (public 00CB/00DD/00E0/00E3/00E6), `3720`
key-wait overflow compare (gated by `DB58`), `138F` blocking `wait
until HL==0` (tone step wait), `1E37` tone-5 forever loop (`LD A,#05; CALL
0098; JR 1E37`), `171D` the star-animation helper used by 00E9
(`DD03=1`, glyph 0 from `1A04`, arms `19DB` into `DCB4`, 10× right shift
with a 00DD delay between steps).

## Examples (cartridge boot context)

A cartridge with the autostart signature `55 AA 59 45` at `8000` receives
control at power-on **before** the firmware's own LCD init (which happens
at `10D5`, *after* the cartridge probe at `1012-1030`), with the CPU in
`DI`, `SP=DFF0`, no LCD initialised and no working ISR (CONFIRMED:
[CARTRIDGE_INTERFACE.md](CARTRIDGE_INTERFACE.md); EMU). So a cartridge that
wants the firmware's LCD must first `CALL 05CF` (lcd_init, not a table
entry) and then `EI` so the ISR can refresh the buffer. **Do not use
`HALT`** — on the real unit it switches the unit off (HW).

### 1. LCD init + centred print (the verified minimum)

This is `tools/example-cartridge/hello_api.s` (build with its `build.sh`,
pad to 16,384 B with 0xFF; EMU result: row 0 `       HOLA!`, row 1
`    GENIO 2000!!`):

```asm
        .area   _HEADER (ABS)
        .org    0x8000
        .db     0x55,0xAA,0x59,0x45     ; autostart signature
        jp      start
start:  ld      sp,#0xDFF0
        call    0x05CF                  ; LCD init (NOT an API entry; autostart is BEFORE 10D5)
        call    0x009B                  ; lcd_clear
        ld      hl,#msg1
        call    0x00AD                  ; centred on row 0
        ld      hl,#msg2
        call    0x00B0                  ; centred on row 1
        ei                              ; the ISR refreshes the LCD from the buffer
loop:   jr loop                         ; NOT halt: on the real unit it powers the unit off
msg1:   .db 6,'H','O','L','A','!'       ; length byte = characters + 1
msg2:   .db 13,'G','E','N','I','O',' ','2','0','0','0','!','!'
```

**Finding (EMU):** without `CALL 05CF` the LCD stays uninitialised and only
partial garbage is seen (e.g. `00!!`), even though the RAM buffer `DCA0` is
correct (RAM dump: rows 0/1 correct).

### 2. Cursor + putc + advance

```asm
        ; after CALL 05CF / CALL 009B / EI
        ld      d,#5            ; col
        ld      e,#2            ; row
        call    0x006E          ; set cursor
        ld      a,#'A'
        call    0x0077          ; putc at (5,2), no advance
        ld      a,#'B'
        call    0x0080          ; putc + advance -> (7,2)
        call    0x006B          ; get cursor back: D=7, E=2
```

### 3. Keyboard (press any key)

```asm
        ; EI already done; the ISR keeps DB00/DB01 current
key:    call    0x0053          ; blocking; A = key id, or FF on timeout
        cp      $B5             ; e.g. treat a specific key specially
        jr      z,quit
        jr      key             ; not the special key: wait for the next one
quit:   jr      quit            ; (a real program would continue from here)
```

### 4. Row clear + scroll

```asm
        ld      e,#1
        call    0x008C          ; clear row 1
        ld      e,#3
        call    0x0092          ; scroll row 3 up into row 2
        call    0x0095          ; scroll the whole screen up one row
```

### 5. Character-class test (the 0104 composite)

```asm
        ld      a,#'5'
        call    0x0104          ; 0104: '5' (0x35) is in the 00FE class -> carry set
        jr      nc,not_classed
        ; ...
not_classed:
```

## Cross-references

- [FUNCTION_CATALOG.md](FUNCTION_CATALOG.md): the named non-API routines
  (reset, ISR, lcd_init, tone loop, BASIC entry, ...).
- [LCD_INTERNALS.md](LCD_INTERNALS.md): the DDRAM table, the ISR flush, and
  the `DCF7` command-mode selector.
- [KEYBOARD_INTERNALS.md](KEYBOARD_INTERNALS.md): the matrix scan and the
  key-id decode.
- [BOOT_SEQUENCE.md](BOOT_SEQUENCE.md): where the boot/menu paths call these
  entries (including the `CALL NZ,1E37` at `114F` and the tone-5 forever
  loop `1E37`).
- [CARTRIDGE_INTERFACE.md](CARTRIDGE_INTERFACE.md) /
  [CARTRIDGE_DEVELOPMENT.md](CARTRIDGE_DEVELOPMENT.md): the cartridge boot
  context these examples assume.
- [UNRESOLVED_QUESTIONS.md](UNRESOLVED_QUESTIONS.md): Q7 (0098/004D/004A,
  answered; the 004D register contract is detailed in this document and
  supersedes the one-line summary there), Q11 (the two length conventions),
  and the open items the UNKNOWN labels above point to.
