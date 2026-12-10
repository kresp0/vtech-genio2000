# SPDX-License-Identifier: GPL-3.0-or-later
"""Synthetic captures: latency, jitter, wait states, loss, buffering, corruption."""
import binascii, json, os, random, subprocess, sys, threading, time
import pytest
import clockdiag as cd
from emu import ROOT

PLAN = json.loads((ROOT / "plan.json").read_text())

def line(body, p=None):
    s = "%s*%04X" % (body, binascii.crc_hqx(body.encode(), 0xFFFF))
    if p is not None:
        s += ",P%02X%02X" % (p, p ^ 0xFF)
    return s.encode() + b"\r\n"

def synth(hz=6131790.0, passes=2, jitter=0.001, delay=0.003, waits=None, seed=1, mutate=None, ppm_raw=0.0):
    rnd = random.Random(seed)
    t, out, i = 1.0, [], 0
    for p in range(1, passes + 1):
        for key in PLAN["schedules"]["full"]:
            r = PLAN["runs"][key]
            v = PLAN["variants"][r["variant"]]
            T = r["T"] + (waits(v["where"], r) if waits else 0)
            body = "%s,%d" % (key, r["n"])
            items = [[t, line("B," + body, p)], [t + 0.2, b"\xf1"], [t + 0.2 + T / hz, b"\xf2"],
                     [t + 0.4 + T / hz, line("E," + body, p)]]
            for x in items:
                x[0] += delay + abs(rnd.gauss(0, jitter))
            if mutate:
                items = mutate(i, items)
            out += items
            t += 0.6 + T / hz
            i += 1
    return [(int(a * 1e9), int(a * (1 + ppm_raw * 1e-6) * 1e9), d) for a, d in out]

def run(chunks, meta=None):
    runs, errors = cd.parse(chunks, PLAN)
    res = cd.analyze(runs, errors, meta or {"ntp_synchronized": True}, PLAN)
    res["runs"] = runs
    return res

@pytest.mark.parametrize("hz", [6131790.0, 6144000.0, 6048000.0])
def test_recovers_known_frequency(hz):
    res = run(synth(hz))
    f = res["fit_mono"]
    assert res["runs_rejected"] == 0
    assert abs(f["hz"] - hz) < max(3 * f["ci95_hz"], 100)
    assert abs(f["hz"] / hz - 1) < 50e-6
    assert abs(f["latency_s"]) < 0.001

def test_fixed_asymmetric_latency_goes_to_the_intercept():
    def late_end(i, it):
        it[2][0] += 0.004
        return it
    res = run(synth(mutate=late_end))
    assert res["fit_mono"]["latency_s"] == pytest.approx(0.004, abs=5e-4)
    assert res["fit_mono"]["hz"] == pytest.approx(6131790, rel=50e-6)

def test_raw_clock_reported_separately():
    res = run(synth(ppm_raw=40))
    assert res["uncertainty"]["mono_vs_raw_ppm"] == pytest.approx(-40, abs=1)

@pytest.mark.parametrize("where", ["rom", "ram"])
def test_detects_one_wait_state_per_opcode_fetch(where):
    res = run(synth(waits=lambda w, r: r["M1"] if w == where else 0))
    if where == "rom":
        assert not res["patterns_consistent"]
    else:                                        # ROM is clean, so it can still be quoted
        assert res["fit_scope"] == "ROM runs only"
        assert res["fit_mono"]["hz"] == pytest.approx(6131790, rel=100e-6)
    assert res["wait_states"][where + "_M1"]["wait_T"] == pytest.approx(1, abs=0.05)
    assert res["warnings"]

def test_outlier_is_discarded_and_justified():
    def spike(i, it):
        if i == 7:
            it[2][0] += 0.1
        return it
    res = run(synth(mutate=spike))
    bad = [r for r in res["runs"] if r.get("reject")]
    assert len(bad) == 1 and bad[0]["reject"].startswith("outlier")

@pytest.mark.parametrize("kind", ["lost_start", "lost_end_record", "coalesced", "corrupt"])
def test_link_faults_are_detected(kind):
    def fault(i, it):
        if i != 5:
            return it
        if kind == "lost_start":
            del it[1]
        elif kind == "lost_end_record":
            del it[3]
        elif kind == "coalesced":
            return [it[0], it[1], [it[3][0], it[2][1] + it[3][1]]]
        else:
            it[0][1] = it[0][1].replace(b"B,", b"B;")
        return it
    res = run(synth(mutate=fault))
    assert res["runs_rejected"] + len(res["errors"]) >= 1
    assert res["runs_valid"] == 2 * len(PLAN["schedules"]["full"]) - 1
    assert res["fit_mono"]["hz"] == pytest.approx(6131790, rel=50e-6)

def test_capture_through_a_pty(tmp_path):
    """The real receive path: termios, timestamps, raw.csv, report and compare."""
    master, slave = os.openpty()
    p = subprocess.Popen([sys.executable, str(ROOT / "host" / "clockdiag.py"), "capture", "--unit", "T", "--power",
                          "batteries", "--port", os.ttyname(slave), "--out", str(tmp_path)],
                         stdout=subprocess.PIPE, text=True)
    while "press 7" not in p.stdout.readline():
        pass
    os.write(master, line("S,quick," + PLAN["build_id"], 1))
    hz = 6131790
    for key in [k for k in PLAN["schedules"]["quick"] if PLAN["runs"][k]["dur"] == 1][:3] + ["0,5"]:
        r = PLAN["runs"][key]
        body = "%s,%d" % (key, r["n"])
        os.write(master, line("B," + body, 1))
        time.sleep(0.12)
        os.write(master, b"\xf1")
        t = time.monotonic()
        while time.monotonic() - t < r["T"] / hz:
            time.sleep(0.0002)
        os.write(master, b"\xf2")
        time.sleep(0.12)
        os.write(master, line("E," + body, 1))
        time.sleep(0.05)
    os.write(master, line("D," + PLAN["build_id"], 1))
    p.communicate(timeout=30)
    d = next(tmp_path.iterdir())
    res = json.loads((d / "results.json").read_text())
    assert res["runs_valid"] >= 3 and (d / "report.md").exists() and (d / "runs.csv").exists()
    assert res["fit_mono"]["hz"] == pytest.approx(hz, rel=0.01)
    assert "| T |" in cd.compare([d, d])

def test_noisy_quick_capture_is_not_reported_as_wait_states():
    for seed in range(20):
        assert run(synth(passes=1, jitter=0.003, seed=seed))["patterns_consistent"], seed

def test_small_ram_only_stall_is_found_and_rom_is_quoted():
    """Pattern seen on the first real unit: about 0.0027 T per opcode fetch from RAM."""
    res = run(synth(passes=1, jitter=0.0001, waits=lambda w, r: 0.0027 * r["M1"] if w == "ram" else 0))
    assert res["fit_scope"] == "ROM runs only" and res["patterns_consistent"]
    assert res["ram_fetch"]["wait_T"] == pytest.approx(0.0027, abs=3e-4)
    assert res["fit_mono"]["hz"] == pytest.approx(6131790, abs=300)
    assert any("RAM" in w for w in res["warnings"])
