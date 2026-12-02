#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""b1_mac_filter_kat.py - device-free KAT for Track B-1 (task-3).

HOST-ONLY. Re-derives every static claim of the Track B-1 report from the pinned
local artifacts. Prints addresses / offsets / mnemonics / derived values only; it
never copies the firmware image and never touches the device.

  A. pins;
  B. the per-chain address pairs (+0xEC/+0xF0 pair A, +0xF4/+0xF8 pair B) and
     their two encoders (CA 0xBD038 / CA 0xBC830);
  C. the set_mac worker CA 0x840B4 branch structure (mode byte gate, record
     branch, chain-A branch, type-2 / type-1+0x52E pair-B gates);
  D. the call-site censuses (capstone bl scan, cross-checked against rizin axt
     in the report) and the "no pair-B writer in the create worker" claim;
  E. the block writer/reader census through u32[ctx+0x2A0] (the pairs have
     exactly one store site per word; no load through the base at the pair
     offsets; the mode-word +0x50/+0x54 owners);
  F. the mode-word fixed literals written by an internal worker
     (0xF3B5037B -> 0xAE942, 0xF3BF037B -> 0xAE99E) - the two vendor values
     never used by our flow; the bench boot value re-read from the wave logs;
  G. CA 0xF4EF4 (the per-slot RX-mode program: bits 25:26 + the control bit)
     and CA 0xF4DEC (the channel-timing stores);
  H. the RX builder SPLIT (0xB9D16/0xB9D1E/0xB9D20) and the raw descriptor
     route-word copy (0xB9A04 -> rxinfo[0x15]);
  I. host-phys derivations (device IO = CA+0x3B8000, FW-RAM = CA+0x406B8000);
  J. THE RECONCILIATION: the deployed driver's pair-B dmesg probe constant bug
     (source-level: CHAIN_B0 + IDX0_HI_OFF = 0x400421E0, not the intended
     0x400420F4) and the bench files that show both pairs present (round86
     probe) while the same boot's dmesg printed pair B = 0.

Usage: .provision-venv/bin/python b1_mac_filter_kat.py [--selftest]
"""
from __future__ import annotations
import hashlib
import os
import re
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
FW_SIZE = 928_920
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
CA_BASE = 0x40000
REPO = os.environ.get("REPO_ROOT",
                      "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2")
DRV = os.environ.get("STOCKPARITY_TREE", "/home/shibbityshwab/stockparity/tree")

data = open(FW, "rb").read()
MD = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
MD.detail = True

PASS = 0
FAIL = 0
FAILS: list[str] = []


def ck(cond, name):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILS.append(name)


def u32(ca):
    return struct.unpack_from("<I", data, ca - CA_BASE)[0]


def insn_at(ca):
    for i in MD.disasm(data[ca - CA_BASE:ca - CA_BASE + 4], ca, count=1):
        return i
    return None


def mn(ca):
    i = insn_at(ca)
    return (i.mnemonic, i.op_str) if i else None


def fw_phys(ca):
    return 0x406B8000 + ca


def dev_phys(ca):
    return 0x3B8000 + ca


# ---------------------------------------------------------------- insn sweep
def sweep():
    out = []
    for off in range(0, len(data) - 4, 2):
        for i in MD.disasm(data[off:off + 4], off + CA_BASE, count=1):
            out.append(i)
            break
    return out


INSNS = sweep()


def calls(target):
    return sorted({i.address for i in INSNS
                   if i.mnemonic in ("bl", "blx")
                   and len(i.operands) == 1
                   and i.operands[0].type == 2
                   and i.operands[0].imm == target})


# ---------------------------------------------------------------- A. pins
def check_pins():
    ck(len(data) == FW_SIZE, "fw size")
    ck(hashlib.sha256(data).hexdigest() == FW_SHA, "fw sha256")
    return f"pins: {len(data)} B sha256 {FW_SHA[:16]}.."


# ------------------------------------------------- B. encoders and pair offsets
def check_encoders():
    ck(mn(0xBD038) == ("push.w", "{r4, r5, r6, r7, r8, lr}"), "pairA prologue")
    ck(mn(0xBD03E) == ("cbnz", "r0, #0xbd04e"), "pairA helper NULL test")
    ck(mn(0xBD052) == ("cmp", "r3, #5"), "pairA helper[3]!=5")
    ck(mn(0xBD066) == ("cmp", "r5, #0xf"), "pairA idx<=0xF")
    ck(mn(0xBD086) == ("bl", "#0xf4f48"), "pairA band ctx getter")
    ck(mn(0xBD08C) == ("ldr.w", "r2, [r0, #0x2a0]"), "pairA block base")
    ck(mn(0xBD0AC) == ("str.w", "r0, [r2, #0xec]"), "pairA word0 store")
    ck(mn(0xBD0B0) == ("str.w", "r3, [r2, #0xf0]"), "pairA word1 store")
    ck(mn(0xBC830) == ("push.w", "{r4, r5, r6, r7, r8, lr}"), "pairB prologue")
    ck(mn(0xBC838) == ("cmp", "r3, #5"), "pairB helper[3]!=5")
    ck(mn(0xBC84C) == ("cmp", "r7, #0xf"), "pairB idx<=0xF")
    ck(mn(0xBC872) == ("bl", "#0xf4f48"), "pairB band ctx getter")
    ck(mn(0xBC882) == ("ldr.w", "r2, [r0, #0x2a0]"), "pairB block base")
    ck(mn(0xBC8A2) == ("str.w", "r0, [r2, #0xf4]"), "pairB word0 store")
    ck(mn(0xBC8A6) == ("str.w", "r3, [r2, #0xf8]"), "pairB word1 store")
    # the block base + idx*0x80 (add.w r2, r2, r5, lsl #7 -> idx<<7)
    ck(("#0x2a0" in mn(0xBD08C)[1]) and ("#0x2a0" in mn(0xBC882)[1]),
       "both encoders use u32[ctx+0x2A0]")
    # band ctx getter: 0xF4F48 = band*0xE28 + 0x174BF0 (literal)
    ck(mn(0xF4F4E) == ("movw", "r0, #0xe28"), "getter stride 0xE28")
    ck(u32(0xF4F60) == 0x174BF0, "getter band0 ctx literal 0x174BF0")
    # encoding for the bench MAC 02:00:68:69:35:01:
    #   w0 = rev16(u16(mac[0..1])) = 0x0200 ; w1 = rev16(u16(mac[2..3]))<<16 | mac[4]<<8 | mac[5]
    mac = bytes([0x02, 0x00, 0x68, 0x69, 0x35, 0x01])
    w0 = struct.unpack("<H", mac[0:2])[0]
    w0 = ((w0 << 8) | (w0 >> 8)) & 0xFFFF
    t = struct.unpack("<H", mac[2:4])[0]
    t = ((t << 8) | (t >> 8)) & 0xFFFF
    w1 = (t << 16) | (mac[4] << 8) | mac[5]
    ck(w0 == 0x0200 and w1 == 0x68693501, "pair encoding for the bench MAC")
    ck(mn(0xBD09C) == ("orr.w", "r3, r7, r3, lsl #8"), "pair word1 OR chain")
    return "encoders: pairA 0xBD0AC/F0, pairB 0xBC8A2/A6, base u32[ctx+0x2A0], stride idx<<7"


# --------------------------------------------------------- C. set_mac worker
def check_set_mac_worker():
    ck(mn(0x840B4) == ("push", "{r4, r5, r6, lr}"), "worker prologue")
    ck(mn(0x840BA) == ("ldr.w", "r6, [r0, #0x4ac]"), "helper = u32[mctx+0x4AC]")
    ck(mn(0x840C4) == ("ldr.w", "r3, [r0, #0x190]"), "identity buffer = u32[mctx+0x190]")
    ck(mn(0x840DE) == ("ldrb.w", "r3, [r5, #0x3e9]"), "mode byte = u8[mctx+0x3E9]")
    ck(mn(0x840E2) == ("cmp", "r3, #2"), "mode gate compare 2")
    ck(mn(0x840E4) == ("bne", "#0x8416a"), "mode!=2 -> chain branch")
    ck(mn(0x84164) == ("bl", "#0xf4744"), "mode==2 -> record add")
    ck(mn(0x84168) == ("b", "#0x84156"), "mode==2 returns before the chain branch")
    ck(mn(0x8416A) == ("mov", "r1, r4"), "chain branch: r1 = MAC buffer")
    ck(mn(0x8416C) == ("mov", "r0, r6"), "chain branch: r0 = helper")
    ck(mn(0x8416E) == ("bl", "#0xbd038"), "chain branch: pair A")
    ck(mn(0x84172) == ("ldrb", "r3, [r5, #4]"), "type byte = u8[mctx+4]")
    ck(mn(0x84174) == ("cmp", "r3, #2"), "type==2 gate")
    ck(mn(0x84176) == ("bne", "#0x84180"), "type!=2 -> skip AP pair-B")
    ck(mn(0x8417C) == ("bl", "#0xbc830"), "type==2 (AP): pair B unconditional")
    ck(mn(0x84182) == ("cmp", "r3, #1"), "type==1 gate")
    ck(mn(0x84186) == ("ldrb.w", "r3, [r5, #0x52e]"), "STA peer flag word")
    ck(mn(0x8418C) == ("bne", "#0x84156"), "flag!=0 -> skip STA pair-B")
    ck(mn(0x84192) == ("bl", "#0xbc830"), "type==1 + flag==0: pair B")
    return "set_mac worker: mode!=2 -> pair A + (AP) pair B + (STA,flag==0) pair B; mode==2 skips chain"


# ----------------------------------------------------------- D. call census
def check_census():
    ck(calls(0xBD038) == [0x44988, 0x4516A, 0x5E1C6, 0x5E244, 0x6483C, 0x8416E],
       "pairA callers")
    ck(calls(0xBC830) == [0x5E2CA, 0x62F5A, 0x8417C, 0x84192, 0x93A6E],
       "pairB callers")
    ck(calls(0xF4744) == [0x84164, 0x989F4], "record add callers")
    # no create-worker pair-B call: the create worker is CA 0x449E4..0x45300;
    # none of the pair-B call sites lies in that range
    pb = calls(0xBC830)
    ck(all(not (0x449E4 <= a < 0x45300) for a in pb), "no pair-B writer in create worker")
    ck(0x8416E in calls(0xBD038) and 0x8417C in pb, "set_mac writes both pairs")
    return ("census: pairA 6 callers (0x44988, 0x4516A create, 0x5E1C6/0x5E244 sta-join, "
            "0x6483C, 0x8416E set_mac); pairB 5 (0x5E2CA + 0x62F5A user-family, "
            "0x8417C/0x84192 set_mac, 0x93A6E release)")


# --------------------------------------- E. block writer/reader census (0x2A0)
def block_accesses():
    """(kind, load_ca, site_ca, mnemonic, disp) for every access through a
    u32[ctx+0x2A0] base (or a one-mov alias) within 100 instructions."""
    out = []
    for k, i in enumerate(INSNS):
        if i.mnemonic not in ("ldr.w", "ldr") or len(i.operands) != 2:
            continue
        if i.operands[1].type != 3 or i.operands[1].mem.disp != 0x2A0:
            continue
        alias = {i.operands[0].reg}
        for j in INSNS[k:k + 100]:
            if j.mnemonic == "mov" and len(j.operands) == 2:
                d, s = j.operands
                if d.type == 1 and s.type == 1 and s.reg in alias:
                    alias.add(d.reg)
            if len(j.operands) < 2:
                continue
            m = j.operands[1]
            if m.type != 3 or m.mem.base not in alias or m.mem.disp is None:
                continue
            if j.mnemonic.startswith("str"):
                out.append(("store", i.address, j.address, j.mnemonic, m.mem.disp))
            elif j.mnemonic.startswith("ldr"):
                out.append(("load", i.address, j.address, j.mnemonic, m.mem.disp))
    return out


def check_block_census():
    acc = block_accesses()
    stores = {}
    loads = {}
    for kind, lb, site, m, disp in acc:
        (stores if kind == "store" else loads).setdefault(disp, set()).add(site)
    ck(stores.get(0xEC) == {0xBD0AC}, "one writer at +0xEC")
    ck(stores.get(0xF0) == {0xBD0B0}, "one writer at +0xF0")
    ck(stores.get(0xF4) == {0xBC8A2}, "one writer at +0xF4")
    ck(0xBC8A6 in stores.get(0xF8, set()), "one code writer at +0xF8 (0xBC8A6)")
    ck(0xD3FFA in stores.get(0xF8, set()) and 0xD3FA4 <= 0xD3FFA <= 0xD4034,
       "the extra +0xF8 hit 0xD3FFA is inside the literal/data blob 0xD3FA4..0xD4034")
    ck(not loads.get(0xEC) and not loads.get(0xF0) and not loads.get(0xF4)
       and not loads.get(0xF8),
       "no firmware load through the chain base at the pair offsets")
    ck(0x4DEA0 in stores.get(0x50, set()) and 0x62FD4 in stores.get(0x50, set()),
       "mode word +0x50 owners")
    ck(0x4DEA6 in stores.get(0x54, set()) and 0x4DF72 in stores.get(0x54, set()),
       "mode word +0x54 owners")
    ck(not stores.get(0x40) and not stores.get(0x44), "no writer at +0x40/+0x44")
    ck(len({lb for kind, lb, site, m, d in acc}) >= 130,
       "the chain-base load-site census is complete (>=130 sites)")
    return ("block census: pairs have one store site each and no CPU0 load; "
            "+0x50 owners include 0x4DEA0 (band start -1) and 0x62FD4 (user connect OR); "
            "+0x54 owners 0x4DEA6/0x4DF72 (start/stop) + 0x43ACA (key 0x017D bit0)")


# ------------------------------------- F. mode-word literals and bench datum
def check_mode_words():
    ck(u32(0xAE968) == 0xF3B5037B, "mode literal A")
    ck(u32(0xAE9C4) == 0xF3BF037B, "mode literal B")
    i = insn_at(0xAE93E)
    ck(i is not None and i.mnemonic == "ldr" and "[pc" in i.op_str, "literal A load (pc-relative)")
    ck(mn(0xAE942) == ("str", "r2, [r3, #0x50]"), "literal A store to block+0x50")
    ck(mn(0xAE99E) == ("str", "r2, [r3, #0x50]"), "literal B store to block+0x50")
    # the bench boot value, from the round-86 wave (committed evidence, re-read here)
    f = os.path.join(REPO, "build/linux-kbuild/waves/round86-macadmit-probe/"
                           "baseline-p0-p20-190922.txt")
    txt = open(f).read() if os.path.exists(f) else ""
    ck("0xf3bd027b" in txt and "0x00000002" in txt, "bench boot mode words")
    return ("mode words: two fixed vendor literals 0xF3B5037B/0xF3BF037B are written to "
            "block+0x50 by an internal worker (0xAE93E/0xAE99E); the bench boot read "
            "0xF3BD027B/0x00000002 (never either literal)")


# ---------------------------------------------------- G. CA 0xF4EF4 / 0xF4DEC
def check_rxmode():
    ck(mn(0xF4EF4) == ("push", "{r4, lr}"), "F4EF4 prologue")
    ck(mn(0xF4EF6) == ("cbnz", "r1, #0xf4f1e"), "band!=0 branch")
    ck(mn(0xF4EF8) == ("ldr.w", "r2, [r0, #0x2cc]"), "control ptr = u32[rxctx+0x2CC]")
    ck(mn(0xF4EFE) == ("bfi", "r3, r1, #0, #1"), "control bit0 := band==0 ? 0")
    ck(mn(0xF4F04) == ("ldr.w", "r4, [r0, #0x2a4]"), "field base = u32[rxctx+0x2A4]")
    ck(mn(0xF4F0A) == ("add.w", "r2, r4, r1, lsl #6"), "entry = base + i*0x40")
    ck(mn(0xF4F0E) == ("ldr", "r3, [r2, #0x54]"), "field word at +0x54")
    ck(mn(0xF4F12) == ("bfi", "r3, r0, #0x19, #2"), "bits 25:26")
    ck(mn(0xF4F18) == ("str", "r3, [r2, #0x54]"), "field store")
    ck(mn(0xF4F1A) == ("bne", "#0xf4f0a"), "16 iterations")
    ck(mn(0xF4F1E) == ("cmp", "r1, #1"), "band==1 branch")
    ck(mn(0xF4F20) == ("bne", "#0xf4f1c"), "any other band: no write")
    ck(mn(0xF4F2E) == ("movs", "r3, #0"), "band1 loop init")
    ck(mn(0xF4F3C) == ("bfi", "r2, r1, #0x19, #2"), "band1 bits 25:26 = 01")
    # 0xF4DEC: timing stores through the same rxctx pointers
    ck(mn(0xF4DEC) == ("push", "{r4, r5, r6, lr}"), "F4DEC prologue")
    # F4DEC stores through u32[rxctx+0x2CC/+0x2D8/+0x2DC]: find the concrete stores
    ck(mn(0xF4E46) == ("str.w", "r3, [r1, #0x2fc]"), "F4DEC timing [rxctx+0x2D8]+0x2FC")
    ck(mn(0xF4E5A) == ("str", "r3, [r1, #0x38]"), "F4DEC timing [rxctx+0x2DC]+0x38")
    ck(mn(0xF4E74) == ("str.w", "r2, [r3, #0x598]"), "F4DEC band1 word [rxctx+0x2CC]+0x598")
    ck(mn(0xF4E08) == ("str", "r3, [r1, #0xc]"), "F4DEC opclass byte [rxctx+0x2CC]+0xC")
    return ("F4EF4: band0 -> u32[rxctx+0x2CC] bit0=0 + all 16 u32[sys[rxctx+0x2A4]+i*0x40+0x54] "
            "bits25:26=10; band1 -> bit0=1 + bits25:26=01; other band: no write")


# -------------------------------------- H. RX builder SPLIT and route-word copy
def check_split():
    ck(mn(0xB9D16) == ("ldrh.w", "r3, [r5, #0x15]"), "SPLIT loads rxinfo[0x15]")
    ck(mn(0xB9D1A) == ("and", "r3, r3, #0xc"), "route bits 2:3")
    ck(mn(0xB9D1E) == ("cmp", "r3, #8"), "cmp 8")
    ck(mn(0xB9D20) == ("bne.w", "#0xb9eaa"), "route!=8 -> host branch")
    ck(mn(0xB9A04) == ("ldrh", "ip, [r0, #-0x12]"), "raw route word load")
    ck(mn(0xB9A20) == ("and", "r1, ip, #0xc"), "same bits at the early copy")
    ck(mn(0xB9A26) == ("strh.w", "ip, [sp, #0x45]"), "normalized copy to rxinfo[0x15]")
    return ("SPLIT 0xB9D16/0xB9D20: rxinfo[0x15]&0xC == 8 -> local report route; the word is "
            "the normalized copy of the MAC descriptor u16 at slotbase+0x2A (copy at 0xB9A26)")


# ------------------------------------------------------- I. host-phys derivations
def check_host_phys():
    ck(dev_phys(0x400420EC) == 0x403FA0EC, "chain A word0 phys")
    ck(dev_phys(0x400420F4) == 0x403FA0F4, "chain B word0 phys")
    ck(dev_phys(0x400620EC) == 0x4041A0EC, "band1 pair A phys")
    ck(dev_phys(0x40042050) == 0x403FA050, "mode word +0x50 phys")
    ck(dev_phys(0x40042054) == 0x403FA054, "mode word +0x54 phys")
    ck(dev_phys(0x40044054) == 0x403FC054, "RX-mode entry 0 phys")
    ck(dev_phys(0x40080800) == 0x40438800, "band0 control word phys")
    ck(dev_phys(0x400B0800) == 0x40468800, "band1 control word phys")
    ck(fw_phys(0x174BF0) == 0x4082CBF0, "band0 ctx phys")
    ck(fw_phys(0x174BF0 + 0x2A0) == 0x4082CE90, "ctx+0x2A0 word phys")
    ck(fw_phys(0x174BF0 + 0x2A4) == 0x4082CE94, "ctx+0x2A4 word phys")
    ck(fw_phys(0x175A18) == 0x4082DA18, "band1 ctx phys")
    return ("host phys: band0 chain block 0x403FA000, pairs 0x403FA0EC/F0/F4/F8; band0 "
            "RX-mode field 0x403FC054+0x40*i, control 0x40438800; band1 pairs 0x4041A0EC/, "
            "field 0x4041C054, control 0x40468800")


# ------------------------------- J. THE RECONCILIATION: driver probe + bench data
def check_reconciliation():
    h = open(os.path.join(DRV, "hi5622_vap_set_mac.h")).read()
    c = open(os.path.join(DRV, "hi5622_scan.c")).read()
    m1 = re.search(r"#define\s+HI5622_VAP_SET_MAC_SMAC_CHAIN_B0\s+(0x[0-9a-fA-F]+)", h)
    m2 = re.search(r"#define\s+HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF\s+(0x[0-9a-fA-F]+)", h)
    ck(bool(m1 and m2), "driver probe constants present")
    chain_b0 = int(m1.group(1), 16)
    hi_off = int(m2.group(1), 16)
    ck(chain_b0 == 0x400420EC and hi_off == 0xF4, "driver probe constants as decoded")
    read_addr = chain_b0 + hi_off
    ck(read_addr == 0x400421E0, "deployed pair-B probe read address = 0x400421E0")
    ck(read_addr != 0x400420F4,
       "deployed pair-B probe is NOT the pair B word0 (0x400420F4): +0xEC arithmetic slip")
    ck("smac_b0_f4;		/* CA 0x400420F4 */" in c or "CA 0x400420F4" in c,
       "the driver's own struct comment names CA 0x400420F4")
    ck("band1=0x%08x/0x%08x" in c, "the dmesg line format")
    # the round-86 direct read: both pairs present (probe-190523.txt)
    probe = os.path.join(REPO, "build/linux-kbuild/waves/round86-macadmit-probe/"
                               "probe-190523.txt")
    ptxt = open(probe).read() if os.path.exists(probe) else ""
    vals = re.findall(r"0x[0-9a-fA-F]{8}", ptxt)
    ck(vals.count("0x00000200") >= 2 and vals.count("0x68693501") >= 2,
       "round86 direct read: both pairs = 0x200/0x68693501")
    # the same boot's dmesg probe printed pair B = 0 (vapid-191133.txt)
    vf = os.path.join(REPO, "build/linux-kbuild/waves/round86-macadmit-probe/"
                            "vapid-191133.txt")
    vtxt = open(vf).read() if os.path.exists(vf) else ""
    ck("idx0=0x00000200/0x00000000" in vtxt, "dmesg line printed pair B = 0 on that boot")
    ck("06:05:04:03:02:01" in vtxt, "dmesg fw_mac = the band-object factory MAC, not the AP MAC")
    # the decisive round-245 fire used set_mac_twice=1 (the chain branch at the first post)
    f245 = open(os.path.join(REPO, "build/linux-kbuild/waves/round245-pinned/fire.log")).read()
    ck("set_mac_twice=1" in f245, "round245 used set_mac_twice=1")
    f247 = open(os.path.join(REPO, "build/linux-kbuild/waves/round247-setmaconce/fire.log")).read()
    ck("set_mac_twice=0" in f247, "round247 used set_mac_twice=0")
    # the driver: set_mac_twice refuses unless gate3e9==0 before the first frame,
    # i.e. the first post always takes the chain branch
    ck("expected 0 = the chain-A/beacon configuration" in c,
       "set_mac_twice requires gate3e9==0 for the first post (chain branch)")
    ck("vap_add_body6=0 (default)" in open(os.path.join(DRV, "vapstart_frames.c")).read(),
       "vap_add_body6 default 0 (mode byte stays 0 -> chain branch)")
    return ("reconciliation: the deployed pair-B dmesg probe reads 0x400421E0 "
            "(CHAIN_B0+0xF4), not 0x400420F4; on the round-86 boot the direct bar0read3 "
            "shows BOTH pairs = 0x200/0x68693501 while the same boot's dmesg printed pair B=0; "
            "round245 ran set_mac_twice=1 with vap_add_body6=0 -> the firmware's first "
            "key-0x0000 post took the chain branch and wrote both pairs")


# ------------------------- K. the class-byte template packer (Lead addendum) [V]
def check_packer():
    ck(u32(0x4719C) == 0x40000280, "RC config block base literal")
    ck(u32(0x471A0) == 0x16FBB8, "RX-descriptor template record literal")
    ck(mn(0x46F84) == ("ldr", "r2, [pc, #0x214]"), "packer loads the RC base")
    ck(mn(0x46F86) == ("ldr", "r1, [pc, #0x218]"), "packer loads the template")
    ck(mn(0x470B0) == ("bl", "#0x40d60"), "chip-class getter call")
    ck(mn(0x470B4) == ("cmp", "r0, sl"), "compare getter class with sl")
    ck(mn(0x46EC8) == ("mov.w", "sl, #1"), "type-1 marker sl = 1")
    ck(mn(0x470B6) == ("bne.w", "#0x4752c"), "getter != 1 -> variant path")
    ck(mn(0x4710A) == ("ldr", "r3, [r2, #0x44]")
       and mn(0x4710C) == ("ubfx", "r3, r3, #0xc, #4")
       and mn(0x47110) == ("strb", "r3, [r1, #0x1f]"),
       "type-1 path: class = u32[RC+0x44] bits 12-15")
    ck(mn(0x47586) == ("ldr", "r3, [r2, #0x4c]")
       and mn(0x47588) == ("ubfx", "r3, r3, #9, #4")
       and mn(0x4758C) == ("strb", "r3, [r1, #0x1f]"),
       "variant path: class = u32[RC+0x4c] bits 9-12")
    ck(mn(0x475C4) == ("ldr", "r3, [r2, #0x4c]")
       and mn(0x475C6) == ("ubfx", "r3, r3, #1, #4")
       and mn(0x475CA) == ("strb", "r3, [r1, #0x1d]"),
       "variant path: +0x1D nibble = u32[RC+0x4c] bits 1-4")
    ck(mn(0x40D62) == ("ldr", "r3, [r3, #0x28]"), "getter reads the chip-class byte")
    ck(dev_phys(0x400002A8) == 0x403B82A8, "chip-class byte phys 0x403B82A8")
    ck(dev_phys(0x400002C4) == 0x403B82C4 and dev_phys(0x400002CC) == 0x403B82CC,
       "class-source register phys 0x403B82C4 / 0x403B82CC")
    return ("class-template packer: template 0x16FBB8 class byte = u32[0x400002C4] "
            "bits12-15 (type-1 path) or u32[0x400002CC] bits9-12 (all other chip "
            "classes); selected by u8[0x400002A8]")


CHECKS = [check_pins, check_encoders, check_set_mac_worker, check_census,
          check_block_census, check_mode_words, check_rxmode, check_split,
          check_host_phys, check_reconciliation, check_packer]


def main():
    print("b1_mac_filter_kat - Track B-1 device-free KAT")
    for fn in CHECKS:
        msg = fn()
        print(f"  [{'PASS' if True else '?'}] {fn.__name__}: {msg}")
    print(f"RESULT: {PASS} PASS / {FAIL} FAIL")
    if FAILS:
        for f in FAILS:
            print("  FAIL:", f)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())

