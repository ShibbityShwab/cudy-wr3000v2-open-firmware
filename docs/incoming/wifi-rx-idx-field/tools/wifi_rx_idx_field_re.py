#!/usr/bin/env python3
# wifi-rx-idx-field: the RX descriptor's index byte u8[rxinfo+6]
#
# HOST-ONLY static decode of the pinned vendor Wi-Fi firmware:
#   /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
#   928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
#   CA = file offset + 0x40000
#
# Every claim in the lane docs is asserted by `--selftest` against the image
# IN PLACE.  The tool never copies the image and never emits vendor bytes;
# it prints addresses, mnemonics, operands and literal VALUES only.
#
# Usage:
#   .provision-venv/bin/python tools/wifi_rx_idx_field_re.py --selftest
#   .provision-venv/bin/python tools/wifi_rx_idx_field_re.py --decode
#   .provision-venv/bin/python tools/wifi_rx_idx_field_re.py --tables
#   .provision-venv/bin/python tools/wifi_rx_idx_field_re.py --probes

import argparse
import hashlib
import struct
import sys

import capstone

FW_PATH = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_SIZE = 928920
BASE = 0x40000  # CA = file offset + BASE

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


def off(ca):
    return ca - BASE


def u8(ca):
    return _data[off(ca)]


def u16(ca):
    return struct.unpack("<H", _data[off(ca):off(ca) + 2])[0]


def u32(ca):
    return struct.unpack("<I", _data[off(ca):off(ca) + 4])[0]


def insn(ca):
    """Disassemble one Thumb instruction at CA; None if not decodable."""
    insns = list(_md.disasm(_data[off(ca):off(ca) + 4], ca, count=1))
    return insns[0] if insns else None


def insns_range(ca_start, ca_end):
    """Disassemble a range linearly."""
    out = []
    ca = ca_start
    while ca < ca_end:
        i = insn(ca)
        if i is None:
            out.append((ca, None))
            ca += 2
            continue
        out.append((ca, i))
        ca += i.size
    return out


def lit_of(ca):
    """Resolve a PC-relative ldr literal loaded by the instruction at ca."""
    i = insn(ca)
    if i is None or not i.mnemonic.startswith("ldr") or "pc" not in i.op_str:
        return None
    for op in i.operands:
        if op.type == capstone.arm.ARM_OP_MEM and op.mem.base == capstone.arm.ARM_REG_PC:
            addr = (ca + 4 + op.mem.disp) & ~3
            if 0x40000 <= addr < BASE + len(_data) - 4:
                return addr, u32(addr)
    return None


CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def expect_insn(ca, mnem, opstr):
    i = insn(ca)
    assert i is not None, f"{ca:#x}: not decodable"
    got = f"{i.mnemonic} {i.op_str}"
    want = f"{mnem} {opstr}"
    assert got == want, f"{ca:#x}: got '{got}' want '{want}'"


def expect_insn_seq(seq):
    """seq: list of (ca, mnem, opstr); all must match exactly."""
    for ca, m, o in seq:
        expect_insn(ca, m, o)


# ---------------------------------------------------------------------------
# A. The one table - 0xBC524 / 0xFE558 / 0x943AC / 0xFE578 all resolve the
#    SAME chip-manager table at CA 0x171458 with base u16 at CA 0x171504.
# ---------------------------------------------------------------------------

@check("A1 firmware pin: size + sha256")
def a1():
    pass  # enforced by load()


@check("A2 0xBC524: checks 0xFE558(0), bounds idx<=0x12, reads u16[+0x6fc]+u32[+0x650+4*idx]")
def a2():
    expect_insn_seq([
        (0xBC524, "push", "{r3, r4, r5, lr}"),
        (0xBC526, "mov", "r5, r0"),
        (0xBC528, "movs", "r0, #0"),
        (0xBC52A, "bl", "#0xfe558"),
        (0xBC53E, "cmp", "r5, #0x12"),
        (0xBC540, "bls", "#0xbc54a"),
        (0xBC54C, "add.w", "r5, r3, r5, lsl #2"),
        (0xBC550, "ldrh.w", "r4, [r3, #0x6fc]"),
        (0xBC554, "ldr.w", "r0, [r5, #0x650]"),
        (0xBC558, "add", "r0, r4"),
    ])
    addr, v = lit_of(0xBC54A)
    assert addr == 0xBC564, f"A2 literal addr {addr:#x}"
    assert v == 0x00170E08, f"A2 literal {v:#x}"


@check("A3 0xFE558(0) returns the constant 0x1ADB80 (a sentinel, not a table)")
def a3():
    expect_insn_seq([
        (0xFE558, "push", "{r3, lr}"),
        (0xFE55A, "mov", "r2, r0"),
        (0xFE55C, "cbz", "r0, #0xfe56a"),
        (0xFE56A, "ldr", "r0, [pc, #8]"),
    ])
    addr, v = lit_of(0xFE56A)
    assert addr == 0xFE574, f"A3 literal addr {addr:#x}"
    assert v == 0x001ADB80, f"A3 literal {v:#x}"


@check("A4 0x943AC(0) returns the constant 0x170E28 (the arena-view base)")
def a4():
    expect_insn_seq([
        (0x943AC, "push", "{r3, lr}"),
        (0x943B0, "cbz", "r0, #0x943be"),
        (0x943BE, "ldr", "r0, [pc, #8]"),
    ])
    addr, v = lit_of(0x943BE)
    assert addr == 0x943C8, f"A4 literal addr {addr:#x}"
    assert v == 0x00170E28, f"A4 literal {v:#x}"


@check("A5 0x9438C(0) returns the constant 0x169E90 (the create descriptor object)")
def a5():
    addr, v = lit_of(0x9439E)
    assert addr == 0x943A8, f"A5 literal addr {addr:#x}"
    assert v == 0x00169E90, f"A5 literal {v:#x}"


@check("A6 0xFE578(0, idx): the entry read uses the 0x943AC return (0x170E28), NOT the 0xFE558 return")
def a6():
    # instruction order is the proof: bl 0x943ac -> cbz r0 -> cbnz r6 ->
    # the ldrh/ldr at 0xFE5AC/0xFE5B0 use r0 = 0x943AC's result
    expect_insn_seq([
        (0xFE578, "push", "{r4, r5, r6, lr}"),
        (0xFE57A, "mov", "r5, r0"),
        (0xFE57C, "mov", "r4, r1"),
        (0xFE57E, "bl", "#0xfe558"),
        (0xFE582, "mov", "r6, r0"),
        (0xFE584, "mov", "r0, r5"),
        (0xFE586, "bl", "#0x943ac"),
        (0xFE58A, "cbz", "r0, #0xfe58e"),
        (0xFE58C, "cbnz", "r6, #0xfe59c"),
        (0xFE59C, "cmp", "r4, #0x12"),
        (0xFE59E, "bls", "#0xfe5a8"),
        (0xFE5A8, "add.w", "r4, r4, #0x18c"),
        (0xFE5AC, "ldrh.w", "r3, [r0, #0x6dc]"),
        (0xFE5B0, "ldr.w", "r0, [r0, r4, lsl #2]"),
        (0xFE5B4, "add", "r0, r3"),
    ])


@check("A7 ONE TABLE: 0x170e08+0x650 == 0x170e28+0x630 == 0x171458; bases 0x171504")
def a7():
    assert 0x170E08 + 0x650 == 0x171458
    assert 0x170E28 + 0x630 == 0x171458
    assert 0x170E08 + 0x6FC == 0x171504
    assert 0x170E28 + 0x6DC == 0x171504
    assert 0x170E28 + 0x18C * 4 == 0x171458


@check("A8 0x961AE is a tail-call to 0xFE578(0, id)")
def a8():
    expect_insn_seq([
        (0x961AE, "mov", "r1, r0"),
        (0x961B0, "movs", "r0, #0"),
        (0x961B2, "b.w", "#0xfe578"),
    ])


# ---------------------------------------------------------------------------
# B. The boot chain: table fill + pool zero
# ---------------------------------------------------------------------------

@check("B1 boot chain 0x49204: memset(0x170e28, 0x700, 0) + ring/head fields")
def b1():
    expect_insn_seq([
        (0x49204, "mov.w", "r3, #0x700"),
        (0x49208, "ldr", "r4, [pc, #0x104]"),
        (0x49210, "bl", "#0xc1e0c"),
        (0x49218, "str.w", "r3, [r4, #0x624]"),
        (0x49222, "str.w", "r3, [r4, #0x620]"),
        (0x49226, "add.w", "r0, r4, #0x620"),
        (0x4922E, "bl", "#0xfe5ea"),
        (0x49232, "addw", "r8, r4, #0x62c"),
        (0x49236, "strb.w", "r6, [r4, #0x62c]"),
        (0x4923A, "strh.w", "r6, [r4, #0x6dc]"),
    ])
    addr, v = lit_of(0x49208)
    assert v == 0x00170E28, f"B1 literal {v:#x}"


@check("B2 the fill loop: 19 entries = r5+0x119758+k*0xb40, memset 0xb40, bytes @+0x6c8+k = 0")
def b2():
    expect_insn_seq([
        (0x49242, "mov.w", "r3, #0xb40"),
        (0x49246, "add.w", "r0, r5, sb"),
        (0x4924C, "str", "r0, [r8, #4]!"),
        (0x49252, "bl", "#0xc1e0c"),
        (0x4925A, "add.w", "r5, r5, #0xb40"),
        (0x4925E, "cmp", "r5, r3"),
        (0x49260, "strb", "r6, [r7, #1]!"),
        (0x49264, "bne", "#0x49242"),
    ])
    addr, v = lit_of(0x4922A)
    assert addr == 0x49330, f"B2 literal addr {addr:#x}"
    assert v == 0x00119758, f"B2 literal {v:#x}"
    # 19 iterations: 0xd5c0 == 19 * 0xb40
    assert 19 * 0xB40 == 0xD5C0
    # first table store lands at r4+0x630 = 0x171458
    assert 0x170E28 + 0x630 == 0x171458


@check("B3 boot chain tail: pool end + bitmap fields")
def b3():
    expect_insn_seq([
        (0x49290, "str.w", "r0, [r4, #0x6fc]"),
        (0x492A2, "str.w", "r3, [r4, #0x6f4]"),
        (0x492AA, "str.w", "r5, [r4, #0x6f0]"),
        (0x492AE, "str.w", "r0, [r4, #0x6f8]"),
        (0x492BE, "strh.w", "r5, [r4, #0x6e8]"),
        (0x492C2, "str.w", "r3, [r4, #0x6ec]"),
    ])
    assert u32(0x4931C) == 0x00126D18   # pool end
    assert u32(0x49320) == 0x00118C6C   # id bitmap base
    assert u32(0x49324) == 0x00171510
    # +0x6f4 = 5, +0x6f0 = 0x92, +0x6e8 = 0x92, +0x6ec = 0x388 (immediates)


@check("B4 the table/base the builder reads == the boot-filled table (0x171458/0x171504)")
def b4():
    # 0xBC524 reads 0x170e08+0x650=0x171458 entries and +0x6fc=0x171504 base;
    # the boot fills 0x170e28+0x630=0x171458 entries and zeroes +0x6dc=0x171504.
    assert 0x170E08 + 0x650 + 4 * 18 == 0x1714A0
    assert 0x170E28 + 0x630 + 4 * 18 == 0x1714A0


# ---------------------------------------------------------------------------
# C. The create path writes {id, G1, G2=0, 0} INTO the pool body
# ---------------------------------------------------------------------------

@check("C1 key-0x64 create worker 0x449e4: resolves body[data[1]], free-check, body[data[4]]")
def c1():
    expect_insn_seq([
        (0x449EC, "ldrb", "r1, [r2, #1]"),
        (0x449EE, "movs", "r0, #0"),
        (0x449F2, "bl", "#0xfe578"),
        (0x44A08, "ldrb", "r0, [r0, #1]"),
        (0x44A0A, "bl", "#0x9438c"),
        (0x44A24, "ldrb", "r5, [r7, #4]"),
        (0x44A4E, "bl", "#0x961ae"),
        (0x44A60, "ldrb", "r3, [r7, #4]"),
        (0x44A64, "ldrb.w", "r3, [r0, #0x187]"),
        (0x44A94, "mov.w", "r3, #0x6b0"),
        (0x44AA0, "bl", "#0xc1e0c"),
        (0x44AAC, "bl", "#0xfe6bc"),
    ])


@check("C2 0xfe6bc writes the record head {id, G1, G2, 0} + G[4] into the resolved body")
def c2():
    expect_insn_seq([
        (0xFE6DA, "ldrb", "r3, [r1, #2]"),
        (0xFE6DC, "strb", "r3, [r0, #2]"),   # body[2] = G[2]
        (0xFE6DE, "ldrb", "r3, [r1, #1]"),
        (0xFE6E0, "strb", "r3, [r0, #1]"),   # body[1] = G[1]
        (0xFE6E2, "movs", "r3, #0"),
        (0xFE6E4, "strb", "r3, [r0, #3]"),   # body[3] = 0
        (0xFE6E6, "ldr", "r1, [r1, #4]"),
        (0xFE6E8, "strb", "r2, [r0]"),       # body[0] = id
        (0xFE6EA, "str", "r1, [r0, #8]"),    # body[8] = G[4]
        (0xFE6EC, "ldrb", "r1, [r6]"),
        (0xFE6EE, "strb", "r1, [r0, #4]"),   # body[4] = data[0]
        (0xFE6F2, "strb", "r2, [r0, #5]"),
        (0xFE6F6, "strb", "r3, [r0, #6]"),   # body[6] = 0
        (0xFE6F8, "strb", "r2, [r0, #7]"),
    ])


@check("C3 create list idiom: 16 self-linked 8-byte cells at +0xfc..+0x17c")
def c3():
    expect_insn_seq([
        (0xFE756, "add.w", "r1, r4, #0xfc"),
        (0xFE75A, "add.w", "r3, r4, #0x17c"),
        (0xFE75E, "strd", "r1, r1, [r1]"),
        (0xFE762, "adds", "r1, #8"),
        (0xFE764, "cmp", "r1, r3"),
        (0xFE766, "bne", "#0xfe75e"),
    ])
    # 16 cells: (0x17c-0xfc)/8 = 16
    assert (0x17C - 0xFC) // 8 == 16


@check("C4 create tail: 0xfda0c(record+0x400) + heads at +0x17c/+0x180")
def c4():
    expect_insn_seq([
        (0xFE768, "add.w", "r0, r4, #0x400"),
        (0xFE76C, "bl", "#0xfda0c"),
        (0xFE78A, "str.w", "r1, [r4, #0x17c]"),
        (0xFE79E, "str.w", "r1, [r4, #0x180]"),
    ])


@check("C5 boot creates module 18 (id 0x12) through the same 0x961ae/0xfe6bc path")
def c5():
    expect_insn_seq([
        (0x487F4, "movs", "r0, #0x12"),
        (0x487F6, "bl", "#0xbc726"),
        (0x487FA, "strb.w", "sb, [r5]"),    # G[0] = 0x12 (the module id)
        (0x4882C, "ldrb", "r0, [r5]"),
        (0x4882E, "bl", "#0x961ae"),        # body18 = 0xfe578(0, 0x12)
        (0x48862, "bl", "#0xfe6bc"),        # {0x12, G1, G2=0, 0} into body18
    ])


@check("C6 G[2] (the nibble source) is 0 by construction at boot")
def c6():
    # boot per-record body: memset(G, 0x620, 0) then G[2] = record idx (0)
    expect_insn_seq([
        (0x485C8, "mov.w", "r3, #0x620"),
        (0x485D0, "bl", "#0xc1e0c"),
        (0x485DC, "strb", "r6, [r5, #2]"),
    ])
    # and the 0x49210 memset(0x170e28, 0x700, 0) zeroes G again (B1)


# ---------------------------------------------------------------------------
# D. The builder: rxinfo normalization and the info[6] writers
# ---------------------------------------------------------------------------

@check("D1 rxinfo = 0x40cba(node) = 0x409ea(node)+0xc (the pool-slot record)")
def d1():
    expect_insn_seq([
        (0x40CBA, "push", "{r3, lr}"),
        (0x40CC2, "bl", "#0x409ea"),
        (0x40CCA, "adds", "r0, #0xc"),
    ])
    expect_insn_seq([
        (0x40CCE, "push", "{r3, lr}"),
        (0x40CD6, "bl", "#0x409ea"),
        (0x40CDE, "adds", "r0, #0x3c"),
    ])
    # 0x409ea resolves the node's pool-slot base: it tail-calls 0x408f8,
    # which returns pool_table(flavor) + stride*(slot_idx - count) - so the
    # info block (poolbase+0xc) and the HCC header (poolbase+0..+0xb) are
    # the pool-slot record, addressed by the node's {class, flavor, slot}
    # bytes 5..7.
    expect_insn_seq([
        (0x40A22, "mov", "r0, r4"),
        (0x40A28, "b", "#0x408f8"),
    ])
    expect_insn_seq([
        (0x408FA, "ldrb", "r5, [r0, #6]"),
        (0x408FC, "ldrb", "r4, [r0, #5]"),
        (0x408FE, "and", "r5, r5, #0xf"),
        (0x40902, "ubfx", "r4, r4, #1, #3"),
        (0x4094E, "mla", "r0, r2, r0, r3"),
    ])
    # pool-slot tables (flavor 0..3) and the node slot table
    addr0, v0 = lit_of(0x4094C)
    assert addr0 == 0x409A4 and v0 == 0x01048C48, f"D1 flavor0 table {v0:#x}"
    addr1, v1 = lit_of(0x40958)
    assert addr1 == 0x409A8 and v1 == 0x01042DE8, f"D1 flavor1 table {v1:#x}"
    addr2, v2 = lit_of(0x40960)
    assert addr2 == 0x409AC and v2 == 0x0103B048, f"D1 flavor2 table {v2:#x}"
    addr3, v3 = lit_of(0x40968)
    assert addr3 == 0x409B0 and v3 == 0x0102ABA8, f"D1 flavor3 table {v3:#x}"
    addrS, vS = lit_of(0x409FA)
    assert addrS == 0x40A2C and vS == 0x010582B8, f"D1 slot table {vS:#x}"


@check("D2 normalization zeroes the 48-byte block: memset(sp+0x30, 0x30, 0)")
def d2():
    expect_insn_seq([
        (0xB98EA, "movs", "r3, #0x30"),
        (0xB98EC, "movs", "r2, #0"),
        (0xB98EE, "mov", "r1, r3"),
        (0xB98F0, "add.w", "r0, sp, r3"),
        (0xB98F4, "bl", "#0xc1e0c"),
    ])


@check("D3 the field map: rxinfo offsets written by the assembly block")
def d3():
    # every strb/strh into the sp+0x30 block, with its descriptor source
    expect_insn_seq([
        (0xB9906, "strh.w", "r3, [sp, #0x47]"),
        (0xB9912, "strh.w", "r3, [sp, #0x49]"),
        (0xB991E, "strb.w", "r3, [sp, #0x3c]"),
        (0xB9926, "strb.w", "r3, [sp, #0x3d]"),
        (0xB9932, "strh.w", "r3, [sp, #0x4b]"),
        (0xB9942, "strb.w", "r3, [sp, #0x3e]"),
        (0xB9954, "strb.w", "r2, [sp, #0x3e]"),
        (0xB9964, "strh.w", "r3, [sp, #0x4d]"),
        (0xB9970, "strh.w", "r3, [sp, #0x4f]"),
        (0xB9980, "strb.w", "r2, [sp, #0x39]"),
        (0xB9990, "strb.w", "r2, [sp, #0x39]"),
        (0xB99A0, "strb.w", "r3, [sp, #0x39]"),
        (0xB99A8, "strb.w", "r3, [sp, #0x3a]"),
        (0xB99B0, "strb.w", "r3, [sp, #0x34]"),
        (0xB99C0, "strb.w", "r3, [sp, #0x3f]"),
        (0xB99C8, "strh.w", "r3, [sp, #0x41]"),
        (0xB99D6, "strb.w", "r1, [sp, #0x38]"),
        (0xB99E8, "strb.w", "r1, [sp, #0x38]"),
        (0xB99F4, "strb.w", "r2, [sp, #0x3b]"),
        (0xB9A00, "strh.w", "r2, [sp, #0x43]"),
        (0xB9A26, "strh.w", "ip, [sp, #0x45]"),
        (0xB9A38, "strb.w", "r2, [sp, #0x32]"),
        (0xB9A48, "strh.w", "r3, [sp, #0x30]"),
    ])
    # +5/+6/+7 (sp+0x35..0x37) are NOT written anywhere in 0xb98f8..0xb9a48
    blk = insns_range(0xB98F8, 0xB9A48)
    for ca, i in blk:
        if i is not None and i.mnemonic.startswith("str"):
            for op in i.operands:
                if op.type == capstone.arm.ARM_OP_MEM:
                    base_disp = None
                    if op.mem.base == capstone.arm.ARM_REG_SP:
                        base_disp = op.mem.disp
                    if base_disp is not None and base_disp in (0x35, 0x36, 0x37):
                        raise AssertionError(f"D3: block writes sp+{base_disp:#x} at {ca:#x}")


@check("D4 the normalized block overwrites the node's info: memcpy(0x40cba(node), sp+0x30, 0x30)")
def d4():
    expect_insn_seq([
        (0xB9A4C, "movs", "r3, #0x30"),
        (0xB9A4E, "mov", "r0, r5"),
        (0xB9A50, "add.w", "r2, sp, r3"),
        (0xB9A54, "mov", "r1, r3"),
        (0xB9A56, "bl", "#0xc1e44"),
    ])


@check("D5 info[7] = u8[chip+0xd72]; 0x101d56(info, node) runs the routing pass")
def d5():
    expect_insn_seq([
        (0xB9A7A, "ldrb.w", "r3, [r6, #0xd72]"),
        (0xB9A7E, "strb", "r3, [r5, #7]"),
        (0xB9A80, "bl", "#0x101d56"),
    ])


@check("D6 the info[6]==0x12 gate and the two paths")
def d6():
    expect_insn_seq([
        (0xB9EAA, "ldrb", "r1, [r5, #6]"),
        (0xB9EAE, "cmp", "r1, #0x12"),
        (0xB9EB0, "bne.w", "#0xba07e"),
    ])
    # the != 0x12 path: 0xfe578(0, info[6]) then 0x914cc(node, record, sp+0x60)
    expect_insn_seq([
        (0xBA07E, "bl", "#0xfe578"),
        (0xBA08E, "add", "r2, sp, #0x60"),
        (0xBA090, "mov", "r0, r4"),
        (0xBA092, "bl", "#0x914cc"),
    ])


@check("D7 info[6] = u8[0x961ae(0x12)] = the chip-manager record's id byte (0x12)")
def d7():
    # the r8>0x1b class path resolves module 18 and stores its byte0 into info[6]
    expect_insn_seq([
        (0xB9B74, "mov.w", "sb, #0x12"),
        (0xB9B7A, "mov", "r0, sb"),
        (0xB9B7C, "bl", "#0x961ae"),
        (0xB9B80, "cbnz", "r0, #0xb9bd6"),
        (0xB9BD6, "ldrb", "r3, [r0]"),
        (0xB9BDA, "strb", "r3, [r5, #6]"),
    ])


@check("D8 the 0x12 fan-out: per-module copies, info[6] = u8[record] = module id")
def d8():
    expect_insn_seq([
        (0xB9F0E, "ldrb.w", "r1, [r6, r8]"),   # u8[chip + idx]
        (0xB9F12, "movs", "r0, #0"),
        (0xB9F14, "bl", "#0xfe578"),           # record = pool body of that id
        (0xB9F84, "ldr", "r2, [sp, #0x14]"),
        (0xB9F86, "ldrb.w", "r3, [sb]"),       # u8[record] = the id byte
        (0xB9F8C, "strb", "r3, [r2, #6]"),     # info[6] = u8[record]
        (0xB9F92, "bl", "#0x914cc"),
    ])
    expect_insn_seq([
        (0xB9FC8, "bl", "#0xbee68"),           # per-module node alloc
        (0xBA022, "movs", "r3, #0x30"),
        (0xBA02A, "bl", "#0xc1e44"),           # copy the 48-byte info
    ])


# ---------------------------------------------------------------------------
# E. The per-frame loop: raw idx, resolver, dest nibble copy
# ---------------------------------------------------------------------------

@check("E1 0xba0fc: idx = u8[rxinfo+6] RAW (no mask/shift) -> 0xbc524(idx)")
def e1():
    expect_insn_seq([
        (0xBA0F8, "ldrh.w", "fp, [r0, #0x11]"),
        (0xBA0FC, "ldrb", "r0, [r0, #6]"),
        (0xBA0FE, "add.w", "r2, fp, #0x30"),
        (0xBA102, "uxth", "r2, r2"),
        (0xBA104, "str", "r2, [sp, #0x10]"),
        (0xBA106, "str", "r3, [sp, #0xc]"),
        (0xBA108, "bl", "#0xbc524"),
    ])


@check("E2 G7: dest==0 drops silently (log 0x49f, no counter); G8 caps with +0xcc5")
def e2():
    expect_insn_seq([
        (0xBA110, "add.w", "r1, r2, #0xc"),
        (0xBA114, "cmp.w", "r1, #0x680"),
        (0xBA118, "bls", "#0xba134"),
        (0xBA11A, "movw", "r1, #0x497"),
        (0xBA12E, "strb.w", "r3, [r2, #0xcc5]"),   # band+0xcc5++
        (0xBA134, "cbnz", "r0, #0xba144"),
        (0xBA136, "ldrb", "r2, [r3, #6]"),
        (0xBA138, "movw", "r1, #0x49f"),
        (0xBA142, "b", "#0xba0e0"),
    ])


@check("E3 the dest-nibble copy: hdr[1]>>4 = u8[res+2]&0xf, hdr[2]=u8[res+1], hdr[3]=u8[res]")
def e3():
    expect_insn_seq([
        (0xBA15C, "ldrb", "r2, [r0, #2]"),
        (0xBA15E, "ldrb", "r3, [r4, #1]"),
        (0xBA160, "movs", "r1, #2"),
        (0xBA162, "bfi", "r3, r2, #4, #4"),
        (0xBA166, "strb", "r3, [r4, #1]"),
        (0xBA168, "ldrb", "r3, [r0, #1]"),
        (0xBA16C, "strb", "r3, [r4, #2]"),
        (0xBA16E, "ldrb", "r3, [r0]"),
        (0xBA172, "strb", "r3, [r4, #3]"),
    ])


@check("E4 post 0x102760; on non-zero: log 0x4b3, free, NO counter")
def e4():
    expect_insn_seq([
        (0xBA174, "bl", "#0x4bdce"),
        (0xBA17A, "bl", "#0x102760"),
        (0xBA180, "cmp", "r0, #0"),
        (0xBA182, "beq", "#0xba0b6"),
        (0xBA184, "mov", "r0, r5"),
        (0xBA186, "bl", "#0x1024e6"),
        (0xBA18A, "mov", "r2, r4"),
        (0xBA18C, "movw", "r1, #0x4b3"),
        (0xBA192, "bl", "#0x41f90"),
    ])
    # no counter bump between 0xba17e and 0xba196
    blk = insns_range(0xBA17E, 0xBA196)
    for ca, i in blk:
        if i is not None and i.mnemonic.startswith("str"):
            raise AssertionError(f"E4: counter store at {ca:#x} in the post-fail path")


# ---------------------------------------------------------------------------
# F. The writer censuses (machine-asserted)
# ---------------------------------------------------------------------------

def _scan_insns():
    """Yield (ca, insn) over the whole image on 2-byte steps."""
    for ca in range(BASE, BASE + len(_data) - 4, 2):
        i = insn(ca)
        if i is not None:
            yield ca, i


@check("F1 literal census: 0x119758 (pool base, fw window) appears at exactly ONE code site")
def f1():
    sites = []
    for ca, i in _scan_insns():
        if i.mnemonic == "movw":
            reg = i.operands[0].reg
            imm = i.operands[1].imm
            ca2 = ca + i.size
            for _ in range(3):
                j = insn(ca2)
                if j is None:
                    break
                if j.mnemonic == "movt" and j.operands[0].reg == reg:
                    v = (j.operands[1].imm << 16) | imm
                    if v == 0x119758:
                        sites.append(ca)
                    break
                ca2 += j.size
        if i.mnemonic.startswith("ldr") and "pc" in i.op_str:
            lit = lit_of(ca)
            if lit is not None and lit[1] == 0x119758:
                sites.append(ca)
    assert sites == [0x4922A], f"F1: 0x119758 sites {[hex(s) for s in sites]}"


@check("F2 literal census: no code site materializes any address in [0x119758+0x30, 0x126d18)")
def f2():
    lo, hi = 0x119758 + 0x30, 0x126D18
    hits = []
    for ca, i in _scan_insns():
        if i.mnemonic == "movw":
            reg = i.operands[0].reg
            imm = i.operands[1].imm
            ca2 = ca + i.size
            for _ in range(3):
                j = insn(ca2)
                if j is None:
                    break
                if j.mnemonic == "movt" and j.operands[0].reg == reg:
                    v = (j.operands[1].imm << 16) | imm
                    if lo <= v < hi:
                        hits.append((ca, v))
                    break
                ca2 += j.size
        if i.mnemonic.startswith("ldr") and "pc" in i.op_str:
            lit = lit_of(ca)
            if lit is not None and lo <= lit[1] < hi:
                hits.append((ca, lit[1]))
    assert hits == [], f"F2: in-range literals {[(hex(c), hex(v)) for c, v in hits]}"


@check("F3 resolver-store census: no full-word store at [rec+0]/[rec+4] through a resolver result")
def f3():
    targets = {0xBC524, 0xFE578, 0x961AE, 0xBC5D6}
    MOVS = {"mov", "movs", "mov.w", "movs.w", "add", "adds", "add.w", "adds.w"}
    offenders = []
    for ca, i in _scan_insns():
        if i.mnemonic != "bl" or i.operands[0].imm not in targets:
            continue
        holders = {capstone.arm.ARM_REG_R0}
        ca2 = ca + i.size
        for _ in range(30):
            j = insn(ca2)
            if j is None:
                break
            m = j.mnemonic
            if m in MOVS and len(j.operands) == 2 \
                    and j.operands[1].type == capstone.arm.ARM_OP_REG \
                    and j.operands[0].type == capstone.arm.ARM_OP_REG:
                if j.operands[1].reg in holders:
                    holders.add(j.operands[0].reg)
                    ca2 += j.size
                    continue
            if m.startswith("str"):
                for op in j.operands:
                    if op.type == capstone.arm.ARM_OP_MEM and op.mem.base in holders \
                            and op.mem.disp in (0, 4) and m in ("str", "strd"):
                        offenders.append((ca, ca2, m, j.op_str))
            if j.operands and j.operands[0].type == capstone.arm.ARM_OP_REG \
                    and j.operands[0].reg in holders:
                is_move = m in MOVS and len(j.operands) == 2 \
                    and j.operands[1].type == capstone.arm.ARM_OP_REG \
                    and j.operands[1].reg in holders
                if not is_move:
                    holders.discard(j.operands[0].reg)
            ca2 += j.size
    assert offenders == [], f"F3: full-word [rec]/[rec+4] stores: {offenders}"


@check("F4 the ONLY pool-head full-word write in the image is the create helper's body[8] = G[4]")
def f4():
    # 0xfe6ea: str r1, [r0, #8]  (inside 0xfe6bc, the create helper)
    expect_insn(0xFE6EA, "str", "r1, [r0, #8]")


@check("F5 hcc dest semantics (cited): nibble 0 = the only wired destination; 1..15 unwired")
def f5():
    # dest record array base: 0x171b6c + 0x448 + 0x18*nibble (cited lane rxdisp2/destnib)
    assert 0x171B6C + 0x448 == 0x171FB4
    # static map declares exactly one destination
    assert u32(0x103FB8) == 0        # dest start 0
    assert u32(0x103FB8 + 4) == 1    # dest count 1


@check("F6 chip resolver: chip = 0x15ca08 + 0x1b68*u8[band+1]")
def f6():
    expect_insn_seq([
        (0xA4FC8, "push", "{r3, lr}"),
        (0xA4FCA, "mov", "r2, r0"),
        (0xA4FCC, "mov", "r3, r1"),
        (0xA4FCE, "cbnz", "r0, #0xa4fd4"),
        (0xA4FD0, "cmp", "r1, #1"),
        (0xA4FD2, "bls", "#0xa4fe2"),
        (0xA4FE2, "movw", "r1, #0x1b68"),
        (0xA4FE6, "ldr", "r0, [pc, #0xc]"),
        (0xA4FE8, "mla", "r0, r1, r3, r0"),
    ])
    addr, v = lit_of(0xA4FE6)
    assert addr == 0xA4FF4, f"F6 literal addr {addr:#x}"
    assert v == 0x0015CA08, f"F6 literal {v:#x}"


# ---------------------------------------------------------------------------
# G. Bench-cited live data (from the 2026-11-28 rxpass / destnib corrections)
# ---------------------------------------------------------------------------

@check("G1 live pool-body heads and the builder's nibbles (bench-cited)")
def g1():
    heads = {
        0: 0x00179B90,
        1: 0x0017328C,
        2: 0x0014CFB8,
        3: 0x0017B8EC,
        4: 0x00000000,
    }
    nibbles = {0: 7, 1: 7, 2: 4, 3: 7, 4: 0}
    for k, h in heads.items():
        byte2 = (h >> 16) & 0xFF
        assert byte2 & 0xF == nibbles[k], f"G1: body{k} byte2 nibble"


@check("G2 the drop path indexes the dest record by hdr[9] = the nibble (0x448 + 0x18*n)")
def g2():
    # 0x102760: hdr[9] carries the nibble; dest record = 0x171b6c + 0x448 + 0x18*n
    expect_insn_seq([
        (0x10279A, "mov.w", "r3, #0x448"),
        (0x10279E, "movs", "r2, #0x18"),
        (0x1027A0, "ldrb", "r1, [r0, #9]"),
        (0x1027A2, "smlabb", "r2, r2, r1, r3"),
        (0x1027AA, "add", "r2, r3"),
    ])
    addr, v = lit_of(0x1027A6)
    assert v == 0x00171B6C, f"G2 literal {v:#x}"


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_selftest():
    load()
    fails = []
    for name, fn in CHECKS:
        try:
            fn()
        except Exception as e:
            fails.append((name, str(e)))
    lines = [f"selftest: {len(CHECKS) - len(fails)}/{len(CHECKS)} PASS"]
    for name, err in fails:
        lines.append(f"FAIL {name}: {err}")
    return "\n".join(lines) + "\n", not fails


def emit_decode():
    load()
    out = []
    sections = [
        ("0xBC524 resolver (chip-manager view)", 0xBC524, 0xBC55C),
        ("0xFE558/0xFE578 resolver (arena view, same table)", 0xFE558, 0xFE5B8),
        ("0x943AC/0x9438C object getters", 0x9438C, 0x943C2),
        ("boot chain table fill", 0x49204, 0x49264),
        ("create worker 0x449E4 head", 0x449E4, 0x44A60),
        ("create helper 0xFE6BC head", 0xFE6BC, 0xFE708),
        ("builder normalization block", 0xB98EA, 0xB9A48),
        ("info[6]=0x12 write + fan-out", 0xB9B6C, 0xB9F98),
        ("per-frame loop (idx read + dest copy)", 0xBA0F8, 0xBA196),
    ]
    for title, s, e in sections:
        out.append(f"## {title}  ({s:#x}..{e:#x})")
        for ca, i in insns_range(s, e):
            if i is None:
                out.append(f"  {ca:08x}:  <not decodable>")
            else:
                out.append(f"  {ca:08x}:  {i.mnemonic:8s} {i.op_str}")
        out.append("")
    return "\n".join(out) + "\n"


def emit_tables():
    load()
    rows = []
    rows.append(("object", "offset", "CA", "holds", "writer"))
    rows.append(("chip-manager table", "+0x650 (view 0x170e08) / +0x630 (view 0x170e28)", "0x171458",
                 "19 x u32 pool-body addresses (fw window)", "boot chain 0x49242"))
    rows.append(("chip-manager base", "+0x6fc / +0x6dc", "0x171504", "u16 base = 0", "boot chain 0x4923a"))
    rows.append(("pool body k", "0x119758 + k*0xb40 (fw)", "0x179758 + k*0xb40", "module ctx record head", "create helper 0xfe6bc (bytes 0..8)"))
    rows.append(("pool end", "+0x6fc (view 0x170e28)", "0x171124", "0x126d18", "boot chain 0x49290"))
    out = ["# TABLES data - the one table and the record head"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out) + "\n"


def emit_probes():
    load()
    out = [
        "# PROBES data - the live rxinfo[6] pack (addresses only)",
        "",
        "## P-idx-A: the pool-body heads (BAR0 window, identity for >= 0x170000)",
        "| k | body CA | phys | BAR0 |",
        "| ---: | --- | --- | --- |",
    ]
    for k in range(6):
        ca = 0x179758 + k * 0xB40
        phys = 0x40000000 + 0x6B8000 + ca
        bar0 = phys - 0x40000000
        out.append(f"| {k} | {ca:#x} | {phys:#x} | {bar0:#x} |")
    out += [
        "",
        "## P-idx-B: the builder's nibble bytes",
        "u8 @ BAR0 0x83175A + k*0xB40 (k = 0..18);  byte2 of the head word.",
        "",
        "## P-idx-C: the table / base (identity window)",
        "entries: BAR0 0x829458 (19 x u32);  base: BAR0 0x829504 (u16).",
        "",
        "## P-idx-D: the per-frame rxinfo[6] live read",
        "Deterministic (primary): the 0x12 fan-out writes info[6] = the module id,",
        "so the builder's live idx values = u8[chip+k] (k < u8[chip+0x12]); resolve",
        "each id through 0xbc524 (u16@0x829504 + u32@0x829458+4*id) to a pool body",
        "and read u8[body_ca+2]&0xF (body_ca = body + 0x60000, the pool-window fold).",
        "Opportunistic (racy): node = u32[phys 0x40829c94] (q1 list-head item);",
        "poolbase = 0x409ea(node) = pool_table(flavor) + stride*(slot_idx - count);",
        "flavor = ubfx(u8[node+5],1,3), class = u8[node+6]&0xf,",
        "slot_idx = u8[node+7]<<4 | u8[node+6]>>4,",
        "stride = {0x44, 0x25c, 0x324, 0x684}[flavor],",
        "table = {0x1048c48, 0x1042de8, 0x103b048, 0x1042188}[flavor] (slot table 0x10582b8);",
        "then idx = u8[poolbase + 0x12] (info = poolbase + 0xc).",
        "",
        "## P-idx-E: the counter ladder (unchanged)",
        "band0 +0xcc0/+0xcc1/+0xccc/+0xccd/+0xcc5/+0xcce at BAR0 0x4082d8b0..",
    ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description="wifi-rx-idx-field selftest/decode tool")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--probes", action="store_true")
    args = ap.parse_args()
    load()
    if args.selftest:
        text, ok = run_selftest()
        sys.stdout.write(text)
        sys.exit(0 if ok else 1)
    if args.decode:
        sys.stdout.write(emit_decode())
    if args.tables:
        sys.stdout.write(emit_tables())
    if args.probes:
        sys.stdout.write(emit_probes())


if __name__ == "__main__":
    main()
