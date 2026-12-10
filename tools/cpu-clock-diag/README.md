# CPU clock diagnostic

A cartridge and a Python receiver that measure the **effective execution frequency** of the Genio 2000's Z80,
using only the printer port. The cartridge sends a mark, runs a loop of exactly known T-states and sends another
mark; the PC times the marks and fits `dt = latency + T / f` over loops of 1 to 60 s.

![MAME snapshots](screens_mame.png)

*MAME: the menu; a 1 s JP run; a 5 s DJNZ run; the end of the quick test.*

## Results on the real unit (HW, 2026-12-10)

One unit (labelled `genio-A` in the captures), PC clock synchronised by NTP.

| Session (name: local time, UTC+1) | Supply | Mode | MHz | +/- Hz | Valid / rejected runs |
|---|---|---|--:|--:|---|
| `results/genio-A_20261210_094625` | batteries | quick | 6.124558 | 100 | 37 / 0 |
| `results/genio-A_20261210_095145` | batteries | quick | 6.124381 | 160 | 36 / 0 |
| `results/genio-A_20261210_095554` | batteries | quick | 6.124251 | 130 | 38 / 0 |
| `results/genio-A_20261210_100210` | adapter | quick | 6.124549 | 120 | 38 / 0 |
| `results/genio-A_20261210_100549` | batteries | quick | 6.123639 | 170 | 38 / 0 |
| `results/genio-A_20261210_101013` | adapter | full, 18 min | 6.123148 | 140 | 170 / 1 |
| `results/genio-A_20261210_105640` | batteries | full, 18 min | 6.122806 | 66 | 156 / 2 |

* **6.1224 to 6.1246 MHz** over all sessions and passes, 0.11 to 0.15 % below the 6.13179 MHz read with an
  oscilloscope counter on the CLK pin (`docs/hardware/CLOCK_AND_SOUND.md`, §5.9; another day and instrument).
* It is not constant: the adapter run drifted from 6.1237 to 6.1226 MHz in 14 minutes, the later battery run
  stayed within 6.12275 to 6.12286 MHz. No effect of the supply has been demonstrated; temperature and voltage
  were not measured.
* Code in RAM runs very slightly slower than code in the cartridge (0.0023 to 0.0028 T per opcode fetch, under
  0.07 %). The cause is UNKNOWN. The figures above are therefore fitted on the ROM runs only.
* UNKNOWN: anything that slows every instruction by the same factor cannot be told apart from a slower clock.
  Waveform, jitter and the oscillator circuit are not measured.

## Run it

Burn `release/clockdiag_AT28C256_32K.bin` (AT28C256) or `release/clockdiag_M27C512_64K.bin` (M27C512), both the
same 8 KiB image repeated; checksums in `release/SHA256SUMS`. Connect DATA0 (DB25 pin 2) to RXD of a 3.3/5 V
USB serial adapter, and ground. Nothing is sent from the PC to the unit. Insert the cartridge with the unit off.

PC: Linux, Python 3.9+, no dependencies. Check that `timedatectl` says the clock is synchronised and do not let
the PC sleep. Switch the unit on, then:

    python3 host/clockdiag.py capture --unit genio-A --power batteries --since-power-on 0

and press **7** (quick, about 3 min) or **9** (full: passes of about 4.5 min until `--minutes N`, Ctrl-C or OFF;
OFF is read between runs, so hold it for up to 60 s). Each session is written to `results/<unit>_<time>/`:
`raw.csv` (bytes and timestamps, never modified), `meta.json`, `plan.json`, `runs.csv`, `results.json`, `report.md`.

    python3 host/clockdiag.py analyze results/<session>          # recompute from raw.csv
    python3 host/clockdiag.py compare results/*/ -o compare.md   # after analyze on each

For a campaign: same cartridge, cable and PC; a full run after the unit has been off for 30 minutes; repeat with
the other supply (only an adapter with the voltage and polarity printed on the unit) and with a second unit.

## Method

* The patterns (NOP, DJNZ, JP, register operations, 16-bit add, RAM read, RAM write, cartridge read, stack) have
  very different shares of opcode fetches, memory reads and writes and internal cycles, in ROM and copied to
  RAM. A whole wait state on one kind of cycle would separate them by several per cent. T-states: `CYCLES.md`.
* Interrupts are never enabled. The transmitter is the bit-banged 9600 8N1 one of the ROM dumper; the time to
  send the first mark is part of the counted T-states.
* The receiver stamps `CLOCK_MONOTONIC` (also `_RAW`, reported) as `select()` returns. A run whose mark arrives
  buffered with other bytes is discarded, as are at most three outliers; each rejection is listed in the report.
* Uncertainty: 95 % interval of the fit, combined in quadrature with an assumed 10 ppm for an NTP-disciplined PC
  clock (100 ppm without). The latency term absorbs the fixed USB delay.
* The ROM-only rule applies when the RAM-only wait term exceeds both 3 times its interval and 0.0005 T. It was
  added after the first real capture showed it.
* Protocol: ASCII lines with CRC-16/CCITT-FALSE (`H` menu beacon, `S` pass start, `B`/`E` around each run, `D`
  done) and the single bytes `F1`, `F2` as marks. Nothing is retransmitted.

## Ports written, and one exception

LCD (0x0A, 0x0B), 0x10 (DATA0 and key column), 0x11. Holding **OFF** switches the unit off the way the firmware
does it, `OUT (0x12),1` then `HALT`: the only write of port 0x12 and the only `HALT`, an exception to the rules in
`AGENTS.md` like the power-off of the `examples/`. It happens only on that key.

## Build and test

    sudo apt install sdcc python3-pytest python3-pil mame     # mame and pil only for the two MAME scripts
    pip install z80                                          # Z80 emulator used by the tests, in a venv
    sh build.sh                                              # images and checksums in build/
    python3 -m pytest -q tests
    python3 scripts/mame_check.py /usr/games/mame            # T-states between marks (EMU)
    python3 scripts/sheet.py /usr/games/mame                 # screens_mame.png

`plan.json` (written by the build) lists every run and its T-states; the receiver needs the one that matches the
cartridge. Both emulators give exactly the computed T-states; that checks the code, not the hardware. MAME's
`gl4000` has no printer port: the script watches the writes to port 0x10 and replaces the firmware with a
stand-in of a few instructions.

## Licence

GPL-3.0-or-later (`LICENSE`), an exception to the 0BSD of `tools/`: `firmware/gen_cart_serial.py` is an unchanged
copy from [the ROM dumper](https://github.com/kresp0/vtech-genio2000-rom-dumper). Written with Claude; the
measurements are the author's.
