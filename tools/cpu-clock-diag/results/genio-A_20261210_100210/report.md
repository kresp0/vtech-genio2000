# Clock diagnostic - unit genio-A

Power: adapter. Started (UTC): 2026-12-10T09:02:10.031246+00:00. NTP synchronized: True. Build 0A8721EC.
Runs: 38 valid, 0 rejected.

> **WARNING:** Code in RAM runs at a different rate than code in ROM (+0.0024 T per opcode fetch, cause unknown). The result below uses the ROM runs only.

## Result

Fitted on: ROM runs only.

Effective execution frequency (equals the clock only if no uniform stall exists): **6.12455 MHz +/- 0.00012 MHz**

| Quantity | Value |
|---|---|
| Regression estimate | 6.124549 MHz |
| Statistical 95 % interval | +/- 106 Hz |
| PC clock (assumed 10 ppm) | +/- 61 Hz |
| Same data with CLOCK_MONOTONIC_RAW | 6.124480 MHz (-11.2 ppm) |
| Fitted fixed latency | 0.009 +/- 0.073 ms |
| Timing residual (1 sigma) | 0.089 ms |
| Per-run mean (runs of 5 s or more, n=10) | 6.124581 MHz |
| Median / min / max | 6.124596 / 6.124458 / 6.124678 MHz |
| Standard deviation | 75 Hz |

## By instruction pattern

| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |
|---|---|--:|--:|--:|--:|
| nop | ROM | 3 | 6.124467 | 84 | -13 |
| djnz | ROM | 2 | 6.124578 | 182 | +5 |
| jp | ROM | 2 | 6.124605 | 182 | +9 |
| reg | ROM | 2 | 6.124535 | 182 | -2 |
| add16 | ROM | 2 | 6.124619 | 182 | +11 |
| ramrd | ROM | 2 | 6.124459 | 182 | -15 |
| ramwr | ROM | 2 | 6.124636 | 182 | +14 |
| romrd | ROM | 2 | 6.124660 | 182 | +18 |
| stack | ROM | 2 | 6.124675 | 182 | +21 |
| nop | RAM | 3 | 6.121043 | 84 | -572 |
| djnz | RAM | 2 | 6.123590 | 181 | -157 |
| jp | RAM | 2 | 6.123039 | 181 | -247 |
| reg | RAM | 2 | 6.121143 | 181 | -556 |
| add16 | RAM | 2 | 6.123337 | 181 | -198 |
| ramrd | RAM | 2 | 6.122437 | 181 | -345 |
| ramwr | RAM | 2 | 6.122391 | 181 | -352 |
| romrd | RAM | 2 | 6.122548 | 181 | -327 |
| stack | RAM | 2 | 6.123704 | 181 | -138 |

Spread between patterns: 593 ppm (quoted group consistent).

ROM vs RAM execution (ppm): nop +559, djnz +161, jp +256, reg +554, add16 +209, ramrd +330, ramwr +367, romrd +345, stack +159

Extra T-states per opcode fetch from RAM, relative to ROM: +0.0024 +/- 0.0001.

Fitted extra T-states per bus cycle (0 expected):

| Cycle | T | 95 % +/- |
|---|--:|--:|
| rom_M1 | +0.0002 | 0.0001 |
| rom_RD | +0.0000 | 0.0001 |
| rom_WR | -0.0000 | 0.0002 |
| ram_M1 | +0.0026 | 0.0001 |
| ram_RD | +0.0001 | 0.0001 |
| ram_WR | +0.0002 | 0.0002 |

## Stability (per pass)

| Pass | Minute | MHz | 95 % +/- Hz |
|--:|--:|--:|--:|
| 1 | 0.0 | 6.124549 | 106 |

## Known systematic limits

- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.
- The reference is the PC clock, not a calibrated counter.
- Temperature and supply voltage are not measured.

## Rejected runs

None.
