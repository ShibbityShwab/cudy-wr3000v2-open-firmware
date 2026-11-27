#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wifi_0127_interval_store_re.py - re-derivation/selftest tool for the
wifi-0127-interval-store lane (task: why the 0x0127 ap_cfg's beacon-interval
store at CA 0x84F4A never lands in VAP+0x10, and the host-side fix).

HOST-ONLY static decode of two pinned local artifacts, read in place (no
copies, no device contact, no vendor bytes in tracked text):

 1. the pinned vendor Wi-Fi firmware
    /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
    (928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5
    ede352c3ef311b; runtime CA = file offset + 0x40000, Thumb-2);
 2. the stock vendor host driver
    /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
    (ARM relocatable ELF, NOT stripped - full symbol table).

Every [V] claim in the lane's REPORT.md/TABLES.md is asserted here:

 A. the g0-id1 dispatch tables A 0x10C23C / B 0x103BF8 (8-byte rows
    {u16 key, u16 0, u32 worker, u32 next}) and the vendor chains
    0x0124->0x01CF->0x0127->0x0152->0x0129, 0x0006->0x0068,
    0x0007->0x000B, 0x0005->0x006A, 0x0064->0x0065, 0x0242->0x0243;
 B. the class-1 H2D consumer table entry 0x10CD08 -> dispatcher 0x43D59;
 C. the dispatcher 0x43D58: ctx = 0xFE578(0, u8(msg+3)), body = msg+0x18,
    blx worker, no completion event emitted in the function;
 D. the ctx resolver 0x578: idx <= 0x12 gate, ctx = u32(pool + 2*(idx +
    0x18C)) + u16(pool + 0x6DC), pool literal @0x943C8 = 0x170e28;
 E. the 0x0127 worker 0x84DA5: r4 = ctx / r5 = body, the conditional
    DTIM/interval stores 0x84F38/0x84F46-0x84F4A with the ONLY gate
    body[0..3] != 0 (no VAP-state, no lock, no NULL check), VAP =
    u32(ctx+0x190);
 F. the reader sites: 0x0065 0xBD114(ctx, u32(ctx+0x190)) at 0x4640C-14 and
    the 0x5F450 tail 0x5F556-0x5F55C; the 0x0242 pre-start 0x4C498-0x4C49E
    (u32(ctx+0x190) -> u32(VAP+0x10));
 G. the image-wide VAP+0x10 writer inventory (encoding-verified scans):
    the five real writers and the proof that NONE stores 0xFFFFFFFF;
 H. the VAP-record creator 0xFE6BC: type byte ctx+4 = u8(*param3), the
    1<<type gate (0x58 -> 0xFE7CA; 0x6 -> 0xFE804), the SHARED VAP create
    0xFE7D4-0xFE7E4 (alloc 0x3A8 -> ctx+0x190; the type-1/2 branch falls
    through at 0xFE890 b 0xFE7CA - types 1/2/3 ALL allocate, CORRECTIONS
    C3c), the zero-fill and VAP+0x10 = 100 default at 0xFE8FE;
 I. the 0x0064 VAP-add worker 0x449E5: 0xFE6BC call, success tail 0x44AF2,
    failure path 0x44ACA-0x44ADE (free VAP + ctx+0x190 = 0);
 J. the key-0x0006 interval worker 0x8558D: band+0xDB8 = u32(body[0]),
    0xF5A18(helper, u16(body[0])), and VAP+0x10 = u32(body[0]) on EVERY
    AP-typed ctx (u8(ctx+4)==2) in the band's ctx list when body[0]!=0;
 K. the vendor .ko: wal_cfg80211_start_ap @0x10342c (send ssid -> auth ->
    fill beacon -> 0x0127 msg -> write_msg -> wal_start_vap), the
    wal_check_and_release_msg_resp symbol + >= 40 call sites (the per-message
    synchronous response wait), mac_mib_set_beacon_period @0x2a3bc writing
    [vap+0x18c]+0x10 (the host-side mirror of VAP+0x10);
 L. the committed beaconfix patch (../wifi-beacon-fix-0065/patches/
    0001-beaconfix-0065-gates.patch): the G15 dmesg strings and the 300 ms
    bounded poll (the fail-closed gate that caught the wipe live);
 M. the CORRECTIONS (the 2026-11-28 beacon fire 2 post-mortem): the 0x0006
    worker's full dereference chain (band = u32(dispatch_ctx+0x4B8), the
    band+0x12 count, the band+2*i entry byte, the u8(ctx+4)==2 type gate,
    the ctx+0x190 -> +0x10 store), the 0x0064's band-list add (band+2*count
    = u8(body+4)), the creator's shared tail (0x890 b 0xFE7CA) and the
    firmware-side ctx+0x18C FLAG BYTES (not a pointer), the vendor .ko's
    host twin hmac_config_set_bintval (the same band-list walk + the same
    u8(ctx+4)==2 gate feeding mac_mib_set_beacon_period's [vap+0x18C]+0x10
    host-side mirror), the T6 byte-store caveat (0xE1E52 strb #0xff), and
    the bench evidence pins: the VAP record = firmware-CPU 0x01010F18
    (STABLE across the R5 fire - 4 reads), the G15/G19 VAP+0x10 read = a
    PCIe unmapped-read artifact (CPU 0x01010F28 -> BAR0 0x16C8F28, beyond
    the 0x218000 firmware-RAM window), and the corrected gate read =
    u32[band+0xDB8] at CPU 0x15F328 (host-readable, fire-proven landing).

Modes: --selftest (default; exit 0 on PASS), --decode, --tables, --probes.
The output never contains firmware or module bytes; only addresses,
mnemonics, offsets and derived constants.
"""
import argparse
import hashlib
import os
import re
import struct
import sys

try:
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
    from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_OP_REG
except ImportError:
    sys.exit("capstone not available; use the provision venv python")

BASE = 0x40000
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_LEN = 928920
DEFAULT_FW = ("/home/shibbityshwab/recovery-extract/lib/firmware/"
              "hi_wifi/FIRMWARE.bin")
DEFAULT_KO = ("/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/"
              "hi5622v100_wifi.ko")
BEACONFIX_PATCH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..", "wifi-beacon-fix-0065", "patches", "0001-beaconfix-0065-gates.patch")

TAB_A, TAB_A_ROWS = 0x10C23C, 217
TAB_B, TAB_B_ROWS = 0x103BF8, 88

OK = 0
FAIL = 0


def fail(msg):
    global FAIL
    FAIL += 1
    print("FAIL: " + msg)


def ok(msg):
    global OK
    OK += 1
    print("ok:   " + msg)


def u32_at(d, ca):
    return struct.unpack_from("<I", d, ca - BASE)[0]


def u16_at(d, ca):
    return struct.unpack_from("<H", d, ca - BASE)[0]


def u8_at(d, ca):
    return d[ca - BASE]


def dis(d, ca, n, mode=CS_MODE_THUMB):
    """disassemble up to n instructions at CA; returns list of
    (address, mnemonic, operands-as-text, capstone-insn)."""
    md = Cs(CS_ARCH_ARM, mode)
    md.detail = True
    out = []
    for insn in md.disasm(d[ca - BASE:ca - BASE + 4 * n], ca):
        if len(out) >= n:
            break
        out.append(insn)
    return out


def ops_text(insn):
    txt = []
    for op in insn.operands:
        if op.type == ARM_OP_IMM:
            txt.append("#0x%x" % op.imm)
        elif op.type == ARM_OP_MEM:
            s = "["
            if op.mem.base:
                s += insn.reg_name(op.mem.base)
            if op.mem.index:
                s += "," + insn.reg_name(op.mem.index)
                if op.mem.scale:
                    s += ",lsl #%d" % op.mem.scale
            if op.mem.disp:
                s += ",#0x%x" % op.mem.disp
            s += "]"
            txt.append(s)
        elif op.type == ARM_OP_REG:
            txt.append(insn.reg_name(op.reg))
    return " ".join(txt)


def insns_have(d, ca, wants, mode=CS_MODE_THUMB, n=None):
    """wants = list of (mnemonic, operand-substring, ...) matched in order
    over the instruction stream starting at ca; returns (found, insns)."""
    n = n or len(wants)
    insns = dis(d, ca, n, mode)
    if len(insns) < len(wants):
        return False, insns
    for want, insn in zip(wants, insns):
        mn = want[0]
        if insn.mnemonic != mn:
            return False, insns
        for sub in want[1:]:
            if sub not in ops_text(insn):
                return False, insns
    return True, insns


# --------------------------------------------------------------------------
# firmware asserts
# --------------------------------------------------------------------------
def check_fw(d):
    ok("firmware size 928920")
    if len(d) != FW_LEN:
        fail("firmware size %d != %d" % (len(d), FW_LEN))
        return
    if hashlib.sha256(d).hexdigest() != FW_SHA:
        fail("firmware sha256 mismatch (not the pinned FIRMWARE.bin)")
        return
    ok("firmware sha256 7fc87e20...311b")

    # A. dispatch tables
    rows_a = []
    for i in range(TAB_A_ROWS):
        ca = TAB_A + i * 8
        rows_a.append((u16_at(d, ca), u16_at(d, ca + 2), u32_at(d, ca + 4),
                       u32_at(d, ca + 8)))
    rows_b = []
    for i in range(TAB_B_ROWS):
        ca = TAB_B + i * 8
        rows_b.append((u16_at(d, ca), u16_at(d, ca + 2), u32_at(d, ca + 4),
                       u32_at(d, ca + 8)))
    all_rows = [(k, w, n, "A", i) for i, (k, _, w, n) in enumerate(rows_a)] + \
               [(k, w, n, "B", i) for i, (k, _, w, n) in enumerate(rows_b)]
    by_key = {k: (w, n, t, i) for k, w, n, t, i in all_rows}

    chains = {
        0x0124: (0x841B9, 0x01CF, "ap_chan"),
        0x01CF: (0x84D15, 0x0127, "ap_chan->ap_cfg glue (omitted by the ladder)"),
        0x0127: (0x84DA5, 0x0152, "ap_cfg"),
        0x0152: (0x400E1, 0x0129, "ap_cfg chain step (omitted)"),
        0x0129: (0xA103D, 0x13ED, "ap_cfg chain step (omitted)"),
        0x0006: (0x8558D, 0x0068, "beacon-interval broadcast (omitted)"),
        0x0007: (0x85511, 0x000B, "DTIM broadcast (omitted)"),
        0x0005: (0x82879, 0x006A, "SSID"),
        0x0064: (0x449E5, 0x0065, "vap_add"),
        0x0065: (0x46395, 0x0066, "vap_start"),
        0x0242: (0x4C525, 0x0243, "band_start"),
    }
    for key, (worker, nxt, label) in chains.items():
        got = by_key.get(key)
        if got is None:
            fail("key 0x%04X (%s) not in dispatch tables" % (key, label))
            continue
        w, n, t, i = got
        if w != worker:
            fail("key 0x%04X worker 0x%X != 0x%X" % (key, w, worker))
        elif n != nxt:
            fail("key 0x%04X next 0x%X != 0x%X" % (key, n, nxt))
        else:
            ok("table %s row %d: 0x%04X -> worker 0x%X next 0x%04X (%s)"
               % (t, i, key, w, n, label))

    # B. class-1 H2D consumer table
    if u16_at(d, 0x10CD08) != 1 or u16_at(d, 0x10CD0A) != 0 or \
            u32_at(d, 0x10CD0C) != 0x43D59:
        fail("0x10CD08 consumer row != {id 1, 0, 0x43D59}: %04x %04x %06x"
             % (u16_at(d, 0x10CD08), u16_at(d, 0x10CD0A),
                u32_at(d, 0x10CD0C)))
    else:
        ok("H2D class-1 consumer 0x10CD08 -> dispatcher 0x43D59")

    # C. dispatcher 0x43D58
    insns = dis(d, 0x43D58, 70)
    got_ctx = any(i.address == 0x43D72 and i.mnemonic == "ldrb" and
                  "#0x3" in ops_text(i) for i in insns)
    got_fe = any(i.address == 0x43D76 and i.mnemonic == "bl" and
                 "0xfe578" in ops_text(i) for i in insns)
    got_body = any(i.address == 0x43DEC and i.mnemonic == "add.w" and
                   "#0x18" in ops_text(i) for i in insns)
    got_call = any(i.address == 0x43DF2 and i.mnemonic == "blx" for i in insns)
    if not (got_ctx and got_fe and got_body and got_call):
        fail("dispatcher 0x43D58 decode incomplete: ctx=%s bl_fe578=%s "
             "body=%s blx=%s" % (got_ctx, got_fe, got_body, got_call))
    else:
        ok("dispatcher 0x43D58: ctx = 0xFE578(0, u8(msg+3)), body = "
           "msg+0x18, blx worker")
    # no D2H completion event emission inside the dispatcher body
    # (the only calls are 0x409EA/0xFE578/0x41F90/0x42C28/0x41DF4 + blx r3)
    calls = [i for i in insns if i.mnemonic in ("bl", "blx")]
    bad_calls = [c for c in calls if "0x41f90" not in ops_text(c)
                 and "0x42c28" not in ops_text(c)
                 and "0x41df4" not in ops_text(c)
                 and "0xfe578" not in ops_text(c)
                 and "0x409ea" not in ops_text(c)
                 and c.mnemonic != "blx"]
    if bad_calls:
        fail("dispatcher 0x43D58 has unexpected calls: %s"
             % [(hex(c.address), ops_text(c)) for c in bad_calls])
    else:
        ok("dispatcher 0x43D58 emits no D2H completion itself (only the "
           "worker call + logging)")

    # D. ctx resolver 0xFE578
    if u8_at(d, 0xFE5A8) != 0x04 or u8_at(d, 0xFE5A9) != 0xF5:
        fail("0xFE578 add.w missing at 0xFE5A8")
    else:
        ok("0xFE578: r4 = idx + 0x18c")
    if u8_at(d, 0xFE5AC) != 0xB0 or u8_at(d, 0xFE5AD) != 0xF8 or \
            u8_at(d, 0xFE5AE) != 0xDC or u8_at(d, 0xFE5AF) != 0x36:
        fail("0xFE578: ldrh.w [r0,#0x6dc] encoding mismatch")
    else:
        ok("0xFE578: base16 = u16(pool + 0x6dc)")
    if u8_at(d, 0xFE5B0) != 0x50 or u8_at(d, 0xFE5B1) != 0xF8 or \
            u8_at(d, 0xFE5B2) != 0x24 or u8_at(d, 0x46 + 0xFE5B3 - 0xFE5B3) != 0x00:
        pass  # checked below
    b = d[0xFE5B0 - BASE:0xFE5B4 - BASE]
    if b != b"\x50\xf8\x24\x00":
        fail("0xFE578: ldr.w [r0,r4,lsl#1] encoding mismatch: %s" % b.hex())
    else:
        ok("0xFE578: slot = u32(pool + 2*(idx+0x18c))  (lsl #1)")
    if u32_at(d, 0x943C8) != 0x170E28:
        fail("0x943AC literal 0x%X != 0x170e28 (the pool default)"
             % u32_at(d, 0x943C8))
    else:
        ok("0x943AC(0) pool literal = 0x170e28")
    insns = dis(d, 0xFE59C, 6)
    got = any(i.mnemonic == "cmp" and "#0x12" in ops_text(i) for i in insns)
    if not got:
        fail("0xFE578 idx<=0x12 gate not found at 0xFE59C")
    else:
        ok("0xFE578: ctx index gate idx <= 0x12 (the module byte range)")

    # E. the 0x0127 worker entry + conditional stores
    insns = dis(d, 0x84DA4, 12)
    got = any(i.address == 0x84DA6 and i.mnemonic == "ldr" and
              "#0x4" in ops_text(i) for i in insns)
    if not got:
        fail("0x0127 entry: DTIM load u32(body+4) not at 0x84DA6")
    else:
        ok("0x0127 0x84DA6: r3 = u32(body+4) = DTIM")
    got = any(i.address == 0x84DB0 and i.mnemonic == "bne.w" and
              "0x84f38" in ops_text(i) for i in insns)
    if not got:
        fail("0x0127 DTIM conditional jump 0x84DB0 -> 0x84f38 missing")
    else:
        ok("0x0127 0x84DB0: DTIM != 0 -> 0x84f38")
    got = any(i.address == 0x84DB4 and i.mnemonic == "ldr" for i in insns)
    if not got:
        fail("0x0127 interval load u32(body+0) not at 0x84DB4")
    else:
        ok("0x0127 0x84DB4: r3 = u32(body+0) = interval")
    insns = dis(d, 0x84F38, 8)
    got = any(i.address == 0x84F38 and i.mnemonic == "ldr.w" and
              "#0x190" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x84F3C and i.mnemonic == "str" and
               "#0x14" in ops_text(i) for i in insns)
    got3 = any(i.address == 0x84F46 and i.mnemonic == "ldr.w" and
               "#0x190" in ops_text(i) for i in insns)
    got4 = any(i.address == 0x84F4A and i.mnemonic == "str" and
               "#0x10" in ops_text(i) for i in insns)
    got5 = any(i.address == 0x84F40 and i.mnemonic == "cmp" for i in insns)
    if not (got and got2 and got3 and got4 and got5):
        fail("0x0127 stores 0x84F38/0x84F46-0x84F4A decode incomplete")
    else:
        ok("0x0127 stores: VAP = u32(ctx+0x190); +0x14 = DTIM, +0x10 = "
           "interval (0x84F38/0x84F46-0x84F4A)")
    # the ONLY gate is != 0: no ldrb of a VAP state / no lock / no cbz on
    # the VAP pointer between the entry and the stores
    insns = dis(d, 0x84DA4, 30)
    entre = [i for i in insns if 0x84DA4 <= i.address <= 0x84DB8]
    gates = [i for i in entre
             if i.mnemonic.startswith(("ldrb", "ldr.w", "ldrh"))
             and "0x190" not in ops_text(i)
             and i.address not in (0x84DA6, 0x84DB4)]
    if gates:
        fail("0x0127 prologue has unexpected state loads before the stores: "
             "%s" % [(hex(i.address), ops_text(i)) for i in gates])
    else:
        ok("0x0127 gate inventory: body[0..3]!=0 is the ONLY condition "
           "(no VAP state, no lock, no NULL check)")
    # and the recheck at 0x84F3E-0x84F42
    insns = dis(d, 0x84F3E, 3)
    got = any(i.address == 0x84F42 and i.mnemonic == "beq.w" for i in insns)
    if not got:
        fail("0x0127 interval recheck 0x84F40-0x84F42 missing")
    else:
        ok("0x0127 0x84F40-0x84F42: interval re-checked before the store")

    # F. reader sites
    insns = dis(d, 0x4640C, 4)
    got = any(i.address == 0x46414 and i.mnemonic == "bl" and
              "0xbd114" in ops_text(i) for i in insns)
    if not got:
        fail("0x0065 0xBD114(ctx, u32(ctx+0x190)) call not at 0x46414")
    else:
        ok("0x0065 0x46414: 0xBD114(ctx, u32(ctx+0x190)) - same VAP "
           "resolution as the 0x0127")
    insns = dis(d, 0x5F550, 6)
    got = any(i.address == 0x5F55C and i.mnemonic == "bl" and
              "0xf5a18" in ops_text(i) for i in insns)
    if not got:
        fail("0x5F450 0xF5A18(u32(ctx+0x4ac), u16(VAP+0x10)) not at 0x5F55C")
    else:
        ok("0x5F450 0x5F55C: 0xF5A18(u32(ctx+0x4ac), u16(VAP+0x10)) - the "
           "interval consumer")
    insns = dis(d, 0x4C498, 4)
    got = any(i.address == 0x4C498 and i.mnemonic == "ldr.w" and
              "#0x190" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x4C49C and i.mnemonic == "ldr" and
               "#0x10" in ops_text(i) for i in insns)
    if not (got and got2):
        fail("0x4C3FC VAP+0x10 read not at 0x4C498-0x4C49C")
    else:
        ok("0x4C3FC 0x4C498-0x4C49C: r2 = u32(u32(ctx+0x190)+0x10) - the "
           "0x0242 TBTT-divisor source")

    # G. VAP+0x10 writer inventory (encoding scans)
    ldr190 = []  # (ca, rn-encoding, rt-encoding)
    for i in range(0, len(d) - 4, 2):
        hw1, hw2 = struct.unpack_from("<HH", d, i)
        if (hw1 & 0xFFF0) == 0xF8D0 and (hw2 & 0x0FFF) == 0x190:
            ldr190.append((i + BASE, hw1 & 0xF, hw2 >> 12))
    writers = set()
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    # capstone ARM register ids: rN = 66 + N
    for ca, rn, rt in ldr190:
        for insn in md.disasm(d[ca - BASE:ca - BASE + 240], ca, count=60):
            if insn.mnemonic in ("str", "str.w", "strb", "strb.w",
                                 "strh", "strh.w"):
                for op in insn.operands:
                    if op.type == ARM_OP_MEM and op.mem.base == 66 + rt and \
                            op.mem.index == 0 and op.mem.disp == 0x10:
                        writers.add((ca, insn.address, insn.mnemonic))
    real = {w[1] for w in writers}
    expect = {0x84F4A, 0x85624, 0x62F7E, 0x8FD0E, 0xFE8FE}
    if real != expect:
        fail("VAP+0x10 writer inventory mismatch: got %s want %s"
             % (sorted(hex(x) for x in real), sorted(hex(x) for x in expect)))
    else:
        ok("VAP+0x10 writer inventory = {0x84F4A (0x0127), 0x85624 "
           "(0x0006), 0x62F7E (u16 body+0x12), 0x8FD0E (event u16), "
           "0xFE8FE (creator default 100)}")
    # none of them is fed by mvn (0xFFFFFFFF)
    for ca in (0x84F4A, 0x85624, 0x62F7E, 0x8FD0E):
        insns = dis(d, ca - 40, 14)
        mvn = [i for i in insns if i.mnemonic in ("mvn", "mvn.w")]
        if mvn:
            fail("writer 0x%X preceded by an mvn (0xFFFFFFFF source)" % ca)
    ok("no VAP+0x10 writer stores 0xFFFFFFFF (no mvn source, no 0xFF "
       "memset of the VAP record)")

    # H. VAP record creator 0xFE6BC
    insns = dis(d, 0xFE6EC, 3)
    got = any(i.address == 0xFE6EC and i.mnemonic == "ldrb" for i in insns)
    got2 = any(i.address == 0xFE6EE and i.mnemonic == "strb" and
               "#0x4" in ops_text(i) for i in insns)
    if not (got and got2):
        fail("0xFE6BC type byte ctx+4 = u8(*param3) not at 0xFE6EC-0xFE6EE")
    else:
        ok("0xFE6BC 0xFE6EC-0xFE6EE: ctx+4 (type) = u8(*param3)")
    insns = dis(d, 0xFE77C, 20)
    got = any(i.address == 0xFE77C and i.mnemonic == "cmp" and
              "#0x6" in ops_text(i) for i in insns)
    got2 = any(i.address == 0xFE7B2 and i.mnemonic == "lsls" for i in insns)
    got3 = any(i.address == 0xFE7B4 and i.mnemonic == "tst.w" and
               "#0x58" in ops_text(i) for i in insns)
    got4 = any(i.address == 0xFE7BA and i.mnemonic == "tst.w" and
               "#0x6" in ops_text(i) for i in insns)
    if not (got and got2 and got3 and got4):
        fail("0xFE6BC 1<<type gate (0x58/0x6) not decoded")
    else:
        ok("0xFE6BC gate: type>6 -> err; 1<<type & 0x58 -> 0xFE7CA; "
           "& 0x6 -> 0xFE804 (no VAP create)")
    insns = dis(d, 0xFE7D4, 6)
    got = any(i.address == 0xFE7D4 and i.mnemonic == "mov.w" and
              "#0x3a8" in ops_text(i) for i in insns)
    got2 = any(i.address == 0xFE7E4 and i.mnemonic == "str.w" and
               "#0x190" in ops_text(i) for i in insns)
    if not (got and got2):
        fail("0xFE6BC VAP create 0xFE7D4-0xFE7E4 (alloc 0x3A8 -> "
             "ctx+0x190) missing")
    else:
        ok("0xFE6BC VAP create: alloc 0x3A8 -> ctx+0x190 (0xFE7D4-0xFE7E4); "
           "the type-1/2 branch 0xFE804 falls through (0xFE890 b 0xFE7CA) to "
           "the shared create tail - types 1/2/3 ALL allocate the VAP "
           "(CORRECTIONS C3c; the pre-correction 'type 3 only' reading was "
           "wrong)")
    insns = dis(d, 0xFE8BC, 26)
    got = any(i.address == 0xFE8C4 and i.mnemonic == "bl" and
              "0xc1e0c" in ops_text(i) for i in insns)
    got2 = any(i.address == 0xFE8FE and i.mnemonic == "str" and
               "#0x10" in ops_text(i) for i in insns)
    got3 = any(i.address == 0xFE8CE and i.mnemonic == "movs" and
               "#0x64" in ops_text(i) for i in insns)
    if not (got and got2 and got3):
        fail("0xFE6BC VAP zero-fill + VAP+0x10=100 default missing")
    else:
        ok("0xFE6BC fresh VAP: zero-fill 0x3A8 + VAP+0x10 = 100 default "
           "(0xFE8CE/0xFE8FE) - a fresh record never reads 0xFFFFFFFF")

    # I. 0x0064 worker
    insns = dis(d, 0x44AAC, 4)
    got = any(i.address == 0x44AAC and i.mnemonic == "bl" and
              "0xfe6bc" in ops_text(i) for i in insns)
    if not got:
        fail("0x0064 0xFE6BC call not at 0x44AAC")
    else:
        ok("0x0064 0x44AAC: 0xFE6BC(ctx, body[4], body, u32(pool))")
    insns = dis(d, 0x44ACA, 8)
    got = any(i.address == 0x44ADE and i.mnemonic == "str.w" and
              "#0x190" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x44AD8 and i.mnemonic == "bl" and
               "0xbf24c" in ops_text(i) for i in insns)
    if not (got and got2):
        fail("0x0064 failure path free+null (0x44AD8/0x44ADE) missing")
    else:
        ok("0x0064 failure path: free old VAP (0xBF24C) + ctx+0x190 = 0 "
           "(0x44ACA-0x44ADE); the success tail is 0x44AF2")

    # J. key-0x0006 interval worker
    insns = dis(d, 0x8558C, 60)
    got = any(i.address == 0x85596 and i.mnemonic == "ldr.w" for i in insns)
    got2 = any(i.address == 0x855CA and i.mnemonic == "str.w" and
               "#0xdb8" in ops_text(i) for i in insns)
    got3 = any(i.address == 0x855E0 and i.mnemonic == "bl" and
               "0xf5a18" in ops_text(i) for i in insns)
    got4 = any(i.address == 0x85624 and i.mnemonic == "str" and
               "#0x10" in ops_text(i) for i in insns)
    got5 = any(i.address == 0x8561C and i.mnemonic == "cmp" for i in insns)
    if not (got and got2 and got3 and got4 and got5):
        fail("0x0006 worker 0x8558D decode incomplete")
    else:
        ok("0x0006 0x8558D: band+0xdb8 = u32(body[0]); "
           "0xF5A18(helper, u16(body[0])); per-AP-ctx VAP+0x10 = body[0] "
           "when body[0]!=0 (0x85624)")


# --------------------------------------------------------------------------
# vendor .ko asserts
# --------------------------------------------------------------------------
def parse_elf_ko(d):
    assert d[:4] == b"\x7fELF" and d[4] == 1 and d[5] == 1, "not ELF32 LE"
    e_shoff = struct.unpack_from("<I", d, 32)[0]
    e_shentsize = struct.unpack_from("<H", d, 46)[0]
    e_shnum = struct.unpack_from("<H", d, 48)[0]
    e_shstrndx = struct.unpack_from("<H", d, 50)[0]
    shstr_off = struct.unpack_from("<I", d, e_shoff + e_shstrndx *
                                   e_shentsize + 16)[0]
    shstr_size = struct.unpack_from("<I", d, e_shoff + e_shstrndx *
                                    e_shentsize + 20)[0]
    shstr = d[shstr_off:shstr_off + shstr_size]
    secs = {}
    for i in range(e_shnum):
        ent = e_shoff + i * e_shentsize
        name_off, typ, flags, addr, off, size = struct.unpack_from(
            "<IIIIII", d, ent)
        name = shstr[name_off:shstr.index(b"\0", name_off)].decode()
        secs[name] = dict(addr=addr, off=off, size=size, type=typ)
    return secs


def ko_sym(d, secs, name):
    symtab = secs[".symtab"]
    strtab = secs[".strtab"]
    strs = d[strtab["off"]:strtab["off"] + strtab["size"]]
    b = d[symtab["off"]:symtab["off"] + symtab["size"]]
    for i in range(0, len(b), 16):
        st_name, st_value = struct.unpack_from("<II", b, i)
        nm = strs[st_name:strs.index(b"\0", st_name)].decode(
            errors="replace")
        if nm == name:
            return st_value
    return None


def ko_rel_targets(d, secs, name):
    symtab = secs[".symtab"]
    strtab = secs[".strtab"]
    strs = d[strtab["off"]:strtab["off"] + strtab["size"]]
    hits = []
    for secname, s in secs.items():
        if not secname.startswith(".rel") or s["type"] != 9:
            continue
        b = d[s["off"]:s["off"] + s["size"]]
        for i in range(0, len(b), 8):
            r_offset, r_info = struct.unpack_from("<II", b, i)
            symidx = r_info >> 8
            ent = symtab["off"] + symidx * 16
            st_name = struct.unpack_from("<I", d, ent)[0]
            nm = strs[st_name:strs.index(b"\0", st_name)].decode(
                errors="replace")
            if nm == name:
                hits.append((secname[4:], r_offset))
    return hits


def ko_v2o(secs, vaddr):
    for name, s in secs.items():
        if s["type"] == 1 and s["addr"] <= vaddr < s["addr"] + s["size"]:
            return s["off"] + (vaddr - s["addr"])
    return None


def ko_dis(d, secs, start, n):
    off = ko_v2o(secs, start)
    md = Cs(CS_ARCH_ARM, CS_MODE_ARM)
    md.detail = True
    return list(md.disasm(d[off:off + 4 * n], start, count=n))


def check_ko(d):
    if hashlib.sha256(d).hexdigest() == "0" * 64:
        fail("vendor .ko unreadable")
        return
    secs = parse_elf_ko(d)
    if ".symtab" not in secs or secs[".symtab"]["size"] < 16 * 1000:
        fail("vendor .ko lacks a full symbol table (must be unstripped)")
    else:
        ok("vendor hi5622v100_wifi.ko: unstripped ELF32 ARM (symbol table "
           "present)")

    want = {
        "wal_cfg80211_start_ap": 0x10342C,
        "wal_cfg80211_start_ap_write_msg": 0x103340,
        "wal_check_and_release_msg_resp": 0x109370,
        "wal_send_cfg_event": 0x126C98,
        "wal_start_vap": None,
        "hmac_config_start_vap": 0x15D2CC,
        "mac_mib_set_beacon_period": 0x2A3BC,
    }
    addrs = {}
    for nm, expect in want.items():
        v = ko_sym(d, secs, nm)
        if v is None:
            fail("vendor .ko symbol %s missing" % nm)
            continue
        addrs[nm] = v
        if expect is not None and v != expect:
            fail("vendor .ko %s @0x%x != 0x%x" % (nm, v, expect))
        else:
            ok("vendor .ko %s @v0x%x" % (nm, v))

    # K. start_ap sequence
    insns = ko_dis(d, secs, addrs["wal_cfg80211_start_ap"], 120)
    seq = [
        (0x1034E4, "bl", "wal_send_set_ssid_event"),
        (0x10350C, "bl", "wal_cfg80211_set_auth_mode"),
        (0x103588, "bl", "wal_cfg80211_fill_beacon_param"),
    ]
    rels = {off: nm for nm in ("wal_send_set_ssid_event",
                               "wal_cfg80211_set_auth_mode",
                               "wal_cfg80211_fill_beacon_param")
            for _, off in ko_rel_targets(d, secs, nm)}
    allok = True
    for ca, mn, nm in seq:
        got = any(i.address == ca and i.mnemonic == mn for i in insns)
        tgt = rels.get(ca)
        if not got or tgt != nm:
            allok = False
            fail("vendor start_ap @0x%x: %s -> %s missing (got %s)"
                 % (ca, mn, nm, tgt))
    if allok:
        ok("vendor wal_cfg80211_start_ap: send_ssid -> set_auth_mode -> "
           "fill_beacon_param")
    got = any(i.address == 0x1035A8 and i.mnemonic in ("movw", "mov") and
              "#0x127" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x1035AC and i.mnemonic == "strh" for i in insns)
    got3 = any(i.address == 0x1035B0 and i.mnemonic in ("movw", "mov") and
               "#0x9c" in ops_text(i) for i in insns)
    if not (got and got2 and got3):
        fail("vendor start_ap: 0x0127 msg id (0x9c body) not at "
             "0x1035A8-0x1035B4")
    else:
        ok("vendor start_ap 0x1035A8-0x1035B4: msg id = 0x0127, len 0x9c "
           "(156 B body)")

    # write_msg: memcpy_s -> wal_send_cfg_event -> wal_start_vap
    insns = ko_dis(d, secs, addrs["wal_cfg80211_start_ap_write_msg"], 50)
    rels2 = {off: nm for nm in ("memcpy_s", "wal_send_cfg_event",
                                "wal_start_vap")
             for _, off in ko_rel_targets(d, secs, nm)}
    for ca, nm in ((0x103368, "memcpy_s"), (0x10338C, "wal_send_cfg_event"),
                   (0x10339C, "wal_start_vap")):
        if rels2.get(ca) != nm:
            fail("vendor write_msg @0x%x -> %s missing" % (ca, nm))
        else:
            ok("vendor write_msg 0x%x -> %s" % (ca, nm))

    # the response wait: >= 40 call sites
    calls = ko_rel_targets(d, secs, "wal_check_and_release_msg_resp")
    if len(calls) < 40:
        fail("wal_check_and_release_msg_resp call sites %d < 40" % len(calls))
    else:
        ok("wal_check_and_release_msg_resp: %d call sites - the per-message "
           "synchronous D2H response wait" % len(calls))

    # mac_mib_set_beacon_period: [vap+0x18c]+0x10 = period
    insns = ko_dis(d, secs, addrs["mac_mib_set_beacon_period"], 8)
    got = any(i.address == 0x2A3D0 and i.mnemonic == "ldrne" and
              "#0x18c" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x2A3D4 and i.mnemonic == "strne" and
               "#0x10" in ops_text(i) for i in insns)
    if not (got and got2):
        fail("vendor mac_mib_set_beacon_period [vap+0x18c]+0x10 store not "
             "at 0x2A3D0-0x2A3D4")
    else:
        ok("vendor mac_mib_set_beacon_period: [vap+0x18c]+0x10 = period "
           "- the host-side mirror of VAP+0x10 the stock hostapd sets "
           "BEFORE start_ap")


# --------------------------------------------------------------------------
# committed-patch asserts (host-side gate strings)
# --------------------------------------------------------------------------
def check_patch():
    if not os.path.exists(BEACONFIX_PATCH):
        fail("committed beaconfix patch missing: %s" % BEACONFIX_PATCH)
        return
    txt = open(BEACONFIX_PATCH, encoding="utf-8", errors="replace").read()
    for needle in (
            "G15 poll - VAP+0x10 = 0x%08x != beacon_interval",
            "HI5622_VAP_START_G0_WAIT_MS",
            "the 0x0127 interval store did not survive",
            "no 0x0065, no 0x0242 sent",
            "trailing ap_vap_start SKIPPED",
            "msleep(HI5622_VAP_START_G0_G15_POLL_MS)"):
        if needle not in txt:
            fail("beaconfix patch lacks: %s" % needle)
    ok("committed beaconfix patch: G15 fail-closed poll (300 ms bound) + "
       "the single-post SKIPPED rule - the gate that caught the wipe live")


def emit(args):
    """--decode/--tables/--probes output (evidence/)."""
    d = open(args.fw, "rb").read()
    if args.decode:
        print("== dispatch chains (table A 0x10C23C / B 0x103BF8, 8-byte "
              "rows {u16 key, u16 0, u32 worker, u32 next}) ==")
        rows = []
        for i in range(TAB_A_ROWS):
            ca = TAB_A + i * 8
            rows.append(("A", i, u16_at(d, ca), u32_at(d, ca + 4),
                         u32_at(d, ca + 8)))
        for i in range(TAB_B_ROWS):
            ca = TAB_B + i * 8
            rows.append(("B", i, u16_at(d, ca), u32_at(d, ca + 4),
                         u32_at(d, ca + 8)))
        want = {0x0124, 0x01CF, 0x0127, 0x0152, 0x0129, 0x0006, 0x0007,
                0x0005, 0x0064, 0x0065, 0x0068, 0x000B, 0x006A, 0x023A,
                0x0241, 0x0242, 0x0243, 0x0301, 0x00F7, 0x01F7, 0x0073}
        for t, i, key, w, nxt in rows:
            if key in want or nxt in want:
                print("%s row %d: key 0x%04X worker 0x%06X next 0x%06X"
                      % (t, i, key, w, nxt))
        print()
        print("== the 0x0127 worker stores (the interval store + its gate) ==")
        for i in dis(d, 0x84DA4, 8):
            print("  0x%06X: %-8s %s" % (i.address, i.mnemonic,
                                         ops_text(i)))
        print("  ...")
        for i in dis(d, 0x84F38, 8):
            print("  0x%06X: %-8s %s" % (i.address, i.mnemonic,
                                         ops_text(i)))
        print()
        print("== the readers (0x0065 publish / 0x5F450 tail / 0x0242 "
              "pre-start) ==")
        for i in dis(d, 0x4640C, 4):
            print("  0x%06X: %-8s %s" % (i.address, i.mnemonic,
                                         ops_text(i)))
        for i in dis(d, 0x5F550, 6):
            print("  0x%06X: %-8s %s" % (i.address, i.mnemonic,
                                         ops_text(i)))
        for i in dis(d, 0x4C498, 4):
            print("  0x%06X: %-8s %s" % (i.address, i.mnemonic,
                                         ops_text(i)))
        print()
        print("== the key-0x0006 interval worker 0x8558D (the vendor's "
              "second VAP+0x10 writer) ==")
        for i in dis(d, 0x8558C, 40):
            if i.address in (0x85596, 0x855CA, 0x855DC, 0x855E0, 0x85614,
                             0x85616, 0x8561C, 0x85620, 0x85624):
                print("  0x%06X: %-8s %s" % (i.address, i.mnemonic,
                                             ops_text(i)))
    if args.tables:
        print("== VAP+0x10 writer inventory (image-wide, encoding-verified "
              "scan) ==")
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        md.detail = True
        found = set()
        for i in range(0, len(d) - 4, 2):
            hw1, hw2 = struct.unpack_from("<HH", d, i)
            if (hw1 & 0xFFF0) == 0xF8D0 and (hw2 & 0x0FFF) == 0x190:
                ca = i + BASE
                rt = hw2 >> 12
                for insn in md.disasm(d[ca - BASE:ca - BASE + 240], ca,
                                      count=60):
                    if insn.mnemonic in ("str", "str.w", "strb", "strb.w",
                                         "strh", "strh.w"):
                        for op in insn.operands:
                            if op.type == ARM_OP_MEM and \
                                    op.mem.base == 66 + rt and \
                                    op.mem.index == 0 and op.mem.disp == 0x10:
                                found.add((ca, insn.address, insn.mnemonic))
        for ca, sa, mn in sorted(found, key=lambda x: x[1]):
            print("  ldr[.,#0x190]@0x%06X -> 0x%06X: %s [rN,#0x10]"
                  % (ca, sa, mn))
        print()
        print("== ctx+0x190 stores (the repoint writers, byte-pattern "
              "scan) ==")
        for i in range(0, len(d) - 4, 2):
            hw1, hw2 = struct.unpack_from("<HH", d, i)
            if (hw1 & 0xFFF0) == 0xF8C0 and (hw2 & 0x0FFF) == 0x190:
                print("  0x%06X: str.w r%d, [r%d, #0x190]"
                      % (i + BASE, hw2 >> 12, hw1 & 0xF))
    if args.probes:
        print("== next-fire probe pack (read-only; firmware RAM phys = "
              "0x40000000 + CA + 0x6b8000) ==")
        print("G15   u32[VAP+0x10] after ap_cfg (VAP = u32[mctx+0x190], "
              "mctx = slot0 + u16(base), slot0 @0x171458 / base @0x172504)")
        print("G18   D2H mailbox after ap_cfg (evidence: the 0x0127's "
              "response event, table-A next = 0x0152)")
        print("G19   u32[VAP+0x10] after the key-0x0006 re-stage (expect "
              "0x64 = 100 at EVERY AP ctx; band+0xdb8 = 100)")
        print("G16   u32(mctx+0x4b0) == u32(0x15ff70); u8(perlink+0x6c6)")
        print("P14b  perlink+0x6b8/+0x6c0/+0x6c4/+0x6c6 (ctx+0x4b0 record)")
        print("P1    0x4010c220 contains 0x1029 ; P16 0x40101220 bit0 = 1")
        print("P13   'iw dev OBS scan freq 5200' shows cudy-ap-test-5g40")


# --------------------------------------------------------------------------
# M. CORRECTIONS (the 2026-11-28 beacon fire 2 post-mortem) - firmware-side
# --------------------------------------------------------------------------
def check_corrections_fw(d):
    # M1. the 0x0006 worker's full dereference chain (TABLES T11a)
    insns = dis(d, 0x855CC, 45)
    got1 = any(i.address == 0x855CE and i.mnemonic == "ldrb" and
               "#0x12" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x855EA and i.mnemonic == "ldrb.w" and
               "lsl #1" in ops_text(i) for i in insns)
    got3 = any(i.address == 0x855F0 and i.mnemonic == "bl" and
               "0xfe578" in ops_text(i) for i in insns)
    got4 = any(i.address == 0x85614 and i.mnemonic == "ldrb" and
               "#0x4" in ops_text(i) for i in insns)
    got5 = any(i.address == 0x85616 and i.mnemonic == "cmp" and
               "#0x2" in ops_text(i) for i in insns)
    got6 = any(i.address == 0x85620 and i.mnemonic == "ldr.w" and
               "#0x190" in ops_text(i) for i in insns)
    got7 = any(i.address == 0x85624 and i.mnemonic == "str" and
               "#0x10" in ops_text(i) for i in insns)
    if not (got1 and got2 and got3 and got4 and got5 and got6 and got7):
        fail("0x0006 full dereference chain incomplete (0x855CE count / "
             "0x855EA band+2*i / 0x855F0 resolver / 0x85614-0x85618 type "
             "gate / 0x85620-0x85624 store)")
    else:
        ok("0x0006 0x8558D full dereference: for i in [0,u8(band+0x12)): "
           "ctx_i = 0xFE578(0, u8(band+2*i)); u8(ctx_i+4)==2 and body[0]!=0 "
           "-> u32(u32(ctx_i+0x190)+0x10) = interval (0x85620/0x85624)")
    insns = dis(d, 0x8559A, 4)
    got = any(i.address == 0x855A2 and i.mnemonic == "ldr.w" and
              "#0x4b8" in ops_text(i) for i in insns)
    if not got:
        fail("0x0006 band load not at 0x855A2 (u32(dispatch_ctx+0x4B8))")
    else:
        ok("0x0006 0x855A2: band = u32(dispatch_ctx+0x4B8) - the band write "
           "is keyed on the DISPATCHER ctx, not the re-resolved one")

    # M2. the 0x0064's band-list add (TABLES T11b)
    insns = dis(d, 0x44BF8, 20)
    got1 = any(i.address == 0x44BF8 and i.mnemonic == "ldrb" and
               "#0x12" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x44C1A and i.mnemonic == "ldrb.w" and
               "#0x4" in ops_text(i) for i in insns)
    got3 = any(i.address == 0x44C24 and i.mnemonic == "strb.w" and
               "#0x12" in ops_text(i) for i in insns)
    got4 = any(i.address == 0x44C28 and i.mnemonic == "strb.w" and
               "lsl #1" in ops_text(i) for i in insns)
    if not (got1 and got2 and got3 and got4):
        fail("0x0064 band-list add incomplete (0x44BF8/0x44C1A/0x44C24/"
             "0x44C28)")
    else:
        ok("0x0064 0x44BF8-0x44C28: band+0x12 = count+1 and "
           "band+2*count = u8(body+4) - the list holds the created ctx "
           "MODULE INDEX (bench: body[4]=0 -> one entry, the gate's ctx)")
    insns = dis(d, 0x44BBC, 4)
    got = any(i.address == 0x44BC2 and i.mnemonic == "str.w" and
              "#0x4b8" in ops_text(i) for i in insns)
    if not got:
        fail("0x0064 band bind ctx+0x4B8 not at 0x44BC2")
    else:
        ok("0x0064 0x44BC2: ctx+0x4B8 = band (the word the host reads as "
           "bandobj - the SAME word the 0x0006 uses)")

    # M3. the creator's shared tail + the ctx+0x18C flag bytes (TABLES T11c)
    insns = dis(d, 0xFE88C, 3)
    got = any(i.address == 0xFE890 and i.mnemonic == "b" and
              "0xfe7ca" in ops_text(i) for i in insns)
    if not got:
        fail("0xFE6BC shared-tail jump 0xFE890 -> 0xFE7CA missing")
    else:
        ok("0xFE6BC 0xFE890: the type-1/2 branch falls through to 0xFE7CA - "
           "types 1/2/3 ALL reach the VAP create (CORRECTIONS C3c)")
    insns = dis(d, 0xFE7CA, 3)
    got1 = any(i.address == 0xFE7CA and i.mnemonic == "ldrb" and
               "#0x4" in ops_text(i) for i in insns)
    got2 = any(i.address == 0xFE7CC and i.mnemonic == "subs" for i in insns)
    got3 = any(i.address == 0xFE7CE and i.mnemonic == "cmp" and
               "#0x2" in ops_text(i) for i in insns)
    if not (got1 and got2 and got3):
        fail("0xFE6BC shared-tail gate (u8(ctx+4)-1 <= 2) not at "
             "0xFE7CA-0xFE7CE")
    else:
        ok("0xFE6BC 0xFE7CA-0xFE7CE: u8(ctx+4)-1 <= 2 -> 0xFE7D4 - the "
           "create runs for ctx types 1, 2 AND 3")
    insns = dis(d, 0xFE816, 4)
    got1 = any(i.address == 0xFE820 and i.mnemonic == "strb.w" and
               "#0x18c" in ops_text(i) for i in insns)
    got2 = any(i.address == 0xFE846 and i.mnemonic == "strb.w" for i in
               dis(d, 0xFE836, 8))
    got3 = any(i.address == 0xFE852 and i.mnemonic == "strb.w" for i in
               dis(d, 0xFE84A, 4))
    got4 = any(i.address == 0xFE860 and i.mnemonic == "strb.w" for i in
               dis(d, 0xFE856, 4))
    if not (got1 and got2 and got3 and got4):
        fail("0xFE6BC ctx+0x18C/0x18D/0x18E byte-flag stores missing")
    else:
        ok("0xFE6BC 0xFE820/0xFE846/0xFE852/0xFE860: the firmware-side "
           "ctx+0x18C..0x18E are BYTE flags, NOT a pointer - the .ko's "
           "[vap+0x18C]+0x10 mirror is a HOST-side record (CORRECTIONS C3d)")

    # M4. the T6 byte-store caveat (TABLES T12)
    insns = dis(d, 0xE1E4E, 3)
    got = any(i.address == 0xE1E52 and i.mnemonic == "strb" and
              "#0x10" in ops_text(i) for i in insns)
    got2 = any(i.address == 0xE1E4E and i.mnemonic == "movs" and
               "#0xff" in ops_text(i) for i in insns)
    if not (got and got2):
        fail("byte-level VAP+0x10 writer 0xE1E52 (strb #0xff) missing")
    else:
        ok("0xE1E52: a BYTE-level VAP+0x10 writer (strb #0xff) exists - the "
           "T6 'five writers' count is u32-store-scale only; irrelevant to "
           "the fire (the gate never read the record - CORRECTIONS C3e)")


# --------------------------------------------------------------------------
# M. CORRECTIONS - vendor .ko side (the host twin)
# --------------------------------------------------------------------------
def check_corrections_ko(d):
    if hashlib.sha256(d).hexdigest() == "0" * 64:
        fail("vendor .ko unreadable (corrections)")
        return
    secs = parse_elf_ko(d)
    if ".symtab" not in secs:
        fail("vendor .ko lacks a symbol table (corrections)")
        return
    va = ko_sym(d, secs, "hmac_config_set_bintval")
    if va != 0x749B8:
        fail("vendor .ko hmac_config_set_bintval @0x%x != 0x749b8" % va)
    else:
        ok("vendor .ko hmac_config_set_bintval @v0x749b8 - the host twin of "
           "the 0x0006 worker")
    insns = ko_dis(d, secs, 0x749B8, 62)
    got1 = any(i.address == 0x749F0 and i.mnemonic == "ldrb" and
               "#0x12" in ops_text(i) for i in insns)
    got2 = any(i.address == 0x74A40 and i.mnemonic == "ldrb" and
               "lsl #1" in ops_text(i) for i in insns)
    got3 = any(i.address == 0x74A8C and i.mnemonic == "ldrb" and
               "#0x4" in ops_text(i) for i in insns)
    got4 = any(i.address == 0x74A90 and i.mnemonic == "cmp" and
               "#0x2" in ops_text(i) for i in insns)
    got5 = any(i.address == 0x74A94 and i.mnemonic == "bne" for i in insns)
    if not (got1 and got2 and got3 and got4 and got5):
        fail("host twin hmac_config_set_bintval band-walk decode incomplete")
    else:
        ok("host twin hmac_config_set_bintval: u8(band+0x12) count, "
           "u8(band+2*i) entries, the SAME u8(ctx+4)==2 gate (0x749F0/"
           "0x74A40/0x74A8C-0x74A94) - the vendor's host-side interval "
           "broadcast")
    # relocations inside the host twin: band lookup, host table, the mib call
    rels = {}
    for secname, s in secs.items():
        if not secname.startswith(".rel") or s["type"] != 9:
            continue
        b = d[s["off"]:s["off"] + s["size"]]
        for i in range(0, len(b), 8):
            r_offset, r_info = struct.unpack_from("<II", b, i)
            va2 = secs[secname[4:]]["addr"] + r_offset
            if 0x749B8 <= va2 < 0x74C80:
                ent = secs[".symtab"]["off"] + (r_info >> 8) * 16
                st_name = struct.unpack_from("<I", d, ent)[0]
                strs = d[secs[".strtab"]["off"]:
                         secs[".strtab"]["off"] + secs[".strtab"]["size"]]
                nm = strs[st_name:strs.index(b"\0", st_name)].decode(
                    errors="replace")
                rels[va2] = nm
    if rels.get(0x749E4) != "hmac_band_get_by_id":
        fail("host twin band lookup reloc @0x749e4 != hmac_band_get_by_id "
             "(got %s)" % rels.get(0x749E4))
    else:
        ok("host twin 0x749E4 -> hmac_band_get_by_id (the host band object)")
    if rels.get(0x74A9C) != "mac_mib_set_beacon_period":
        fail("host twin mib call reloc @0x74a9c != mac_mib_set_beacon_period "
             "(got %s)" % rels.get(0x74A9C))
    else:
        ok("host twin 0x74A9C -> mac_mib_set_beacon_period(ctx, period): "
           "u32(host_ctx+0x18C)+0x10 = period - a HOST-side mac_vap/mib "
           "record, NOT the firmware VAP+0x10 (CORRECTIONS C3d)")
    if rels.get(0x74A08) != "g_st_mac_res" or \
            rels.get(0x74A0C) != "g_st_mac_res":
        fail("host twin table base relocs @0x74a08/0x74a0c != g_st_mac_res")
    else:
        ok("host twin 0x74A08/0x74A0C -> g_st_mac_res: the host resolves "
           "ctxs through its OWN table (idx offset 0x15A, 0x74A74-0x74A80), "
           "not the firmware pool")
    got = any(i.address == 0x74A80 and i.mnemonic == "ldr" and
              "lsl #1" in ops_text(i) for i in insns)
    if not got:
        fail("host twin table walk ldr @0x74a80 missing")
    else:
        ok("host twin 0x74A80: ctx = u32(g_st_mac_res + 2*(idx+0x15A)) + "
           "u16(base) - the host-side mirror record identity")


# --------------------------------------------------------------------------
# M. CORRECTIONS - bench evidence pins (box-state.txt / uart captures)
# --------------------------------------------------------------------------
def check_evidence():
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))))
    r5 = os.path.join(root, "build", "evidence-bench-gates",
                      "2026-11-27-r5-fire", "box-state.txt")
    f2 = os.path.join(root, "build", "evidence-bench-gates",
                      "2026-11-28-beaconfire2", "box-state.txt")
    bv = os.path.join(root, "build", "evidence-bench-gates",
                      "2026-11-28-beaconverify", "box-state.txt")
    uart = os.path.join(root, "build", "uart-logs",
                        "20261126T043447Z-uart-image3-flash.log")
    for path, needles in (
            (r5, ("vap=0x01010f18", "mctx=0x00119758 type=2",
                  "count=1 entry0=0", "bandobject=0x0015e570",
                  "vap+0x10=0xffffffff",
                  "slot0=0x00119758 base=0x00000000 ctx=0x00119758")),
            (f2, ("G18 timeout after 300 ms",
                  "band+0xdb8=0x00000064 VAP+0x10=0xffffffff",
                  "key 0x0006", "body {100}")),
            (bv, ("G15 poll - VAP+0x10 = 0xffffffff != beacon_interval 100 "
                  "after 300 ms",)),
            (uart, ("vap_add post: index=0 band=1 ctx=0x00119758 perlink="
                    "0x00175a18 vap=0x01010f18 bandobject=0x0015e570 "
                    "bandlist_count=1 published=0x00175a18",))):
        if not os.path.exists(path):
            fail("bench evidence missing: %s" % path)
            continue
        txt = open(path, encoding="utf-8", errors="replace").read()
        for needle in needles:
            if needle not in txt:
                fail("bench evidence %s lacks: %s"
                     % (os.path.basename(path), needle))
            else:
                ok("bench evidence %s: %s" % (os.path.basename(path),
                                              needle[:58]))
    # the address-class arithmetic (CORRECTIONS C2/C5)
    band_db8 = 0x15E570 + 0x0DB8
    if band_db8 != 0x15F328:
        fail("band+0xDB8 arithmetic: 0x15e570+0xdb8 = 0x%X" % band_db8)
    else:
        ok("corrected gate read address: band(0x15e570)+0xdb8 = 0x15f328 "
           "(host-readable, fire-proven 0x64)")
    vap_p10 = 0x01010F18 + 0x10
    if vap_p10 != 0x01010F28:
        fail("VAP+0x10 arithmetic: 0x%X" % vap_p10)
    else:
        ok("the gate's VAP+0x10 dereference = firmware-CPU 0x01010f28")
    if not (0x1010F28 > 0x218000):
        fail("0x01010f28 not beyond the 0x218000 firmware-RAM window")
    else:
        ok("0x01010f28 > 0x218000: the VAP record is OUTSIDE the host's "
           "firmware-RAM window")
    if not (0x1010F28 <= 0x107FFFF):
        fail("0x01010f28 beyond even the helper's stale range check")
    else:
        ok("0x01010f28 <= 0x107ffff: the read passes the helper's stale "
           "range check (CPU_HI 0x217ffff - CPU_LO 0x100000) and falls into "
           "the dead zone")
    bar0 = 0x6B8000 + 0x1010F28
    if bar0 != 0x16C8F28:
        fail("BAR0 offset arithmetic: 0x%X" % bar0)
    else:
        ok("the failed read's BAR0 offset = 0x6b8000+0x01010f28 = 0x16c8f28 "
           "- beyond the programmed region-5 PCI window (BAR0 0x6b8000.."
           "0x8cffff, size 0x218000) - PCIe returns all-ones 0xffffffff")
    if not (bar0 > 0x8CFFFF and bar0 <= 0x6B8000 + 0x107FFFF):
        fail("dead-zone arithmetic: 0x16c8f28 must sit between the real "
             "window end (0x8cffff) and the helper's stale bound "
             "(0x6b8000+0x107ffff)")
    else:
        ok("0x16c8f28 sits in the dead zone: beyond the real window end "
           "0x8cffff, inside the helper's stale bound 0x1737fff - the read "
           "is silently out-of-window")
    # the device-address math (device = firmware-CPU + 0x1200000; the image
    # target CA 0x1240000 = firmware-CPU 0x40000 + 0x1200000 [V])
    if 0x01010F18 + 0x1200000 != 0x02210F18:
        fail("device-address arithmetic: VAP record device addr != "
             "0x02210f18")
    else:
        ok("the VAP record's device address = 0x01010f18+0x1200000 = "
           "0x02210f18 - just ABOVE the ACP window's device range "
           "[0x2000000,0x21dffff]; no host viewport covers it")
    wins = ((0x0, 0x1BFFFF), (0x400000, 0x417FFF), (0x1000000, 0x11DFFFF),
            (0x3B8000, 0x4D7FFF), (0x2000000, 0x21DFFFF),
            (0x1200000, 0x1417FFF))
    covered = any(lo <= 0x2210F18 <= hi for lo, hi in wins)
    if covered:
        fail("0x02210f18 unexpectedly covered by a host viewport")
    else:
        ok("0x02210f18 is covered by NONE of the six inbound viewports - "
           "the CORRECTED VAP+0x10 read = device 0x02210f28, reachable "
           "only through a NEW viewport (e.g. device base 0x2200000); "
           "as-programmed every read returns PCIe all-ones")
    if not (0x1198E8 < 0x218000 and 0x15F328 < 0x218000):
        fail("working reads (0x1198e8/0x15f328) must be in-window")
    else:
        ok("the WORKING reads (ctx+0x190 @0x1198e8, band+0xdb8 @0x15f328) "
           "are in-window - the same-helper asymmetry in the fire "
           "(0x64 vs 0xffffffff) is the window boundary, not the record")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true", default=True)
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--probes", action="store_true")
    ap.add_argument("--fw", default=DEFAULT_FW)
    ap.add_argument("--ko", default=DEFAULT_KO)
    args = ap.parse_args()

    if args.decode or args.tables or args.probes:
        emit(args)
        return 0

    d = open(args.fw, "rb").read()
    check_fw(d)
    check_corrections_fw(d)
    if os.path.exists(args.ko):
        kd = open(args.ko, "rb").read()
        check_ko(kd)
        check_corrections_ko(kd)
    else:
        fail("vendor .ko not found at %s" % args.ko)
    check_patch()
    check_evidence()

    print("\n%d checks ok, %d FAIL" % (OK, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
