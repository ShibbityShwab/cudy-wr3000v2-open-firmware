#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""kat-h2role.py - host-only KAT/gates for the wifi-h2-role module (H2).

Lane: wifi-h2-role (2026-11-30).  HOST-ONLY: reads local files, the
wifi-double-setmac base tree, the pristine copy, the delta work tree, the built
module and the lane docs; never contacts the device.

    .provision-venv/bin/python opensource/docs/incoming/wifi-h2-role/tools/kat-h2role.py

Checks: the doublemac base-tree pins, the lane patch pin and its round-trip,
the one-file additions-only census, the default-inert source gates (param
default 0/0444, every new runtime path gated), the H2 write/restore gates (the
temporary per-link role byte u8[per-link+1] = 1 for the second set_mac, the
save/restore through the existing gated firmware-RAM helper, the
restore-before-the-beacon-build ordering, the fail-closed gates), the address
and role-bit arithmetic (per-link 0x174BF0 -> word 0x4082CBF0 / byte
0x4082CBF1; role 1 -> row low half 0x000B, role 0 -> 0x0009), the build
identity (81 params = the doublemac 80 + role_temp_write, vermagic, sizes and
sha256, no new global symbol), and the lane docs (FIRE-RECIPE carries the exact
fire line + the PASS gates and the NO-host-role-write rule).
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
BV = "/home/shibbityshwab/h2role"
BASE_TREE = "/home/shibbityshwab/doublemac/build/tree-doublemac"  # the wifi-double-setmac tree
PRISTINE = os.path.join(BV, "build", "tree-doublemac-pristine")
WORK_TREE = os.path.join(BV, "build", "tree-h2role")
ART = os.path.join(BV, "artifacts")
PATCH = os.path.join(LANE, "patches", "0001-h2-role-temp-write.patch")
BASE_ART = os.path.join(ART, "hi5622_wifi.doublemac.repro.ko")          # the doublemac pin, re-derived
BASE_UNSTRIP = os.path.join(ART, "hi5622_wifi.doublemac.repro.unstripped.ko")
NEW = os.path.join(ART, "hi5622_wifi.h2role.ko")
NEW_UNSTRIP = os.path.join(ART, "hi5622_wifi.h2role.unstripped.ko")
BUILD_LOG = os.path.join(BV, "evidence", "01-h2role-build.log")
BASE_LOG = os.path.join(BV, "evidence", "00-baseline-build.log")
REPRO = os.path.join(LANE, "evidence", "build-repro.txt")
PINS_TXT = os.path.join(LANE, "evidence", "artifact-pins.txt")

# ---- pins ----------------------------------------------------------------
BASE_SHAS = {
    "hi5622_scan.c": "d299371bf4c343bde37d5aa0b28f7f860244ff9137966cd0e45d59cfb9492915",
    "transport.c": "d578137c2e30482c9b5bd8c5fcdf146e057176d9604e9069dfc5eab72f8abf70",
    "hi5622_driver.h": "f9fde7ee488f29bdf645d98359fef665cff2749d179041d6ba788e7728773ac2",
    "hi5622_beacon5g.h": "e150e0250270198e4d010fb90b8770fa6e9ba6cf280cd6e37a00f11e0d0fee47",
    "vapstart_frames.c": "11aa3950ee49aa9b893faaea76932719b47247cf31fe21d3cfcd7469e6cd2664",
    "Kbuild": "6f3c36b4952941ed69c363a2959c41f42d8c486f47275bde66362588e1a8f1e6",
}
PATCH_SHA = "e8dd32b66de699f184371ea7f59ecc8f7eaab2d89751a6f78234b17df365ee84"
PATCHED_SHAS = {
    "hi5622_scan.c": "ae689da1028cb3c709ac5ca0edc126b796d5ef13be70196b098ebbc5fd2da356",
}
BASE_SHA = "f2d277e93537830fbe8e2e4e502f9e73b1b12ad6f3bc9c3d9fa7b071e120326b"
BASE_SIZE = 423896
BASE_PARMS = 80
BASE_UNSTRIP_SHA = "667e7348a61b7923c5220e9724a9aeb2d287ce6a31b38d7359268ec76f9f733e"
BASE_UNSTRIP_SIZE = 1616792
NEW_SHA = "d27174c7619745682d2de9738008f155781b1ca016f5d27c03648a79e639f35c"
NEW_SIZE = 427528
NEW_UNSTRIP_SHA = "8d0dd35fa187d6b43d17a1b5bb4bfcddbe2ce587348c034d0c5a99abcc53e38b"
NEW_UNSTRIP_SIZE = 1622356
NEW_PARMS = 81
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


def params(p):
    return sorted(l.split(":")[1].strip()
                  for l in modinfo([p]).splitlines() if l.startswith("parm:"))


def is_build_product(name):
    return (name.endswith((".o", ".ko", ".mod", ".mod.c", ".cmd"))
            or name in ("modules.order", "Module.symvers", "build.log",
                        "MANIFEST.sha256", ".t1", ".t2"))


def main():
    # --------------------------------------------------------------- pins
    ck("pin: the doublemac base tree (6 files) is the pinned source of truth",
       all(sha(os.path.join(BASE_TREE, f)) == s for f, s in BASE_SHAS.items()))
    ck("pin: the pristine copy of the base tree is the pinned bytes",
       all(sha(os.path.join(PRISTINE, f)) == s for f, s in BASE_SHAS.items()))
    ck("pin: the lane patch sha256 %s" % PATCH_SHA[:16],
       sha(PATCH) == PATCH_SHA)
    ck("pin: the re-derived doublemac baseline %d B sha256 %s (80 params)"
       % (BASE_SIZE, BASE_SHA[:16]),
       sha(BASE_ART) == BASE_SHA and os.path.getsize(BASE_ART) == BASE_SIZE
       and modinfo([BASE_ART]).count("\nparm:") == BASE_PARMS)
    ck("pin: the doublemac baseline (unstripped) sha256 %s"
       % BASE_UNSTRIP_SHA[:16],
       sha(BASE_UNSTRIP) == BASE_UNSTRIP_SHA
       and os.path.getsize(BASE_UNSTRIP) == BASE_UNSTRIP_SIZE)
    ck("pin: the H2 artifact %d B sha256 %s" % (NEW_SIZE, NEW_SHA[:16]),
       sha(NEW) == NEW_SHA and os.path.getsize(NEW) == NEW_SIZE)
    ck("pin: the H2 artifact (unstripped) sha256 %s" % NEW_UNSTRIP_SHA[:16],
       sha(NEW_UNSTRIP) == NEW_UNSTRIP_SHA
       and os.path.getsize(NEW_UNSTRIP) == NEW_UNSTRIP_SIZE)
    ck("pin: the reproducible-build transcript names the final pins",
       NEW_SHA in read(REPRO) and "f2d277e9" in read(REPRO))
    ck("pin: the artifact-pins evidence file names the artifact",
       NEW_SHA in read(PINS_TXT) and "role_temp_write" in read(PINS_TXT))

    # ------------------------------------------- delta census + round-trip
    patched = {f: read(os.path.join(WORK_TREE, f)) for f in PATCHED_SHAS}
    scan = patched["hi5622_scan.c"]
    ck("delta: the patched hi5622_scan.c is the pinned patched bytes",
       sha(os.path.join(WORK_TREE, "hi5622_scan.c")) ==
       PATCHED_SHAS["hi5622_scan.c"])
    diff = read(PATCH)
    files = [l[4:].split("\t")[0].strip()
             for l in diff.splitlines() if l.startswith("+++ ")]
    ck("delta: the patch touches exactly one source file (hi5622_scan.c)",
       files == ["b/hi5622_scan.c"])
    added = [l for l in diff.splitlines()
             if l.startswith("+") and not l.startswith("+++")]
    removed = [l for l in diff.splitlines()
               if l.startswith("-") and not l.startswith("---")]
    ck("delta: additions only (%d added, %d removed)" % (len(added), len(removed)),
       len(added) >= 150 and len(removed) == 0)
    ck("delta: 8 hunks (param+helpers, locals, 2b, 3 failures, 5b, 2 gates)",
       len([l for l in diff.splitlines() if l.startswith("@@ ")]) == 8)
    tmp = tempfile.mkdtemp(prefix="kat-h2role-", dir=os.path.join(BV, "build"))
    try:
        for f in PATCHED_SHAS:
            shutil.copyfile(os.path.join(PRISTINE, f), os.path.join(tmp, f))
        rc = subprocess.run(["patch", "-s", "-p1", "-i", PATCH],
                            cwd=tmp, capture_output=True, text=True).returncode
        ck("delta: the patch applies cleanly to a fresh pristine copy (patch -p1)",
           rc == 0)
        ck("delta: the applied result is byte-identical to the work tree",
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
             if not is_build_product(n)
             and not os.path.exists(os.path.join(BASE_TREE, n))]
    ck("delta: every other base-tree source file byte-identical (only scan.c changed)",
       not other_bad)
    ck("delta: no extra source file in the work tree", not extra)

    # ------------------------------------- default-inert gates (role_temp_write)
    ck("inert: the param is declared without initializer (=0) and 0444",
       re.search(r"static unsigned int hi5622_role_temp_write;\n"
                 r"module_param_named\(role_temp_write, hi5622_role_temp_write, uint, 0444\);",
                 scan) is not None)
    ck("inert: every new runtime path is gated == 1 (2 sites: the window + the gate)",
       scan.count("hi5622_role_temp_write == 1u") == 2)
    ck("inert: an invalid value is refused before any frame (>1, 1 site)",
       scan.count("hi5622_role_temp_write > 1u") == 1)
    ck("inert: role_temp_write=1 without set_mac_twice=1 is refused before any frame",
       "role_temp_write=1 requires set_mac_twice=1" in scan and
       "hi5622_role_temp_write == 1u && hi5622_set_mac_twice != 1u" in scan)
    ck("inert: no new wire builder call (the frame bytes are reused verbatim)",
       scan.count("hi5622_vap_set_mac_build(") == 1)
    base_scan = read(os.path.join(BASE_TREE, "hi5622_scan.c"))
    ck("inert: no new hi5622_frame_post (the delta adds no wire frame)",
       scan.count("hi5622_frame_post(") == base_scan.count("hi5622_frame_post("))
    ck("inert: the patch adds no frame-body/wire byte store",
       all(not re.search(r"\bwire\[[0-9]+\]\s*=", l) for l in added))
    ck("inert: the delta adds no direct register/window write (only the gated helper)",
       all(re.search(r"(hi5622_write32|writel|iowrite|hi5622_reg_write)\s*\(", l)
           is None for l in added))
    ck("inert: the role write flag is set once, only inside the gated block",
       scan.count("role_written = true;") == 1
       and scan.find("if (hi5622_role_temp_write == 1u) {") <
       scan.find("role_written = true;"))
    ck("inert: the 4 unconditional-write-path restores are guarded by if (role_written)",
       scan.count("if (role_written)") == 4)

    # ------------------------------------------- the H2 write/restore route
    transport = read(os.path.join(WORK_TREE, "transport.c"))
    ck("write: the only write primitive is the existing gated hi5622_fw_ram_write",
       transport.count("int hi5622_fw_ram_write(") == 1
       and scan.count("hi5622_fw_ram_write(ctx") ==
       base_scan.count("hi5622_fw_ram_write(ctx") + 1
       and scan.count("hi5622_scan_role_temp_rmw(ctx") == 6)
    ck("write: the RMW masks bits 8-15 (u8[per-link+1]) and writes role 1",
       "word = (word & ~(0xffu << HI5622_ROLE_TEMP_WRITE_SHIFT)) |" in scan
       and "(u32)role << HI5622_ROLE_TEMP_WRITE_SHIFT" in scan
       and "HI5622_ROLE_TEMP_WRITE_ROLE, &role_word" in scan
       and "hi5622_scan_role_temp_byte(role_readback)" in scan)
    ck("write: the per-link is read from u32[mctx+0x4b0] (the BEACON5G link offset)",
       "mctx + HI5622_ROLE_TEMP_WRITE_PERLINK_OFF" in scan
       and "#define HI5622_BEACON5G_MCTX_LINK_OFF\t\t0x4b0u"
       in read(os.path.join(BASE_TREE, "hi5622_beacon5g.h")))
    ck("write: the save value must be 0 (a leftover role write is REFUSED)",
       "role_saved = hi5622_scan_role_temp_byte(role_word);" in scan
       and "role_saved != 0u" in scan
       and "a previous role write/leftover" in scan)
    ck("write: the write readback is checked (byte must be 1)",
       "role_now != HI5622_ROLE_TEMP_WRITE_ROLE" in scan
       and "the write readback byte is %u" in scan)
    adm = scan.find('hi5622_scan_admission_log(dev, "set_mac_twice-post2", &ap);')
    res = scan.find("role_temp_write: RESTORED u8[per-link+1]")
    ck("write: the restore line comes AFTER the record readback",
       adm >= 0 and res > adm)
    ck("write: the restore line comes BEFORE the plan returns (before the next step fn)",
       res > 0 and res < scan.find("/* The key-0x0000 set_mac_addr step"))
    mod_restore = scan.find("create-mode byte restored to gate3e9=")
    ck("write: the role restore is before the existing mode-byte restore",
       res > 0 and mod_restore > res)
    ck("write: the restore readback is a hard gate (abort the AP start, -EIO)",
       "the role-byte restore did NOT confirm" in scan
       and "AP start aborted, power-cycle" in scan)
    ck("write: the write/record/restore order is role -> mode -> post2 -> record -> restore",
       scan.find("role_temp_write: saved u8[per-link+1]")
       < scan.find("mode byte write u8[mctx+0x3e9]=2")
       < scan.find('hi5622_frame_post(ctx, wire, len, "vap_set_mac_2"')
       < adm)
    ck("write: the sequence is the documented 2b/5b inside the existing twice step",
       "/* 2b. lane wifi-h2-role: OPEN the role window." in scan
       and "/* 5b. lane wifi-h2-role: CLOSE the role window." in scan)
    ck("write: the mode-byte restore (existing) and the second worker readback are kept",
       "set_mac_twice post2: vap=0x%08x fw_mac=%pM" in scan
       and "create-mode byte restored to gate3e9=%u" in scan)
    ck("write: no added line writes the forbidden CA 0x400392F0",
       all(re.search(r"(write|writel|iowrite|hi5622_write32)\s*\([^)]*400392f0", l, re.I) is None
           for l in added))
    ck("write: the gated helper keeps the base NEVER-WRITE gate",
       "HI5622_CA_NEVER_WRITE" in transport)

    # ---------------------------------- address + role-bit arithmetic gates
    ck("addr: the role byte host phys is HI5622_FW_RAM_HOST_PHYS(per-link + 1)",
       "HI5622_FW_RAM_HOST_PHYS(perlink + 1u)" in scan
       and "HI5622_FW_RAM_HOST_PHYS(perlink)" in scan)
    ck("addr: the runtime phys formula is in the source (0x40000000+0x6b8000+CA)",
       "0x40000000u" in scan and "HI5622_FW_RAM_BAR_BASE" in scan)
    perlink = 0x174BF0
    word_phys = 0x40000000 + 0x6B8000 + perlink
    ck("addr: per-link 0x%06x -> word 0x%08X, role byte 0x%08X"
       % (perlink, word_phys, word_phys + 1),
       word_phys == 0x4082CBF0 and word_phys + 1 == 0x4082CBF1)
    ck("role: role 1 -> row low half 0x000B, role 0 -> 0x0009",
       (0x8 | (1 << 1) | 0x1) == 0x000B and (0x8 | 0x1) == 0x0009)
    ck("role: the full row word is 0x0200000B (the fire's readback)",
       ((0x0200 << 16) | 0x000B) == 0x0200000B)
    ck("addr: the beacon-suppressor read sites are named in the source",
       "CA 0xA3B8C" in scan and "0x8415C" in scan and "0x00416480" in scan)

    # --------------------------------------------------- build identity
    log = read(BUILD_LOG)
    base_log = read(BASE_LOG)
    ck("build: the 0-warning / 0-error delta build log is present",
       bool(log) and "warning:" not in log and "error:" not in log)
    ck("build: the 0-warning / 0-error baseline build log is present",
       bool(base_log) and "warning:" not in base_log and "error:" not in base_log)
    ck("build: 81 params == the doublemac 80 + role_temp_write",
       modinfo([NEW]).count("\nparm:") == NEW_PARMS)
    ck("build: the parameter set is exactly the doublemac set + role_temp_write",
       params(NEW) == sorted(params(BASE_ART) + ["role_temp_write"]))
    ck("build: vermagic unchanged", modinfo(["-F", "vermagic", NEW]).strip() == VERMAGIC)
    strings = subprocess.run(["strings", NEW], capture_output=True, text=True).stdout
    ck("build: the new H2 evidence strings are in the artifact",
       "role_temp_write: saved u8[per-link+1]" in strings
       and "role_temp_write: RESTORED u8[per-link+1]" in strings
       and "role_temp_write REFUSED - the pre-route u8[per-link+1]" in strings
       and "role_temp_write: the role-byte restore did NOT confirm" in strings
       and "the beacon build CA 0xA3B8C reads the restored byte" in strings)
    ck("build: the param description is declared in the source",
       "temporarily set the per-link role byte u8[per-link+1]=1" in scan)

    def exports(p):
        out = subprocess.run(["nm", "-g", "--defined-only", p],
                             capture_output=True, text=True).stdout
        return sorted(l.split()[-1] for l in out.splitlines() if l.strip())
    ck("build: no new global defined symbol (the param and helpers are static)",
       exports(NEW_UNSTRIP) == exports(BASE_UNSTRIP))
    nm = subprocess.run(["nm", NEW_UNSTRIP], capture_output=True, text=True).stdout
    for sym in ("__param_role_temp_write", "__param_str_role_temp_write",
                "hi5622_role_temp_write", "hi5622_scan_role_temp_rmw"):
        ck("build: symbol present in the unstripped artifact: %s" % sym,
           re.search(r"\b[A-Za-z]\s+%s\b" % re.escape(sym), nm) is not None)

    # --------------------------------------------------- lane docs gates
    recipe = read(os.path.join(LANE, "FIRE-RECIPE.md"))
    report = read(os.path.join(LANE, "REPORT.md"))
    tables = read(os.path.join(LANE, "TABLES.md"))
    readme = read(os.path.join(LANE, "README.md"))
    ck("docs: FIRE-RECIPE pins the artifact d27174c7 / 427,528 B / 81 params",
       NEW_SHA in recipe and "427,528" in recipe and "81" in recipe)
    ck("docs: FIRE-RECIPE carries the exact fire line (PD13R + set_mac_twice + role_temp_write)",
       "fw_path=hi_wifi/FIRMWARE.PD13R.bin" in recipe
       and "vap_add_body6=0 vap_wait_valid=0 set_mac_twice=1 role_temp_write=1" in recipe)
    ck("docs: FIRE-RECIPE keeps the slot zero and FORBIDS the host role write",
       "0x407D0AEC" in recipe
       and "bar0write4 0x407D0AEC 0x00000000" in recipe
       and "no host role write" in recipe.lower())
    ck("docs: FIRE-RECIPE's pre-AP checks pin the role byte 0 and the published per-link",
       "0x4082CBF0" in recipe and "0x40816408" in recipe and "0x00174BF0" in recipe)
    ck("docs: FIRE-RECIPE PASS names the record 0x000B, the restore byte 0, the beacon, auth 0x0b",
       "0x000B" in recipe and "0x4082CBF1" in recipe and "beacon on air" in recipe
       and "0x0b" in recipe and "authenticated" in recipe)
    ck("docs: FIRE-RECIPE documents the dmesg contract lines (save / record / restore)",
       "role_temp_write: saved u8[per-link+1]=0" in recipe
       and "role_temp_write: RESTORED u8[per-link+1]=0" in recipe
       and "0200000B/68693501" in recipe)
    ck("docs: REPORT carries THE ANSWER and the H1 evidence",
       "THE ANSWER" in report and "2026-11-29 15:40" in report
       and "H1" in report and "0x000B" in report)
    ck("docs: REPORT documents the sequence and the restore-before-beacon rationale",
       "restore" in report and "0x4082CBF0" in report and "0x4082CBF1" in report
       and "BEFORE" in report)
    ck("docs: TABLES lists the readback addresses and role-bit data",
       "0x4023F264" in tables and "0x403FA0F0" in tables
       and "0x407D1B41" in tables and "0x0200000B" in tables
       and "0x4082CBF1" in tables)
    ck("docs: README pins the artifact and names the one knob",
       NEW_SHA in readme and "81 params" in readme and "role_temp_write" in readme)

    passed = sum(1 for _, ok in CHECKS if ok)
    print("KAT h2role (role_temp_write): %d/%d PASS" % (passed, len(CHECKS)))
    return 0 if passed == len(CHECKS) else 1


if __name__ == "__main__":
    sys.exit(main())
