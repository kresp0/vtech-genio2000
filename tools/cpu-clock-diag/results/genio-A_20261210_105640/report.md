# Clock diagnostic - unit genio-A

Power: batteries. Started (UTC): 2026-12-10T09:56:40.516948+00:00. NTP synchronized: True. Build 0A8721EC.
Runs: 156 valid, 2 rejected.

> **WARNING:** Code in RAM runs at a different rate than code in ROM (+0.0027 T per opcode fetch, cause unknown). The result below uses the ROM runs only.

## Result

Fitted on: ROM runs only.

Effective execution frequency (equals the clock only if no uniform stall exists): **6.122806 MHz +/- 0.000066 MHz**

| Quantity | Value |
|---|---|
| Regression estimate | 6.122806 MHz |
| Statistical 95 % interval | +/- 24 Hz |
| PC clock (assumed 10 ppm) | +/- 61 Hz |
| Same data with CLOCK_MONOTONIC_RAW | 6.122739 MHz (-11.1 ppm) |
| Fitted fixed latency | -0.007 +/- 0.031 ms |
| Timing residual (1 sigma) | 0.113 ms |
| Per-run mean (runs of 5 s or more, n=44) | 6.122809 MHz |
| Median / min / max | 6.122824 / 6.122476 / 6.123176 MHz |
| Standard deviation | 147 Hz |

## By instruction pattern

| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |
|---|---|--:|--:|--:|--:|
| nop | ROM | 17 | 6.122808 | 26 | +0 |
| djnz | ROM | 9 | 6.122887 | 161 | +13 |
| jp | ROM | 9 | 6.122830 | 161 | +4 |
| reg | ROM | 9 | 6.122690 | 161 | -19 |
| add16 | ROM | 8 | 6.122988 | 161 | +30 |
| ramrd | ROM | 8 | 6.122753 | 161 | -9 |
| ramwr | ROM | 7 | 6.122869 | 162 | +10 |
| romrd | ROM | 7 | 6.122900 | 162 | +15 |
| stack | ROM | 7 | 6.122765 | 162 | -7 |
| nop | RAM | 19 | 6.118934 | 13 | -632 |
| djnz | RAM | 7 | 6.121676 | 162 | -185 |
| jp | RAM | 7 | 6.121108 | 162 | -277 |
| reg | RAM | 7 | 6.119033 | 161 | -616 |
| add16 | RAM | 7 | 6.121511 | 162 | -212 |
| ramrd | RAM | 7 | 6.120497 | 162 | -377 |
| ramwr | RAM | 7 | 6.120475 | 162 | -381 |
| romrd | RAM | 7 | 6.120504 | 162 | -376 |
| stack | RAM | 7 | 6.121945 | 162 | -141 |

Spread between patterns: 663 ppm (quoted group consistent).

ROM vs RAM execution (ppm): nop +633, djnz +198, jp +281, reg +598, add16 +241, ramrd +369, ramwr +391, romrd +391, stack +134

Extra T-states per opcode fetch from RAM, relative to ROM: +0.0027 +/- 0.0000.

Fitted extra T-states per bus cycle (0 expected):

| Cycle | T | 95 % +/- |
|---|--:|--:|
| rom_M1 | +0.0002 | 0.0001 |
| rom_RD | +0.0001 | 0.0001 |
| rom_WR | +0.0001 | 0.0002 |
| ram_M1 | +0.0029 | 0.0001 |
| ram_RD | +0.0002 | 0.0001 |
| ram_WR | +0.0002 | 0.0002 |

## Stability (per pass)

| Pass | Minute | MHz | 95 % +/- Hz |
|--:|--:|--:|--:|
| 1 | 0.1 | 6.122860 | 71 |
| 2 | 5.5 | 6.122828 | 21 |
| 3 | 9.0 | 6.122801 | 53 |
| 4 | 14.4 | 6.122751 | 41 |

## Known systematic limits

- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.
- The reference is the PC clock, not a calibrated counter.
- Temperature and supply voltage are not measured.

## Rejected runs

- pass 1, add16 rom 1s: end mark out of order
- pass 5, ramwr rom 1s: capture ended during the run

## Link errors

- end record without matching start: ['E', '17', '1', '703', 1]
