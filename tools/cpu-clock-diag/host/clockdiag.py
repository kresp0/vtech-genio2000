#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""PC side of the Genio 2000 clock diagnostic. Python 3.9+, standard library only (Linux).

  clockdiag.py capture --unit A --power batteries     receive, store raw data, analyze
  clockdiag.py analyze  results/<session>             recompute from the stored raw data
  clockdiag.py compare  results/<s1> results/<s2> ...

The wire is one-way (Genio DATA0 -> adapter RXD). raw.csv is written once and never modified.
"""
import argparse, binascii, csv, datetime, glob, json, math, os, platform, select, statistics, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent / "plan.json"
MARK_START, MARK_END = 0xF1, 0xF2
MIN_GAP = 0.05          # s; the firmware leaves 150 ms of silence around every mark
CLOCKS = ("mono", "raw")

# ------------------------------------------------------------------ capture ----
def open_port(path):
    import termios, tty
    fd = os.open(path, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
    tty.setraw(fd)
    a = termios.tcgetattr(fd)
    a[2] = (a[2] & ~(termios.CSIZE | termios.PARENB | termios.CSTOPB | termios.CRTSCTS)) | termios.CS8 | termios.CLOCAL | termios.CREAD
    a[4] = a[5] = termios.B9600
    termios.tcsetattr(fd, termios.TCSANOW, a)
    termios.tcflush(fd, termios.TCIFLUSH)
    return fd

def candidates():
    return sorted(glob.glob("/dev/serial/by-id/*")) or sorted(glob.glob("/dev/ttyUSB*") + glob.glob("/dev/ttyACM*"))

def read_chunk(fd, timeout):
    """-> (mono_ns, raw_ns, bytes) or None. Timestamps are taken right after select() wakes."""
    if not select.select([fd], [], [], timeout)[0]:
        return None
    mono = time.clock_gettime_ns(time.CLOCK_MONOTONIC)
    raw = time.clock_gettime_ns(time.CLOCK_MONOTONIC_RAW)
    data = os.read(fd, 4096)
    if not data:
        raise OSError("serial device disappeared")
    return mono, raw, data

def detect(plan, wait=4.0):
    for path in candidates():
        try:
            fd = open_port(path)
        except OSError as e:
            print("%s: %s" % (path, e))
            continue
        buf, end = b"", time.monotonic() + wait
        while time.monotonic() < end:
            c = read_chunk(fd, 0.2)
            if c:
                buf += c[2]
        os.close(fd)
        for line in buf.split(b"\r\n"):
            f = check_line(line)
            if f and f[0] == "H":
                return path, f[3]
    raise SystemExit("No diagnostic firmware heard. The Genio must be showing its menu (it sends a beacon "
                     "every second). Check wiring and permissions (group dialout), or use --port.")

def ntp_synced():
    try:
        return subprocess.run(["timedatectl", "show", "-p", "NTPSynchronized", "--value"],
                              capture_output=True, text=True, timeout=5).stdout.strip() == "yes"
    except (OSError, subprocess.SubprocessError):
        return None

def capture(args):
    plan = json.loads(Path(args.plan).read_text())
    port = args.port
    if not port:
        port, bid = detect(plan)
        print("Found firmware build %s on %s" % (bid, port))
        if bid != plan["build_id"]:
            raise SystemExit("Build mismatch: cartridge %s, plan.json %s" % (bid, plan["build_id"]))
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    out = Path(args.out) / ("%s_%s" % (args.unit, stamp))
    out.mkdir(parents=True)
    meta = {"unit": args.unit, "power": args.power, "note": args.note, "port": port, "plan_build_id": plan["build_id"],
            "started_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "host": platform.platform(), "ntp_synchronized": ntp_synced(),
            "minutes_since_power_on_at_start": args.since_power_on}
    (out / "meta.json").write_text(json.dumps(meta, indent=1))
    (out / "plan.json").write_text(json.dumps(plan, indent=1))
    fd = open_port(port)
    print("Recording to %s. Now press 7 (quick) or 9 (full) on the Genio. Ctrl-C to stop." % out)
    buf, start, ends = b"", None, 0
    with open(out / "raw.csv", "x", newline="") as f:
        w = csv.writer(f)
        w.writerow(["mono_ns", "raw_ns", "hex"])
        last = time.monotonic()
        try:
            while True:
                c = read_chunk(fd, 1.0)
                if not c:
                    if start and time.monotonic() - last > 90:
                        print("90 s of silence: stopping.")
                        break
                    continue
                last = time.monotonic()
                w.writerow([c[0], c[1], c[2].hex()])
                f.flush()
                buf += c[2]
                *lines, buf = buf.split(b"\r\n")
                done = False
                for line in lines:
                    fields = check_line(line.lstrip(bytes([MARK_START, MARK_END])))
                    if not fields:
                        continue
                    if fields[0] == "S":
                        start = start or time.monotonic()
                    elif fields[0] == "E":
                        ends += 1
                        v = plan["variants"][int(fields[1])]
                        print("run %3d  %-5s %s %2ss  done" % (ends, v["pattern"], v["where"], fields[2]), flush=True)
                    elif fields[0] == "D":
                        done = True
                if done or (args.minutes and start and time.monotonic() - start > args.minutes * 60):
                    break
        except (KeyboardInterrupt, OSError) as e:
            print("stopped: %r" % e)
    os.close(fd)
    analyze_dir(out)

# ------------------------------------------------------------------ parsing ----
def check_line(line):
    """'body*CRC[,Pppqq]' -> fields (pass appended as last item when present), else None."""
    try:
        text = line.decode("ascii")
        body, rest = text.split("*")
        if binascii.crc_hqx(body.encode(), 0xFFFF) != int(rest[:4], 16):
            return None
        f = body.split(",")
        if rest[4:]:
            if len(rest) != 10 or rest[4:6] != ",P":
                return None
            p, q = int(rest[6:8], 16), int(rest[8:10], 16)
            if p ^ q != 0xFF:
                return None
            f.append(p)
        elif f[0] != "H":
            return None
        return f
    except (UnicodeDecodeError, ValueError):
        return None

def read_raw(path):
    with open(path, newline="") as f:
        r = csv.reader(f)
        next(r)
        for row in r:
            if len(row) == 3:
                yield int(row[0]), int(row[1]), bytes.fromhex(row[2])

def parse(chunks, plan):
    """chunks of (mono_ns, raw_ns, bytes) -> (runs, errors). Every B...E becomes one run, valid or not."""
    runs, errors = [], []
    buf, cur, t0 = bytearray(), None, None

    def drop(reason):
        nonlocal cur
        if cur:
            cur["reject"] = cur.get("reject") or reason
            runs.append(cur)
            cur = None

    def line(text, t):
        nonlocal cur
        f = check_line(text)
        if f is None:
            errors.append("bad line at %.3f s: %r" % (t, bytes(text)[:60]))
            if cur:
                cur["reject"] = cur.get("reject") or "corrupt line next to the run"
            return
        if f[0] in "HS" and f[-2 if f[0] == "S" else -1] != plan["build_id"]:
            raise SystemExit("Build mismatch between cartridge and plan.json")
        if f[0] == "B":
            drop("no end record")
            key = "%s,%s" % (f[1], f[2])
            if key not in plan["runs"] or plan["runs"][key]["n"] != int(f[3]):
                errors.append("unknown run %s" % f)
                return
            cur = {"key": key, "pass": f[4], "t_announce": t, "start": None, "end": None}
        elif f[0] == "E":
            if not cur or cur["key"] != "%s,%s" % (f[1], f[2]) or cur["pass"] != f[4]:
                errors.append("end record without matching start: %s" % f)
                drop("mismatched end record")
                return
            if not cur["start"] or not cur["end"]:
                drop("missing timing mark")
                return
            if t - cur["end_s"] < MIN_GAP:
                cur["reject"] = cur.get("reject") or "end record arrived with the mark (buffering)"
            runs.append(cur)
            cur = None

    for mono, raw, data in chunks:
        if t0 is None:
            t0 = mono
        t = (mono - t0) / 1e9
        marks = [b for b in data if b in (MARK_START, MARK_END)]
        for b in data:
            if b in (MARK_START, MARK_END):
                if buf:
                    errors.append("stray bytes before mark at %.3f s" % t)
                    buf.clear()
                if not cur:
                    errors.append("mark outside a run at %.3f s" % t)
                    continue
                if len(data) != 1 or len(marks) != 1:
                    cur["reject"] = cur.get("reject") or "mark shares a read with other bytes (buffering)"
                if b == MARK_START:
                    if cur["start"]:
                        cur["reject"] = "duplicate start mark"
                    if t - cur["t_announce"] < MIN_GAP:
                        cur["reject"] = cur.get("reject") or "start mark too close to its record (buffering)"
                    cur["start"] = (mono, raw)
                else:
                    if not cur["start"] or cur["end"]:
                        cur["reject"] = "end mark out of order"
                    cur["end"], cur["end_s"] = (mono, raw), t
            else:
                buf.append(b)
                if buf.endswith(b"\r\n"):
                    line(bytes(buf[:-2]), t)
                    buf.clear()
    drop("capture ended during the run")
    for r in runs:
        p = plan["runs"][r["key"]]
        v = plan["variants"][p["variant"]]
        r.update(variant=p["variant"], pattern=v["pattern"], where=v["where"], dur=p["dur"], n=p["n"],
                 T=p["T"], M1=p["M1"], RD=p["RD"], WR=p["WR"])
        if r["start"] and r["end"]:
            r["dt_mono"] = (r["end"][0] - r["start"][0]) / 1e9
            r["dt_raw"] = (r["end"][1] - r["start"][1]) / 1e9
            r["minutes"] = (r["start"][0] - t0) / 6e10
            if not 0.7 < r["T"] / plan["nominal_hz"] / max(r["dt_mono"], 1e-9) < 1.3:
                r["reject"] = r.get("reject") or "implausible duration"
    return runs, errors

# --------------------------------------------------------------- statistics ----
def invert(m):
    n = len(m)
    a = [row[:] + [float(i == j) for j in range(n)] for i, row in enumerate(m)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(a[r][c]))
        if abs(a[p][c]) < 1e-12:
            raise ValueError("singular design matrix")
        a[c], a[p] = a[p], a[c]
        a[c] = [x / a[c][c] for x in a[c]]
        for r in range(n):
            if r != c and a[r][c]:
                a[r] = [x - a[r][c] * y for x, y in zip(a[r], a[c])]
    return [row[n:] for row in a]

def ols(X, y):
    """Least squares -> (coefficients, standard errors, residuals, dof). Columns are rescaled internally."""
    k = len(X[0])
    sc = [max(abs(r[j]) for r in X) or 1.0 for j in range(k)]
    Z = [[r[j] / sc[j] for j in range(k)] for r in X]
    inv = invert([[sum(r[i] * r[j] for r in Z) for j in range(k)] for i in range(k)])
    xty = [sum(r[i] * v for r, v in zip(Z, y)) for i in range(k)]
    b = [sum(inv[i][j] * xty[j] for j in range(k)) for i in range(k)]
    res = [v - sum(bi * ri for bi, ri in zip(b, r)) for r, v in zip(Z, y)]
    dof = len(y) - k
    s2 = sum(e * e for e in res) / dof if dof > 0 else float("nan")
    return ([b[j] / sc[j] for j in range(k)], [math.sqrt(max(inv[j][j] * s2, 0)) / sc[j] for j in range(k)], res, dof)

def t95(dof):
    table = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145,
             2.131, 2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048,
             2.045, 2.042]
    if dof < 1:
        return float("nan")
    return table[dof - 1] if dof <= 30 else 1.96 + 2.4 / dof

def per_variant_fit(runs, clock):
    """dt = L + T / f_v : one latency, one frequency per pattern/location."""
    ids = sorted({r["variant"] for r in runs})
    X = [[1.0] + [r["T"] if r["variant"] == v else 0.0 for v in ids] for r in runs]
    b, se, res, dof = ols(X, [r["dt_" + clock] for r in runs])
    return ids, b, se, res, dof

def common_fit(runs, clock):
    """dt = L + T / f : the model used for the headline number."""
    b, se, res, dof = ols([[1.0, r["T"]] for r in runs], [r["dt_" + clock] for r in runs])
    f = 1 / b[1]
    return {"hz": f, "ci95_hz": t95(dof) * se[1] * f * f, "latency_s": b[0], "latency_ci95_s": t95(dof) * se[0],
            "resid_sd_s": math.sqrt(sum(e * e for e in res) / dof) if dof > 0 else None, "dof": dof}

def ram_fetch_fit(runs):
    """dt = L + (T + w * M1 if run from RAM) / f : is there a small cost per opcode fetch from RAM?"""
    try:
        b, se, _, dof = ols([[1.0, r["T"], r["M1"] if r["where"] == "ram" else 0.0] for r in runs],
                            [r["dt_mono"] for r in runs])
    except ValueError:
        return None
    if dof < 5:
        return None
    return {"wait_T": b[2] / b[1], "ci95": t95(dof) * se[2] / b[1]}

def screen_outliers(runs):
    """Residuals are taken against the per-variant model, so real differences between patterns survive."""
    notes = []
    for _ in range(3):
        good = [r for r in runs if not r.get("reject")]
        if len(good) < len({r["variant"] for r in good}) + 4:
            return notes
        _, _, _, res, _ = per_variant_fit(good, "mono")
        med = statistics.median(res)
        mad = statistics.median(abs(e - med) for e in res)
        limit = max(6 * 1.4826 * mad, 0.008)
        worst, r = max(zip((abs(e - med) for e in res), good), key=lambda x: x[0])
        if worst <= limit:
            break
        r["reject"] = "outlier: residual %.1f ms, limit %.1f ms" % (worst * 1e3, limit * 1e3)
    return notes

def wait_state_fit(runs):
    """dt = L + (T + w_m1*M1 + w_rd*RD + w_wr*WR) / f, with separate w for ROM and RAM execution."""
    names, X = [], []
    for where in ("rom", "ram"):
        names += ["%s_%s" % (where, c) for c in ("M1", "RD", "WR")]
    for r in runs:
        row = [1.0, float(r["T"])]
        for where in ("rom", "ram"):
            row += [float(r[c]) if r["where"] == where else 0.0 for c in ("M1", "RD", "WR")]
        X.append(row)
    try:
        b, se, _, dof = ols(X, [r["dt_mono"] for r in runs])
    except ValueError:
        return None
    if dof < 5:
        return None
    return {n: {"wait_T": b[i + 2] / b[1], "ci95": t95(dof) * se[i + 2] / b[1]} for i, n in enumerate(names)}

def analyze(runs, errors, meta, plan):
    screen_outliers(runs)
    good = [r for r in runs if not r.get("reject")]
    out = {"meta": meta, "plan_build_id": plan["build_id"], "runs_total": len(runs), "runs_valid": len(good),
           "runs_rejected": len(runs) - len(good), "errors": errors, "warnings": []}
    if len(good) < 4 or len({r["dur"] for r in good}) < 2:
        out["warnings"].append("Not enough valid runs of different length for a regression.")
        return out
    # If RAM execution is measurably slower than ROM, one common frequency is wrong: quote ROM runs only.
    w = out["ram_fetch"] = ram_fetch_fit(good)
    used = good
    significant = bool(w) and abs(w["wait_T"]) > max(3 * w["ci95"], 5e-4)
    rom_slower = significant and w["wait_T"] < 0      # stalls only slow things down: ROM cannot be the reference
    if significant and not rom_slower:
        rom_runs = [r for r in good if r["where"] == "rom"]
        if len({r["dur"] for r in rom_runs}) >= 2:
            used = rom_runs
            out["warnings"].append("Code in RAM runs at a different rate than code in ROM (%+.4f T per opcode fetch, "
                                   "cause unknown). The result below uses the ROM runs only." % w["wait_T"])
    out["fit_scope"] = "ROM runs only" if used is not good else "all runs"
    for clock in CLOCKS:
        out["fit_" + clock] = common_fit(used, clock)
    fit = out["fit_mono"]
    f, L = fit["hz"], fit["latency_s"]
    for r in good:
        r["hz"] = r["T"] / (r["dt_mono"] - L)
    long_ = [r["hz"] for r in used if r["dur"] >= 5] or [r["hz"] for r in used]
    out["samples"] = {"scope": "runs of 5 s or more" if any(r["dur"] >= 5 for r in used) else "all runs",
                      "n": len(long_), "mean": statistics.fmean(long_), "median": statistics.median(long_),
                      "min": min(long_), "max": max(long_),
                      "stdev": statistics.stdev(long_) if len(long_) > 1 else 0.0}
    ids, b, se, _, dof = per_variant_fit(good, "mono")
    out["variants"] = []
    for i, v in enumerate(ids):
        hz = 1 / b[i + 1]
        info = plan["variants"][v]
        out["variants"].append({"pattern": info["pattern"], "where": info["where"], "hz": hz,
                                "ci95_hz": t95(dof) * se[i + 1] * hz * hz, "ppm_vs_common": (hz / f - 1) * 1e6,
                                "runs": sum(r["variant"] == v for r in good)})
    rom = {x["pattern"]: x["hz"] for x in out["variants"] if x["where"] == "rom"}
    ram = {x["pattern"]: x["hz"] for x in out["variants"] if x["where"] == "ram"}
    out["rom_vs_ram_ppm"] = {p: (rom[p] / ram[p] - 1) * 1e6 for p in rom if p in ram}
    out["wait_states"] = wait_state_fit(good)
    spread = (max(x["hz"] for x in out["variants"]) / min(x["hz"] for x in out["variants"]) - 1) * 1e6
    out["pattern_spread_ppm"] = spread
    # one wait state on any bus cycle type would move at least one pattern by more than 4 %
    # Patterns are compared within the quoted group; the margin follows each pattern's uncertainty, floor 200 ppm.
    scope = [x for x in out["variants"] if used is good or x["where"] == "rom"]
    out["patterns_consistent"] = not rom_slower and all(abs(x["hz"] - f) <= max(2e-4 * f, 3 * x["ci95_hz"]) for x in scope)
    if not out["patterns_consistent"]:
        out["warnings"].append("Patterns disagree (%.0f ppm spread): wait states, bus stealing or a measurement "
                               "problem. The result must NOT be quoted as the clock." % spread)
    passes = {}
    for r in good:
        passes.setdefault(r["pass"], []).append(r)
    out["passes"] = []
    for p, rs in sorted(passes.items()):
        rs = [r for r in rs if used is good or r["where"] == "rom"]
        if len({r["dur"] for r in rs}) >= 2:
            x = common_fit(rs, "mono")
            out["passes"].append({"pass": p, "minute": min(r["minutes"] for r in rs), "hz": x["hz"], "ci95_hz": x["ci95_hz"]})
    synced = meta.get("ntp_synchronized")
    host_ppm = 10 if synced else 100
    ntp_vs_raw = (out["fit_raw"]["hz"] / f - 1) * 1e6
    sys_hz = f * host_ppm * 1e-6
    total = math.hypot(fit["ci95_hz"], sys_hz)
    out["uncertainty"] = {"statistical_95_hz": fit["ci95_hz"], "host_clock_assumed_ppm": host_ppm,
                          "host_clock_hz": sys_hz, "combined_hz": total, "mono_vs_raw_ppm": ntp_vs_raw}
    if not synced:
        out["warnings"].append("PC clock not confirmed as NTP synchronized: 100 ppm assumed for it.")
    if abs(L) > 0.01:
        out["warnings"].append("Fitted latency %.1f ms, expected close to 0." % (L * 1e3))
    # keep two digits of the uncertainty
    step = 10 ** (math.floor(math.log10(total)) - 1) if total > 0 else 1
    out["quoted"] = {"mhz": round(f / step) * step / 1e6, "pm_mhz": round(total / step) * step / 1e6,
                     "decimals": max(0, 6 - int(math.floor(math.log10(step))))}
    return out

# ------------------------------------------------------------------ reports ----
def report(res):
    m = res["meta"]
    o = ["# Clock diagnostic - unit %s" % m.get("unit"), "",
         "Power: %s. Started (UTC): %s. NTP synchronized: %s. Build %s." %
         (m.get("power"), m.get("started_utc"), m.get("ntp_synchronized"), res["plan_build_id"]),
         "Runs: %d valid, %d rejected." % (res["runs_valid"], res["runs_rejected"]), ""]
    o += ["> **WARNING:** %s" % w for w in res["warnings"]]
    if "fit_mono" not in res:
        return "\n".join(o) + "\n"
    q, u, s, f = res["quoted"], res["uncertainty"], res["samples"], res["fit_mono"]
    d = q["decimals"]
    title = "Effective execution frequency (equals the clock only if no uniform stall exists)"
    o += ["", "## Result", "", "Fitted on: %s." % res["fit_scope"], "", "%s: **%.*f MHz +/- %.*f MHz**" % (title, d, q["mhz"], d, q["pm_mhz"]), "",
          "| Quantity | Value |", "|---|---|",
          "| Regression estimate | %.6f MHz |" % (f["hz"] / 1e6),
          "| Statistical 95 %% interval | +/- %.0f Hz |" % u["statistical_95_hz"],
          "| PC clock (assumed %d ppm) | +/- %.0f Hz |" % (u["host_clock_assumed_ppm"], u["host_clock_hz"]),
          "| Same data with CLOCK_MONOTONIC_RAW | %.6f MHz (%+.1f ppm) |" % (res["fit_raw"]["hz"] / 1e6, u["mono_vs_raw_ppm"]),
          "| Fitted fixed latency | %.3f +/- %.3f ms |" % (f["latency_s"] * 1e3, f["latency_ci95_s"] * 1e3),
          "| Timing residual (1 sigma) | %.3f ms |" % (f["resid_sd_s"] * 1e3),
          "| Per-run mean (%s, n=%d) | %.6f MHz |" % (s["scope"], s["n"], s["mean"] / 1e6),
          "| Median / min / max | %.6f / %.6f / %.6f MHz |" % (s["median"] / 1e6, s["min"] / 1e6, s["max"] / 1e6),
          "| Standard deviation | %.0f Hz |" % s["stdev"], "",
          "## By instruction pattern", "", "| Pattern | Code in | Runs | MHz | 95 % +/- Hz | ppm vs common |", "|---|---|--:|--:|--:|--:|"]
    o += ["| %s | %s | %d | %.6f | %.0f | %+.0f |" % (x["pattern"], x["where"].upper(), x["runs"], x["hz"] / 1e6,
                                                      x["ci95_hz"], x["ppm_vs_common"]) for x in res["variants"]]
    o += ["", "Spread between patterns: %.0f ppm (%s)." % (res["pattern_spread_ppm"],
          "quoted group consistent" if res["patterns_consistent"] else "INCONSISTENT"),
          "", "ROM vs RAM execution (ppm): " + ", ".join("%s %+.0f" % kv for kv in res["rom_vs_ram_ppm"].items())]
    if res["ram_fetch"]:
        o += ["", "Extra T-states per opcode fetch from RAM, relative to ROM: %+.4f +/- %.4f." %
              (res["ram_fetch"]["wait_T"], res["ram_fetch"]["ci95"])]
    if res["wait_states"]:
        o += ["", "Fitted extra T-states per bus cycle (0 expected):", "", "| Cycle | T | 95 % +/- |", "|---|--:|--:|"]
        o += ["| %s | %+.4f | %.4f |" % (k, v["wait_T"], v["ci95"]) for k, v in res["wait_states"].items()]
    if res["passes"]:
        o += ["", "## Stability (per pass)", "", "| Pass | Minute | MHz | 95 % +/- Hz |", "|--:|--:|--:|--:|"]
        o += ["| %d | %.1f | %.6f | %.0f |" % (p["pass"], p["minute"], p["hz"] / 1e6, p["ci95_hz"]) for p in res["passes"]]
    o += ["", "## Known systematic limits", "",
          "- A stall that slows every bus and internal cycle by the same proportion cannot be told apart from a slower clock.",
          "- The reference is the PC clock, not a calibrated counter.", "- Temperature and supply voltage are not measured.", "",
          "## Rejected runs", ""]
    rej = [r for r in res["runs"] if r.get("reject")]
    o += ["- pass %s, %s %s %ds: %s" % (r["pass"], r["pattern"], r["where"], r["dur"], r["reject"]) for r in rej] or ["None."]
    if res["errors"]:
        o += ["", "## Link errors", ""] + ["- " + e for e in res["errors"][:50]]
    return "\n".join(o) + "\n"

def analyze_dir(d):
    d = Path(d)
    plan = json.loads((d / "plan.json").read_text())
    meta = json.loads((d / "meta.json").read_text())
    runs, errors = parse(read_raw(d / "raw.csv"), plan)
    res = analyze(runs, errors, meta, plan)
    res["runs"] = runs
    (d / "results.json").write_text(json.dumps(res, indent=1))
    cols = ["pass", "pattern", "where", "dur", "n", "T", "M1", "RD", "WR", "dt_mono", "dt_raw", "minutes", "hz", "reject"]
    with open(d / "runs.csv", "w", newline="") as f:
        w = csv.DictWriter(f, cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(runs)
    text = report(res)
    (d / "report.md").write_text(text)
    print(text.split("## By instruction pattern")[0])
    print("Full report: %s" % (d / "report.md"))
    return res

def compare(dirs):
    rows = []
    for d in dirs:
        r = json.loads((Path(d) / "results.json").read_text())
        if "fit_mono" not in r:
            print("skipping %s: no result" % d)
            continue
        rows.append(r)
    o = ["# Comparison", "", "| Unit | Power | Started (UTC) | MHz | +/- Hz | Valid runs | Patterns consistent |",
         "|---|---|---|--:|--:|--:|---|"]
    o += ["| %s | %s | %s | %.6f | %.0f | %d | %s |" % (r["meta"]["unit"], r["meta"]["power"],
          r["meta"]["started_utc"][:19], r["fit_mono"]["hz"] / 1e6, r["uncertainty"]["combined_hz"], r["runs_valid"],
          "yes" if r["patterns_consistent"] else "NO") for r in rows]
    if len(rows) > 1:
        o += ["", "Differences against the first row:", ""]
        a = rows[0]
        for r in rows[1:]:
            diff = r["fit_mono"]["hz"] - a["fit_mono"]["hz"]
            u = math.hypot(a["uncertainty"]["combined_hz"], r["uncertainty"]["combined_hz"])
            o.append("- %s/%s: %+.0f Hz (%+.0f ppm), %s" % (r["meta"]["unit"], r["meta"]["power"], diff,
                     diff / a["fit_mono"]["hz"] * 1e6, "larger than the combined uncertainty" if abs(diff) > u
                     else "within the combined uncertainty"))
    return "\n".join(o) + "\n"

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("capture")
    c.add_argument("--unit", required=True, help="identifier of the physical unit")
    c.add_argument("--power", required=True, choices=["batteries", "adapter"])
    c.add_argument("--port", help="serial device (autodetected from the beacon)")
    c.add_argument("--minutes", type=float, help="stop after this long (full mode)")
    c.add_argument("--since-power-on", type=float, help="minutes the Genio has been on")
    c.add_argument("--note", default="")
    c.add_argument("--out", default="results")
    c.add_argument("--plan", default=str(PLAN))
    a = sub.add_parser("analyze")
    a.add_argument("dir")
    m = sub.add_parser("compare")
    m.add_argument("dirs", nargs="+")
    m.add_argument("-o", "--output")
    args = ap.parse_args(argv)
    if args.cmd == "capture":
        capture(args)
    elif args.cmd == "analyze":
        analyze_dir(args.dir)
    else:
        text = compare(args.dirs)
        print(text)
        if args.output:
            Path(args.output).write_text(text)

if __name__ == "__main__":
    main()
