#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Generates diag.s (CPU clock diagnostic cartridge, VTech Genio 2000) and plan.json.

plan.json is the single description the host uses: instruction listing, T-states and
bus cycles of every pattern, iteration counts, and the exact T-state distance between
the two timing marks. tests/test_firmware.py re-measures all of it with an independent
Z80 emulator; nothing here is trusted on its own.

UART transmitter: gen_cart_serial.tx_routine, copied unchanged from the validated dumper.
"""
import binascii, json, sys, zlib
from pathlib import Path
import gen_cart_serial as gs

VERSION = 1
NOMINAL = gs.CLOCK            # only used to choose iteration counts and delays
BAUD = 9600
RAM_CODE = 0xC000             # RAM copies of the kernels
VARS = 0xD000
SCRATCH = 0xD400              # data target of the RAM read/write patterns
ROM_RAMIMG = 0x9800           # where the RAM kernels are stored in the cartridge
MARK_START, MARK_END = 0xF1, 0xF2

# (T, M1 fetches, other memory reads, memory writes)
COST = {
    "nop": (4, 1, 0, 0), "inc c": (4, 1, 0, 0), "add a, c": (4, 1, 0, 0), "xor a, h": (4, 1, 0, 0),
    "ld h, l": (4, 1, 0, 0), "add hl, bc": (11, 1, 0, 0), "ld a, (hl)": (7, 1, 1, 0),
    "ld (hl), a": (7, 1, 0, 1), "ex (sp), hl": (19, 1, 2, 2), "jp": (10, 1, 2, 0),
    "djnz_taken": (13, 1, 1, 0), "djnz_fall": (8, 1, 1, 0), "dec de": (6, 1, 0, 0),
    "ld a, d": (4, 1, 0, 0), "or a, e": (4, 1, 0, 0), "jp nz": (10, 1, 2, 0),
    "ld b": (7, 1, 1, 0), "ld hl, nn": (10, 1, 2, 0), "push hl": (11, 1, 0, 2),
    "pop hl": (10, 1, 2, 0), "ret": (10, 1, 2, 0),
}

def add(*items):
    out = [0, 0, 0, 0]
    for cost, n in items:
        for i in range(4):
            out[i] += cost[i] * n
    return out

# name: (setup instructions, body instructions, needs push/pop)
PATTERNS = {
    "nop":   ([], ["nop"] * 32),
    "djnz":  ([], None),
    "jp":    ([], ["jp"] * 32),
    "reg":   ([], ["inc c", "add a, c", "xor a, h", "ld h, l"] * 8),
    "add16": ([], ["add hl, bc"] * 32),
    "ramrd": (["ld hl, #0x%04X" % SCRATCH], ["ld a, (hl)"] * 32),
    "ramwr": (["ld hl, #0x%04X" % SCRATCH], ["ld (hl), a"] * 32),
    "romrd": (["ld hl, #0x8000"], ["ld a, (hl)"] * 32),
    "stack": ([], ["ex (sp), hl"] * 32),
}
TARGET_ITER_T = 9000

def kernel(name, where):
    """-> (asm lines, info). Entry: DE = outer iteration count (1..65535)."""
    setup, body = PATTERNS[name]
    lab = "k_%s_%s" % (name, where)
    asm = ["%s:" % lab]
    pre = [0, 0, 0, 0]
    post = list(COST["ret"])
    for s in setup:
        asm.append("\t%s" % s)
        pre = add((pre, 1), (COST["ld hl, nn"], 1))
    if name == "stack":
        asm.append("\tpush hl")
        pre = add((pre, 1), (COST["push hl"], 1))
        post = add((post, 1), (COST["pop hl"], 1))
    asm.append("%s_o:" % lab)
    tail = add((COST["dec de"], 1), (COST["ld a, d"], 1), (COST["or a, e"], 1), (COST["jp nz"], 1))
    if name == "djnz":
        reps = 3
        for r in range(reps):
            asm += ["\tld b, #0", "%s_d%d:\tdjnz %s_d%d" % (lab, r, lab, r)]
        one = add((COST["ld b"], 1), (COST["djnz_taken"], 255), (COST["djnz_fall"], 1))
        it = add((one, reps), (tail, 1))
        inner = None
    else:
        one = add(*[(COST[i], 1) for i in body])
        inner = max(1, min(255, round(TARGET_ITER_T / (one[0] + 13))))
        asm += ["\tld b, #%d" % inner, "%s_i:" % lab]
        for n, ins in enumerate(body):
            if ins == "jp":
                asm += ["\tjp %s_j%d" % (lab, n), "%s_j%d:" % (lab, n)]
            else:
                asm.append("\t%s" % ins)
        asm.append("\tdjnz %s_i" % lab)
        it = add((COST["ld b"], 1), (one, inner), (COST["djnz_taken"], inner - 1),
                 (COST["djnz_fall"], 1), (tail, 1))
    asm += ["\tdec de", "\tld a, d", "\tor a, e", "\tjp nz, %s_o" % lab]
    if name == "stack":
        asm.append("\tpop hl")
    asm.append("\tret")
    return asm, {"inner": inner, "iter": it, "fixed": add((pre, 1), (post, 1))}

def tx_parts():
    """Transmitter asm plus T-states: before the first OUT, and from first OUT to end of RET."""
    _, lines, edges = gs.tx_routine(BAUD)
    asm = ["tx_9600:"] + [l.replace("_tx_ptr", "v_txptr").replace("_tx_len", "v_txlen") for l in lines[1:]
                          if not l.startswith("__endasm") and l]
    bit = NOMINAL / BAUD
    # ld hl,(nn)=16, ld de,(nn)=20, ld a,d=4, or e=4, ret z(not taken)=5, ld c,(hl)=7, ld a,#n=7
    before = 16 + 20 + 4 + 4 + 5 + 7 + 7
    tail, tail_t = gs.Gen().delay_near(round(bit))
    # edges[10] is the next start bit including the 14 T of the loop lead-in, which is not run after the last byte
    after = edges[10] - 14 + tail_t + 10
    return asm, before, after

TX_ASM, TX_BEFORE, TX_AFTER = tx_parts()
# between the two tx calls, all in the timed interval:
#   ld de,(v_n)=20, ld hl,(v_k)=16, call=17, jp (hl)=4, <kernel>, ld hl,#=10, ld (v_txptr),hl=16, call=17
GLUE_T = 20 + 16 + 17 + 4 + 10 + 16 + 17
OVERHEAD_T = TX_AFTER + GLUE_T + TX_BEFORE

VARIANTS = [(p, w) for w in ("rom", "ram") for p in PATTERNS]
DURATIONS = [1, 5, 10, 30, 60]

def schedules():
    base = [(v, d) for d in (1, 5) for v in range(len(VARIANTS))]
    nrom, nram = VARIANTS.index(("nop", "rom")), VARIANTS.index(("nop", "ram"))
    quick = base + [(nrom, 10), (nram, 10)]
    full = base + [(nrom, 10), (nram, 10), (nram, 30), (nrom, 30), (nram, 60)]
    return {"quick": quick, "full": full, "full_rev": full[::-1]}

def count_for(info, dur):
    n = round(dur * NOMINAL / info["iter"][0])
    assert 1 <= n <= 65535, ("counter overflow", n, dur)
    return n

def crc_line(body):
    return "%s*%04X" % (body, binascii.crc_hqx(body.encode(), 0xFFFF))

def make_plan():
    kernels, variants = {}, []
    for vid, (p, w) in enumerate(VARIANTS):
        asm, info = kernel(p, w)
        kernels[vid] = asm
        variants.append({"id": vid, "pattern": p, "where": w, **info})
    sched = schedules()
    runs = {}
    for v, d in sorted(set(sched["quick"] + sched["full"])):
        info = variants[v]
        n = count_for(info, d)
        T, M1, RD, WR = add((info["iter"], n), (info["fixed"], 1))
        runs["%d,%d" % (v, d)] = {"variant": v, "dur": d, "n": n, "T_kernel": T, "T": T + OVERHEAD_T,
                                  "M1": M1, "RD": RD, "WR": WR}
    plan = {"version": VERSION, "nominal_hz": NOMINAL, "baud": BAUD, "overhead_T": OVERHEAD_T,
            "variants": variants, "runs": runs,
            "schedules": {k: ["%d,%d" % x for x in v] for k, v in sched.items()}}
    # build id: covers the whole generated source (control code included) and the plan
    plan["build_id"] = "00000000"
    blob = asm_source(plan, kernels) + json.dumps(plan, sort_keys=True)
    plan["build_id"] = "%08X" % zlib.crc32(blob.encode())
    return plan, kernels

LCD_MAP = [0,1,2,3,8,9,10,11,12,13,14,15,24,25,26,27,28,29,30,31,
           64,65,66,67,72,73,74,75,76,77,78,79,88,89,90,91,92,93,94,95,
           4,5,6,7,16,17,18,19,20,21,22,23,32,33,34,35,36,37,38,39,
           68,69,70,71,80,81,82,83,84,85,86,87,96,97,98,99,100,101,102,103]

def asm_source(plan, kernels):
    ms_k = round((NOMINAL / 1000 - 29) / 26)
    V = VARS
    o = ["; generated by gen.py - do not edit", "\t.module diag"]
    for name, off in (("v_txptr", 0), ("v_txlen", 2), ("v_ms", 4), ("v_n", 6), ("v_k", 8), ("v_mode", 10),
                      ("v_pass", 11), ("v_idx", 12), ("v_cnt", 13), ("v_armed", 14), ("v_row", 15),
                      ("v_ent", 16), ("v_buf", 32)):
        o.append("%s = 0x%04X" % (name, V + off))
    o += ["\t.area _HEADER (ABS)", "\t.org 0x8000", "\t.db 0x55, 0xAA, 0x59, 0x45", "\tjp start"]
    o += ["\t.org 0x8010", "start:", "\tdi", "\tld sp, #0xDFF0", "\txor a, a", "\tout (0x10), a",
          # copy the RAM kernels and verify them
          "\tld hl, #0x%04X" % ROM_RAMIMG, "\tld de, #0x%04X" % RAM_CODE, "\tld bc, #ramlen", "\tldir",
          "\tld hl, #0x%04X" % ROM_RAMIMG, "\tld de, #0x%04X" % RAM_CODE, "\tld bc, #ramlen",
          "vfy:\tld a, (de)", "\tcp a, (hl)", "\tjp nz, vfail", "\tinc hl", "\tinc de", "\tdec bc",
          "\tld a, b", "\tor a, c", "\tjp nz, vfy",
          "\tcall lcd_init", "\txor a, a", "\tld (v_armed), a",
          "menu:", "\tld a, #0", "\tld hl, #s_title", "\tcall lcd_line",
          "\tld a, #1", "\tld hl, #s_k7", "\tcall lcd_line",
          "\tld a, #2", "\tld hl, #s_k9", "\tcall lcd_line",
          "\tld a, #3", "\tld hl, #s_off", "\tcall lcd_line",
          "beacon:", "\tld hl, #s_hello", "\tcall puts",
          "\tld a, #100", "\tld (v_cnt), a",
          "wait:", "\tcall off_poll",
          # key 7: column bit 4, key 9: column bit 5, both row bit 1 (as in the dumper)
          "\tld a, #0x10", "\tcall scan", "\tld b, #1", "\tjp z, chosen",
          "\tld a, #0x20", "\tcall scan", "\tld b, #2", "\tjp z, chosen",
          "\tld de, #10", "\tcall delay", "\tld hl, #v_cnt", "\tdec (hl)", "\tjp nz, wait", "\tjp beacon",
          "chosen:", "\tld a, b", "\tld (v_mode), a", "\txor a, a", "\tld (v_pass), a",
          "\tld a, #1", "\tld hl, #s_running", "\tcall lcd_line",
          "\tld a, #2", "\tld hl, #s_blank", "\tcall lcd_line",
          "passloop:", "\tld hl, #v_pass", "\tinc (hl)",
          "\tld a, (v_mode)", "\tcp a, #1", "\tjp z, pq",
          "\tld hl, #s_s_full", "\tcall puts", "\tcall put_pass",
          "\tld a, (v_pass)", "\tand a, #1", "\tjp z, prev",
          "\tld ix, #sch_full", "\tld a, #%d" % len(plan["schedules"]["full"]), "\tjp go",
          "prev:\tld ix, #sch_full_rev", "\tld a, #%d" % len(plan["schedules"]["full_rev"]), "\tjp go",
          "pq:\tld hl, #s_s_quick", "\tcall puts", "\tcall put_pass",
          "\tld ix, #sch_quick", "\tld a, #%d" % len(plan["schedules"]["quick"]),
          "go:\tld (v_idx), a",
          "runloop:", "\tcall off_poll",
          "\tld l, 0 (ix)", "\tld h, 1 (ix)", "\tld (v_ent), hl",
          # entry: dw kernel, count, B line, E line, LCD text
          "\tld a, #2", "\tld e, #8", "\tcall field", "\tcall lcd_line",
          "\tld e, #4", "\tcall field", "\tcall puts", "\tcall put_pass",
          "\tld e, #0", "\tcall field", "\tld (v_k), hl",
          "\tld e, #2", "\tcall field", "\tld (v_n), hl",
          "\tld hl, #1", "\tld (v_txlen), hl", "\tld hl, #s_mark1", "\tld (v_txptr), hl",
          "\tld de, #150", "\tcall delay",
          # ---- timed section ----
          "\tcall tx_9600",
          "\tld de, (v_n)", "\tld hl, (v_k)", "\tcall callhl",
          "\tld hl, #s_mark2", "\tld (v_txptr), hl", "\tcall tx_9600",
          # -----------------------
          "\tld de, #150", "\tcall delay",
          "\tld e, #6", "\tcall field", "\tcall puts", "\tcall put_pass",
          "\tld de, #50", "\tcall delay",
          "\tinc ix", "\tinc ix", "\tld hl, #v_idx", "\tdec (hl)", "\tjp nz, runloop",
          "\tld a, (v_mode)", "\tcp a, #1", "\tjp nz, passloop",
          "\tld hl, #s_done", "\tcall puts", "\tcall put_pass",
          "\tld a, #1", "\tld hl, #s_fin", "\tcall lcd_line",
          "\tld a, #2", "\tld hl, #s_off", "\tcall lcd_line",
          "fin:\tcall off_poll", "\tld de, #20", "\tcall delay", "\tjp fin",
          "vfail:\tcall lcd_init", "\tld a, #0", "\tld hl, #s_vfail", "\tcall lcd_line", "\tjp fin",
          "callhl:\tjp (hl)",
          # HL = word at offset E of the current schedule entry (preserves A)
          "field:\tld hl, (v_ent)", "\tld d, #0", "\tadd hl, de", "\tld e, (hl)", "\tinc hl", "\tld d, (hl)",
          "\tex de, hl", "\tret",
          # send zero-terminated string at HL
          "puts:\tld (v_txptr), hl", "\tld bc, #0",
          "puts1:\tld a, (hl)", "\tor a, a", "\tjp z, puts2", "\tinc hl", "\tinc bc", "\tjp puts1",
          "puts2:\tld (v_txlen), bc", "\tjp tx_9600",
          # ",Ppp~~\r\n": pass number and its complement
          "put_pass:", "\tld hl, #v_buf", "\tld (hl), #0x2C", "\tinc hl", "\tld (hl), #0x50", "\tinc hl",
          "\tld a, (v_pass)", "\tcall hex2", "\tld a, (v_pass)", "\tcpl", "\tcall hex2",
          "\tld (hl), #13", "\tinc hl", "\tld (hl), #10", "\tinc hl", "\tld (hl), #0",
          "\tld hl, #v_buf", "\tjp puts",
          "hex2:\tld c, a", "\trrca", "\trrca", "\trrca", "\trrca", "\tcall hex1", "\tld a, c",
          "hex1:\tand a, #0x0F", "\tcp a, #10", "\tjr c, hex1a", "\tadd a, #7",
          "hex1a:\tadd a, #0x30", "\tld (hl), a", "\tinc hl", "\tret",
          # busy wait of DE milliseconds
          "delay:", "d1:\tld bc, #%d" % ms_k, "d2:\tdec bc", "\tld a, b", "\tor a, c", "\tjr nz, d2",
          "\tdec de", "\tld a, d", "\tor a, e", "\tjp nz, d1", "\tret",
          # LCD, same sequence as the dumper
          "lcd_cmd:\tout (0x0A), a", "\tpush bc", "\tpush de", "\tld de, #2", "\tcall delay",
          "\tpop de", "\tpop bc", "\tret",
          "lcd_init:", "\tld de, #20", "\tcall delay", "\tld b, #4",
          "li1:\tld a, #0x38", "\tcall lcd_cmd", "\tld de, #5", "\tpush bc", "\tcall delay", "\tpop bc", "\tdjnz li1",
          "\tld a, #0x01", "\tcall lcd_cmd", "\tld a, #0x02", "\tcall lcd_cmd", "\tld a, #0x0C",
          "\tcall lcd_cmd", "\tld a, #0x06", "\tjp lcd_cmd",
          # A = row, HL = zero-terminated text, padded to 20 columns
          "lcd_line:", "\tpush hl", "\tld e, a", "\tadd a, a", "\tadd a, a", "\tadd a, e", "\tadd a, a",
          "\tadd a, a", "\tld e, a", "\tld d, #0", "\tld hl, #lcdmap", "\tadd hl, de", "\tex de, hl",
          "\tpop hl", "\tld b, #20",
          "ll1:\tld a, (de)", "\tor a, #0x80", "\tcall lcd_cmd", "\tinc de",
          "\tld a, (hl)", "\tor a, a", "\tjr nz, ll2", "\tld a, #0x20", "\tjr ll3",
          "ll2:\tinc hl",
          "ll3:\tout (0x0B), a", "\tpush bc", "\tpush de", "\tld de, #1", "\tcall delay", "\tpop de",
          "\tpop bc", "\tdjnz ll1", "\tret",
          # key matrix: A = column mask; Z set if pressed. Bit 0 (DATA0) stays low.
          "scan:\tout (0x10), a"] + ["\tnop"] * 12 + [
          "\tin a, (0x10)", "\tand a, #0x02", "\tpush af", "\txor a, a", "\tout (0x10), a", "\tpop af", "\tret",
          # OFF: column 7, read on port 0x11 bit 1; hardware-validated power-off write
          "off_poll:", "\tcall off_read", "\tjr z, off_dn", "\tld a, #1", "\tld (v_armed), a", "\tret",
          "off_dn:\tld a, (v_armed)", "\tor a, a", "\tret z", "\tld de, #20", "\tcall delay",
          "\tcall off_read", "\tret nz", "\tdi", "\tld a, #0x01", "\tout (0x12), a",
          "off_h:\thalt", "\tjr off_h",
          "off_read:\tld a, #0x80", "\tout (0x10), a"] + ["\tnop"] * 12 + [
          "\tin a, (0x11)", "\tand a, #0x02", "\tpush af", "\txor a, a", "\tout (0x10), a", "\tpop af", "\tret"]
    o += TX_ASM
    for v in plan["variants"]:
        if v["where"] == "rom":
            o += kernels[v["id"]]
    # data
    o.append("lcdmap:\t.db " + ", ".join(map(str, LCD_MAP)))
    def s(label, text):
        o.append('%s:\t.ascii "%s"' % (label, text))
        o.append("\t.db 0")
    def sline(label, body):
        s(label, crc_line(body))
    o += ["s_mark1:\t.db 0x%02X" % MARK_START, "s_mark2:\t.db 0x%02X" % MARK_END]
    s("s_title", "CLOCK DIAG v%d %s" % (VERSION, plan["build_id"][:4]))
    s("s_k7", "7 = QUICK  (3 MIN)")
    s("s_k9", "9 = FULL  (LOOPS)")
    s("s_off", "OFF = POWER OFF")
    s("s_running", "HOLD OFF TO STOP")
    s("s_fin", "FINISHED.")
    s("s_blank", "")
    s("s_vfail", "RAM COPY FAILED")
    # the hello line is sent without pass suffix, so it ends with CR LF itself
    o += ['s_hello:\t.ascii "%s"' % crc_line("H,CLKDIAG,%d,%s" % (VERSION, plan["build_id"])),
          "\t.db 13, 10, 0"]
    sline("s_s_quick", "S,quick,%s" % plan["build_id"])
    sline("s_s_full", "S,full,%s" % plan["build_id"])
    sline("s_done", "D,%s" % plan["build_id"])
    for key, r in plan["runs"].items():
        v = plan["variants"][r["variant"]]
        tag = "r%d_%d" % (r["variant"], r["dur"])
        sline("b_" + tag, "B,%d,%d,%d" % (r["variant"], r["dur"], r["n"]))
        sline("e_" + tag, "E,%d,%d,%d" % (r["variant"], r["dur"], r["n"]))
        s("l_" + tag, "%s %s %ds" % (v["pattern"].upper(), v["where"].upper(), r["dur"]))
        kl = "k_%s_%s" % (v["pattern"], v["where"])
        o.append("%s:\t.dw %s, %d, b_%s, e_%s, l_%s" % (tag, kl, r["n"], tag, tag, tag))
    for name, keys in plan["schedules"].items():
        o.append("sch_%s:" % name)
        o += ["\t.dw r%d_%d" % tuple(map(int, k.split(","))) for k in keys]
    o.append("rom_end:")
    # RAM kernels, linked at their execution address
    o += ["\t.area _RAMK (ABS)", "\t.org 0x%04X" % RAM_CODE, "ram_start:"]
    for v in plan["variants"]:
        if v["where"] == "ram":
            o += kernels[v["id"]]
    o += ["ram_end:", "ramlen = ram_end - ram_start"]
    return "\n".join(o) + "\n"

def main(out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    plan, kernels = make_plan()
    (out / "diag.s").write_text(asm_source(plan, kernels))
    (out / "plan.json").write_text(json.dumps(plan, indent=1))
    print("build_id", plan["build_id"], "overhead_T", plan["overhead_T"])

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "build")
