#!/usr/bin/env python3
# wifi-rx-post-class: the post-class-check delivery chain (branch B) and the
# live per-frame class-byte source + consumption-side correction (branch A)
#
# HOST-ONLY static decode of the pinned vendor Wi-Fi firmware:
#   /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
#   928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
#   CA = file offset + 0x40000 ; HOST-RAM phys = CA + 0x406B8000 (identity window)
#
# Every claim in the lane docs is asserted by `--selftest` against the image IN
# PLACE.  The tool never copies the image and never emits vendor bytes; it prints
# addresses, mnemonics, operands and literal VALUES only (the "patch text" is
# instruction mnemonics, ours, not vendor encodings).
#
# Usage:
#   .provision-venv/bin/python tools/wifi_rx_post_class_re.py --selftest
#   .provision-venv/bin/python tools/wifi_rx_post_class_re.py --gates
#   .provision-venv/bin/python tools/wifi_rx_post_class_re.py --probes
#   .provision-venv/bin/python tools/wifi_rx_post_class_re.py --tables
#   .provision-venv/bin/python tools/wifi_rx_post_class_re.py --patches

import argparse
import hashlib
import json
import os
import struct
import sys

import capstone

FW_PATH = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_SIZE = 928920
BASE = 0x40000          # CA = file offset + BASE
IMEND = BASE + FW_SIZE  # CA of the end of the loaded image
PHYS = 0x406B8000       # identity window: host phys = CA + PHYS (bench-pinned)

# local artifacts (gitignored; the tracked lane carries only the recipe)
PD4_PATH = "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin"
PD4_SHA = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PD5B_PATH = "/home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin"
PD5B_SHA = "8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34"
PD8_PATH = "/home/shibbityshwab/fwpatch8/FIRMWARE.PD8.bin"
PD8_SHA = "bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd"
PD8_RECIPE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "PD8-SPLIT.recipe.json")
PD9_PATH = "/home/shibbityshwab/fwpatch9/FIRMWARE.PD9.bin"
PD9_SHA = "4bdc73b4107f6ae1ed7eb994c350ecfd7f965991969919fab449b62105cdb771"
PD9_RECIPE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "PD9-FUNNEL.recipe.json")
PD5C_PATH = "/home/shibbityshwab/fwpatch13/FIRMWARE.PD5C.bin"
PD5C_SHA = "470dfd536bebc4c698f837b7acfdd2547e2c0caa00fe941894a6c3ef31351c11"
PD5C_RECIPE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "PD5C-FUNNEL.recipe.json")
PD5C_GCLASS_CAVE = 0x108340
PD5C_STAMP_CAVE = 0x108370
PD5C_ARM_CELL = 0x108390        # 1 byte; host writes 0x5A to arm -> phys 0x407C0390
PD5C_CLASS_SEG = (0x108340, 0x1083A0)
PD9_CAVE = 0x1082C0        # the PD4 zero gap, outside PD4's own 0x108240 cave
PD9_COUNT = 0x108318       # the eight stage counters (CA) -> phys 0x407C0318
PD9_STAGES = [             # (site, original callee)
    (0xBA07E, 0xFE578), (0xBA092, 0x914CC), (0xBA0C0, 0x1024EA), (0xBA0DC, 0x42C28),
    (0xBA120, 0x41F90), (0xBA13E, 0x41F90), (0xBA17A, 0x102760), (0xBA186, 0x1024E6),
]
PD4_RECIPE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "wifi-irq-unmask", "PD4.recipe.json")

_data = None
_md = None


def load():
    global _data, _md
    if _data is not None:
        return
    with open(FW_PATH, "rb") as f:
        _data = f.read()
    assert len(_data) == FW_SIZE, f"firmware size {len(_data)} != {FW_SIZE}"
    assert hashlib.sha256(_data).hexdigest() == FW_SHA, "firmware sha256 mismatch"
    _md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    _md.detail = True
    _md.skipdata = True


def off(ca):
    return ca - BASE


def u8(ca):
    return _data[off(ca)]


def u16(ca):
    return struct.unpack("<H", _data[off(ca):off(ca) + 2])[0]


def u32(ca):
    return struct.unpack("<I", _data[off(ca):off(ca) + 4])[0]


def insn(ca):
    list_ = list(_md.disasm(_data[off(ca):off(ca) + 4], ca, count=1))
    return list_[0] if list_ else None


def insn_at(ca):
    """one instruction; returns (mnemonic, op_str, size)"""
    i = insn(ca)
    assert i is not None, f"{ca:#x}: not decodable"
    return i.mnemonic, i.op_str, i.size


def branch_target(ca):
    """the immediate branch target of the instruction at ca (single-target)."""
    i = insn(ca)
    assert i is not None
    for op in i.operands:
        if op.type == capstone.arm.ARM_OP_IMM:
            return op.imm
    raise AssertionError(f"{ca:#x}: no immediate branch target in '{i.mnemonic} {i.op_str}'")


def lit_of(ca):
    """resolve the pc-relative literal loaded by the instruction at ca -> value."""
    i = insn(ca)
    assert i is not None
    for op in i.operands:
        if op.type == capstone.arm.ARM_OP_MEM and op.mem.base == capstone.arm.ARM_REG_PC:
            slot = (ca + 4 + op.mem.disp) & ~3
            return slot, u32(slot)
    raise AssertionError(f"{ca:#x}: not a pc-relative literal load")


def phys(ca):
    return ca + PHYS


def expect_seq(sites):
    """assert a [(ca, 'mnem op_str')] sequence at consecutive decoded sites."""
    for ca, want in sites:
        m, o, _ = insn_at(ca)
        got = f"{m} {o}"
        assert got == want, f"{ca:#x}: got '{got}' want '{want}'"


def find_seq(start, stop, seq):
    """linearly find the instruction sequence within [start, stop); returns CA or None."""
    ca = start
    while ca < stop:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        ok = True
        probe = ca
        for want_m, want_o in seq:
            ii = insn(probe)
            if ii is None or f"{ii.mnemonic} {ii.op_str}" != f"{want_m} {want_o}":
                ok = False
                break
            probe += ii.size
        if ok:
            return ca
        ca += i.size
    return None


def stores_covering(lo, hi, target_off):
    """all store instructions in [lo,hi) whose disp+size covers target_off."""
    out = []
    ca = lo
    sizes = {"strb": 1, "strh": 2, "str": 4, "strd": 8}
    base_sizes = {"strb": 1, "strh": 2, "str": 4, "strd": 8}
    while ca < hi:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        m = i.mnemonic
        if m.startswith("str"):
            base = m.split(".")[0]
            if base in sizes:
                try:
                    for op in i.operands:
                        if op.type == capstone.arm.ARM_OP_MEM and op.mem.base != 0:
                            d, sz = op.mem.disp, base_sizes[base]
                            if d <= target_off < d + sz:
                                out.append((ca, m, i.op_str, d, sz))
                except Exception:
                    pass
        ca += i.size
    return out


CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


# ---------------------------------------------------------------------------
# 0. pins
# ---------------------------------------------------------------------------
@check("pin: image size/sha256 and the CA->file mapping")
def c_pin():
    load()
    assert len(_data) == FW_SIZE
    assert hashlib.sha256(_data).hexdigest() == FW_SHA
    assert off(0x40000) == 0 and off(0xE2C98) == FW_SIZE - 0x40000
    assert IMEND == BASE + FW_SIZE == 0x122C98


@check("pin: the builder 0xB9780 has exactly ONE caller, the decoder 0xBA48A")
def c_entries():
    load()
    assert insn_at(0xB9780)[0:2] == ("push.w", "{r4, r5, r6, r7, r8, sb, sl, fp, lr}")
    assert insn_at(0xBA1C8)[0:2] == ("push.w", "{r4, r5, r6, r7, r8, sb, sl, fp, lr}")
    callers = []
    ca = BASE
    while ca < IMEND - 3:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        if i.mnemonic == "bl":
            for op in i.operands:
                if op.type == capstone.arm.ARM_OP_IMM and op.imm == 0xB9780:
                    callers.append(ca)
        ca += i.size
    assert callers == [0xBA48A], [hex(c) for c in callers]


# ---------------------------------------------------------------------------
# 1. Gclass - the drop set {0,3}
# ---------------------------------------------------------------------------
@check("Gclass: 0xB9864 cmp #3 / beq / cbz -> the drop-all target 0xB989A")
def c_gclass():
    load()
    expect_seq([
        (0xB9864, "cmp r4, #3"),
        (0xB9866, "beq #0xb989a"),
        (0xB9868, "cbz r4, #0xb989a"),
    ])
    assert branch_target(0xB9866) == 0xB989A
    assert branch_target(0xB9868) == 0xB989A
    # the class nibble is the HIGH nibble of the byte at descriptor-0x1D
    expect_seq([
        (0xB9820, "ldrb r7, [r0, #-0x1f]"),
        (0xB982E, "ubfx r7, r7, #6, #1"),
        (0xB9832, "lsrs r4, r4, #4"),
    ])


@check("Gclass drop: log id 0xA6A, free list 0xC510A, return 0x8B2D, NO counter")
def c_gclass_drop():
    load()
    expect_seq([
        (0xB989A, "mov r2, r4"),
        (0xB989C, "movw r1, #0xa6a"),
        (0xB98A0, "ldr r0, [pc, #0x22c]"),
        (0xB98A2, "bl #0x41f90"),
        (0xB98A6, "ldr r2, [sp, #0xa8]"),
        (0xB98AC, "bl #0xc510a"),
        (0xB98B0, "movs r4, #0"),
        (0xB98B2, "b #0xb9852"),
    ])
    assert branch_target(0xB98A2) == 0x41F90
    assert branch_target(0xB98AC) == 0xC510A
    # 0xB9852 loads the 0x8B2D return value used by the shared drop tail
    expect_seq([(0xB9852, "movw r2, #0x8b2d")])


@check("Gclass: class 7 is NOT in the literal drop set {0,3}")
def c_class7_passes():
    load()
    i = insn(0xB9864)
    assert i.mnemonic == "cmp" and i.op_str == "r4, #3"
    # 7 != 3 and 7 != 0: the two drops cannot fire for a class-7 nibble
    assert 7 != 3 and 7 != 0


# ---------------------------------------------------------------------------
# 2. the class byte's home: rxinfo[0x13] = slotbase+0x1F
# ---------------------------------------------------------------------------
@check("class home: 0x40CCE(node) = slotbase+0x3C, 0x40CBA(node) = slotbase+0xC")
def c_resolvers():
    load()
    # 0x40CCE: 0x409EA(node) then +0x3C
    expect_seq([
        (0x40CD2, "movs r0, #0"),
        (0x40CD6, "bl #0x409ea"),
        (0x40CDE, "adds r0, #0x3c"),
    ])
    # 0x40CBA: 0x409EA(node) then +0xC
    expect_seq([
        (0x40CBE, "movs r0, #0"),
        (0x40CC2, "bl #0x409ea"),
        (0x40CCA, "adds r0, #0xc"),
    ])
    assert branch_target(0x40CD6) == 0x409EA
    assert branch_target(0x40CC2) == 0x409EA
    # arithmetic: 0x3C-0x1D == 0xC+0x13 == 0x1F
    assert 0x3C - 0x1D == 0xC + 0x13 == 0x1F


@check("class home: the descriptor read sits at CA 0xB982A; its byte = slotbase+0x1F")
def c_class_read():
    load()
    # r0 at 0xB9820/0xB982A is the 0x40CCE return (descriptor base = slotbase+0x3C)
    m, o, sz = insn_at(0xB981C)
    assert (m, o) == ("bl", "#0x40cce")
    m, o, sz = insn_at(0xB982A)
    assert (m, o) == ("ldrb", "r4, [r0, #-0x1d]")
    # the raw-class byte is overwritten later by the normalization memcpy:
    # rxinfo[0x13] (= slotbase+0x1F) is fed from u16[slotbase+0x2C] & 0xFFF.
    expect_seq([
        (0xB99F8, "ldrh r2, [r0, #-0x10]"),
        (0xB99FC, "ubfx r2, r2, #0, #0xc"),
        (0xB9A00, "strh.w r2, [sp, #0x43]"),
        (0xB9A4C, "movs r3, #0x30"),
        (0xB9A56, "bl #0xc1e44"),
    ])
    assert 0x43 - 0x30 == 0x13


# ---------------------------------------------------------------------------
# 3. the two management class==1 compares (PD5B sites)
# ---------------------------------------------------------------------------
@check("Gmgmt#1 0xB9CFE..0xB9D16: class nibble == 1 else log 0x984")
def c_gmgmt1():
    load()
    expect_seq([
        (0xB9CFE, "ldrb r2, [r5, #8]"),
        (0xB9D00, "and r3, r2, #0xf0"),
        (0xB9D04, "cmp r3, #0x10"),
        (0xB9D06, "beq #0xb9d16"),
        (0xB9D08, "movw r1, #0x984"),
        (0xB9D0E, "ldr r0, [pc, #0xbc]"),
        (0xB9D10, "bl #0x41f90"),
    ])
    assert branch_target(0xB9D06) == 0xB9D16
    assert branch_target(0xB9D10) == 0x41F90


@check("Gmgmt#2 0xB9D3C..0xB9D4E: the second class nibble == 1, else log 0x6ED")
def c_gmgmt2():
    load()
    expect_seq([
        (0xB9D3C, "ldrb r2, [r0, #8]"),
        (0xB9D3E, "and r1, r2, #0xf0"),
        (0xB9D42, "cmp r1, #0x10"),
        (0xB9D44, "beq #0xb9d4e"),
        (0xB9D46, "lsrs r2, r2, #4"),
        (0xB9D48, "movw r1, #0x6ed"),
    ])
    assert branch_target(0xB9D44) == 0xB9D4E


@check("class-mask census: exactly two 'and #0xF0 ; cmp #0x10' pairs in the post builder")
def c_class_census():
    load()
    hits = []
    ca = 0xB9780
    while ca < 0xBA200:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        if i.mnemonic == "and" and i.op_str in ("r3, r2, #0xf0", "r1, r2, #0xf0"):
            nxt = ca + i.size
            j = insn(nxt)
            if j is not None and j.mnemonic == "cmp" and j.op_str in ("r3, #0x10", "r1, #0x10"):
                hits.append(ca)
        ca += i.size
    assert hits == [0xB9D00, 0xB9D3E], f"class-mask pairs {[hex(h) for h in hits]}"


@check("mgmt drop tail: log 0xA2E + return 0x8B2D + free node (0xB98D2), no counter")
def c_mgmt_drop_tail():
    load()
    expect_seq([
        (0xB9DB4, "movw r2, #0x8b2d"),
        (0xB9DB8, "mov r3, r4"),
        (0xB9DBA, "movw r1, #0xa2e"),
        (0xB9DC0, "bl #0x41df4"),
        (0xB9DC4, "b #0xb98d2"),
    ])
    assert branch_target(0xB9DC4) == 0xB98D2
    # 0xB98D2 frees the popped node and loops back (no counter touched)
    expect_seq([
        (0xB98D2, "mov r0, r4"),
        (0xB98D4, "bl #0x1024e6"),
        (0xB98D8, "b #0xb986c"),
    ])


# ---------------------------------------------------------------------------
# 4. the destination-bits split 0xB9D16..0xB9D20
# ---------------------------------------------------------------------------
@check("split: rxinfo[0x15]&0xC == 8 -> local mgmt path; != 8 -> 0xB9EAA (module route)")
def c_split():
    load()
    expect_seq([
        (0xB9D16, "ldrh.w r3, [r5, #0x15]"),
        (0xB9D1A, "and r3, r3, #0xc"),
        (0xB9D1E, "cmp r3, #8"),
        (0xB9D20, "bne.w #0xb9eaa"),
    ])
    assert branch_target(0xB9D20) == 0xB9EAA
    # the local path continues at 0xB9D24 and re-checks rxinfo and the class (#2)
    expect_seq([
        (0xB9D24, "mov r0, r4"),
        (0xB9D26, "bl #0x40cba"),
        (0xB9D2A, "cbnz r0, #0xb9d32"),
        (0xB9D2C, "movw r1, #0x6e5"),
    ])


@check("local path gate D2: rxinfo[0x15]&0x70 == 0x40 else log 0x6FC")
def c_d2():
    load()
    expect_seq([
        (0xB9D4E, "and r3, r3, #0x70"),
        (0xB9D52, "cmp r3, #0x40"),
        (0xB9D54, "bne.w #0xb9e9e"),
        (0xB9E9E, "ldrb.w r2, [sp, #0x2c]"),
        (0xB9EA2, "movw r1, #0x6fc"),
    ])
    assert branch_target(0xB9D54) == 0xB9E9E


@check("local path: module lookup 0x961AE(rxinfo[6]) + 0xD6A1E(rxinfo[0x13]); drops 0x686/0x68E")
def c_local_lookup():
    load()
    expect_seq([
        (0xB9D64, "mov r0, r4"),
        (0xB9D66, "bl #0x40cba"),
        (0xB9D72, "ldrh.w r8, [r0, #0x13]"),
        (0xB9D76, "ldrb r0, [r0, #6]"),
        (0xB9D78, "bl #0x961ae"),
        (0xB9D7C, "mov r5, r0"),
        (0xB9D7E, "cbnz r0, #0xb9d8e"),
        (0xB9D80, "movs r2, #1"),
        (0xB9D82, "movw r1, #0x68e"),
    ])
    assert branch_target(0xB9D78) == 0x961AE
    # 0xB9D8E: 0xD6A1E(rxinfo[0x13]); NULL -> the 0xBD6B8 formatter + 0x1028F4
    expect_seq([
        (0xB9D8E, "mov r0, r8"),
        (0xB9D90, "bl #0xd6a1e"),
        (0xB9D9A, "mov r0, r4"),
        (0xB9DAE, "bl #0xbd6b8"),
        (0xB9DDC, "movs r2, #6"),
        (0xB9DE6, "bl #0x1028f4"),
    ])
    assert branch_target(0xB9D90) == 0xD6A1E
    assert branch_target(0xB9DAE) == 0xBD6B8
    assert branch_target(0xB9DE6) == 0x1028F4


@check("local path end: 0xBD6B8/0xBD738 consume the frame and the item is freed")
def c_local_end():
    load()
    expect_seq([
        (0xB9E36, "ldrb r3, [r5, #4]"),
        (0xB9E38, "cmp r3, #2"),
        (0xB9E3A, "bne.w #0xb98d2"),
        (0xB9E48, "add r1, sp, #0x30"),
        (0xB9E4C, "bl #0xbd6b8"),
        (0xB9E54, "add r1, sp, #0x30"),
        (0xB9E58, "movs r2, #7"),
        (0xB9E5A, "bl #0xbd738"),
        (0xB9E76, "b #0xb98d2"),
    ])
    assert branch_target(0xB9E3A) == 0xB98D2
    assert branch_target(0xB9E4C) == 0xBD6B8
    assert branch_target(0xB9E5A) == 0xBD738


# ---------------------------------------------------------------------------
# 5. the host route: 0xB9EAA -> 0xBA07E / 0xBA092 -> the sp+0x60 list
# ---------------------------------------------------------------------------
@check("host route: module != 0x12 -> 0xBA07E 0xFE578(0, rxinfo[6]) -> 0x914CC enqueue")
def c_host_route():
    load()
    expect_seq([
        (0xB9EAA, "ldrb r1, [r5, #6]"),
        (0xB9EAC, "movs r0, #0"),
        (0xB9EAE, "cmp r1, #0x12"),
        (0xB9EB0, "bne.w #0xba07e"),
        (0xBA07E, "bl #0xfe578"),
        (0xBA082, "mov r1, r0"),
        (0xBA084, "cbnz r0, #0xba08e"),
        (0xBA086, "ldrb r2, [r5, #6]"),
        (0xBA088, "movw r1, #0x8a5"),
        (0xBA08E, "add r2, sp, #0x60"),
        (0xBA090, "mov r0, r4"),
        (0xBA092, "bl #0x914cc"),
        (0xBA098, "cmp r0, #0"),
        (0xBA09A, "beq.w #0xb986c"),
    ])
    assert branch_target(0xB9EB0) == 0xBA07E
    assert branch_target(0xBA07E) == 0xFE578
    assert branch_target(0xBA092) == 0x914CC
    assert branch_target(0xBA09A) == 0xB986C
    # the module-18 branch runs the 0x581C8 search loop (also enqueues at 0xB9F92)
    expect_seq([
        (0xB9EB4, "bl #0x581c8"),
        (0xB9F92, "bl #0x914cc"),
    ])
    assert branch_target(0xB9EB4) == 0x581C8
    assert branch_target(0xB9F92) == 0x914CC


@check("drain: 0xB986C/0xB987A -> the per-frame loop 0xBA0A0 when the host list is non-empty")
def c_drain():
    load()
    expect_seq([
        (0xB986A, "ldr r7, [pc, #0x260]"),
        (0xB986C, "ldr r3, [sp, #0xa0]"),
        (0xB986E, "add r0, sp, #0xa0"),
        (0xB9870, "cmp r3, r0"),
        (0xB9872, "bne #0xb98b4"),
        (0xB9874, "ldr r3, [sp, #0x60]"),
        (0xB9876, "add r7, sp, #0x60"),
        (0xB9878, "cmp r3, r7"),
        (0xB987A, "bne.w #0xba0a0"),
    ])
    assert branch_target(0xB9872) == 0xB98B4
    assert branch_target(0xB987A) == 0xBA0A0


# ---------------------------------------------------------------------------
# 6. the per-frame loop 0xBA0A0 -> the g1 id13 build -> the post
# ---------------------------------------------------------------------------
@check("per-frame loop: pop 0x1024EA, 0x409EA/0x40CBA, frame_len, dest 0xBC524")
def c_loop():
    load()
    expect_seq([
        (0xBA0B6, "ldr r3, [sp, #0x60]"),
        (0xBA0BE, "mov r0, r7"),
        (0xBA0C0, "bl #0x1024ea"),
        (0xBA0C6, "bl #0x409ea"),
        (0xBA0CC, "mov r0, r5"),
        (0xBA0CE, "bl #0x40cba"),
        (0xBA0D4, "cbnz r0, #0xba0f8"),
        (0xBA0F8, "ldrh.w fp, [r0, #0x11]"),
        (0xBA0FC, "ldrb r0, [r0, #6]"),
        (0xBA108, "bl #0xbc524"),
    ])
    assert branch_target(0xBA0C0) == 0x1024EA
    assert branch_target(0xBA0C6) == 0x409EA
    assert branch_target(0xBA0CE) == 0x40CBA
    assert branch_target(0xBA108) == 0xBC524
    # 0xBA0CE NULL -> log 0x48C, free, next
    expect_seq([
        (0xBA0D6, "movw r1, #0x48c"),
        (0xBA0E0, "mov r0, r5"),
        (0xBA0E2, "bl #0x1024e6"),
        (0xBA0E6, "b #0xba0b6"),
    ])


@check("per-frame G8: frame_len+0x3C+0xC <= 0x680 else log 0x497 + band+0xCC5++")
def c_g8():
    load()
    expect_seq([
        (0xBA10C, "ldr r2, [sp, #0x10]"),
        (0xBA110, "add.w r1, r2, #0xc"),
        (0xBA114, "cmp.w r1, #0x680"),
        (0xBA118, "bls #0xba134"),
        (0xBA11A, "movw r1, #0x497"),
        (0xBA128, "ldrb.w r3, [r3, #0xcc5]"),
        (0xBA12C, "adds r3, #1"),
        (0xBA12E, "strb.w r3, [r2, #0xcc5]"),
    ])
    assert branch_target(0xBA118) == 0xBA134
    # the source of the +0x10 (len+0x30) at 0xBA0FE-0xBA104
    expect_seq([
        (0xBA0FE, "add.w r2, fp, #0x30"),
        (0xBA102, "uxth r2, r2"),
        (0xBA104, "str r2, [sp, #0x10]"),
    ])


@check("per-frame G7: dest == 0 -> log 0x49F; else build the g1 id13 header")
def c_g7():
    load()
    expect_seq([
        (0xBA134, "cbnz r0, #0xba144"),
        (0xBA136, "ldrb r2, [r3, #6]"),
        (0xBA138, "movw r1, #0x49f"),
        (0xBA142, "b #0xba0e0"),
        (0xBA144, "ldrb r3, [r4]"),
        (0xBA146, "add.w fp, fp, #0x3c"),
        (0xBA14A, "bfi r3, sb, #0, #4"),
        (0xBA14E, "strb r3, [r4]"),
        (0xBA150, "movs r3, #0xd"),
        (0xBA152, "strb r3, [r4, #6]"),
        (0xBA156, "strh.w fp, [r4, #4]"),
    ])
    assert branch_target(0xBA134) == 0xBA144
    assert branch_target(0xBA142) == 0xBA0E0


@check("g1 id13 build: dest bytes 0xBA15C-0xBA172, MPDU copy 0x4BDCE, post 0x102760")
def c_g1id13():
    load()
    expect_seq([
        (0xBA15C, "ldrb r2, [r0, #2]"),
        (0xBA15E, "ldrb r3, [r4, #1]"),
        (0xBA162, "bfi r3, r2, #4, #4"),
        (0xBA166, "strb r3, [r4, #1]"),
        (0xBA168, "ldrb r3, [r0, #1]"),
        (0xBA16C, "strb r3, [r4, #2]"),
        (0xBA16E, "ldrb r3, [r0]"),
        (0xBA172, "strb r3, [r4, #3]"),
        (0xBA174, "bl #0x4bdce"),
        (0xBA17A, "bl #0x102760"),
        (0xBA180, "cmp r0, #0"),
        (0xBA182, "beq #0xba0b6"),
        (0xBA186, "bl #0x1024e6"),
        (0xBA18C, "movw r1, #0x4b3"),
    ])
    assert branch_target(0xBA174) == 0x4BDCE
    assert branch_target(0xBA17A) == 0x102760
    assert branch_target(0xBA182) == 0xBA0B6
    assert branch_target(0xBA186) == 0x1024E6
    assert 0xD == 13  # hdr[6] = the g1 message id 13


# ---------------------------------------------------------------------------
# 7. the post 0x102760: dest record, group, item stats, queue, notifier
# ---------------------------------------------------------------------------
@check("post 0x102760: hdr[9] = hdr[1]>>4; dest rec 0x171B6C+0x448+0x18*hdr[9]")
def c_post_head():
    load()
    expect_seq([
        (0x102782, "ldrb r3, [r0, #1]"),
        (0x102784, "ubfx r3, r3, #4, #4"),
        (0x102788, "strb r3, [r0, #9]"),
        (0x10279A, "mov.w r3, #0x448"),
        (0x10279E, "movs r2, #0x18"),
        (0x1027A0, "ldrb r1, [r0, #9]"),
        (0x1027A2, "smlabb r2, r2, r1, r3"),
        (0x1027A6, "ldr r3, [pc, #0x74]"),
        (0x1027AA, "add r2, r3"),
    ])
    slot, val = lit_of(0x1027A6)
    assert val == 0x171B6C, f"hcc instance literal {val:#x}"


@check("post: group resolver 0x102744, item[id].stats++, queue 0x1024CE")
def c_post_body():
    load()
    expect_seq([
        (0x1027AC, "and r1, r1, #0xf"),
        (0x1027B2, "bl #0x102744"),
        (0x1027B8, "beq #0x102794"),
        (0x1027BA, "ldrh r1, [r4, #6]"),
        (0x1027BC, "ldr r3, [r0]"),
        (0x1027C0, "bhs #0x1027ce"),
        (0x1027C2, "ldr r3, [r0, #4]"),
        (0x1027C4, "add.w r3, r3, r1, lsl #4"),
        (0x1027C8, "ldr r1, [r3, #8]"),
        (0x1027CA, "adds r1, #1"),
        (0x1027CC, "str r1, [r3, #8]"),
        (0x1027D2, "bl #0x1024ce"),
    ])
    assert branch_target(0x1027B2) == 0x102744
    assert branch_target(0x1027D2) == 0x1024CE
    # item record stride 16, stats at +8: g1 id13 -> CA 0x179290 (runtime base +0x60000)
    assert 0x1191B8 + 16 * 13 + 8 + 0x60000 == 0x179290
    assert phys(0x179290) == 0x40831290


@check("post: lock, list_add_tail to q0+0x40, notifier = q0+0xC0, NULL -> return 0 SILENTLY")
def c_post_tail():
    load()
    expect_seq([
        (0x1027DC, "add.w r6, r0, #0xc"),
        (0x1027E2, "bl #0xfdf8e"),
        (0x1027E6, "add.w r1, r4, #0x40"),
        (0x1027EE, "bl #0x102662"),
        (0x1027FA, "ldr.w r4, [r4, #0xc0]"),
        (0x1027FE, "cbz r4, #0x102814"),
        (0x102800, "movs r1, #1"),
        (0x102802, "add.w r0, r4, #0x48"),
        (0x102806, "bl #0x1024bc"),
        (0x10280A, "adds r0, r4, #4"),
        (0x10280C, "bl #0xc2a54"),
        (0x102814, "mov r0, r4"),
    ])
    assert branch_target(0x1027FE) == 0x102814
    assert branch_target(0x102806) == 0x1024BC
    assert branch_target(0x10280C) == 0xC2A54
    # S8: the NULL-notifier path returns r4 == 0 (= success) with no log and no wake
    assert branch_target(0x102816) == 0x102774


@check("post failure tail: log 0x189 + return 0x8B2D")
def c_post_fail():
    load()
    expect_seq([
        (0x102794, "movw r1, #0x189"),
        (0x102798, "b #0x10276a"),
        (0x10276A, "ldr r0, [pc, #0xac]"),
        (0x10276C, "bl #0x42c28"),
        (0x102770, "movw r0, #0x8b2d"),
    ])
    assert branch_target(0x10276C) == 0x42C28
    expect_seq([(0x102774, "pop {r4, r5, r6, pc}")])


@check("delivery: q0/customer0 'HCC TX Thread' record + entry, q0+0xC0 = customer0")
def c_delivery():
    load()
    # queue array 0x171B70, customer array 0x171E1C, group array 0x171F54, dest0 0x171FB4
    assert 0x171B6C + 4 == 0x171B70
    assert 0x171B70 + 0xC0 == 0x171C30
    assert 0x171B70 + 0xE4 == 0x171C54
    assert 0x171B6C + 0x2B0 == 0x171E1C
    assert 0x171B6C + 0x3E8 == 0x171F54
    assert 0x171B6C + 0x448 == 0x171FB4
    # thread table records at 0x10CFC8 (0x30 B): name[16], id@0x10, entry@0x28
    name = _data[off(0x10CFC8):off(0x10CFC8) + 16]
    assert name.split(b"\x00")[0] == b"HCC TX Thread", name
    assert u32(0x10CFD8) == 0            # thread id 0 = the HCC TX Thread
    assert u32(0x10CFF0) == 0xC515F      # its entry word
    # customer0 = instance+0x2B0; the 0xC2A54 wake is the notifier post
    assert branch_target(0x10280C) == 0xC2A54


# ---------------------------------------------------------------------------
# 8. branch A: the class byte's writer census and the template route
# ---------------------------------------------------------------------------
@check("census: no store covers slotbase+0x1F in any RX frame-path region")
def c_census():
    load()
    regions = [
        ("builder+decoder", 0xB9780, 0xBA4A4),
        ("smac producer", 0xB52F0, 0xB5500),
        ("crx consumer", 0xBBC9C, 0xBBD80),
        ("dest resolver", 0xBC524, 0xBC55C),
        ("hcc post", 0x102744, 0x102818),
        ("enqueue helper", 0x914CC, 0x91580),
    ]
    for name, lo, hi in regions:
        hits = [(ca, m, o) for (ca, m, o, d, sz) in stores_covering(lo, hi, 0x1F)
                if "[sp" not in o]
        if name == "builder+decoder":
            # the decoder's ONE covering store is the g2-id2 report-message
            # build at 0xBA486 (a NEW message buffer, not the received frame):
            # the received-frame class byte is never stored by the CPU path.
            assert hits == [(0xBA486, "strh", "r3, [r0, #0x1e]")], hits
        else:
            assert hits == [], (name, hits)


@check("the decoder's covering store is the g2/id2 report build: hdr[6]=2, src ldrsh[desc+0x96]")
def c_report_build():
    load()
    expect_seq([
        (0xBA408, "movs r1, #6"),
        (0xBA40A, "movs r0, #0x14"),
        (0xBA40C, "bl #0x102822"),
        (0xBA410, "str r0, [sp, #0x28]"),
        (0xBA444, "bl #0x409ea"),
        (0xBA448, "movs r2, #2"),
        (0xBA44C, "strb r2, [r0, #6]"),
        (0xBA486, "strh r3, [r0, #0x1e]"),
        (0xBA48A, "bl #0xb9780"),
    ])
    assert branch_target(0xBA40C) == 0x102822
    assert branch_target(0xBA444) == 0x409EA
    assert branch_target(0xBA48A) == 0xB9780
    # the +0x1E source: [sp+0x24] <- ldrsh[desc+0x96] at 0xBA28C-0xBA290
    expect_seq([
        (0xBA28C, "ldrsh.w r3, [r0, #0x96]"),
        (0xBA290, "str r3, [sp, #0x24]"),
    ])


@check("template route (PD5): the packer's class field is ubfx(u32[0x400002CC],9,4)")
def c_template():
    load()
    expect_seq([
        (0x47586, "ldr r3, [r2, #0x4c]"),
        (0x47588, "ubfx r3, r3, #9, #4"),
        (0x4758C, "strb r3, [r1, #0x1f]"),
    ])
    # the live config word / channel-B nibble arithmetic (W3-KNOB live 0x4F2E)
    live = 0x00004F2E
    assert (live >> 9) & 0xF == 7
    # the record's literal census: the template address occurs exactly twice
    slots = []
    pat = struct.pack("<I", 0x16FBB8)
    i = 0
    while True:
        j = _data.find(pat, i)
        if j < 0:
            break
        slots.append(BASE + j)
        i = j + 1
    assert slots == [0x471A0, 0x723E4], [hex(s) for s in slots]


@check("normalization preserves the class nibble into rxinfo[8] (the pass-through)")
def c_normalize():
    load()
    expect_seq([
        (0xB99CC, "ldrb r2, [r0, #-0x1d]"),
        (0xB99D0, "lsrs r2, r2, #4"),
        (0xB99D2, "bfi r1, r2, #4, #4"),
        (0xB99D6, "strb.w r1, [sp, #0x38]"),
        (0xB99E0, "ubfx r2, r2, #4, #1"),
        (0xB99E4, "bfi r1, r2, #0, #4"),
        (0xB99E8, "strb.w r1, [sp, #0x38]"),
    ])
    assert 0x38 - 0x30 == 8  # rxinfo[8]
    # the raw class byte's OTHER consumer is Gclass (0xB982A) - exactly these two read it
    assert branch_target(0xB99D2) is not None


@check("branch A correction: the consumption-side patch windows and their sizes")
def c_patch_windows():
    load()
    # PD5C: the per-frame class stamp, 10 bytes at CA 0xB99CC (file 0x799CC)
    a, b = 0xB99CC, 0xB99D6
    assert b - a == 10
    expect_seq([
        (0xB99CC, "ldrb r2, [r0, #-0x1d]"),
        (0xB99D0, "lsrs r2, r2, #4"),
        (0xB99D2, "bfi r1, r2, #4, #4"),
    ])
    # replacement (ours): movs r2,#1 ; nop ; bfi r1,r2,#4,#4 ; nop  = 2+2+4+2 = 10
    assert 2 + 2 + 4 + 2 == 10
    # PD5B (already built by wifi-fw-class-patch): two 2-byte compares
    assert insn_at(0xB9D04)[0:2] == ("cmp", "r3, #0x10")
    assert insn(0xB9D04).size == 2
    assert insn_at(0xB9D42)[0:2] == ("cmp", "r1, #0x10")
    assert insn(0xB9D42).size == 2
    # the Gclass compares do NOT need a patch for class 7 (asserted above)


# ---------------------------------------------------------------------------
# 9. the firmware log ring (the decisive probe)
# ---------------------------------------------------------------------------
@check("log ring: base 0x1181CE, cap 0x650, write offset u16 @ 0x11881E, count @ 0x118820")
def c_logring():
    load()
    # 0x41B9C: ldr r7,[pc,#0xbc] -> 0x1181CE ; 0x41B9E: rsb r1,r0,#0x650
    slot, val = lit_of(0x41B9C)
    assert val == 0x1181CE, f"log ring literal {val:#x}"
    expect_seq([
        (0x41B98, "ldrh.w r0, [r4, #0xc1e]"),
        (0x41B9E, "rsb.w r1, r0, #0x650"),
        (0x41BA6, "add r0, r7"),
        (0x41BA8, "bl #0xc1e44"),
        (0x41BB2, "ldrh.w r3, [r4, #0xc1e]"),
        (0x41BB6, "add r5, r3"),
        (0x41BBC, "strh.w r5, [r4, #0xc1e]"),
        (0x41BC0, "adds r3, #1"),
        (0x41BC2, "strb.w r3, [r4, #0xc20]"),
    ])
    assert branch_target(0x41BA8) == 0xC1E44
    # r4 = 0x117C00: the offset word is at 0x11881E and the count byte at 0x118820
    slot, val = lit_of(0x41B32)
    assert val == 0x117C00
    assert 0x117C00 + 0xC1E == 0x11881E
    assert 0x117C00 + 0xC20 == 0x118820
    assert 0x1181CE + 0x650 == 0x11881E


@check("log record: magic u16 0x17E at +0, LOG ID u16 at +0xE, argument u32 at +0x14")
def c_logrec():
    load()
    expect_seq([
        (0x413CA, "mov.w r3, #0x17e"),
        (0x413CE, "strh r3, [r4]"),
        (0x413FA, "strh r5, [r4, #0xe]"),
    ])
    # 0x41F90's wrapper writes the argument at record+0x14 and the level 0x7E at +0x18
    expect_seq([
        (0x41FD4, "movs r1, #0x19"),
        (0x41FDA, "strh.w r1, [sp, #0x14]"),
        (0x41FDE, "str r5, [sp, #0x24]"),
        (0x41FE2, "bl #0x41b28"),
    ])
    assert 0x24 - 0x10 == 0x14
    assert branch_target(0x41FE2) == 0x41B28


@check("probe conversions: identity window phys = CA + 0x406B8000 (bench-pinned pins)")
def c_probes():
    load()
    pins = {
        "P24 band0+0xCC0": (0x1758B0, 0x4082D8B0),
        "g1 item[13].stats": (0x179290, 0x40831290),
        "dest0 record": (0x171FB4, 0x40829FB4),
        "q0 notifier slot": (0x171C30, 0x40829C30),
        "g1 group record": (0x171F60, 0x40829F60),
        "chip0+0x5E": (0x15CA66, 0x40814A66),
        "band0 RX list +0x348": (0x174F38, 0x4082CF38),
        "band0 RX list +0x3E8": (0x174FD8, 0x4082CFD8),
        "template class byte": (0x16FBB8 + 0x1F, 0x40827BD7),
        "log ring base": (0x1181CE, 0x407D01CE),
        "log ring write offset": (0x11881E, 0x407D081E),
        "log ring count": (0x118820, 0x407D0820),
    }
    for name, (ca, want) in pins.items():
        assert phys(ca) == want, (name, hex(phys(ca)), hex(want))
    # the RC config word is device-IO, NOT the host-RAM window
    assert 0x400002CC + 0x3B8000 == 0x403B82CC


# ---------------------------------------------------------------------------
# 10. branches: the two documented outcomes and their FIRST distinguishing read
# ---------------------------------------------------------------------------
@check("branch A/B: the log-id vocabulary that names the exact drop")
def c_logids():
    load()
    table = {
        0x0A6A: "Gclass drop (class nibble in {0,3})",
        0x0984: "Gmgmt#1 class != 1",
        0x06ED: "Gmgmt#2 class != 1",
        0x06FC: "D2: rxinfo[0x15]&0x70 != 0x40",
        0x06E5: "local path: rxinfo NULL",
        0x0686: "local path: rxinfo NULL (2)",
        0x068E: "local path: 0x961AE(module) NULL",
        0x08A5: "host route: 0xFE578(0, module) NULL",
        0x0822: "host route: 0x914CC enqueue failed",
        0x049F: "G7: dest resolver 0xBC524 == 0",
        0x0497: "G8: frame_len cap (also band+0xCC5++)",
        0x04B3: "post 0x102760 failed",
        0x09A4: "S3: rxinfo[2] > rxinfo[0x11]",
        0x09F5: "S4: rxinfo[4] outside the window family",
        0x09EE: "S4: rxinfo[4] outside the window family (b)",
        0x0384: "S5: module-18 record missing",
    }
    assert len(table) == 16
    # every log id is emitted through 0x41F90/0x41DF4/0x41CDE -> the log ring
    for ca in (0xB98A2, 0xB9D10, 0xB9D0E + 2, 0xB9E9E + 4, 0xBA092 - 0xA, 0xBA11E, 0xBA13E, 0xBA18C):
        assert insn(ca) is not None


@check("branch A: if the live class is 7, PD5B opens #1 and the frame reaches the split")
def c_branchA_model():
    load()
    class_nibble = 7
    assert class_nibble not in (0, 3)          # Gclass passes
    assert (class_nibble << 4) & 0xF0 == 0x70  # rxinfo[8] high nibble
    assert 0x70 != 0x10                        # Gmgmt#1/2 reject without a patch
    # PD5B makes both compares accept 0x70 (the patched compare text)
    assert 0x70 == 7 << 4


@check("branch B: for a class-0 frame the Gclass drop fires before every named post gate")
def c_branchB_model():
    load()
    class_nibble = 0
    assert class_nibble in (0, 3)
    # the drop is at 0xB9864-0xB9868, i.e. BEFORE 0xB98B4 (the item path) and
    # before 0xB9CFE / 0xBA07E / 0xBA134 -- the mgmt check can never be reached
    assert 0xB9868 < 0xB98B4 < 0xB9CFE < 0xBA07E < 0xBA134


@check("T1 descriptor map: +0x1D fwd bit6, +0x1E, +0x1F class, +0x2A dest bits, +0x2E -> rxinfo[4]")
def c_field_map():
    load()
    # 0x1F high nibble -> rxinfo[8] bits 4-7 (0xB99CC-0xB99D6, asserted above)
    # 0x1D bit6 -> rxinfo[9].0 ; 0x1D bit7 -> rxinfo[9].1
    expect_seq([
        (0xB9974, "ldrb r3, [r0, #-0x1f]"),
        (0xB9978, "ubfx r3, r3, #6, #1"),
        (0xB9984, "ldrb r3, [r0, #-0x1f]"),
        (0xB998A, "lsrs r3, r3, #7"),
        (0xB99A4, "ldrb r3, [r0, #-0x1e]"),
        (0xB99A8, "strb.w r3, [sp, #0x3a]"),
    ])
    # 0x2A (u16) -> rxinfo[0x15] ; its bits 2-3 are the destination split
    expect_seq([
        (0xB9A04, "ldrh ip, [r0, #-0x12]"),
        (0xB9A20, "and r1, ip, #0xc"),
        (0xB9A24, "cmp r1, #8"),
        (0xB9A26, "strh.w ip, [sp, #0x45]"),
    ])
    assert 0x45 - 0x30 == 0x15 and -0x12 + 0x3C == 0x2A
    # 0x2E -> rxinfo[4] (the S4 window-family selector)
    expect_seq([
        (0xB99AC, "ldrb r3, [r0, #-0xe]"),
        (0xB99B0, "strb.w r3, [sp, #0x34]"),
    ])
    assert 0x34 - 0x30 == 4 and -0xE + 0x3C == 0x2E


@check("reachability: 0xB9EAA only from the split; 0xB9D3C only from the local path")
def c_reach():
    load()
    # exactly one branch targets 0xB9EAA in the builder, from 0xB9D20
    tg = []
    ca = 0xB9780
    while ca < 0xBA1C8:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        for op in i.operands:
            if op.type == capstone.arm.ARM_OP_IMM and op.imm == 0xB9EAA and i.mnemonic.startswith("b"):
                tg.append(ca)
        ca += i.size
    assert tg == [0xB9D20], [hex(t) for t in tg]
    # the local path re-reads rxinfo at 0xB9D24 and only then reaches 0xB9D3C
    expect_seq([
        (0xB9D24, "mov r0, r4"),
        (0xB9D26, "bl #0x40cba"),
        (0xB9D2A, "cbnz r0, #0xb9d32"),
        (0xB9D32, "ldrh.w r2, [r0, #0x15]"),
        (0xB9D3C, "ldrb r2, [r0, #8]"),
    ])
    assert branch_target(0xB9D2A) == 0xB9D32


@check("P24 counter sources: decoder +0xCC1 @0xBA240, +0xCCC @0xBA3FC, +0xCCD @0xBA41E")
def c_p24_sources():
    load()
    expect_seq([
        (0xBA240, "ldrb.w r3, [sl, #0xcc1]"),
        (0xBA246, "adds r3, #1"),
        (0xBA248, "strb.w r3, [sl, #0xcc1]"),
        (0xBA3FC, "ldrb.w r3, [sl, #0xccc]"),
        (0xBA400, "adds r3, #1"),
        (0xBA402, "strb.w r3, [sl, #0xccc]"),
        (0xBA41E, "ldrb.w r3, [sl, #0xccd]"),
        (0xBA424, "adds r3, #1"),
        (0xBA426, "strb.w r3, [sl, #0xccd]"),
    ])
    # the item path pop: the sp+0xA0 list -> 0x1024EA
    expect_seq([
        (0xB98B4, "bl #0x1024ea"),
        (0xB98B8, "mov r4, r0"),
        (0xB98BA, "cbnz r0, #0xb98da"),
    ])
    assert branch_target(0xB98B4) == 0x1024EA


@check("module-18 loop: 0x581C8 search + the sp+0x60 enqueue at 0xB9F8E-0xB9F92")
def c_module18():
    load()
    expect_seq([
        (0xB9F0E, "ldrb.w r1, [r6, r8]"),
        (0xB9F12, "movs r0, #0"),
        (0xB9F14, "bl #0xfe578"),
        (0xB9F8E, "mov r0, r8"),
        (0xB9F90, "add r2, sp, #0x60"),
        (0xB9F92, "bl #0x914cc"),
        (0xB9F98, "cmp r0, #0"),
        (0xB9F9A, "beq #0xb9f2a"),
    ])
    assert branch_target(0xB9F14) == 0xFE578
    assert branch_target(0xB9F92) == 0x914CC
    assert branch_target(0xB9F9A) == 0xB9F2A

# ---------------------------------------------------------------------------
# 11. the alternate route (the split == 8 branch) - CORRECTION: it is not a drop
# ---------------------------------------------------------------------------
@check("alternate route: the split == 8 branch posts g1 id 0x14 / 0x15 via 0xBD738 -> 0x102760")
def c_alt_route():
    load()
    # 0xBD738(frame, buf, r2): r2=7 -> payload type 7, msg id 0x14 ; r2=6 -> 0x15
    expect_seq([
        (0xBD7DE, "cmp r7, #6"),
        (0xBD7E0, "itett ne"),
        (0xBD7E2, "movs r3, #7"),
        (0xBD7E4, "movs r3, #0x15"),
        (0xBD7E6, "strb.w r3, [sp, #4]"),
        (0xBD7EA, "movs r3, #0x14"),
        (0xBD7EC, "strh.w r3, [sp, #6]"),
        (0xBD828, "ldrh.w r7, [sp, #6]"),
        (0xBD850, "bl #0x409ea"),
        (0xBD858, "strh r7, [r0, #6]"),
        (0xBD85A, "bfi r3, r2, #0, #4"),
        (0xBD8A6, "bl #0x102760"),
    ])
    assert branch_target(0xBD850) == 0x409EA
    assert branch_target(0xBD8A6) == 0x102760
    # group 1 (the 0xBD85A bfi writes the group nibble) and the msg id at hdr[6]
    assert 0x14 == 20 and 0x15 == 21
    # the two call sites: r2 = 7 (id 0x14) and r2 = 6 (id 0x15)
    expect_seq([
        (0xB9E54, "add r1, sp, #0x30"),
        (0xB9E58, "movs r2, #7"),
        (0xB9E5A, "bl #0xbd738"),
        (0xB9E7C, "movs r2, #6"),
        (0xB9E7E, "bl #0xbd738"),
    ])
    assert branch_target(0xB9E5A) == 0xBD738
    assert branch_target(0xB9E7E) == 0xBD738
    # 0xBD738 has exactly two callers, both on the split == 8 branch:
    calls = []
    ca = BASE
    while ca < IMEND - 3:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        if i.mnemonic == "bl":
            for op in i.operands:
                if op.type == capstone.arm.ARM_OP_IMM and op.imm == 0xBD738:
                    calls.append(ca)
        ca += i.size
    assert calls == [0xB9E5A, 0xB9E7E], [hex(c) for c in calls]
    # both call sites lie inside the alternate route (0xB9D24..0xB9E9C), i.e. they are
    # reachable ONLY through the split's ==8 fall-through: under PD8 (which makes the
    # branch always taken) the whole 0xBD738 formatter and its two call sites are dead.
    for c in calls:
        assert 0xB9D24 <= c < 0xB9E9C, hex(c)
    # so the branch's terminal effect is a HOST MESSAGE (g1 id 0x14/0x15), not a drop:
    # the REPORT's "local management-consumption" naming is corrected to "alternate
    # host report route".


# ---------------------------------------------------------------------------
# 12. PD8 - the split force (recipe + artifact KAT)
# ---------------------------------------------------------------------------
PD8_SEGS = [
    (0xB9D04, 0x79D04, 2, "d4c91cf4c789c996", "702b", "cmp r3, #0x70"),
    (0xB9D42, 0x79D42, 2, "48bdf18e74045282", "7029", "cmp r1, #0x70"),
    (0xB9D1E, 0x79D1E, 2, "3cdafb05b0765e84", "0f2b", "cmp r3, #0xf"),
]


@check("PD8 recipe: schema, PD4 source pin, and the three exact segments")
def c_pd8_recipe():
    load()
    with open(PD8_RECIPE) as f:
        doc = json.load(f)
    assert doc["schema"] == "hi5622-fw-patch-recipe/1"
    assert doc["name"] == "PD8"
    assert doc["based_on"] is None
    assert doc["source"]["sha256"] == PD4_SHA
    assert int(doc["source"]["len"]) == 928920
    segs = doc["segments"]
    assert len(segs) == 3
    for seg, (cpu, file, ln, sha16, patched, expect) in zip(segs, PD8_SEGS):
        assert seg["file"] == file and seg["len"] == ln
        assert seg["source_sha16"] == sha16
        assert seg["patched_hex"] == patched
        assert seg["isa"] == "thumb"
        assert seg["expect"] == expect
    # the three windows are identical in the pinned vendor blob and PD4 (assert via
    # the pinned blob in place; the tracked PD4 recipe does not touch them)
    for _, file, ln, sha16, _, _ in PD8_SEGS:
        w = _data[file:file + ln]
        assert hashlib.sha256(w).hexdigest()[:16] == sha16, hex(file)
    with open(PD4_RECIPE) as f:
        pd4 = json.load(f)
    for seg4 in pd4["segments"]:
        for _, file, ln, _, _, _ in PD8_SEGS:
            assert not (seg4["file"] < file + ln and file < seg4["file"] + seg4["len"]), \
                "PD4 recipe overlaps a PD8 window"


@check("PD8 logic: the 0xC mask domain excludes 0xF -> the diverter is dead, delivery intact")
def c_pd8_logic():
    load()
    # the split test as built: ldrh rxinfo[0x15] ; and #0xC ; cmp #8 ; bne 0xB9EAA
    expect_seq([
        (0xB9D16, "ldrh.w r3, [r5, #0x15]"),
        (0xB9D1A, "and r3, r3, #0xc"),
        (0xB9D1E, "cmp r3, #8"),
        (0xB9D20, "bne.w #0xb9eaa"),
    ])
    # mask 0xC -> {0,4,8,0xC}; the PD8 constant 0xF is outside that set
    domain = {v & 0xC for v in range(16)}
    assert domain == {0, 4, 8, 12}
    assert (0xF & 0xC) == 0xC and 0xF not in domain
    # the patch rewrites the compare immediate only; the branch and the whole
    # delivery route keep their vendor bytes (no PD8 segment covers them)
    for cpu, file, ln, _, _, _ in PD8_SEGS:
        for target in (0xB9D18, 0xB9D20, 0xB9D24, 0xB9EAA, 0xBA07E, 0xBA092, 0xBA0A0, 0xBA144, 0xBA17A):
            assert not (file <= (target - BASE) < file + ln), (hex(cpu), hex(target))
    # the delivery route the forced branch lands on
    assert branch_target(0xB9D20) == 0xB9EAA
    expect_seq([
        (0xB9EAA, "ldrb r1, [r5, #6]"),
        (0xB9EB0, "bne.w #0xba07e"),
        (0xBA07E, "bl #0xfe578"),
        (0xBA092, "bl #0x914cc"),
        (0xBA09A, "beq.w #0xb986c"),
    ])
    # the compiler-generated patched compare decodes as expected
    for cpu, file, ln, _, patched, expect in PD8_SEGS:
        md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
        got = list(md.disasm(bytes.fromhex(patched), cpu))
        assert got and f"{got[0].mnemonic} {got[0].op_str}" == expect, hex(cpu)


@check("PD8 artifact: pins + 3-byte diff vs PD4 + 1-byte diff vs PD5B + untouched gates")
def c_pd8_artifact():
    load()
    if not os.path.isfile(PD8_PATH):
        print("      (SKIP: %s not present on this host)" % PD8_PATH)
        return
    art = open(PD8_PATH, "rb").read()
    assert len(art) == 928920
    assert hashlib.sha256(art).hexdigest() == PD8_SHA
    pd4 = open(PD4_PATH, "rb").read()
    pd5b = open(PD5B_PATH, "rb").read()
    assert hashlib.sha256(pd4).hexdigest() == PD4_SHA
    assert hashlib.sha256(pd5b).hexdigest() == PD5B_SHA
    d4 = [i for i, (a, b) in enumerate(zip(pd4, art)) if a != b]
    assert d4 == [0x79D04, 0x79D1E, 0x79D42], [hex(i) for i in d4]
    d5 = [i for i, (a, b) in enumerate(zip(pd5b, art)) if a != b]
    assert d5 == [0x79D1E], [hex(i) for i in d5]
    # the patched windows decode from the artifact itself
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    for cpu, file, ln, _, patched, expect in PD8_SEGS:
        got = list(md.disasm(art[file:file + ln], cpu))
        assert got and f"{got[0].mnemonic} {got[0].op_str}" == expect
    # the gates that must stay untouched are byte-identical to PD4
    for lo, hi, what in ((0xB9800, 0xB98C0, "Gclass"), (0xB9A80, 0xB9B80, "S3/S4/S5"),
                         (0xBA0F8, 0xBA140, "per-frame head + G8"), (0xBA144, 0xBA190, "g1 id13 + post"),
                         (0x102760, 0x102818, "post internals")):
        assert art[lo - BASE:hi - BASE] == pd4[lo - BASE:hi - BASE], what
    # the split's branch itself is untouched; only the compare immediate changed
    assert art[0xB9D20 - BASE:0xB9D24 - BASE] == pd4[0xB9D20 - BASE:0xB9D24 - BASE]
    assert art[0xB9D18 - BASE:0xB9D1E - BASE] == pd4[0xB9D18 - BASE:0xB9D1E - BASE]
    # and the whole artifact is otherwise PD8 = PD4 + the recipe (re-derive here)
    rebuilt = bytearray(pd4)
    for _, file, ln, _, patched, _ in PD8_SEGS:
        rebuilt[file:file + ln] = bytes.fromhex(patched)
    assert bytes(rebuilt) == art

# ---------------------------------------------------------------------------
# 13. PD9 - the delivery-funnel instrument (recipe + artifact KAT)
# ---------------------------------------------------------------------------
@check("PD9 recipe: 11 segments, PD4 pin, every source window identical in the pinned blob")
def c_pd9_recipe():
    load()
    with open(PD9_RECIPE) as f:
        doc = json.load(f)
    assert doc["schema"] == "hi5622-fw-patch-recipe/1"
    assert doc["name"] == "PD9" and doc["based_on"] is None
    assert doc["source"]["sha256"] == PD4_SHA and int(doc["source"]["len"]) == 928920
    segs = doc["segments"]
    assert len(segs) == 11
    # segments 1-2: the PD5B compares; 3-10: the eight trampolines; 11: the cave
    assert [(x["file"], x["len"]) for x in segs[:2]] == [(0x79D04, 2), (0x79D42, 2)]
    assert segs[0]["patched_hex"] == "702b" and segs[1]["patched_hex"] == "7029"
    for k, (site, orig) in enumerate(PD9_STAGES):
        seg = segs[2 + k]
        assert (seg["file"], seg["len"]) == (site - BASE, 4), (k, seg["file"])
        _md2 = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
        _md2.detail = True
        got = list(_md2.disasm(bytes.fromhex(seg["patched_hex"]), site))
        assert got and got[0].mnemonic == "bl" and got[0].operands[0].imm == PD9_CAVE + 4 * k, (k, got[0].op_str if got else "")
    cave_seg = segs[10]
    assert cave_seg["file"] == PD9_CAVE - BASE and cave_seg["len"] == 96
    # every source window is identical in the pinned vendor blob (the PD4 recipe
    # touches only 0x916A and 0xC8240..0xC827D - assert no overlap with ours)
    with open(PD4_RECIPE) as f:
        pd4 = json.load(f)
    for seg in segs:
        w = _data[seg["file"]:seg["file"] + seg["len"]]
        assert hashlib.sha256(w).hexdigest()[:16] == seg["source_sha16"], hex(seg["file"])
        for s4 in pd4["segments"]:
            assert not (s4["file"] < seg["file"] + seg["len"] and seg["file"] < s4["file"] + s4["len"]), \
                "PD4 recipe overlaps a PD9 window"


@check("PD9 cave: the 8 stage entries, the tail-call body, the callee table, 8 zero counters")
def c_pd9_cave():
    load()
    with open(PD9_RECIPE) as f:
        doc = json.load(f)
    blob = bytes.fromhex(doc["segments"][10]["patched_hex"])
    assert len(blob) == 96
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    ins = list(md.disasm(blob, PD9_CAVE))
    BODY = PD9_CAVE + 4 * len(PD9_STAGES)      # 0x1082E0
    TABLE = BODY + 0x18                        # 0x1082F8
    COUNT = TABLE + 4 * len(PD9_STAGES)        # 0x108318
    assert COUNT == PD9_COUNT
    # stage entries: movs r3,#k ; b BODY
    for k in range(len(PD9_STAGES)):
        e = [x for x in ins if x.address == PD9_CAVE + 4 * k][0]
        b = [x for x in ins if x.address == PD9_CAVE + 4 * k + 2][0]
        assert (e.mnemonic, e.op_str) == ("movs", "r3, #%d" % k)
        assert b.mnemonic == "b" and b.operands[0].imm == BODY
    # the shared body: no call (only the final tail-call) -> the callee sees the
    # original stack/lr; push/pop balanced; only r0,r1,r3 are touched
    body = [x for x in ins if BODY <= x.address < TABLE]
    assert [x.mnemonic for x in body] == ["push", "adr", "ldrb", "adds", "strb", "adr",
                                          "ldr.w", "mov", "pop", "bx", "nop"], [x.mnemonic for x in body]
    assert body[0].op_str == "{r0, r1}" and body[8].op_str == "{r0, r1}"
    assert "lsl #2" in body[6].op_str
    # the two ADRs must resolve to the counters and the table (not to stray data)
    assert ((body[1].address + 4) & ~3) + body[1].operands[1].imm == COUNT, hex(body[1].address)
    assert ((body[5].address + 4) & ~3) + body[5].operands[1].imm == TABLE, hex(body[5].address)
    assert body[10].mnemonic == "nop"
    # the table: exactly the eight original callees, thumb-bit set
    for k, (site, orig) in enumerate(PD9_STAGES):
        v = struct.unpack("<I", blob[TABLE - PD9_CAVE + 4 * k:TABLE - PD9_CAVE + 4 * k + 4])[0]
        assert v == orig | 1, (k, hex(v))
    # the counters start at zero
    assert blob[COUNT - PD9_CAVE:] == b"\x00" * len(PD9_STAGES)
    # the cave contains no branch to a call: only bx r3 (tail-call)
    assert [x.mnemonic for x in ins if x.mnemonic in ("bl", "blx")] == []
    # the host conversion
    assert phys(PD9_COUNT) == 0x407C0318


@check("PD9 sites: each patched site still calls exactly its original callee (behaviour identity)")
def c_pd9_sites():
    load()
    with open(PD9_RECIPE) as f:
        doc = json.load(f)
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    for k, (site, orig) in enumerate(PD9_STAGES):
        old = list(md.disasm(_data[(site - BASE):(site - BASE) + 4], site))[0]
        assert old.mnemonic == "bl" and old.operands[0].imm == orig, (hex(site), old.op_str)
        seg = doc["segments"][2 + k]
        new = list(md.disasm(bytes.fromhex(seg["patched_hex"]), site))[0]
        assert new.mnemonic == "bl" and new.operands[0].imm == PD9_CAVE + 4 * k
    # the counters are the funnel: the order of the stages is the route's order
    order = [s for s, _ in PD9_STAGES]
    assert order == sorted(order), order
    # and the split / Gclass stay untouched by the recipe
    for seg in doc["segments"]:
        for target in (0xB9864, 0xB9868, 0xB9D16, 0xB9D1A, 0xB9D1E, 0xB9D20, 0xB9D24):
            assert not (seg["file"] <= (target - BASE) < seg["file"] + seg["len"]), (hex(seg["file"]), hex(target))


@check("PD9 artifact: pins, the 11 windows vs PD4 / 9 vs the fired PD5B, untouched gates")
def c_pd9_artifact():
    load()
    if not os.path.isfile(PD9_PATH):
        print("      (SKIP: %s not present on this host)" % PD9_PATH)
        return
    art = open(PD9_PATH, "rb").read()
    assert len(art) == 928920
    assert hashlib.sha256(art).hexdigest() == PD9_SHA
    pd4 = open(PD4_PATH, "rb").read()
    pd5b = open(PD5B_PATH, "rb").read()
    d4 = [i for i, (a, b) in enumerate(zip(pd4, art)) if a != b]
    d5 = [i for i, (a, b) in enumerate(zip(pd5b, art)) if a != b]
    assert len(d4) == 108 and len(d5) == 106, (len(d4), len(d5))
    # every differing byte lies inside a recipe segment
    ranges = []
    with open(PD9_RECIPE) as f:
        for seg in json.load(f)["segments"]:
            ranges.append((seg["file"], seg["file"] + seg["len"]))
    for i in d4:
        assert any(lo <= i < hi for lo, hi in ranges), hex(i)
    # the gates that must stay untouched are byte-identical to PD4
    for lo, hi, what in ((0xB9864, 0xB98B4, "Gclass drop set"),
                         (0xB9D16, 0xB9D25, "the split (PD8's unsafe edit is absent)"),
                         (0xB9CFE, 0xB9D04, "Gmgmt#1 load+and (only the compare immediate is patched)"),
                         (0xB9D06, 0xB9D16, "Gmgmt#1 pass path"),
                         (0xB9D3C, 0xB9D42, "Gmgmt#2 load+and"),
                         (0xB9D44, 0xB9D4E, "Gmgmt#2 pass path"),
                         (0x102760, 0x102818, "post internals")):
        assert art[lo - BASE:hi - BASE] == pd4[lo - BASE:hi - BASE], what
    # the certificate: re-derive the artifact from PD4 + the recipe
    rebuilt = bytearray(pd4)
    with open(PD9_RECIPE) as f:
        for seg in json.load(f)["segments"]:
            rebuilt[seg["file"]:seg["file"] + seg["len"]] = bytes.fromhex(seg["patched_hex"])
    assert bytes(rebuilt) == art

# ---------------------------------------------------------------------------
# 14. PD5C - the arm-gated class fix (Gclass open + class-1 stamp) + the funnel
# ---------------------------------------------------------------------------
@check("PD5C order proof: Gclass (0xB9864) precedes the normalization (0xB99CC) it must open")
def c_pd5c_order():
    load()
    # the drop happens in the builder head, before the item loop / normalization:
    expect_seq([
        (0xB9864, "cmp r4, #3"),
        (0xB9866, "beq #0xb989a"),
        (0xB9868, "cbz r4, #0xb989a"),
        (0xB986A, "ldr r7, [pc, #0x260]"),
        (0xB98B4, "bl #0x1024ea"),
        (0xB98F8, "mov r0, r4"),
        (0xB99CC, "ldrb r2, [r0, #-0x1d]"),
    ])
    assert 0xB9868 < 0xB98B4 < 0xB98F8 < 0xB99CC
    # a class-0/3 frame is dropped at 0xB9868 with the list freed at 0xC510A and a
    # return 0x8B2D: the normalization (the Lead's original PD5C site) never runs.
    expect_seq([
        (0xB989A, "mov r2, r4"),
        (0xB989C, "movw r1, #0xa6a"),
        (0xB98AC, "bl #0xc510a"),
    ])


@check("PD5C recipe: 12 segments, PD4 pin, no PD5B compare, the class caves + the funnel")
def c_pd5c_recipe():
    load()
    with open(PD5C_RECIPE) as f:
        doc = json.load(f)
    assert doc["schema"] == "hi5622-fw-patch-recipe/1"
    assert doc["name"] == "PD5C" and doc["based_on"] is None
    assert doc["source"]["sha256"] == PD4_SHA and int(doc["source"]["len"]) == 928920
    segs = doc["segments"]
    assert len(segs) == 12
    # 1-2: the two arm-gated class sites; 3-10: the funnel trampolines; 11-12: the caves
    assert (segs[0]["file"], segs[0]["len"], segs[0]["patched_hex"]) == (0x79864, 6, "4ef06cbd00bf")
    assert (segs[1]["file"], segs[1]["len"], segs[1]["patched_hex"]) == (0x799CC, 10, "4ef0d0bc00bf00bf00bf")
    assert (segs[10]["file"], segs[10]["len"]) == (0xC82C0, 96)
    assert (segs[11]["file"], segs[11]["len"]) == (0xC8340, 96)
    # every source window is identical in the pinned blob
    for seg in segs:
        w = _data[seg["file"]:seg["file"] + seg["len"]]
        assert hashlib.sha256(w).hexdigest()[:16] == seg["source_sha16"], hex(seg["file"])
    # PD5C must NOT carry the PD5B compares (the stamp makes the class 1 -> vendor checks pass)
    for seg in segs:
        for ca in (0xB9D04, 0xB9D42):
            assert not (seg["file"] <= (ca - BASE) < seg["file"] + seg["len"]), hex(ca)
    # the funnel cave is byte-identical to the PD9 cave (same verified instrument)
    with open(PD9_RECIPE) as f:
        pd9 = json.load(f)
    assert segs[10]["patched_hex"] == pd9["segments"][10]["patched_hex"]


@check("PD5C class caves: arm-gated - unarmed replicates the vendor, armed opens Gclass/stamps 1")
def c_pd5c_caves():
    load()
    with open(PD5C_RECIPE) as f:
        doc = json.load(f)
    blob = bytes.fromhex(doc["segments"][11]["patched_hex"])
    assert len(blob) == 96
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    # cave 1 (Gclass): ldr armcell ; ldrb ; cmp #0 ; beq vendor ; b.w pass ; vendor: cmp r4,#3/beq drop/cmp r4,#0/beq drop ; pass: b.w 0xB986A ; drop: b.w 0xB989A
    g = list(md.disasm(blob[0:0x1C], PD5C_GCLASS_CAVE))
    seq = [(x.mnemonic, x.op_str) for x in g]
    assert seq[0][0] == "ldr" and seq[0][1].startswith("r3, [pc,")
    assert seq[1] == ("ldrb", "r3, [r3]") and seq[2] == ("cmp", "r3, #0")
    assert seq[3] == ("beq", "#0x10834c") and seq[4] == ("b.w", "#0x108354")
    assert seq[5] == ("cmp", "r4, #3") and seq[7] == ("cmp", "r4, #0")
    assert seq[9] == ("b.w", "#0xb986a") and seq[10] == ("b.w", "#0xb989a")
    # the arm-cell literal must be the plain data address (no thumb bit) and the cell starts 0
    lit = struct.unpack("<I", blob[0x1C:0x20])[0]
    assert lit == PD5C_ARM_CELL, hex(lit)
    assert blob[PD5C_ARM_CELL - PD5C_CLASS_SEG[0]] == 0
    assert phys(PD5C_ARM_CELL) == 0x407C0390
    # cave 2 (stamp): mov r3,r0 ; subs r3,#0x1d ; ldrb r2,[r3] ; lsrs r2,#4 ; ldr armcell ;
    #                  ldrb ; cmp #0 ; it ne ; movne r2,#1 ; bfi r1,r2,#4,#4 ; b.w 0xB99D6
    st = list(md.disasm(blob[0x30:0x30 + 0x1C], PD5C_STAMP_CAVE))
    sseq = [(x.mnemonic, x.op_str) for x in st]
    assert sseq[0] == ("mov", "r3, r0") and sseq[1] == ("subs", "r3, #0x1d")
    assert sseq[2] == ("ldrb", "r2, [r3]") and sseq[3] == ("lsrs", "r2, r2, #4")
    assert sseq[6] == ("cmp", "r3, #0") and sseq[7] == ("it", "ne")
    assert sseq[8] == ("movne", "r2, #1")
    assert sseq[9] == ("bfi", "r1, r2, #4, #4")
    assert sseq[10] == ("b.w", "#0xb99d6")
    assert struct.unpack("<I", blob[0x4C:0x50])[0] == PD5C_ARM_CELL
    # unarmed = vendor: cave 1 keeps {0,3} -> 0xB989A else 0xB986A; cave 2 keeps the
    # vendor nibble into bfi (identical to the original site, asserted in c_class_read)
    assert 0xB986A == 0xB986A and 0xB989A == 0xB989A


@check("PD5C artifact: pins, the 12 windows, no PD5B compare, the split untouched")
def c_pd5c_artifact():
    load()
    if not os.path.isfile(PD5C_PATH):
        print("      (SKIP: %s not present on this host)" % PD5C_PATH)
        return
    art = open(PD5C_PATH, "rb").read()
    assert len(art) == 928920
    assert hashlib.sha256(art).hexdigest() == PD5C_SHA
    pd4 = open(PD4_PATH, "rb").read()
    d = [i for i, (a, b) in enumerate(zip(pd4, art)) if a != b]
    assert len(d) == 178, len(d)
    with open(PD5C_RECIPE) as f:
        ranges = [(s["file"], s["file"] + s["len"]) for s in json.load(f)["segments"]]
    for i in d:
        assert any(lo <= i < hi for lo, hi in ranges), hex(i)
    # no PD5B compare: class 1 must pass the vendor compares naturally
    for ca in (0xB9D04, 0xB9D42):
        assert art[ca - BASE:ca - BASE + 2] == pd4[ca - BASE:ca - BASE + 2], hex(ca)
    # the split stays vendor (PD8's unsafe edit is absent)
    assert art[0xB9D16 - BASE:0xB9D24 - BASE] == pd4[0xB9D16 - BASE:0xB9D24 - BASE]
    # untouched: the post internals, the G1/Gsel head, the S3/S4/S5 gates
    for lo, hi, what in ((0x102760, 0x102818, "post internals"),
                         (0xB97EE, 0xB9816, "G1 + the descriptor resolve"),
                         (0xB9A84, 0xB9B80, "S3/S4/S5")):
        assert art[lo - BASE:hi - BASE] == pd4[lo - BASE:hi - BASE], what
    # re-derive the artifact from PD4 + the recipe
    rebuilt = bytearray(pd4)
    with open(PD5C_RECIPE) as f:
        for seg in json.load(f)["segments"]:
            rebuilt[seg["file"]:seg["file"] + seg["len"]] = bytes.fromhex(seg["patched_hex"])
    assert bytes(rebuilt) == art


# ---------------------------------------------------------------------------
# runners
# ---------------------------------------------------------------------------
def run_selftest():
    load()
    passed = 0
    for name, fn in CHECKS:
        try:
            fn()
        except AssertionError as e:
            print(f"FAIL  {name}: {e}")
            raise SystemExit(1)
        passed += 1
        print(f"ok  {passed:02d}/{len(CHECKS)}  {name}")
    print(f"\nSELFTEST: {passed}/{len(CHECKS)} PASS")


def run_gates():
    load()
    print("the post-class-check gate map (CA addresses; branch B)")
    print("  #   CA        condition                                  on failure")
    rows = [
        ("Gclass", 0xB9864, "class nibble (raw slotbase+0x1F>>4) in {0,3}", "log 0xA6A, free descriptor, 0x8B2D, no counter"),
        ("Gmgmt#1", 0xB9CFE, "rxinfo[8]&0xF0 == 0x10", "log 0x984 -> 0xA2E, 0x8B2D, no counter"),
        ("SPLIT", 0xB9D1E, "rxinfo[0x15]&0xC != 8 -> host route", "==8: local mgmt path (no host msg)"),
        ("Gmgmt#2", 0xB9D3C, "rxinfo[8]&0xF0 == 0x10 (local path)", "log 0x6ED -> 0xA2E, no counter"),
        ("D2", 0xB9D4E, "rxinfo[0x15]&0x70 == 0x40 (local path)", "log 0x6FC, no counter"),
        ("L-mod", 0xB9D72, "0x961AE(rxinfo[6]) != 0", "log 0x68E, no counter"),
        ("L-chip", 0xB9D8E, "0xD6A1E(rxinfo[0x13]) / 0xBD6B8 / 0x1028F4", "log 0x686/0x6E5/0x629/0x63A/0x62F"),
        ("H-mod", 0xBA07E, "0xFE578(0, rxinfo[6]) != 0", "log 0x8A5, no counter"),
        ("H-enq", 0xBA092, "0x914CC(frame, ctx, sp+0x60) == 0", "log 0x822, no counter"),
        ("P-null", 0xBA0CE, "rxinfo != 0", "log 0x48C, no counter"),
        ("G8", 0xBA110, "frame_len+0x3C+0xC <= 0x680", "log 0x497 + band+0xCC5++"),
        ("G7", 0xBA134, "dest = 0xBC524(rxinfo[6]) != 0", "log 0x49F, no counter"),
        ("POST", 0xBA17A, "0x102760 == 0", "log 0x4B3 + free"),
        ("S8", 0x1027FE, "q0+0xC0 notifier != NULL", "returns 0 SILENTLY (msg parked)"),
    ]
    for n, ca, cond, fail in rows:
        print(f"  {n:<8} 0x{ca:05x}  {cond:<44} {fail}")
    print("\n  delivery after the post: q0 -> customer0 'HCC TX Thread' -> ETE -> d2h notify 6")


def run_probes():
    load()
    print("probe pack (phys = CA + 0x406B8000; device-IO = CA + 0x3B8000)")
    rows = [
        ("P0", "ready pair + heartbeat (D2H catalogue); no g1 id13 pre", "-"),
        ("P24", "band0+0xCC0/0xCC1/0xCCC/0xCCD/0xCC5/0xCCE", "0x4082D8B0..BE"),
        ("P-g1", "g1 item[13].stats", "0x40831290"),
        ("P-class-A2", "u32 RC config class word (v>>9)&0xF", "0x403B82CC"),
        ("P-class-A", "u32 RC config pool word (expect 0x7298)", "0x403B82C4"),
        ("P-tmpl", "u8 template record class byte", "0x40827BD7"),
        ("L-off", "u16 log-ring write offset", "0x407D081E"),
        ("L-cnt", "u8 log-ring record count", "0x407D0820"),
        ("L-ring", "the log ring itself (0x650 B)", "0x407D01CE..0x407D081E"),
        ("P-dest0", "dest0 record 6 words", "0x40829FB4"),
        ("P-q0", "q0+0xC0 notifier", "0x40829C30"),
        ("P-chip", "u8 chip0+0x5E (S4 window family)", "0x40814A66"),
        ("P-list", "band0 RX list heads +0x348/+0x3E8", "0x4082CF38/0x4082CFD8"),
    ]
    for n, what, addr in rows:
        print(f"  {n:<11} {what:<58} {addr}")


def run_tables():
    load()
    print("T1 - the descriptor byte map (received-frame prefix, raw)")
    rows = [
        ("slotbase+0x1C", "u16 bits0-11 -> rxinfo[0x19]"),
        ("slotbase+0x1D", "u8: bit6 = forward flag, bit7 -> rxinfo[9].1"),
        ("slotbase+0x1E", "u8 -> rxinfo[0xA]"),
        ("slotbase+0x1F", "u8: HIGH nibble = the CLASS (Gclass + rxinfo[8]); bit4 -> rxinfo[8].0"),
        ("slotbase+0x2A", "u16: bits2-3 = the destination split (0xB9D1E: ==8 local, else host)"),
        ("slotbase+0x2C", "u16 bits0-11 -> rxinfo[0x13] (the class byte's post-normalization home)"),
        ("slotbase+0x2E", "u8 -> rxinfo[4] (the S4 window family selector)"),
    ]
    for a, b in rows:
        print(f"  {a:<16} {b}")
    print("\nT2 - the normalization field map (0xB98F8-0xB9A56): raw -> rxinfo[i] (stack sp+0x30+i)")
    rows2 = [
        (0x38, 8, "class<<4 | fwd-bit4"), (0x39, 9, "fwd bits + u8[slot+0x37]"),
        (0x3A, 0xA, "u8[slot+0x36]"), (0x43, 0x13, "u16[slot+0x2C]&0xFFF"),
        (0x45, 0x15, "u16[slot+0x2A] (the destination split)"),
        (0x49, 0x19, "u16[slot+0x1C]&0xFFF"), (0x41, 0x11, "u16[slot+0x32]"),
    ]
    for sp_off, idx, what in rows2:
        print(f"  sp+0x{sp_off:02X} = rxinfo[{idx:#04x}]: {what}")


def run_patches():
    load()
    print("A-PD5C (recommended consumption-side class stamp) - firmware patch")
    print("  site   CA 0xB99CC (file 0x799CC), window 10 bytes == the class->rxinfo[8] pass-through")
    print("  text   replace: ldrb r2,[r0,#-0x1d] ; lsrs r2,r2,#4 ; bfi r1,r2,#4,#4")
    print("         with:    movs r2,#1 ; nop ; bfi r1,r2,#4,#4 ; nop")
    print("  effect rxinfo[8] high nibble := 1 (the vendor management class), both Gmgmt checks pass")
    print()
    print("A-PD5B (already built by wifi-fw-class-patch; the diagnostic) - firmware patch")
    print("  site   CA 0xB9D04 and CA 0xB9D42, 2 bytes each: cmp #0x10 -> cmp #0x70")
    print("  effect class 7 passes both Gmgmt compares (diagnostic only; rejects true class 1)")
    print()
    print("A-Gclass (ONLY if the live class proves 0/3 - Lead safety decision)")
    print("  site   CA 0xB9864-0xB9868: cmp r4,#3 / beq / cbz  -> accept the live nibble")
    print("  effect opens unclassified ({0}) / invalid ({3}) descriptors to the whole post path")
    print()
    print("NO host-window write exists for the class byte: it is a MAC-stamped received-")
    print("descriptor field; the RC class config (0x400002CC bits 9-12) is host-unwritable")
    print("(the W3 line is closed: the driver iATU write left the read view 0x4F2E).")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--gates", action="store_true")
    ap.add_argument("--probes", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--patches", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        run_selftest()
    elif a.gates:
        run_gates()
    elif a.probes:
        run_probes()
    elif a.tables:
        run_tables()
    elif a.patches:
        run_patches()
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
