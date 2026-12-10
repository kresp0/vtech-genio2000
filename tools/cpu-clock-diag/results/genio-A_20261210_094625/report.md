# Clock diagnostic - unit genio-A

Power: batteries. Started (UTC): 2026-12-10T08:46:25.178427+00:00. NTP synchronized: True. Build 0A8721EC.
Runs: 37 valid, 0 rejected.

> **WARNING:** Code in RAM runs at a different rate than code in ROM (+0.0027 T per opcode fetch, cause unknown). The result below uses the ROM runs only.

## Result

Fitted on: ROM runs only.

Effective execution frequency (equals the clock only if no uniform stall exists): **6.12456 MHz +/- 0.00010 MHz**

| Quantity | Value |
|---|---|
| Regression estimate | 6.124558 MHz |
| Statistical 95 % interval | +/- 83 Hz |
| PC clock (assumed 10 ppm) | +/- 61 Hz |
| Same data with CLOCK_MONOTONIC_RAW | 6.124489 MHz (-11.2 ppm) |
| Fitted fixed latency | -0.002 +/- 0.058 ms |
| Timing residual (1 sigma) | 0.068 ms |
| Per-run mean (runs of 5 s or more, n=10) | 6.124561 MHz |
| Median / min / max | 6.124561 / 6.124391 / 6.124775 MHz |
| Standard deviation | 104 Hz |

## By instruction pattern

| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |
|---|---|--:|--:|--:|--:|
| nop | ROM | 2 | 6.124549 | 103 | -1 |
| djnz | ROM | 2 | 6.124588 | 223 | +5 |
| jp | ROM | 2 | 6.124587 | 223 | +5 |
| reg | ROM | 2 | 6.124647 | 223 | +15 |
| add16 | ROM | 2 | 6.124784 | 223 | +37 |
| ramrd | ROM | 2 | 6.124403 | 223 | -25 |
| ramwr | ROM | 2 | 6.124506 | 223 | -8 |
| romrd | ROM | 2 | 6.124590 | 223 | +5 |
| stack | ROM | 2 | 6.124499 | 223 | -10 |
| nop | RAM | 3 | 6.120648 | 104 | -638 |
| djnz | RAM | 2 | 6.123493 | 223 | -174 |
| jp | RAM | 2 | 6.122953 | 223 | -262 |
| reg | RAM | 2 | 6.120922 | 222 | -594 |
| add16 | RAM | 2 | 6.123087 | 223 | -240 |
| ramrd | RAM | 2 | 6.122225 | 223 | -381 |
| ramwr | RAM | 2 | 6.122239 | 223 | -379 |
| romrd | RAM | 2 | 6.122275 | 223 | -373 |
| stack | RAM | 2 | 6.123713 | 223 | -138 |

Spread between patterns: 676 ppm (quoted group consistent).

ROM vs RAM execution (ppm): nop +637, djnz +179, jp +267, reg +608, add16 +277, ramrd +356, ramwr +370, romrd +378, stack +128

Extra T-states per opcode fetch from RAM, relative to ROM: +0.0027 +/- 0.0001.

Fitted extra T-states per bus cycle (0 expected):

| Cycle | T | 95 % +/- |
|---|--:|--:|
| rom_M1 | +0.0001 | 0.0002 |
| rom_RD | +0.0002 | 0.0002 |
| rom_WR | +0.0002 | 0.0002 |
| ram_M1 | +0.0029 | 0.0002 |
| ram_RD | +0.0001 | 0.0002 |
| ram_WR | +0.0001 | 0.0002 |

## Stability (per pass)

| Pass | Minute | MHz | 95 % +/- Hz |
|--:|--:|--:|--:|
| 1 | 0.0 | 6.124558 | 83 |

## Known systematic limits

- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.
- The reference is the PC clock, not a calibrated counter.
- Temperature and supply voltage are not measured.

## Rejected runs

None.

## Link errors

- mark outside a run at 0.000 s
- mark outside a run at 1.003 s
- end record without matching start: ['E', '0', '1', '678', 1]
