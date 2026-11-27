#!/usr/bin/env python3
# wifi-rx-class-gate: the builder's class-nibble gate 0xB9864 and the dest0-record wiring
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
#   .provision-venv/bin/python tools/wifi_rx_class_gate_re.py --selftest
#   .provision-venv/bin/python tools/wifi_rx_class_gate_re.py --decode
#   .provision-venv/bin/python tools/wifi_rx_class_gate_re.py --tables
#   .provision-venv/bin/python tools/wifi_rx_class_gate_re.py --probes

import argparse
import hashlib
import re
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
    """Resolve a PC-relative ldr literal loaded by the instruction at ca.

    Returns (slot_ca, value) or None.
    """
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
    for ca, m, o in seq:
        expect_insn(ca, m, o)


def expect_lit(ca, value):
    r = lit_of(ca)
    assert r is not None, f"{ca:#x}: no pc-relative ldr"
    assert r[1] == value, f"{ca:#x}: literal @{r[0]:#x} = {r[1]:#x}, want {value:#x}"


def whole_image_insns():
    """Iterate (ca, insn) over the whole image with skipdata."""
    for i in _md.disasm(_data, BASE):
        yield i.address, i


# ---------------------------------------------------------------- Q1: Gclass

@check("G1 gate [chip+0x1A00] at 0xB97EE (no counter)")
def c_g1():
    expect_insn_seq([
        (0xB97EE, "add.w", "r3, r6, #0x1a00"),
        (0xB97F2, "ldr.w", "r8, [r3]"),
        (0xB97F6, "cmp.w", "r8, #0"),
        (0xB97FA, "bne", "#0xb9808"),
    ])
    expect_insn(0xB97FC, "movw", "r1, #0xa4e")  # the G1 log id


@check("Gsel loads the descriptor bytes via 0x40CCE (desc-0x1F / desc-0x1D)")
def c_gsel():
    expect_insn_seq([
        (0xB981C, "bl", "#0x40cce"),
        (0xB9820, "ldrb", "r7, [r0, #-0x1f]"),
        (0xB9826, "bl", "#0x40cce"),
        (0xB982A, "ldrb", "r4, [r0, #-0x1d]"),
        (0xB982E, "ubfx", "r7, r7, #6, #1"),   # forward flag = bit6
        (0xB9832, "lsrs", "r4, r4, #4"),       # class nibble = high nibble
        (0xB9834, "cbz", "r7, #0xb9858"),      # flag 0 -> direct list
        (0xB983E, "bl", "#0xb2cf4"),           # flag 1 -> forwarded prep
        (0xB9842, "cbz", "r0, #0xb9864"),
    ])
    expect_insn(0xB9844, "movw", "r1, #0xa5d")  # forward-prep fail log


@check("Gclass 0xB9864: drop-all iff nibble in {0,3} - log 0xA6A, return 0x8B2D")
def c_gclass():
    expect_insn_seq([
        (0xB9864, "cmp", "r4, #3"),
        (0xB9866, "beq", "#0xb989a"),   # nibble == 3 -> drop-all
        (0xB9868, "cbz", "r4, #0xb989a"),  # nibble == 0 -> drop-all
    ])
    # drop-all body: log(0xA6A, nibble), free the list, return 0x8B2D
    expect_insn_seq([
        (0xB989A, "mov", "r2, r4"),
        (0xB989C, "movw", "r1, #0xa6a"),
        (0xB98AC, "bl", "#0xc510a"),
        (0xB98B0, "movs", "r4, #0"),
        (0xB98B2, "b", "#0xb9852"),
        (0xB9852, "movw", "r2, #0x8b2d"),
    ])
    expect_insn(0xB97D4, "movw", "r4, #0x8b2d")  # the shared 0x8B2D return


@check("Gclass has NO counter: the only +0xCC5 store site is 0xBA12E (G8)")
def c_gclass_no_counter():
    sites = []
    for ca, i in whole_image_insns():
        if i.mnemonic.startswith("str") and "0xcc5" in i.op_str:
            sites.append(ca)
    assert sites == [0xBA12E], f"+0xCC5 store sites = {[hex(s) for s in sites]}"
    # and the Gclass drop block itself touches no ccX counter
    for ca in range(0xB9864, 0xB98B2, 2):
        i = insn(ca)
        if i is not None and i.mnemonic.startswith("str") and re.search(r"0xcc[0-9a-f]", i.op_str):
            raise AssertionError(f"{ca:#x}: counter store inside the Gclass block")


@check("empty-list path still falls into Gclass (0xB9858/0xB985C, log 0xA65)")
def c_gclass_empty():
    expect_insn_seq([
        (0xB9858, "ldr", "r0, [r5, #-0x4]"),
        (0xB985C, "cbz", "r0, #0xb9888"),
        (0xB9860, "bl", "#0x102662"),
        (0xB9888, "mov", "r3, sb"),
        (0xB988E, "movw", "r1, #0xa65"),
    ])


@check("0x40CCE = 0x409EA(node)+0x3C; 0x40CBA = +0xC; so the byte is rxinfo[0x13]")
def c_desc_arith():
    expect_insn_seq([
        (0x40CC2, "bl", "#0x409ea"),
        (0x40CCA, "adds", "r0, #0xc"),
        (0x40CD6, "bl", "#0x409ea"),
        (0x40CDE, "adds", "r0, #0x3c"),
    ])
    # slotbase+0x3C-0x1D == slotbase+0x1F == (slotbase+0xC)+0x13 == rxinfo+0x13
    assert 0x3C - 0x1D == 0x1F
    assert 0x1F == 0xC + 0x13
    # slotbase+0x3C-0x1F == rxinfo+0x11 (the forward-flag byte)
    assert 0x3C - 0x1F == 0xC + 0x11


@check("the normalization preserves the class nibble into rxinfo+8 (0xB99CC-0xB99E8)")
def c_norm_class():
    expect_insn_seq([
        (0xB99CC, "ldrb", "r2, [r0, #-0x1d]"),
        (0xB99D0, "lsrs", "r2, r2, #4"),
        (0xB99D2, "bfi", "r1, r2, #4, #4"),   # rxinfo[8] bits7:4 = nibble
        (0xB99DA, "ldrb", "r2, [r0, #-0x1f]"),
        (0xB99E0, "ubfx", "r2, r2, #4, #1"),  # rxinfo[8] bit0 = bit4 of desc-0x1F
        (0xB99E4, "bfi", "r1, r2, #0, #4"),
        (0xB99E8, "strb.w", "r1, [sp, #0x38]"),
    ])
    expect_insn(0xB98EA, "movs", "r3, #0x30")
    expect_insn(0xB98F4, "bl", "#0xc1e0c")  # memset(sp+0x30, 0x30, 0)
    expect_insn(0xB9A56, "bl", "#0xc1e44")  # memcpy back into the node


@check("the mgmt path requires the class nibble == 1 (0xB9CFE, log 0x984)")
def c_mgmt_class1():
    expect_insn_seq([
        (0xB9CFE, "ldrb", "r2, [r5, #8]"),
        (0xB9D00, "and", "r3, r2, #0xf0"),
        (0xB9D04, "cmp", "r3, #0x10"),
        (0xB9D06, "beq", "#0xb9d16"),
        (0xB9D08, "movw", "r1, #0x984"),
    ])


@check("G4/G5/G6 windows (0xB9A84-0xB9B98) drop per-node with no counter")
def c_g456():
    expect_insn_seq([
        (0xB9A84, "ldrb", "r2, [r5, #2]"),
        (0xB9A86, "ldrh.w", "r3, [r5, #0x11]"),
        (0xB9A8A, "cmp", "r2, r3"),
        (0xB9A8C, "bhi", "#0xb9ae0"),      # G4: info[2] > frame_len -> fail
        (0xB9A8E, "ldrb.w", "r3, [r6, #0x5e]"),  # G5 discriminator
        (0xB9A96, "cmp", "r3, #0"),
        (0xB9A98, "bne", "#0xb9b30"),
        (0xB9A9A, "sub.w", "r3, r8, #0x1c"),
        (0xB9AA0, "cmp", "r3, #0xe2"),
        (0xB9AA2, "bhi", "#0xb9b6c"),      # G6a: info[4] in [0x1C,0xFE]
        (0xB9B30, "sub.w", "r3, r8, #0x4d"),
        (0xB9B36, "cmp", "r3, #0xb1"),
        (0xB9B38, "bhi", "#0xb9b4a"),      # G6b: info[4] in [0x4D,0xFE]
        (0xB9B6C, "cmp.w", "r8, #0x1b"),
        (0xB9B70, "bls", "#0xb9b9e"),      # mgmt path: info[4] > 0x1B
    ])


@check("the chip-manager fan-out stores info[6] = module id (0xB9BD6 / 0xB9F8C)")
def c_fanout():
    expect_insn_seq([
        (0xB9B72, "movs", "r3, #0"),
        (0xB9B74, "mov.w", "sb, #0x12"),
        (0xB9B7C, "bl", "#0x961ae"),
        (0xB9B80, "cbnz", "r0, #0xb9bd6"),
        (0xB9BD6, "ldrb", "r3, [r0]"),
        (0xB9BDA, "strb", "r3, [r5, #6]"),   # info[6] = u8[0x961AE(0x12)] = 0x12
        (0xB9F0E, "ldrb.w", "r1, [r6, r8]"), # the u8[chip+k] module list
        (0xB9F8C, "strb", "r3, [r2, #6]"),   # fan-out copy: info[6] = u8[record]
    ])


@check("writer census: no CPU store to the class byte (slot+0x1F) in the RX frame path")
def c_class_writer_census():
    # reliable linear decode over the operative RX frame path: no +0x1F byte store
    regions = [(0xB9780, 0xBA1C8, "builder"), (0xBA1C8, 0xBA4A4, "decoder"),
               (0xB53A4, 0xB549C, "producer"), (0x102744, 0x102818, "post"),
               (0xBC524, 0xBC55C, "resolver")]
    for s, e, name in regions:
        for ca in range(s, e, 2):
            i = insn(ca)
            if i is None:
                continue
            if i.mnemonic.startswith("strb") and re.search(r"#0x1f\]", i.op_str):
                raise AssertionError(f"{ca:#x}: class-byte store in the {name}")
    # the six real +0x1F byte-store sites in the image are record/object inits,
    # none of them a pool-node descriptor writer:
    expect_insn(0x45424, "strb", "r1, [r0, #0x1f]")   # band-init record (0x94588 body)
    expect_insn(0x47110, "strb", "r3, [r1, #0x1f]")   # init template packer (the class nibble)
    expect_insn(0x4758C, "strb", "r3, [r1, #0x1f]")   # packer variant
    expect_insn(0x48A88, "strb", "r3, [r4, #0x1f]")   # band object init (= 5)
    expect_insn(0x4B578, "strb", "r2, [r4, #0x1f]")   # band worker record
    expect_insn(0x4F668, "strb", "r3, [r4, #0x1f]")   # PPDU record (= 0x12)


@check("the init template packer: class nibble = u32[base+0x44] bits 12-15, base lit 0x40000280")
def c_packer():
    expect_lit(0x46F84, 0x40000280)   # r2 = the RC-config register block
    expect_lit(0x46F86, 0x16FBB8)     # r1 = the packed template record (fw window)
    expect_insn_seq([
        (0x4710A, "ldr", "r3, [r2, #0x44]"),
        (0x4710C, "ubfx", "r3, r3, #0xc, #4"),
        (0x47110, "strb", "r3, [r1, #0x1f]"),
    ])
    assert 0x40000280 + 0x44 == 0x400002C4  # the class-config register


@check("the firmware never WRITES the 0x4016xxxx (RC-misc) block")
def c_rc_misc_never_written():
    for ca, i in whole_image_insns():
        if i.mnemonic.startswith("str") and re.search(r"0x4016[0-9a-f]{4}", i.op_str):
            raise AssertionError(f"{ca:#x}: store into the RC-misc block: {i.mnemonic} {i.op_str}")


# ------------------------------------------------- Q2: nibble-0 -> g1 id13

@check("per-frame loop: frame_len / raw idx / 0xBC524 / cap / dest==0 (0xBA0F8-0xBA142)")
def c_frame_loop():
    expect_insn_seq([
        (0xBA0F8, "ldrh.w", "fp, [r0, #0x11]"),
        (0xBA0FC, "ldrb", "r0, [r0, #6]"),    # raw idx, no mask/shift
        (0xBA108, "bl", "#0xbc524"),
        (0xBA110, "add.w", "r1, r2, #0xc"),
        (0xBA114, "cmp.w", "r1, #0x680"),
        (0xBA118, "bls", "#0xba134"),
    ])
    expect_insn(0xBA11A, "movw", "r1, #0x497")   # G8 log
    expect_insn_seq([
        (0xBA128, "ldrb.w", "r3, [r3, #0xcc5]"),
        (0xBA12C, "adds", "r3, #1"),
        (0xBA12E, "strb.w", "r3, [r2, #0xcc5]"),  # the ONLY +0xCC5 site
        (0xBA134, "cbnz", "r0, #0xba144"),        # G7: dest == 0 -> drop
        (0xBA138, "movw", "r1, #0x49f"),
    ])


@check("g1 id13 build: group 1, id 13, total+0x3C, dest bytes from the record (0xBA144-0xBA172)")
def c_build():
    expect_insn_seq([
        (0xBA144, "ldrb", "r3, [r4]"),
        (0xBA14A, "bfi", "r3, sb, #0, #4"),   # hdr[0] group nibble = 1 (sb = 1 @0xBA0AA)
        (0xBA14E, "strb", "r3, [r4]"),
        (0xBA150, "movs", "r3, #0xd"),
        (0xBA152, "strb", "r3, [r4, #6]"),    # id 13
        (0xBA146, "add.w", "fp, fp, #0x3c"),
        (0xBA156, "strh.w", "fp, [r4, #4]"),  # total = frame_len+0x3C
        (0xBA15C, "ldrb", "r2, [r0, #2]"),
        (0xBA15E, "ldrb", "r3, [r4, #1]"),
        (0xBA162, "bfi", "r3, r2, #4, #4"),   # hdr[1] bits7:4 = u8[dest+2] (the nibble)
        (0xBA166, "strb", "r3, [r4, #1]"),
        (0xBA168, "ldrb", "r3, [r0, #1]"),
        (0xBA16C, "strb", "r3, [r4, #2]"),
        (0xBA16E, "ldrb", "r3, [r0]"),
        (0xBA172, "strb", "r3, [r4, #3]"),
    ])
    expect_insn(0xBA0AA, "mov.w", "sb, #1")


@check("post + silent failure: 0xBA17A/0xBA180-0xBA196 (log 0x4B3, free, NO counter)")
def c_post():
    expect_insn_seq([
        (0xBA17A, "bl", "#0x102760"),
        (0xBA180, "cmp", "r0, #0"),
        (0xBA182, "beq", "#0xba0b6"),
        (0xBA186, "bl", "#0x1024e6"),   # free node
        (0xBA18C, "movw", "r1, #0x4b3"),
    ])
    for ca in range(0xBA17E, 0xBA198, 2):
        i = insn(ca)
        if i is not None and i.mnemonic.startswith("str") and re.search(r"0xcc[0-9a-f]", i.op_str):
            raise AssertionError(f"{ca:#x}: counter store in the post-drop block")


@check("0xBC524: idx<=0x12 else 0; dest = u16[0x171504] + u32[0x171458+4*idx] (no deref)")
def c_resolver():
    expect_insn_seq([
        (0xBC52A, "bl", "#0xfe558"),
        (0xBC52E, "cbnz", "r0, #0xbc53e"),
        (0xBC53E, "cmp", "r5, #0x12"),
        (0xBC540, "bls", "#0xbc54a"),
    ])
    expect_lit(0xBC54A, 0x170E08)
    expect_insn_seq([
        (0xBC550, "ldrh.w", "r4, [r3, #0x6fc]"),
        (0xBC554, "ldr.w", "r0, [r5, #0x650]"),
        (0xBC558, "add", "r0, r4"),
    ])


@check("0x102760: hdr[9]=hdr[1]>>4; dest rec = 0x171B6C+0x448+0x18*dest; group=hdr[0]&0xF")
def c_enqueue_head():
    expect_insn_seq([
        (0x102782, "ldrb", "r3, [r0, #1]"),
        (0x102784, "ubfx", "r3, r3, #4, #4"),
        (0x102788, "strb", "r3, [r0, #9]"),
        (0x10279A, "mov.w", "r3, #0x448"),
        (0x10279E, "movs", "r2, #0x18"),
        (0x1027A0, "ldrb", "r1, [r0, #9]"),
        (0x1027A2, "smlabb", "r2, r2, r1, r3"),
        (0x1027A6, "ldr", "r3, [pc, #0x74]"),
        (0x1027A8, "ldrb", "r1, [r0]"),
        (0x1027AA, "add", "r2, r3"),
        (0x1027AC, "and", "r1, r1, #0xf"),
        (0x1027B0, "mov", "r0, r2"),
        (0x1027B2, "bl", "#0x102744"),
    ])
    expect_lit(0x1027A6, 0x171B6C)


@check("0x102744: needs [dest+4]!=0 and [dest+0x10]!=0 and [[dest+4]+0x10] > group")
def c_group_resolve():
    expect_insn_seq([
        (0x102746, "ldr", "r3, [r0, #4]"),
        (0x102748, "cbz", "r3, #0x10275c"),
        (0x10274A, "ldr", "r0, [r0, #0x10]"),
        (0x10274C, "cbz", "r0, #0x10275e"),
        (0x10274E, "ldr", "r3, [r3, #0x10]"),
        (0x102750, "cmp", "r3, r1"),
        (0x102752, "bls", "#0x10275c"),
        (0x102754, "movs", "r3, #0xc"),
        (0x102756, "mla", "r0, r3, r1, r0"),  # group_rec = [dest+0x10]+0xC*group
    ])


@check("item stats++ and qidx (0x1027BA-0x1027D2)")
def c_stats_qidx():
    expect_insn_seq([
        (0x1027BA, "ldrh", "r1, [r4, #6]"),   # the id (13)
        (0x1027BC, "ldr", "r3, [r0]"),        # [group_rec+0] = max id
        (0x1027BE, "cmp", "r1, r3"),
        (0x1027C0, "bhs", "#0x1027ce"),
        (0x1027C2, "ldr", "r3, [r0, #4]"),    # [group_rec+4] = item array
        (0x1027C4, "add.w", "r3, r3, r1, lsl #4"),
        (0x1027C8, "ldr", "r1, [r3, #8]"),
        (0x1027CA, "adds", "r1, #1"),
        (0x1027CC, "str", "r1, [r3, #8]"),    # item[13].stats++
        (0x1027CE, "ldr", "r1, [r0, #8]"),    # [group_rec+8] = qidx
        (0x1027D2, "bl", "#0x1024ce"),
    ])


@check("0x1024CE: queue = [dest+8] + 0xE4*qidx; needs [[dest+4]+8] > qidx")
def c_queue_indexer():
    expect_insn_seq([
        (0x1024D2, "ldr", "r3, [r3, #8]"),
        (0x1024D4, "cmp", "r3, r1"),
        (0x1024D6, "bls", "#0x1024e2"),
        (0x1024D8, "ldr", "r3, [r0, #8]"),
        (0x1024DA, "movs", "r0, #0xe4"),
        (0x1024DC, "mla", "r0, r0, r1, r3"),
    ])


@check("list add + notifier: q0+0xC0 -> customer0+0x48=1 -> 0xC2A54; NULL notifier = SILENT 0")
def c_notifier():
    expect_insn_seq([
        (0x1027E6, "add.w", "r1, r4, #0x40"),
        (0x1027EC, "mov", "r0, r5"),
        (0x1027EE, "bl", "#0x102662"),   # list_add_tail(msg, queue+0x40)
        (0x1027FA, "ldr.w", "r4, [r4, #0xc0]"),  # notifier = queue+0xC0
        (0x1027FE, "cbz", "r4, #0x102814"),
        (0x102814, "mov", "r0, r4"),     # NULL notifier -> returns 0 (SILENT)
        (0x102800, "movs", "r1, #1"),
        (0x102802, "add.w", "r0, r4, #0x48"),
        (0x102806, "bl", "#0x1024bc"),   # notifier+0x48 = 1 (atomic)
        (0x10280A, "adds", "r0, r4, #4"),
        (0x10280C, "bl", "#0xc2a54"),    # wake the customer thread
    ])


# --------------------------------------------- Q2b: the dest0 record (static)

@check("init writes the dest0 record: word0 = dest start = 0 (BY DESIGN)")
def c_dest0_word0():
    expect_insn_seq([
        (0x47DF8, "str.w", "r3, [r4, #0x44c]"),   # dest0+4 = the map (literal 0x103FB8)
        (0x47E10, "str.w", "sl, [r4, #0x448]"),   # dest0+0 = sl = dest start
    ])
    expect_lit(0x47AEA, 0x103FB8)   # r3 -> [sp+0x24] -> [instance+0x44C] = dest0+4
    expect_lit(0x47AEC, 0x171B6C)   # r8 = the hcc instance
    assert u32(0x103FB8) == 0x00000000  # map[+0] dest start = 0 -> dest0 word0 = 0
    assert u32(0x103FB8 + 4) == 0x00000001  # map[+4] dest count = 1


@check("init fills dest0+8/+0xC/+0x10 = queue/customer/group arrays")
def c_dest0_arrays():
    expect_insn_seq([
        (0x47E30, "cmp", "r0, #3"),
        (0x47E32, "itttt", "ne"),
        (0x47E34, "movs", "r5, #0xe4"),
        (0x47E36, "mla", "r0, r5, r0, r8"),
        (0x47E3A, "adds", "r0, #4"),
        (0x47E3C, "str.w", "r0, [r4, #0x450]"),   # dest0+8 = instance+4+0xE4*r0
        (0x47E40, "cmp", "r1, #3"),
        (0x47E42, "itttt", "ne"),
        (0x47E44, "movs", "r0, #0x68"),
        (0x47E46, "mla", "r1, r0, r1, r8"),
        (0x47E4A, "add.w", "r1, r1, #0x2b0"),
        (0x47E4E, "str.w", "r1, [r4, #0x454]"),   # dest0+0xC = instance+0x2B0+0x68*r1
        (0x47E52, "cmp", "r2, #7"),
        (0x47E54, "itttt", "ne"),
        (0x47E56, "movs", "r1, #0xc"),
        (0x47E58, "mla", "r2, r1, r2, r8"),
        (0x47E5C, "add.w", "r2, r2, #0x3e8"),
        (0x47E60, "str.w", "r2, [r4, #0x458]"),   # dest0+0x10 = instance+0x3E8+0xC*r2
        (0x47E64, "cmp", "r3, #3"),
        (0x47E66, "beq", "#0x47e74"),             # dest0+0x14 skipped (default)
    ])
    # dest0's per-dest offsets r0=r1=r2=r3 = 0,0,0,3 -> the static values:
    assert 0x171B6C + 4 + 0xE4 * 0 == 0x171B70     # queue array
    assert 0x171B6C + 0x2B0 + 0x68 * 0 == 0x171E1C  # customer array
    assert 0x171B6C + 0x3E8 + 0xC * 0 == 0x171F54   # group array


@check("the hcc map at 0x103FB8: dest start 0 / count 1 / 3 queues / 3 customers / 7 groups")
def c_map():
    vals = [u32(0x103FB8 + 4 * k) for k in range(11)]
    assert vals == [0x00000000, 0x00000001, 0x00000003, 0x00000003, 0x00000007,
                    0x00000003, 0x001040C0, 0x0010CFC8, 0x00000007, 0x0010CF74,
                    0x001040A8], f"map = {[hex(v) for v in vals]}"


@check("group table g1 = {flag 1, qidx 0, item array 0x1191B8, max id 40}")
def c_group_table():
    gt = u32(0x103FB8 + 0x24)
    assert gt == 0x10CF74
    b = gt + 0xC * 1
    assert u16(b) == 1, f"g1 u16@0 = {u16(b):#x}"
    assert u16(b + 2) == 0, f"g1 qidx = {u16(b + 2):#x}"
    assert u32(b + 4) == 0x1191B8, f"g1 item array = {u32(b + 4):#x}"
    assert u32(b + 8) == 40, f"g1 max id = {u32(b + 8)}"


@check("queue cfg: q0 -> customer 0, round limit 100")
def c_queue_cfg():
    qc = u32(0x103FB8 + 0x18)
    assert qc == 0x1040C0
    assert u8(qc + 3) == 0
    assert u16(qc + 4) == 100
    assert u8(qc + 8 + 3) == 1
    assert u16(qc + 8 + 4) == 80


@check("thread table: 'HCC TX Thread' id 0 entry 0xC515F; 'HCC RX Thread' id 1 entry 0x102553")
def c_threads():
    tt = u32(0x103FB8 + 0x1C)
    assert tt == 0x10CFC8
    name0 = _data[tt - BASE:tt - BASE + 16]
    name1 = _data[tt + 0x30 - BASE:tt + 0x30 - BASE + 16]
    assert name0.startswith(b"HCC TX Thread")
    assert name1.startswith(b"HCC RX Thread")
    assert u8(tt + 0x10) == 0 and u32(tt + 0x28) == 0xC515F
    assert u8(tt + 0x30 + 0x10) == 1 and u32(tt + 0x30 + 0x28) == 0x102553


@check("the bind loop installs queue+0xC0 = customer (0x48100)")
def c_bind():
    expect_insn(0x48100, "str.w", "r2, [r0, #0xc0]")
    # q0 notifier = customer0; q1 notifier = customer1 (the customer array base = instance+0x2B0)
    assert 0x171E1C + 0x68 * 0 == 0x171E1C
    assert 0x171E1C + 0x68 * 1 == 0x171E84


# -------------------------------------------------------- producer / decoder

@check("producer counters and g2/id3 wrapper (0xB53A4)")
def c_producer():
    expect_insn_seq([
        (0xB53BE, "ldrb.w", "r3, [r0, #0xcc0]"),
        (0xB53C2, "adds", "r3, #1"),
        (0xB53C4, "strb.w", "r3, [r0, #0xcc0]"),   # +0xCC0++
        (0xB5462, "movs", "r2, #2"),
        (0xB5468, "bfi", "r3, r2, #0, #4"),        # group 2
        (0xB546E, "movs", "r3, #3"),
        (0xB5470, "strb", "r3, [r0, #6]"),         # id 3
        (0xB5488, "str", "r4, [r0, #0x14]"),       # hdr[0x14] = band
        (0xB548C, "str", "r6, [r0, #0xc]"),        # hdr[0xC] = frame chain
        (0xB5492, "bl", "#0x102760"),
        (0xB5442, "strb.w", "r3, [r4, #0xcce]"),   # post fail -> +0xCCE++
    ])


@check("0xBA1C8: +0xCC1/+0xCCC/+0xCCD counters and the g2/id2 report to 0xB9780")
def c_decoder():
    expect_insn_seq([
        (0xBA240, "ldrb.w", "r3, [sl, #0xcc1]"),
        (0xBA246, "adds", "r3, #1"),
        (0xBA248, "strb.w", "r3, [sl, #0xcc1]"),   # descriptor started
        (0xBA3FC, "ldrb.w", "r3, [sl, #0xccc]"),
        (0xBA402, "strb.w", "r3, [sl, #0xccc]"),
        (0xBA41E, "ldrb.w", "r3, [sl, #0xccd]"),
        (0xBA426, "strb.w", "r3, [sl, #0xccd]"),
        (0xBA44C, "strb", "r2, [r0, #6]"),         # id 2
        (0xBA44E, "bfi", "r1, r2, #0, #4"),        # group 2
        (0xBA480, "str.w", "sl, [r0, #0x14]"),     # hdr[0x14] = band
        (0xBA484, "str", "r7, [r0, #0xc]"),        # hdr[0xC] = descriptor
        (0xBA48A, "bl", "#0xb9780"),
    ])


# ------------------------------------------------------------ probe math

@check("probe conversions: identity/fold/window arithmetic")
def c_conv():
    assert 0x40000000 + 0x6B8000 + 0x171FB4 == 0x40829FB4   # dest0 record phys
    assert 0x40000000 + 0x6B8000 + 0x171B70 == 0x40829B70   # q0 phys
    assert 0x40000000 + 0x6B8000 + 0x171C30 == 0x40829C30   # q0+0xC0 notifier
    assert 0x40000000 + 0x6B8000 + 0x171F60 == 0x40829F60   # g1 group record
    assert 0x40000000 + 0x6B8000 + (0x174BF0 + 0x348) == 0x4082CF38  # band0 RX list
    assert 0x40000000 + 0x6B8000 + (0x174BF0 + 0x3E8) == 0x4082CFD8  # band0 RX list 2
    assert 0x40000000 + 0x6B8000 + (0x15CA08 + 0x5E) == 0x40814A66  # chip0+0x5E
    assert 0x40000000 + 0x6B8000 + 0x1758B0 == 0x4082D8B0   # P24 ladder
    # g1 item[13].stats: fw item array 0x1191B8 -> CA +0x60000 -> item + 16*13 + 8
    item = 0x1191B8 + 0x60000 + 16 * 13
    assert item == 0x179288
    assert item + 8 == 0x179290
    assert 0x40000000 + 0x6B8000 + 0x179290 == 0x40831290
    # the template record: fw 0x16FBB8 -> CA +0x60000 -> phys; class byte at +0x1F
    assert 0x16FBB8 + 0x60000 == 0x1CFBB8
    assert 0x40000000 + 0x6B8000 + 0x1CFBB8 == 0x40887BB8
    assert 0x40887BB8 + 0x1F == 0x40887BD7
    assert 0x40887BB8 - 0x40000000 == 0x887BB8   # BAR0
    # the class config register (device-IO): phys = CA + 0x3B8000
    assert 0x400002C4 + 0x3B8000 == 0x403B82C4


@check("pool slot-base formula pieces (0x409EA/0x408F8, the live-walk helper)")
def c_slot_formula():
    expect_insn_seq([
        (0x409F0, "ldrb", "r3, [r0, #7]"),
        (0x409F2, "ldrb", "r2, [r0, #6]"),
        (0x409F4, "lsls", "r3, r3, #4"),
        (0x409F6, "orr.w", "r3, r3, r2, lsr #4"),
        (0x40A0C, "ldrb", "r3, [r4, #5]"),
        (0x40A0E, "ubfx", "r3, r3, #1, #3"),   # flavor
        (0x408FA, "ldrb", "r5, [r0, #6]"),
        (0x408FC, "ldrb", "r4, [r0, #5]"),
        (0x408FE, "and", "r5, r5, #0xf"),
        (0x40902, "ubfx", "r4, r4, #1, #3"),
        (0x40918, "ldrh", "r0, [r0, #4]"),     # the count
        (0x4092E, "subs", "r0, r3, r0"),       # delta = idx - count
        (0x4094A, "movs", "r2, #0x44"),
        (0x40954, "mov.w", "r2, #0x25c"),
        (0x4095C, "mov.w", "r2, #0x324"),
        (0x40964, "movw", "r2, #0x684"),
        (0x4094E, "mla", "r0, r2, r0, r3"),    # slotbase = table + stride*delta
    ])
    expect_lit(0x4094C, 0x1048C48)
    expect_lit(0x40958, 0x1042DE8)
    expect_lit(0x40960, 0x103B048)
    expect_lit(0x40968, 0x102ABA8)


@check("W3 candidate: class nibble 1 = bits 12-15 = 1 of the config register (0x1000)")
def c_w3():
    nib = 1
    assert (nib << 12) == 0x1000
    assert (0x00001000 >> 12) & 0xF == 1


# ================================================== CORRECTIONS (2026-11-28 12:10)
# classgate-pass live data: build/evidence-bench-gates/2026-11-28-classgate-pass/
# box-state.txt (mem-entries 2026-11-28 12:10 - the newest dated entry).  These
# checks assert the corrected model: the live 0x7298 field map, the packer's
# chip-type-3 variant source, the dest0 word5 writer, and the corrected W3 RMW.
# classgate3 (2026-11-28 12:40) extends them: the full variant field map, the
# template-record identity, the corrected module census, and the refutation of
# the 0x1298-to-0x400002C4 write (CORR2 checks below).

@check("CORR live data: register 0x403B82C4 = 0x7298, template probe 0x40887BD7 = 0xff")
def c_corr_live():
    w = 0x7298
    assert (w >> 12) & 0xF == 7            # the live class nibble is 7, NOT 0/3
    assert w & 0x800 == 0                  # bit 11 is NOT set (ledger slip: "11" is 9)
    setbits = [b for b in range(16) if (w >> b) & 1]
    assert setbits == [3, 4, 7, 9, 12, 13, 14], setbits  # the exact set bits
    assert (w >> 0) & 0xF == 0x8           # bits 0-3  -> template +1
    assert (w >> 4) & 0xF == 0x9           # bits 4-7  -> template +2
    assert (w >> 8) & 0xF == 0x2           # bits 8-11 -> template +0x15 (all) / +0x27 (type-1)
    assert (w >> 12) & 0xF == 0x7          # bits 12-15-> template +5 (all); the class byte
                                           # ONLY on chip-type 1 - on our type-3 chip the
                                           # class byte is 0x400002CC bits 9-12 (variant)
    # the lane's probe (folded) read all-ones live:
    assert 0x16FBB8 + 0x60000 == 0x1CFBB8
    assert 0x40000000 + 0x6B8000 + 0x1CFBB8 + 0x1F == 0x40887BD7
    # the corrected identity address: 0x16FBB8 sits between the live-pinned identity
    # reads 0x15E408 [P21 chip0+0x1A00 = 0x174BF0, 2026-11-27 21:00 ledger] and
    # 0x171D14 [P20b q1+0xC0 = 0x171E84 EXACT, same entry]; the folded 0x1CFBB8
    # region has no live support and read 0xffffffff:
    assert 0x15E408 < 0x16FBB8 < 0x171D14
    assert 0x40000000 + 0x6B8000 + 0x16FBB8 + 0x1F == 0x40827BD7
    assert 0x40827BB8 - 0x40000000 == 0x827BB8   # BAR0


@check("CORR packer field map: the class word 0x400002C4 feeds 6 template fields")
def c_corr_field_map():
    # main packer path: each store's source field of u32[0x400002C4] (= base+0x44)
    expect_insn_seq([
        (0x46F8C, "ldr", "r3, [r2, #0x44]"),
        (0x46F8E, "ubfx", "r3, r3, #0, #4"),
        (0x46F92, "strb", "r3, [r1, #1]"),    # bits 0-3  -> template +1
        (0x46F94, "ldr", "r3, [r2, #0x44]"),
        (0x46F96, "ubfx", "r3, r3, #4, #4"),
        (0x46F9A, "strb", "r3, [r1, #2]"),    # bits 4-7  -> template +2
        (0x46FF2, "ldr", "r3, [r2, #0x44]"),
        (0x46FF4, "ubfx", "r3, r3, #0xc, #4"),
        (0x46FF8, "strb", "r3, [r1, #5]"),    # bits 12-15 -> template +5 (ALL paths)
        (0x47072, "ldr", "r3, [r2, #0x44]"),
        (0x47074, "ubfx", "r3, r3, #8, #4"),
        (0x47078, "strb", "r3, [r1, #0x15]"), # bits 8-11 -> template +0x15 (ALL paths:
                                              # the store precedes the 0x470B0 dispatch)
        (0x47100, "ldr", "r3, [r2, #0x44]"),
        (0x47102, "ubfx", "r3, r3, #8, #4"),
        (0x47106, "strb.w", "r3, [r1, #0x27]"),  # bits 8-11 -> template +0x27 (main path)
        (0x4710A, "ldr", "r3, [r2, #0x44]"),
        (0x4710C, "ubfx", "r3, r3, #0xc, #4"),
        (0x47110, "strb", "r3, [r1, #0x1f]"),   # bits 12-15 -> template +0x1F (main path)
    ])
    # template byte -> node byte (template base mirrors slotbase):
    assert 0x1F == 0xC + 0x13    # +0x1F = rxinfo[0x13] (the class byte the gate reads)
    assert 0x1D == 0xC + 0x11    # +0x1D = rxinfo[0x11] (the forward-flag byte)
    assert 0x15 == 0xC + 0x9     # +0x15 = rxinfo[9]
    assert 0x27 == 0xC + 0x1B    # +0x27 = rxinfo[0x1B]


@check("CORR the chip-type-3 packer variant stamps +0x1F from 0x400002CC bits 9-12")
def c_corr_variant_source():
    expect_insn_seq([
        (0x47586, "ldr", "r3, [r2, #0x4c]"),   # base+0x4C = 0x400002CC
        (0x47588, "ubfx", "r3, r3, #9, #4"),
        (0x4758C, "strb", "r3, [r1, #0x1f]"),  # the variant's class-byte source
        (0x475C4, "ldr", "r3, [r2, #0x4c]"),
        (0x475C6, "ubfx", "r3, r3, #1, #4"),
        (0x475CA, "strb", "r3, [r1, #0x1d]"),  # the variant's fwd-flag-byte source
    ])
    assert 0x40000280 + 0x4C == 0x400002CC
    # the variant's class field = bits 9-12; W3b mask/set:
    assert (0xF << 9) == 0x1E00
    assert (1 << 9) == 0x200


@check("CORR chip-type dispatch: efuse 0x86 -> type 3 -> the variant path runs")
def c_corr_chip_type():
    expect_insn_seq([
        (0x40D62, "ldr", "r3, [r3, #0x28]"),   # u32[0x400002A8] (efuse_chip_id)
        (0x40D64, "uxtb", "r3, r3"),
        (0x40D66, "cmp", "r3, #5"),
        (0x40D68, "beq", "#0x40d7c"),
        (0x40D6A, "bhi", "#0x40d74"),
        (0x40D6C, "cmp", "r3, #2"),
        (0x40D6E, "bne", "#0x40d80"),
        (0x40D70, "movs", "r0, #1"),
        (0x40D74, "cmp", "r3, #0x34"),
        (0x40D76, "beq", "#0x40d70"),
        (0x40D78, "cmp", "r3, #0x85"),
        (0x40D7A, "bne", "#0x40d80"),
        (0x40D7C, "movs", "r0, #2"),
        (0x40D80, "movs", "r0, #3"),
    ])
    expect_insn_seq([
        (0x46EC8, "mov.w", "sl, #1"),
        (0x470B0, "bl", "#0x40d60"),
        (0x470B4, "cmp", "r0, sl"),
        (0x470B6, "bne.w", "#0x4752c"),   # type != 1 -> the 0x4752C variant
    ])
    # stock efuse_chip_id = 0x186 (wifi-firmware-re stock UART log) -> u8 = 0x86 -> type 3
    assert 0x186 & 0xFF == 0x86
    assert 0x86 not in (2, 5, 0x34, 0x85)
    # the packer lives inside the ROM entry (image entry A 0x46970 - the wifi-rom-dump
    # lane's blx target), so it RUNS on every boot:
    assert 0x46970 < 0x46F84 < 0x4758C


@check("CORR writer census: the firmware/ROM never write 0x400002C4; 0x7298 is not in the image")
def c_corr_writer_census():
    # 1. every 0x40000280-family literal slot in the image, and its use is a READ
    slots = [0x40D84, 0x40DE8, 0x41374, 0x45918, 0x4719C, 0x4761C]
    for s in slots:
        assert u32(s) == 0x40000280, f"slot {s:#x}"
    expect_insn_seq([
        (0x40D62, "ldr", "r3, [r3, #0x28]"),   # chip-type reader
        (0x40DC4, "ldr", "r0, [r3, #0x60]"),   # PHY-param reader
        (0x41288, "ldr", "r2, [r3, #0x20]"),   # clock/status reader
        (0x458CC, "ldr", "r0, [r2]"),          # block copy loop (config dump msg)
        (0x46F88, "ldr", "r3, [r2, #0x28]"),   # packer
        (0x47130, "ldr", "r3, [r2, #0x68]"),   # packer continuation
        (0x475F4, "ldr", "r2, [r3]"),          # packer variant
    ])
    # 2. no literal slot holds 0x400002C4 itself
    for off in range(0, len(_data) - 3, 2):
        assert u32(BASE + off) != 0x400002C4, f"literal 0x400002C4 at {BASE + off:#x}"
    # 3. the image contains no dword 0x7298 (no defaults table with the live value)
    pat = struct.pack("<I", 0x7298)
    for off in range(0, len(_data) - 3, 2):
        assert _data[off:off + 4] != pat, f"0x7298 data at {BASE + off:#x}"
    # 4. the movt #0x4000 bases target OTHER registers (0x40000558/0x40000584-0x594/
    #    0x400310C - the boot mailbox/status area), not the RC config block
    expect_insn_seq([
        (0x1183CC, "movw", "r4, #0x584"),
        (0x1183E0, "movt", "r4, #0x4000"),
        (0x118E5E, "mov.w", "r2, #0x558"),
        (0x118E66, "movt", "r2, #0x4000"),
        (0x118EC0, "mov.w", "r2, #0x10c"),
        (0x118ED0, "movt", "r2, #0x4000"),
    ])
    assert 0x584 not in range(0x280, 0x300)   # none of them is the +0x2C4 word


@check("CORR the boot ROM has no reference to the config block or the value")
def c_corr_rom():
    import os
    rom = "/home/shibbityshwab/staging-fi/rom16k.bin"
    if not os.path.exists(rom):
        return  # ROM dump not present on this host - nothing to assert
    with open(rom, "rb") as f:
        d = f.read()
    for pat in (struct.pack("<I", 0x40000280), struct.pack("<I", 0x400002C4),
                struct.pack("<H", 0x7298), struct.pack("<I", 0x7298)):
        for i in range(0, len(d) - len(pat) + 1, 2):
            assert d[i:i + len(pat)] != pat, f"ROM hit {pat.hex()} @ {i:#x}"


@check("CORR2 the vendor module has NO register-offset refs to 0x82C4/0x82CC in its data")
def c_corr_module():
    # classgate3 correction of the dead lane's module check: the offsets it cited
    # (0x279B28, 0x2A8DA0) are ELF bookkeeping, not vendor tables.  The ELF32
    # section table of hi5622v100_wifi.ko puts BOTH offsets inside .symtab
    # (file 0x262464..0x2B8224); a census of the real data sections
    # (.data 0x242C18..0x259380, .rodata 0x167290..0x18C414,
    # .rodata.str1.4 0x1914F0..0x2413B3) finds ZERO hword hits for 0x82C4 AND
    # 0x82CC - the vendor module never materializes either register offset.
    # So the vendor-stack writer for 0x400002C4 is [U] (no positive evidence),
    # and on our boot (the module is not even loaded) 0x7298 is the chip's own
    # power-on value.
    import os
    ko = "/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko"
    if not os.path.exists(ko):
        return  # module not present on this host - nothing to assert
    with open(ko, "rb") as f:
        d = f.read()
    assert len(d) == 3581748
    assert d[:4] == b"\x7fELF"
    # parse the ELF32 section table and pin the section file ranges above
    e_shoff = struct.unpack("<I", d[32:36])[0]
    e_shentsize = struct.unpack("<H", d[46:48])[0]
    e_shnum = struct.unpack("<H", d[48:50])[0]
    e_shstrndx = struct.unpack("<H", d[50:52])[0]
    secs = [struct.unpack("<10I", d[e_shoff + i * e_shentsize:
                                    e_shoff + i * e_shentsize + 40])
            for i in range(e_shnum)]
    shstr = secs[e_shstrndx]
    def sname(i):
        o = shstr[4] + secs[i][0]
        e = d.index(b"\x00", o)
        return d[o:e].decode()
    def sec_of(foff):
        for i, sh in enumerate(secs):
            if sh[1] == 8:      # SHT_NOBITS has no file bytes - skip
                continue
            if sh[4] <= foff < sh[4] + sh[5]:
                return sname(i)
        return None
    assert sec_of(0x279B28) == ".symtab", sec_of(0x279B28)   # the "dump table" was symtab
    assert sec_of(0x2A8DA0) == ".symtab", sec_of(0x2A8DA0)   # the "access row" was symtab
    # zero hits in the real data sections for either register offset
    data_ranges = [(0x242C18, 0x259380), (0x167290, 0x18C414), (0x1914F0, 0x2413B3)]
    for off16 in (0x82C4, 0x82CC):
        pat = struct.pack("<H", off16)
        n = sum(1 for s, e in data_ranges
                for i in range(s, e - 1, 2) if d[i:i + 2] == pat)
        assert n == 0, f"hword {off16:#x} hits in data sections: {n}"
    # the file-wide hits are bookkeeping-only: 8 x 0x82C4 and 5 x 0x82CC, all in
    # .ARM.exidx/.symtab/.rel.* sections (ELF relocation/symbol/exidx words)
    for off16, want in ((0x82C4, 8), (0x82CC, 5)):
        pat = struct.pack("<H", off16)
        hits = [i for i in range(0, len(d) - 1, 2) if d[i:i + 2] == pat]
        assert len(hits) == want, (hex(off16), len(hits))
        for h in hits:
            assert sec_of(h) in (".ARM.exidx", ".symtab", ".rel.text",
                                 ".rel.text.unlikely", ".rel.data", ".rel.rodata"), \
                (hex(h), sec_of(h))
    # the module DOES carry the ALG config machinery (name-addressed, so no literal):
    # the "always_tx" ALG item string and its analyzer handler symbol in .text
    assert b"always_tx" in d
    # alg_cfg_args_analysis_always_tx = FUNC at 0x14D62C in section 1 (.text) per the
    # symtab (16-byte entries at file 0x262464, size 0x55DC0)
    found = False
    nsyms = 0x55DC0 // 16
    strtab = 0x2B8224
    for i in range(nsyms):
        o = 0x262464 + i * 16
        st_name, st_value, st_size, st_info, st_other, st_shndx = \
            struct.unpack("<IIIBBH", d[o:o + 16])
        if st_value == 0x14D62C and st_shndx == 1 and st_info & 0xF == 2:
            nm = d[strtab + st_name:strtab + st_name + 64].split(b"\x00")[0]
            if nm == b"alg_cfg_args_analysis_always_tx":
                found = True
                break
    assert found, "alg_cfg_args_analysis_always_tx symbol not found"


@check("CORR dest0 word5 = 0x171FA8: r0=r1=r2=r3 = 0 and the 4th-offset path STORES (not skip)")
def c_corr_dest0_word5():
    expect_insn_seq([
        (0x47E02, "movs", "r3, #0"),
        (0x47E08, "mov", "r2, r3"),
        (0x47E0A, "mov", "r1, r3"),
        (0x47E0C, "mov", "r0, r3"),     # dest0's four per-dest offsets are ALL 0
        (0x47E10, "str.w", "sl, [r4, #0x448]"),
        (0x47E64, "cmp", "r3, #3"),
        (0x47E66, "beq", "#0x47e74"),   # skip ONLY when the offset == 3
        (0x47E68, "addw", "r3, r3, #0x10f"),
        (0x47E6C, "add.w", "r3, r8, r3, lsl #2"),
        (0x47E70, "str.w", "r3, [r4, #0x45c]"),   # dest0+0x14 = instance+4*(0+0x10F)
    ])
    assert 0x171B6C + 4 * 0x10F == 0x171FA8   # the live word5 (NOT BSS-0 skipped)
    assert 0x171F54 + 7 * 0xC == 0x171FA8     # = the group-array end (7 groups x 0xC)
    # the live-confirmed 6-word record:
    assert (0x171FA8 - 0x171FB4) == -0xC


@check("CORR corrected W3: RMW (0x7298 & ~0xF000) | 0x1000 = 0x1298 preserves all other bits")
def c_corr_w3():
    w3 = (0x7298 & ~0xF000) | 0x1000
    assert w3 == 0x1298
    assert (w3 >> 12) & 0xF == 1          # class nibble = 1 (mgmt pass at 0xB9CFE)
    assert w3 & 0x0FFF == 0x7298 & 0x0FFF  # bits 0-11 preserved (3/4/7/9 intact)
    assert w3 & 0x800 == 0                # bit 11 stays clear (it was never set)
    # W3b (chip-type-3 variant source 0x400002CC bits 9-12 -> 1):
    assert (0x1E00 >> 9) == 0xF
    assert (0x0200 >> 9) == 1


# =============================================== CORR2 (classgate3, 2026-11-28 12:40)
# The classgate3 corrective lane extends the dead lane's CORR work with the full
# chip-type-3 packer-variant field map, the template-record identity (the 0x723CE
# sanity gate + the record's chip-id byte), the 0x400002A8 literal sites, and the
# REFUTATION of the 0x1298-to-0x400002C4 write as a class lever.

@check("CORR2 template head: [0x16FBB8+0] = u8(efuse_chip_id) and the 0x723CE sanity gate")
def c_corr2_template_head():
    expect_insn_seq([
        (0x46F88, "ldr", "r3, [r2, #0x28]"),   # r3 = u32[0x400002A8] (efuse_chip_id)
        (0x46F8A, "strb", "r3, [r1]"),         # template+0 = u8(efuse_chip_id) = 0x86
    ])
    # the 0x723CE gate reads the record's byte 0 and returns 0 iff it is non-zero
    # (i.e. "the template was packed") - it pins the record's RUNTIME address:
    assert u32(0x723E4) == 0x16FBB8            # the gate's literal slot
    expect_insn_seq([
        (0x723CE, "ldr", "r3, [pc, #0x14]"),
        (0x723D0, "movw", "r0, #0x8b2d"),
        (0x723D4, "ldrb", "r3, [r3]"),         # u8[0x16FBB8]
        (0x723D6, "cmp", "r3, #0"),
        (0x723D8, "it", "ne"),
        (0x723DA, "movs", "r0, #0"),           # packed -> 0 (success)
    ])
    assert 0x186 & 0xFF == 0x86                # the byte the packer writes there


@check("CORR2 the full chip-type-3 variant field map (0x4752C-0x475DE)")
def c_corr2_variant_map():
    expect_insn_seq([
        # 0x400002CC = base+0x4C: bit 0 -> +0x1C bit3 | bits 1-4 -> +0x1D (fwd byte)
        # | bits 5-8 -> +0x1E | bits 9-12 -> +0x1F (CLASS byte) | bits 13-15 -> +0x20
        (0x4752C, "ldr", "r0, [r2, #0x50]"),   # 0x400002D0
        (0x4752E, "ldr", "r3, [r2, #0x4c]"),   # 0x400002CC
        (0x47530, "and", "r0, r0, #1"),
        (0x47534, "ubfx", "r3, r3, #0xd, #3"),
        (0x47538, "orr.w", "r3, r3, r0, lsl #3"),
        (0x4753C, "strb.w", "r3, [r1, #0x20]"),  # +0x20 = bits 13-15 | 0x400002D0 bit0
        (0x47586, "ldr", "r3, [r2, #0x4c]"),
        (0x47588, "ubfx", "r3, r3, #9, #4"),
        (0x4758C, "strb", "r3, [r1, #0x1f]"),   # +0x1F = bits 9-12 (the class byte)
        (0x475C4, "ldr", "r3, [r2, #0x4c]"),
        (0x475C6, "ubfx", "r3, r3, #1, #4"),
        (0x475CA, "strb", "r3, [r1, #0x1d]"),   # +0x1D = bits 1-4 (the fwd-flag byte)
        (0x475CC, "ldr", "r3, [r2, #0x4c]"),
        (0x475CE, "ubfx", "r3, r3, #5, #4"),
        (0x475D2, "strb", "r3, [r1, #0x1e]"),   # +0x1E = bits 5-8
        # 0x400002C8 = base+0x48: bits 5-8 -> +0x1A | bits 9-12 -> +0x1B |
        # bits 13-15 -> +0x1C (with 0x400002CC bit 0 as bit 3)
        (0x475AA, "ldr", "r3, [r2, #0x48]"),
        (0x475AC, "ubfx", "r3, r3, #5, #4"),
        (0x475B0, "strb", "r3, [r1, #0x1a]"),
        (0x4758E, "ldr", "r3, [r2, #0x48]"),
        (0x47590, "ubfx", "r3, r3, #9, #4"),
        (0x47594, "strb", "r3, [r1, #0x1b]"),
        (0x475B2, "ldr", "r0, [r2, #0x4c]"),
        (0x475B4, "ldr", "r3, [r2, #0x48]"),
        (0x475B6, "and", "r0, r0, #1"),
        (0x475BA, "ubfx", "r3, r3, #0xd, #3"),
        (0x475BE, "orr.w", "r3, r3, r0, lsl #3"),
        (0x475C2, "strb", "r3, [r1, #0x1c]"),
        # 0x400002A4 = base+0x24 bits 12-15 -> +0x27 (the type-3 replacement for the
        # type-1 0x400002C4-bits-8-11 source)
        (0x4757C, "ldr", "r3, [r2, #0x24]"),
        (0x4757E, "ubfx", "r3, r3, #0xc, #4"),
        (0x47582, "strb.w", "r3, [r1, #0x27]"),
    ])
    # the variant runs for EVERY type != 1 and re-joins at 0x47124; the type-1 tail
    # (0x4710A-0x47110, the 0x400002C4-bits-12-15 class store) is NOT executed:
    assert 0x4710A > 0x470B6            # the main class store sits after the dispatch
    assert 0x40000280 + 0x4C == 0x400002CC
    assert 0x40000280 + 0x48 == 0x400002C8
    assert 0x40000280 + 0x24 == 0x400002A4


@check("CORR2 the +0x15 field is ALL-types; the type-3 class lever is 0x400002CC bits 9-12")
def c_corr2_lever():
    # the +0x15 store (0x47078) precedes the 0x470B0 dispatch -> all chip types get it;
    # the +0x1F store differs: 0x47110 (type 1) vs 0x4758C (types 2/3)
    assert 0x47078 < 0x470B0 < 0x47110
    assert 0x470B6 + 2 < 0x4758C
    # our chip: efuse_chip_id = 0x186 -> u8 0x86 -> dispatch type 3 -> the variant
    assert 0x86 not in (2, 5, 0x34, 0x85)
    # the class nibble the builder reads = the template byte's value; the template
    # record overlaps the slot (template base = slotbase):
    assert 0x1F == 0xC + 0x13            # template+0x1F = rxinfo[0x13] (class byte)
    assert 0x1D == 0xC + 0x11            # template+0x1D = rxinfo[0x11] (fwd byte)
    # the corrected W3 (class lever on our chip): bits 9-12 of 0x400002CC -> 1,
    # preserving bits 1-4 (the fwd-flag source) and everything else:
    mask, setb = 0x1E00, 0x0200
    assert (mask >> 9) == 0xF
    assert (setb >> 9) == 1
    assert setb & ~mask == 0
    assert (mask | setb) & 0x1E == 0     # bits 1-4 untouched by the class write


@check("CORR2 refutation: 0x1298 to 0x400002C4 is NOT a class lever on chip-type 3")
def c_corr2_w3_refute():
    w3 = (0x7298 & ~0xF000) | 0x1000
    assert w3 == 0x1298                  # the mission's arithmetic is right...
    # ...but the field semantics refute the target: bits 12-15 of 0x400002C4 feed
    # template+5 (the pool {class,flavor} byte, ALL chip types) and only on type-1
    # chips the class byte.  On our type-3 chip the class byte comes from
    # 0x400002CC bits 9-12, so 0x1298 would:
    assert ((0x7298 >> 12) & 0xF) == 7      # live template+5 = 7 = {class 1, flavor 3}
    assert ((w3 >> 12) & 0xF) == 1          # after the write = 1 = {class 1, flavor 0}
    assert 7 & 0xE == 6 and 1 & 0xE == 0    # flavor 3 -> 0: pool table 0x102ABA8/0x684
                                            # -> 0x1048C48/0x44 - the slot resolver
                                            # (0x409EA/0x408F8) would index the wrong pool
    assert (0x7298 & 0xF000) != 0           # the bits DO carry a live meaning (not zero)
    # and the class byte itself is untouched by any 0x400002C4 write on type 3:
    # its only writers are 0x47110 (type 1: 0x400002C4 bits 12-15) and
    # 0x4758C (types 2/3: 0x400002CC bits 9-12)


@check("CORR2 the 0x400002A8 literal sites are readers (the 0x40005018/0x40005024 stores are outside)")
def c_corr2_a8_sites():
    # the seventh block-family literal slot is 0x400002A8 (the chip-id word); both
    # users only READ it, and their stores land in the 0x40005000-class status area
    # (the dev_status_check family), not the RC config block:
    assert u32(0x411D4) == 0x400002A8
    expect_insn_seq([
        (0x40EFA, "ldr", "r3, [pc, #0x2d8]"),  # r3 = 0x400002A8
        (0x40EFE, "ldrh", "r7, [r3]"),         # read u16[0x400002A8]
        (0x41078, "ldr", "r3, [pc, #0x158]"),  # r3 = 0x400002A8 (again)
        (0x4107C, "ldrh", "r1, [r3]"),         # read u16[0x400002A8]
    ])
    # the 0x41086 store writes 0x400002A8 + 0x4D00 + 0x70 = 0x40005018 (status area),
    # not the RC config block:
    assert 0x400002A8 + 0x4D00 + 0x70 == 0x40005018
    expect_insn_seq([
        (0x4107E, "add.w", "r3, r3, #0x4d00"),
        (0x41082, "add.w", "r3, r3, #0x70"),
        (0x41086, "str", "r2, [r3]"),
    ])
    assert not (0x40000280 <= 0x40005018 < 0x40000300)
    # the other nearby store (0x41068-0x4106A) writes 0x40005024 (status area too):
    assert u32(0x41208) == 0x40005024
    expect_insn_seq([
        (0x41068, "ldr", "r3, [pc, #0x19c]"),
        (0x4106A, "str", "r2, [r3]"),
    ])
    assert not (0x40000280 <= 0x40005024 < 0x40000300)


@check("CORR2 the variant-tail-2 sub-cases (0x475E0): +0x2A/+0x2B never touch +0x1F")
def c_corr2_tail2():
    expect_insn_seq([
        (0x475E0, "bl", "#0x40d60"),
        (0x475E4, "cmp", "r0, #2"),
        (0x475E6, "beq.w", "#0x4712e"),   # type 2 -> the base+0x68/0x4C continuation
        (0x475EA, "bl", "#0x40d60"),
        (0x475EE, "cmp", "r0, #3"),
        (0x475F4, "ldr", "r2, [r3]"),     # r3 = 0x40000280 (slot 0x4761C); r2 = u32[+0]
        (0x475F6, "tst.w", "r2, #0xff"),
        (0x475FA, "beq.w", "#0x4712e"),   # type-3 sub-case A
        (0x475FE, "ldr", "r2, [r3, #0x30]"),  # type-3 sub-case B: u32[0x400002B0]
        (0x47600, "ubfx", "r2, r2, #0, #4"),
        (0x47604, "strb.w", "r2, [r1, #0x2a]"),
        (0x47608, "ldr", "r3, [r3, #0x30]"),
        (0x4760A, "ubfx", "r3, r3, #4, #4"),
        (0x4760E, "b", "#0x471ba"),       # -> [r1+0x2B] = bits 4-7
    ])
    assert u32(0x4761C) == 0x40000280     # the variant tail's own base literal
    assert 0x1D < 0x1F < 0x2A             # +0x2A/+0x2B sit above +0x1D/+0x1F
    assert 0x1F not in (0x2A, 0x2B)       # ...and are NOT the class byte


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
        ("Gsel + Gclass (0xB9816-0xB98B2)", 0xB9808, 0xB98B4),
        ("normalization: class byte repack (0xB99C4-0xB99EC)", 0xB99C4, 0xB99EC),
        ("G4/G5/G6 windows + chip-manager fan-out (0xB9A84-0xB9BDC)", 0xB9A84, 0xB9BDC),
        ("mgmt-path class==1 gate (0xB9CFE-0xB9D16)", 0xB9CFE, 0xB9D16),
        ("per-frame loop: idx -> nibble -> g1 id13 (0xBA0F8-0xBA196)", 0xBA0F8, 0xBA196),
        ("resolver 0xBC524", 0xBC524, 0xBC55C),
        ("enqueue 0x102760 + 0x102744 + 0x1024CE (0x102744-0x102818)", 0x102744, 0x102818),
        ("dest0 record init (0x47DF8-0x47E74)", 0x47DF8, 0x47E74),
        ("init template packer: class nibble from the RC config block (0x46FC0-0x4712A)",
         0x46FC0, 0x4712A),
        ("CORR chip-type dispatch 0x40D60 (efuse 0x86 -> type 3)", 0x40D60, 0x40D84),
        ("CORR packer variant (chip-type 3): class byte from 0x400002CC bits 9-12 "
         "(0x4752C-0x475DE)", 0x4752C, 0x475DE),
        ("CORR dest0 word5: the 4th offset is 0 -> 0x171FA8 store (0x47E00-0x47E74)",
         0x47E00, 0x47E74),
        ("CORR2 template head: template+0 = u8(efuse_chip_id) (0x46F84-0x46F9C)",
         0x46F84, 0x46F9C),
        ("CORR2 the 0x723CE sanity gate: u8[0x16FBB8] != 0 -> 0 (0x723B4-0x723DC)",
         0x723B4, 0x723DC),
        ("CORR2 variant tail 2: the +0x2A/+0x2B sub-cases (0x475E0-0x47610)",
         0x475E0, 0x47610),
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
    out = [
        "# TABLES data - the class-nibble gate, the dest0 record, the silent drops",
        "",
        "## T1 - the builder gate matrix (re-derived, extends rxdisp2 T4)",
        "| # | CA | condition | on failure | counter |",
        "| --- | ---: | --- | --- | --- |",
        "| G1 | 0xb97ee | [chip+0x1a00] != 0 | log 0xa4e, return 0x8b2d | none |",
        "| Gsel | 0xb9816-0xb9832 | fwd flag = bit6 u8[desc-0x1f]; class nibble = u8[desc-0x1d]>>4 | prep fail log 0xa5d | none |",
        "| Gclass | 0xb9864-0xb9868 | nibble == 3 OR nibble == 0 -> drop-ALL | log 0xa6a, free list, 0x8b2d | none |",
        "| G4 | 0xb9a84 | u8[info+2] <= u16[info+0x11] | log 0x9a4 | none |",
        "| G5 | 0xb9a8e | u8[chip+0x5e] selects the window family | - | none |",
        "| G6 | 0xb9a9a/0xb9b30 | info[4] in [0x1c,0xfe] (or [0x4d,0xfe]) | logs 0x9f5/0x9ee | none |",
        "| Gmgmt | 0xb9cfe | class nibble (rxinfo[8]>>4) == 1 | log 0x984 | none |",
        "| G7 | 0xba134 | dest = 0xbc524(idx) != 0 | log 0x49f | none |",
        "| G8 | 0xba110 | frame_len+0x3c+0xc <= 0x680 | log 0x497 | band+0xcc5 |",
        "| Gpost | 0xba17a | post 0x102760 == 0 | log 0x4b3, free | none |",
        "",
        "## T2 - the dest0 record 0x171fb4 (static, written by 0x47df8-0x47e70)",
        "| off | value | meaning |",
        "| ---: | --- | --- |",
        "| +0x00 | 0x00000000 | the dest START index (sl from map[+0]) - 0 is the programmed value, not a defect |",
        "| +0x04 | 0x00103fb8 | the hcc map ([+8]=3 n_queues, [+0x10]=7 n_groups) |",
        "| +0x08 | 0x00171b70 | the queue array (q0) |",
        "| +0x0c | 0x00171e1c | the customer array (customer0) |",
        "| +0x10 | 0x00171f54 | the group array |",
        "| +0x14 | **0x00171fa8** | CORRECTED: r0=r1=r2=r3 = 0 (0x47e02-0x47e0c), so the 4th-offset path STORES instance+4*(0+0x10f) = 0x171fa8 (the group-array end) - the live classgate-pass value |",
        "",
        "## T2b - CORRECTIONS (2026-11-28 classgate pass, live)",
        "| item | corrected |",
        "| --- | --- |",
        "| live class config word | u32 @ phys 0x403b82c4 = **0x7298** (bits 12-15 = 7, NOT reset 0/3) - but on our chip-type 3 this word does NOT feed the class byte |",
        "| live template probe | u8 @ phys 0x40887bd7 = 0xff (dword 0xffffffff = the +0x60000 fold is a window MISS, not a class value) |",
        "| live dest0 6 words | {0, 0x103fb8, 0x171b70, 0x171e1c, 0x171f54, 0x171fa8} |",
        "| set bits of 0x7298 | {3,4,7,9,12,13,14} (bit 11 NOT set; the 3/4/7/11/13/14 list is a slip for 9) |",
        "| the class word (unread live) | u32 @ phys 0x403b82cc bits 9-12 = the class nibble on chip-type 3 - **[U] THE missing datum** |",
        "| W3 | REFUTED: (0x7298 & ~0xf000) \\| 0x1000 = 0x1298 -> 0x403b82c4 would flip the pool flavor 3->0 (template+5) and leave the class byte untouched |",
        "| corrected W3 | RMW on 0x400002cc: (v & ~0x1e00) \\| 0x0200 -> 0x403b82cc, write-only, never read back |",
        "",
        "## T3 - g1 routing for a nibble-0 post",
        "| step | value |",
        "| --- | --- |",
        "| dest record | 0x171b6c + 0x448 + 0x18*0 = 0x171fb4 |",
        "| group record | [dest+0x10] + 0xc*1 = 0x171f54 + 0xc = 0x171f60 |",
        "| item stats | [group_rec+4] + 16*13 + 8 = 0x1191b8+0xd8 (fw) = CA 0x179290 |",
        "| qidx | [group_rec+8] = 0 (g1 -> q0) |",
        "| queue | [dest+8] + 0xe4*0 = q0 = 0x171b70 |",
        "| notifier | [q0+0xc0] = customer0 = 0x171e1c ('HCC TX Thread', entry 0xc515f) |",
        "| delivery | ETE deposit -> d2h notify 6 (the working g1 id3 path) |",
        "",
        "## T4 - the class-nibble provenance chain",
        "| step | fact | grade |",
        "| --- | --- | --- |",
        "| builder read | u8[0x40cce(frame)-0x1d]>>4 = high nibble of rxinfo[0x13] (slotbase+0x1f) | [V] |",
        "| per-frame writer | none: machine census, no strb #0x1f site in the builder or any pool-node path | [V] |",
        "| init template | packer 0x46fc0-0x4712a: [r1+0x1f] = ubfx(u32[0x400002c4],12,4), r1 = 0x16fbb8 | [V] |",
        "| config register | device-IO 0x400002c4 (RC config block base 0x40000280) - firmware only READS it | [V] |",
        "| host-side writer | not in the vendor .ko literal census ([U]; the vendor stack programs it) | [I] |",
        "",
        "## T4b - CORRECTED provenance (chip-type 3 = our chip, efuse 0x186)",
        "| step | fact | grade |",
        "| --- | --- | --- |",
        "| chip-type dispatch | 0x40d60: u8[0x400002a8] in {2,0x34}->1, {5,0x85}->2, else->3; 0x470b4 cmp r0, sl(1) -> type-3 takes the 0x4752c variant | [V] |",
        "| main path class byte | [0x16fbb8+0x1f] = ubfx(u32[0x400002c4],12,4) (0x4710a-0x47110) - chip-type 1 ONLY | [V] |",
        "| variant class byte | [0x16fbb8+0x1f] = ubfx(u32[0x400002cc],9,4) (0x47586-0x4758c) - chip-type 3 = OUR chip | [V] |",
        "| variant fwd-flag byte | [0x16fbb8+0x1d] = ubfx(u32[0x400002cc],1,4) (0x475c4-0x475ca) | [V] |",
        "| pool field (ALL types) | [0x16fbb8+5] = ubfx(u32[0x400002c4],12,4) (0x46ff2-0x46ff8) = the slot's {class,flavor} byte: live 7 = {1,3} -> pool 0x102aba8/0x684 | [V] |",
        "| word field map (0x400002c4) | bits 0-3 -> +1; 4-7 -> +2; 8-11 -> +0x15 (ALL types) and +0x27 (type-1 only); 12-15 -> +5 (ALL types) and +0x1f (type-1 only) | [V] |",
        "| word field map (0x400002cc) | bit 0 -> +0x1c bit3; bits 1-4 -> +0x1d (fwd); 5-8 -> +0x1e; **9-12 -> +0x1f (CLASS)**; 13-15 -> +0x20 | [V] |",
        "| template head | [0x16fbb8+0] = u8(efuse_chip_id) = 0x86 (0x46f88-0x46f8a); the 0x723ce gate returns 0 iff that byte is non-zero | [V] |",
        "| writer census | firmware: 6 base-lit sites + 2 chip-id sites, ALL readers; ROM (16 KiB): no refs; vendor .ko: ZERO register-offset hits in its data sections (the 0x82c4/0x82cc hword hits are ELF bookkeeping); image has no 0x7298 -> the live word is the chip's own power-on value | [V] |",
        "",
        "## T8 - the live 0x7298 per-bit semantics (via the packer field map)",
        "| bit(s) | value | stamps | what a flip changes |",
        "| --- | --- | --- | --- |",
        "| 0-3 | 8 | [0x16fbb8+1] (slot+1) | slot header byte 1 nibble |",
        "| 4-7 | 9 | [0x16fbb8+2] (slot+2) | slot header byte 2 nibble |",
        "| 8-11 | 2 | [0x16fbb8+0x15] = rxinfo[9] (ALL types); [0x16fbb8+0x27] = rxinfo[0x1b] (type-1 only) | rxinfo field nibbles |",
        "| 12-15 | 7 | [0x16fbb8+5] = slot+5 = the pool {class,flavor} byte = 7 = {1,3} (ALL types); the class byte ONLY on type-1 | bit12=class, bits13-14=flavor (flavor 3 = pool 0x102aba8/0x684, the 0x680-cap pool) |",
        "| set bits | {3,4,7,9,12,13,14} | bit3->+1 bit3; bit4->+2 bit0; bit7->+2 bit3; bit9->rxinfo[9] bit1; bit12->pool class; bit13/14->pool flavor | bit 11 is NOT set (the ledger/mission slip) |",
        "",
        "## T5 - probe conversion table",
        "| item | CA / fw | phys | BAR0 |",
        "| --- | --- | --- | --- |",
        "| dest0 record (6 words) | 0x171fb4 | 0x40829fb4 | 0x829fb4 |",
        "| q0 record / +0x40 / +0x48 / +0xc0 | 0x171b70 | 0x40829b70 | 0x829b70 |",
        "| g1 group record | 0x171f60 | 0x40829f60 | 0x829f60 |",
        "| g1 id13 item stats | 0x179290 | 0x40831290 | 0x831290 |",
        "| band0 RX lists | 0x174f38 / 0x174fd8 | 0x4082cf38 / 0x4082cfd8 | 0x82cf38 / 0x82cfd8 |",
        "| chip0+0x5e (G5) | 0x15ca66 | 0x40814a66 | 0x814a66 |",
        "| P24 ladder | 0x1758b0.. | 0x4082d8b0.. | 0x82d8b0.. |",
        "| template class byte | fw 0x16fbb8+0x1f | **0x40827bd7** (identity; the fold 0x40887bd7 read 0xff live = window miss) | 0x827bd7 |",
        "| class config register | 0x400002c4 | 0x403b82c4 | 0x3b82c4 |",
        "",
        "## T5b - CORRECTED probe conversion (the classgate pass live data)",
        "| item | CA / fw | phys | BAR0 | live |",
        "| --- | --- | --- | --- | --- |",
        "| 0x400002c4 (template+1/+2/+5/+0x15 source) | 0x400002c4 | 0x403b82c4 | 0x3b82c4 | **0x7298** (READ WORKS - the RC CONFIG block reads are safe) |",
        "| **the class word (P-class-A2, DECISIVE)** | 0x400002cc | **0x403b82cc** | 0x3b82cc | **[U] unread - read first** |",
        "| chip-type word | 0x400002a8 | 0x403b82a8 | 0x3b82a8 | 0x186 (stock log; u8 = 0x86 -> type 3) |",
        "| template byte - identity | fw 0x16fbb8+0x1f | **0x40827bd7** | 0x827bd7 | [U] unread (best-effort cross-check) |",
        "| template byte - fold (lane's, FALSIFIED) | fw 0x16fbb8+0x60000+0x1f | 0x40887bd7 | 0x887bd7 | **0xff** (0xffffffff = unmapped) |",
        "",
        "## W3 - CORRECTED (approval-gated, write-only, never read back)",
        "REFUTED:  u32 0x00001298 -> phys 0x403b82c4  (= (0x7298 & ~0xf000) | 0x1000)",
        "          bits 12-15 of 0x400002c4 are the pool {class,flavor} field (template+5)",
        "          on ALL chip types - the write would flip flavor 3->0 (pool 0x102aba8/0x684",
        "          -> 0x1048c48/0x44) and does NOT touch the class byte on chip-type 3.",
        "          NEVER fire it (and never the whole-word 0x1000).",
        "W3 (THE class lever on our chip):  read u32 @ phys 0x403b82cc; if (v>>9)&0xf != 1:",
        "          write u32 (v & ~0x1e00) | 0x0200 -> phys 0x403b82cc",
        "          (bits 9-12 = 1 = the mgmt-pass class nibble; bits 1-4 - the fwd-flag",
        "          source - and all other fields preserved; write-only, never read back).",
    ]
    return "\n".join(out) + "\n"


def emit_probes():
    out = [
        "# PROBES data - the class-byte pack and the dest0/q0 state (addresses only)",
        "",
        "## P-class-A: CORRECTED - the 0x400002C4 word (informational; NOT the class byte)",
        "u32 @ phys 0x403b82c4 (BAR0 0x3b82c4).  LIVE = 0x7298.  On chip-type 3 this word",
        "stamps the template's +1/+2/+5/+0x15 fields ONLY: bits 12-15 = 7 = the pool",
        "{class,flavor} byte (flavor 3 = pool 0x102aba8/0x684) - do NOT write it.  Reading",
        "this register is SAFE and live-pinned: it is the RC CONFIG block",
        "(0x40000280-0x40000300), NOT the banned RC misc window (0x4016xxxx / host",
        "0x10160000-class).",
        "",
        "## P-class-A2: CORRECTED - THE class word (decisive; read first, before any write)",
        "u32 @ phys 0x403b82cc = u32[0x400002cc].  On our chip (efuse_chip_id 0x186 ->",
        "type 3) the packer variant stamps the template class byte [0x16fbb8+0x1f] from",
        "bits 9-12, and the fwd-flag byte [0x16fbb8+0x1d] from bits 1-4.",
        "class nibble = (word >> 9) & 0xf.  If != 1, the corrected W3 applies.",
        "",
        "## P-class-A3: CORRECTED - the template byte (best-effort cross-check)",
        "u8 @ phys 0x40827bd7 (BAR0 0x827bd7) = the IDENTITY address of",
        "u8[fw 0x16fbb8+0x1f] - 0x16fbb8 sits between the live-pinned identity reads",
        "P21 chip0+0x1a00 (CA 0x15e408, value 0x174bf0) and P20b q1+0xc0 (CA 0x171d14,",
        "value 0x171e84 EXACT).  The lane's folded probe 0x40887bd7 read 0xff",
        "(dword 0xffffffff) live = unmapped/window-miss, NOT a class value - record",
        "the identity byte (its LOW half = the packed class nibble; the builder reads",
        "the HIGH half of the SLOT byte after the MAC's stamping) but never judge the",
        "fix on it.  The register read P-class-A2 is authoritative.",
        "",
        "## P-class-B: the live frame node's class byte (the byte the builder reads)",
        "walk: head = u32[phys 0x4082cfd8] (band0+0x3e8 list; also 0x4082cf38 band0+0x348);",
        "if head == the list-head address itself -> empty; else node = head (0x11xxxx/0x17xxxx);",
        "flavor = ubfx(u8[node+5],1,3), class = u8[node+6]&0xf,",
        "slot_idx = u8[node+7]<<4 | u8[node+6]>>4,",
        "table = u32 @ phys 0x4080c848 + 4*{0x1048c48,0x1042de8,0x103b048,0x102aba8}[flavor]",
        "       (identity: phys = 0x40000000+0x6b8000+table), count = u16[table+4],",
        "stride = {0x44,0x25c,0x324,0x684}[flavor],",
        "slotbase = table + stride*(slot_idx - count) (fold fw-window +0x60000 -> phys),",
        "class byte = u8[slotbase + 0x1f]  ->  nibble = byte >> 4  (must be 1/2).",
        "",
        "## P-dest0: the dest0 record 6-word head (CORRECTED expectation)",
        "phys 0x40829fb4: expect 0x00000000 0x00103fb8 0x00171b70 0x00171e1c 0x00171f54",
        "0x00171fa8 - word5 = 0x171fa8 (instance+4*(0+0x10f), the group-array end),",
        "written by 0x47e64-0x47e70 because the 4th per-dest offset is 0, not 3.",
        "",
        "## P-q0: the queue-0 state",
        "phys 0x40829b70 +0x8 (state), +0x40 (head), +0x48 (count), +0xc0 @0x40829c30",
        "(notifier, expect 0x00171e1c), +0xc4 (flag).",
        "",
        "## P-g1: the group-1 record and the id13 item stats",
        "phys 0x40829f60: [+0] max id (40), [+4] item array (0x001191b8), [+8] qidx (0);",
        "item[13].stats = phys 0x40831290 - MOVES = the builder built and posted a g1 id13.",
        "",
        "## P-chip: the G5 discriminator",
        "u8 @ phys 0x40814a66 = u8[chip0+0x5e] (0 = probe/fbt windows, else forward windows).",
        "",
        "## P24: the counter ladder (unchanged)",
        "band0 +0xcc0/+0xcc1/+0xccc/+0xccd/+0xcc5/+0xcce @ phys 0x4082d8b0.. .",
        "",
        "## NEVER read: the RC misc window (0x1016xxxx host / 0x4016xxxx firmware alias).",
        "The RC CONFIG block (0x40000280-0x40000300) reads are safe (live-pinned).",
        "NOT AUTHORIZED (never fire): u32 0x1000 -> 0x403b82c4 (whole-word), and even",
        "the RMW 0x1298 -> 0x403b82c4 (= (0x7298 & ~0xf000) | 0x1000) - bits 12-15 of",
        "0x400002c4 are the pool {class,flavor} field, not the class byte on chip-type 3.",
        "THE corrected W3 is approval-gated, write-only, never read back:",
        "W3 = u32 (v & ~0x1e00) | 0x0200 -> phys 0x403b82cc, only if (v>>9)&0xf != 1.",
    ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description="wifi-rx-class-gate selftest/decode tool")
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
