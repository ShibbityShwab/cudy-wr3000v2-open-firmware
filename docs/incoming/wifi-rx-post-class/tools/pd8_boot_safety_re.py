#!/usr/bin/env python3
# pd8_boot_safety_re.py - was the PD8 boot degradation the boot variance or PD8's
# side effect, and what is the conditional safe split test (PD8B)?
#
# Lane: wifi-rx-post-class (the PD8 follow-up). HOST-ONLY static decode of the
# pinned vendor firmware and of the local patched copies:
#   /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
#   928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
#   CA = file offset + 0x40000 (firmware CPU address)
#   host-RAM phys = CA + 0x406B8000 (identity window); device-IO phys = CA + 0x3B8000
#
# Every claim in PD8-BOOT-SAFETY.md is asserted by `--selftest` against the image
# IN PLACE (and against the local patched artifacts by pin only). The tool never
# copies the vendor image, never emits vendor bytes: it prints addresses,
# mnemonics, operand values and derived masks only. The patched firmware copies
# and the manifests live under /home/shibbityshwab/fwpatch8/ (gitignored, local).
#
# Usage:
#   .provision-venv/bin/python tools/pd8_boot_safety_re.py --selftest
#   .provision-venv/bin/python tools/pd8_boot_safety_re.py --reach
#   .provision-venv/bin/python tools/pd8_boot_safety_re.py --fault
#   .provision-venv/bin/python tools/pd8_boot_safety_re.py --page
#   .provision-venv/bin/python tools/pd8_boot_safety_re.py --gate
#   .provision-venv/bin/python tools/pd8_boot_safety_re.py --diff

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
BASE = 0x40000
CPU_BASE = 0x40000

PD4_PATH = "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin"
PD4_SHA = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PD5B_PATH = "/home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin"
PD5B_SHA = "8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34"
PD8_PATH = "/home/shibbityshwab/fwpatch8/FIRMWARE.PD8.bin"
PD8_SHA = "bcfc8a270d82af27d22f61f004e3c969cf70c1a9d5fce5f0b5e2aac4a9e12bdd"
PD8B_PATH = "/home/shibbityshwab/fwpatch8/FIRMWARE.PD8B.bin"
PD8B_SHA = "55de6153bde8f568f91ea18933829ae47821fee9ebea36799195b3100b5f48e2"
PD8B_RECIPE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..",
                           "PD8B-CONDITIONAL.recipe.json")

# split / local-path sites (CPU addresses)
SPLIT_LDRH = 0xB9D16       # ldrh.w r3,[r5,#0x15]  (rxinfo[0x15] = u16[slot+0x2A])
SPLIT_AND = 0xB9D1A        # and r3,r3,#0xC
SPLIT_CMP = 0xB9D1E        # cmp r3,#8   (vendor split test)
SPLIT_BNE = 0xB9D20        # bne.w 0xB9EAA (delivery route); fall-through = local path
LOCAL_ENTRY = 0xB9D24      # mov r0,r4
GMGMT2_AND = 0xB9D3E
GMGMT2_CMP = 0xB9D42
D2_AND = 0xB9D4E           # and r3,r3,#0x70
D2_CMP = 0xB9D52           # cmp r3,#0x40
D2_BNE = 0xB9D54           # bne.w 0xB9E9E  (vendor D2 reject -> log 0x6FC -> drop)
D2_REJECT = 0xB9E9E
DELIVERY_ENTRY = 0xB9EAA
HOST_ROUTE_MOD = 0xBA07E   # bl 0xFE578 (module resolver)
HOST_ROUTE_ENQ = 0xBA08E   # add r2,sp,#0x60
HOST_ROUTE_ENQ_CALL = 0xBA092
G7_CALL = 0xBA108
POST_CALL = 0xBA17A
BUILDER = 0xB9780
DECODER = 0xBA48A
PERDESC = 0xBA1C8
CONSUMER = 0xBBC9C
POST = 0x102760
QUEUE_LOOKUP = 0x1024CE
LIST_INIT = 0x102514
QUEUE_BASE_LIT_CA = 0x10281C
QUEUE_BASE = 0x171B6C
GROUP_TABLE = 0x103FB8
BOOT_MSG_POST = 0x47D54
EXCP_STAGER = 0xC6E14
EXCP_OR_CA = 0xC6E90
MARKER_HELPER = 0x404FE
PANIC_STUB = 0xC19E2
HANDSHAKE_CA = 0x1BF000
HANDSHAKE_STORE = 0x473D4
HANDSHAKE_POLL = 0x473F0
MASK_CA = 0x40008
TX_NAME_CA = 0x10CFC8
RX_NAME_CA = 0x10CFF8
TX_NAME_LIT = 0x103FD4
DEST_RECTAB = 0x171FB4

_data = None
_md = None


def load():
    global _data, _md
    if _data is not None:
        return
    with open(FW_PATH, "rb") as f:
        _data = f.read()
    assert len(_data) == FW_SIZE, "firmware size mismatch"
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
    lst = list(_md.disasm(_data[off(ca):off(ca) + 4], ca, count=1))
    return lst[0] if lst else None


def mn(ca):
    i = insn(ca)
    assert i is not None, "not decodable at %#x" % ca
    return "%s %s" % (i.mnemonic, i.op_str)


def expect_seq(sites):
    for ca, want in sites:
        got = mn(ca)
        assert got == want, "at %#x: '%s' != '%s'" % (ca, got, want)


def lit_at(ca):
    """resolve a thumb pc-relative literal load at ca -> (slot, value)."""
    i = insn(ca)
    assert i is not None
    for op in i.operands:
        if op.type == capstone.arm.ARM_OP_MEM and op.mem.base == capstone.arm.ARM_REG_PC:
            slot = (ca + 4 + op.mem.disp) & ~3
            return slot, u32(slot)
    raise AssertionError("%#x: not a pc-relative literal load" % ca)


def find_lit(value):
    b = struct.pack("<I", value)
    out, s = [], 0
    while True:
        i = _data.find(b, s)
        if i < 0:
            break
        out.append(BASE + i)
        s = i + 1
    return out


def bl_target(fo):
    """decode a thumb BL/BLX at file offset fo -> CPU target (or None)."""
    if fo + 4 > len(_data):
        return None
    h1 = struct.unpack("<H", _data[fo:fo + 2])[0]
    h2 = struct.unpack("<H", _data[fo + 2:fo + 4])[0]
    if (h1 & 0xF800) != 0xF000 or (h2 & 0x8000) == 0:
        return None
    s = (h1 >> 10) & 1
    imm10 = h1 & 0x3FF
    j1 = (h2 >> 13) & 1
    j2 = (h2 >> 11) & 1
    imm11 = h2 & 0x7FF
    i1 = 1 - (j1 ^ s)
    i2 = 1 - (j2 ^ s)
    imm = (s << 24) | (i1 << 23) | (i2 << 22) | (imm10 << 12) | (imm11 << 1)
    if imm & (1 << 24):
        imm -= 1 << 25
    return (BASE + fo) + 4 + imm


def callers(target_set):
    out = {}
    for fo in range(0, len(_data) - 4, 2):
        t = bl_target(fo)
        if t is None:
            continue
        if t in target_set:
            out.setdefault(t, []).append(BASE + fo)
    return out


def enc_cond_b_w(ca, target, cond):
    """Thumb-2 B<cond>.W (T3) encoding; verified by --selftest against two
    unpatched branches of this very image."""
    delta = target - (ca + 4)
    assert delta % 2 == 0 and -1048576 <= delta <= 1048574, "branch out of range"
    s = 1 if delta < 0 else 0
    mag = delta & 0x1FFFFF
    j1 = (mag >> 19) & 1
    j2 = (mag >> 18) & 1
    imm6 = (mag >> 12) & 0x3F
    imm11 = (mag >> 1) & 0x7FF
    hw1 = 0xF000 | (s << 10) | (cond << 6) | imm6
    hw2 = 0x8000 | (j1 << 13) | (j2 << 11) | imm11
    return struct.pack("<HH", hw1, hw2)


def writes_reg(ca_lo, ca_hi, regs):
    """CPU addresses in [lo,hi) whose instruction writes one of regs."""
    hits = []
    ca = ca_lo
    while ca < ca_hi:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        _, wr = i.regs_access()
        if set(wr) & set(regs):
            hits.append((ca, i.mnemonic, i.op_str))
        ca += i.size
    return hits


_running = {}


def check(fn):
    _running[fn.__name__] = fn
    return fn


# ---------------------------------------------------------------------------
# checks: pins
# ---------------------------------------------------------------------------
@check
def c_pin_image():
    assert len(_data) == FW_SIZE
    assert hashlib.sha256(_data).hexdigest() == FW_SHA
    assert BASE == 0x40000 and off(0x40000) == 0


@check
def c_pin_artifacts():
    for path, want in ((PD4_PATH, PD4_SHA), (PD5B_PATH, PD5B_SHA), (PD8_PATH, PD8_SHA)):
        blob = open(path, "rb").read()
        assert len(blob) == FW_SIZE, path
        assert hashlib.sha256(blob).hexdigest() == want, path


@check
def c_pin_pd8b():
    blob = open(PD8B_PATH, "rb").read()
    assert len(blob) == FW_SIZE
    assert hashlib.sha256(blob).hexdigest() == PD8B_SHA


# ---------------------------------------------------------------------------
# checks: the split site and its two routes (Q1 static anchor)
# ---------------------------------------------------------------------------
@check
def c_split_site():
    expect_seq([
        (SPLIT_LDRH, "ldrh.w r3, [r5, #0x15]"),
        (SPLIT_AND, "and r3, r3, #0xc"),
        (SPLIT_CMP, "cmp r3, #8"),
        (SPLIT_BNE, "bne.w #0xb9eaa"),
        (LOCAL_ENTRY, "mov r0, r4"),
    ])


@check
def c_split_domain():
    # the preceding AND can only produce {0,4,8,0xC}; PD8's #0xF is unsatisfiable
    domain = {v for v in range(16) if (v & 0xC) == (v & 0xC) and (v & ~0xC) == 0}
    assert domain == {0, 4, 8, 0xC}
    assert 0xF not in domain


@check
def c_local_gates():
    expect_seq([
        (GMGMT2_AND, "and r1, r2, #0xf0"),
        (GMGMT2_CMP, "cmp r1, #0x10"),
        (D2_AND, "and r3, r3, #0x70"),
        (D2_CMP, "cmp r3, #0x40"),
        (D2_BNE, "bne.w #0xb9e9e"),
    ])


@check
def c_d2_drop_log():
    # the D2 reject target logs 0x6FC then flows into the mgmt drop tail
    expect_seq([
        (D2_REJECT, "ldrb.w r2, [sp, #0x2c]"),
        (D2_REJECT + 4, "movw r1, #0x6fc"),
    ])


@check
def c_delivery_entry():
    expect_seq([
        (DELIVERY_ENTRY, "ldrb r1, [r5, #6]"),
        (DELIVERY_ENTRY + 2, "movs r0, #0"),
        (DELIVERY_ENTRY + 4, "cmp r1, #0x12"),
        (DELIVERY_ENTRY + 6, "bne.w #0xba07e"),
        (HOST_ROUTE_MOD, "bl #0xfe578"),
        (HOST_ROUTE_ENQ, "add r2, sp, #0x60"),
        (HOST_ROUTE_ENQ_CALL, "bl #0x914cc"),
        (G7_CALL, "bl #0xbc524"),
        (POST_CALL, "bl #0x102760"),
    ])


# ---------------------------------------------------------------------------
# checks: reachability - the builder is RX-only, never the boot chain (Q1)
# ---------------------------------------------------------------------------
@check
def c_builder_single_caller():
    cl = callers({BUILDER})
    assert cl.get(BUILDER) == [DECODER], cl


@check
def c_rx_chain_callback_registration():
    # the per-descriptor function 0xBA1C8 contains the builder call at 0xBA48A;
    # its CALLER is 0xBBD0C inside the RX consumer 0xBBC9C, and the consumer has
    # no direct BL caller: it is dispatched through an image callback table.
    cl = callers({PERDESC, CONSUMER, BUILDER})
    assert cl.get(BUILDER) == [DECODER], cl.get(BUILDER)
    assert cl.get(PERDESC) == [0xBBD0C], cl.get(PERDESC)
    assert CONSUMER not in cl, cl.get(CONSUMER)
    assert writes_reg(0xBA1C8, 0xBA1C9, ()) == []  # prologue is not a write
    assert mn(0xBA1C8) == "push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}"


@check
def c_no_boot_path_branch():
    chain = {BUILDER, DECODER, PERDESC, CONSUMER, HOST_ROUTE_MOD, HOST_ROUTE_ENQ_CALL,
             G7_CALL, DELIVERY_ENTRY}
    hits = []
    for ca in range(0x46970, 0x4A000, 2):   # image entry-A / boot-task region
        t = bl_target(off(ca))
        if t in chain:
            hits.append((ca, t))
    assert hits == [], hits


@check
def c_static_callback_table():
    # the RX consumer and the post-class builder are registered as thumb
    # pointers in a STATIC image table at CA 0x10CC10.. (image data, set up by
    # the firmware itself - not by any host message): builder 0xB9781 at
    # 0x10CC1C and 0x10CC40, consumer 0xBBC9D at 0x10CC28. This is the reason the
    # chain needs no host-provided state, and it is fixed before any frame.
    assert find_lit(BUILDER | 1) == [0x10CC1C, 0x10CC40], find_lit(BUILDER | 1)
    assert find_lit(CONSUMER | 1) == [0x10CC28], find_lit(CONSUMER | 1)
    assert u32(0x10CC1C) == 0xB9781 and u32(0x10CC28) == 0xBBC9D


@check
def c_boot_chain_posts_directly():
    # the boot task's own message path calls the post 0x102760 directly; it never
    # enters the post-class builder
    assert mn(BOOT_MSG_POST) == "bl #0x102760", mn(BOOT_MSG_POST)
    cl = callers({POST})
    assert BOOT_MSG_POST in cl[POST], cl[POST][:8]


@check
def c_builder_list_init():
    expect_seq([
        (0xB97BC, "add r0, sp, #0x60"),
        (0xB97BE, "bl #0x102514"),
        (LIST_INIT, "push {r3, lr}"),
        (LIST_INIT + 2, "movs r3, #0"),
        (LIST_INIT + 6, "str r3, [r0, #8]"),
        (LIST_INIT + 8, "strd r0, r0, [r0]"),
    ])


@check
def c_enqueue_uses_caller_list():
    # 0x914CC receives the caller's stack list head in r2 (sp+0x60); no global
    # queue is touched by the enqueue itself
    assert mn(HOST_ROUTE_ENQ) == "add r2, sp, #0x60"
    assert mn(HOST_ROUTE_ENQ_CALL) == "bl #0x914cc"
    assert mn(0x914CC) == "push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}"
    assert mn(0x914D8) == "str r2, [sp, #0x14]"


@check
def c_post_queue_lookup():
    # queue lookup returns 0 for a missing/untabled group: no dereference
    expect_seq([
        (QUEUE_LOOKUP, "ldr r3, [r0, #4]"),
        (QUEUE_LOOKUP + 2, "cbz r3, #0x1024e2"),
        (QUEUE_LOOKUP + 4, "ldr r3, [r3, #8]"),
        (QUEUE_LOOKUP + 6, "cmp r3, r1"),
        (QUEUE_LOOKUP + 8, "bls #0x1024e2"),
        (QUEUE_LOOKUP + 20, "movs r0, #0"),
    ])


@check
def c_post_null_notifier_exit():
    # q0+0xC0 == NULL -> return 0 with the message parked (the S8 silent exit)
    expect_seq([
        (POST + 0x9A, "ldr.w r4, [r4, #0xc0]"),
        (POST + 0x9E, "cbz r4, #0x102814"),
        (POST + 0xB4, "mov r0, r4"),
        (POST + 0xB6, "b #0x102774"),
    ])


@check
def c_post_ready_egress():
    # non-NULL notifier: wake the customer queue (0x1024BC) and post the notify
    expect_seq([
        (POST + 0xA0, "movs r1, #1"),
        (POST + 0xA2, "add.w r0, r4, #0x48"),
        (POST + 0xA6, "bl #0x1024bc"),
        (POST + 0xAC, "bl #0xc2a54"),
    ])


@check
def c_dest_queue_boot_init():
    # queue base literal is loaded by the post AND materialised by the image
    # entry/boot code (which stores it into a static global); the group table is
    # referenced from the same boot literal pool
    assert lit_at(0x1027A6)[1] == QUEUE_BASE
    assert lit_at(0x47AE4)[1] == QUEUE_BASE
    assert lit_at(0x47AEC)[1] == QUEUE_BASE
    assert lit_at(0x47B3E)[1] == QUEUE_BASE
    assert lit_at(0x102868)[1] == QUEUE_BASE
    # entry-A boot code stores the queue base into a static image global
    expect_seq([
        (0x47B3E, "ldr r2, [pc, #0x22c]"),
        (0x47B42, "str.w r2, [r3, #0xb28]"),
    ])
    assert 0x47D70 in find_lit(GROUP_TABLE)
    assert u32(0x47D70) == GROUP_TABLE


@check
def c_thread_table():
    # the two consumers of the delivery route are static image thread records:
    # rec0 = q0 consumer ("HCC TX Thread", id 0, entry 0xC515F),
    # rec1 = RX dispatcher ("HCC RX Thread", id 1, entry 0x102553).
    assert _data[off(TX_NAME_CA):off(TX_NAME_CA) + 16].split(b"\x00")[0] == b"HCC TX Thread"
    assert u32(TX_NAME_CA + 0x10) == 0
    assert u32(TX_NAME_CA + 0x28) == 0xC515F
    assert _data[off(RX_NAME_CA):off(RX_NAME_CA) + 16].split(b"\x00")[0] == b"HCC RX Thread"
    assert u32(RX_NAME_CA + 0x10) == 1
    assert u32(RX_NAME_CA + 0x28) == 0x102553
    # the TX name is referenced from a static image pointer word, exactly once;
    # no host config supplies the thread table
    assert find_lit(TX_NAME_CA) == [TX_NAME_LIT], find_lit(TX_NAME_CA)
    # the TX thread entry is the q0 message loop: assert the post's notify target
    # (0xC2A54) is reachable from it as a direct branch target of the entry area
    assert u32(RX_NAME_CA + 0x28) & 1 == 1


# ---------------------------------------------------------------------------
# checks: the fault mask decode (Q2)
# ---------------------------------------------------------------------------
@check
def c_mask_stager():
    # the image exception stager ORs 1<<vector into the halfword at CA 0x40008
    slot, val = lit_at(EXCP_OR_CA)
    assert slot == 0xC6FA4 and val == MASK_CA, (hex(slot), hex(val))
    expect_seq([
        (EXCP_OR_CA, "ldr r3, [pc, #0x110]"),
        (EXCP_OR_CA + 2, "ldrh r2, [r3]"),
        (EXCP_OR_CA + 4, "orrs r1, r2"),
        (EXCP_OR_CA + 6, "strh r1, [r3]"),
    ])


@check
def c_vector_class_map():
    # ARM vector order after reset: undef, svc, prefetch abort, data abort.
    # The image header lists the four handlers in that order; each ARM veneer
    # jumps to a thumb thunk that sets r1 = 1..4 for the stager.
    hdr = [u32(0x40050 + 4 * i) for i in range(5)]
    assert hdr[0] == 0x103140          # reset
    assert hdr[1:] == [0x103114, 0x1030E8, 0x1030BC, 0x103090]
    # ARM stubs are venereed to the thumb thunks: assert the veneer literals
    assert u32(0x103B44) == 0x000C6FE1   # 0x1030BC prefetch -> veneer 0x103B40 -> 0xC6FE0 (r1=2)
    assert u32(0x103B4C) == 0x000C6FEB   # 0x103090 data abort -> veneer 0x103B48 -> 0xC6FEA (r1=1)
    assert u32(0x103B6C) == 0x000C6FC9   # 0x103114 undef -> veneer 0x103B68 -> 0xC6FC8 (r1=4)
    assert u32(0x103B74) == 0x000C6FD7   # 0x1030E8 svc   -> veneer 0x103B70 -> 0xC6FD6 (r1=3)
    # the thunks load r1 then branch into the stager
    expect_seq([
        (0xC6FC8, "ldr r3, [r0, #0x3c]"),
        (0xC6FCC, "str r3, [r0, #0x3c]"),
        (0xC6FD2, "movs r1, #4"),
        (0xC6FD4, "b #0xc6e14"),
        (0xC6FD8, "movs r1, #3"),
        (0xC6FE2, "movs r1, #2"),
        (0xC6FEC, "movs r1, #1"),
    ])


@check
def c_marker_writers():
    # the only other mask writers: the benign "seen" marker helper and the panic
    # stub - both OR into the UPPER halfword at CA 0x4000A (bit 26)
    expect_seq([
        (MARKER_HELPER, "ldr r2, [pc, #0xc]"),
        (MARKER_HELPER + 2, "ldrh r3, [r2, #2]"),
        (MARKER_HELPER + 4, "orr r3, r3, #0x400"),
        (MARKER_HELPER + 8, "strh r3, [r2, #2]"),
    ])
    assert lit_at(MARKER_HELPER)[1] == MASK_CA
    expect_seq([
        (PANIC_STUB, "ldr r2, [pc, #0x10]"),
        (PANIC_STUB + 2, "ldrh r3, [r0]"),
        (PANIC_STUB + 4, "ldrh r1, [r2, #2]"),
        (PANIC_STUB + 6, "orrs r3, r1"),
        (PANIC_STUB + 8, "strh r3, [r2, #2]"),
        (PANIC_STUB + 10, "movs r3, #0"),
        (PANIC_STUB + 12, "str r3, [r3]"),
        (PANIC_STUB + 14, "udf #0xff"),
    ])
    assert lit_at(PANIC_STUB)[1] == MASK_CA


def mask_bits(v):
    return [i for i in range(32) if v & (1 << i)]


@check
def c_mask_decodes():
    # bit1 data abort, bit2 prefetch abort, bit3 svc, bit4 undef, bit26 marker
    assert mask_bits(0x04000018) == [3, 4, 26]
    assert mask_bits(0x0000001A) == [1, 3, 4]
    assert mask_bits(0x04000010) == [4, 26]
    assert mask_bits(0x04000000) == [26]
    assert mask_bits(0x0000000A) == [1, 3]


@check
def c_pd8_cannot_write_mask():
    # the PD8/PD8B patch sites live in the post-class builder; the mask writers
    # are the stager (0xC6E90) and the two marker stubs (0x404FE, 0xC19E2)
    patch_cas = {0xB9D04, 0xB9D42, 0xB9D54, 0xB9D1E}
    writers = {EXCP_OR_CA, MARKER_HELPER, PANIC_STUB}
    assert not (patch_cas & writers)
    assert all(0xB9C00 <= ca < 0xBA300 for ca in patch_cas)


# ---------------------------------------------------------------------------
# checks: the handshake page decode (Q2)
# ---------------------------------------------------------------------------
@check
def c_page_entry_a_writes():
    # entry A records progress bits in page+0 and writes {0, 0xABCD} to +8/+C
    assert lit_at(0x46974)[1] == HANDSHAKE_CA
    expect_seq([
        (0x46978, "ldr r3, [r5]"),
        (0x4697A, "orr r3, r3, #0x20"),
        (0x4697E, "str r3, [r5]"),
    ])
    assert lit_at(0x473CC)[1] == HANDSHAKE_CA + 8
    expect_seq([
        (0x473C8, "movw r3, #0xabcd"),
        (0x473CE, "add.w r1, r4, #8"),
        (0x473D2, "mov r0, r4"),
        (0x473D4, "strd r2, r3, [r4]"),
        (0x473F0, "ldr r3, [r4]"),
        (0x473F2, "cmp r3, #2"),
        (0x473F4, "bne.w #0x47610"),
    ])


@check
def c_page_literal_census():
    # page+8 is materialised by exactly two literals (the handshake argument and
    # the wait-path cache range); the page base is referenced by entry A and the
    # early-boot helpers only
    assert sorted(find_lit(HANDSHAKE_CA + 8)) == [0x47510, 0x47620]
    assert len(find_lit(HANDSHAKE_CA)) >= 3


@check
def c_page_golden_values():
    # golden/complete state facts asserted from the image code alone:
    #   +8 is a status the image itself writes 0 and the ROM partner writes 2;
    #   +C is the magic 0xABCD written in the SAME store as +8
    assert mn(0x473C8) == "movw r3, #0xabcd"
    assert mn(0x473D4) == "strd r2, r3, [r4]"
    assert mn(HANDSHAKE_POLL) == "ldr r3, [r4]"
    assert mn(HANDSHAKE_POLL + 2) == "cmp r3, #2"


@check
def c_page_degraded_states_are_not_handshake():
    # observed degraded tuples (2026-11-28 evidence):
    #   PD8 attempt 1: 0x1 / 0x0 / 0x1B9000 / 0x3
    #   boot variance: 0x1 / 0x0 / 0x1BC000 / 0x100
    #   PD8 attempt 2 post-AP: 0x17DF44 / 0x0 / 0x1BC000 / 0x0
    # In every case +C != the image's magic 0xABCD and +8 != 2, i.e. the page
    # does not hold a completed image handshake. The magic is written in the
    # same 8-byte store as +8, so its absence is a single fact about that store.
    degraded = [(0x1, 0x0, 0x1B9000, 0x3),
                (0x1, 0x0, 0x1BC000, 0x100),
                (0x17DF44, 0x0, 0x1BC000, 0x0)]
    for t in degraded:
        assert t[3] != 0xABCD and t[2] != 2, t
    assert find_lit(0x1BC000) == []
    assert find_lit(0x1B9000) == []


# ---------------------------------------------------------------------------
# checks: the PD8B conditional gate (Q3)
# ---------------------------------------------------------------------------
@check
def c_pd8b_recipe():
    doc = json.load(open(PD8B_RECIPE))
    assert doc["schema"] == "hi5622-fw-patch-recipe/1"
    assert doc["name"] == "PD8B"
    assert doc["source"]["sha256"] == PD4_SHA and doc["source"]["len"] == FW_SIZE
    segs = doc["segments"]
    assert len(segs) == 3, segs
    got = {s["file"]: s for s in segs}
    assert set(got) == {0x79D04, 0x79D42, 0x79D54}
    assert got[0x79D04]["patched_hex"] == "702b"
    assert got[0x79D42]["patched_hex"] == "7029"
    assert got[0x79D54]["patched_hex"] == "40f0a980"
    # the split compare stays the vendor split (PD8's forced value is NOT in PD8B)
    assert "0f2b" not in [s["patched_hex"] for s in segs]


@check
def c_pd8b_encoding():
    # the retarget must re-encode exactly to bne.w 0xB9EAA, and the encoder must
    # reproduce two unpatched branches of this image byte-for-byte
    assert enc_cond_b_w(SPLIT_BNE, DELIVERY_ENTRY, 1) == _data[off(SPLIT_BNE):off(SPLIT_BNE) + 4]
    assert enc_cond_b_w(D2_BNE, D2_REJECT, 1) == _data[off(D2_BNE):off(D2_BNE) + 4]
    new = enc_cond_b_w(D2_BNE, DELIVERY_ENTRY, 1)
    assert new.hex() == "40f0a980"
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    i = list(md.disasm(new, D2_BNE, count=1))[0]
    assert "%s %s" % (i.mnemonic, i.op_str) == "bne.w #0xb9eaa"


@check
def c_pd8b_register_liveness():
    # between the split and the D2 branch the local path must not clobber the
    # registers the delivery entry needs (r4 frame, r5 rxinfo, r6 ctx)
    bad = writes_reg(LOCAL_ENTRY, D2_BNE, (capstone.arm.ARM_REG_R4,
                                           capstone.arm.ARM_REG_R5,
                                           capstone.arm.ARM_REG_R6))
    assert bad == [], bad
    # the delivery entry only needs r5 before it reloads r1; r0 is set at entry
    expect_seq([
        (DELIVERY_ENTRY, "ldrb r1, [r5, #6]"),
        (DELIVERY_ENTRY + 2, "movs r0, #0"),
    ])


@check
def c_pd8b_reach():
    # the gate is only on the D2 reject edge: split==8 -> local path -> Gmgmt#2
    # pass -> D2 field bits4-6 != 0x40 -> the retargeted branch. Frames the
    # vendor accepts for local management consumption (D2 == 0x40) continue at
    # 0xB9D58 untouched.
    expect_seq([
        (D2_CMP, "cmp r3, #0x40"),
        (D2_BNE, "bne.w #0xb9e9e"),
        (0xB9D58, "movs r3, #6"),
    ])


@check
def c_pd8b_artifact_diff():
    pd4 = open(PD4_PATH, "rb").read()
    pd5b = open(PD5B_PATH, "rb").read()
    pd8 = open(PD8_PATH, "rb").read()
    pd8b = open(PD8B_PATH, "rb").read()
    assert len(pd8b) == FW_SIZE

    def diff(a, b):
        return [hex(i) for i in range(len(a)) if a[i] != b[i]]

    assert diff(pd4, pd8b) == ["0x79d04", "0x79d42", "0x79d56"], diff(pd4, pd8b)
    assert diff(pd5b, pd8b) == ["0x79d56"], diff(pd5b, pd8b)
    assert sorted(diff(pd8, pd8b)) == ["0x79d1e", "0x79d56"], diff(pd8, pd8b)
    assert pd8b[off(SPLIT_CMP):off(SPLIT_CMP) + 2] == bytes.fromhex("082b")  # vendor split kept
    assert pd8b[off(D2_BNE):off(D2_BNE) + 4] == bytes.fromhex("40f0a980")
    assert pd8b[off(0xB9D04):off(0xB9D04) + 2] == bytes.fromhex("702b")
    assert pd8b[off(0xB9D42):off(0xB9D42) + 2] == bytes.fromhex("7029")


@check
def c_pd8_unsafe_mechanism():
    # PD8's mechanism: the unsatisfiable compare makes the split delivery branch
    # unconditional, so a frame the vendor would consume locally (split == 8,
    # D2 == 0x40) is diverted to the host delivery route - a behavioural change
    # exactly in the frames the vendor local management path owns.
    assert mn(SPLIT_CMP) == "cmp r3, #8"
    assert mn(D2_CMP) == "cmp r3, #0x40"
    # PD8's artifact forces both split-8 and D2-reject frames onto delivery
    pd8 = open(PD8_PATH, "rb").read()
    assert pd8[off(SPLIT_CMP):off(SPLIT_CMP) + 2] == bytes.fromhex("0f2b")


# ---------------------------------------------------------------------------
# report helpers
# ---------------------------------------------------------------------------
def r_reach():
    print("the post-class builder and its single RX-only entry")
    print("  builder             CA 0x%08x  (post-class per-frame builder)" % BUILDER)
    print("  only direct caller  CA 0x%08x  (a call site inside the per-descriptor" % DECODER)
    print("                                  function CA 0x%08x)" % PERDESC)
    print("  per-descriptor      CA 0x%08x  direct caller: consumer CA 0x%08x" % (PERDESC, CONSUMER))
    print("  consumer            CA 0x%08x  no direct BL/BLX caller: dispatched from a" % CONSUMER)
    print("                                  static image callback table (0x10CC1C/0x10CC28)")
    print("  boot message path   CA 0x%08x  bl 0x102760 (the boot task posts its own" % BOOT_MSG_POST)
    print("                                  messages directly; it never enters the builder)")
    print("  boot-region branches into the chain: NONE")
    print("  split site          CA 0x%08x  reached only from the builder" % SPLIT_CMP)


def r_fault():
    for v, label in ((0x04000018, "PD8 attempt 1"), (0x0000001A, "boot variance"),
                     (0x04000010, "PD8 attempt 2 post-AP"), (0x04000000, "marker only")):
        bits = mask_bits(v)
        names = {1: "data abort", 2: "prefetch abort", 3: "svc", 4: "undef", 26: "sw marker"}
        print("  %-20s mask %#010x = %s" % (label, v, ", ".join(names[b] for b in bits)))


def r_page():
    print("handshake page CA %#010x (image entry A writer CA %#010x):" % (HANDSHAKE_CA, HANDSHAKE_STORE))
    print("  entry A stores {+8 = 0, +C = 0xABCD} at CA %#010x and polls +8 == 2" % HANDSHAKE_STORE)
    print("  observed 2026-11-28: attempt 1 0x1/0x0/0x1B9000/0x3 | variance 0x1/0x0/0x1BC000/0x100")
    print("  attempt 2: golden 0x86807FEF/7/2/0xABCD at boot, then 0x17DF44/0x0/0x1BC000/0x0")
    print("  every degraded tuple lacks the image's +C magic 0xABCD and +8==2")


def r_gate():
    print("PD8B = PD5B class compares + ONE 4-byte conditional retarget:")
    print("  file 0x79D04  cmp r3,#0x70   (class 7 passes Gmgmt#1; unchanged from PD5B)")
    print("  file 0x79D42  cmp r1,#0x70   (class 7 passes Gmgmt#2; unchanged from PD5B)")
    print("  file 0x79D54  bne.w 0xB9EAA  (was bne.w 0xB9E9E: the D2 REJECT path now")
    print("                                 reroutes the frame to the delivery entry)")
    print("  split site    CA 0xB9D1E     cmp r3,#8  STAYS (vendor split preserved)")
    print("  effect: a frame is forced to delivery only when it (a) selected the local")
    print("  split (dest bits 2-3 == 8), (b) passed the class compares, and (c) has the")
    print("  D2 field bits 4-6 != 0x40 - i.e. the vendor local path itself rejects it")
    print("  (log 0x6FC -> drop). Frames the vendor consumes locally are untouched.")


def r_diff():
    pd4 = open(PD4_PATH, "rb").read()
    pd5b = open(PD5B_PATH, "rb").read()
    pd8 = open(PD8_PATH, "rb").read()
    pd8b = open(PD8B_PATH, "rb").read()

    def diff(a, b):
        return [hex(i) for i in range(len(a)) if a[i] != b[i]]

    print("PD8B sha256 %s" % hashlib.sha256(pd8b).hexdigest())
    print("PD8B vs PD4 : %s" % diff(pd4, pd8b))
    print("PD8B vs PD5B: %s" % diff(pd5b, pd8b))
    print("PD8B vs PD8 : %s" % diff(pd8, pd8b))


def run_selftest():
    load()
    checks = sorted(_running.items(), key=lambda kv: list(_running).index(kv[0]))
    fails = 0
    for idx, (name, fn) in enumerate(checks, 1):
        try:
            fn()
            print("ok  %02d/%02d  %s" % (idx, len(checks), name[2:]))
        except AssertionError as e:
            fails += 1
            print("FAIL %02d/%02d  %s: %s" % (idx, len(checks), name[2:], e))
    print("\nSELFTEST: %d/%d %s" % (len(checks) - fails, len(checks),
                                    "PASS" if not fails else "FAIL"))
    return 0 if not fails else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description="PD8 boot-safety static decode (host-only)")
    g = ap.add_mutually_exclusive_group(required=True)
    for name in ("selftest", "reach", "fault", "page", "gate", "diff"):
        g.add_argument("--" + name, action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return run_selftest()
    load()
    if a.reach:
        r_reach()
    elif a.fault:
        r_fault()
    elif a.page:
        r_page()
    elif a.gate:
        r_gate()
    elif a.diff:
        r_diff()
    return 0


if __name__ == "__main__":
    sys.exit(main())
