# HW_RESULTS_20261202: first verified commercial cartridge dump

## Summary

An original Trivial Catala cartridge was successfully dumped
on a physical Spanish Genio 2000 using a RAM-resident dumper.

The reconstructed ROM subsequently ran in MAME with the original
system firmware after correcting cartridge banking and mirroring.

Dumper repository:

https://github.com/kresp0/vtech-genio2000-rom-dumper

## Hardware observations (HW)

- The dumper relocates itself into internal RAM and continues
  running after removal of its boot cartridge.
- Bidirectional communication works through the printer port
  at 76800 baud.
- Cartridge removal sometimes hangs the machine. Multiple attempts
  were required during the diagnostic test.
- The initial diagnostic read and the complete ROM dump were
  independently verified by the receiver.
- The commercial cartridge starts through CARTUCHOS ADICIONALES,
  not automatically at power-on.
- An initial LCD corruption was observed during one diagnostic
  startup but did not recur in subsequent tests.

Successful hot swapping does not establish electrical safety.
The test did not involve battery-backed SRAM cartridges.

## ROM organisation (HW)

All 16 selectors 0x80-0x8F of port 0x03 were read twice.
Each selector exposes a 16 KiB window at 8000-BFFF.

Both passes were identical.

| ROM offset | Equivalent selectors |
|---|---|
| 0000 | 80, 84, 88, 8C |
| 4000 | 81, 85, 89, 8D |
| 8000 | 82, 86, 8A, 8E |
| C000 | 83, 87, 8B, 8F |

Four distinct banks form a 64 KiB candidate ROM image.

The repeating pattern is consistent with the two low selector
bits selecting the four banks. It does not independently establish
the physical ROM capacity or the wiring of every connector pin.

This is different from the earlier RevD EEPROM board, on which
only selector bit 1 changed the visible content.

## Cartridge signature (HW + static analysis)

    55 AA 47 41 C3 6A 80

The GA signature identifies a machine-code cartridge launched
through the additional cartridges activity.

This confirms the previously documented GA menu path with an
original commercial cartridge on physical hardware.

The 55 AA 11 data-cartridge path remains untested on physical
hardware.

## Cartridge mapping through port 0x01 (static analysis + EMU)

The cartridge entry code contains:

    8004: JP 806A

    806A: DI
    806B: LD A,80h
    806D: LD (DFF1h),A
    8070: OUT (01h),A
    8072: JP 4075h

This shows that the commercial cartridge expects selector 80h
on port 01h to map cartridge ROM into the 4000-7FFF window.

The previous MAME driver masked this value with 1Fh,
mapping internal ROM instead.

The execution trace confirmed that the emulator executed the
wrong code after the jump to 4075h.

A corrected driver maps cartridge entries into window 1 when
selector bit 7 is set.

Trivial Catala subsequently ran successfully with the original
system firmware.

This is strong evidence for the cartridge mapping function of
port 01h. A dedicated hardware sweep of this port is still
needed to characterise every selector bit.

## MAME correction

Repository: https://github.com/kresp0/mame

Branch: genio2000-dev

Commit: [af6cb5ea](https://github.com/kresp0/mame/commit/af6cb5ea)

Driver: src/mame/vtech/pc2000.cpp

- Configure cartridge entries 80h-8Fh in window 1.
- Select cartridge entries through bit 7 of port 01h.
- Mirror power-of-two cartridge ROM images across the allocated
  256 KiB cartridge region.
- Reject empty or oversized cartridge images.

Banking and mirroring changes are restricted to genio2000.
The size validation affects the shared cartridge loader.

The general mirroring rule is an emulator implementation choice.
Hardware measurements establish the specific 64 KiB mirroring
pattern of Trivial Catala, not every possible cartridge size.

## Preservation metadata

| Property | Value |
|---|---|
| Cartridge | Trivial Catala |
| Date | 2026-12-02 |
| Candidate ROM size | 65536 bytes |
| Unique banks | 4 |
| Bank size | 16384 bytes |
| Selectors scanned | 16 |
| Independent passes | 2 |
| Total payload | 524288 bytes |
| UART | 76800 baud |
| Reported effective throughput | 1378 bytes/s |
| Result | VERIFIED |

Candidate ROM SHA-256:

    d486bf1cfc0fd2f84731811b46bd9a2ea2c293f7074184e76aae227626d707be

The commercial ROM and original system ROM are not distributed
with this documentation.

## Outstanding work

- Dedicated hardware characterisation of port 01h.
- Port 00h cartridge mapping: unknown.
- Maximum cartridge capacity and complete address-line decoding.
- Hardware testing of the 55 AA 11 cartridge format.
- Validation with further commercial cartridges.
- Regression testing of the corrected MAME driver.
- Upstream submission of the cartridge banking correction.
