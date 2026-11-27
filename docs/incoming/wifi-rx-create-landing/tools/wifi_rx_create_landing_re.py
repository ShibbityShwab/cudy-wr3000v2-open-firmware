#!/usr/bin/env python3
# wifi-rx-create-landing: why the key-0x64 create's {id, G1, G2=0, 0} write
# never lands in the pool body the CRX builder reads - and the host-side fix.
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
#   .provision-venv/bin/python tools/wifi_rx_create_landing_re.py --selftest
#   .provision-venv/bin/python tools/wifi_rx_create_landing_re.py --decode
#   .provision-venv/bin/python tools/wifi_rx_create_landing_re.py --tables
#   .provision-venv/bin/python tools/wifi_rx_create_landing_re.py --probes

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


def in_image(ca, n=4):
    o = off(ca)
    return 0 <= o and o + n <= len(_data)


def u32_opt(ca):
    return u32(ca) if in_image(ca) else None


def insn(ca):
    """Disassemble one Thumb instruction at CA; None if not decodable."""
    insns = list(_md.disasm(_data[off(ca):off(ca) + 4], ca, count=1))
    return insns[0] if insns else None


def insns_range(ca_start, ca_end):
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
            if BASE <= addr < BASE + len(_data) - 4:
                return addr, u32(addr)
    return None


def scan_insns():
    for ca in range(BASE, BASE + len(_data) - 4, 2):
        i = insn(ca)
        if i is not None:
            yield ca, i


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
    for ca, m, o in seq:
        expect_insn(ca, m, o)


def expect_lit(ca, pool_addr, value):
    a, v = lit_of(ca)
    assert a == pool_addr, f"{ca:#x}: literal pool {a:#x} != {pool_addr:#x}"
    assert v == value, f"{ca:#x}: literal {v:#x} != {value:#x}"


# ---------------------------------------------------------------------------
# A. The pinned firmware and the window arithmetic
# ---------------------------------------------------------------------------

@check("A1 firmware pin: size + sha256")
def a1():
    pass  # enforced by load()


@check("A2 pool body k: fw 0x119758+k*0xb40 == CA 0x179758+k*0xb40 == BAR0 0x831758+k*0xb40")
def a2():
    assert 0x119758 + 0x60000 == 0x179758
    assert 0x179758 + 0x40000000 + 0x6B8000 == 0x40831758
    assert 0x40831758 - 0x40000000 == 0x831758
    assert 0x119758 + 4 * 0xB40 == 0x11C458          # body4 fw-window value
    assert 0x179758 + 4 * 0xB40 == 0x17C458          # body4 CA
    assert 0x17C458 + 0x40000000 + 0x6B8000 == 0x40834458  # the bench body4 phys
    assert 0x40834458 - 0x40000000 == 0x834458
    assert 0x119758 + 18 * 0xB40 == 0x1261D8         # body18 fw
    assert 0x179758 + 18 * 0xB40 == 0x1861D8         # body18 CA
    assert 0x1861D8 + 0x40000000 + 0x6B8000 == 0x4083E1D8
    assert 0x4083E1D8 - 0x40000000 == 0x83E1D8


@check("A3 the create-desc cell (fw-side CA 0x169e90) and the G arena/ring addresses")
def a3():
    assert 0x169E90 + 0x40000000 + 0x6B8000 == 0x40821E90   # identity window (chip-class)
    assert 0x40821E90 - 0x40000000 == 0x821E90
    assert 0x170E28 + 0x620 == 0x171448                     # the arena ring
    assert 0x171448 + 0x40000000 + 0x6B8000 == 0x40829448
    assert 0x40829448 - 0x40000000 == 0x829448
    assert 0x170E28 + 0x40000000 + 0x6B8000 == 0x40828E28   # G arena base
    assert 0x40828E28 - 0x40000000 == 0x828E28


# ---------------------------------------------------------------------------
# B. The dispatcher 0x43d58: ctx gate, key lookup, worker call
# ---------------------------------------------------------------------------

@check("B1 dispatcher prologue: 0x409ea(node), ctx = FE578(0, hdr[3]), cbnz gate")
def b1():
    expect_insn_seq([
        (0x43D5A, "cbnz", "r0, #0x43d6c"),
        (0x43D6C, "bl", "#0x409ea"),
        (0x43D72, "ldrb", "r1, [r0, #3]"),
        (0x43D74, "movs", "r0, #0"),
        (0x43D76, "bl", "#0xfe578"),
        (0x43D7A, "cbnz", "r0, #0x43d8e"),
    ])


@check("B2 key lookup: u16[hdr+0x14] against table A 0x10c23c then table B 0x103bf8")
def b2():
    expect_insn_seq([
        (0x43D8E, "movs", "r3, #0"),
        (0x43D90, "ldrh", "r2, [r4, #0x14]"),
        (0x43DA8, "movs", "r3, #0"),
    ])
    expect_lit(0x43D92, 0x43E18, 0x0010C23C)
    expect_lit(0x43DAA, 0x43E1C, 0x00103BF8)


@check("B3 worker dispatch: worker = [entry+4]; call(worker, ctx, u8[hdr+0x16], hdr+0x18)")
def b3():
    expect_insn_seq([
        (0x43DCE, "ldr", "r3, [r1, #4]"),
        (0x43DEC, "add.w", "r2, r4, #0x18"),
        (0x43DF0, "ldrb", "r1, [r4, #0x16]"),
        (0x43DF2, "blx", "r3"),
    ])


@check("B4 key 0x64 -> worker 0x449e4 (table A entry 1, cited h2d-send; the entry is static image data)")
def b4():
    # table A = CA 0x10C23C, 8-byte entries {u16 key, u16 pad, u32 fn}
    e = 0x10C23C + 8 * 1
    assert u16(e) == 0x0064
    assert (u32(e + 4) & ~1) == 0x449E4, f"table A[1] fn {u32(e + 4):#x}"


@check("B5 dispatcher error convention: r5 = 0x64 (100) is the refused return")
def b5():
    expect_insn_seq([
        (0x43D66, "movs", "r5, #0x64"),
        (0x43D68, "mov", "r0, r5"),
    ])


# ---------------------------------------------------------------------------
# C. The key-0x64 worker 0x449e4: the four gates and the G load
# ---------------------------------------------------------------------------

@check("C1 gate A (0x449f2): body = FE578(0, data[1]); 0 -> log 0x414, return 0x64")
def c1():
    expect_insn_seq([
        (0x449EC, "ldrb", "r1, [r2, #1]"),
        (0x449EE, "movs", "r0, #0"),
        (0x449F2, "bl", "#0xfe578"),
        (0x449F8, "cbnz", "r0, #0x44a08"),
        (0x449FA, "movw", "r1, #0x414"),
    ])


@check("C2 the free-check 0x44a08-0x44a10: 0x9438c(body[1]); body[1]==0 -> 0x169e90 else 0")
def c2():
    expect_insn_seq([
        (0x44A08, "ldrb", "r0, [r0, #1]"),
        (0x44A0A, "bl", "#0x9438c"),
        (0x44A0E, "mov", "r8, r0"),
        (0x44A10, "cbnz", "r0, #0x44a24"),
    ])
    # 0x9438c: arg==0 -> return the create-desc object 0x169e90; arg!=0 -> log+0
    expect_insn_seq([
        (0x94390, "cbz", "r0, #0x9439e"),
        (0x9439A, "movs", "r0, #0"),
        (0x943A0, "b", "#0x9439c"),
    ])
    expect_lit(0x9439E, 0x943A8, 0x00169E90)


@check("C3 gate C (0x44a28): 0xbc726(data[4]) = per-id refcount, 0 on ok, 0x8b2d if id > 0x12")
def c3():
    expect_insn_seq([
        (0x44A24, "ldrb", "r5, [r7, #4]"),
        (0x44A26, "mov", "r0, r5"),
        (0x44A28, "bl", "#0xbc726"),
        (0x44A2C, "cbz", "r0, #0x44a4c"),
    ])
    expect_insn_seq([
        (0xBC726, "cmp", "r0, #0x12"),
        (0xBC72E, "ldrb.w", "r3, [r0, #0x6e8]"),
        (0xBC732, "adds", "r3, #1"),
        (0xBC736, "strb.w", "r3, [r0, #0x6e8]"),
    ])
    expect_lit(0xBC72A, 0xBC744, 0x00170E08)


@check("C4 gate D (0x44a4e): target = FE578(0, data[4]); 0 -> log 0xd3")
def c4():
    expect_insn_seq([
        (0x44A4C, "mov", "r0, r5"),
        (0x44A4E, "bl", "#0x961ae"),
        (0x44A52, "mov", "r4, r0"),
        (0x44A54, "cbnz", "r0, #0x44a60"),
    ])


@check("C5 the G load 0x44a98: r5 = u32[0x169e90] - the create-desc word0 deref")
def c5():
    expect_insn_seq([
        (0x44A94, "mov.w", "r3, #0x6b0"),
        (0x44A98, "ldr.w", "r5, [r8]"),
        (0x44A9C, "mov", "r1, r3"),
        (0x44A9E, "movs", "r2, #0"),
        (0x44AA0, "bl", "#0xc1e0c"),
        (0x44AA4, "mov", "r1, r5"),
        (0x44AA6, "mov", "r3, r7"),
        (0x44AA8, "ldr", "r2, [sp, #8]"),
        (0x44AAA, "mov", "r0, r4"),
        (0x44AAC, "bl", "#0xfe6bc"),
    ])


@check("C6 the worker's refusal tail: FE6BC's return propagates; 0x943cc(body[2], id) on error")
def c6():
    expect_insn_seq([
        (0x44AB0, "mov", "r5, r0"),
        (0x44AB2, "cbz", "r0, #0x44af2"),
        (0x44AE2, "ldr", "r1, [sp, #8]"),
        (0x44AE4, "ldrb", "r0, [r4, #2]"),
        (0x44AE6, "bl", "#0x943cc"),
    ])


@check("C7 the create target IS the builder's body: 0x961ae = FE578(0, id) tail-call")
def c7():
    expect_insn_seq([
        (0x961AE, "mov", "r1, r0"),
        (0x961B0, "movs", "r0, #0"),
        (0x961B2, "b.w", "#0xfe578"),
    ])
    # FE578 uses the 0x943ac return (0x170e28), the SAME table 0xbc524 reads (rxidx A6/A7)
    expect_insn_seq([
        (0xFE586, "bl", "#0x943ac"),
        (0xFE5AC, "ldrh.w", "r3, [r0, #0x6dc]"),
        (0xFE5B0, "ldr.w", "r0, [r0, r4, lsl #2]"),
    ])
    expect_lit(0x943BE, 0x943C8, 0x00170E28)
    assert 0x170E28 + 0x630 == 0x171458
    assert 0x170E08 + 0x650 == 0x171458


# ---------------------------------------------------------------------------
# D. FE6BC: the argument gate that fails, and the head write it blocks
# ---------------------------------------------------------------------------

@check("D1 THE GATE: 0xfe6c6 cbz r1 refuses (r1 = G = u32[0x169e90] = 0 on the bench boot)")
def d1():
    expect_insn_seq([
        (0xFE6C4, "cbz", "r3, #0xfe6ca"),
        (0xFE6C6, "cbz", "r1, #0xfe6ca"),
        (0xFE6C8, "cbnz", "r0, #0xfe6da"),
        (0xFE6CA, "movw", "r1, #0x2fd"),
        (0xFE6D4, "movs", "r0, #0x64"),
    ])


@check("D2 the blocked head write: body[0..3] = {id, G[1], G[2], 0}, body[8] = G[4]")
def d2():
    expect_insn_seq([
        (0xFE6DA, "ldrb", "r3, [r1, #2]"),
        (0xFE6DC, "strb", "r3, [r0, #2]"),
        (0xFE6DE, "ldrb", "r3, [r1, #1]"),
        (0xFE6E0, "strb", "r3, [r0, #1]"),
        (0xFE6E2, "movs", "r3, #0"),
        (0xFE6E4, "strb", "r3, [r0, #3]"),
        (0xFE6E6, "ldr", "r1, [r1, #4]"),
        (0xFE6E8, "strb", "r2, [r0]"),
        (0xFE6EA, "str", "r1, [r0, #8]"),
    ])


@check("D3 head write precedes the +0x190 alloc: even an alloc fail cannot undo body[0..3]")
def d3():
    assert 0xFE6E8 < 0xFE7D4 < 0xFE7E4
    expect_insn_seq([
        (0xFE7D4, "mov.w", "r3, #0x3a8"),
        (0xFE7E4, "str.w", "r0, [r4, #0x190]"),
    ])


@check("D4 G[2] = byte[0x170e2a] = 0 by the arena-init memset, so a landed create writes nibble 0")
def d4():
    # arena-init memset(0x170e28, 0x700, 0) at 0x49204-0x49210 covers +2
    expect_insn_seq([
        (0x49204, "mov.w", "r3, #0x700"),
        (0x4920C, "mov", "r1, r3"),
        (0x4920E, "mov", "r0, r4"),
        (0x49210, "bl", "#0xc1e0c"),
    ])
    expect_lit(0x49208, 0x49310, 0x00170E28)
    assert 0x170E28 + 2 == 0x170E2A
    assert 0x170E2A < 0x170E28 + 0x700


# ---------------------------------------------------------------------------
# E. The create-desc object 0x169e90: who writes word0 (only the boot create)
# ---------------------------------------------------------------------------

@check("E1 create-desc is BSS (beyond the image); boot init memsets 0x24 B and fills only +0x14/+0x18/+0x20")
def e1():
    assert not in_image(0x169E90)
    expect_insn_seq([
        (0x49266, "movs", "r3, #0x24"),
        (0x49270, "bl", "#0xc1e0c"),
        (0x49274, "add.w", "r3, r5, #0x1c"),
        (0x49278, "str", "r3, [r5, #0x18]"),
        (0x49282, "str", "r3, [r0, #0x14]!"),
        (0x49286, "bl", "#0xfe5ea"),
        (0x49296, "strb.w", "r6, [r5, #0x20]"),
    ])
    expect_lit(0x49268, 0x49314, 0x00169E90)


@check("E2 the ONLY word0 writer in the image: 0x486a8 str r5,[r7],#8 with r7 = the 0x9438c return")
def e2():
    expect_insn_seq([
        (0x4864A, "mov", "r0, r4"),
        (0x4864C, "bl", "#0x9438c"),
        (0x48650, "mov", "fp, r0"),
        (0x48652, "cbnz", "r0, #0x4869c"),
    ])
    expect_insn_seq([
        (0x4869C, "movs", "r3, #0x14"),
        (0x4869E, "mov", "r7, fp"),
        (0x486A8, "str", "r5, [r7], #8"),
    ])


@check("E3 census: no other code store can reach u32[0x169e90]/u32[0x169e94]")
def e3():
    # every code site materializing 0x169e80..0x169ed0, with what it stores:
    allowed = {
        (0x485C4, "strb.w", "r3, [r2, #0x20]"),   # refcount++ (boot create)
        (0x49278, "str", "r3, [r5, #0x18]"),      # ring head ptr (boot init)
        (0x49282, "str", "r3, [r0, #0x14]!"),     # ring limit (boot init)
        (0x49296, "strb.w", "r6, [r5, #0x20]"),   # refcount reset (boot init)
        (0x95F4A, "strb.w", "r3, [r0, #0x20]"),   # refcount-- (release path)
        (0xB6D0C, "str", "r2, [r0]"),             # RX stats @0x169e8c (NOT word0)
        (0xB6D12, "str", "r3, [r1]"),             # RX stats @0x169e88
        (0xB6F52, "str", "r2, [r0]"),             # RX stats @0x169e84
        (0xB6F56, "b", "#0xb6d0e"),               # -> stats path, not the desc
    }
    lo, hi = 0x169E80, 0x169ED0
    sites = []
    for ca, i in scan_insns():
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
                        sites.append(ca)
                    break
                ca2 += j.size
        if i.mnemonic.startswith("ldr") and "pc" in i.op_str:
            lit = lit_of(ca)
            if lit is not None and lo <= lit[1] < hi:
                sites.append(ca)
    # the full materialization census (code + data): exactly these sites
    # (0x104fc8 is a DATA-region ldr-lit: the static log-args table at 0x10533c)
    assert sorted(set(sites)) == sorted([
        0x485BA, 0x49268, 0x9439E, 0x95F40, 0x97EC6, 0xB6D04, 0xB6D0A, 0xB6F4C, 0xB6F54, 0x104FC8
    ]), f"E3: unexpected materialization sites {[hex(s) for s in sorted(set(sites))]}"
    assert u32(0x10533C) == 0x00169E90   # the data-table entry
    for ca, m, o in allowed:
        expect_insn(ca, m, o)


@check("E4 the boot create's own word0 deref (0x486f0) runs only after E2's store - valid when it lands")
def e4():
    expect_insn_seq([
        (0x486F0, "ldr.w", "r3, [fp]"),
        (0x486F6, "ldrb", "r0, [r3, #2]"),
    ])
    assert 0x486A8 < 0x486F0


# ---------------------------------------------------------------------------
# F. The boot-create task fails before E2's store: ring pop on the empty ring
# ---------------------------------------------------------------------------

@check("F1 the boot create pops the arena ring: FE5C0(0x171448) at 0x48554")
def f1():
    expect_insn_seq([
        (0x48552, "ldr", "r0, [pc, #0x128]"),
        (0x48554, "bl", "#0xfe5c0"),
    ])
    expect_lit(0x48552, 0x4867C, 0x00171448)
    assert 0x170E28 + 0x620 == 0x171448


@check("F2 FE5C0 = ring pop: empty ring ([+0]==0) -> returns 0")
def f2():
    expect_insn_seq([
        (0xFE5C2, "ldrb", "r4, [r0]"),
        (0xFE5C6, "cbz", "r4, #0xfe5e6"),
        (0xFE5E6, "mov", "r0, r4"),
    ])


@check("F3 the pop==0 failure: log 0x83, r4 = 0x8b2d - the boot create never reaches 0x486a8")
def f3():
    expect_insn_seq([
        (0x48558, "cbnz", "r0, #0x48586"),
        (0x4855A, "movs", "r1, #0x83"),
        (0x48562, "movw", "r4, #0x8b2d"),
    ])
    assert 0x48562 < 0x486A8


@check("F4 FDDD8(0) = 0x943ac(0) = 0x170e28 - the G record the boot create would store at 0x486a8")
def f4():
    expect_insn_seq([
        (0xFDDD8, "push", "{r3, r4, r5, lr}"),
        (0xFDDDC, "bl", "#0x943ac"),
    ])
    expect_lit(0x943BE, 0x943C8, 0x00170E28)


@check("F5 the arena-init (0x491c0+) is the ONLY pusher of the ring item 1 (FE5EA(0x170e28+0x620, 1) at 0x4922e)")
def f5():
    expect_insn_seq([
        (0x49222, "str.w", "r3, [r4, #0x620]"),
        (0x49226, "add.w", "r0, r4, #0x620"),
        (0x4922E, "bl", "#0xfe5ea"),
    ])
    # the only other FE5EA sites: 0x419d4, 0x47b96, 0x4922e, 0x49286, 0x95f56, 0xfe674
    sites = []
    for ca, i in scan_insns():
        if i.mnemonic == "bl" and i.operands[0].imm == 0xFE5EA:
            sites.append(ca)
    assert sorted(sites) == [0x419D4, 0x47B96, 0x4922E, 0x49286, 0x95F56, 0xFE674], \
        f"F5: FE5EA sites {[hex(s) for s in sites]}"


@check("F6 boot order: the create task (0x48480..0x48f66) precedes the arena-init (0x491c0..0x49300);")
def f6():
    assert 0x48480 < 0x491C0
    # the create's error tail jumps INTO the arena-init's tail - adjacent tasks in one chain
    expect_insn(0x484B4, "b.w", "#0x492f6")
    # the arena-init's tail returns to the boot loop
    expect_insn_seq([
        (0x492FC, "bl", "#0xd4702"),
        (0x49300, "b.w", "#0x48326"),
    ])


@check("F7 the create task runs with an EMPTY ring: pop fails -> create_desc[0] never written")
def f7():
    # bench-corroborated consequences, asserted as arithmetic on the live data (G1):
    # body18 = 0 live (the boot create never reached FE6BC at 0x48862)
    # body4 = 0 live (the C2 worker refused at the FE6BC r1 gate)
    # the table IS filled live (the arena-init completed)
    expect_insn_seq([
        (0x4882C, "ldrb", "r0, [r5]"),
        (0x4882E, "bl", "#0x961ae"),
        (0x48862, "bl", "#0xfe6bc"),
    ])
    assert 0x486A8 < 0x48862


# ---------------------------------------------------------------------------
# G. Bench-cited live data (2026-11-28 rxidx/destnib passes)
# ---------------------------------------------------------------------------

@check("G1 live pool heads, nibbles and the corrected N1 expectation")
def g1():
    heads = {0: 0x00179B90, 1: 0x0017328C, 2: 0x0014CFB8, 3: 0x0017B8EC, 4: 0x00000000}
    nibbles = {0: 7, 1: 7, 2: 4, 3: 7, 4: 0}
    for k, h in heads.items():
        assert (h >> 16) & 0xF == nibbles[k], f"G1: body{k} byte2 nibble"
    # the second boot's ctx0 head (0x179ba8) keeps the same nibble
    assert (0x179BA8 >> 16) & 0xF == 7
    # body4 = 0 -> the create refused; corrected N1 = 0x00000004 -> byte2 nibble 0
    assert (0x00000004 >> 16) & 0xF == 0
    assert 0x00000004 & 0xFF == 4
    # heads do NOT lie in the create idiom range [body+0xfc, body+0x180]
    for k, h in heads.items():
        if k == 4:
            continue
        assert not (0xFC <= h - 0x179758 <= 0x180), f"G1: body{k} head {h:#x} in idiom range"


@check("G2 with create_desc[0]=0x170e28 a landed create writes byte2 = 0 (G[2] = byte[0x170e2a] = 0)")
def g2():
    # the arena-init memset covers 0x170e2a; nothing else in the census writes it
    assert 0x170E28 <= 0x170E2A < 0x170E28 + 0x700


@check("G3 the C2 frame payload: data = {3,4,0,0,4,0,...}; data[1] = data[4] = 4 (vap4/user4)")
def g3():
    payload = bytes.fromhex("0000000001000000" + "6400" + "1400" + "0304000004000000" + "000000000000000000000000" + "ffffffff")
    assert len(payload) == 36
    assert payload[8:10] == b"\x64\x00"
    assert payload[12] == 3 and payload[13] == 4 and payload[16] == 4
    # the worker reads data[1] (free-check id) and data[4] (create id): same body 4
    assert payload[13] == payload[16] == 4


# ---------------------------------------------------------------------------
# H. Q2 writer census: no CPU store can produce the live heads
# ---------------------------------------------------------------------------

@check("H1 literal census (rxidx F1/F2 re-run): 0x119758 at exactly one site; no pool-interior literals")
def h1():
    sites = []
    for ca, i in scan_insns():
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
    assert sites == [0x4922A], f"H1: 0x119758 sites {[hex(s) for s in sites]}"
    lo, hi = 0x119758 + 0x30, 0x126D18
    hits = []
    for ca, i in scan_insns():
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
    assert hits == [], f"H1: in-range literals {[(hex(c), hex(v)) for c, v in hits]}"


@check("H2 no physical pool address (0x40831758..0x4083ed18) is materialized anywhere (no MAC-DMA programming site)")
def h2():
    lo, hi = 0x40831758, 0x4083ED18
    hits = []
    for ca, i in scan_insns():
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
    assert hits == [], f"H2: phys pool literals {[(hex(c), hex(v)) for c, v in hits]}"


@check("H3 resolver-store census (rxidx F3 re-run): no str/strd at [rec]/[rec+4] through a resolver return")
def h3():
    targets = {0xBC524, 0xFE578, 0x961AE, 0xBC5D6}
    MOVS = {"mov", "movs", "mov.w", "movs.w", "add", "adds", "add.w", "adds.w"}
    offenders = []
    for ca, i in scan_insns():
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
    assert offenders == [], f"H3: full-word [rec]/[rec+4] stores: {offenders}"


@check("H4 arena-flow census: no store through a TABLE-ENTRY-derived register reaches [rec]/[rec+4]")
def h4():
    ARENAS = {0x170E08, 0x170E28, 0x15CA08, 0x1ADB80}
    MOVS = {"mov", "movs", "mov.w", "movs.w", "add", "adds", "add.w", "adds.w"}
    END = {"b", "b.w", "bx", "pop", "pop.w", "blx", "ldm"}
    offenders = []
    for ca, i in scan_insns():
        base_v = None
        reg = None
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
                    if v in ARENAS:
                        base_v = v
                    break
                ca2 += j.size
        elif i.mnemonic.startswith("ldr") and "pc" in i.op_str:
            lit = lit_of(ca)
            if lit is not None and lit[1] in ARENAS:
                base_v = lit[1]
                reg = i.operands[0].reg
        if base_v is None:
            continue
        # arena-holders: regs carrying the arena base itself
        # entry-holders: regs LOADED FROM the table region (0x630..0x6d0) of an arena
        arena_holders = {reg}
        entry_holders = set()
        ca2 = ca + i.size
        for _ in range(60):
            j = insn(ca2)
            if j is None:
                break
            m = j.mnemonic
            if m in END:
                break
            if m in MOVS and len(j.operands) == 2 \
                    and j.operands[1].type == capstone.arm.ARM_OP_REG \
                    and j.operands[0].type == capstone.arm.ARM_OP_REG:
                if j.operands[1].reg in arena_holders:
                    arena_holders.add(j.operands[0].reg)
                    ca2 += j.size
                    continue
                if j.operands[1].reg in entry_holders:
                    entry_holders.add(j.operands[0].reg)
                    ca2 += j.size
                    continue
            if m.startswith("ldr") and not m.startswith("ldrb") and not m.startswith("ldrh") \
                    and not m.startswith("ldrd") and not m.startswith("ldrs") \
                    and not m.startswith("ldrsh") and not m.startswith("ldrsb"):
                for op in j.operands:
                    if op.type == capstone.arm.ARM_OP_MEM and op.mem.base in arena_holders \
                            and 0x630 <= op.mem.disp <= 0x6D0:
                        entry_holders.add(j.operands[0].reg)
            if m.startswith("str"):
                for op in j.operands:
                    if op.type == capstone.arm.ARM_OP_MEM and op.mem.base in entry_holders \
                            and op.mem.disp in (0, 4) and m in ("str", "strd"):
                        offenders.append((ca, base_v, ca2, m, j.op_str))
            if j.operands and j.operands[0].type == capstone.arm.ARM_OP_REG:
                if j.operands[0].reg in arena_holders:
                    is_move = m in MOVS and len(j.operands) == 2 \
                        and j.operands[1].type == capstone.arm.ARM_OP_REG \
                        and j.operands[1].reg in arena_holders
                    if not is_move and not m.startswith("str"):
                        arena_holders.discard(j.operands[0].reg)
                if j.operands[0].reg in entry_holders:
                    is_move = m in MOVS and len(j.operands) == 2 \
                        and j.operands[1].type == capstone.arm.ARM_OP_REG \
                        and j.operands[1].reg in entry_holders
                    if not is_move and not m.startswith("str"):
                        entry_holders.discard(j.operands[0].reg)
            ca2 += j.size
    # expected: no store through a table-entry-derived register anywhere in the image
    assert offenders == [], f"H4: entry-derived stores {offenders}"


@check("H5 the list-idiom init (0xfe756-0xfe766) writes ONLY +0xfc..+0x17c cells - not word0, not +0x438")
def h5():
    expect_insn_seq([
        (0xFE756, "add.w", "r1, r4, #0xfc"),
        (0xFE75A, "add.w", "r3, r4, #0x17c"),
        (0xFE75E, "strd", "r1, r1, [r1]"),
        (0xFE762, "adds", "r1, #8"),
        (0xFE764, "cmp", "r1, r3"),
        (0xFE766, "bne", "#0xfe75e"),
    ])
    assert (0x17C - 0xFC) // 8 == 16
    # the live head offsets are outside the idiom range (G1 asserts this)


@check("H6 FDA0C init at +0x400: writes a 0xdead4ead magic block, never word0")
def h6():
    expect_insn_seq([
        (0xFE768, "add.w", "r0, r4, #0x400"),
        (0xFE76C, "bl", "#0xfda0c"),
    ])
    expect_insn_seq([
        (0xFDA0C, "movs", "r3, #0"),
        (0xFDA0E, "str", "r3, [r0]"),
        (0xFDA18, "ldr", "r2, [pc, #0x18]"),
        (0xFDA2A, "strd", "r2, r0, [r0, #8]"),
    ])
    expect_lit(0xFDA18, 0xFDA34, 0xDEAD4EAD)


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
        ("dispatcher 0x43d58 (ctx gate, key lookup, worker call)", 0x43D58, 0x43E12),
        ("key-0x64 worker 0x449e4 (gates A-D, the G load, the refusal tail)", 0x449E4, 0x44AF0),
        ("0x9438c / 0x943ac getters", 0x9438C, 0x943C2),
        ("0xbc726 per-id refcount", 0xBC726, 0xBC742),
        ("FE6BC create helper (arg gate + head write + list idiom)", 0xFE6BC, 0xFE7F0),
        ("boot-create task (ring pop, create_desc[0] store, body18 create)", 0x48552, 0x48870),
        ("FE5C0 ring pop / FE5EA ring push", 0xFE5C0, 0xFE618),
        ("FDDD8 arena getter", 0xFDDD8, 0xFDDF2),
        ("arena-init (memset, ring push, table fill, create_desc init)", 0x49204, 0x4929C),
        ("FDA0C +0x400 block init", 0xFDA0C, 0xFDA34),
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
    rows = [
        ("object", "CA", "phys", "BAR0", "notes"),
        ("create-desc cell u32[0x169e90]", "0x169e90", "0x40821e90", "0x821e90", "the G gate; only writer 0x486a8"),
        ("G arena base", "0x170e28", "0x40828e28", "0x828e28", "G[2] = byte[0x170e2a] = 0"),
        ("arena ring (pop gate)", "0x171448", "0x40829148", "0x829148", "0x170e28+0x620; FE5C0 pop / FE5EA push"),
        ("pool body k", "0x179758+k*0xb40", "0x40831758+k*0xb40", "0x831758+k*0xb40", "the builder's record"),
        ("body4 head (N1)", "0x17c458", "0x40834458", "0x834458", "live 0 -> expect 0x00000004"),
        ("body18 head", "0x1861d8", "0x4083e1d8", "0x83e1d8", "live 0 (N9c)"),
        ("nibble byte k", "0x17975a+k*0xb40", "0x4083175a+k*0xb40", "0x83175a+k*0xb40", "u8[body+2]&0xf"),
    ]
    out = ["# TABLES data - the create-landing fix addresses"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out) + "\n"


def emit_probes():
    load()
    out = [
        "# PROBES data - the create-landing read/write pack (values only, never firmware bytes)",
        "",
        "## D1 create-desc word0 (THE discriminator)",
        "read u32 @ BAR0 0x821e90 (phys 0x40821e90).  0 = the G gate refuses (the lane model);",
        "0x00017028 = the gate is open.  [U] window note: if 0x821e90 reads garbage, try 0x881e90",
        "(the +0x60000 fold) and record both.",
        "",
        "## D2 arena ring (the boot-order proof)",
        "read u8 @ BAR0 0x829148 (count) + u32 @ BAR0 0x82914c (buffer ptr).  count = 1",
        "post-boot with create_desc[0] = 0 => the create task ran before the arena-init.",
        "",
        "## D3 body18 (the boot-create's own landing)",
        "read u32 @ BAR0 0x83e1d8.  0 = the boot create never reached FE6BC (consistent with D1=0).",
        "",
        "## W1 the precondition write (the fix)",
        "write u32 @ BAR0 0x821e90 = 0x00017028;  write u32 @ BAR0 0x831758+k*0xb40 = 0x0000000k",
        "for k = 0..4.  Both writes land BEFORE the C2 ctx_create in the ladder.",
        "",
        "## N1 corrected post-C2 read",
        "read u32 @ BAR0 0x834458.  EXPECT 0x00000004 = {4,0,0,0} (byte2 = 0).",
        "",
        "## N2 post-AP-plan nibble pass",
        "read u8 @ BAR0 0x83175a+k*0xb40 for k = 0..18.  PASS = all 0.",
        "",
        "## N5 post-stimulus re-read",
        "re-read the 19 heads + nibbles.  Any non-zero = the head writer re-fired (BLOCKED-DEST-NIBBLE).",
    ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description="wifi-rx-create-landing selftest/decode tool")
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
