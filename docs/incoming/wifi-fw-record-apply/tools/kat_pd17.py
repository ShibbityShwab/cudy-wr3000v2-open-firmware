#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""kat_pd17.py - device-free KAT for the wifi-fw-record-apply lane (PD17).

HOST-ONLY.  Re-derives PD17 from the local PD4 artifact through the shared
builder, then asserts every decode fact the lane's answer rests on:

  * the artifact pins and the exact 37-byte diff census vs PD4 (site + cave);
  * the set_mac worker CA 0x840B4 record branch: 0x840DE/0x840E2/0x840E4, the
    record build, the apply call CA 0xF4744 at 0x84164, the return at 0x84168,
    the per-link argument CA 0x84116, the role read CA 0x8415C;
  * the apply CA 0xF4744's COMPLETE store census (linear decode): the 12-byte
    row CA 0x01067260, the hash chain CA 0x01066A60, the allocator bitmap
    CA 0x001ADA40, the per-link mutex pair CA 0xB286C/CA 0xB285C - and the
    per-user block CA 0x01064260 behind record[8]==0 (not our path);
  * that CA 0xF4744 writes NO beacon machinery: the literal set is asserted and
    compared against the beacon structures (wheel 0x00117C00/0x00117FD8, band
    state 0x0015CA08+0x14D0, per-VAP table 0x00416480, data-path base
    0x00173800, the MAC TX/enable registers, the per-link 0x00174BF0);
  * the beacon build's own read of u8[perlink+1]: CA 0xA3AB8/0xA3ABC (the
    published per-link at bandctx+0x1A00), 0xA3B8C ldrb [r2,#1], 0xA3BA4
    mla 0x118, 0xA3BA8 strb [r2,#0x116];
  * the event callbacks CA 0x745E0/0x7469C index the data path with
    0xFC0*[perlink+0] + 0x7E0*[perlink+1] from base CA 0x00173800;
  * the PD17 cave semantics: unarmed = the vendor call byte-for-byte
    (push/mov/bl CA 0xF4744/pop), armed = restore u8[perlink+1] from the
    host-written cell CA 0x1083E4 after the apply;
  * the cave lives in the PD4 zero static-data gap and no literal/branch/ADR
    reference the region; the arm/saved cells stay zero in the image;
  * tamper negatives: a flipped artifact byte, the wrong base blob, a wrong
    window sha16 and overlapping segments are all refused.

Usage:
  .provision-venv/bin/python tools/kat_pd17.py             # KAT
  .provision-venv/bin/python tools/kat_pd17.py --decode    # census dump
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(LANE, "..", "..", "..", ".."))
TOOLDIR = os.path.join(REPO, "opensource", "docs", "incoming",
                       "wifi-bench-tooling", "tools")
RECIPE_FILE = os.path.join(LANE, "PD17-ROLERESTORE.recipe.json")
BUILDER = os.path.join(TOOLDIR, "fw_patch_builder.py")

VENDOR = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
PD4 = "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin"
ARTIFACT = "/home/shibbityshwab/recordapply/artifacts/FIRMWARE.PD17.bin"
MANIFEST = "/home/shibbityshwab/recordapply/artifacts/manifest-PD17.json"
SCRATCH = "/home/shibbityshwab/recordapply/scratch"

PIN_VENDOR = ("7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b",
              928920)
PIN_PD4 = ("cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1",
           928920)
PIN_PD17 = ("4fa45dab7005a8ad4775322be8eb8e23fbb6ca072c4bee7cf854397de4baccb9",
            928920)
CPU_BASE = 0x40000
FW_PHYS = 0x406B8000          # host phys = CA + 0x406B8000
DEV_PHYS = 0x3B8000           # device phys = CA + 0x3B8000

# PD17 windows (file offsets, CA = file + 0x40000)
SITE_FILE = 0x44164
CAVE_FILE = 0xC83A0
CAVE_LEN = 36
ARM_CA = 0x1083E0
SAVED_CA = 0x1083E4
ARM_MAGIC = 0x5A

# the PD4 zero static-data gap (sibling lane wifi-rx-frame-filter 3.3)
GAP = (0x108197, 0x108413)
# regions already owned by other research artifacts in the same gap
USED_GAP = {
    "PD4 stub cave": (0x108240, 0x108280),
    "PD11 filter cave/counters/arm": (0x1082C0, 0x108391),
    "PD9 funnel counters": (0x108318, 0x108320),
}

# CA 0xF4744's complete literal set (linear decode; the two tags are log ids)
F4744_LITERALS = {
    0x0F48A8: 0x001ADA40,   # allocator bitmap (FW-RAM, 16 B = 128 slots)
    0x0F48AC: 0x01067260,   # 12-byte admission table (PKTRAM)
    0x0F48BC: 0x01064260,   # 0x50-byte per-user record (record[8]==0 path)
    0x0F48B4: 0x01066A60,   # 512-entry hash chain heads (PKTRAM)
    0x0F48B0: 0x107A10EF,   # log tag constant
    0x0F48B8: 0x103710EF,   # log tag constant
}
# structures that must NOT appear in the apply's literal set (beacon machinery)
FORBIDDEN_IN_F4744 = {
    0x00117C00: "deadline wheel object",
    0x00117FD8: "deadline wheel head",
    0x0015CA08: "band object (band 0)",
    0x0015E570: "band object (band 1)",
    0x0015DED8: "band state (band0 + 0x14D0)",
    0x0015FA40: "band state (band1 + 0x14D0)",
    0x00174BF0: "per-link",          # read as an ARGUMENT (r0), never a literal
    0x00416480: "per-VAP state table",
    0x00173800: "data-path object base",
    0x0040108214: "band0 MAC enable",
    0x0040114500: "band1 MAC block",
    0x004010C220: "band1 SMAC enable",
    0x004011080C: "band0 MAC-start",
    0x00119758: "module context",
}

# the linear store census of CA 0xF4744 (mnemonic, op_str) - 23 stores
F4744_STORES = [
    (0x0F474E, "strh", "r3, [r6, #-0x4]!"),
    (0x0F478C, "strh.w", "r8, [r3, #6]"),
    (0x0F4790, "str", "r7, [r3, #8]"),
    (0x0F4796, "str", "r1, [sp, #4]"),
    (0x0F479C, "strb", "r2, [r3, #4]"),
    (0x0F47A4, "strb", "r2, [r3, #4]"),
    (0x0F47B2, "strh", "r2, [r3, #4]"),
    (0x0F47D6, "strh.w", "r8, [r1, #4]"),
    (0x0F47DA, "str.w", "r7, [sb, r5]"),
    (0x0F47E0, "strb", "r3, [r1, #6]"),
    (0x0F47E4, "strb", "r3, [r1, #7]"),
    (0x0F47EE, "strh", "r3, [r1, #8]"),
    (0x0F47FA, "strb", "r3, [r1, #9]"),
    (0x0F4802, "strb", "r3, [r1, #9]"),
    (0x0F480A, "strb", "r3, [r1, #9]"),
    (0x0F4812, "strb", "r3, [r1, #9]"),
    (0x0F481A, "strb", "r3, [r1, #9]"),
    (0x0F4824, "strb", "r3, [r1, #0xa]"),
    (0x0F4828, "strb", "r3, [r1, #0xb]"),
    (0x0F4838, "str", "r3, [sp, #0xc]"),
    (0x0F488E, "str", "r3, [r5]"),
    (0x0F4890, "str.w", "r4, [r2, fp]"),
    (0x0F489C, "strb", "r2, [r3, #4]"),
]

# the cave instruction schedule (address, mnemonic, op_str) - 12 instructions
CAVE_SCHEDULE = [
    (0x1083A0, "push", "{r4, lr}"),
    (0x1083A2, "mov", "r4, r5"),
    (0x1083A4, "bl", "#0xf4744"),
    (0x1083A8, "ldr", "r2, [pc, #0x10]"),
    (0x1083AA, "ldrb", "r2, [r2]"),
    (0x1083AC, "cmp", "r2, #0x5a"),
    (0x1083AE, "bne", "#0x1083ba"),
    (0x1083B0, "ldr.w", "r0, [r4, #0x4b0]"),
    (0x1083B4, "ldr", "r1, [pc, #8]"),
    (0x1083B6, "ldrb", "r1, [r1]"),
    (0x1083B8, "strb", "r1, [r0, #1]"),
    (0x1083BA, "pop", "{r4, pc}"),
]
CAVE_LITERALS = {0x1083BC: ARM_CA, 0x1083C0: SAVED_CA}


def sha256b(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha16(b: bytes) -> str:
    return sha256b(b)[:16]


def ca(data: bytes, ca_addr: int, n: int) -> bytes:
    off = ca_addr - CPU_BASE
    return data[off:off + n]


class KAT:
    def __init__(self):
        self.pass_ = 0
        self.fail = 0
        self.fails = []

    def check(self, name, cond, detail=""):
        if cond:
            self.pass_ += 1
            print(f"PASS {self.pass_ + self.fail:3d}  {name}")
        else:
            self.fail += 1
            self.fails.append(f"{name}  {detail}")
            print(f"FAIL {self.pass_ + self.fail:3d}  {name}  {detail}")

    def eq(self, name, got, want):
        self.check(name, got == want, f"got={got!r} want={want!r}")


def md():
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    m = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    m.detail = True
    return m


def dis_ca(data: bytes, ca_addr: int, n: int):
    return list(md().disasm(ca(data, ca_addr, n), ca_addr))


def lit_targets(insns, data: bytes):
    out = {}
    for ins in insns:
        if not ins.mnemonic.startswith("ldr") or "pc" not in ins.op_str:
            continue
        m = re.search(r"\[pc, #(0x[0-9a-f]+|\d+)\]", ins.op_str)
        if not m:
            continue
        pool = ((ins.address + 4) & ~3) + int(m.group(1), 0)
        off = pool - CPU_BASE
        val = struct.unpack_from("<I", data, off)[0] if 0 <= off <= len(data) - 4 else None
        out[pool] = val
    return out


def load_builder():
    if TOOLDIR not in sys.path:
        sys.path.insert(0, TOOLDIR)
    import fw_patch_builder as B  # noqa: E402
    return B


def read(path):
    with open(path, "rb") as f:
        return f.read()


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------
def checks(k: KAT) -> None:
    vendor = read(VENDOR)
    pd4 = read(PD4)
    art = read(ARTIFACT)
    B = load_builder()

    # --- pins -------------------------------------------------------------
    k.eq("vendor sha256", sha256b(vendor), PIN_VENDOR[0])
    k.eq("vendor len", len(vendor), PIN_VENDOR[1])
    k.eq("PD4 sha256", sha256b(pd4), PIN_PD4[0])
    k.eq("PD4 len", len(pd4), PIN_PD4[1])
    k.eq("artifact sha256", sha256b(art), PIN_PD17[0])
    k.eq("artifact len", len(art), PIN_PD17[1])
    man = json.load(open(MANIFEST))
    k.eq("manifest schema", man.get("schema"), "hi5622-fw-patch-manifest/1")
    build = [b for b in man.get("builds", []) if b.get("patch") == "PD17"]
    k.eq("manifest has the PD17 build", len(build), 1)
    k.check("manifest verified flag", bool(build) and build[0].get("verified") is True)
    k.eq("manifest sha256", build[0].get("out_sha256") if build else None, PIN_PD17[0])

    rec = json.load(open(RECIPE_FILE))
    k.eq("recipe schema", rec.get("schema"), "hi5622-fw-patch-recipe/1")
    k.eq("recipe name", rec.get("name"), "PD17")
    k.eq("recipe source pin", rec["source"]["sha256"], PIN_PD4[0])
    k.eq("recipe segments", len(rec["segments"]), 2)

    # --- provenance: re-derive PD17 from PD4 through the shared builder ----
    os.makedirs(SCRATCH, exist_ok=True)
    redo = os.path.join(SCRATCH, "derive")
    shutil.rmtree(redo, ignore_errors=True)
    os.makedirs(redo)
    p = subprocess.run(
        [sys.executable, BUILDER, "--build", "PD17",
         "--recipe-file", RECIPE_FILE, "--fw", PD4,
         "--allow-other-source", "--deploy-name", "FIRMWARE.PD17.bin",
         "--out", redo, "--no-decode"],
        capture_output=True, text=True)
    k.check("builder re-derive exit 0", p.returncode == 0, p.stderr[-300:])
    redone = os.path.join(redo, "FIRMWARE.PD17.bin")
    k.check("builder re-derive exists", os.path.isfile(redone))
    if os.path.isfile(redone):
        k.eq("builder re-derive byte-identical", sha256b(read(redone)), PIN_PD17[0])

    # --- diff census ------------------------------------------------------
    diffs = [i for i in range(len(pd4)) if pd4[i] != art[i]]
    k.eq("diff count vs PD4", len(diffs), 37)
    k.eq("site diff bytes", [i for i in diffs if 0x44164 <= i < 0x44168],
         [0x44164, 0x44166, 0x44167])
    cave_diff = [i for i in diffs if CAVE_FILE <= i < CAVE_FILE + CAVE_LEN]
    k.eq("cave diff bytes", len(cave_diff), 34)
    k.eq("no diff outside the two windows",
         [i for i in diffs if not (0x44164 <= i < 0x44168 or
                                   CAVE_FILE <= i < CAVE_FILE + CAVE_LEN)], [])
    k.check("image length unchanged", len(art) == len(pd4))

    # --- the site ---------------------------------------------------------
    src4 = pd4[SITE_FILE:SITE_FILE + 4]
    k.eq("site source bytes", src4.hex(), "70f0eefa")
    k.eq("site source sha16", sha16(src4), "3a55709eefff70f0")
    patched4 = art[SITE_FILE:SITE_FILE + 4]
    k.eq("site patched bytes", patched4.hex(), "84f01cf9")
    k.check("site patched decodes bl 0x1083a0",
            f"{dis_ca(art, 0x84164, 4)[0].mnemonic} "
            f"{dis_ca(art, 0x84164, 4)[0].op_str}" == "bl #0x1083a0")
    k.check("site source decodes bl 0xf4744",
            f"{dis_ca(pd4, 0x84164, 4)[0].mnemonic} "
            f"{dis_ca(pd4, 0x84164, 4)[0].op_str}" == "bl #0xf4744")
    worker = dis_ca(pd4, 0x840B4, 0x100)
    intro = "\n".join(f"{i.address:08x} {i.mnemonic} {i.op_str}" for i in worker)
    for frag in ["840de ldrb.w r3, [r5, #0x3e9]",
                 "840e2 cmp r3, #2",
                 "840e4 bne #0x8416a",
                 "84116 ldr.w r0, [r5, #0x4b0]",
                 "84144 movs r3, #1",
                 "84146 strb.w r3, [sp, #8]",
                 "8415c ldrb r3, [r0, #1]",
                 "8415e mov r1, sp",
                 "84160 strb.w r3, [sp, #9]",
                 "84164 bl #0xf4744",
                 "84168 b #0x84156"]:
        k.check(f"worker decode: {frag}", frag in intro)
    # the per-link argument is r0 = u32[mctx+0x4b0]; r1 = sp before the apply
    k.check("apply args: r0 = per-link, r1 = record",
            intro.index("84116 ldr.w r0, [r5, #0x4b0]") <
            intro.index("8415c ldrb r3, [r0, #1]") <
            intro.index("84164 bl #0xf4744"))
    # the worker does not re-read perlink[1] after the role read: the restore
    # inside/after the apply cannot change the row
    perlink_reads = [i for i in worker if i.mnemonic.startswith("ldrb")
                     and i.op_str.replace(" ", "").startswith("r3,[r0,#1]")]
    k.eq("worker perlink[1] reads", [hex(i.address) for i in perlink_reads],
         ["0x8415c"])

    # --- the cave ---------------------------------------------------------
    k.eq("cave source is RAZ", sha16(pd4[CAVE_FILE:CAVE_FILE + CAVE_LEN]),
         sha16(b"\x00" * CAVE_LEN))
    cave = art[CAVE_FILE:CAVE_FILE + CAVE_LEN]
    got_sched = [(i.address, i.mnemonic, i.op_str)
                 for i in dis_ca(art, 0x1083A0, len(cave))]
    got_sched = [x for x in got_sched if x[0] < 0x1083BC]
    k.eq("cave instruction schedule", got_sched, CAVE_SCHEDULE)
    k.eq("cave literals", {p: lit_targets(dis_ca(art, 0x1083A0, len(cave)), art)[p]
                           for p in CAVE_LITERALS}, CAVE_LITERALS)
    k.check("cave inside the PD4 zero gap", GAP[0] <= 0x1083A0 and
            0x1083A0 + CAVE_LEN <= GAP[1])
    k.check("arm/saved cells inside the gap", GAP[0] <= ARM_CA < GAP[1] and
            GAP[0] <= SAVED_CA < GAP[1])
    k.eq("arm cell zero in PD4", ca(pd4, ARM_CA, 1), b"\x00")
    k.eq("saved cell zero in PD4", ca(pd4, SAVED_CA, 1), b"\x00")
    k.eq("arm cell zero in PD17", ca(art, ARM_CA, 1), b"\x00")
    k.eq("saved cell zero in PD17", ca(art, SAVED_CA, 1), b"\x00")
    for name, (lo, hi) in USED_GAP.items():
        k.check(f"cave does not overlap {name}",
                not (0x1083A0 < hi and lo < 0x1083A0 + CAVE_LEN + 2))

    # --- no reference into the cave region --------------------------------
    insns = list(md().disasm(vendor, CPU_BASE)) if False else None
    # sweep both images for literal/branch targets in the cave window
    def refs_in(data, lo, hi):
        hits = []
        pos = 0
        cs = md()
        # literal census by scanning every 2-byte aligned position is
        # expensive; use the resync sweep pattern
        n = len(data)
        p = 0
        while p + 2 <= n:
            got = None
            for insn in cs.disasm(data[p:p + 4], CPU_BASE + p):
                got = insn
                break
            if got is None:
                p += 2
                continue
            m2 = re.match(r"#0x([0-9a-f]+)$", got.op_str)
            if m2:
                t = int(m2.group(1), 16)
                if lo <= t < hi:
                    hits.append((got.address, got.mnemonic, got.op_str))
            if got.mnemonic.startswith("ldr") and "pc" in got.op_str:
                m3 = re.search(r"\[pc, #(0x[0-9a-f]+|\d+)\]", got.op_str)
                if m3:
                    pool = ((got.address + 4) & ~3) + int(m3.group(1), 0)
                    off = pool - CPU_BASE
                    if 0 <= off <= n - 4:
                        v = struct.unpack_from("<I", data, off)[0]
                        if lo <= v < hi:
                            hits.append((got.address, "literal", hex(v)))
            p += 2
        return hits
    k.eq("no literal/branch ref into the cave window (vendor)",
         refs_in(vendor, 0x1083A0, 0x1083A0 + CAVE_LEN + 2), [])
    k.eq("no literal/branch ref into the cave window (PD4)",
         refs_in(pd4, 0x1083A0, 0x1083A0 + CAVE_LEN + 2), [])
    k.eq("no literal/branch ref into the arm/saved cells (PD4)",
         refs_in(pd4, ARM_CA, SAVED_CA + 1), [])

    # --- unarmed equivalence ----------------------------------------------
    k.check("unarmed path = vendor call (mnemonic sequence)",
            [x[1] for x in got_sched[:3]] == ["push", "mov", "bl"] and
            got_sched[5][1] in ("cmp",) and got_sched[11][1] == "pop")
    unarmed = [x for x in got_sched if x[0] <= 0x1083AE]
    k.check("unarmed path has no store at all",
            [x for x in unarmed if x[1].startswith("str")] == [])
    k.check("the armed restore is after the gate",
            [x for x in got_sched if x[1].startswith("str")] ==
            [(0x1083B8, "strb", "r1, [r0, #1]")])
    k.eq("unarmed stack push/pop pair", (got_sched[0][1], got_sched[11][1]),
         ("push", "pop"))

    # --- the apply CA 0xF4744's write census ------------------------------
    f = dis_ca(pd4, 0xF4744, 0x180)
    f = [i for i in f if i.address <= 0xF48A6]
    stores = [(i.address, i.mnemonic, i.op_str) for i in f
              if i.mnemonic.startswith("str") or i.mnemonic == "stm"]
    k.eq("0xF4744 store census", stores, F4744_STORES)
    k.eq("0xF4744 literal set", lit_targets(f, pd4), F4744_LITERALS)
    bad = sorted(set(F4744_LITERALS.values()) & set(FORBIDDEN_IN_F4744))
    k.eq("0xF4744 literals touch no beacon structure", bad, [])
    k.check("0xF4744 calls the per-link lock pair",
            "bl #0xb286c" in "\n".join(f"{i.mnemonic} {i.op_str}" for i in f) and
            "bl #0xb285c" in "\n".join(f"{i.mnemonic} {i.op_str}" for i in f))
    k.check("per-user block behind record[8]==0",
            "f47b4 ldrb r2, [r4, #8]" in
            "\n".join(f"{i.address:05x} {i.mnemonic} {i.op_str}" for i in f) and
            "f47b8 bne #0xf482a" in
            "\n".join(f"{i.address:05x} {i.mnemonic} {i.op_str}" for i in f))
    k.check("apply store operands carry no device address",
            all("0x40" not in op for _, _, op in F4744_STORES))

    # --- the beacon build reads perlink[1] --------------------------------
    bb = dis_ca(pd4, 0xA3A00, 0x220)
    bb_s = "\n".join(f"{i.address:05x} {i.mnemonic} {i.op_str}" for i in bb)
    for frag in ["a3ab8 add.w r3, sb, #0x1a00",
                 "a3abc ldr r2, [r3]",
                 "a3ac2 cmp r2, #0",
                 "a3ac4 bne #0xa3b8c",
                 "a3b8c ldrb r2, [r2, #1]",
                 "a3b8e cmp r2, #1",
                 "a3b9e mov.w r0, #0x118",
                 "a3ba2 ldr r1, [pc, #0xa0]",
                 "a3ba4 mla r2, r0, r2, r1",
                 "a3ba8 strb.w r3, [r2, #0x116]"]:
        k.check(f"beacon build decode: {frag}", frag in bb_s)
    k.eq("beacon build per-VAP table literal",
         lit_targets(bb, pd4)[0xA3C44], 0x00416480)
    k.check("beacon build table stride 0x118", "mov.w r0, #0x118" in bb_s)

    # the event callbacks index the data path with perlink[0]/[1]
    for start, frags in (
        (0x745E0, ["74600 mov.w r3, #0x7e0",
                   "74604 ldrb r2, [r4, #1]",
                   "74606 ldrb r6, [r4]",
                   "74608 muls r3, r2, r3",
                   "7460a mov.w r2, #0xfc0",
                   "7460e mla r6, r2, r6, r3",
                   "74612 ldr r3, [pc, #0x84]"]),
        (0x7469C, ["746bc mov.w r3, #0xfc0",
                   "746c0 ldrb r2, [r4]",
                   "746c2 ldrb r6, [r4, #1]"]),
    ):
        ev = dis_ca(pd4, start, 0xA0)
        ev_s = "\n".join(f"{i.address:05x} {i.mnemonic} {i.op_str}" for i in ev)
        for frag in frags:
            k.check(f"event callback {start:#x}: {frag}", frag in ev_s)
        k.eq(f"event callback {start:#x} base literal",
             [v for p, v in lit_targets(ev, pd4).items() if v == 0x00173800],
             [0x00173800])

    # the band publisher: published per-link at bandobj+0x1A00 and the clamp
    pub = dis_ca(pd4, 0x48A60, 0x28)
    pub_s = "\n".join(f"{i.address:05x} {i.mnemonic} {i.op_str}" for i in pub)
    for frag in ["48a68 add.w r3, r4, #0x1a00",
                 "48a6c str.w sl, [r3]",
                 "48a70 ldrb.w r3, [sl, #1]",
                 "48a78 cmp r3, #2",
                 "48a7e strb.w r3, [r4, #0xd70]"]:
        k.check(f"band publisher decode: {frag}", frag in pub_s)

    # --- host-visible addresses -------------------------------------------
    k.eq("per-link host phys", 0x174BF0 + FW_PHYS, 0x4082CBF0)
    k.eq("role byte host phys", 0x174BF1 + FW_PHYS, 0x4082CBF1)
    k.eq("arm cell host phys", ARM_CA + FW_PHYS, 0x407C03E0)
    k.eq("saved cell host phys", SAVED_CA + FW_PHYS, 0x407C03E4)
    k.eq("table host phys (PKTRAM window)", 0x01067260 - 0x01000000 + 0x401D8000,
         0x4023F260)
    k.eq("bitmap host phys", 0x001ADA40 + FW_PHYS, 0x40865A40)
    # the band resolver that makes per-link = bank0+0x10 (ROLE-FIX)
    br = dis_ca(pd4, 0xF4F48, 0x18)
    br_s = "\n".join(f"{i.address:05x} {i.mnemonic} {i.op_str}" for i in br)
    k.check("bank resolver 0xE28 stride", "movw r0, #0xe28" in br_s)
    k.eq("bank resolver literal = the per-link",
         lit_targets(br, pd4)[0xF4F60], 0x00174BF0)

    # --- tamper negatives -------------------------------------------------
    tam = bytearray(art)
    tam[CAVE_FILE + 5] ^= 0x01
    tamdir = os.path.join(SCRATCH, "tamper")
    shutil.rmtree(tamdir, ignore_errors=True)
    os.makedirs(tamdir)
    tampath = os.path.join(tamdir, "FIRMWARE.PD17.bin")
    with open(tampath, "wb") as fh:
        fh.write(tam)
    p = subprocess.run(
        [sys.executable, BUILDER, "--verify", tampath, "--patch", "PD17",
         "--recipe-file", RECIPE_FILE, "--fw", PD4, "--allow-other-source"],
        capture_output=True, text=True)
    k.check("tampered artifact refused", p.returncode != 0,
            p.stdout[-200:] + p.stderr[-200:])

    p = subprocess.run(
        [sys.executable, BUILDER, "--build", "PD17",
         "--recipe-file", RECIPE_FILE, "--fw", VENDOR,
         "--allow-other-source", "--out", tamdir, "--no-decode"],
        capture_output=True, text=True)
    k.check("wrong base blob refused (vendor != PD4)",
            p.returncode != 0 and "source" in (p.stdout + p.stderr),
            (p.stdout + p.stderr)[-300:])

    good = json.loads(json.dumps(rec))
    bad = json.loads(json.dumps(rec))
    bad["segments"][1]["source_sha16"] = "0" * 16
    badpath = os.path.join(tamdir, "bad-sha16.recipe.json")
    json.dump(bad, open(badpath, "w"))
    p = subprocess.run(
        [sys.executable, BUILDER, "--build", "PD17", "--recipe-file", badpath,
         "--fw", PD4, "--allow-other-source", "--out", tamdir, "--no-decode"],
        capture_output=True, text=True)
    k.check("wrong window sha16 refused", p.returncode != 0)

    ov = json.loads(json.dumps(rec))
    ov["segments"].append(dict(ov["segments"][0], file="0x44165"))
    ovpath = os.path.join(tamdir, "overlap.recipe.json")
    json.dump(ov, open(ovpath, "w"))
    p = subprocess.run(
        [sys.executable, BUILDER, "--build", "PD17", "--recipe-file", ovpath,
         "--fw", PD4, "--allow-other-source", "--out", tamdir, "--no-decode"],
        capture_output=True, text=True)
    k.check("overlapping segments refused", p.returncode != 0)


def dump() -> int:
    pd4 = read(PD4)
    art = read(ARTIFACT)
    print("== PD17 cave decode ==")
    for i in dis_ca(art, 0x1083A0, CAVE_LEN):
        print(f"  {i.address:08x}: {i.bytes.hex():<10} {i.mnemonic:<8} {i.op_str}")
    print("== CA 0xF4744 store census ==")
    f = [i for i in dis_ca(pd4, 0xF4744, 0x180) if i.address <= 0xF48A6]
    for i in f:
        if i.mnemonic.startswith("str") or i.mnemonic == "stm":
            print(f"  {i.address:08x}: {i.mnemonic:<8} {i.op_str}")
    print("== CA 0xF4744 literal set ==")
    for p, v in sorted(lit_targets(f, pd4).items()):
        print(f"  pool {p:06x} = {v:08x}")
    print("== beacon build: u8[perlink+1] read ==")
    for i in dis_ca(pd4, 0xA3AB8, 0xF8):
        if 0xA3AB8 <= i.address <= 0xA3BB0:
            print(f"  {i.address:08x}: {i.mnemonic:<8} {i.op_str}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--decode", action="store_true")
    a = ap.parse_args()
    if a.decode:
        return dump()
    print("KAT PD17 (host-only, device-free)")
    k = KAT()
    checks(k)
    print(f"\nRESULT: {k.pass_} PASS / {k.fail} FAIL")
    if k.fail:
        for f in k.fails:
            print("  FAILED:", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
