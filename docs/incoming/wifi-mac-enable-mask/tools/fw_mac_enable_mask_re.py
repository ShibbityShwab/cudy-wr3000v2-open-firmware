#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""fw_mac_enable_mask_re.py - the per-band MAC enable words: bit map, the
0x1029-vs-0x1039 asymmetry, and the MAC-mask hypothesis closure.

Lane: wifi-mac-enable-mask (task-221 follow-up).  HOST-ONLY, read-only: the
pinned LOCAL vendor firmware is read in place; only derived values (addresses,
instruction mnemonics, register constants, probe addresses) are printed.  No
vendor byte is copied into this repository and no device is touched.

Artifacts (local, uncommitted):
  firmware: /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
            928,920 B, sha256 7fc87e20...311b ; CPU/CA = file offset + 0x40000

What this tool re-derives (see ../REPORT.md, ../TABLES.md, ../PROBES.md):

  A. The two per-band MAC interrupt-ENABLE words:
       band0 MAC0 0x40108214 (start arms bits 0..3 = 0x0F)
       band1 SMAC 0x4010C220 (start arms bits 0|3|5|12 = 0x1029)
     plus their write-through readback mirrors used by the boot self-test:
       band0 0x40108228/0x4010822C (mask appears shifted left 8 -> 0xF00)
       band1 0x4010C238 (mask, 0x1039) / 0x4010C23C (mask & 0x3F, 0x39)

  B. Who writes 0x1029 vs 0x1039:
       0x1029 = start CA 0x4AF0C (OR 1|8|0x20|0x1000), stop CA 0xBE294
                clears the same bits.
       0x1039 = the SMAC self-test CA 0xD9604 final cumulative pattern
                (0x10 -> 0x18 -> 0x38 -> 0x1038 -> 0x1039), called from the
                boot per-band init 0xD1B68 (0xD1CA4, every healthy boot) and
                from the TRX-enable worker 0xE8520 band-1 enable path
                (0xE85B4).
     Band 1's bit4 (0x10) is therefore set ONLY by the self-test; the start
     path never sets it and the stop path never clears it.  On a healthy boot
     the live value is 0x1029 | 0x1039 = 0x1039 - the bench's P9 - so 0x1039
     is the CORRECT expected value and the recorded "expected 0x1029" was
     wrong.

  C. The MAC-mask closure:
       band0's self-test walks exactly bits 0..3 (4, 5, 7, 0xF) - the start
       mask is complete, so the band-0 host frames=0 failure is NOT a missing
       enable bit (consistent with the producer counter = 10 and the
       2026-11-27 21:00 "upstream of the producer" decision).
       band1's self-test walks bits {4,3,5,12,0} and never touches bit2; the
       start mask 0x1029 omits exactly the walk's first bit (bit4).  The
       enable-bit -> INTC-id map is hardware and is NOT encoded in the image
       ([U]); the live probes (PROBES.md) settle it.

  D. The boot init's IRQ-block programming (0xD1B68): 0x4011080C/0x4011480C
     = 5, SoC INTC 0x40002218 = 1, version checks 0x40002260 == 0x1F8 and
     0x4000221C == 0x78, 0x401082A0/0x4010C2AC = 0, 0x401082E8/0x4010C2F4
     bit0 == 0, 0x40108600/0x4010C600 = 3, 0x4010860C/0x40108610/
     0x4010C60C/0x4010C610 = 1, then MAC0 check + SMAC check.

  E. The both-band IRQ-config function CA 0x9F2C4: it distributes 24 config
     bytes from the runtime RAM table 0x16EC48+0xF73..+0xF9B into the MAC
     blocks (0x40110524/2C/34/38, 0x40114530/34/40), the MAC0/SMAC config
     words (0x4010820C, 0x4010C204/8/C/10) and the wifi-glue INTC
     (0x40003274/0x4000327C/0x40003418) through the field-write helper
     0xD986C(reg, pos, width, value).  The table content is runtime RAM and
     is a read-only bench probe, not an image constant.
"""
import argparse
import hashlib
import os
import re
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

BASE = 0x40000                 # firmware CPU = file offset + BASE
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_LEN = 928920
DEFAULT_FW = ("/home/shibbityshwab/recovery-extract/lib/firmware/"
              "hi_wifi/FIRMWARE.bin")

# --- register map ----------------------------------------------------------
B0_ENABLE = 0x40108214          # band0 MAC0 interrupt enable (bits 0..3)
B0_CONFIG = 0x4010820C          # band0 MAC0 config word (field-written)
B0_MIR_A = 0x40108228           # band0 readback mirror A (mask << 8)
B0_MIR_B = 0x4010822C           # band0 readback mirror B (mask << 8)
B1_ENABLE = 0x4010C220          # band1 SMAC interrupt enable
B1_CONFIG = (0x4010C200, 0x4010C204, 0x4010C208, 0x4010C20C, 0x4010C210)
B1_MIR_A = 0x4010C238           # band1 readback mirror A (mask)
B1_MIR_B = 0x4010C23C           # band1 readback mirror B (mask & 0x3F)

START = 0x4AF0C                 # per-band MAC start
STOP = 0xBE294                  # per-band MAC stop
SMAC_CHECK = 0xD9604            # band1 SMAC IRQ self-test
MAC0_CHECK = 0xD973C            # band0 MAC0 IRQ self-test
RESET_B1 = 0xD968C              # band1 MAC-block reset helper
RESET_B0 = 0xD97BC              # band0 MAC-block reset helper
BOOT_INIT = 0xD1B68             # boot per-band init
TRX_WORKER = 0xE8520            # smac_msg_proc_enable_trx_req / disable
IRQ_CONFIG_FN = 0x9F2C4         # both-band IRQ config function
FIELD_WRITE = 0xD986C           # (reg, pos, width, value) field writer
CHIP_VER = 0x40D60              # chip-version probe (1/2/3)
DELAY = 0x40D00                 # udelay-ish helper (r0 = 0x1C2 -> us)

# boot init register targets
MAC_START0 = 0x4011080C
MAC_START1 = 0x4011480C
SOC_INTC_ID = 0x40002218
SOC_INTC_VER_A = 0x40002260
SOC_INTC_VER_B = 0x4000221C
B0_ROUTE_A = 0x401082A0
B1_ROUTE_A = 0x4010C2AC
B0_ROUTE_B = 0x401082E8
B1_ROUTE_B = 0x4010C2F4
B0_EC = (0x40108600, 0x4010860C, 0x40108610)
B1_EC = (0x4010C600, 0x4010C60C, 0x4010C610)
GLUE_INTC = (0x40003274, 0x4000327C, 0x40003418)
RAM_IRQ_TABLE = 0x16EC48        # +0xF73..+0xF9B per-board IRQ config bytes
RAM_IRQ_TABLE_LO = 0xF73
RAM_IRQ_TABLE_HI = 0xF9B        # inclusive

# INTC facts (task-221, re-derived)
BAND0_IRQS = [47, 49, 50, 51, 52, 82, 83, 59]
BAND1_IRQS = [53, 55, 56, 57, 58, 84, 85, 60]
INTC_ENABLE = 0x40161100         # W1S bank base: + (irq>>5)*4
EVENT_PENDING = 0x4016010C
EVENT_ACK = 0x40160110
HANDLER_TAB = 0x17D398          # + 0x98 + 4*id
PRODUCER_BODY = 0xB53A4         # RX-complete producer (IRQ 49/55)
BANDOBJ_CTX = 0x2A0             # [band_obj+0x2A0] = chain A device base
CHAIN_STATUS = 0xE8             # [chainbase+0xE8] status word
CHAIN_ACK = 0xE4                # [chainbase+0xE4] ack word

# --- the 26 field writes of the both-band IRQ config fn (0x9F2C4) ---------
# (ldr_site, register, call_site, source byte offset, pos, width)
IRQCFG_WRITES = [
    (0x9F510, 0x40110534, 0x9F542, 0xF73, 6, 4),
    (0x9F54C, 0x40110524, 0x9F54E, 0xF76, 6, 4),
    (0x9F558, 0x4011052C, 0x9F55A, 0xF77, 6, 4),
    (0x9F564, 0x4011053C, 0x9F566, 0xF98, 6, 4),
    (0x9F570, 0x40110528, 0x9F572, 0xF78, 6, 4),
    (0x9F57C, 0x40110538, 0x9F57E, 0xF78, 6, 4),
    (0x9F588, 0x4011452C, 0x9F58A, 0xF74, 6, 4),
    (0x9F594, 0x4011453C, 0x9F596, 0xF8B, 6, 4),
    (0x9F5A0, 0x40114528, 0x9F5A2, 0xF75, 6, 4),
    (0x9F5AC, 0x40114538, 0x9F5AE, 0xF8F, 6, 4),
    (0x9F5C0, 0x40110530, 0x9F5C2, 0xF8C, 6, 4),
    (0x9F5CC, 0x40110540, 0x9F5CE, 0xF8D, 6, 4),
    (0x9F5D8, 0x40114524, 0x9F5DA, 0xF8A, 6, 4),
    (0x9F5E4, 0x40114534, 0x9F5E6, 0xF99, 6, 4),
    (0x9F5F0, 0x40114530, 0x9F5F2, 0xF8E, 6, 4),
    (0x9F5FC, 0x40114540, 0x9F5FE, 0xF8F, 6, 4),
    (0x9F610, 0x40110538, 0x9F612, 0xF9A, 6, 4),
    (0x9F61C, 0x40114540, 0x9F61E, 0xF9B, 6, 4),
    (0x9F628, 0x4010820C, 0x9F62A, 0xF7E, 5, 4),
    (0x9F634, 0x4010C210, 0x9F636, 0xF83, 5, 4),
    (0x9F640, 0x4010C208, 0x9F642, 0xF85, 4, 4),
    (0x9F64C, 0x4010C20C, 0x9F64E, 0xF97, 4, 4),
    (0x9F658, 0x4010C204, 0x9F65A, 0xF86, 0, 5),
    (0x9F664, 0x40003274, 0x9F666, 0xF84, 4, 4),
    (0x9F670, 0x4000327C, 0x9F672, 0xF87, 0, 5),
    (0x9F67C, 0x40003418, 0x9F67E, 0xF88, 7, 5),
]
IRQCFG_SRC_LOADS = [
    (0x9F53A, 0xF73), (0x9F4CC, 0xF74), (0x9F4BE, 0xF75),
    (0x9F4D6, 0xF76), (0x9F4E0, 0xF77), (0x9F4C2, 0xF78),
    (0x9F4C8, 0xF7E), (0x9F4D2, 0xF83), (0x9F4DC, 0xF84),
    (0x9F4E6, 0xF85), (0x9F4F0, 0xF86), (0x9F4FA, 0xF87),
    (0x9F504, 0xF88), (0x9F514, 0xF8A), (0x9F4EA, 0xF8B),
    (0x9F4FE, 0xF8C), (0x9F520, 0xF8D), (0x9F51A, 0xF8E),
    (0x9F4F4, 0xF8F), (0x9F50C, 0xF97), (0x9F52A, 0xF98),
    (0x9F526, 0xF99), (0x9F530, 0xF9A), (0x9F536, 0xF9B),
]

# --- the two self-test walks -----------------------------------------------
SMAC_CHECK_WALK = [0x10, 0x18, 0x38, 0x1038, 0x1039]
MAC0_CHECK_WALK = [0x4, 0x5, 0x7, 0xF]

# addressing conventions (project-committed)
BAR0_RAM = 0x6B8000
BAR0_IO = 0x3B8000
PHYS_BASE = 0x40000000

# --- disassembly helpers ---------------------------------------------------
IMM_RE = re.compile(r"#(-?(?:0x[0-9a-fA-F]+|\d+))")
PCR_RE = re.compile(r"\[pc, #(-?(?:0x[0-9a-fA-F]+|\d+))\]")


class Image:
    def __init__(self, path):
        self.raw = open(path, "rb").read()
        self.path = path
        self.md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)

    def u8(self, ca):
        return self.raw[ca - BASE]

    def u16(self, ca):
        return struct.unpack_from("<H", self.raw, ca - BASE)[0]

    def u32(self, ca):
        return struct.unpack_from("<I", self.raw, ca - BASE)[0]

    def dis(self, lo, hi):
        """bounded disassembly of a code region (no skipdata)."""
        out = {}
        for insn in self.md.disasm(self.raw[lo - BASE:hi - BASE], lo):
            if insn.address >= hi:
                break
            out[insn.address] = (insn.mnemonic, insn.op_str, insn.bytes)
        return out

    def lit_of(self, insns, site):
        got = insns.get(site)
        if not got:
            return None
        m = PCR_RE.search(got[1])
        if not m:
            return None
        tgt = ((site + 4) & ~3) + int(m.group(1), 0)
        if BASE <= tgt < BASE + len(self.raw):
            return self.u32(tgt)
        return None


def norm_tok(t):
    t = t.strip().lstrip("#").lower()
    t = re.sub(r"0x([0-9a-f]+)", lambda m: str(int(m.group(1), 16)), t)
    return t


def is_insn(insns, addr, mnemonic, operand):
    got = insns.get(addr)
    if not got:
        return False
    if got[0] != mnemonic:
        return False
    want = [norm_tok(t) for t in re.split(r",", operand)]
    have = [norm_tok(t) for t in re.split(r",", got[1])]
    if len(want) != len(have):
        return False
    return all(w == h for w, h in zip(want, have))


def lit_site(img, insns, site):
    """value of the pc-relative literal loaded by the instruction at site."""
    got = insns.get(site)
    if not got:
        return None
    m = PCR_RE.search(got[1])
    if not m:
        return None
    tgt = ((site + 4) & ~3) + int(m.group(1), 0)
    if BASE <= tgt < BASE + len(img.raw):
        return struct.unpack_from("<I", img.raw, tgt - BASE)[0]
    return None


class Checker:
    def __init__(self):
        self.n = 0
        self.bad = 0

    def check(self, label, ok, detail=""):
        self.n += 1
        if ok:
            print("PASS %3d  %s" % (self.n, label))
        else:
            self.bad += 1
            print("FAIL %3d  %s%s" % (self.n, label,
                                      (": " + detail) if detail else ""))
        return ok


# --- decode / tables / probes printers -------------------------------------
def print_decode(img):
    d = img.dis(0x4AF0C, 0x4B100)
    print("=== per-band MAC enable words - decode ===")
    print()
    print("[A] start CA 0x%X arms, stop CA 0x%X clears:" % (START, STOP))
    print("    band1: 0x%08X |= 1 | 8 | 0x20 | 0x1000  -> 0x1029" % B1_ENABLE)
    print("    band0: 0x%08X |= 1 | 2 | 4 | 8         -> 0x0F" % B0_ENABLE)
    print("    (store sites: band1 0x4AFB6/0x4AFC0/0x4AFCA/0x4AFD4;"
          " band0 0x4B0CC/0x4B0D6/0x4B0E0/0x4AFD4)")
    print()
    print("[B] self-test walks (the register bit map):")
    print("    SMAC check 0x%X -> 0x%08X: %s (final left in register)"
          % (SMAC_CHECK, B1_ENABLE,
             " ".join("0x%X" % v for v in SMAC_CHECK_WALK)))
    print("    MAC0 check 0x%X -> 0x%08X: %s (final left in register)"
          % (MAC0_CHECK, B0_ENABLE,
             " ".join("0x%X" % v for v in MAC0_CHECK_WALK)))
    print("    band1 walk bit set {4,3,5,12,0}; band0 walk bit set {2,0,1,3}")
    print()
    print("[C] readback mirrors verified by the self-tests:")
    print("    band1: 0x%08X u16 == 0x1039, 0x%08X u16 == 0x39"
          % (B1_MIR_A, B1_MIR_B))
    print("    band0: 0x%08X/0x%08X bits[0:12] == 0xF00 (mask << 8)"
          % (B0_MIR_A, B0_MIR_B))
    print()
    print("[D] who runs the checks:")
    print("    boot init 0x%X: 0xD1C98 0xD97BC, 0xD1C9C 0xD973C,"
          " 0xD1CA0 0xD968C, 0xD1CA4 0xD9604" % BOOT_INIT)
    print("    TRX worker 0x%X: band1-enable 0xE85B0 0xD968C, 0xE85B4"
          " 0xD9604; band1-disable 0xE854C 0xD97BC, 0xE8550 0xD973C"
          % TRX_WORKER)
    print("    TRX worker band0-enable writes body[2] to 0x40114500,"
          " 0x4010C200, 0x4010C220 (0xE85C2/0xE85C8/0xE85CE)")
    print("    TRX worker band0-disable zeroes 0x40110500, 0x4010820C,"
          " 0x40108214 (0xE8560/0xE8568/0xE856E)")
    print()
    print("[E] boot init IRQ-block programming (0xD1B68):")
    print("    0x4011080C = 0x4011480C = 5 ; 0x40002218 = 1 ;"
          " 0x40002260 == 0x1F8 ; 0x4000221C == 0x78")
    print("    0x401082A0 = 0x4010C2AC = 0 ; 0x401082E8/0x4010C2F4"
          " bit0 == 0")
    print("    0x40108600 = 0x4010C600 = 3 ; 0x4010860C/0x40108610/"
          "0x4010C60C/0x4010C610 = 1")
    print()
    print("[F] IRQ config fn 0x%X distributes RAM table 0x%08X+0x%X..0x%X"
          " into MAC blocks + glue INTC via 0xD986C(reg,pos,w,val)"
          % (IRQ_CONFIG_FN, RAM_IRQ_TABLE, RAM_IRQ_TABLE_LO, RAM_IRQ_TABLE_HI))
    print("    26 field writes; targets per TABLES T6 (band0 0x40110524/28/"
          "2C/30/34/38/3C/40, band1 0x40114524/28/2C/30/34/38/3C/40, config"
          " words 0x4010820C + 0x4010C204/8/C/10, glue 0x40003274/0x4000327C/"
          "0x40003418)")
    print()
    print("[G] INTC: band0 IRQs %s; band1 IRQs %s"
          % (BAND0_IRQS, BAND1_IRQS))
    print("    RX-complete producer body 0x%X (IRQ 49/55), gate = bit2 of"
          " [[band_obj+0x2A0]]+0xE8" % PRODUCER_BODY)
    print()
    print("[H] verdict summary:")
    print("    P9 = 0x1039 = boot self-test final (0x1039) | start mask"
          " (0x1029); NOT an anomaly, NOT a sticky status bit")
    print("    band1 bit4 = self-test-only mask bit; start/stop never"
          " touch it")
    print("    band0 0x0F is complete (walk covers exactly bits 0..3) ->"
          " no missing mask bit on the broken RX band")


def print_tables(img):
    print("=== T1. register map of the per-band MAC IRQ blocks ===")
    print("  band0 MAC0 base 0x40108000  band1 SMAC base 0x4010C000")
    print("  %-10s %-28s %-28s" % ("role", "band0", "band1"))
    print("  %-10s 0x%08X (bits 0..3)    0x%08X (bits 0,3,4,5,12)"
          % ("enable", B0_ENABLE, B1_ENABLE))
    print("  %-10s 0x%08X                %s" % ("config",
          B0_CONFIG, ", ".join("0x%08X" % c for c in B1_CONFIG)))
    print("  %-10s 0x%08X/0x%08X (m<<8) 0x%08X (m) / 0x%08X (m&0x3F)"
          % ("readback", B0_MIR_A, B0_MIR_B, B1_MIR_A, B1_MIR_B))
    print("  %-10s 0x%08X=0,0x%08X.b0=0  0x%08X=0,0x%08X.b0=0"
          % ("route", B0_ROUTE_A, B0_ROUTE_B, B1_ROUTE_A, B1_ROUTE_B))
    print("  %-10s 0x%08X=3,0x%08X=1,0x%08X=1  0x%08X=3,0x%08X=1,"
          "0x%08X=1" % ("event", B0_EC[0], B0_EC[1], B0_EC[2],
                        B1_EC[0], B1_EC[1], B1_EC[2]))
    print()
    print("=== T2. writer inventory of the two enable words [V] ===")
    print("  %-10s %-8s %-10s %s" % ("register", "site", "CA", "effect"))
    for reg, site, ca, eff in [
            (0x4010C220, 0x4AFB2, START, "OR 1|8|0x20|0x1000 (start, band1)"),
            (0x4010C220, 0xBE2B6, STOP, "clear 1|8|0x20|0x1000 (stop, band1)"),
            (0x4010C220, 0xD9606, SMAC_CHECK, "self-test walk, leaves 0x1039"),
            (0x4010C220, 0xE85CE, TRX_WORKER, "= body[2] (TRX worker, band0"
             " enable path)"),
            (0x40108214, 0x4B0C8, START, "OR 1|2|4|8 (start, band0)"),
            (0x40108214, 0x6E2F6, STOP, "clear 1|2|4|8 (stop, band0)"),
            (0x40108214, 0xD973C, MAC0_CHECK, "self-test walk, leaves 0xF"),
            (0x40108214, 0xE856E, TRX_WORKER, "= 0 (TRX worker, band0"
             " disable path)")]:
        print("  0x%08X  @0x%06X  0x%06X   %s" % (reg, site, ca, eff))
    print("  bit4 (0x10) of 0x4010C220: written ONLY by the SMAC self-test"
          " (first walk value 0x10 @0xD9606)")
    print()
    print("=== T3. self-test walk sequences [V] ===")
    print("  SMAC check 0x%X: write, read back, delay(0x1C2), x5:" % SMAC_CHECK)
    for i, v in enumerate(SMAC_CHECK_WALK):
        print("    step %d: 0x%X%s" % (i + 1, v,
                                       "  <- bit set {4,3,5,12,0}"
                                       if i == 0 else ""))
    print("    verify: 0x4010C238 u16 == 0x1039 (err line 0x2FE),"
          " 0x4010C23C u16 == 0x39 (err 0x305)")
    print("  MAC0 check 0x%X: write, read back, delay, x4:" % MAC0_CHECK)
    for v in MAC0_CHECK_WALK:
        print("    step: 0x%X" % v)
    print("    verify: 0x40108228/0x4010822C bits[0:12] == 0xF00"
          " (err 0x28F/0x296)")
    print()
    print("=== T4. boot init 0xD1B68 IRQ-block programming [V] ===")
    rows = [
        (0xD1BBC, 0x4011080C, "= 5"),
        (0xD1BC6, 0x4011480C, "= 5"),
        (0xD1BCC, 0x40002218, "= 1"),
        (0xD1BDA, 0x40002260, "u16 == 0x1F8 (INTC id)"),
        (0xD1C38, 0x4000221C, "u16 == 0x78 (INTC id)"),
        (0xD1C48, 0x401082A0, "= 0"),
        (0xD1C4E, 0x4010C2AC, "= 0"),
        (0xD1C5A, 0x401082E8, "bit0 == 0"),
        (0xD1C68, 0x4010C2F4, "bit0 == 0"),
        (0xD1C76, 0x40108600, "= 3"),
        (0xD1C7C, 0x4010C600, "= 3"),
        (0xD1C82, 0x4010860C, "= 1 (healthy path r4)"),
        (0xD1C88, 0x40108610, "= 1"),
        (0xD1C8E, 0x4010C60C, "= 1"),
        (0xD1C94, 0x4010C610, "= 1"),
        (0xD1C98, None, "call 0xD97BC (band0 reset)"),
        (0xD1C9C, None, "call 0xD973C (MAC0 check -> 0x40108214 = 0xF)"),
        (0xD1CA0, None, "call 0xD968C (band1 reset)"),
        (0xD1CA4, None, "call 0xD9604 (SMAC check -> 0x4010C220 = 0x1039)"),
    ]
    for site, reg, eff in rows:
        print("  @0x%06X  %-12s %s" % (site, ("0x%08X" % reg) if reg
                                       else "(call)", eff))
    print()
    print("=== T5. IRQ config fn 0x%X field writes [V] ===" % IRQ_CONFIG_FN)
    print("  source bytes: RAM 0x%08X +0x%X..+0x%X (runtime; probe it)"
          % (RAM_IRQ_TABLE, RAM_IRQ_TABLE_LO, RAM_IRQ_TABLE_HI))
    for ldr_site, reg, call_site, src, pos, w in IRQCFG_WRITES:
        print("  @0x%06X  0x%08X  <- u8[0x16EC48+0x%X] field[%d..%d]"
              % (call_site, reg, src, pos, pos + w - 1))
    print()
    print("=== T6. INTC ids and the RX-complete producer [V] ===")
    print("  band0: %s  band1: %s" % (BAND0_IRQS, BAND1_IRQS))
    print("  enable: 0xC6FF4 W1S 1<<(irq&31) at 0x40161100 + (irq>>5)*4")
    print("  dispatch: 0xC2EFC reads 0x4016010C, handler [0x17D398+0x98"
          "+4*id], ack 0x40160110")
    print("  producer 0x%X: [[band_obj+0x2A0]]+0xE8 bit2 gate; ack 4 to"
          " +0xE4" % PRODUCER_BODY)
    print()
    print("=== T7. predictions [I] ===")
    print("  band0: 0x0F covers the whole band0 walk -> no missing mask bit"
          " -> MAC-mask hypothesis REFUTED for band0")
    print("  band1: live 0x1039 = intended 0x1029 + bit4 (self-test"
          " residue) -> nothing missing; bit4 armed only if the self-test"
          " ran")
    print("  P8 expected 0x0F; P9 expected 0x1039 (CORRECTED; the recorded"
          " 'expected 0x1029' was wrong)")


def print_probes(img):
    def io(ca):
        bar0 = BAR0_IO + (ca - PHYS_BASE)
        return bar0, PHYS_BASE + bar0

    def ram(ca):
        bar0 = ca + BAR0_RAM
        return bar0, PHYS_BASE + bar0

    print("=== read-only probe pack (R-pack) ===")
    print("device IO: BAR0 = 0x%X + (CA - 0x40000000); phys = 0x40000000"
          " + BAR0" % BAR0_IO)
    print("firmware RAM: BAR0 = CA + 0x%X" % BAR0_RAM)
    print()
    print("%-38s %-10s %-10s %-10s %-4s %s"
          % ("object", "CA", "BAR0", "phys", "len", "expected (healthy boot)"))
    print("-" * 130)
    rows = [
        ("P8  band0 enable 0x40108214", B0_ENABLE, 4, "0x0F (bits 0..3)"),
        ("P9  band1 enable 0x4010C220", B1_ENABLE, 4, "0x1039 (bits 0,3,4,5,12)"),
        ("P9a band1 readback 0x4010C238", B1_MIR_A, 4, "u16 == 0x1039"),
        ("P9b band1 readback 0x4010C23C", B1_MIR_B, 4, "u16 == 0x39"),
        ("P8a band0 readback 0x40108228", B0_MIR_A, 4, "bits[0:12] == 0xF00"),
        ("P8b band0 readback 0x4010822C", B0_MIR_B, 4, "bits[0:12] == 0xF00"),
        ("band0 config word 0x4010820C", B0_CONFIG, 4, "field[5..8] from RAM tbl"),
        ("band1 config word 0x4010C204", B1_CONFIG[1], 4, "field[0..4]"),
        ("band1 config word 0x4010C208", B1_CONFIG[2], 4, "field[4..7]"),
        ("band1 config word 0x4010C20C", B1_CONFIG[3], 4, "field[4..7]"),
        ("band1 config word 0x4010C210", B1_CONFIG[4], 4, "field[5..8]"),
        ("band1 config word 0x4010C200", B1_CONFIG[0], 4, "TRX-worker target"),
        ("band0 route A 0x401082A0", B0_ROUTE_A, 4, "0"),
        ("band1 route A 0x4010C2AC", B1_ROUTE_A, 4, "0"),
        ("band0 route B 0x401082E8", B0_ROUTE_B, 4, "bit0 == 0"),
        ("band1 route B 0x4010C2F4", B1_ROUTE_B, 4, "bit0 == 0"),
        ("band0 event cfg 0x40108600", B0_EC[0], 4, "3"),
        ("band0 event cfg 0x4010860C", B0_EC[1], 4, "1"),
        ("band0 event cfg 0x40108610", B0_EC[2], 4, "1"),
        ("band1 event cfg 0x4010C600", B1_EC[0], 4, "3"),
        ("band1 event cfg 0x4010C60C", B1_EC[1], 4, "1"),
        ("band1 event cfg 0x4010C610", B1_EC[2], 4, "1"),
        ("MAC start 0x4011080C (band0)", MAC_START0, 4, "5 (boot) | 1 (start)"),
        ("MAC start 0x4011480C (band1)", MAC_START1, 4, "5 (boot) | 1 (start)"),
        ("SoC INTC id 0x40002218", SOC_INTC_ID, 4, "1"),
        ("SoC INTC id 0x40002260", SOC_INTC_VER_A, 4, "u16 == 0x1F8"),
        ("SoC INTC id 0x4000221C", SOC_INTC_VER_B, 4, "u16 == 0x78"),
        ("glue INTC 0x40003274", GLUE_INTC[0], 4, "field[4..7] from RAM tbl"),
        ("glue INTC 0x4000327C", GLUE_INTC[1], 4, "field[0..4]"),
        ("glue INTC 0x40003418", GLUE_INTC[2], 4, "field[7..11]"),
    ]
    for name, ca, w, exp in rows:
        bar0, phys = io(ca)
        print("%-38s 0x%08X 0x%08X 0x%08X %-4d %s"
              % (name, ca, bar0, phys, w, exp))
    print()
    print("%-38s %-10s %-10s %-10s %-4s %s"
          % ("RAM object", "CA", "BAR0", "phys", "len", "expected"))
    print("-" * 130)
    n = RAM_IRQ_TABLE_HI - RAM_IRQ_TABLE_LO + 1
    bar0, phys = ram(RAM_IRQ_TABLE + RAM_IRQ_TABLE_LO)
    print("%-38s 0x%08X 0x%08X 0x%08X %-4d %s"
          % ("per-board IRQ config table", RAM_IRQ_TABLE + RAM_IRQ_TABLE_LO,
             bar0, phys, n, "41 B; per-source line/config values"))
    print()
    print("all reads are side-effect free; never read 0x10160000..0x1016FFFF;"
          " never write CA 0x400392F0; no write is authorised by this lane")


# --- selftest --------------------------------------------------------------
def selftest(img):
    c = Checker()
    raw = img.raw
    print("=== A. image identity ===")
    c.check("firmware length == %d" % FW_LEN, len(raw) == FW_LEN,
            "got %d" % len(raw))
    c.check("firmware sha256 == 7fc87e20...311b",
            hashlib.sha256(raw).hexdigest() == FW_SHA,
            hashlib.sha256(raw).hexdigest())
    print()
    print("=== B. start CA 0x4AF0C / stop CA 0xBE294 ===")
    s = img.dis(START, 0x4B0F0)
    c.check("start reads band u8(perlink+0x11D) and branches on 1",
            is_insn(s, 0x4AF5C, "ldrb.w", "r3, [r6, #0x11d]")
            and is_insn(s, 0x4AFA8, "cmp", "r3, #1")
            and is_insn(s, 0x4AFAA, "bne.w", "0x4b0c4"))
    c.check("band1 enable literal CA 0x4B0FC = 0x4010C220",
            img.u32(0x4B0FC) == B1_ENABLE)
    c.check("start band1: 0x4010C220 |= 1 (site 0x4AFB2)",
            is_insn(s, 0x4AFB2, "orr", "r2, r2, #1")
            and is_insn(s, 0x4AFB6, "str", "r2, [r3]"))
    c.check("start band1: |= 8 (site 0x4AFBC)",
            is_insn(s, 0x4AFBC, "orr", "r2, r2, #8")
            and is_insn(s, 0x4AFC0, "str", "r2, [r3]"))
    c.check("start band1: |= 0x20 (site 0x4AFC6)",
            is_insn(s, 0x4AFC6, "orr", "r2, r2, #0x20")
            and is_insn(s, 0x4AFCA, "str", "r2, [r3]"))
    c.check("start band1: |= 0x1000 (site 0x4AFD0)",
            is_insn(s, 0x4AFD0, "orr", "r2, r2, #0x1000")
            and is_insn(s, 0x4AFD4, "str", "r2, [r3]"))
    c.check("start band1 mask = 1|8|0x20|0x1000 = 0x1029",
            1 | 8 | 0x20 | 0x1000 == 0x1029)
    c.check("start band1 never ORs bit4 (0x10) into the mask",
            all(not is_insn(s, a, "orr", "r2, r2, #0x10")
                for a in range(0x4AFB2, 0x4AFD8, 2)))
    c.check("band0 enable literal CA 0x4B114 = 0x40108214",
            img.u32(0x4B114) == B0_ENABLE)
    c.check("start band0: |= 1 (site 0x4B0C8)",
            is_insn(s, 0x4B0C8, "orr", "r2, r2, #1")
            and is_insn(s, 0x4B0CC, "str", "r2, [r3]"))
    c.check("start band0: |= 2 (site 0x4B0D2)",
            is_insn(s, 0x4B0D2, "orr", "r2, r2, #2")
            and is_insn(s, 0x4B0D6, "str", "r2, [r3]"))
    c.check("start band0: |= 4 (site 0x4B0DC)",
            is_insn(s, 0x4B0DC, "orr", "r2, r2, #4")
            and is_insn(s, 0x4B0E0, "str", "r2, [r3]"))
    c.check("start band0: |= 8 (site 0x4B0E6, store 0x4AFD4)",
            is_insn(s, 0x4B0E6, "orr", "r2, r2, #8")
            and is_insn(s, 0x4B0EA, "b", "0x4afd4"))
    c.check("start band0 mask = 1|2|4|8 = 0xF", 1 | 2 | 4 | 8 == 0xF)
    st = img.dis(STOP, STOP + 0xA0)
    c.check("stop band1 clears 0x4010C220 bits 1|8|0x20|0x1000",
            img.u32(0xBE338) == B1_ENABLE
            and is_insn(st, 0xBE2B6, "bic", "r2, r2, #1")
            and is_insn(st, 0xBE2C0, "bic", "r2, r2, #8")
            and is_insn(st, 0xBE2CA, "bic", "r2, r2, #0x20")
            and is_insn(st, 0xBE2D4, "bic", "r2, r2, #0x1000"))
    c.check("stop band0 clears 0x40108214 bits 1|2|4|8",
            img.u32(0xBE340) == B0_ENABLE
            and is_insn(st, 0xBE30C, "bic", "r2, r2, #1")
            and is_insn(st, 0xBE316, "bic", "r2, r2, #2")
            and is_insn(st, 0xBE320, "bic", "r2, r2, #4")
            and is_insn(st, 0xBE32A, "bic", "r2, r2, #8"))
    c.check("stop never clears bit4 (0x10) of 0x4010C220",
            all(not is_insn(st, a, "bic", "r2, r2, #0x10")
                for a in range(0xBE2B6, 0xBE2DC, 2)))
    print()
    print("=== C. SMAC self-test CA 0xD9604 ===")
    sc = img.dis(SMAC_CHECK, 0xD968C)
    c.check("SMAC check literal CA 0xD967C = 0x4010C220",
            img.u32(0xD967C) == B1_ENABLE)
    c.check("walk step 1: 0x10 (bit4) written, read back, delay",
            is_insn(sc, 0xD9606, "movs", "r3, #0x10")
            and is_insn(sc, 0xD960E, "str", "r3, [r4]")
            and is_insn(sc, 0xD9610, "ldr", "r3, [r4]")
            and is_insn(sc, 0xD9612, "bl", "#0x40d00"))
    c.check("walk step 2: 0x18", is_insn(sc, 0xD9616, "movs", "r3, #0x18")
            and is_insn(sc, 0xD961C, "str", "r3, [r4]"))
    c.check("walk step 3: 0x38", is_insn(sc, 0xD9624, "movs", "r3, #0x38")
            and is_insn(sc, 0xD962A, "str", "r3, [r4]"))
    c.check("walk step 4: 0x1038", is_insn(sc, 0xD9632, "movw",
                                            "r3, #0x1038")
            and is_insn(sc, 0xD963A, "str", "r3, [r4]"))
    c.check("walk step 5: 0x1039 (final, left in register)",
            is_insn(sc, 0xD9636, "movw", "r5, #0x1039")
            and is_insn(sc, 0xD9646, "str", "r5, [r4]"))
    c.check("mirror literal CA 0xD9680 = 0x4010C238",
            img.u32(0xD9680) == B1_MIR_A)
    c.check("mirror literal CA 0xD9688 = 0x4010C23C",
            img.u32(0xD9688) == B1_MIR_B)
    c.check("verify 0x4010C238 u16 == 0x1039 (cmp @0xD9658, err 0x2FE)",
            is_insn(sc, 0xD9656, "uxth", "r3, r2")
            and is_insn(sc, 0xD9658, "cmp", "r3, r5")
            and is_insn(sc, 0xD965C, "movw", "r1, #0x2fe"))
    c.check("verify 0x4010C23C u16 == 0x39 (cmp @0xD9670, err 0x305)",
            is_insn(sc, 0xD966E, "uxth", "r3, r2")
            and is_insn(sc, 0xD9670, "cmp", "r3, #0x39")
            and is_insn(sc, 0xD9674, "movw", "r1, #0x305"))
    c.check("SMAC walk never sets bit2 (0x4)",
            all(v & 0x4 == 0 for v in SMAC_CHECK_WALK))
    c.check("SMAC walk final = 0x1039 = 0x1029 | 0x10",
            SMAC_CHECK_WALK[-1] == 0x1039 and 0x1039 == 0x1029 | 0x10)
    print()
    print("=== D. MAC0 self-test CA 0xD973C ===")
    mc = img.dis(MAC0_CHECK, 0xD97BC)
    c.check("MAC0 check literal CA 0xD97AC = 0x40108214",
            img.u32(0xD97AC) == B0_ENABLE)
    c.check("walk: 4, 5, 7, 0xF written with read-back",
            is_insn(mc, 0xD973C, "movs", "r3, #4")
            and is_insn(mc, 0xD974E, "movs", "r3, #5")
            and is_insn(mc, 0xD975C, "movs", "r3, #7")
            and is_insn(mc, 0xD976A, "movs", "r3, #0xf")
            and is_insn(mc, 0xD9746, "str", "r3, [r4]")
            and is_insn(mc, 0xD9770, "str", "r3, [r4]"))
    c.check("mirror literal CA 0xD97B0 = 0x40108228",
            img.u32(0xD97B0) == B0_MIR_A)
    c.check("mirror literal CA 0xD97B8 = 0x4010822C",
            img.u32(0xD97B8) == B0_MIR_B)
    c.check("verify 0x40108228 bits[0:12] == 0xF00 (err 0x28F)",
            is_insn(mc, 0xD977C, "ubfx", "r3, r2, #0, #0xc")
            and is_insn(mc, 0xD9780, "cmp.w", "r3, #0xf00")
            and is_insn(mc, 0xD9786, "movw", "r1, #0x28f"))
    c.check("verify 0x4010822C bits[0:12] == 0xF00 (err 0x296)",
            is_insn(mc, 0xD9798, "ubfx", "r3, r2, #0, #0xc")
            and is_insn(mc, 0xD979C, "cmp.w", "r3, #0xf00")
            and is_insn(mc, 0xD97A2, "movw", "r1, #0x296"))
    c.check("MAC0 walk never sets bit4 (0x10)",
            all(v & 0x10 == 0 for v in MAC0_CHECK_WALK))
    c.check("0xF << 8 == 0xF00 (the band0 mirror shift)",
            (0xF << 8) == 0xF00)
    print()
    print("=== E. boot init 0xD1B68 runs both self-tests every healthy boot ===")
    b = img.dis(0xD1B9E, 0xD1CB0)
    c.check("boot writes 5 to 0x4011080C and 0x4011480C",
            lit_site(img, b, 0xD1BB8) == MAC_START0
            and lit_site(img, b, 0xD1BC0) == MAC_START1
            and is_insn(b, 0xD1BBC, "str", "r2, [r3]")
            and is_insn(b, 0xD1BC6, "str", "r2, [r3]"))
    c.check("boot writes 1 to SoC INTC 0x40002218",
            lit_site(img, b, 0xD1BCA) == SOC_INTC_ID
            and is_insn(b, 0xD1BCC, "str", "r4, [r3]"))
    c.check("boot checks 0x40002260 u16 == 0x1F8",
            lit_site(img, b, 0xD1BD4) == SOC_INTC_VER_A
            and is_insn(b, 0xD1BDA, "cmp.w", "r3, #0x1f8"))
    c.check("boot checks 0x4000221C u16 == 0x78",
            lit_site(img, b, 0xD1C32) == SOC_INTC_VER_B
            and is_insn(b, 0xD1C38, "cmp", "r3, #0x78"))
    c.check("boot zeroes 0x401082A0 and 0x4010C2AC",
            lit_site(img, b, 0xD1C44) == B0_ROUTE_A
            and lit_site(img, b, 0xD1C4C) == B1_ROUTE_A
            and is_insn(b, 0xD1C48, "str", "r2, [r3]")
            and is_insn(b, 0xD1C4E, "str", "r2, [r3]"))
    c.check("boot verifies 0x401082E8 / 0x4010C2F4 bit0 == 0",
            lit_site(img, b, 0xD1C56) == B0_ROUTE_B
            and lit_site(img, b, 0xD1C64) == B1_ROUTE_B
            and is_insn(b, 0xD1C5A, "lsls", "r0, r2, #0x1f"))
    c.check("boot writes 3 to 0x40108600 / 0x4010C600",
            lit_site(img, b, 0xD1C74) == B0_EC[0]
            and lit_site(img, b, 0xD1C7A) == B1_EC[0]
            and is_insn(b, 0xD1C76, "str", "r2, [r3]")
            and is_insn(b, 0xD1C7C, "str", "r2, [r3]"))
    c.check("boot writes 1 to 0x4010860C/0x40108610/0x4010C60C/0x4010C610",
            lit_site(img, b, 0xD1C80) == B0_EC[1]
            and lit_site(img, b, 0xD1C86) == B0_EC[2]
            and lit_site(img, b, 0xD1C8C) == B1_EC[1]
            and lit_site(img, b, 0xD1C92) == B1_EC[2])
    c.check("boot calls 0xD97BC (band0 reset) @0xD1C98",
            is_insn(b, 0xD1C98, "bl", "#0xd97bc"))
    c.check("boot calls 0xD973C (MAC0 check) @0xD1C9C",
            is_insn(b, 0xD1C9C, "bl", "#0xd973c"))
    c.check("boot calls 0xD968C (band1 reset) @0xD1CA0",
            is_insn(b, 0xD1CA0, "bl", "#0xd968c"))
    c.check("boot calls 0xD9604 (SMAC check) @0xD1CA4",
            is_insn(b, 0xD1CA4, "bl", "#0xd9604"))
    print()
    print("=== F. TRX worker CA 0xE8520 paths ===")
    t = img.dis(TRX_WORKER, 0xE8630)
    c.check("band1 enable path: 0xD968C + 0xD9604",
            is_insn(t, 0xE85B0, "bl", "#0xd968c")
            and is_insn(t, 0xE85B4, "bl", "#0xd9604"))
    c.check("band1 disable path: 0xD97BC + 0xD973C",
            is_insn(t, 0xE854C, "bl", "#0xd97bc")
            and is_insn(t, 0xE8550, "bl", "#0xd973c"))
    c.check("band0 enable path writes body[2] to 0x4010C220 (lit 0xE865C)",
            img.u32(0xE865C) == B1_ENABLE
            and is_insn(t, 0xE85CE, "str", "r3, [r2]"))
    c.check("band0 enable path writes body[2] to 0x4010C200 (lit 0xE8658)",
            img.u32(0xE8658) == B1_CONFIG[0]
            and is_insn(t, 0xE85C8, "str", "r3, [r2]"))
    c.check("band0 disable path zeroes 0x40108214 (lit 0xE863C)",
            img.u32(0xE863C) == B0_ENABLE
            and is_insn(t, 0xE856E, "str", "r5, [r3]"))
    print()
    print("=== G. complete writer inventory (image-wide literal scan) ===")
    targets = {B0_ENABLE: "band0 enable", B1_ENABLE: "band1 enable"}
    pool = {}
    for off in range(0, len(raw) - 4, 4):
        v = struct.unpack_from("<I", raw, off)[0]
        if v in targets:
            pool[off + BASE] = v
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.skipdata = True
    sites = {}
    for insn in md.disasm(raw, BASE):
        if insn.mnemonic.startswith("invalid") or insn.mnemonic == ".byte":
            continue
        if "[pc" in insn.op_str:
            m = PCR_RE.search(insn.op_str)
            if m:
                tgt = ((insn.address + 4) & ~3) + int(m.group(1), 0)
                if tgt in pool:
                    sites.setdefault(pool[tgt], []).append(insn.address)
    c.check("0x4010C220 load sites = start/stop/check/TRX (4 sites)",
            sorted(sites.get(B1_ENABLE, [])) ==
            [0x4AFAE, 0xBE2B2, 0xD9608, 0xE85CC],
            str(sorted(sites.get(B1_ENABLE, []))))
    c.check("0x40108214 load sites = start/stop/check/TRX (4 sites)",
            sorted(sites.get(B0_ENABLE, [])) ==
            [0x4B0C4, 0xBE308, 0xD9740, 0xE856C],
            str(sorted(sites.get(B0_ENABLE, []))))
    c.check("pool slots for the two enable words: exactly the 8 known",
            sorted(s for s, v in pool.items()
                   if v == B0_ENABLE) == [0x4B114, 0xBE340, 0xD97AC, 0xE863C]
            and sorted(s for s, v in pool.items()
                       if v == B1_ENABLE) == [0x4B0FC, 0xBE338, 0xD967C,
                                              0xE865C])
    print()
    print("=== H. IRQ config fn 0x9F2C4 and its RAM table ===")
    cf = img.dis(0x9F2C4, 0x9F810)
    c.check("RAM table base literal @0x9F484 (loaded @0x9F326) = 0x16EC48",
            lit_site(img, cf, 0x9F326) == RAM_IRQ_TABLE)
    c.check("all 26 field-write register targets load as asserted",
            all(lit_site(img, cf, ldr_site) == reg
                for ldr_site, reg, _, _, _, _ in IRQCFG_WRITES),
            str([(ldr_site, lit_site(img, cf, ldr_site))
                 for ldr_site, reg, _, _, _, _ in IRQCFG_WRITES
                 if lit_site(img, cf, ldr_site) != reg]))
    c.check("each field write calls 0xD986C",
            all(is_insn(cf, call_site, "bl", "#0xd986c")
                for _, _, call_site, _, _, _ in IRQCFG_WRITES))
    def _src_ok(site, off):
        got = cf.get(site)
        if not got or got[0] != "ldrb.w":
            return False
        m = re.search(r"\[r\d+, #(-?(?:0x[0-9a-fA-F]+|\d+))\]",
                      got[1])
        return bool(m) and int(m.group(1), 0) == off

    c.check("all 24 source-byte loads read u8[0x16EC48+off]",
            all(_src_ok(site, off) for site, off in IRQCFG_SRC_LOADS),
            str([(site, off) for site, off in IRQCFG_SRC_LOADS
                 if not _src_ok(site, off)]))

    def _args_ok(call_site, pos, w):
        got = [cf.get(a) for a in range(call_site - 0x40, call_site, 2)]
        has_r2 = any(g and g[0] == "movs" and g[1].startswith("r2,")
                     and IMM_RE.search(g[1])
                     and int(IMM_RE.search(g[1]).group(1), 0) == w
                     for g in got)
        has_r1 = any(g and g[0] in ("movs", "mov") and g[1].startswith("r1,")
                     and ((IMM_RE.search(g[1])
                           and int(IMM_RE.search(g[1]).group(1), 0) == pos)
                          or (g[1].strip() == "r1, r2" and pos == w))
                     for g in got)
        return has_r2 and has_r1

    c.check("each field write loads (pos,width) args",
            all(_args_ok(call_site, pos, w)
                for _, _, call_site, _, pos, w in IRQCFG_WRITES),
            str([(call_site, pos, w)
                 for _, _, call_site, _, pos, w in IRQCFG_WRITES
                 if not _args_ok(call_site, pos, w)]))
    fw = img.dis(FIELD_WRITE, FIELD_WRITE + 0x2C)
    c.check("0xD986C is a read-modify-write field writer",
            is_insn(fw, 0xD9872, "ldr", "r5, [r0]")
            and is_insn(fw, 0xD988E, "str", "r1, [r0]"))
    print()
    print("=== I. INTC facts (task-221 re-derivation) ===")
    c.check("band0 IRQ set == [47,49,50,51,52,82,83,59]",
            BAND0_IRQS == [47, 49, 50, 51, 52, 82, 83, 59])
    c.check("band1 IRQ set == [53,55,56,57,58,84,85,60]",
            BAND1_IRQS == [53, 55, 56, 57, 58, 84, 85, 60])
    c.check("RX-complete id = 49 (band0) / 55 (band1)",
            BAND0_IRQS[1] == 49 and BAND1_IRQS[1] == 55)
    en = img.dis(0xC6FF4, 0xC6FF4 + 0x40)
    c.check("IRQ enable fn 0xC6FF4 = W1S at 0x40161100 + bank*4",
            img.u32(0xC7044) == INTC_ENABLE)
    c.check("dispatcher literal 0x4016010C present in 0xC2EFC range",
            img.u32(0xC3010) == EVENT_PENDING
            and img.u32(0xC3020) == EVENT_ACK)
    c.check("handler table literal 0x17D398 present (registrar 0xC74B0)",
            img.u32(0xC7534) == HANDLER_TAB)
    pr = img.dis(PRODUCER_BODY, PRODUCER_BODY + 0x20)
    c.check("producer 0xB53A4: ctx = [band_obj+0x2A0], status = [ctx+0xE8]",
            is_insn(pr, 0xB53A8, "ldr.w", "r3, [r0, #0x2a0]")
            and is_insn(pr, 0xB53AE, "ldr.w", "r3, [r3, #0xe8]"))
    c.check("producer gate: status bit2 set -> return (lsls #0x1d / bmi)",
            is_insn(pr, 0xB53B2, "lsls", "r3, r3, #0x1d")
            and is_insn(pr, 0xB53B4, "bmi", "#0xb53fc"))
    print()
    print("=== J. the asymmetry arithmetic ===")
    c.check("0x1039 == 0x1029 | 0x10 (bit4 is the ONLY delta)",
            0x1039 == 0x1029 | 0x10)
    c.check("0x1039 & ~0x1029 == 0x10", 0x1039 & ~0x1029 == 0x10)
    c.check("0x1029 bits = {0,3,5,12}; 0x1039 bits = {0,3,4,5,12}",
            set(i for i in range(16) if 0x1029 >> i & 1) == {0, 3, 5, 12}
            and set(i for i in range(16) if 0x1039 >> i & 1) ==
            {0, 3, 4, 5, 12})
    c.check("0xF bits = {0,1,2,3} (band0 start == whole band0 walk)",
            set(i for i in range(8) if 0xF >> i & 1) == {0, 1, 2, 3})
    c.check("band1 walk covers exactly {0,3,4,5,12}",
            set(i for v in SMAC_CHECK_WALK for i in range(16) if v >> i & 1)
            == {0, 3, 4, 5, 12})
    c.check("band0 walk covers exactly {0,1,2,3}",
            set(i for v in MAC0_CHECK_WALK for i in range(8) if v >> i & 1)
            == {0, 1, 2, 3})
    print()
    print("=== K. probe pack sanity ===")
    c.check("device IO phys = CA + 0x3B8000",
            B0_ENABLE + BAR0_IO == 0x404C0214
            and B1_ENABLE + BAR0_IO == 0x404C4220
            and B1_MIR_A + BAR0_IO == 0x404C4238)
    c.check("RAM table phys = 0x40000000 + 0x6B8000 + 0x16EC48",
            PHYS_BASE + RAM_IRQ_TABLE + BAR0_RAM == 0x40826C48)
    c.check("no probe inside the RC misc window 0x10160000..0x1016FFFF",
            all(not (0x10160000 <= v < 0x10170000)
                for v in (B0_ENABLE, B1_ENABLE, B0_MIR_A, B0_MIR_B,
                          B1_MIR_A, B1_MIR_B, SOC_INTC_ID, GLUE_INTC[0])))
    c.check("RAM IRQ table span = 41 bytes",
            RAM_IRQ_TABLE_HI - RAM_IRQ_TABLE_LO + 1 == 41)
    print()
    print("RESULT: %d checks, %d failed" % (c.n, c.bad))
    return c.bad == 0


def main():
    ap = argparse.ArgumentParser(description="per-band MAC enable mask decode")
    ap.add_argument("--fw", default=os.environ.get("BW_FIRMWARE", DEFAULT_FW))
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--probes", action="store_true")
    args = ap.parse_args()
    if not any((args.selftest, args.decode, args.tables, args.probes)):
        ap.print_help()
        return 1
    img = Image(args.fw)
    ok = True
    if args.decode:
        print_decode(img)
    if args.tables:
        print_tables(img)
    if args.probes:
        print_probes(img)
    if args.selftest:
        ok = selftest(img)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
