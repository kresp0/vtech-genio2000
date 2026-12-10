# Clock diagnostic - unit genio-A

Power: batteries. Started (UTC): 2026-12-10T09:05:49.441507+00:00. NTP synchronized: True. Build 0A8721EC.
Runs: 38 valid, 0 rejected.

> **WARNING:** Code in RAM runs at a different rate than code in ROM (+0.0028 T per opcode fetch, cause unknown). The result below uses the ROM runs only.

## Result

Fitted on: ROM runs only.

Effective execution frequency (equals the clock only if no uniform stall exists): **6.12364 MHz +/- 0.00017 MHz**

| Quantity | Value |
|---|---|
| Regression estimate | 6.123639 MHz |
| Statistical 95 % interval | +/- 160 Hz |
| PC clock (assumed 10 ppm) | +/- 61 Hz |
| Same data with CLOCK_MONOTONIC_RAW | 6.123585 MHz (-8.9 ppm) |
| Fitted fixed latency | -0.075 +/- 0.110 ms |
| Timing residual (1 sigma) | 0.135 ms |
| Per-run mean (runs of 5 s or more, n=10) | 6.123682 MHz |
| Median / min / max | 6.123672 / 6.123339 / 6.123965 MHz |
| Standard deviation | 201 Hz |

## By instruction pattern

| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |
|---|---|--:|--:|--:|--:|
| nop | ROM | 3 | 6.123599 | 80 | -6 |
| djnz | ROM | 2 | 6.123959 | 171 | +52 |
| jp | ROM | 2 | 6.123998 | 171 | +59 |
| reg | ROM | 2 | 6.123744 | 171 | +17 |
| add16 | ROM | 2 | 6.123923 | 171 | +46 |
| ramrd | ROM | 2 | 6.123382 | 171 | -42 |
| ramwr | ROM | 2 | 6.123674 | 171 | +6 |
| romrd | ROM | 2 | 6.123608 | 171 | -5 |
| stack | ROM | 2 | 6.123581 | 171 | -10 |
| nop | RAM | 3 | 6.119696 | 79 | -644 |
| djnz | RAM | 2 | 6.122697 | 171 | -154 |
| jp | RAM | 2 | 6.121916 | 171 | -281 |
| reg | RAM | 2 | 6.119657 | 171 | -650 |
| add16 | RAM | 2 | 6.122245 | 171 | -228 |
| ramrd | RAM | 2 | 6.121198 | 171 | -399 |
| ramwr | RAM | 2 | 6.121169 | 171 | -403 |
| romrd | RAM | 2 | 6.121306 | 171 | -381 |
| stack | RAM | 2 | 6.122677 | 171 | -157 |

Spread between patterns: 709 ppm (quoted group consistent).

ROM vs RAM execution (ppm): nop +638, djnz +206, jp +340, reg +668, add16 +274, ramrd +357, ramwr +409, romrd +376, stack +148

Extra T-states per opcode fetch from RAM, relative to ROM: +0.0028 +/- 0.0001.

Fitted extra T-states per bus cycle (0 expected):

| Cycle | T | 95 % +/- |
|---|--:|--:|
| rom_M1 | +0.0003 | 0.0002 |
| rom_RD | +0.0002 | 0.0002 |
| rom_WR | +0.0003 | 0.0003 |
| ram_M1 | +0.0031 | 0.0002 |
| ram_RD | +0.0002 | 0.0002 |
| ram_WR | +0.0004 | 0.0003 |

## Stability (per pass)

| Pass | Minute | MHz | 95 % +/- Hz |
|--:|--:|--:|--:|
| 1 | 0.0 | 6.123639 | 160 |

## Known systematic limits

- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.
- The reference is the PC clock, not a calibrated counter.
- Temperature and supply voltage are not measured.

## Rejected runs

None.
