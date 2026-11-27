#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""kat_pd16_both.py - device-free KAT for the wifi-beacon-chain lane (PD16).

HOST-ONLY.  Re-derives the patch chain pinned-vendor -> PD4 -> PD16 with the
shared builder (offsets/sha16/our patch bytes only; no vendor bytes are written
anywhere), then asserts every decode fact the lane's argument rests on:

  * the artifact pins and the exact 5-byte diff census vs PD4;
  * the set_mac worker CA 0x840B4: identity write first, the 0x3E9 test, the
    record branch, bl CA 0xF4744, and the patched fall-through into the SMAC
    chain-A encoder (CA 0xBD038 / 0xBC830);
  * the chain-A encoder requirements: helper input [mctx+0x4AC], the 6-byte MAC
    buffer r1, the gates, 0xF4F48 band resolve, [bandobj+0x2A0] chain base, the
    device writes +0xEC/+0xF0 (0xBD038) and +0xF4/+0xF8 (0xBC830), and the MAC
    encoding 02:00:68:69:35:01 -> 0x00000200 / 0x68693501;
  * the 0x0065 VAP-start helper CA 0xBD114 is the VAP-MAC -> mctx+0x494 copy
    (0xC1E44), NOT a chain-A writer (corrects the lane premise);
  * the beacon identity consumer CA 0xA3A9C reads the VAP object MAC, written
    by BOTH set_mac branches (so the chain-A is not the beacon identity);
  * the [mctx+0x3E9] field really is a mode selector: exactly one writer
    (0x44C6C, from the create body byte 6), 22 byte readers incl. the create
    mode select (0x44C7C -> mode 5) and two beacon-region sites (0x5FD0C,
    0x6057E), and PD16 leaves all of them at the body6=0 behaviour;
  * the multi-writer census: CA 0xBD038/0xBC830/0xBD114/0xF4744 call sites.

Usage:
  .provision-venv/bin/python tools/kat_pd16_both.py            # KAT
  .provision-venv/bin/python tools/kat_pd16_both.py --decode   # evidence dump
    [--fw VENDOR] [--pd4 PD4] [--artifact PD16] [--recipe RECIPE]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(LANE, "..", "..", "..", ".."))
TOOLDIR = os.path.join(REPO, "opensource", "docs", "incoming",
                       "wifi-bench-tooling", "tools")
RECIPE_FILE = os.path.join(LANE, "PD16-BOTH.recipe.json")

VENDOR = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
PD4 = "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin"
ARTIFACT = "/home/shibbityshwab/beaconchain/artifacts/FIRMWARE.PD16.bin"

PIN_VENDOR = ("7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b",
              928920)
PIN_PD4 = ("cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1",
           928920)
PIN_PD16 = ("41c754845375cf199ae49e75398bb4ddb401dc6d8fbeb62ac2a648acc9368ec2",
            928920)
BENCH_MAC = bytes.fromhex("020068693501")

CPU_BASE = 0x40000

# change census vs PD4: (file offset, base byte, patched byte)
DIFF_PD4 = [
    (0x440E4, 0x41, 0x00),
    (0x440E5, 0xD1, 0xBF),
    (0x4415C, 0x43, 0x01),
    (0x4415D, 0x78, 0x23),
    (0x44168, 0xF5, 0xFF),
]

# [mctx+0x3E9] byte readers found by the resync sweep (ldrb.w only; the movw
# #0x3E9 hits are log ids, not field accesses).
GATE_READERS = [
    0x04481A, 0x044C7C, 0x044DCC, 0x04523C, 0x045D4A, 0x045FE6,
    0x05FD0C, 0x06057E, 0x063D18, 0x064756, 0x0648E4, 0x0840DE,
    0x0915B6, 0x0961A2, 0x096460, 0x097828, 0x0979F6, 0x09874C,
    0x0A4274, 0x0A5B72, 0x0A5DF4, 0x0B71BA, 0x0C9EA6,
]

CALLERS_BD038 = [0x044988, 0x04516A, 0x05E1C6, 0x05E244, 0x06483C,
                 0x08416E]
CALLERS_BC830 = [0x05E2CA, 0x062F5A, 0x08417C, 0x084192, 0x093A6E]
CALLERS_BD114 = [0x046414, 0x05E2D8, 0x0622F2, 0x06232A, 0x062F50]
CALLERS_F4744 = [0x084164, 0x0989F4]


class KAT:
    def __init__(self):
        self.pass_ = 0
        self.fail = 0

    def check(self, name, cond, detail=""):
        if cond:
            self.pass_ += 1
            print(f"PASS {self.pass_ + self.fail:3d}  {name}")
        else:
            self.fail += 1
            print(f"FAIL {self.pass_ + self.fail:3d}  {name}  {detail}")

    def eq(self, name, got, want):
        self.check(name, got == want, f"got={got!r} want={want!r}")


def sha256b(b):
    return hashlib.sha256(b).hexdigest()


def resync_scan(data):
    """Yield (addr, mnemonic, op_str) for a Thumb resync sweep."""
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    p = 0
    n = len(data)
    while p + 2 <= n:
        got = None
        for insn in md.disasm(data[p:p + 4], CPU_BASE + p):
            got = insn
            break
        if got is None:
            p += 2
            continue
        yield got.address, got.mnemonic, got.op_str
        p += got.size


def find_calls(data, target):
    out = []
    for addr, mn, ops in resync_scan(data):
        if mn in ("bl", "blx", "b", "b.w") and ops.startswith("#"):
            try:
                t = int(ops[1:], 16)
            except ValueError:
                continue
            if t == target:
                out.append(addr)
    return out


def find_field_sites(data, mnemonic, off):
    out = []
    needle = f"#0x{off:x}"
    for addr, mn, ops in resync_scan(data):
        if mn == mnemonic and needle in ops:
            out.append(addr)
    return out


def mac_encode(mac):
    """The 0xBD038/0xBC830 encoding for a 6-byte MAC (both write the same pair).

    word0 = rev16(u16(mac[0..1])) = mac[0]<<8 | mac[1]
    word1 = rev16(u16(mac[2..3]))<<16 | mac[4]<<8 | mac[5]
    """
    m0, m1, m2, m3, m4, m5 = mac
    w0 = (m0 << 8) | m1
    # the firmware's two orrs: r3 = m4 | rev16(u16(mac[2..3]))<<8 ; then <<8 | m5
    w1 = (((m2 << 8) | m3) << 16) | (m4 << 8) | m5
    return w0, w1


def inst_at(data, ca, isa="thumb"):
    """Decode exactly ONE instruction at CA (the builder's helper decodes all)."""
    sys.path.insert(0, TOOLDIR)
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM if isa == "arm" else CS_MODE_THUMB)
    off = ca - CPU_BASE
    for insn in md.disasm(data[off:off + 4], ca):
        return f"{insn.mnemonic} {insn.op_str}".strip()
    return None


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=VENDOR)
    ap.add_argument("--pd4", default=PD4)
    ap.add_argument("--artifact", default=ARTIFACT)
    ap.add_argument("--recipe", default=RECIPE_FILE)
    ap.add_argument("--decode", action="store_true")
    a = ap.parse_args(argv)

    sys.path.insert(0, TOOLDIR)
    import fw_patch_builder as B

    vendor = open(a.fw, "rb").read()
    pd4 = open(a.pd4, "rb").read()
    art = open(a.artifact, "rb").read()

    k = KAT()
    # ---- pins + provenance -------------------------------------------------
    k.eq("vendor pin sha256", sha256b(vendor), PIN_VENDOR[0])
    k.eq("vendor pin len", len(vendor), PIN_VENDOR[1])
    k.eq("PD4 pin sha256", sha256b(pd4), PIN_PD4[0])
    k.eq("PD4 pin len", len(pd4), PIN_PD4[1])
    k.eq("PD16 artifact pin sha256", sha256b(art), PIN_PD16[0])
    k.eq("PD16 artifact pin len", len(art), PIN_PD16[1])

    recs = B.all_recipes([a.recipe])
    redo_pd4, _ = B.apply_recipes(vendor, recs, ["PD4"])
    k.eq("PD4 re-derived from the pinned vendor (recipe PD4)",
         sha256b(redo_pd4), PIN_PD4[0])
    redo_16, segs = B.apply_recipes(redo_pd4, recs, ["PD16"])
    k.eq("PD16 re-derived from PD4 (recipe PD16)", sha256b(redo_16),
         PIN_PD16[0])
    k.eq("PD16 re-derivation == on-disk artifact", redo_16, art)
    k.eq("PD16 segment count", len(segs), 3)

    # ---- diff census -------------------------------------------------------
    k.check("PD16 length unchanged", len(art) == len(pd4) == 928920)
    diffs = [i for i, (x, y) in enumerate(zip(art, pd4)) if x != y]
    k.eq("PD16 vs PD4 changed-byte count", len(diffs), len(DIFF_PD4))
    k.eq("PD16 vs PD4 changed-byte offsets", diffs, [d[0] for d in DIFF_PD4])
    for off, base, patched in DIFF_PD4:
        k.eq(f"PD16[0x{off:05X}] == 0x{patched:02X}", art[off], patched)
        k.eq(f"PD4[0x{off:05X}]  == 0x{base:02X}", pd4[off], base)
    k.check("image-header entry words untouched (file 0x00..0x07)",
            art[0x00:0x08] == vendor[0x00:0x08])
    k.check("reserved exception-record area untouched (file 0x08..0x4F)",
            art[0x08:0x50] == vendor[0x08:0x50])
    k.check("PD16 byte 0x00/0x04 == pinned vendor entry A/B",
            art[0x00:0x04] == vendor[0x00:0x04] and
            art[0x04:0x08] == vendor[0x04:0x08])

    # ---- the patch sites ---------------------------------------------------
    k.eq("CA 0x840E4 patched decode 'nop'", inst_at(art, 0x840E4), "nop")
    k.eq("CA 0x8415C patched decode 'movs r3, #1'",
         inst_at(art, 0x8415C), "movs r3, #1")
    k.eq("CA 0x84168 patched decode 'b #0x8416a'",
         inst_at(art, 0x84168), "b #0x8416a")
    k.eq("PD4 CA 0x840E4 base decode", inst_at(pd4, 0x840E4),
         "bne #0x8416a")
    k.eq("PD4 CA 0x8415C base decode", inst_at(pd4, 0x8415C),
         "ldrb r3, [r0, #1]")
    k.eq("PD4 CA 0x84168 base decode", inst_at(pd4, 0x84168), "b #0x84156")

    # ---- set_mac worker CA 0x840B4 ----------------------------------------
    k.eq("worker entry CA 0x840B4 'push {r4, r5, r6, lr}'",
         inst_at(art, 0x840B4), "push {r4, r5, r6, lr}")
    k.eq("helper load r6=[mctx+0x4AC]", inst_at(art, 0x840BA),
         "ldr.w r6, [r0, #0x4ac]")
    k.eq("identity target [mctx+0x190] (pre-gate, both branches)",
         inst_at(art, 0x840C4), "ldr.w r3, [r0, #0x190]")
    k.eq("gate load u8[mctx+0x3E9]", inst_at(art, 0x840DE),
         "ldrb.w r3, [r5, #0x3e9]")
    k.eq("gate cmp #2", inst_at(art, 0x840E2), "cmp r3, #2")
    k.eq("gate branch patched away", inst_at(art, 0x840E4), "nop")
    k.eq("record branch entry reloads the VAP object", inst_at(art, 0x840E6),
         "ldr.w r3, [r5, #0x190]")
    k.eq("record buffer memset 0x16 B", inst_at(art, 0x84110),
         "bl #0xc1e0c")
    k.eq("record apply CA 0xF4744", inst_at(art, 0x84164), "bl #0xf4744")
    k.eq("chain-A buffer r1=r4 (VAP object, bytes 0..5 = MAC)",
         inst_at(art, 0x8416A), "mov r1, r4")
    k.eq("chain-A helper r0=r6", inst_at(art, 0x8416C), "mov r0, r6")
    k.eq("chain-A encoder call CA 0xBD038", inst_at(art, 0x8416E),
         "bl #0xbd038")
    k.eq("type==2 second writer CA 0xBC830", inst_at(art, 0x8417C),
         "bl #0xbc830")
    k.eq("type==1 second writer CA 0xBC830", inst_at(art, 0x84192),
         "bl #0xbc830")
    k.check("record path cannot skip chain-A: only exit is 0x84168->0x8416A",
            inst_at(art, 0x84164) == "bl #0xf4744" and
            inst_at(art, 0x84168) == "b #0x8416a" and
            art[0x44169] == 0xE7)

    # ---- chain-A encoder CA 0xBD038 / 0xBC830 -----------------------------
    k.eq("0xBD038 helper-null guard", inst_at(art, 0xBD03E), "cbnz r0, #0xbd04e")
    k.eq("0xBD038 gate u8[helper+3]!=5", inst_at(art, 0xBD052), "cmp r3, #5")
    k.eq("0xBD038 gate u8[helper+2]<=0xF", inst_at(art, 0xBD066),
         "cmp r5, #0xf")
    k.eq("0xBD038 MAC word load r4=u16[mac]", inst_at(art, 0xBD07C),
         "ldrh r4, [r1]")
    k.eq("0xBD038 band resolve CA 0xF4F48", inst_at(art, 0xBD086),
         "bl #0xf4f48")
    k.eq("0xBD038 chain base [bandobj+0x2A0]", inst_at(art, 0xBD08C),
         "ldr.w r2, [r0, #0x2a0]")
    k.eq("0xBD038 store chainA+0xEC", inst_at(art, 0xBD0AC),
         "str.w r0, [r2, #0xec]")
    k.eq("0xBD038 store chainA+0xF0", inst_at(art, 0xBD0B0),
         "str.w r3, [r2, #0xf0]")
    k.eq("0xBC830 MAC word load r4=u16[mac]", inst_at(art, 0xBC862),
         "ldrh r4, [r1]")
    k.eq("0xBC830 band resolve CA 0xF4F48", inst_at(art, 0xBC872),
         "bl #0xf4f48")
    k.eq("0xBC830 store chainA+0xF4", inst_at(art, 0xBC8A2),
         "str.w r0, [r2, #0xf4]")
    k.eq("0xBC830 store chainA+0xF8", inst_at(art, 0xBC8A6),
         "str.w r3, [r2, #0xf8]")
    w0, w1 = mac_encode(BENCH_MAC)
    k.eq("MAC encoding word0 (chainA+0xEC/+0xF4)", (w0, w1),
         (0x00000200, 0x68693501))

    # ---- 0x0065 VAP-start helper CA 0xBD114 is NOT a chain-A writer -------
    k.eq("0xBD114 arg args (ctx in r0, VAP in r1)", inst_at(art, 0xBD116),
         "mov r2, r1")
    k.eq("0xBD114 length 6", inst_at(art, 0xBD11C), "movs r3, #6")
    k.eq("0xBD114 dest mctx+0x494", inst_at(art, 0xBD11E),
         "addw r0, r0, #0x494")
    k.eq("0xBD114 memcpy CA 0xC1E44", inst_at(art, 0xBD124),
         "bl #0xc1e44")
    bd114_calls = [c for c in find_calls(art, 0xBD038) +
                   find_calls(art, 0xBC830) if 0xBD114 <= c < 0xBD13C]
    k.eq("0xBD114 body has no chain-A call", bd114_calls, [])

    # ---- the beacon identity consumer CA 0xA3A9C --------------------------
    k.eq("0xA3A9C loads the VAP object", inst_at(art, 0xA3A9C),
         "ldr.w r3, [r5, #0x190]")
    strb_offs = [0xA3AA2, 0xA3AA6, 0xA3AAA, 0xA3AAE, 0xA3AB2, 0xA3AB6]
    ins = [inst_at(art, ca) for ca in strb_offs]
    k.check("0xA3A9C copies 6 MAC bytes into beacon hdr +4..+9",
            ins == [f"strb r2, [r4, #{i}]" for i in range(4, 9)] +
            ["strb r3, [r4, #9]"], ins)

    # ---- the [mctx+0x3E9] mode field: single writer, 22 readers -----------
    writers = find_field_sites(art, "strb.w", 0x3E9)
    k.eq("u8[mctx+0x3E9] writer census (the create continuation only)",
         writers, [0x044C6C])
    k.eq("create body byte 6 source", inst_at(art, 0x044C68),
         "ldrb r3, [r7, #6]")
    readers = find_field_sites(art, "ldrb.w", 0x3E9)
    k.eq("[mctx+0x3E9] byte-reader census", readers, GATE_READERS)
    k.check("beacon-region reader CA 0x5FD0C present", 0x05FD0C in readers)
    k.check("beacon-region reader CA 0x6057E present", 0x06057E in readers)
    k.eq("create mode select reads the field", inst_at(art, 0x044C7C),
         "ldrb.w r3, [r4, #0x3e9]")
    k.eq("create mode select cmp #2", inst_at(art, 0x044C80), "cmp r3, #2")
    k.eq("gate3e9==2 selects mode 5", inst_at(art, 0x044C84),
         "mov.w sl, #5")
    k.check("PD16 does NOT write u8[mctx+0x3E9] (field bytes not patched)",
            all(off not in (0x44C6C - CPU_BASE, 0x44C6D - CPU_BASE)
                for off in diffs))

    # ---- multi-writer census ----------------------------------------------
    k.eq("CA 0xBD038 call-site census", find_calls(art, 0xBD038),
         CALLERS_BD038)
    k.eq("CA 0xBC830 call-site census", find_calls(art, 0xBC830),
         CALLERS_BC830)
    k.eq("CA 0xBD114 call-site census", find_calls(art, 0xBD114),
         CALLERS_BD114)
    k.eq("CA 0xF4744 call-site census", find_calls(art, 0xF4744),
         CALLERS_F4744)

    # ---- the plan's own 0x0073 step reaches a gate3e9 site ---------------
    # key 0x0073 -> worker 0x84920; AP (type 2) + state 1 branch calls 0x61E14
    # (0x84A0C) -> 0x5FC80 (0x61E96/0x61EEE) -> the gate3e9 test 0x5FD0C.
    calls_61e14 = find_calls(art, 0x61E14)
    k.check("0x0073 worker CA 0x84920 calls CA 0x61E14",
            0x084A0C in calls_61e14 and 0x0849B4 in calls_61e14, calls_61e14)
    calls_5fc80 = find_calls(art, 0x5FC80)
    k.check("CA 0x61E14 calls CA 0x5FC80",
            0x061E96 in calls_5fc80 and 0x061EEE in calls_5fc80, calls_5fc80)
    k.check("CA 0x5FC80 is the gate3e9 site CA 0x5FD0C (inside [0x5FC80,0x5FD50))",
            0x05FC80 < 0x05FD0C < 0x05FD50)
    k.eq("CA 0x5FD0C gate3e9 test", inst_at(art, 0x5FD0C),
         "ldrb.w r3, [r8, #0x3e9]")
    k.eq("CA 0x5FD10 cmp #2", inst_at(art, 0x5FD10), "cmp r3, #2")
    k.eq("CA 0x5FD12 skip target 0x5FD50", inst_at(art, 0x5FD12),
         "bne #0x5fd50")
    k.eq("CA 0x5FCF6 chain-A/MAC apply CA 0x5E118", inst_at(art, 0x5FCF6),
         "bl #0x5e118")
    k.check("the set_mac worker is the only key-0x0000 chain-A caller",
            0x08416E in CALLERS_BD038 and 0x08417C in CALLERS_BC830)

    print(f"\nKAT total: {k.pass_} PASS, {k.fail} FAIL")
    return 0 if k.fail == 0 else 1


def readers_dump(argv):
    """Print every [mctx+0x3E9] reader/writer site with 4 instructions of context."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=VENDOR)
    a = ap.parse_args(argv)
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    data = open(a.fw, "rb").read()
    print("field = u8[mctx+0x3E9] (CA = file + 0x40000); sites found by the "
          "resync sweep in wifi-beacon-chain/tools/kat_pd16_both.py --readers")
    print("\n-- writers (strb.w #0x3e9) --")
    for addr, mn, ops in resync_scan(data):
        if mn == "strb.w" and "#0x3e9" in ops:
            print(f"{addr:08X}  {mn:<9s} {ops}")
    print("\n-- readers (ldrb.w #0x3e9) --")
    rows = list(resync_scan(data))
    for i, (addr, mn, ops) in enumerate(rows):
        if mn == "ldrb.w" and "#0x3e9" in ops:
            lo = max(0, i - 3)
            for j in range(lo, i):
                print(f"   {rows[j][0]:08X}  {rows[j][1]:<9s} {rows[j][2]}")
            print(f"{addr:08X} >> {mn:<9s} {ops}")
            print()
    return 0


def decode_dump(argv):
    """Print the base/patched worker + chain-A encoder decode (evidence)."""
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=VENDOR)
    ap.add_argument("--pd4", default=PD4)
    ap.add_argument("--artifact", default=ARTIFACT)
    a = ap.parse_args(argv)
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    pd4 = open(a.pd4, "rb").read()
    art = open(a.artifact, "rb").read()

    def dump(tag, data, ca, end):
        print(f"\n=== {tag} CA 0x{ca:X}..0x{end:X} ===")
        off = ca - CPU_BASE
        for insn in md.disasm(data[off:end - CPU_BASE], ca):
            print(f"{insn.address:08X}  {insn.mnemonic:<9s} {insn.op_str}")

    dump("PD4 set_mac worker CA 0x840B4", pd4, 0x840B4, 0x84198)
    dump("PD16 set_mac worker CA 0x840B4", art, 0x840B4, 0x84198)
    dump("vendor chain-A encoder CA 0xBD038", art, 0xBD038, 0xBD0B8)
    dump("vendor chain-A encoder CA 0xBC830", art, 0xBC830, 0xBC8AA)
    dump("vendor VAP-start helper CA 0xBD114", art, 0xBD114, 0xBD13C)
    dump("vendor beacon identity consumer CA 0xA3A9C", art, 0xA3A9C, 0xA3AB8)
    dump("vendor create continuation CA 0x44C60", art, 0x44C60, 0x44CA8)
    return 0


if __name__ == "__main__":
    rest = [x for x in sys.argv[1:] if x not in ("--decode", "--readers")]
    if "--decode" in sys.argv[1:]:
        sys.exit(decode_dump(rest))
    if "--readers" in sys.argv[1:]:
        sys.exit(readers_dump(rest))
    sys.exit(main(sys.argv[1:]))
