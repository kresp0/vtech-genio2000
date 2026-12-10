# Clock diagnostic - unit genio-A

Power: adapter. Started (UTC): 2026-12-10T09:10:13.356489+00:00. NTP synchronized: True. Build 0A8721EC.
Runs: 170 valid, 1 rejected.

> **WARNING:** Code in RAM runs at a different rate than code in ROM (+0.0023 T per opcode fetch, cause unknown). The result below uses the ROM runs only.

## Result

Fitted on: ROM runs only.

Effective execution frequency (equals the clock only if no uniform stall exists): **6.12315 MHz +/- 0.00014 MHz**

| Quantity | Value |
|---|---|
| Regression estimate | 6.123148 MHz |
| Statistical 95 % interval | +/- 123 Hz |
| PC clock (assumed 10 ppm) | +/- 61 Hz |
| Same data with CLOCK_MONOTONIC_RAW | 6.123087 MHz (-9.8 ppm) |
| Fitted fixed latency | -0.027 +/- 0.152 ms |
| Timing residual (1 sigma) | 0.575 ms |
| Per-run mean (runs of 5 s or more, n=44) | 6.123162 MHz |
| Median / min / max | 6.123157 / 6.122379 / 6.123910 MHz |
| Standard deviation | 471 Hz |

## By instruction pattern

| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |
|---|---|--:|--:|--:|--:|
| nop | ROM | 17 | 6.123152 | 175 | +1 |
| djnz | ROM | 9 | 6.123238 | 1076 | +15 |
| jp | ROM | 9 | 6.123249 | 1076 | +17 |
| reg | ROM | 9 | 6.123209 | 1076 | +10 |
| add16 | ROM | 9 | 6.123256 | 1076 | +18 |
| ramrd | ROM | 9 | 6.123157 | 1076 | +1 |
| ramwr | ROM | 8 | 6.123170 | 1078 | +4 |
| romrd | ROM | 8 | 6.123277 | 1078 | +21 |
| stack | ROM | 8 | 6.123193 | 1078 | +7 |
| nop | RAM | 20 | 6.119898 | 83 | -531 |
| djnz | RAM | 8 | 6.122202 | 1077 | -154 |
| jp | RAM | 8 | 6.121748 | 1077 | -229 |
| reg | RAM | 8 | 6.119963 | 1077 | -520 |
| add16 | RAM | 8 | 6.122074 | 1078 | -175 |
| ramrd | RAM | 8 | 6.121157 | 1077 | -325 |
| ramwr | RAM | 8 | 6.121099 | 1077 | -335 |
| romrd | RAM | 8 | 6.121168 | 1077 | -323 |
| stack | RAM | 8 | 6.122318 | 1078 | -135 |

Spread between patterns: 552 ppm (quoted group consistent).

ROM vs RAM execution (ppm): nop +532, djnz +169, jp +245, reg +530, add16 +193, ramrd +327, ramwr +338, romrd +345, stack +143

Extra T-states per opcode fetch from RAM, relative to ROM: +0.0023 +/- 0.0001.

Fitted extra T-states per bus cycle (0 expected):

| Cycle | T | 95 % +/- |
|---|--:|--:|
| rom_M1 | +0.0001 | 0.0007 |
| rom_RD | +0.0000 | 0.0008 |
| rom_WR | +0.0001 | 0.0011 |
| ram_M1 | +0.0024 | 0.0007 |
| ram_RD | +0.0001 | 0.0008 |
| ram_WR | +0.0003 | 0.0011 |

## Stability (per pass)

| Pass | Minute | MHz | 95 % +/- Hz |
|--:|--:|--:|--:|
| 1 | 0.1 | 6.123723 | 37 |
| 2 | 5.5 | 6.123433 | 51 |
| 3 | 9.0 | 6.122797 | 64 |
| 4 | 14.4 | 6.122614 | 38 |

## Known systematic limits

- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.
- The reference is the PC clock, not a calibrated counter.
- Temperature and supply voltage are not measured.

## Rejected runs

- pass 5, ramwr rom 1s: capture ended during the run
