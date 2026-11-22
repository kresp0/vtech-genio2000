# BOOT_SEQUENCE: from reset to the main screen

Everything CONFIRMED in code (addresses in bank 0) unless stated; timing = EMU.

```mermaid
flowchart TD
  R["0000 DI; IM 1; JP 0FAA"] --> I["0FAA SP=DFF0; OUT 11=FF; OUT 12=DE;<br/>OUT 01..05 = 0; clears DFF1-3, DB24/25/2A/04/05/50/68; DD03=1, DCF6=1; OUT 06=40"]
  I --> L["0FE9 CALL 233B (initialisation)<br/>DB26/28=0; DFF5=0033 (ISR hook = RET)"]
  L --> C["100A OUT 03=80 -> cartridge probe at 8000:<br/>55 AA 59 45 ?"]
  C -- yes --> J["JP 8004  (the cartridge runs, no menu)"]
  C -- no --> S["1033 restores DFF3; checks RAM signature DB44=55 AA 18"]
  S -- valid --> W["clears dependent states: DB21<4, DB22 in {1,2}, DB2E=20, DB2F/DB39<0B"]
  S -- invalid --> F["108F cold start: DB21=0, DB22=1, DB23=3, DD50..DD5F=0, DFF7..=0, signature DB44=55 AA 18"]
  W --> E["10D5 CALL 05CF (LCD init) ; EI"]
  F --> E
  E --> T["10D9 CALL 1399 (title screen VTECH / ELECTRONICS LTD. / GENIO 2000 / COPYRIGHT VTECH, 4 lines)<br/>CALL 13B9 (¡Hola! Por favor / elige una / actividad)"]
  T --> K["10DF DB00=C0; 10E4 waits for DB00==D0 (key)"]
```

## Details
* **Stack**: `SP=DFF0` (0FAA). Port reset: 0x11=FF, 0x12=DE (0FAF-0FB3), 0x01-0x05=0, 0x06=40.
* **Cartridge probe at power-on**: sets `OUT (03),80` (cartridge page 0), compares `55 AA 59 45` at 8000-8003; if equal, it restores the port and does `JP 8004` (1012-1030). Otherwise it restores `DFF3`. See CARTRIDGE_INTERFACE.
* **Valid RAM**: if `DB44..DB46 == 55 AA 18` the state is kept (warm start: levels/names, for example); otherwise it initialises the variables (cold start) and writes the signature. On the real unit the owner observed that after OFF+ON the title always appears (RAM lost / cold start), consistent with OFF cutting the RAM supply: **HYPOTHESIS** (the signature does not persist).
* **Title screen** (1399-13B8): `CALL 009B` (clear), centring of 4 length-prefixed strings (0x00AD/B0/B3/B6) and `CALL 0098` with A=0 (sound/melody, PROBABLE). Then 13B9: second screen ("¡Hola! Por favor / elige una / actividad").
* **Key wait**: `DB00=C0` and a loop `10E4-10E9` until the ISR scan leaves it at `D0`. EMU: 706,213 loop iterations in the idle trace (25 emulated seconds).
* **Timing** (EMU, not HW): pause title -> "¡" 2.68 s and typing of the welcome message 5.45 s, measured on the unit (project notes); not measured again here.

## Key dispatch (10E0-117E, CONFIRMED static; the `0x23` cart path is EMU-confirmed)

Once the wait at `10E4` sees `DB00==D0`, the key id in `DB01` selects the path:

* `B5/B6/B7` (10EE-10FA): the three built-in demos -> 1217/1225/122F: `DB00=C0; CALL 3A70/3ADA/3AEE; CALL 0065` (cursor off); `JP 10DC` (re-show the welcome, back to the wait).
* `<0x20`: fall through to `1113`.
* `0x20..0xAF`: tone 5 via `123D`, then re-wait at `10DF` (no selection).
* `>=0xB0`: `1107` compares with `B4`; `<B4` -> `1111: SUB 90`, which normalises the high keys to ids `0x20..`. Then `1113: LD (DB23),A` stores the selected id: this is what the activity dispatcher (window-1 `4000` with bank 5) reads.
* **Id groups** (1113-114F): `<0x18`, `0x19`, `0x1F` -> `1184` (select bank 5, `JP 4000` window 1 -> the **25-pair** activity dispatcher: ids `01..17`, `19`, `1F`; id `18` absent; no match -> `JP 0030` back to the menu; window-1 targets `6E69, 5D04, 72E9, 79BD, 5D04, 74F0, 7836, 64DA, 64DA, 6172, 6172, 7057, 55EF, 66EB, 66EB, 4087, 40BF, 40F6, 441C, 474D, 476B, 4789, 4E1F, 5205, 5974`, shared targets 02/05, 08/09, 0A/0B, 0E/0F); `0x18`, `0x1A..0x1E` -> `27BD` (the PROGRAM/cartridge menu: `CALL 009B` clear, `LD A,(DB23)`, id `0x1E` gets a special bank-4/bank-6 setup, then the item list); `0x20` -> `1157` (tone 1, select bank 7, `JP 4000` window 1 = the BASIC entry `DI; JP 6EB8`); `0x21` -> `1166` (tone 1, window 2 bank 6, `JP 9600` word processor); `0x22` -> `1175` (same, `JP 8000` editor).
* **Id `0x23` = CARTUCHOS ADICIONALES key** (114D-1154): `114D: CP 23` sets `Z=1` iff the id is `0x23`; `114F: C4 37 1E` is the standard Z80 **`CALL NZ,1E37`** (a conditional call, 3-byte little-endian operand) — the repo disassembler and the MAME stock Z80 core (Zilog UM0080; MAME `z80.lst` `00c4 = CALL NZ,a`) agree, and there is **no** `CALLR`/relative-call opcode in the Z80 set. So `1E37` is called **only** when the id is not `0x23`, and the instruction falls through for the cartridge key. `1E37` is a tone-5 forever loop (`LD A,05; CALL 0098; JR 1E37`). For id `0x23` the fall-through reaches `1152: JR Z,118E` -> the cartridge menu (see below); any other key reaching `1154: CALL 1E37` (unreachable: `114F` already called `1E37` when `A<>0x23`) would play tone 5 forever. EMU (MAME, key `0xB3`): the `0x23` path falls through to `118E` and enters the cartridge (log `DB23=23 DB2A=01`, `PC` in `8000`+) — `CALL NZ,1E37` is not taken.
* **Cartridge menu** (118E-11E5; EMU: the three branches were confirmed end-to-end in MAME with 32 KiB test carts, key `0xB3`): saves `DFF3` (`LD A,(DFF3); PUSH AF`), `OUT (03),80`, `DFF3=80`; with `HL=8000` checks `(8000)=55, (8001)=AA`, then `(8002)`: `11` -> `POP AF; DB2A=1; JP 27BD` (data cartridge, internal engine); `47 41` ("GA") -> `POP AF; DB2A=1; JP 8004` (machine-code program, runs with `EI` active); anything else -> fallback `11C9`: `POP AF` (restoring `DFF3`), `OUT (03),A`, `CALL 009B` (clear), "Sin cartucho" (string `144B`) via `CALL 00B0`, `DD03=1`, `CALL 0098` (sound), `CALL 00E3` (wait), `JP 10DC` (back to the menu).

## HW (2026-11-10)
* The RAM is **not** zeroed at start-up (pattern `70 C1 07 1C` in 72 %); only the variables listed above. When a YE cartridge is entered: `IFF2=0`, `DFF3=80`, `DFF4=14`, `DFF5/6=0033`, `DB00=C0 DB01=B4`, and `DCA0` already contains the text of the title screen although, according to this flow, the title is drawn *after* the cartridge probe: PROBABLE that it is **residual RAM from an earlier start** (RAM survives a short restart/power-off), not from this start. The origin of the `70 C1 07 1C` pattern (SRAM at power-up or leftover) is UNKNOWN.
* The **ON** key is separate from the matrix and restarts the unit; with a YE cartridge inserted the cartridge runs again from its start.

## Soft restart (RST 30h -> 11E6, CONFIRMED)
`SP=DFF0; OUT 01-05=0; DFF1-3=0; DB2A=0; DB50=0; DB68=0; OUT 06=40; DFF5=0033; EI; CALL 233B; JP 10E4`. Equivalent to "back to the menu" without going through the cartridge probe or the title. Use by cartridges: see CARTRIDGE_DEVELOPMENT.
