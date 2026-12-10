# SPDX-License-Identifier: GPL-3.0-or-later
"""The real image on an independent emulator: cycle counts, protocol, ports, keys."""
import json
import pytest
import clockdiag as cd
from emu import Emu, ROOT

PLAN = json.loads((ROOT / "plan.json").read_text())
CLOCK = 6144000        # deliberately different from the nominal used to build

def boot(key):
    e = Emu()
    e.run(10_000_000)
    e.key = key
    e.run(1_000_000)
    e.key = None
    return e

def until(e, text, limit=3000):
    for _ in range(limit):
        e.run(5_000_000)
        if text in bytes(b for _, b in e.uart()[-200:]):
            return
    raise AssertionError("not seen: %r" % text)

def chunks(uart):
    """What an ideal PC would record: one read per mark, one per line."""
    buf = bytearray()
    for t, b in uart:
        buf.append(b)
        if b in (0xF1, 0xF2) or buf.endswith(b"\r\n"):
            ns = round((t + 10 * CLOCK / 9600) / CLOCK * 1e9)
            yield ns, ns, bytes(buf)
            buf.clear()

@pytest.fixture(scope="module")
def full_pass():
    e = boot("9")
    until(e, b",P02FD\r\nB,", limit=4000)
    return e

def test_every_run_matches_the_cycle_count(full_pass):
    uart = full_pass.uart()
    marks = [(t, b) for t, b in uart if b in (0xF1, 0xF2)]
    keys = PLAN["schedules"]["full"]
    assert len(marks) >= 2 * len(keys)
    for i, k in enumerate(keys):
        (t1, a), (t2, b) = marks[2 * i], marks[2 * i + 1]
        assert (a, b) == (0xF1, 0xF2)
        assert t2 - t1 == PLAN["runs"][k]["T"], k

def test_host_recovers_the_emulated_clock(full_pass):
    runs, errors = cd.parse(chunks(full_pass.uart()), PLAN)
    runs = [r for r in runs if r["pass"] == 1]
    assert not errors
    res = cd.analyze(runs, errors, {"ntp_synchronized": True}, PLAN)
    assert res["runs_valid"] == len(PLAN["schedules"]["full"]) and res["patterns_consistent"]
    assert res["fit_mono"]["hz"] == pytest.approx(CLOCK, abs=1)
    assert all(abs(w["wait_T"]) < 1e-4 for w in res["wait_states"].values())

def test_only_known_ports_are_written(full_pass):
    assert full_pass.ports == {0x0A, 0x0B, 0x10, 0x11}

def test_off_key_powers_off():
    e = boot("9")
    e.key = "off"
    for _ in range(100):
        e.run(5_000_000)
        if e.power_off:
            break
    assert e.power_off

def test_quick_mode_finishes():
    e = boot("7")
    until(e, b"D," + PLAN["build_id"].encode(), limit=3000)
    runs, errors = cd.parse(chunks(e.uart()), PLAN)
    assert not errors and len(runs) == len(PLAN["schedules"]["quick"]) and not any(r.get("reject") for r in runs)

def test_counters_do_not_overflow():
    assert all(1 <= r["n"] <= 65535 for r in PLAN["runs"].values())

def test_images():
    img = (ROOT / "build" / "clockdiag_8K.bin").read_bytes()
    assert len(img) == 8192 and img[:7] == bytes([0x55, 0xAA, 0x59, 0x45, 0xC3, 0x10, 0x80])
    assert (ROOT / "build" / "clockdiag_M27C512_64K.bin").read_bytes() == img * 8
    assert (ROOT / "build" / "clockdiag_AT28C256_32K.bin").read_bytes() == img * 4
