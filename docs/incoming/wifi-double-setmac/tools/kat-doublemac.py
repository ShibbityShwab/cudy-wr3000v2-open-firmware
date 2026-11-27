#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""kat-doublemac.py - host-only KAT/gates for the wifi-double-setmac module.

Lane: wifi-double-setmac (2026-11-30).  HOST-ONLY: reads local files, the D1
base tree, the delta work tree, the built module and the lane docs; never
contacts the device.

    .provision-venv/bin/python opensource/docs/incoming/wifi-double-setmac/tools/kat-doublemac.py

Checks: the D1 base-tree pins, the lane patch pin and its round-trip, the
three-file additions-only delta census, the default-inert source gates (param
default 0/0444, every new runtime path gated), the host-write gates (the only
write is the RMW mode byte through the gated firmware-RAM helper, read back,
then restored), the address/formula/chain-A constants (host phys
0x407D1B41 for the historical mctx 0x00119758; chain-A 0x200/0x68693501 for
the bench MAC), the build identity (80 params = the D1 79 + set_mac_twice,
vermagic, sizes/sha256, the one new global symbol), and the lane docs
(FIRE-RECIPE carries the exact fire line + PASS gates).
"""
from __future__ import annotations

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BV = "/home/shibbityshwab/doublemac"
BASE_TREE = "/home/shibbityshwab/admitpatch/build/tree-vapwait"   # the D1 build tree
WORK_TREE = os.path.join(BV, "build", "tree-doublemac")
ART = os.path.join(BV, "artifacts")
PATCH = os.path.join(LANE, "patches", "0001-set-mac-twice.patch")
BASE_ART = os.path.join(ART, "hi5622_wifi.baseline.ko")            # the D1 rollback pin
NEW = os.path.join(ART, "hi5622_wifi.doublemac.ko")
NEW_UNSTRIP = os.path.join(ART, "hi5622_wifi.doublemac.unstripped.ko")
BUILD_LOG = os.path.join(BV, "evidence", "01-set-mac-twice-build.log")
BASE_LOG = os.path.join(BV, "evidence", "00-baseline-build.log")
REPRO = os.path.join(LANE, "evidence", "build-repro.txt")

# ---- pins ----------------------------------------------------------------
BASE_SHAS = {
    "hi5622_scan.c": "e8f8c53bdc1abfee20e263f1a52184158d38ce6fa9e79e716c27dc37cdb38db2",
    "transport.c": "59fd21b15f855b457724cd26926d446c508396d5405dc498f58750b824b638be",
    "hi5622_driver.h": "bcc5b3e54bc3fad6e19d7e81aefbf6ee84ca0455f1933260b80fbfba17f82619",
    "vapstart_frames.c": "11aa3950ee49aa9b893faaea76932719b47247cf31fe21d3cfcd7469e6cd2664",
    "Kbuild": "6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6",
}
PATCH_SHA = "e33067ba74c0bb62b5b8ca6b6bb419f0ca83123decf643daa024f544ffcedf39"
PATCHED_SHAS = {
    "hi5622_scan.c": "d299371bf4c343bde37d5aa0b28f7f860244ff9137966cd0e45d59cfb9492915",
    "transport.c": "d578137c2e30482c9b5bd8c5fcdf146e057176d9604e9069dfc5eab72f8abf70",
    "hi5622_driver.h": "f9fde7ee488f29bdf645d98359fef665cff2749d179041d6ba788e7728773ac2",
}
BASE_SHA = "0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3"
BASE_SIZE = 418488
NEW_SHA = "f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b"
NEW_SIZE = 423896
NEW_UNSTRIP_SHA = "2e157a892e49190bf6e5a138e875a85eeee6fe74ee92036013fb2a6504eb112f"
NEW_PARMS = 80
VERMAGIC = "6.18.60 SMP mod_unload ARMv7 p2v8"

CHECKS: list[tuple[str, bool]] = []


def ck(name, ok):
    CHECKS.append((name, bool(ok)))
    print("%s %s" % ("PASS" if ok else "FAIL", name))


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read(p):
    try:
        return open(p).read()
    except OSError:
        return ""


def modinfo(args):
    return subprocess.run(["modinfo"] + args, capture_output=True, text=True).stdout


def is_build_product(name):
    return (name.endswith((".o", ".ko", ".mod", ".mod.c", ".cmd"))
            or name in ("modules.order", "Module.symvers", "build.log",
                        "MANIFEST.sha256", ".t1", ".t2"))


def main():
    # --------------------------------------------------------------- pins
    base_ok = all(sha(os.path.join(BASE_TREE, f)) == s
                  for f, s in BASE_SHAS.items())
    ck("pin: the D1 base tree (5 files) is the pinned source of truth", base_ok)
    ck("pin: the lane patch sha256 %s" % PATCH_SHA[:16],
       sha(PATCH) == PATCH_SHA)
    ck("pin: the D1 rollback/baseline artifact 0cbc9e57, 418,488 B, 79 params",
       sha(BASE_ART) == BASE_SHA and os.path.getsize(BASE_ART) == BASE_SIZE
       and modinfo([BASE_ART]).count("\nparm:") == 79)
    ck("pin: built doublemac module %d B sha256 %s" % (NEW_SIZE, NEW_SHA[:16]),
       sha(NEW) == NEW_SHA and os.path.getsize(NEW) == NEW_SIZE)
    ck("pin: built doublemac module (unstripped) sha256 %s"
       % NEW_UNSTRIP_SHA[:16], sha(NEW_UNSTRIP) == NEW_UNSTRIP_SHA
       and os.path.getsize(NEW_UNSTRIP) == 1617136)
    ck("pin: the reproducible-build transcript names the final pins",
       read(REPRO).find(NEW_SHA) >= 0 and "0cbc9e57" in read(REPRO))

    # ------------------------------------------- delta census + round-trip
    patched = {f: read(os.path.join(WORK_TREE, f)) for f in PATCHED_SHAS}
    ck("delta: the three patched files are the pinned patched bytes",
       all(sha(os.path.join(WORK_TREE, f)) == s for f, s in PATCHED_SHAS.items()))
    diff = read(PATCH)
    files = [l[4:].split("\t")[0].strip()
             for l in diff.splitlines() if l.startswith("+++ ")]
    ck("delta: the patch touches exactly the three source files",
       files == ["b/hi5622_scan.c", "b/transport.c", "b/hi5622_driver.h"])
    added = [l for l in diff.splitlines()
             if l.startswith("+") and not l.startswith("+++")]
    removed = [l for l in diff.splitlines()
               if l.startswith("-") and not l.startswith("---")]
    ck("delta: additions only (%d added, %d removed)" % (len(added), len(removed)),
       len(added) > 250 and len(removed) == 0)
    tmp = tempfile.mkdtemp(prefix="kat-doublemac-", dir=os.path.join(LANE, "evidence"))
    try:
        for f in ("hi5622_scan.c", "transport.c", "hi5622_driver.h"):
            shutil.copyfile(os.path.join(BASE_TREE, f), os.path.join(tmp, f))
        rc = subprocess.run(["patch", "-s", "-p1", "-i", PATCH],
                            cwd=tmp, capture_output=True, text=True).returncode
        ck("delta: the patch applies cleanly to fresh D1 copies (patch -p1)",
           rc == 0)
        ck("delta: the applied results are byte-identical to the work tree",
           rc == 0 and all(sha(os.path.join(tmp, f)) ==
                           sha(os.path.join(WORK_TREE, f)) for f in PATCHED_SHAS))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # every other base-tree SOURCE file must be byte-identical in the work tree
    other_bad = []
    for n in sorted(os.listdir(BASE_TREE)):
        p = os.path.join(BASE_TREE, n)
        if not os.path.isfile(p) or is_build_product(n):
            continue
        if n in PATCHED_SHAS:
            continue
        q = os.path.join(WORK_TREE, n)
        if not os.path.isfile(q) or sha(p) != sha(q):
            other_bad.append(n)
    extra = [n for n in os.listdir(WORK_TREE)
             if not is_build_product(n) and not os.path.exists(os.path.join(BASE_TREE, n))]
    ck("delta: every other base-tree source file byte-identical (only the 3 changed)",
       not other_bad)
    ck("delta: no extra source file in the work tree", not extra)

    # ------------------------------------- default-inert gates (set_mac_twice)
    scan = patched["hi5622_scan.c"]
    ck("inert: the param is declared without initializer (=0) and 0444",
       re.search(r"static unsigned int hi5622_set_mac_twice;\n"
                 r"module_param_named\(set_mac_twice, hi5622_set_mac_twice, uint, 0444\);",
                 scan) is not None)
    ck("inert: every new runtime path is gated == 1 (2 sites: validation + step)",
       scan.count("hi5622_set_mac_twice == 1u") == 2)
    ck("inert: an invalid value is refused before any frame (>1, 1 site)",
       scan.count("hi5622_set_mac_twice > 1u") == 1)
    ck("inert: set_mac_twice=1 without vap_set_mac=1 is refused before any frame",
       "set_mac_twice=1 requires vap_set_mac=1" in scan)
    ck("inert: no new wire builder call (the frame bytes are reused verbatim)",
       scan.count("hi5622_vap_set_mac_build(") == 1)
    base_scan = read(os.path.join(BASE_TREE, "hi5622_scan.c"))
    ck("inert: exactly one added hi5622_frame_post (the second post, label vap_set_mac_2)",
       scan.count("hi5622_frame_post(") == base_scan.count("hi5622_frame_post(") + 1
       and '"vap_set_mac_2"' in scan)
    ck("inert: the patch adds no frame-body/wire byte store",
       all(not re.search(r"\bwire\[[0-9]+\]\s*=", l) for l in added))

    # ----------------------------------------- the host-write + restore route
    transport = patched["transport.c"]
    hdr = patched["hi5622_driver.h"]
    ck("write: the helper is the gated firmware-RAM u32 write (windows_programmed + range)",
       "int hi5622_fw_ram_write(struct hi5622_pci *ctx, u32 cpu, u32 val)" in transport
       and "!ctx->windows_programmed" in transport
       and "hi5622_fw_ram_bar0(cpu)" in transport
       and "hi5622_write32(ctx, off, val)" in transport)
    ck("write: declared once, called only by the twice step (3 calls: poke, post-fail, restore)",
       hdr.count("hi5622_fw_ram_write(") == 1
       and scan.count("hi5622_fw_ram_write(") == 3
       and sum(read(os.path.join(WORK_TREE, f)).count("hi5622_fw_ram_write(")
               for f in os.listdir(WORK_TREE) if f.endswith((".c", ".h"))) == 5)
    ck("write: the write is the RMW of u32[mctx+0x3E8], byte 1 = 2, read back",
       "HI5622_VAP_SET_MAC_MCTX_GATE_WORD_OFF, word" in scan
       and "(word & ~(0xffu << HI5622_VAP_SET_MAC_MCTX_GATE_SHIFT))" in scan
       and "HI5622_SET_MAC_TWICE_MODE <<" in scan
       and "gate != HI5622_SET_MAC_TWICE_MODE" in scan)
    ck("write: the mode byte is restored to 0 after the record (beacon-mode protection)",
       "create-mode byte restored to gate3e9=%u" in scan
       and "word &= ~(0xffu << HI5622_VAP_SET_MAC_MCTX_GATE_SHIFT);" in scan)
    ck("write: the first branch completion is gated on the AP band's chain-A +0xEC/+0xF0 encoding",
       "HI5622_SET_MAC_TWICE_SMAC_F0_OFF" in scan
       and "base = (band == 1u) ? HI5622_VAP_SET_MAC_SMAC_CHAIN_B1" in scan
       and "chain_a_ok = (ec == ec_exp && f0 == f0_exp)" in scan
       and "first set_mac chain-A %s after %u ms" in scan)
    ck("write: the pre-post gate3e9 must be 0 (refuses the body6=2 combination)",
       "BEFORE the first frame's branch" in scan
       and "gate != 0u" in scan)
    ck("write: bounded waits (200 ms) and the record wait are evidence-grade",
       "#define HI5622_SET_MAC_TWICE_MS\t\t200u" in scan
       and scan.count("HI5622_SET_MAC_TWICE_MS") >= 3
       and "admission table is still EMPTY" in scan)
    ck("write: the record probe reuses the D1 admission table/bitmap read-only probe",
       'hi5622_scan_admission_probe(ctx, &ap);' in scan
       and 'hi5622_scan_admission_log(dev, "set_mac_twice-post2", &ap);' in scan)
    ck("write: the second worker readback line carries gate3e9 and the smac words",
       "set_mac_twice post2: vap=0x%08x fw_mac=%pM" in scan)
    ck("write: no added line writes the forbidden CA 0x400392F0",
       all(re.search(r"(write|writel|iowrite|hi5622_write32)\s*\([^)]*400392f0", l, re.I) is None
           for l in added))
    ck("write: the gated helper keeps the base NEVER-WRITE gate",
       "HI5622_CA_NEVER_WRITE" in transport)

    # ------------------------------------- address + chain-A encoding gates
    # host phys = 0x40000000 (BAR0) + 0x6b8000 (region-5) + mctx; the mode byte
    # is mctx+0x3e9.  Historical mctx 0x00119758 -> 0x407D1B41.
    ck("addr: the runtime phys formula is in the source (0x40000000+0x6b8000+mctx)",
       "0x40000000u" in scan and "HI5622_FW_RAM_BAR_BASE" in scan
       and "0x40000000+0x6b8000+mctx+0x3e9" in scan)
    ck("addr: the gate word offset is 0x3E8 and the byte shift 8 (u8 = +0x3E9)",
       "HI5622_VAP_SET_MAC_MCTX_GATE_WORD_OFF" in scan
       and "HI5622_VAP_SET_MAC_MCTX_GATE_SHIFT" in scan)
    hist = 0x40000000 + 0x6B8000 + 0x00119758
    ck("addr: historical mctx 0x00119758 -> word 0x%08X, byte 0x%08X"
       % (hist + 0x3E8, hist + 0x3E9), hist + 0x3E8 == 0x407D1B40
       and hist + 0x3E9 == 0x407D1B41 and hist == 0x407D1758)
    # the CA 0xBD038 encoding (wifi-beacon-chain TABLES T3)
    mac = bytes([0x02, 0x00, 0x68, 0x69, 0x35, 0x01])
    ec = (mac[0] << 8) | mac[1]
    f0 = (((mac[2] << 8) | mac[3]) << 16) | ((mac[4] << 8) | mac[5])
    ck("chain-A: the bench MAC 02:00:68:69:35:01 encodes to +0xEC=0x%08X +0xF0=0x%08X"
       % (ec, f0), ec == 0x00000200 and f0 == 0x68693501)
    ck("chain-A: the source computes both words the same way",
       "*ec = ((u32)mac[0] << 8) | (u32)mac[1];" in scan
       and "*f0 = ((((u32)mac[2] << 8) | (u32)mac[3]) << 16) |" in scan)

    # --------------------------------------------------- build identity
    log = read(BUILD_LOG)
    ck("build: the 0-warning / 0-error delta build log is present",
       bool(log) and "warning:" not in log and "error:" not in log)
    ck("build: 80 params == the D1 79 + set_mac_twice",
       modinfo([NEW]).count("\nparm:") == NEW_PARMS)
    base_parms = sorted(l.split(":")[1].strip() for l in modinfo([BASE_ART]).splitlines()
                        if l.startswith("parm:"))
    new_parms = sorted(l.split(":")[1].strip() for l in modinfo([NEW]).splitlines()
                       if l.startswith("parm:"))
    ck("build: the parameter set is exactly the D1 set + set_mac_twice",
       new_parms == sorted(base_parms + ["set_mac_twice"]))
    ck("build: vermagic unchanged", modinfo(["-F", "vermagic", NEW]).strip() == VERMAGIC)
    strings = subprocess.run(["strings", NEW], capture_output=True, text=True).stdout
    ck("build: the new evidence strings are in the artifact",
       "set_mac_twice: mode byte write" in strings
       and "set_mac_twice: first set_mac chain-A" in strings
       and "set_mac_twice: create-mode byte restored" in strings
       and "set_mac_twice: posted g0 id1 key 0x0000 a SECOND time" in strings
       and "admission %s: bitmap=" in strings)
    ck("build: the param description is declared in the source",
       "host-message BOTH-branch route for the key-0x0000 set_mac" in scan)

    def exports(p):
        out = subprocess.run(["nm", "-g", "--defined-only", p],
                             capture_output=True, text=True).stdout
        return sorted(l.split()[-1] for l in out.splitlines() if l.strip())
    base_exports = exports(os.path.join(ART, "hi5622_wifi.baseline.unstripped.ko"))
    new_exports = exports(NEW_UNSTRIP)
    ck("build: exactly one new global defined symbol (hi5622_fw_ram_write)",
       [s for s in new_exports if s not in base_exports] == ["hi5622_fw_ram_write"]
       and [s for s in base_exports if s not in new_exports] == [])
    nm = subprocess.run(["nm", NEW_UNSTRIP], capture_output=True, text=True).stdout
    for sym in ("__param_set_mac_twice", "__param_str_set_mac_twice",
                "hi5622_set_mac_twice", "hi5622_fw_ram_write"):
        ck("build: symbol present in the unstripped artifact: %s" % sym,
           re.search(r"\b[A-Za-z]\s+%s\b" % re.escape(sym), nm) is not None)

    # --------------------------------------------------- lane docs gates
    recipe = read(os.path.join(LANE, "FIRE-RECIPE.md"))
    report = read(os.path.join(LANE, "REPORT.md"))
    tables = read(os.path.join(LANE, "TABLES.md"))
    ck("docs: FIRE-RECIPE pins the artifact f2d277e9 / 423,896 B / 80 params",
       "f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b" in recipe
       and "423,896" in recipe and "80" in recipe)
    ck("docs: FIRE-RECIPE carries the exact load-line delta (PD13R + the three knobs)",
       "fw_path=hi_wifi/FIRMWARE.PD13R.bin" in recipe
       and "vap_add_body6=0" in recipe and "vap_wait_valid=0" in recipe
       and "set_mac_twice=1" in recipe)
    ck("docs: FIRE-RECIPE carries the slot zero and the role write before the AP start",
       "0x407D0AEC" in recipe and "0x4082CBF0" in recipe
       and "0x407D1B41" in recipe)
    ck("docs: FIRE-RECIPE PASS names gate3e9=2, the record +4..5=0x000B, chain-A, auth 0x0b",
       "gate3e9=2" in recipe and "0x000B" in recipe
       and "0x403FA0EC" in recipe and "0x68693501" in recipe
       and "0x0b" in recipe and "authenticated" in recipe)
    ck("docs: REPORT documents the runtime mctx formula and the two writes",
       "0x40000000 + 0x6B8000 + mctx" in report
       and "0x4082CBF0" in report and "0x3E9" in report)
    ck("docs: TABLES lists the readback addresses (word/byte/chain-A/record)",
       "0x407D1B40" in tables and "0x407D1B41" in tables
       and "0x403FA0F0" in tables and "0x4023F260" in tables)

    passed = sum(1 for _, ok in CHECKS if ok)
    print("KAT doublemac (set_mac_twice): %d/%d PASS" % (passed, len(CHECKS)))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
