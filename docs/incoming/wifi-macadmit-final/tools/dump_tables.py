#!/usr/bin/env python3
"""Dump the two firmware message dispatch tables (key -> handler) and annotate.

CA = file offset + 0x40000 of the pinned FIRMWARE.bin. Derived values only.
Table A: g0 id1 config key table, CA 0x10C244, stride 8, {key, handler|1}.
Table B: the runtime user/MAC-set table, CA 0x10CD34, stride 12, {word0, key, handler|1}.
"""
FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
CA = 0x40000
d = open(FW, "rb").read()


def u32(ca):
    o = ca - CA
    return int.from_bytes(d[o:o + 4], "little")


def dumpA():
    print("# Table A - g0 id1 config keys (CA 0x10C244, stride 8)")
    for i in range(198):
        off = 0x10C244 + i * 8
        k, h = u32(off), u32(off + 4)
        print(f"  [{i:3d}] CA 0x{off:08X} key=0x{k:04X} handler=0x{h:08X} (fn 0x{h & ~1:08X})")


def dumpB():
    print("# Table B - runtime user/MAC-set keys (CA 0x10CD34, stride 12, word0|key|handler)")
    for i in range(24):
        off = 0x10CD34 + i * 12
        w, k, h = u32(off), u32(off + 4), u32(off + 8)
        print(f"  [{i:3d}] CA 0x{off:08X} w0=0x{w:08X} key=0x{k:04X} handler=0x{h:08X} (fn 0x{h & ~1:08X})")


dumpA()
print()
dumpB()
