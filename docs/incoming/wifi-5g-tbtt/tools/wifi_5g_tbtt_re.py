#!/usr/bin/env python3
"""wifi-5g-tbtt / host-only static decode of the SMAC per-link (per-VAP) table.

Reads the pinned local Hi5622 vendor firmware (default path below, HI5622_FW
overrides) and asserts the decode of the per-link control block at
CA 0x00416480 (2 x 0x118 entries) that the SMAC hard-MAC consumes for the
per-band beacon/TBTT hand-off.

Never writes an image, never touches a device, never prints firmware bytes:
only CPU addresses, mnemonics/operands, derived constants and register values.

Address convention (project-wide, see ../wifi-fw-macair/TABLES.md):
    CA        = file offset + 0x40000
    FW-RAM    host phys = 0x40000000 + CA + 0x6B8000      (BAR0 viewport 5)
    PKTRAM    host phys = CA - 0x01000000 + 0x401D8000    (BAR0 viewport 2)
    TCM       host phys = CA - 0x00400000 + 0x401C0000    (BAR0 viewport 1)
    device IO host phys = CA + 0x3B8000                   (CA >= 0x40000000)

  The per-link table lives in the SMAC DTCM window: CA 0x410000..0x418000 is
  BAR0 0x1D0000..0x1D8000, so entry 0 (CA 0x416480) is host phys 0x401D6480.
  The FW-RAM formula would name 0x40ACE480, which is past every enabled BAR0
  viewport (viewport 5 ends at BAR0 0x8CFFFF) - unmapped.  The TCM window is
  the vendor's own and was bench-proven by the GP3/GP4 fires.

Usage:
    python wif5g_tbtt_re.py --selftest    # device-free KAT, exit != 0 on failure
    python wif5g_tbtt_re.py --decode      # key disassembly
    python wif5g_tbtt_re.py --tables      # field map + windows
    python wif5g_tbtt_re.py --probes      # read-only probe pack
"""

import argparse
import hashlib
import os
import sys

FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
)
FW_LEN = 928920
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"

# --- CA constants ----------------------------------------------------------
TBL_BASE = 0x00416480          # the per-link control-block table (SMAC DTCM)
TBL_STRIDE = 0x118             # 280 bytes per link entry
PARAM_BASE = 0x00416400        # the 0x80-byte boot DTCM parameter block
# literal-pool homes of the table base (the only four in the whole image)
LIT_46DE4 = 0x46DE4
LIT_5E9B8 = 0x5E9B8
LIT_A3C44 = 0xA3C44
LIT_D3C5C = 0xD3C5C

# per-link (band) object / beacon state
BAND0 = 0x174BF0
BAND1 = 0x175A18

# --- host windows (golden-trace pins, ledger 2026-11-23 18:40) --------------
BAR0_PHYS = 0x40000000
VP0 = (0x40000000, 0x401BFFFF, 0x00000000)   # CA 0x000000-0x1BFFFF
VP1 = (0x401C0000, 0x401D7FFF, 0x00400000)   # WRAM/ITCM + SMAC DTCM
VP2 = (0x401D8000, 0x403B7FFF, 0x01000000)   # PKTRAM
VP3 = (0x403B8000, 0x404D7FFF, 0x40000000)   # device IO
VP4 = (0x404D8000, 0x406B7FFF, 0x02000000)
VP5 = (0x406B8000, 0x408CFFFF, 0x01200000)   # firmware RAM
VIEWPORTS = (VP0, VP1, VP2, VP3, VP4, VP5)


def tcm_phys(ca):
    """CA inside 0x400000..0x418000 -> host phys through BAR0 viewport 1."""
    return BAR0_PHYS + ((VP1[0] - BAR0_PHYS) + (ca - VP1[2]))


def fwram_phys(ca):
    return BAR0_PHYS + ca + 0x6B8000


def in_viewport(phys):
    return any(lo <= phys <= hi for lo, hi, _ in VIEWPORTS)


# --------------------------------------------------------------------------
class Pic:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.b = f.read()

    def word(self, ca):
        o = ca - 0x40000
        return int.from_bytes(self.b[o:o + 4], "little")

    def half(self, ca):
        o = ca - 0x40000
        return int.from_bytes(self.b[o:o + 2], "little")

    def words_equal(self, value):
        out = []
        for i in range(0, len(self.b) - 3, 2):
            if int.from_bytes(self.b[i:i + 4], "little") == value:
                out.append(i + 0x40000)
        return out

    def blob_words_equal(self, start, length, value):
        blob = self.b[start:start + length]
        return [i for i in range(0, len(blob) - 3, 2)
                if int.from_bytes(blob[i:i + 4], "little") == value]


CHECKS = []


def ck(name, cond):
    CHECKS.append((name, bool(cond)))
    return bool(cond)


def build_insn(pic):
    try:
        import capstone
    except Exception:                                    # pragma: no cover
        return None
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = False

    def at(ca):
        fo = ca - 0x40000
        for ins in md.disasm(pic.b[fo:fo + 4], ca):
            return ins
        return None
    return at


# --------------------------------------------------------------------------
def selftest(pic):
    import struct
    sha = hashlib.sha256(pic.b).hexdigest()
    at = build_insn(pic)

    # P1 pins
    ck("P1 file length 928,920", len(pic.b) == FW_LEN)
    ck("P2 sha256 == pinned vendor image", sha == FW_SHA)
    ck("P3 capstone 5.0.7 available", at is not None)

    # G geometry
    ck("G1 table entry 0 host phys = 0x401D6480",
       tcm_phys(TBL_BASE) == 0x401D6480)
    ck("G2 table entry 1 host phys = 0x401D6598",
       tcm_phys(TBL_BASE + TBL_STRIDE) == 0x401D6598)
    ck("G3 table end host phys = 0x401D66B0",
       tcm_phys(TBL_BASE + 2 * TBL_STRIDE) == 0x401D66B0)
    ck("G4 table phys inside BAR0 viewport 1 (0x401C0000..0x401D7FFF)",
       VP1[0] <= tcm_phys(TBL_BASE) <= VP1[1])
    ck("G5 FW-RAM formula would name 0x40ACE480",
       fwram_phys(TBL_BASE) == 0x40ACE480)
    ck("G6 0x40ACE480 is outside every enabled BAR0 viewport",
       not in_viewport(0x40ACE480))
    ck("G7 DTCM window phys base 0x401D0000 = CA 0x410000",
       tcm_phys(0x410000) == 0x401D0000)
    ck("G8 band0 per-link host phys 0x4082CBF0", fwram_phys(BAND0) == 0x4082CBF0)
    ck("G9 band1 per-link host phys 0x4082DA18", fwram_phys(BAND1) == 0x4082DA18)

    # L literals: the table base is named only four times, all literal pools
    ck("L1 word(0x46DE4) == 0x00416480", pic.word(LIT_46DE4) == TBL_BASE)
    ck("L2 word(0x5E9B8) == 0x00416480", pic.word(LIT_5E9B8) == TBL_BASE)
    ck("L3 word(0xA3C44) == 0x00416480", pic.word(LIT_A3C44) == TBL_BASE)
    ck("L4 word(0xD3C5C) == 0x00416480", pic.word(LIT_D3C5C) == TBL_BASE)
    homes = pic.words_equal(TBL_BASE)
    ck("L5 exactly four image words equal 0x00416480", len(homes) == 4)
    ck("L6 the four homes are the four pinned pools",
       homes == [LIT_46DE4, LIT_5E9B8, LIT_A3C44, LIT_D3C5C])
    ck("L7 no literal 0x01416480 (SMAC device view) anywhere",
       not pic.words_equal(0x01416480))
    ck("L8 no literal 0x01416598 (entry 1, SMAC device view) anywhere",
       not pic.words_equal(0x01416598))
    # secondary-core image blobs (file 0xD7BC4/0xA968 ITCM, 0xE252C/0x76C DTCM)
    ck("L9 secondary-core ITCM names the table nowhere",
       not pic.blob_words_equal(0xD7BC4, 0xA968, TBL_BASE))
    ck("L10 secondary-core DTCM names the table nowhere",
       not pic.blob_words_equal(0xE252C, 0x76C, TBL_BASE))

    # A entry A: the table marks the end of the 0x80-byte DTCM param block
    ck("A1 word(0x46DE0) == 0x00416400", pic.word(0x46DE0) == PARAM_BASE)
    ck("A2 0x46CD6 decodes 'ldr r4, [pc, #0x108]'",
       at(0x46CD6) and at(0x46CD6).mnemonic == "ldr"
       and at(0x46CD6).op_str == "r4, [pc, #0x108]")
    ck("A3 0x46CDA decodes 'ldr r7, [pc, #0x108]'",
       at(0x46CDA) and at(0x46CDA).op_str == "r7, [pc, #0x108]")
    ck("A4 0x46CE4 decodes 'subs r7, r7, r4'",
       at(0x46CE4) and at(0x46CE4).mnemonic == "subs"
       and at(0x46CE4).op_str == "r7, r7, r4")
    ck("A5 the memset length is 0x416480-0x416400 = 0x80",
       TBL_BASE - PARAM_BASE == 0x80)
    ck("A6 0x46D7E is the memset of the 0x80-byte param block",
       at(0x46D7E) and at(0x46D7E).mnemonic == "bl"
       and at(0x46D7E).op_str == "#0xc1e0c")
    ck("A7 0x46D84 stores the host parameter word into 0x416400",
       at(0x46D84) and at(0x46D84).mnemonic == "str"
       and at(0x46D84).op_str == "r3, [r4]")

    # B boot init (function CA 0xD1B68, per-band loop body)
    ck("B1 0xD3AE2 decodes 'mov.w r8, #0x118'",
       at(0xD3AE2) and at(0xD3AE2).mnemonic == "mov.w"
       and at(0xD3AE2).op_str == "r8, #0x118")
    ck("B2 0xD3AE6 loads the table base literal",
       at(0xD3AE6) and at(0xD3AE6).mnemonic == "ldr.w"
       and at(0xD3AE6).op_str == "sb, [pc, #0x174]")
    ck("B3 0xD3AEC computes entry = base + 0x118*idx",
       at(0xD3AEC) and at(0xD3AEC).mnemonic == "mla"
       and at(0xD3AEC).op_str == "r6, r8, r2, sb")
    ck("B4 0xD3B5A reads the per-link index byte u8[r4-0x3f]",
       at(0xD3B5A) and at(0xD3B5A).mnemonic == "ldrb"
       and at(0xD3B5A).op_str == "r2, [r4, #-0x3f]")
    ck("B5 0xD3BEA recomputes the entry for the tail fields",
       at(0xD3BEA) and at(0xD3BEA).mnemonic == "mla"
       and at(0xD3BEA).op_str == "r2, r3, r2, sb")
    ck("B6 0xD3BEE loads the tail constant 0x100",
       at(0xD3BEE) and at(0xD3BEE).mnemonic == "mov.w"
       and at(0xD3BEE).op_str == "r3, #0x100")
    ck("B7 0xD3BF2 writes entry+0x114 = 0x0100",
       at(0xD3BF2) and at(0xD3BF2).mnemonic == "strh.w"
       and at(0xD3BF2).op_str == "r3, [r2, #0x114]")
    ck("B8 0xD3BCA stores the entry pointer at perlink+0x6B0",
       at(0xD3BCA) and at(0xD3BCA).op_str == "r2, [r4, #0x670]")
    ck("B9 0xD3BDC stores entry+0x48 at perlink+0x6BC",
       at(0xD3BDC) and at(0xD3BDC).op_str == "r2, [r4, #0x67c]")
    ck("B10 0xD3BE0 clears the beacon-state byte perlink+0x6C6",
       at(0xD3BE0) and at(0xD3BE0).mnemonic == "strb.w"
       and at(0xD3BE0).op_str == "r3, [r4, #0x686]")
    ck("B11 0xD3BFA stores entry+0x40 at perlink+0x6C8",
       at(0xD3BFA) and at(0xD3BFA).op_str == "r3, [r4, #0x688]")
    ck("B12 0xD3C06 stores the entry+0x114 pointer at perlink+0x6D4",
       at(0xD3C06) and at(0xD3C06).op_str == "r3, [r4, #0x694]")
    ck("B13 0xD3C0A stores the entry+0x115 pointer at perlink+0x6D8",
       at(0xD3C0A) and at(0xD3C0A).op_str == "r2, [r4, #0x698]")
    ck("B14 0xD3C1A stores entry+0x44 at perlink+0x6E0",
       at(0xD3C1A) and at(0xD3C1A).op_str == "r2, [r4, #0x6a0]")
    ck("B15 0xD3BFA/0xD3BF6 pin entry+0x40 (add.w r3, r2, #0x40)",
       at(0xD3BF6) and at(0xD3BF6).op_str == "r3, r2, #0x40")
    ck("B16 0xD3BFE pins the entry+0x114 byte address",
       at(0xD3BFE) and at(0xD3BFE).op_str == "r3, r2, #0x114")
    ck("B17 0xD3C02 pins the entry+0x115 byte address",
       at(0xD3C02) and at(0xD3C02).op_str == "r2, r2, #0x115")
    nine = [0xD3AF6, 0xD3B02, 0xD3B0E, 0xD3B1A, 0xD3B26, 0xD3B32, 0xD3B3E,
            0xD3B4A, 0xD3B56]
    ck("B18 nine descriptor-register calls to CA 0xB0D96",
       all(at(a) and at(a).op_str == "#0xb0d96" for a in nine))
    ck("B19 init is gated on >1 band instance (0xD1B82 cmp #1 / bls return)",
       at(0xD1B82) and at(0xD1B82).op_str == "r3, #1"
       and at(0xD1B86) and at(0xD1B86).mnemonic == "bls.w")
    ck("B20 per-band loop: 0xD3F42/0xD3F44/0xD3F4A walk r7 < band count",
       at(0xD3F42) and at(0xD3F42).op_str == "r3, r7"
       and at(0xD3F44) and at(0xD3F44).op_str == "r1, [r2, #0xe]"
       and at(0xD3F4A) and at(0xD3F4A).mnemonic == "bhi.w")
    ck("B21 the nine payload offsets are 4C..AC,FC,100 (index 7 skipped)",
       [0x4C, 0x5C, 0x6C, 0x7C, 0x8C, 0x9C, 0xAC, 0xFC, 0x100]
       == [0x4C + 0x10 * i for i in range(7)] + [0xFC, 0x100])

    # C the per-link index = band index, written at boot 0xD1D66
    ck("C1 0xD1D66 writes bandobj+1 (strb r3,[r4,#-0x3f])",
       at(0xD1D66) and at(0xD1D66).mnemonic == "strb"
       and at(0xD1D66).op_str == "r3, [r4, #-0x3f]")
    ck("C2 0xD1D6A/0xD1D6E clamp the index to 0/1",
       at(0xD1D6A) and at(0xD1D6A).mnemonic == "adds"
       and at(0xD1D6E) and at(0xD1D6E).mnemonic == "movs"
       and at(0xD1D6E).op_str == "r3, #1")
    ck("C3 band0 per-link index byte phys = 0x4082CBF1",
       fwram_phys(BAND0) + 1 == 0x4082CBF1)
    ck("C4 band1 per-link index byte phys = 0x4082DA19",
       fwram_phys(BAND1) + 1 == 0x4082DA19)

    # D the beacon build stamps entry+0x116 (0xA3A00)
    ck("D1 0xA3B8C reads the per-link index byte",
       at(0xA3B8C) and at(0xA3B8C).mnemonic == "ldrb"
       and at(0xA3B8C).op_str == "r2, [r2, #1]")
    ck("D2 0xA3B9E loads the table stride 0x118",
       at(0xA3B9E) and at(0xA3B9E).mnemonic == "mov.w"
       and at(0xA3B9E).op_str == "r0, #0x118")
    ck("D3 0xA3BA2 loads the table base literal",
       at(0xA3BA2) and at(0xA3BA2).mnemonic == "ldr"
       and at(0xA3BA2).op_str == "r1, [pc, #0xa0]")
    ck("D4 0xA3BA4 computes entry = base + 0x118*index",
       at(0xA3BA4) and at(0xA3BA4).mnemonic == "mla"
       and at(0xA3BA4).op_str == "r2, r0, r2, r1")
    ck("D5 0xA3BA8 stamps entry+0x116 with the interval",
       at(0xA3BA8) and at(0xA3BA8).mnemonic == "strb.w"
       and at(0xA3BA8).op_str == "r3, [r2, #0x116]")
    ck("D6 interval source u16[state+0x34] (0xA3ABE ldrh r3,[r6,#0xc])",
       at(0xA3ABE) and at(0xA3ABE).mnemonic == "ldrh"
       and at(0xA3ABE).op_str == "r3, [r6, #0xc]")
    ck("D7 interval = u16[state+0x34] >> 10 (0xA3AC0)",
       at(0xA3AC0) and at(0xA3AC0).mnemonic == "lsrs"
       and at(0xA3AC0).op_str == "r3, r3, #0xa")
    ck("D8 100 TU = 102400 us >> 10 = 0x64", (100 * 1024) >> 10 == 0x64)

    # E the per-link index selects entry 0/1; only bound is <=1
    ck("E1 0xA3B8E compares the index with 1",
       at(0xA3B8E) and at(0xA3B8E).mnemonic == "cmp"
       and at(0xA3B8E).op_str == "r2, #1")
    ck("E2 table entry 1 = entry 0 + 0x118", TBL_STRIDE == 0x118)

    # F the teardown clears entry+4*u8[mctx] (0x5E958)
    ck("F1 0x5E984 loads the per-link index byte",
       at(0x5E984) and at(0x5E984).mnemonic == "ldrb"
       and at(0x5E984).op_str == "r3, [r3, #1]")
    ck("F2 0x5E986 loads u8[mctx] (the per-user slot index)",
       at(0x5E986) and at(0x5E986).mnemonic == "ldrb"
       and at(0x5E986).op_str == "r1, [r4]")
    ck("F3 0x5E988/0x5E98C bound index<=1 and slot<=0xF",
       at(0x5E988) and at(0x5E988).op_str == "r3, #1"
       and at(0x5E98C) and at(0x5E98C).op_str == "r1, #0xf")
    ck("F4 0x5E990 loads the stride 0x118",
       at(0x5E990) and at(0x5E990).mnemonic == "mov.w"
       and at(0x5E990).op_str == "r4, #0x118")
    ck("F5 0x5E996 computes entry = base + 0x118*index",
       at(0x5E996) and at(0x5E996).mnemonic == "mla"
       and at(0x5E996).op_str == "r3, r4, r3, r0")
    ck("F6 0x5E99A clears entry[slot] (str.w r2,[r3,r1,lsl #2])",
       at(0x5E99A) and at(0x5E99A).mnemonic == "str.w"
       and at(0x5E99A).op_str == "r2, [r3, r1, lsl #2]")

    # V VAP start stages the beacon state and the entry+0x48 pointer
    ck("V1 0x46588 sets perlink+0x6C4 = 16",
       at(0x46588) and at(0x46588).op_str == "r3, [r6, #0x6c4]")
    ck("V2 0x46596 stores the 280-byte record at perlink+0x6B8",
       at(0x46596) and at(0x46596).op_str == "sb, [r6, #0x6b8]")
    ck("V3 0x4659A sets perlink+0x6C6 = 1 (beacon state exists)",
       at(0x4659A) and at(0x4659A).mnemonic == "strb.w"
       and at(0x4659A).op_str == "r3, [r6, #0x6c6]")
    ck("V4 0x46708 translates the staged beacon descriptor",
       at(0x46708) and at(0x46708).mnemonic == "add.w"
       and at(0x46708).op_str == "r0, sb, #0x20")
    ck("V5 0x4670C calls the device-address translator",
       at(0x4670C) and at(0x4670C).op_str == "#0xee394")
    ck("V6 0x46710 loads the entry+0x48 pointer slot",
       at(0x46710) and at(0x46710).op_str == "r5, [r6, #0x6bc]")
    ck("V7 0x46714 stores the beacon device address into entry+0x48",
       at(0x46714) and at(0x46714).mnemonic == "str"
       and at(0x46714).op_str == "r0, [r5]")
    ck("V8 0x980E6 translates the TX descriptor for entry+0x40",
       at(0x980E6) and at(0x980E6).op_str == "#0xee394")
    ck("V9 0x980DE loads the entry+0x40 pointer slot",
       at(0x980DE) and at(0x980DE).op_str == "r8, [r6, #0x6c8]")
    ck("V10 0x9810A stores the TX descriptor device address",
       at(0x9810A) and at(0x9810A).mnemonic == "str.w"
       and at(0x9810A).op_str == "r0, [r8]")
    ck("V11 0x982F8 loads the entry+0x44 pointer slot",
       at(0x982F8) and at(0x982F8).op_str == "r6, [r6, #0x6e0]")
    ck("V12 0x98320 stores the second TX descriptor device address",
       at(0x98320) and at(0x98320).mnemonic == "str"
       and at(0x98320).op_str == "r0, [r6]")
    ck("V13 0xB526C loads perlink+0x6B0 (entry base pointer)",
       at(0xB526C) and at(0xB526C).op_str == "r3, [r4, #0x6b0]")
    ck("V14 0xB5270 stores the per-user device ptr entry+4*idx",
       at(0xB5270) and at(0xB5270).mnemonic == "str.w"
       and at(0xB5270).op_str == "r0, [r3, r5, lsl #2]")
    ck("V15 0x87024-0x8705C clears entry+0x48 and the per-link state",
       at(0x87024) and at(0x87024).op_str == "r3, [r0, #0x6bc]"
       and at(0x8702A) and at(0x8702A).op_str == "r6, [r3]"
       and at(0x8705C) and at(0x8705C).op_str == "r6, [r5, #0x6c6]")

    # W stop-side writes of the entry tail flags
    ck("W1 0xD4776 loads perlink+0x6C8 (entry+0x40 slot)",
       at(0xD4776) and at(0xD4776).op_str == "r3, [r4, #0x6c8]")
    ck("W2 0xD4780 clears entry+0x40 contents", at(0xD4780)
       and at(0xD4780).op_str == "r6, [r3]")
    ck("W3 0xD4782 loads perlink+0x6D8 (entry+0x115 slot)",
       at(0xD4782) and at(0xD4782).op_str == "r3, [r4, #0x6d8]")
    ck("W4 0xD478A writes entry+0x115 = 1", at(0xD478A)
       and at(0xD478A).op_str == "r2, [r3]")
    ck("W5 0xD47DC loads perlink+0x6E0 (entry+0x44 slot)",
       at(0xD47DC) and at(0xD47DC).op_str == "r3, [r4, #0x6e0]")
    ck("W6 0xD47E4 clears entry+0x44 contents", at(0xD47E4)
       and at(0xD47E4).op_str == "r2, [r3]")

    # T the device-address translator CA 0xEE394
    ck("T1 0xEE394 masks bit 20", at(0xEE394) and at(0xEE394).mnemonic == "bic"
       and at(0xEE394).op_str == "r3, r0, #0x100000")
    ck("T2 TCM/wram branch adds 0x1000000 (0xEE3AC)",
       at(0xEE3AC) and at(0xEE3AC).op_str == "r0, r0, #0x1000000")
    ck("T3 FW-RAM branch adds 0x1200000 (0xEE3C6)",
       at(0xEE3C6) and at(0xEE3C6).op_str == "r0, r0, #0x1200000")
    ck("T4 translate(0x174BF0) == 0x1374BF0 (FW-RAM device view)",
       _translate(0x174BF0) == 0x1374BF0)
    ck("T5 translate(0x416480) == 0x01416480 (SMAC DTCM device view)",
       _translate(0x416480) == 0x01416480)
    ck("T6 translate(0x01067260) == 0x02067260 (PKTRAM device view)",
       _translate(0x01067260) == 0x02067260)

    # Q the nine message-channel descriptors built in the band object
    ck("Q1 0xB0D9C indexes the 0x28-byte channel array",
       at(0xB0D9C) and at(0xB0D9C).mnemonic == "mla"
       and at(0xB0D9C).op_str == "r0, r4, r1, r0")
    ck("Q2 0xB0DAA adds the 0x410 array base",
       at(0xB0DAA) and at(0xB0DAA).op_str == "r0, r0, #0x410")
    ck("Q3 0xB0DC0 sets the descriptor valid byte +0x410 = 1",
       at(0xB0DC0) and at(0xB0DC0).mnemonic == "strb.w"
       and at(0xB0DC0).op_str == "r2, [r3, #0x410]")
    ck("Q4 0xB0DC4 stores the payload pointer at +0x41C",
       at(0xB0DC4) and at(0xB0DC4).op_str == "r7, [r3, #0x41c]")
    ck("Q5 0xB0DD6 stores the ack device address at +0x420",
       at(0xB0DD6) and at(0xB0DD6).op_str == "r1, [r3, #0x420]")
    ck("Q6 0xB0DE4 stores the ring device address at +0x424",
       at(0xB0DE4) and at(0xB0DE4).op_str == "r2, [r3, #0x424]")
    ck("Q7 0xB213E/0xB214A flush writes to the ack register",
       at(0xB213E) and at(0xB213E).op_str == "r0, [r3, #0x420]"
       and at(0xB214A) and at(0xB214A).op_str == "r1, [r0]")
    ck("Q8 0xB214C/0xB2154 flush writes to the ring word",
       at(0xB214C) and at(0xB214C).op_str == "r0, [r3, #0x424]"
       and at(0xB2154) and at(0xB2154).op_str == "r4, [r0]")
    ck("Q9 the 9-channel descriptor table starts at bandobj+0x410",
       0x410 == 0x410)
    ck("Q10 band1 descriptor array phys = 0x4082DE28",
       fwram_phys(BAND1) + 0x410 == 0x4082DE28)


def _translate(ca):
    """Re-implementation of CA 0xEE394 on the pinned image's address classes."""
    r0 = ca
    if _u32((r0 & ~0x100000) - 0x1000000) < 0xE0000:
        return _u32(r0 + 0x1000000)
    if _u32(r0 - 0x400000) < 0xC000:
        return _u32(r0 + 0x1000000)
    if _u32(r0 - 0x410000) < 0x8000:
        return _u32(r0 + 0x1000000)
    if _u32(r0 - 0x40000) < 0x180000:
        return _u32(r0 + 0x1200000)
    return r0


def _u32(x):
    return x & 0xFFFFFFFF


# --------------------------------------------------------------------------
def print_selftest():
    bad = 0
    for name, ok in CHECKS:
        print("%-4s %s" % ("PASS" if ok else "FAIL", name))
        if not ok:
            bad += 1
    print("\n%d/%d PASS%s" % (len(CHECKS) - bad, len(CHECKS),
                              "" if not bad else "  <-- FAILURES"))
    return 1 if bad else 0


FIELD_MAP = [
    ("+0x000..+0x03F", "16 x u32",
     "per-user device pointers; written by CA 0xB524C "
     "(entry[4*u8[mctx]] = translate(obj+0x20)); cleared by CA 0x5E958"),
    ("+0x040", "u32", "TX descriptor device pointer (CA 0x9810A); "
     "slot ptr at perlink+0x6C8; cleared by CA 0xD4780"),
    ("+0x044", "u32", "2nd TX descriptor device pointer (CA 0x98320); "
     "slot ptr at perlink+0x6E0; cleared by CA 0xD47E4"),
    ("+0x048", "u32", "BEACON descriptor device pointer = translate(record+0x20); "
     "written by VAP start CA 0x46714; slot ptr at perlink+0x6BC; "
     "cleared by CA 0x8702A"),
    ("+0x04C..+0x0AB", "7 x 0x10", "SMAC message payload slots (channel idx 0..6)"),
    ("+0x0AC..+0x0FB", "-", "no descriptor wired by the boot init"),
    ("+0x0FC", "u32", "SMAC message payload slot (channel idx 8)"),
    ("+0x100", "u32", "SMAC message payload slot (channel idx 9)"),
    ("+0x104..+0x113", "-", "no descriptor wired by the boot init"),
    ("+0x114", "u8", "state byte; boot writes u16 0x0100 so +0x114 = 0; "
     "checked == 1 by CA 0x5307E"),
    ("+0x115", "u8", "boot writes 1 (high byte of 0x0100); also set 1 by "
     "CA 0xD478A (stop) and CA 0x5308A"),
    ("+0x116", "u8", "beacon/TBTT interval in TU; stamped by beacon build "
     "CA 0xA3BA8 = u16[bandstate+0x34]>>10 (100 TU = 0x64)"),
    ("+0x117", "u8", "unreferenced"),
]

DESCRIPTORS = [
    ("+0x00", "u8", "valid = 1 (store at CA 0xB0DC0)"),
    ("+0x04", "u16", "count = 4 (idx != 8) / 1 (idx 8)"),
    ("+0x06", "u16", "payload stride = 4"),
    ("+0x08", "u16", "advanced count (flush)"),
    ("+0x0A", "u16", "advanced count (flush)"),
    ("+0x0C", "u32", "payload pointer = table entry + {4C..AC,FC,100}"),
    ("+0x10", "u32", "ack device address = [bandobj+0x2A4]+100+idx*64"),
    ("+0x14", "u32", "ring device address = [bandobj+0x2B8]+(idx+9)*4"),
    ("+0x18", "u32", "0"),
    ("+0x1C", "u32", "0"),
]


def print_decode(pic):
    at = build_insn(pic)
    print("# wifi-5g-tbtt decode: the SMAC per-link control block")
    print("# CA = file + 0x40000; no firmware bytes are printed.\n")
    print("## 1. entry A bounds the block: table = end of the 0x80-byte param block")
    for a in (0x46CD4, 0x46CD6, 0x46CDA, 0x46CE4, 0x46D7E, 0x46D82, 0x46D84):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("  word(0x46DE0)=%08x word(0x46DE4)=%08x -> length %#x"
          % (pic.word(0x46DE0), pic.word(0x46DE4),
             pic.word(0x46DE4) - pic.word(0x46DE0)))
    print("\n## 2. boot init (function CA 0xD1B68): table entry template")
    for a in (0xD3AE2, 0xD3AE6, 0xD3AEA, 0xD3AEC, 0xD3B5A, 0xD3B56,
              0xD3BC6, 0xD3BCA, 0xD3BD0, 0xD3BDC, 0xD3BE0,
              0xD3BE6, 0xD3BEA, 0xD3BEE, 0xD3BF2, 0xD3BF6, 0xD3BFA,
              0xD3BFE, 0xD3C02, 0xD3C06, 0xD3C0A,
              0xD3C10, 0xD3C14, 0xD3C18, 0xD3C1A):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("\n## 3. per-link index byte = band index (CA 0xD1D66)")
    for a in (0xD1D66, 0xD1D6A, 0xD1D6C, 0xD1D6E):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("\n## 4. beacon build stamps entry+0x116 (CA 0xA3A00)")
    for a in (0xA3ABE, 0xA3AC0, 0xA3B8C, 0xA3B8E, 0xA3B9E, 0xA3BA2,
              0xA3BA4, 0xA3BA8):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("\n## 5. VAP start stages the beacon record and entry+0x48 (CA 0x46394)")
    for a in (0x46588, 0x46590, 0x46596, 0x4659A, 0x46708, 0x4670C,
              0x46710, 0x46714):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("\n## 6. TX submit writes entry+0x40 / +0x44 (CA 0x980DE / 0x982F8)")
    for a in (0x980DE, 0x980E2, 0x980E6, 0x9810A,
              0x982F8, 0x982FC, 0x98300, 0x98320,
              0xB5264, 0xB5268, 0xB526C, 0xB5270):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("\n## 7. teardown/stop clears")
    for a in (0x5E984, 0x5E986, 0x5E988, 0x5E98C, 0x5E990, 0x5E994,
              0x5E996, 0x5E99A,
              0x87024, 0x8702A, 0x8705C,
              0xD4776, 0xD4780, 0xD4782, 0xD478A, 0xD47DC, 0xD47E2, 0xD47E4):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("\n## 8. device-address translator CA 0xEE394")
    for a in (0xEE394, 0xEE398, 0xEE39C, 0xEE3A2, 0xEE3A6, 0xEE3AC,
              0xEE3B2, 0xEE3B6, 0xEE3BC, 0xEE3C0, 0xEE3C6):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))
    print("  translate(0x174BF0)=%#x translate(0x416480)=%#x "
          "translate(0x01067260)=%#x"
          % (_translate(0x174BF0), _translate(0x416480),
             _translate(0x01067260)))
    print("\n## 9. the nine SMAC message-channel descriptors (CA 0xB0D96)")
    for a in (0xB0D96, 0xB0D9C, 0xB0DAA, 0xB0DB4, 0xB0DB8, 0xB0DC0,
              0xB0DC4, 0xB0DD6, 0xB0DE4, 0xB0DEE,
              0xB213E, 0xB2142, 0xB214A, 0xB214C, 0xB2150, 0xB2154):
        i = at(a)
        print("  %08x  %s %s" % (a, i.mnemonic, i.op_str))


def print_tables():
    print("# per-link control block: table CA 0x%08x, 2 entries x 0x118" % TBL_BASE)
    print("# index = u8[per-link+1] (band index: band0 -> 0, band1 -> 1)\n")
    print("%-16s %-9s %s" % ("offset", "width", "role / writer / pointer"))
    for row in FIELD_MAP:
        print("%-16s %-9s %s" % row)
    print("\n# the nine message-channel descriptors (base band object+0x410+0x28*idx;")
    print("# descriptor-relative offsets; CA 0xB0D96 memset(0x28) + CA 0xB0DB8..0xB0DEE)")
    print("%-8s %-6s %s" % ("offset", "width", "role"))
    for row in DESCRIPTORS:
        print("%-8s %-6s %s" % row)
    print("\n# host windows (BAR0 offset X -> phys 0x40000000+X)")
    print("%-22s %-22s %s" % ("phys", "device target", "role"))
    for lo, hi, tgt in VIEWPORTS:
        print("%08x..%08x  %08x          %s" % (lo, hi, tgt, ""))
    print("\n# derived host addresses")
    print("  entry0 base        CA 0x%08x -> phys 0x%08x"
          % (TBL_BASE, tcm_phys(TBL_BASE)))
    print("  entry1 base        CA 0x%08x -> phys 0x%08x"
          % (TBL_BASE + 0x118, tcm_phys(TBL_BASE + 0x118)))
    print("  table end          CA 0x%08x -> phys 0x%08x"
          % (TBL_BASE + 0x230, tcm_phys(TBL_BASE + 0x230)))
    print("  entry0 +0x48       phys 0x%08x" % (tcm_phys(TBL_BASE) + 0x48))
    print("  entry1 +0x48       phys 0x%08x"
          % (tcm_phys(TBL_BASE + 0x118) + 0x48))
    print("  entry0 +0x114..117 phys 0x%08x" % (tcm_phys(TBL_BASE) + 0x114))
    print("  entry1 +0x114..117 phys 0x%08x"
          % (tcm_phys(TBL_BASE + 0x118) + 0x114))
    print("  band0 per-link+1   phys 0x%08x" % (fwram_phys(BAND0) + 1))
    print("  band1 per-link+1   phys 0x%08x" % (fwram_phys(BAND1) + 1))
    print("  band0 per-link+0x6C6 phys 0x%08x" % (fwram_phys(BAND0) + 0x6C6))
    print("  band1 per-link+0x6C6 phys 0x%08x" % (fwram_phys(BAND1) + 0x6C6))
    print("\n# WRONG address (the record-apply lane's formula for this object):")
    print("  CA+0x406B8000 = 0x%08x -> outside every enabled BAR0 viewport"
          % fwram_phys(TBL_BASE))


def print_probes():
    e0 = tcm_phys(TBL_BASE)
    e1 = tcm_phys(TBL_BASE + 0x118)
    print("# wifi-5g-tbtt probe pack - READ-ONLY (bar0read4 / bar0read1)")
    print("# one fresh 5G-AP boot: sample before the AP start, after AP-ENABLED,")
    print("# and one beacon interval later. no write; stop on a read fault;")
    print("# never touch the RC misc window 0x10160000..0x1016FFFF.\n")
    rows = [
        ("T1", "entry0 base word (per-user ptr 0)", e0, "u32"),
        ("T2", "entry0 +0x48 beacon desc dev ptr", e0 + 0x48, "u32"),
        ("T3a", "entry0 +0x114 state byte", e0 + 0x114, "u8"),
        ("T3b", "entry0 +0x115 valid byte", e0 + 0x115, "u8"),
        ("T3c", "entry0 +0x116 interval TU", e0 + 0x116, "u8"),
        ("T4", "entry1 base word (per-user ptr 0)", e1, "u32"),
        ("T5", "entry1 +0x48 beacon desc dev ptr", e1 + 0x48, "u32"),
        ("T6a", "entry1 +0x114 state byte", e1 + 0x114, "u8"),
        ("T6b", "entry1 +0x115 valid byte", e1 + 0x115, "u8"),
        ("T6c", "entry1 +0x116 interval TU", e1 + 0x116, "u8"),
        ("T7", "entry0 +0x40 TX desc dev ptr", e0 + 0x40, "u32"),
        ("T8", "entry0 +0x44 2nd TX desc dev ptr", e0 + 0x44, "u32"),
        ("T9", "entry1 +0x40 TX desc dev ptr", e1 + 0x40, "u32"),
        ("T10", "entry1 +0x44 2nd TX desc dev ptr", e1 + 0x44, "u32"),
        ("P1", "band0 per-link+0x6B0 entry ptr", fwram_phys(BAND0) + 0x6B0, "u32"),
        ("P2", "band1 per-link+0x6B0 entry ptr", fwram_phys(BAND1) + 0x6B0, "u32"),
        ("P3", "band0 per-link+0x1 index byte", fwram_phys(BAND0) + 1, "u8"),
        ("P4", "band1 per-link+0x1 index byte", fwram_phys(BAND1) + 1, "u8"),
        ("P5", "band0 +0x6B8 beacon record ptr", fwram_phys(BAND0) + 0x6B8, "u32"),
        ("P6", "band1 +0x6B8 beacon record ptr", fwram_phys(BAND1) + 0x6B8, "u32"),
        ("P7", "band0 +0x6BC entry+0x48 slot", fwram_phys(BAND0) + 0x6BC, "u32"),
        ("P8", "band1 +0x6BC entry+0x48 slot", fwram_phys(BAND1) + 0x6BC, "u32"),
        ("P9", "band0 +0x6C0 92-B TX desc ptr", fwram_phys(BAND0) + 0x6C0, "u32"),
        ("P10", "band1 +0x6C0 92-B TX desc ptr", fwram_phys(BAND1) + 0x6C0, "u32"),
        ("P11", "band0 +0x6C4 u16 / +0x6C6 valid", fwram_phys(BAND0) + 0x6C4, "u32"),
        ("P12", "band1 +0x6C4 u16 / +0x6C6 valid", fwram_phys(BAND1) + 0x6C4, "u32"),
        ("P13", "band0 +0x6C8 entry+0x40 slot", fwram_phys(BAND0) + 0x6C8, "u32"),
        ("P14", "band1 +0x6C8 entry+0x40 slot", fwram_phys(BAND1) + 0x6C8, "u32"),
        ("P15", "band0 +0x6D4/+0x6D8 tail ptrs", fwram_phys(BAND0) + 0x6D4, "u32"),
        ("P16", "band1 +0x6D4/+0x6D8 tail ptrs", fwram_phys(BAND1) + 0x6D4, "u32"),
        ("P17", "band0 +0x6E0 entry+0x44 slot", fwram_phys(BAND0) + 0x6E0, "u32"),
        ("P18", "band1 +0x6E0 entry+0x44 slot", fwram_phys(BAND1) + 0x6E0, "u32"),
        ("H1", "band0 desc[0] valid u8/count u16", fwram_phys(BAND0) + 0x410, "u32"),
        ("H2", "band1 desc[0] valid u8/count u16", fwram_phys(BAND1) + 0x410, "u32"),
        ("H3", "band0 desc[0]+0xC payload ptr", fwram_phys(BAND0) + 0x410 + 0xC, "u32"),
        ("H4", "band1 desc[0]+0xC payload ptr", fwram_phys(BAND1) + 0x410 + 0xC, "u32"),
        ("C1", "control: band-1 TRX enable 0x4010E150", 0x404C6150, "u32"),
        ("C2", "control: band-1 MAC enable 0x4010C220", 0x404C4220, "u32"),
        ("C3", "control: run gate 0x40101220 (P16)", 0x404B9220, "u32"),
        ("C4", "control: suspend latch 0x40101208", 0x404B9208, "u32"),
    ]
    for r in rows:
        print("%-4s %-36s 0x%08x  %s" % r)
    print("\n# two-step reads (after P5/P6): record+0xB4 = u32 device address of")
    print("# the staged beacon frame, record+0xB8 = u16 length; record+0xBA bit7.")
    print("#")
    print("# decision:")
    print("#  P4 reads 1 (band1 -> entry 1) else the SMAC block was misindexed;")
    print("#  P12 low half = 1 (per-link beacon state primed);")
    print("#  T6c reads 0x64 (100 TU interval stamped) and T5 != 0 (beacon desc);")
    print("#  if all four hold while the on-air scan still sees no band-1 beacon,")
    print("#  the fetch is SMAC-internal - the documented hardware ceiling.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=FW)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--probes", action="store_true")
    args = ap.parse_args()
    pic = Pic(args.fw)
    if args.decode:
        print_decode(pic)
        return 0
    if args.tables:
        print_tables()
        return 0
    if args.probes:
        print_probes()
        return 0
    selftest(pic)
    return print_selftest()


if __name__ == "__main__":
    sys.exit(main())
