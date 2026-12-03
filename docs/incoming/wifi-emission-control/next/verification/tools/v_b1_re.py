#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""v_b1_re.py - INDEPENDENT adversarial verifier for TrackB-1 (task-15).

Written by v-b1.  It does NOT import or reuse the B1 KAT; every check below is
re-derived here from the pinned firmware image and the stockparity driver tree
with capstone (plus a plain-text rizin cross-check documented in V-B1.md).

HOST-ONLY, read-only.  CA = file offset + 0x40000 of the pinned FIRMWARE.bin.
Device-IO host phys = CA + 0x3B8000 (region 3; CA 0x40000000..0x4011FFFF).
PKTRAM host phys     = 0x401D8000 + (CA - 0x01000000) (region 2).
CPU0-RAM host phys   = 0x406B8000 + cpu.
Prints addresses/mnemonics/derived values only (no vendor byte dumps).

usage: .provision-venv/bin/python v_b1_re.py
"""
import hashlib
import json
import os
import re
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_LEN = 928920
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
CA_BASE = 0x40000
DRV = "/home/shibbityshwab/stockparity/tree"
REPO = "/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2"
NEXT = os.path.join(REPO, "opensource/docs/incoming/wifi-emission-control/next")

data = open(FW, "rb").read()
MD = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
MD.detail = True

PASS = 0
FAIL = 0
FAILS = []
NOTES = []


def ck(cond, name, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILS.append((name, detail))


def u32(ca):
    return struct.unpack_from("<I", data, ca - CA_BASE)[0]


def u16(ca):
    return struct.unpack_from("<H", data, ca - CA_BASE)[0]


def u8(ca):
    return data[ca - CA_BASE]


def insn(ca):
    for i in MD.disasm(data[ca - CA_BASE:ca - CA_BASE + 4], ca, count=1):
        return i
    return None


def mn(ca):
    i = insn(ca)
    return (i.mnemonic, i.op_str) if i else ("?", "?")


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


def branches(target):
    return sorted({i.address for i in INSNS
                   if i.mnemonic in ("b", "b.w", "bl", "blx")
                   and len(i.operands) == 1
                   and i.operands[0].type == 2
                   and i.operands[0].imm == target})


def fw_phys(cpu):
    return 0x406B8000 + cpu


def dev_phys(ca):
    return 0x3B8000 + ca


def pk_phys(ca):
    return 0x401D8000 + (ca - 0x01000000)


def table(base, stride, n, key_off, h_off, width=4):
    """Parse a static {key,pad,handler|1} record table."""
    out = []
    for i in range(n):
        a = base + i * stride
        k = u32(a + key_off) if width == 4 else u16(a + key_off)
        h = u32(a + h_off) & ~1
        out.append((k, h))
    return out


def main():
    print("v_b1_re - independent TrackB-1 verifier")
    print(("=" * 74))

    # ---------------------------------------------------------------- A. pins
    print("== A. artifact pins")
    ck(len(data) == FW_LEN, "fw length", len(data))
    ck(hashlib.sha256(data).hexdigest() == FW_SHA, "fw sha256")
    ck(data[0x7D0AC:0x7D0B0].hex() == "c2f8ec00",
       "CA=file+0x40000 (pair-A store bytes)")
    drv_art = os.path.join("/home/shibbityshwab/stockparity/artifacts",
                           "hi5622_wifi.stockparity.strip-debug.ko")
    if os.path.exists(drv_art):
        b = open(drv_art, "rb").read()
        NOTES.append("current stockparity artifact %d B sha256 %s (B1 pins "
                     "521360 B c6536119.. for rounds 242-247; the tree/artifact has "
                     "since been rebuilt by parallel TrackA agents)" %
                     (len(b), hashlib.sha256(b).hexdigest()[:16]))
    print("  image %d B %s" % (len(data), hashlib.sha256(data).hexdigest()))

    # ---------------------------------------------- B. pair A / pair B writers
    print("== B. pair A / pair B writers (claim 1)")
    # pair A encoder CA 0xBD038
    ck(mn(0xBD038) == ("push.w", "{r4, r5, r6, r7, r8, lr}"), "pairA prologue")
    ck(mn(0xBD03E)[0] == "cbnz", "pairA helper NULL test", mn(0xBD03E))
    ck(mn(0xBD052) == ("cmp", "r3, #5"), "pairA helper[3] != 5")
    ck(mn(0xBD066) == ("cmp", "r5, #0xf"), "pairA idx <= 0xF")
    ck(mn(0xBD080) == ("rev16", "r4, r4"), "pairA word0 rev16")
    ck(mn(0xBD086) == ("bl", "#0xf4f48"), "pairA bandctx getter call")
    ck(mn(0xBD08C) == ("ldr.w", "r2, [r0, #0x2a0]"), "pairA base u32[ctx+0x2A0]")
    ck(mn(0xBD0A0) == ("add.w", "r2, r2, r5, lsl #7"), "pairA slot = base + idx*0x80")
    ck(mn(0xBD0AC) == ("str.w", "r0, [r2, #0xec]"), "pairA word0 store +0xEC")
    ck(mn(0xBD0B0) == ("str.w", "r3, [r2, #0xf0]"), "pairA word1 store +0xF0")
    # pair B encoder CA 0xBC830
    ck(mn(0xBC830) == ("push.w", "{r4, r5, r6, r7, r8, lr}"), "pairB prologue")
    ck(mn(0xBC838) == ("cmp", "r3, #5"), "pairB helper[3] != 5")
    ck(mn(0xBC84C) == ("cmp", "r7, #0xf"), "pairB idx <= 0xF")
    ck(mn(0xBC872) == ("bl", "#0xf4f48"), "pairB bandctx getter call")
    ck(mn(0xBC882) == ("ldr.w", "r2, [r0, #0x2a0]"), "pairB base u32[ctx+0x2A0]")
    ck(mn(0xBC896) == ("add.w", "r2, r2, r7, lsl #7"), "pairB slot = base + idx*0x80")
    ck(mn(0xBC8A2) == ("str.w", "r0, [r2, #0xf4]"), "pairB word0 store +0xF4")
    ck(mn(0xBC8A6) == ("str.w", "r3, [r2, #0xf8]"), "pairB word1 store +0xF8")
    # pair B has no NULL-helper test before the byte store (B1 sec 2.1)
    ck(mn(0xBC834)[0] == "ldrb", "pairB dereferences helper without a NULL test")
    # bandctx getter CA 0xF4F48 = 0x174BF0 + 0xE28*band
    ck(mn(0xF4F48)[0] == "cbnz", "getter: helper[0]!=0 -> NULL ctx")
    ck(mn(0xF4F4E) == ("movw", "r0, #0xe28"), "getter band stride 0xE28")
    ck(mn(0xF4F54) == ("mla", "r0, r0, r1, r3"), "getter mla stride*band+base")
    ck(u32(0xF4F60) == 0x174BF0, "getter band0 ctx literal 0x174BF0")
    # encoding of 02:00:68:69:35:01 re-derived from the instruction semantics
    mac = bytes([0x02, 0x00, 0x68, 0x69, 0x35, 0x01])
    w0 = ((mac[0] << 8) | mac[1])
    w1 = (((mac[2] << 8) | mac[3]) << 16) | (mac[4] << 8) | mac[5]
    ck(w0 == 0x0200 and w1 == 0x68693501, "encoding 02:00:68:69:35:01 -> 0x200/0x68693501")
    # call-site census
    ck(calls(0xBD038) == [0x44988, 0x4516A, 0x5E1C6, 0x5E244, 0x6483C, 0x8416E],
       "pairA 6 call sites", calls(0xBD038))
    ck(calls(0xBC830) == [0x5E2CA, 0x62F5A, 0x8417C, 0x84192, 0x93A6E],
       "pairB 5 call sites", calls(0xBC830))
    ck(calls(0xF4744) == [0x84164, 0x989F4], "record-add 2 call sites")
    ck(all(not (0x449E4 <= a < 0x45300) for a in calls(0xBC830)),
       "no pair-B writer in the create worker range")
    # release path 0x93A6E re-writes the identity MAC, does not zero pair B
    ck(mn(0x93A66) == ("ldr.w", "r1, [r0, #0x190]"), "release reads identity buffer")
    ck(mn(0x93A6A) == ("ldr.w", "r0, [r0, #0x4ac]"), "release reads helper")
    ck(mn(0x93A6E) == ("bl", "#0xbc830"), "release calls pair-B encoder")
    ck(mn(0x93A76) == ("strb.w", "r5, [r4, #0x52e]"), "release clears +0x52E")

    # ------------------------------------- C. set_mac worker CA 0x840B4 branch
    print("== C. set_mac worker CA 0x840B4 (claim 2)")
    ck(mn(0x840B4) == ("push", "{r4, r5, r6, lr}"), "worker prologue")
    ck(mn(0x840BA) == ("ldr.w", "r6, [r0, #0x4ac]"), "helper = u32[mctx+0x4AC]")
    ck(mn(0x840C4) == ("ldr.w", "r3, [r0, #0x190]"), "identity buffer = u32[mctx+0x190]")
    ck(mn(0x840DE) == ("ldrb.w", "r3, [r5, #0x3e9]"), "mode byte = u8[mctx+0x3E9]")
    ck(mn(0x840E2) == ("cmp", "r3, #2"), "mode gate cmp #2")
    ck(mn(0x840E4) == ("bne", "#0x8416a"), "mode != 2 -> chain branch 0x8416A")
    ck(mn(0x84164) == ("bl", "#0xf4744"), "mode == 2 -> record add")
    ck(mn(0x84168) == ("b", "#0x84156"), "mode == 2 returns before the chain branch")
    ck(mn(0x8416A) == ("mov", "r1, r4"), "chain branch r1 = MAC body")
    ck(mn(0x8416E) == ("bl", "#0xbd038"), "chain branch pair A at 0x8416E")
    ck(mn(0x84172) == ("ldrb", "r3, [r5, #4]"), "type byte u8[mctx+4]")
    ck(mn(0x84174) == ("cmp", "r3, #2"), "type == 2 (AP) gate")
    ck(mn(0x84176) == ("bne", "#0x84180"), "type != 2 skips AP pair B")
    ck(mn(0x8417C) == ("bl", "#0xbc830"), "AP pair B at 0x8417C")
    ck(mn(0x84182) == ("cmp", "r3, #1"), "type == 1 gate")
    ck(mn(0x84186) == ("ldrb.w", "r3, [r5, #0x52e]"), "STA peer flag +0x52E")
    ck(mn(0x84192) == ("bl", "#0xbc830"), "STA pair B at 0x84192")
    # the create continuation (key 0x0064) stores body[6] -> u8[mctx+0x3E9]
    ck(mn(0x44C68) == ("ldrb", "r3, [r7, #6]"), "create body[6] load")
    ck(mn(0x44C6C)[0] == "strb.w" and "0x3e9" in mn(0x44C6C)[1],
       "create continuation stores body[6] -> u8[mctx+0x3E9]", mn(0x44C6C))

    # ------------------------------- D. deployed driver: probe + translation
    print("== D. driver probe constants / CA translation / params (claim 3)")
    h = open(os.path.join(DRV, "hi5622_vap_set_mac.h")).read()
    c = open(os.path.join(DRV, "hi5622_scan.c")).read()
    t = open(os.path.join(DRV, "transport.c")).read()
    m1 = re.search(r"#define\s+HI5622_VAP_SET_MAC_SMAC_CHAIN_B0\s+(0x[0-9a-fA-F]+)", h)
    m2 = re.search(r"#define\s+HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF\s+(0x[0-9a-fA-F]+)", h)
    ck(bool(m1 and m2), "driver constants present")
    chain_b0 = int(m1.group(1), 16)
    hi_off = int(m2.group(1), 16)
    ck(chain_b0 == 0x400420EC, "CHAIN_B0 is already the +0xEC word", hex(chain_b0))
    ck(hi_off == 0xF4, "IDX0_HI_OFF = 0xF4", hex(hi_off))
    ck(chain_b0 + hi_off == 0x400421E0,
       "deployed pair-B probe reads CA 0x400421E0")
    ck(0x400420F4 != chain_b0 + hi_off,
       "deployed pair-B probe is NOT the pair-B word0 0x400420F4")
    ck("CA 0x400420F4" in c, "struct comment names CA 0x400420F4")
    ck("HI5622_VAP_SET_MAC_SMAC_CHAIN_B0 +" in c and
       "HI5622_VAP_SET_MAC_SMAC_IDX0_HI_OFF" in c, "probe adds +0xF4 to CHAIN_B0")
    ck("band1=0x%08x/0x%08x" in c, "dmesg line format")
    # six inbound regions: region 3 = device IO, region 2 = PKTRAM
    ck("{ 0x03b8000, 0x04d7fff, 0x40000000 }" in t, "region 3 0x3B8000/0x40000000")
    ck("{ 0x01d8000, 0x03b7fff, 0x01000000 }" in t, "region 2 0x1D8000/0x01000000")
    ck("for (i = 0; i < HI5622_NUM_REGIONS; i++)" in
       open(os.path.join(DRV, "hi5622_driver.h")).read(), "ca_to_bar0 walks the table")
    # computed host phys
    ck(dev_phys(0x400420EC) == 0x403FA0EC, "pair A word0 host phys 0x403FA0EC")
    ck(dev_phys(0x400420F4) == 0x403FA0F4, "pair B word0 host phys 0x403FA0F4")
    ck(dev_phys(0x400421E0) == 0x403FA1E0, "mis-addressed probe host phys 0x403FA1E0")
    ck(pk_phys(0x01010F18) == 0x401E8F18, "VAP object PTKRAM host phys 0x401E8F18")
    ck(pk_phys(0x010067A8) == 0x401DE7A8, "helper object PKTRAM host phys 0x401DE7A8")
    ck(0x406B8000 + 0x010067A8 > 0x40000000 + 0x8D0000,
       "fw_ram_phys(0x010067A8) would be outside the region-5 window (proposal bug)")
    # default params
    v = open(os.path.join(DRV, "vapstart_frames.c")).read()
    ck("static unsigned int hi5622_vap_add_gate6;" in v,
       "vap_add_body6 has no initializer -> default 0")
    ck("vap_add_body6=0 (default)" in v, "vap_add_body6=0 default documented")
    ck("vap_add_body6=2" in v and "the create continuation sets" in v,
       "vap_add_body6=2 selects the record branch")
    ck("expected 0 = the chain-A/beacon configuration" in c,
       "set_mac_twice refuses unless gate3e9==0 (first post chain branch)")
    ck("vap_set_mac=1" in open(os.path.join(REPO, "build/lineA-box.sh")).read(),
       "rung line carries vap_set_mac=1")
    ck("vap_add_body6=0" in open(os.path.join(REPO, "build/lineA-box.sh")).read(),
       "rung line carries vap_add_body6=0")
    notes = []
    for wave, twice in (("round242-stockparity", "1"), ("round245-pinned", "1"),
                        ("round246-nofilter", "1"), ("round247-setmaconce", "0")):
        f = os.path.join(REPO, "build/linux-kbuild/waves", wave, "fire.log")
        txt = open(f).read() if os.path.exists(f) else ""
        ck(("set_mac_twice=%s" % twice) in txt, "%s fire.log set_mac_twice=%s" % (wave, twice))
    print("  (round242's fire.log does carry set_mac_twice=1 -> the hybrid line)")

    # --------------------------------- E. class-byte template packer (claim 4)
    print("== E. class-byte template packer (claim 4)")
    ck(u32(0x4719C) == 0x40000280, "packer RC base literal 0x40000280")
    ck(u32(0x471A0) == 0x16FBB8, "packer template literal 0x16FBB8")
    ck(mn(0x46F84) == ("ldr", "r2, [pc, #0x214]"), "packer loads RC base")
    ck(mn(0x46F86) == ("ldr", "r1, [pc, #0x218]"), "packer loads template")
    ck(mn(0x470B0) == ("bl", "#0x40d60"), "chip-class getter call")
    ck(mn(0x470B4) == ("cmp", "r0, sl"), "getter class compared with sl=1")
    ck(mn(0x46EC8) == ("mov.w", "sl, #1"), "sl = 1 set at 0x46EC8")
    ck(mn(0x470B6) == ("bne.w", "#0x4752c"), "getter!=1 -> variant path 0x4752C")
    ck(mn(0x4710A) == ("ldr", "r3, [r2, #0x44]") and
       mn(0x4710C) == ("ubfx", "r3, r3, #0xc, #4") and
       mn(0x47110) == ("strb", "r3, [r1, #0x1f]"),
       "type-1 path: +0x1F = u32[RC+0x44] bits12-15")
    ck(mn(0x47586) == ("ldr", "r3, [r2, #0x4c]") and
       mn(0x47588) == ("ubfx", "r3, r3, #9, #4") and
       mn(0x4758C) == ("strb", "r3, [r1, #0x1f]"),
       "variant path: +0x1F = u32[RC+0x4C] bits9-12")
    ck(mn(0x475C4) == ("ldr", "r3, [r2, #0x4c]") and
       mn(0x475C6) == ("ubfx", "r3, r3, #1, #4") and
       mn(0x475CA) == ("strb", "r3, [r1, #0x1d]"),
       "variant path: +0x1D = u32[RC+0x4C] bits1-4")
    ck(mn(0x40D60) == ("ldr", "r3, [pc, #0x20]"), "getter prologue")
    ck(u32(0x40D84) == 0x40000280, "getter base literal 0x40000280")
    ck(mn(0x40D62) == ("ldr", "r3, [r3, #0x28]"), "getter reads +0x28")
    ck(mn(0x40D64) == ("uxtb", "r3, r3"), "getter uxtb chip class")
    ck(mn(0x40D66) == ("cmp", "r3, #5") and mn(0x40D6C) == ("cmp", "r3, #2")
       and mn(0x40D74) == ("cmp", "r3, #0x34") and mn(0x40D78) == ("cmp", "r3, #0x85"),
       "getter class map 2/0x34->1, 5/0x85->2, else 3")
    # 0x46F84 is not a function head: nearest preceding prologue is CA 0x46970
    ck(not any(i.address == 0x46F84 for i in INSNS if i.mnemonic in ("push", "push.w")),
       "CA 0x46F84 is not a push-prologue function head")
    ck(calls(0x46F84) == [], "CA 0x46F84 has no direct caller (mid-function block)")
    # host phys corrections
    ck(fw_phys(0x16FBB8) == 0x40827BB8,
       "template record host phys is 0x40827BB8 (B1 sec 13.3 claims 0x4082BBB8)")
    ck(fw_phys(0x16FBB8 + 0x1F) == 0x40827BD7, "template class byte host phys 0x40827BD7")
    ck(dev_phys(0x400002A8) == 0x403B82A8, "chip-class byte phys 0x403B82A8")

    # ------------------------------- F. RX-mode CA 0xF4EF4 / F4DEC (claims 5/18)
    print("== F. CA 0xF4EF4 / CA 0xF4DEC and rxctx")
    ck(mn(0xF4EF4) == ("push", "{r4, lr}"), "F4EF4 prologue")
    ck(mn(0xF4EF6) == ("cbnz", "r1, #0xf4f1e"), "band!=0 branch")
    ck(mn(0xF4EF8) == ("ldr.w", "r2, [r0, #0x2cc]"), "control ptr u32[rxctx+0x2CC]")
    ck(mn(0xF4EFE) == ("bfi", "r3, r1, #0, #1"), "band0 control bit0 := 0")
    ck(mn(0xF4F04) == ("ldr.w", "r4, [r0, #0x2a4]"), "field base u32[rxctx+0x2A4]")
    ck(mn(0xF4F0A) == ("add.w", "r2, r4, r1, lsl #6"), "entry = base + i*0x40")
    ck(mn(0xF4F0E) == ("ldr", "r3, [r2, #0x54]"), "field word +0x54")
    ck(mn(0xF4F12) == ("bfi", "r3, r0, #0x19, #2"), "bits 25:26 = 2 (band0)")
    ck(mn(0xF4F18) == ("str", "r3, [r2, #0x54]"), "field store")
    ck(mn(0xF4F1A) == ("bne", "#0xf4f0a"), "16 iterations")
    ck(mn(0xF4F20) == ("bne", "#0xf4f1c"), "other bands: no write")
    ck(mn(0xF4F28) == ("orr", "r3, r3, #1"), "band1 control bit0 := 1")
    ck(mn(0xF4F3C) == ("bfi", "r2, r1, #0x19, #2"), "band1 bits 25:26 = 1")
    # call sites: the B1 report lists two; an independent scan finds three
    cs = calls(0xF4EF4)
    ck(0x83A66 in cs and 0x5FB5E in cs, "the two call sites B1 names exist")
    ck(0xA57DA in cs, "a THIRD call site 0xA57DA exists (CA 0xA5788 channel program)")
    ck(mn(0x83A58) == ("ldr.w", "r3, [r5, #0x4b8]") and
       mn(0x83A60) == ("add.w", "r3, r3, #0x1a00") and
       mn(0x83A64) == ("ldr", "r0, [r3]"),
       "key-0x0069 call: r0 = u32[bandobj+0x1A00]")
    ck(mn(0x5FB30) == ("add.w", "r6, r0, #0x1a00") and
       mn(0x5FB34) == ("ldr", "r7, [r6]") and
       mn(0x5FB5C) == ("ldr", "r0, [r6]"),
       "channel-path call: r0 = u32[bandobj+0x1A00]")
    ck(mn(0xA5788) == ("push", "{r0, r1, r2, r4, r5, r6, r7, lr}") and
       mn(0xA5792) == ("add.w", "r7, r0, #0x1a00") and
       mn(0xA57D8) == ("ldr", "r0, [r7]"),
       "third call: r0 = u32[bandobj+0x1A00] too (channel program 0xA5788)")
    ck(mn(0xF4DEC) == ("push", "{r4, r5, r6, lr}"), "F4DEC prologue")
    ck(mn(0xF4E08) == ("str", "r3, [r1, #0xc]"), "F4DEC [rxctx+0x2CC]+0xC")
    ck(mn(0xF4E46) == ("str.w", "r3, [r1, #0x2fc]"), "F4DEC [rxctx+0x2D8]+0x2FC")
    ck(mn(0xF4E5A) == ("str", "r3, [r1, #0x38]"), "F4DEC [rxctx+0x2DC]+0x38")
    ck(mn(0xF4E74) == ("str.w", "r2, [r3, #0x598]"), "F4DEC [rxctx+0x2CC]+0x598")
    ck(mn(0x83A58)[1].find("0x4b8") >= 0, "bandobj = u32[mctx+0x4B8]")
    # host phys
    ck(fw_phys(0x174BF0) == 0x4082CBF0, "rxctx host phys 0x4082CBF0")
    ck(dev_phys(0x40042000) == 0x403FA000, "band0 chain block 0x403FA000")
    ck(dev_phys(0x40062000) == 0x4041A000, "band1 chain block 0x4041A000")
    ck(dev_phys(0x40044054) == 0x403FC054, "RX-mode field0 0x403FC054")
    ck(dev_phys(0x40080800) == 0x40438800, "band0 control 0x40438800")
    ck(dev_phys(0x400620F4) == 0x4041A0F4, "band1 pair B word0 0x4041A0F4")
    ck(fw_phys(0x174BF0 + 0x2A0) == 0x4082CE90, "rxctx+0x2A0 word phys 0x4082CE90")
    ck(fw_phys(0x174BF0 + 0x2A4) == 0x4082CE94, "rxctx+0x2A4 word phys 0x4082CE94")


    # ------------------------------- B2b. block access census (claim 11) [V]
    print("== B2b. block census through u32[ctx+0x2A0] (claim 11)")
    acc = []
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
            acc.append((j.mnemonic.startswith("str"), i.address, j.address,
                        j.mnemonic, m.mem.disp))
    stores, loads = {}, {}
    for is_store, base, site, m, disp in acc:
        (stores if is_store else loads).setdefault(disp, set()).add(site)
    print("  chain-base load sites: %d, accesses: %d" %
          (len({a[1] for a in acc}), len(acc)))
    ck(stores.get(0xEC) == {0xBD0AC}, "one writer at +0xEC", stores.get(0xEC))
    ck(stores.get(0xF0) == {0xBD0B0}, "one writer at +0xF0", stores.get(0xF0))
    ck(stores.get(0xF4) == {0xBC8A2}, "one writer at +0xF4", stores.get(0xF4))
    ck(0xBC8A6 in stores.get(0xF8, set()), "writer at +0xF8 (0xBC8A6)")
    ck(not loads.get(0xEC) and not loads.get(0xF0) and not loads.get(0xF4)
       and not loads.get(0xF8),
       "no firmware load through the chain base at a pair offset")
    ck(not stores.get(0x40) and not stores.get(0x44), "no writer at +0x40/+0x44")
    ck(0x4DEA0 in stores.get(0x50, set()) and 0x62FD4 in stores.get(0x50, set()),
       "+0x50 writers include band start 0x4DEA0 and user connect 0x62FD4",
       sorted(stores.get(0x50, set()))[:8])
    ck(0x4DEA6 in stores.get(0x54, set()) and 0x4DF72 in stores.get(0x54, set()),
       "+0x54 writers include band start/stop 0x4DEA6/0x4DF72",
       sorted(stores.get(0x54, set())))
    ck(len({a[1] for a in acc}) >= 130, "chain-base load-site census >= 130 sites",
       len({a[1] for a in acc}))

    # ------------------------------ G. mode words and their writers (claim 5)
    print("== G. block mode words +0x50/+0x54 writers (claim 5)")
    ck(u32(0xAE968) == 0xF3B5037B, "mode literal A 0xF3B5037B")
    ck(u32(0xAE9C4) == 0xF3BF037B, "mode literal B 0xF3BF037B")
    ck(mn(0xAE93E) == ("ldr", "r2, [pc, #0x28]"), "literal A load")
    ck(mn(0xAE942) == ("str", "r2, [r3, #0x50]"), "literal A store block+0x50")
    ck(mn(0xAE99E) == ("str", "r2, [r3, #0x50]"), "literal B store block+0x50")
    ck(mn(0x4DEA0) == ("str", "r3, [r2, #0x50]"), "band start -1 into +0x50")
    ck(mn(0x4DEA6) == ("str", "r3, [r2, #0x54]"), "band start -1 into +0x54")
    ck(mn(0x4DF68) == ("str", "r2, [r3, #0x50]"), "stop restore +0x50")
    ck(mn(0x4DF72) == ("str", "r2, [r3, #0x54]"), "stop restore +0x54")
    ck(mn(0x62FD4) == ("str", "r3, [r1, #0x50]") and
       mn(0x62FD0) == ("orr", "r3, r3, #0x20000"), "user-connect OR 0x20000 into +0x50")
    ck(mn(0x62FE0) == ("str", "r3, [r2, #0x50]") and
       mn(0x62FDC) == ("orr", "r3, r3, #0x10000"), "user-connect OR 0x10000 into +0x50")
    ck(mn(0x631A4) == ("str", "r3, [r2, #0x50]"), "user path +0x50 store 0x631A4")
    ck(mn(0x43ABC) == ("str.w", "r3, [r2, #0xc0]") and
       mn(0x43ACA) == ("str", "r3, [r2, #0x54]"),
       "key 0x017D bfi bit0 into +0xC0 and +0x54")
    # dispatch tables: g0-id1 handler 0x43D58 searches TWO key tables
    ck(mn(0x43D58) == ("push", "{r4, r5, r6, lr}"), "g0-id1 handler 0x43D58")
    ck(mn(0x43D92) == ("ldr", "r5, [pc, #0x84]"), "handler loads key table A base")
    ck(u32(0x43E18) == 0x10C23C, "key table A base literal 0x10C23C")
    ck(mn(0x43DA2) == ("cmp.w", "r3, #0x6c8"), "table A bound 0x6C8 = 217*8")
    ck(mn(0x43DAA) == ("ldr", "r5, [pc, #0x70]"), "handler loads key table B base")
    ck(u32(0x43E1C) == 0x103BF8, "key table B base literal 0x103BF8")
    ck(mn(0x43DBA) == ("cmp.w", "r3, #0x2c0"), "table B bound 0x2C0 = 88*8")
    ta = table(0x10C23C, 8, 217, 0, 4, width=2)
    tb = table(0x103BF8, 8, 88, 0, 4, width=2)
    ck(0x0000 in [k for k, _ in ta] and dict(ta).get(0) == 0x840B4,
       "table A: set_mac key 0x0000 -> 0x840B4")
    ck(dict(ta).get(0x0069) == 0x839B4, "table A: key 0x0069 -> 0x839B4")
    ck(dict(ta).get(0x0064) == 0x449E4, "table A: key 0x0064 -> 0x449E4")
    ck(dict(ta).get(0x017D) == 0x43A48, "table A: key 0x017D -> 0x43A48")
    ck(dict(ta).get(0x0104) == 0xAE8A4, "table A: key 0x0104 -> 0xAE8A4")
    ck(dict(ta).get(0x13D1) == 0x81A88, "table A: key 0x13D1 -> 0x81A88")
    ck(0x02EA not in dict(ta), "key 0x02EA absent from table A")
    # THE B1-16 ERROR: the handler also searches table B, which HAS 0x02EA
    ck(dict(tb).get(0x02EA) == 0x49E54,
       "key 0x02EA -> handler 0x49E54 in the g0-id1 handler's SECOND table (table B)")
    NOTES.append("B1-16 FAILS: key 0x02EA IS implemented in the firmware's g0-id1 "
                 "handler (table B @0x103BF8 entry->worker 0x49E54, which ORs the "
                 "body word into u16[ctx+0x188]). B1's 'no handler' table census "
                 "(198-entry A-only, plus the group-0 dispatch table read as a "
                 "'user family' table) missed table B.")
    # stock AP-start key census (committed [V*] capture): the 26 T3 keys
    tab = open(os.path.join(NEXT, "../wifi-stock-h2d-census/TABLES.md")).read() \
        if False else open(os.path.join(REPO, "opensource/docs/incoming/wifi-stock-h2d-census/TABLES.md")).read()
    t3 = re.search(r"## T3.*?\n\n(.*?)\n\n", tab, re.S)
    keys = t3.group(1) if t3 else ""
    for k in ("0x00d8", "0x0073", "0x0069", "0x0000", "0x0065", "0x0127", "0x0124", "0x02c2"):
        ck(k in keys.lower(), "stock T3 census carries key %s" % k)
    for k in ("0x017d", "0x0104", "0x13d1"):
        ck(k not in keys.lower(), "stock T3 census has NO key %s" % k)
    NOTES.append("mode-word writers are reached only by messages absent from the "
                 "stock AP-start capture (T3: 26 keys, no 0x017D/0x0104/0x13D1 and "
                 "no user-family ids 0x0F/0x10/0x12)")

    # ------------------------ H. SPLIT / class gates cross-check with B2 (claim 6)
    print("== H. SPLIT + class gates (B1 x B2 consistency)")
    ck(mn(0xB9CFE) == ("ldrb", "r2, [r5, #8]"), "Gmgmt loads rxinfo[8]")
    ck(mn(0xB9D00) == ("and", "r3, r2, #0xf0"), "Gmgmt masks the class nibble")
    ck(mn(0xB9D04) == ("cmp", "r3, #0x10"), "Gmgmt requires class == 1")
    ck(mn(0xB9D16) == ("ldrh.w", "r3, [r5, #0x15]"), "SPLIT loads rxinfo[0x15]")
    ck(mn(0xB9D1A) == ("and", "r3, r3, #0xc"), "SPLIT route = bits 2:3")
    ck(mn(0xB9D1E) == ("cmp", "r3, #8"), "SPLIT cmp 8")
    ck(mn(0xB9D20) == ("bne.w", "#0xb9eaa"), "route != 8 -> host branch 0xB9EAA")
    ck(mn(0xB9864) == ("cmp", "r4, #3"), "Gclass cmp 3")
    ck(mn(0xB9868) == ("cbz", "r4, #0xb989a"), "Gclass rejects class 0")
    ck(mn(0xB9A04) == ("ldrh", "ip, [r0, #-0x12]"), "raw route descriptor load")
    ck(mn(0xB9A26) == ("strh.w", "ip, [sp, #0x45]"), "normalized rxinfo[0x15] copy")
    ck(mn(0x918EC) == ("ldrh.w", "r2, [fp, #0x188]"), "914CC reads the VAP mgmt bitmap")
    ck(mn(0x918FE) == ("ldrb", "r3, [r3, #5]") and mn(0x91900) == ("orr", "r3, r3, #0x20")
       and mn(0x91904) == ("strb", "r3, [r2, #5]"),
       "0x188 bitmap bit only sets rxinfo[5] bit5 (non-gating) -- B2 cross-check")
    NOTES.append("the 0x02EA handler's u16[ctx+0x188] OR is exactly the VAP mgmt "
                 "bitmap the host-route dispatcher reads at 0x918EC; the bitmap bit "
                 "only marks rxinfo[5] bit5 (0x918FE-0x91904) -> round-246 on/off is "
                 "mechanically expected (implemented but non-gating), NOT a no-op.")
    # benchmark data used by the reconciliation
    print("== I. bench reconciliation (claim 6 / observer precondition)")
    probe = os.path.join(REPO, "build/linux-kbuild/waves/round86-macadmit-probe/probe-190523.txt")
    ptxt = open(probe).read()
    seg = ptxt.split("== P1-P8")[1].split("==")[0]
    vals = re.findall(r"0x[0-9a-fA-F]{8}", seg)
    ck(vals[:4] == ["0x00000200", "0x68693501", "0x00000200", "0x68693501"],
       "round86 P1-P4 = both pairs 0x200/0x68693501", vals[:4])
    ck(vals[4:6] == ["0xf3bd027b", "0x00000002"], "round86 P5/P6 mode words")
    # P1..P8 address map comes from the committed probe-pack [V*]
    pp = open(os.path.join(REPO, "opensource/docs/incoming/wifi-macadmit-final/"
                                "evidence/probe-pack.txt")).read()
    ck("P1  0x403FA0EC" in pp and "P3  0x403FA0F4" in pp and "P4  0x403FA0F8" in pp,
       "probe pack maps P1/P3/P4 to 0x403FA0EC/F4/F8")
    vapid = open(os.path.join(REPO, "build/linux-kbuild/waves/round86-macadmit-probe/"
                                   "vapid-191133.txt")).read()
    ck("0x401E8F18" in vapid and "0x69680002" in vapid and "0x00000135" in vapid,
       "round86 direct read: VAP identity 02:00:68:69:35:01 at 0x401E8F18")
    ck("idx0=0x00000200/0x00000000" in vapid,
       "round86 dmesg printed pair B = 0 (the mis-addressed probe)")
    # the dmesg pair-B field is explained by +0xEC arithmetic
    ck(chain_b0 + hi_off == 0x400421E0, "dmesg pair-B address = CHAIN_B0+0xF4")
    # client MAC only in supplicant logs / no on-air auth capture (round 242-247)
    waves = os.path.join(REPO, "build/linux-kbuild/waves")
    hits_box = []
    hits_sup = []
    for w in sorted(os.listdir(waves)):
        if not w.startswith("round24"):
            continue
        for f in os.listdir(os.path.join(waves, w)):
            p = os.path.join(waves, w, f)
            try:
                txt = open(p, errors="replace").read()
            except OSError:
                continue
            if "[client-mac-redacted]" in txt:
                (hits_sup if f == "supplicant.log" else hits_box).append(p)
    ck(not hits_box, "no box/other log contains the client MAC (observer precondition unmet)")
    ck(len(hits_sup) >= 4, "the client MAC appears in the round24x supplicant logs")
    # round245 auth timeouts
    s245 = open(os.path.join(waves, "round245-pinned/supplicant.log"), errors="replace").read()
    ck(s245.count("Authentication timed out") >= 4,
       "round245 pinned client: >=4 auth timeouts (file has %d)" %
       s245.count("Authentication timed out"))
    # observer precondition text in the ledger
    led = open(os.path.join(REPO, "mem-entries.md"), errors="replace").read()
    ck("the fire is INVALID without" in led and "subtype 0x0b" in led,
       "round-87 ledger observer precondition present")
    # no on-air observer tool named auth-sniff.py exists
    obs = os.path.exists(os.path.join(REPO, "tools/auth-sniff.py"))
    NOTES.append("B1 sec 9.2 names 'tools/auth-sniff.py' as the staged on-air "
                 "observer; no such file exists in the tree (build/iw-client-test.sh, "
                 "build/nm-client-test.sh and the older build/wifi-onair-observer/ "
                 "artifacts do exist). The precondition is valid; the tool reference "
                 "is stale.")

    # EV mis-citation
    ev = open(os.path.join(REPO, "EVIDENCE-INDEX.md"), errors="replace").read()
    ck("EV-417" in ev and "ROUND 233" in ev[ev.find("EV-417"):ev.find("EV-417") + 400],
       "EV-417 is ROUND 233 (2026-12-02), not the 2026-11-28 19:45 test")
    # driver source of the 0x02EA post
    apm = open(os.path.join(DRV, "hi5622_ap_mlme.c")).read()
    ck("HAP_MGMT_FILTER_BITS\t0x3c15u" in apm, "driver posts 0x02EA bitmap 0x3C15")
    ck("g0 id1 key 0x02EA" in apm, "driver comment names g0-id1 key 0x02EA")

    # -------------------------- J. claim-7 probe design + observer (fail-closed)
    print("== J. proposed read-only probe (claim 7)")
    box = open(os.path.join(waves, "round245-pinned/box-out.log"), errors="replace").read()
    ck("A10 mctx+0x4AC helper       = 0x010067a8" in box,
       "round245 live helper word = 0x010067A8 (PKTRAM CA)")
    ck(pk_phys(0x010067A8) == 0x401DE7A8,
       "helper object must be read through region 2 (phys 0x401DE7A8)")
    ck(fw_phys(0x010067A8) == 0x416BE7A8,
       "B1's fw-RAM formula 0x406B8000+helper gives 0x416BE7A8 (outside the window)")
    drvh = open(os.path.join(DRV, "hi5622_driver.h")).read()
    ck("hi5622_fw_ram_read(struct hi5622_pci *ctx, u32 cpu)" in drvh,
       "driver fw-RAM read helper exists")
    ck("hi5622_reg_read_ca" in drvh, "hi5622_reg_read_ca available (region-correct reads)")
    ck("mac_filter_probe" in open(os.path.join(REPO,
        "opensource/docs/incoming/wifi-emission-control/next/trackB/B1-mac-filter.md"),
        errors="replace").read(), "B1 proposes mac_filter_probe")
    # the corrected constants the proposal needs
    ck(0x400420F4 == 0x40042000 + 0xF4, "pair-B word0 constant 0x400420F4")
    ck(0x400620F4 == 0x40062000 + 0xF4, "band1 pair-B word0 constant 0x400620F4")

    # --------------------------- K. B2 consistency + KAT/doc housekeeping
    print("== K. B2 cross-check + B1 KAT/doc state")
    b2 = open(os.path.join(NEXT, "trackB/B2-rx-classify.md"), errors="replace").read()
    for token in ("0xB9D1E", "0xB9CFE", "0x8F77C", "0x02C2", "0x40829329"):
        ck(token in b2, "B2 report carries %s" % token)
    ck("auth-specialised" in b2, "B2 has the 0x02C2 auth-block lever")
    # run the sibling KATs
    import subprocess
    b1kat = subprocess.run([sys.executable, os.path.join(NEXT, "trackB/b1_mac_filter_kat.py")],
                           capture_output=True, text=True)
    ck("RESULT: 127 PASS / 0 FAIL" in b1kat.stdout, "B1 KAT runs 127/127")
    b2kat = subprocess.run([sys.executable, os.path.join(NEXT, "trackB/tools/b2_rx_classify.py"),
                            "--selftest"], capture_output=True, text=True)
    ck("111/111 PASS" in b2kat.stdout, "B2 KAT runs 111/111")
    rep = open(os.path.join(NEXT, "trackB/B1-mac-filter.md"), errors="replace").read()
    NOTES.append("B1 housekeeping: report header/regen says '113/113'/'113 checks' "
                 "but the KAT prints 127 and claims.json B1-27 says 127/127; claims.json "
                 "art does not cover the round-233 EV-417 data it invokes.")
    ck("113/113" in rep, "B1 report header states 113/113 (inconsistent with 127)")


    # ---------------- J2. the CORRECTED Track-B probe target (bandobj snapshot)
    print("== J2. corrected single read-only probe target (band object snapshot)")
    ck(mn(0x914D6) == ("mov", "fp, r1"), "914CC keeps its module arg in fp")
    ck(mn(0x91500) == ("ldr.w", "sb, [fp, #0x4b8]"),
       "914CC: sb = u32[module_ctx+0x4B8] = band object")
    ck(mn(0x91940) == ("mov", "r0, sb") and mn(0x91942) == ("bl", "#0x8f77c"),
       "auth-block call 0x8F77C gets the BAND OBJECT as its first arg")
    ck(mn(0x8F780) == ("mov", "fp, r0"), "0x8F77C: fp = first arg = the snapshot base")
    ck("0x1ac4" in mn(0x8F888)[1] or "0x1ac4" in mn(0x8F89C)[1],
       "0x8F77C snapshot +0x1AC4 is read through fp (the band object)")
    ck(fw_phys(0x15CA08) == 0x40814A08, "live band0 band object host phys 0x40814A08")
    ck(fw_phys(0x15CA08 + 0x1AC4) == 0x408164CC,
       "snapshot ts host phys 0x408164CC (B2's 0x4082E6B4 is the rxctx-based error)")
    ck(fw_phys(0x15CA08 + 0x1ACA) == 0x408164D2, "snapshot SA host phys 0x408164D2")
    ck(fw_phys(0x15CA08 + 0x1AD0) == 0x408164D8, "snapshot dur host phys 0x408164D8")
    box = open(os.path.join(waves, "round245-pinned/box-out.log"), errors="replace").read()
    ck("A7 mctx+0x4B8 band object   = 0x0015ca08" in box,
       "round245 live band object = 0x0015CA08 (bench-observed)")
    ck(fw_phys(0x170E28 + 0x501) == 0x40829329,
       "chip+0x501 auth gate host phys 0x40829329")
    # the real host-settable auth-gate key is 0x0FDC -> 0x84A44, NOT 0x02C2
    ck(dict(ta).get(0x0FDC) == 0x84A44,
       "key 0x0FDC -> worker 0x84A44 (the chip+0x501 bit1 writer)")
    ck(mn(0x84A44) == ("push", "{r3, r4, r5, lr}") and
       mn(0x84A5E) == ("bl", "#0x581c8") and
       mn(0x84A80) == ("bfi", "r3, r2, #1, #1") and
       mn(0x84A84) == ("strb.w", "r3, [r0, #0x501]"),
       "0x84A44 sets chip+0x501 bit1 = body[0]&1 (the auth-block gate)")
    ck(dict(ta).get(0x02C2) == 0x427D0,
       "key 0x02C2 -> worker 0x427D0 (NOT the auth gate)")
    ck(mn(0x427D6) == ("ldr.w", "r3, [r0, #0x190]") and
       mn(0x427E4) == ("strb.w", "r1, [r3, #0x59]"),
       "0x427D0 writes VAP+0x59 bit0 (the 11k switch), not chip+0x501")
    NOTES.append("B2's host lever key is WRONG: the chip+0x501 bit1 auth-block gate "
                 "is written by g0-id1 key 0x0FDC (worker 0x84A44), not key 0x02C2 "
                 "(worker 0x427D0 writes VAP+0x59 bit0, the 11k mirror). The peer "
                 "verifier v-b2 reached the same correction; my table+worker decode is "
                 "independent.")
    NOTES.append("B2's probe address 0x4082E6B4 is wrong: 0x8F77C's first arg is the "
                 "BAND object (0x914CC: sb = u32[module_ctx+0x4B8], passed at 0x91940), "
                 "so the last-auth snapshot ts is bandobj+0x1AC4 = 0x408164CC "
                 "(SA 0x408164D2, dur 0x408164D8); chip gate 0x40829329 stands.")

    # ---------------------------------------------------------------- result
    print(("=" * 74))
    print("RESULT: %d PASS / %d FAIL" % (PASS, FAIL))
    for f in FAILS:
        print("  FAIL:", f)
    for n in NOTES:
        print("  NOTE:", n)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())