# Clock diagnostic - unit genio-A

Power: batteries. Started (UTC): 2026-12-10T08:55:54.057701+00:00. NTP synchronized: True. Build 0A8721EC.
Runs: 38 valid, 0 rejected.

> **WARNING:** Code in RAM runs at a different rate than code in ROM (+0.0028 T per opcode fetch, cause unknown). The result below uses the ROM runs only.

## Result

Fitted on: ROM runs only.

Effective execution frequency (equals the clock only if no uniform stall exists): **6.12425 MHz +/- 0.00013 MHz**

| Quantity | Value |
|---|---|
| Regression estimate | 6.124251 MHz |
| Statistical 95 % interval | +/- 117 Hz |
| PC clock (assumed 10 ppm) | +/- 61 Hz |
| Same data with CLOCK_MONOTONIC_RAW | 6.124182 MHz (-11.2 ppm) |
| Fitted fixed latency | -0.021 +/- 0.080 ms |
| Timing residual (1 sigma) | 0.099 ms |
| Per-run mean (runs of 5 s or more, n=10) | 6.124285 MHz |
| Median / min / max | 6.124263 / 6.124152 / 6.124455 MHz |
| Standard deviation | 110 Hz |

## By instruction pattern

| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |
|---|---|--:|--:|--:|--:|
| nop | ROM | 3 | 6.124175 | 83 | -12 |
| djnz | ROM | 2 | 6.124375 | 179 | +20 |
| jp | ROM | 2 | 6.124186 | 179 | -11 |
| reg | ROM | 2 | 6.124415 | 179 | +27 |
| add16 | ROM | 2 | 6.124429 | 179 | +29 |
| ramrd | ROM | 2 | 6.124189 | 179 | -10 |
| ramwr | ROM | 2 | 6.124448 | 179 | +32 |
| romrd | ROM | 2 | 6.124290 | 179 | +6 |
| stack | ROM | 2 | 6.124216 | 179 | -6 |
| nop | RAM | 3 | 6.120288 | 83 | -647 |
| djnz | RAM | 2 | 6.123070 | 179 | -193 |
| jp | RAM | 2 | 6.122586 | 179 | -272 |
| reg | RAM | 2 | 6.120192 | 179 | -663 |
| add16 | RAM | 2 | 6.122904 | 179 | -220 |
| ramrd | RAM | 2 | 6.121861 | 179 | -390 |
| ramwr | RAM | 2 | 6.121779 | 179 | -404 |
| romrd | RAM | 2 | 6.121958 | 179 | -374 |
| stack | RAM | 2 | 6.123349 | 179 | -147 |

Spread between patterns: 695 ppm (quoted group consistent).

ROM vs RAM execution (ppm): nop +635, djnz +213, jp +261, reg +690, add16 +249, ramrd +380, ramwr +436, romrd +381, stack +142

Extra T-states per opcode fetch from RAM, relative to ROM: +0.0028 +/- 0.0001.

Fitted extra T-states per bus cycle (0 expected):

| Cycle | T | 95 % +/- |
|---|--:|--:|
| rom_M1 | +0.0002 | 0.0001 |
| rom_RD | +0.0002 | 0.0001 |
| rom_WR | +0.0000 | 0.0002 |
| ram_M1 | +0.0030 | 0.0001 |
| ram_RD | +0.0001 | 0.0001 |
| ram_WR | +0.0003 | 0.0002 |

## Stability (per pass)

| Pass | Minute | MHz | 95 % +/- Hz |
|--:|--:|--:|--:|
| 1 | 0.1 | 6.124251 | 117 |

## Known systematic limits

- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.
- The reference is the PC clock, not a calibrated counter.
- Temperature and supply voltage are not measured.

## Rejected runs

None.
