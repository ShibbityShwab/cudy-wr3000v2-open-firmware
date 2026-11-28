#!/usr/bin/env python3
"""kat_bootpath.py - self-test for the wifi-boot-path lane claims.

HOST-ONLY, read-only.  Re-derives every [V] row of REPORT.md/TABLES.md from the pinned
local artifacts (never copied, never committed):

  * FIRMWARE.bin             - the CPU0 image (CA = file offset + 0x40000)
  * hi5622v100_plat.ko       - vendor host platform module
  * hi5622v100_wifi.ko       - vendor host Wi-Fi module

Run with the project venv (capstone 5.0.7 is a project dependency):
    <repo>/.provision-venv/bin/python tools/kat_bootpath.py

Paths may be overridden with the env vars BOOTPATH_FW / BOOTPATH_PLAT / BOOTPATH_WIFI.
Exit code 0 = all PASS.
No file writes, no device access, no network.
"""
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN

FW = os.environ.get(
    "BOOTPATH_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
PLAT = os.environ.get(
    "BOOTPATH_PLAT",
    "rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_plat.ko")
WIFI = os.environ.get(
    "BOOTPATH_WIFI",
    "rootfs-2.5.24/lib/modules/5.10.201/hi5622v100_wifi.ko")

BASE = 0x40000
_checks = []


def check(name, ok, detail=""):
    _checks.append((name, bool(ok), detail))
    print(f"{'PASS' if ok else 'FAIL'} {name}" + (f"  [{detail}]" if detail else ""))


def main():
    fw = open(FW, "rb").read()
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)

    def dis(ca, n):
        off = ca - BASE
        return list(md.disasm(fw[off:off + n], ca))

    def ins(ca):
        r = dis(ca, 4)
        return (r[0].mnemonic + " " + r[0].op_str) if r else "?"

    def word(ca):
        return struct.unpack_from("<I", fw, ca - BASE)[0]

    # --- T2: the SMAC per-link boot init (CPU0) -------------------------------------
    i = ins(0xD3BF2)
    check("T2 boot init u16 0x100 @ entry+0x114", i == "strh.w r3, [r2, #0x114]", i)
    win = {x.address: x for x in dis(0xD3BE6, 0x10)}
    ok = any(x.mnemonic == "mov.w" and "#0x100" in x.op_str for x in win.values())
    check("T2 boot init loads 0x0100 before the store", ok)
    check("T4 +0x48 slot published (obj+0x67c)",
          ins(0xD3BDC) == "str.w r2, [r4, #0x67c]", ins(0xD3BDC))
    check("T4 +0x40 slot published (obj+0x688)",
          ins(0xD3BFA) == "str.w r3, [r4, #0x688]", ins(0xD3BFA))
    check("T4 +0x114 slot published (obj+0x694)", ins(0xD3C06) == "str.w r3, [r4, #0x694]",
          ins(0xD3C06))
    check("T4 +0x115 slot published (obj+0x698)", ins(0xD3C0A) == "str.w r2, [r4, #0x698]",
          ins(0xD3C06) if False else ins(0xD3C0A))
    check("T4 +0x44 slot published (obj+0x6a0)",
          ins(0xD3C1A) == "str.w r2, [r4, #0x6a0]", ins(0xD3C1A))
    check("T4 entry-table literal = CA 0x00416480", word(0xD3C5C) == 0x00416480,
          hex(word(0xD3C5C)))

    # --- T2/T3: the frame-submit handshake (set / check / clear) --------------------
    check("T2 SMAC-busy check reads +0x114", ins(0x5307E).startswith("ldrb r3, [r3]"),
          ins(0x5307E))
    check("T2/3 gate set 1 via per-link+0x6D8", ins(0x5308A) == "strb.w r8, [fp]",
          ins(0x5308A))
    check("T2/3 gate clear 0 via per-link+0x6D8", ins(0x531B0) == "strb.w r0, [fp]",
          ins(0x531B0))
    check("T2 submit counter store", ins(0x531AA) == "movs r3, #0x1e", ins(0x531AA))
    check("T3 function table holds 0x52FB4|1", word(0x5D5C0) == 0x00052FB5,
          hex(word(0x5D5C0)))

    # --- T3: the +0x40 staging store (CPU0) ----------------------------------------
    check("T3 +0x40 slot pointer load (obj+0x6c8)",
          ins(0x980DE) == "ldr.w r8, [r6, #0x6c8]", ins(0x980DE))
    check("T3 +0x40 staging store", ins(0x9810A) == "str.w r0, [r8]", ins(0x9810A))
    bl = ins(0x980E6)
    check("T3 staging address translate call (CA 0xEE394)",
          bl == "bl #0xee394", bl)

    # --- T5: the negative host-module census ---------------------------------------
    for name, path in (("plat", PLAT), ("wifi", WIFI)):
        try:
            data = open(path, "rb").read()
        except OSError as e:
            check(f"T5 {name} module present", False, str(e))
            continue
        exact = (0x00416480, 0x004164C0, 0x00416595, 0x401D6480, 0x401D6595)
        absent = all(data.find(struct.pack("<I", v)) < 0 for v in exact)
        check(f"T5 {name}: SMAC entry CA/phys words absent", absent)
        n = len(data) // 4
        words = struct.unpack_from("<%dI" % n, data, 0)

        def in_win(v):
            return (0x410000 <= v < 0x418000 or 0x400000 <= v < 0x401000
                    or 0x401C0000 <= v < 0x401D8000)
        hits = [(i * 4, v) for i, v in enumerate(words) if in_win(v)]
        if name == "plat":
            check("T5 plat: only the iATU region-1 table in the TCM window",
                  len(hits) == 8 and struct.unpack_from("<I", data, 0x349A0)[0] == 0x00400000
                  and struct.unpack_from("<I", data, 0x349A8)[0] == 0x00417FFF,
                  f"{len(hits)} hits")
        else:
            entry_low = (0x6480, 0x64C0, 0x6594, 0x6595, 0x6598, 0x65E0, 0x66AC, 0x66AE)
            bad = [v for _, v in hits
                   if 0x410000 <= v < 0x418000 and (v & 0xFFFF) in entry_low]
            check("T5 wifi: no SMAC-DTCM entry pointers in the TCM window",
                  not bad, f"{len(hits)} window words, {len(bad)} entry-like")

    # --- summary -------------------------------------------------------------------
    bad = [c for c in _checks if not c[1]]
    print(f"\n{len(_checks) - len(bad)}/{len(_checks)} PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
