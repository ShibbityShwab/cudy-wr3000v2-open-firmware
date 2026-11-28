#!/usr/bin/env python3
"""wifi-stage-gates - the 0x0065 VAP-start worker's DEEPER gates: who creates the
per-link beacon record, which gate skipped it for band 1, and the boot-safe
armed cave (PD19) that makes the deeper gate self-reporting.

HOST-ONLY. Reads the pinned local vendor firmware (HI5622_FW), the PD4 base
(HI5622_PD4) and the PD19 artifact (HI5622_PD19); never writes a device, never
touches the router. It never prints vendor firmware bytes: only CPU addresses,
mnemonics/operands, derived constants and OUR patch bytes.

Address conventions (project-wide):
    CA             = file offset + 0x40000
    FW-RAM phys    = 0x40000000 + CA + 0x6B8000   (BAR0 viewport 5)
    SMAC TCM phys  = 0x401C0000 + (CA - 0x400000) (BAR0 viewport 1)

Usage:
    python wifi_stage_gates_re.py --selftest   # device-free KAT; exit != 0 on failure
    python wifi_stage_gates_re.py --decode     # the gate/record/clearer decode
    python wifi_stage_gates_re.py --tables     # the gate + record + phys tables
    python wifi_stage_gates_re.py --probes     # the read-only probe pack
"""

import argparse
import hashlib
import json
import os
import sys

from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs

FW = os.environ.get("HI5622_FW",
                    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
PD4 = os.environ.get("HI5622_PD4", "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin")
PD19 = os.environ.get("HI5622_PD19", "/home/shibbityshwab/stagegates/FIRMWARE.PD19.bin")
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
PD4_SHA = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PD19_SHA = "bde65c3fe748fac339687d09c32d9a8487b97b97ecad97cf71706ea5d4e77157"
LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECIPE = os.path.join(LANE, "PD19.recipe.json")

# --- the key-0x0065 VAP-start worker (table 0x10C23C: 0x65 -> 0x46395) ------
W65 = 0x46394
G0_RESOLVE = 0x463AE       # bl 0x961AE  (0xFE578(0,u8[mctx])) -> r8; 0 -> log 0x517, return 100
G1_BAND = 0x463D4          # ldr.w sl,[r4,#0x4b8]; 0 -> log 0x51e, return 100
G2_PERLINK = 0x46450       # ldr.w r6,[r8,#0x4b0]; 0 -> log 0xfa, SKIP the block
G3_STATE = 0x464F2         # ldrb r3,[r6,#0x6c6]; ==1 -> beq 0x46460 (SKIP the block)
G4_ALLOC = 0x4650A         # bl 0xBF128(0xCE2,0x104,4,0x118) the 280-B record
G5_ALLOC = 0x46530         # bl 0xBF128(0xCE2,0x10d,0,0x5c) the 92-B descriptor
RECORD_STORES = (0x46588, 0x46590, 0x46596, 0x4659A)
STAGING = 0x46714           # str r0,[r5] with r5 = u32[perlink+0x6BC] = entry+0x48
ALLOC = 0xBF128
TEARDOWN = 0x5E95C          # frees the ctx link; does NOT clear entry+0x48
VAPSTOP = 0x87024           # the ONLY clearer of entry+0x48 / +0x6C4 / +0x6C6
BUILD = 0xA3A00             # the per-band beacon build (sub-3)
BUILD_STAMP = 0xA3BA8       # strb entry+0x116 = u16[state+0xC]>>10
SUB3_DEREF = 0x4C2B4        # ldr r2,[[ctx+0x4B0]+0x2b8]  (G2 must be open to build)
DISPATCH = 0x43D6C
DISPATCH_TABLE = 0x10C23C
CREATE = 0x449E4            # key 0x0064 VAP add/create: the 0x4B0/0x4B8 bind
CREATE_MEMSET = (0x44A80, 0x44A9C, 0x44AA0)   # memset(0xFE578(0,data[4])+0x490, 0, 0x6B0)
BIND = 0x44BBC

# --- host phys (FW-RAM = 0x40000000+CA+0x6B8000; TCM = 0x401C0000+(CA-0x400000)) ---
P_CTX = 0x119758
P_CTX_4B0, P_CTX_4B8 = 0x407D1C08, 0x407D1C10
P_BAND1_PUBLISH = 0x40817F70
P_BAND1_6C4, P_BAND1_6C6 = 0x4082E0DC, 0x4082E0DE
P_ENTRY1_48, P_ENTRY1_116 = 0x401D65E0, 0x401D66AE
P_ARM, P_MK_G4, P_MK_G5 = 0x407C0228, 0x407C022C, 0x407C0230
ARM_CA, MK_G4_CA, MK_G5_CA = 0x108228, 0x10822C, 0x108230
HOOKS = {0x4650A: "c1f045fe", 0x46530: "c1f056fe"}  # bl 0x108198 / bl 0x1081e0
CAVES = {0x108198: 68, 0x1081E0: 68}


def fwram(ca):
    return (0x40000000 + ca + 0x6B8000) & 0xFFFFFFFF


def tcm(ca):
    return (0x401C0000 + (ca - 0x400000)) & 0xFFFFFFFF


def load(path):
    with open(path, "rb") as f:
        return f.read()


class Img:
    def __init__(self, raw):
        self.raw = raw
        self.md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)

    def insn(self, ca):
        off = ca - 0x40000
        got = list(self.md.disasm(self.raw[off:off + 4], ca))
        return got[0] if got else None

    def text(self, ca):
        i = self.insn(ca)
        return "" if i is None else f"{i.mnemonic} {i.op_str}".strip()


def scan_strb(raw, offset):
    """Every `str*` to [rN,#offset] in the image (skip-data sweep)."""
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.skipdata = True
    hits = []
    want = "#0x%x" % offset
    for i in md.disasm(raw, 0x40000):
        if i.mnemonic.startswith("str") and want in i.op_str:
            hits.append(i.address)
    return hits


def decode(raw):
    im = Img(raw)
    return {ca: im.text(ca) for ca in
            [G0_RESOLVE, 0x463B4, G1_BAND, 0x463D8, G2_PERLINK, 0x46454, 0x46456,
             G3_STATE, 0x464F8, G4_ALLOC, 0x4650E, 0x46510, 0x46512, G5_ALLOC,
             0x46534, 0x46536, 0x46538, STAGING, RECORD_STORES[0], RECORD_STORES[3],
             0x46708, 0x4670C, 0x46710, 0x8702A, 0x87058, 0x8705C,
             TEARDOWN, 0x5E95E, BUILD_STAMP, 0x4C2B4, CREATE_MEMSET[2], BIND,
             DISPATCH + 0x0A, 0x43DF2, 0x10C248, 0x10C250, 0x10C260]}


def tables(raw):
    im = Img(raw)
    return [
        ("G0", hex(G0_RESOLVE), im.text(G0_RESOLVE), "log 0x517 / return 100"),
        ("G1", hex(G1_BAND), im.text(G1_BAND), "u32[mctx+0x4B8] (the band object)"),
        ("G2", hex(G2_PERLINK), im.text(G2_PERLINK), "u32[0x961AE(u8[mctx])+0x4B0] (the per-link)"),
        ("G3", hex(G3_STATE), im.text(G3_STATE), "u8[perlink+0x6C6] == 1 -> skip"),
        ("G4", hex(G4_ALLOC), im.text(G4_ALLOC), "alloc 0x118 B record; NULL -> log 0x106 skip"),
        ("G5", hex(G5_ALLOC), im.text(G5_ALLOC), "alloc 0x5C B descriptor; NULL -> log 0x10F skip"),
        ("staging", hex(STAGING), im.text(STAGING), "entry+0x48 = translate(record+0x20)"),
        ("clearer", hex(0x8702A), im.text(0x8702A) + " ; " + im.text(0x87058) + " ; " + im.text(0x8705C),
         "the VAP stop: the ONLY clearer of +0x48/+0x6C4/+0x6C6"),
        ("teardown", hex(TEARDOWN), im.text(TEARDOWN) + " ; " + im.text(0x5E95E),
         "frees the ctx link, NOT the staging"),
        ("+0x116 writer", hex(BUILD_STAMP), im.text(BUILD_STAMP), "u16[state+0xC]>>10, per interval"),
        ("build G2 deref", hex(SUB3_DEREF), im.text(SUB3_DEREF),
         "the sub-3 build dereferences ctx+0x4B0 -> +0x116 != 0 proves G2 was open"),
        ("create memset", hex(CREATE_MEMSET[2]), im.text(CREATE_MEMSET[2]),
         "zeroes ctx+0x490..0xB40 (incl. +0x4B0/+0x4B8/+0x4A0) on every 0x0064"),
    ]


def probes(raw):
    return [
        {"id": "C0a", "read": "ctx+0x4B0 (G2)", "phys": f"0x{P_CTX_4B0:08X}", "width": 4,
         "healthy": "!= 0 (0x00175A18 on earlier 5G boots)", "row": "0 => G2; !=0 => deeper gate"},
        {"id": "C0b", "read": "ctx+0x4B8 (G1)", "phys": f"0x{P_CTX_4B8:08X}", "width": 4,
         "healthy": "0x0015E570", "row": "0 => G1"},
        {"id": "C0c", "read": "band-1 publish word", "phys": f"0x{P_BAND1_PUBLISH:08X}", "width": 4,
         "healthy": "0x00175A18", "row": "0 => the band link, not this gate"},
        {"id": "C0d", "read": "per-link+0x6C4 dword (pre-start)", "phys": f"0x{P_BAND1_6C4:08X}", "width": 4,
         "healthy": "0 (fresh) / 0x00010010 after a staged start", "row": "pre != 0 => a stale staged state (G3)"},
        {"id": "C0e", "read": "per-link+0x6C6 (G3)", "phys": f"0x{P_BAND1_6C6:08X}", "width": 1,
         "healthy": "0", "row": "1 => G3 skips (state exists)"},
        {"id": "C0f", "read": "entry1+0x48 (the staging)", "phys": f"0x{P_ENTRY1_48:08X}", "width": 4,
         "healthy": "!= 0", "row": "0 post-start => no staging (or a stop cleared it)"},
        {"id": "C0g", "read": "entry1+0x116 (the build stamp)", "phys": f"0x{P_ENTRY1_116:08X}", "width": 1,
         "healthy": "!= 0 => the sub-3 build ran (=> ctx+0x4B0 was valid)",
         "row": "!=0 with +0x48==0 => G2 was open, the skip is deeper"},
        {"id": "X0a", "read": "PD19 arm byte", "phys": f"0x{P_ARM:08X}", "width": 1,
         "healthy": "0 unarmed / 0x5A armed", "row": "the control"},
        {"id": "X0b", "read": "PD19 G4 witness", "phys": f"0x{P_MK_G4:08X}", "width": 1,
         "healthy": "0", "row": "0x41 => G4 reached+failed; 0x4F => deterministic"},
        {"id": "X0c", "read": "PD19 G5 witness", "phys": f"0x{P_MK_G5:08X}", "width": 1,
         "healthy": "0", "row": "0x43 => G5 reached+failed; 0x4F => deterministic"},
        {"id": "U0", "read": "UART firmware log ids around the 0x0065", "phys": "-", "width": 0,
         "healthy": "-", "row": "0x517=G0 0x51E=G1 0xFA=G2 0x106=G4 0x10F=G5"},
    ]


def selftest():
    ok = 0
    fails = []

    def chk(name, cond):
        nonlocal ok
        if cond:
            ok += 1
        else:
            fails.append(name)

    fw, pd4, pd19 = load(FW), load(PD4), load(PD19)
    chk("fw sha", hashlib.sha256(fw).hexdigest() == FW_SHA)
    chk("pd4 sha", hashlib.sha256(pd4).hexdigest() == PD4_SHA)
    chk("pd19 sha", hashlib.sha256(pd19).hexdigest() == PD19_SHA)
    chk("fw len", len(fw) == 928920)
    chk("pd19 len", len(pd19) == 928920)
    chk("pd4 == fw in hook windows", pd4[0x650A:0x650E] == fw[0x650A:0x650E] and
        pd4[0x6530:0x6534] == fw[0x6530:0x6534])
    chk("pd4 hook1 bytes", pd4[0x650A:0x650E].hex() == "78f00dfe")
    chk("pd4 hook2 bytes", pd4[0x6530:0x6534].hex() == "78f0fafd")
    chk("pd4 cave windows zero", pd4[0xC8198:0xC81DC] == bytes(68) and pd4[0xC81E0:0xC8224] == bytes(68))
    chk("pd4 cells zero", pd4[0xC8228:0xC8234] == bytes(12))
    chk("pd19 hooks", pd19[0x650A:0x650E].hex() == HOOKS[0x4650A] and
        pd19[0x6530:0x6534].hex() == HOOKS[0x46530])
    chk("pd19 hook1 insn", Img(pd19).text(0x4650A) == "bl #0x108198")
    chk("pd19 hook2 insn", Img(pd19).text(0x46530) == "bl #0x1081e0")
    chk("pd19 cave1 len", len(pd19[0xC8198:0xC8198 + 68]) == 68)
    chk("pd19 cave1 bl alloc", Img(pd19).text(0x108198) == "bl #0xbf128")
    chk("pd19 cave1 arm load", Img(pd19).text(0x1081A0) == "ldr r0, [pc, #0x30]")
    chk("pd19 cave1 arm cmp", Img(pd19).text(0x1081A4) == "cmp r0, #0x5a")
    chk("pd19 cave1 retry args", [Img(pd19).text(a) for a in (0x1081AE, 0x1081B2, 0x1081B6, 0x1081B8)] ==
        ["movw r0, #0xce2", "movw r1, #0x104", "movs r2, #4", "movw r3, #0x118"])
    chk("pd19 cave1 back G4 ok", Img(pd19).text(0x1081D0) == "b.w #0x46518")
    chk("pd19 cave1 back G4 fail", Img(pd19).text(0x1081CC) == "b.w #0x46512")
    chk("pd19 cave2 retry args", [Img(pd19).text(a) for a in (0x1081F6, 0x1081FA, 0x1081FE, 0x108200)] ==
        ["movw r0, #0xce2", "movw r1, #0x10d", "movs r2, #0", "movs r3, #0x5c"])
    chk("pd19 cave2 back G5 ok", Img(pd19).text(0x108216) == "b.w #0x46552")
    chk("pd19 cave2 back G5 fail", Img(pd19).text(0x108212) == "b.w #0x46538")
    chk("pd19 arm cell zero", pd19[0xC8228] == 0 and pd19[0xC8229] == 0 and pd19[0xC822A] == 0)
    # only the four windows differ from PD4
    diff = [i for i in range(len(pd4)) if pd4[i] != pd19[i]]
    chk("pd19 differs only in the 4 windows",
        all(0x650A <= i < 0x650E or 0x6530 <= i < 0x6534 or
            0xC8198 <= i < 0xC81DC or 0xC81E0 <= i < 0xC8224 for i in diff))
    # the vendor decode
    im = Img(fw)
    chk("G0 bl resolve", im.text(G0_RESOLVE) == "bl #0x961ae")
    chk("G0 branch", im.text(0x463B4) == "cbnz r0, #0x463d4")
    chk("G1 load", im.text(G1_BAND) == "ldr.w sl, [r4, #0x4b8]")
    chk("G2 load", im.text(G2_PERLINK) == "ldr.w r6, [r8, #0x4b0]")
    chk("G2 branch", im.text(0x46456) == "bne #0x464f2")
    chk("G3 load", im.text(G3_STATE) == "ldrb.w r3, [r6, #0x6c6]")
    chk("G3 branch", im.text(0x464F8) == "beq #0x46460")
    chk("G4 bl", im.text(G4_ALLOC) == "bl #0xbf128")
    chk("G4 test", im.text(0x46510) == "cbnz r0, #0x46518" and im.text(0x46512) == "mov.w r1, #0x106")
    chk("G5 bl", im.text(G5_ALLOC) == "bl #0xbf128")
    chk("G5 test", im.text(0x46536) == "cbnz r0, #0x46552" and im.text(0x46538) == "movw r1, #0x10f")
    chk("alloc args G4", [im.text(a) for a in (0x46500, 0x46504, 0x46508)] ==
        ["mov.w r1, #0x104", "movw r0, #0xce2", "ldrb r5, [r4]"])
    chk("alloc args G5", [im.text(a) for a in (0x46524, 0x46528)] ==
        ["movs r3, #0x5c", "movw r1, #0x10d"])
    chk("record stores", im.text(0x46588) == "strh.w r3, [r6, #0x6c4]" and
        im.text(0x46590) == "str.w r7, [r6, #0x6c0]" and
        im.text(0x46596) == "str.w sb, [r6, #0x6b8]" and
        im.text(0x4659A) == "strb.w r3, [r6, #0x6c6]")
    chk("staging chain", im.text(0x46708) == "add.w r0, sb, #0x20" and
        im.text(0x4670C) == "bl #0xee394" and
        im.text(0x46710) == "ldr.w r5, [r6, #0x6bc]" and im.text(0x46714) == "str r0, [r5]")
    chk("stop clearer", im.text(0x8702A) == "str r6, [r3]" and
        im.text(0x87058) == "strh.w r6, [r5, #0x6c4]" and
        im.text(0x8705C) == "strb.w r6, [r5, #0x6c6]")
    chk("teardown does not clear the staging",
        not any(im.text(a) in ("str r6, [r3]", "strh.w r6, [r5, #0x6c4]")
                for a in range(TEARDOWN, TEARDOWN + 0x60, 2)))
    chk("+0x116 stamp", im.text(BUILD_STAMP) == "strb.w r3, [r2, #0x116]")
    chk("build deref of ctx+0x4B0", im.text(SUB3_DEREF) == "ldr.w r2, [r3, #0x2b8]")
    chk("create memset on ctx+0x490",
        im.text(0x44A82) == "add.w r0, r4, #0x490" and im.text(0x44AA0) == "bl #0xc1e0c")
    chk("bind", im.text(BIND) == "str.w r3, [r4, #0x4b0]")
    chk("dispatch ctx by hdr+3", im.text(0x43D76) == "bl #0xfe578" and
        im.text(0x43DF2) == "blx r3")
    chk("dispatch table 0x65 -> 0x46395", fw[0x10C24C-0x40000:0x10C254-0x40000].hex() == "65000000" + "95630400")
    chk("dispatch table 0x64 -> 0x449e5", fw[0x10C244-0x40000:0x10C24C-0x40000].hex() == "64000000" + "e5490400")
    chk("dispatch table 0x67 -> 0x45f75", fw[0x10C25C-0x40000:0x10C264-0x40000].hex() == "67000000" + "755f0400")
    # the +0x116 writer census (skip-data scan; the SMAC entry writer is unique)
    h116 = scan_strb(fw, 0x116)
    chk("+0x116 SMAC writer unique", BUILD_STAMP in h116 and
        [h for h in h116 if 0x40000 <= h < 0x122C18 and h != BUILD_STAMP] ==
        [0x5B1CE, 0x5B280, 0x5B290])
    h6c4 = scan_strb(fw, 0x6C4)
    chk("+0x6C4 writers are creator+clearer", sorted(h6c4) == sorted([0x46588, 0x87058, 0xE70B0, 0x121A80]))
    h6c6 = scan_strb(fw, 0x6C6)
    chk("+0x6C6 writers are creator+clearer", sorted(h6c6) == sorted([0x4659A, 0x8705C]))
    # host phys
    chk("phys ctx+0x4B0", fwram(P_CTX + 0x4B0) == P_CTX_4B0)
    chk("phys entry1+0x48", tcm(0x4165E0) == P_ENTRY1_48)
    chk("phys entry1+0x116", tcm(0x4166AE) == P_ENTRY1_116)
    chk("phys arm", fwram(ARM_CA) == P_ARM and fwram(MK_G4_CA) == P_MK_G4 and fwram(MK_G5_CA) == P_MK_G5)
    chk("phys per-link +0x6C4", fwram(0x175A18 + 0x6C4) == P_BAND1_6C4)
    # recipe round trip
    rec = json.load(open(RECIPE))
    chk("recipe schema", rec["schema"] == "hi5622-fw-patch-recipe/1" and rec["source"]["sha256"] == PD4_SHA)
    chk("recipe segments", len(rec["segments"]) == 4)
    chk("recipe hooks", [s["patched_hex"] for s in rec["segments"][:2]] ==
        [HOOKS[0x4650A], HOOKS[0x46530]])
    chk("recipe caves match artifact",
        bytes.fromhex(rec["segments"][2]["patched_hex"]) == pd19[0xC8198:0xC81DC] and
        bytes.fromhex(rec["segments"][3]["patched_hex"]) == pd19[0xC81E0:0xC8224])
    chk("recipe source_sha16", rec["segments"][2]["source_sha16"] == "1751ac12e70e15b4")
    print(f"selftest: {ok}/{ok + len(fails)} PASS")
    for f in fails:
        print("FAIL:", f)
    return 0 if not fails else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--probes", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.decode:
        raw = load(FW)
        print("# the 0x0065 worker: the record creator + the deeper gates (pinned firmware)")
        print(f"# FW sha256 {FW_SHA}")
        for ca, txt in decode(raw).items():
            print(f"CA {ca:#08x}  {txt}")
        return 0
    if a.tables:
        for name, ca, txt, role in tables(load(FW)):
            print(f"{name:14s} {ca:12s} {txt:34s} {role}")
        return 0
    if a.probes:
        print(json.dumps({"lane": "wifi-stage-gates", "fw_sha256": FW_SHA,
                          "artifact": {"path": PD19, "sha256": PD19_SHA},
                          "probes": probes(load(FW))}, indent=2))
        return 0
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
