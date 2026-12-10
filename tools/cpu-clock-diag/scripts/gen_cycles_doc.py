#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Writes CYCLES.md from the same data the firmware is generated from."""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "firmware"))
import gen
plan, kernels = gen.make_plan()
o = ["# Kernels and T-state counts (generated, do not edit)", "",
     "Entry: DE = N. Total kernel T = N * T_iter + T_fixed. Mark-to-mark T = kernel T + %d" % gen.OVERHEAD_T,
     "(transmitter after its first OUT %d, glue %d, transmitter before its first OUT %d)." % (gen.TX_AFTER, gen.GLUE_T, gen.TX_BEFORE),
     "T_iter includes `ld b`, every DJNZ (13 T taken, 8 T on the last pass) and `dec de / ld a,d / or e / jp nz` (24 T).",
     "No Z80 wait states are assumed; no prefixed or I/O instructions are used.", "",
     "## Per iteration", "", "| Pattern | Inner loops | T | M1 | mem read | mem write | fixed T |", "|---|--:|--:|--:|--:|--:|--:|"]
for v in plan["variants"]:
    if v["where"] == "rom":
        o.append("| %s | %s | %d | %d | %d | %d | %d |" % (v["pattern"], v["inner"] or "3 x djnz 256", *v["iter"], v["fixed"][0]))
o += ["", "## Runs", "", "| Pattern | In | s (approx.) | N | kernel T | mark-to-mark T |", "|---|---|--:|--:|--:|--:|"]
for r in plan["runs"].values():
    v = plan["variants"][r["variant"]]
    o.append("| %s | %s | %d | %d | %d | %d |" % (v["pattern"], v["where"].upper(), r["dur"], r["n"], r["T_kernel"], r["T"]))
o += ["", "## Source (ROM copy; the RAM copy is the same code linked at 0xC000)", ""]
for v in plan["variants"]:
    if v["where"] == "rom":
        src = kernels[v["id"]]
        short, i = [], 0
        while i < len(src):
            j = i
            while j < len(src) and src[j] == src[i]:
                j += 1
            if v["pattern"] == "jp" and src[i].startswith("\tjp k_"):
                short.append("\tjp next          ; x32, each to the following instruction")
                while src[i].startswith("\tjp k_"):
                    i += 2
                continue
            short.append(src[i] + ("          ; x%d" % (j - i) if j - i > 1 else ""))
            i = j
        o += ["### %s" % v["pattern"], "```", *short, "```", ""]
(ROOT / "CYCLES.md").write_text("\n".join(o) + "\n")
