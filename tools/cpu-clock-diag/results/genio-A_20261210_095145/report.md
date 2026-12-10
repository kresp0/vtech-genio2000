# Clock diagnostic - unit genio-A

Power: batteries. Started (UTC): 2026-12-10T08:51:45.191188+00:00. NTP synchronized: True. Build 0A8721EC.
Runs: 36 valid, 0 rejected.

> **WARNING:** Code in RAM runs at a different rate than code in ROM (+0.0028 T per opcode fetch, cause unknown). The result below uses the ROM runs only.

## Result

Fitted on: ROM runs only.

Effective execution frequency (equals the clock only if no uniform stall exists): **6.12438 MHz +/- 0.00016 MHz**

| Quantity | Value |
|---|---|
| Regression estimate | 6.124381 MHz |
| Statistical 95 % interval | +/- 151 Hz |
| PC clock (assumed 10 ppm) | +/- 61 Hz |
| Same data with CLOCK_MONOTONIC_RAW | 6.124312 MHz (-11.2 ppm) |
| Fitted fixed latency | -0.049 +/- 0.109 ms |
| Timing residual (1 sigma) | 0.119 ms |
| Per-run mean (runs of 5 s or more, n=10) | 6.124386 MHz |
| Median / min / max | 6.124386 / 6.124021 / 6.124621 MHz |
| Standard deviation | 167 Hz |

## By instruction pattern

| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |
|---|---|--:|--:|--:|--:|
| nop | ROM | 2 | 6.124377 | 101 | -1 |
| djnz | ROM | 1 | 6.124624 | 218 | +40 |
| jp | ROM | 2 | 6.124435 | 218 | +9 |
| reg | ROM | 2 | 6.124383 | 218 | +0 |
| add16 | ROM | 2 | 6.124596 | 218 | +35 |
| ramrd | ROM | 2 | 6.124063 | 218 | -52 |
| ramwr | ROM | 2 | 6.124306 | 218 | -12 |
| romrd | ROM | 2 | 6.124379 | 218 | -0 |
| stack | ROM | 2 | 6.124323 | 218 | -9 |
| nop | RAM | 3 | 6.120432 | 102 | -645 |
| djnz | RAM | 2 | 6.123210 | 218 | -191 |
| jp | RAM | 2 | 6.122673 | 218 | -279 |
| reg | RAM | 2 | 6.120342 | 218 | -660 |
| add16 | RAM | 2 | 6.123056 | 218 | -216 |
| ramrd | RAM | 2 | 6.121896 | 218 | -406 |
| ramwr | RAM | 2 | 6.121963 | 218 | -395 |
| romrd | RAM | 2 | 6.122072 | 218 | -377 |
| stack | RAM | 2 | 6.123184 | 218 | -195 |

Spread between patterns: 700 ppm (quoted group consistent).

ROM vs RAM execution (ppm): nop +645, djnz +231, jp +288, reg +660, add16 +251, ramrd +354, ramwr +383, romrd +377, stack +186

Extra T-states per opcode fetch from RAM, relative to ROM: +0.0028 +/- 0.0001.

Fitted extra T-states per bus cycle (0 expected):

| Cycle | T | 95 % +/- |
|---|--:|--:|
| rom_M1 | +0.0003 | 0.0002 |
| rom_RD | +0.0002 | 0.0002 |
| rom_WR | +0.0003 | 0.0002 |
| ram_M1 | +0.0030 | 0.0002 |
| ram_RD | +0.0003 | 0.0002 |
| ram_WR | +0.0004 | 0.0002 |

## Stability (per pass)

| Pass | Minute | MHz | 95 % +/- Hz |
|--:|--:|--:|--:|
| 1 | 0.0 | 6.124381 | 151 |

## Known systematic limits

- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.
- The reference is the PC clock, not a calibrated counter.
- Temperature and supply voltage are not measured.

## Rejected runs

None.

## Link errors

- bad line at 0.014 s: b'12*0CCC,P01FE'
