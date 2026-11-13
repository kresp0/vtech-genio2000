#!/usr/bin/env python3
# Joins the editor (first 16 KiB, selector 0x80) and sm_blob (second 16 KiB, selector 0x83) into the AT28C256
# image, and the same twice for MAME. Checks that the editor's RAM data ends below D000 and that sm_blob fits
# D000-DBCF (DBD0-DBFF: parameters and the copy stub).
#   tools/mkimage.py WORKDIR NAME
# Copyright (c) 2026 Santiago Crespo. SPDX-License-Identifier: GPL-3.0-or-later
import re
import sys

work, name = sys.argv[1], sys.argv[2]
cart = open("%s/out/%s.cart.32kb.bin" % (work, name), "rb").read()[:16384]
blob64 = open("%s/blob/sm_blob_64k.bin" % work, "rb").read()


def area_end(mapfile, areas):
    end = 0
    for line in open(mapfile):
        m = re.match(r"^(_?\w+)\s+([0-9A-F]{8})\s+([0-9A-F]{8})", line)
        if m and m.group(1) in areas:
            end = max(end, int(m.group(2), 16) + int(m.group(3), 16))
    return end


data_end = area_end("%s/out/%s.map" % (work, name), ("_DATA", "_INITIALIZED", "_BSS", "_HEAP"))
assert 0xC000 < data_end <= 0xD000, "editor RAM data ends at %04X, past D000" % data_end
blob_end = area_end("%s/blob/sm_blob.map" % work, ("CODE", "DATA"))
assert blob_end <= 0xDBD0, "sm_blob ends at %04X, past DBCF" % blob_end
code = blob64[0xD000:area_end("%s/blob/sm_blob.map" % work, ("CODE",))]
page2 = code + b"\xFF" * (16384 - len(code))
open(name + "_AT28C256_32K.bin", "wb").write(cart + page2)
open(name + "_mame_64K.bin", "wb").write((cart + page2) * 2)
print("editor RAM data ends at %04X; sm_blob: code %d B, with variables up to %04X (limit DBD0)"
      % (data_end, len(code), blob_end))
