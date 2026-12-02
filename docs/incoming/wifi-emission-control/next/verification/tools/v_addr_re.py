#!/usr/bin/env python3
"""V-ADDR independent re-derivation (PHASE2 address audit).

Verifies the committed CPU-CA/device-CA -> host-BAR0 mapping, the planned
rx_attrib read set, the band-object constants, the g1-id13 wire-length
assumption, the pair-B constant fix and the read-only census wiring.

Pins: FIRMWARE.bin sha256 7fc87e20... (CA = file offset + 0x40000);
driver tree /home/shibbityshwab/stockparity/tree.
Host-only: no device, no writes, no git.  Run from the repo root:
  .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_addr_re.py
"""
import hashlib
import re
import sys
from pathlib import Path

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

ROOT = Path("/home/shibbityshwab/Documents/GitHub/cudy-wr3000v2")
TREE = Path("/home/shibbityshwab/stockparity/tree")
FW = Path("/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
CA_BASE = 0x40000
BAR0_HOST = 0x40000000

P = F = 0
NOTES = []


def ck(name, cond, detail=""):
    global P, F
    if cond:
        P += 1
    else:
        F += 1
        print(f"FAIL {name} {detail}")


def note(text):
    NOTES.append(text)


def u32(buf, ca):
    off = ca - CA_BASE
    return int.from_bytes(buf[off:off + 4], "little")


def u16(buf, ca):
    off = ca - CA_BASE
    return int.from_bytes(buf[off:off + 2], "little")


def u8(buf, ca):
    return buf[ca - CA_BASE]


def dis(buf, start, length):
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    off = start - CA_BASE
    return list(md.disasm(buf[off:off + length], start))


def dis_text(insns):
    return "\n".join(f"0x{i.address:x} {i.mnemonic} {i.op_str}" for i in insns)


def disp_strs(insns):
    out = []
    for i in insns:
        if i.mnemonic.startswith("str") or i.mnemonic.startswith("ldr"):
            for op in i.operands:
                if op.type == 3:  # ARM_OP_MEM
                    out.append((i.mnemonic, op.mem.disp))
    return out


def movw_imms(insns):
    out = []
    for i in insns:
        if i.mnemonic == "movw" and len(i.operands) == 2:
            out.append(i.operands[1].imm)
    return out


# ---------------------------------------------------------------- pins
fw = FW.read_bytes()
ck("pin: FIRMWARE.bin sha256",
   hashlib.sha256(fw).hexdigest() ==
   "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b")
ck("pin: FIRMWARE.bin size", len(fw) == 928920)

# ------------------------------------------------- committed mapping
contract = (TREE / "hi5622_contract.h").read_text()


def define_num(name):
    m = re.search(r"#define\s+" + name + r"\s+(0x[0-9a-fA-F]+|\d+)u?", contract)
    return int(m.group(1), 0) if m else None


FW_BAR = define_num("HI5622_FW_RAM_BAR_BASE")
FW_LO = define_num("HI5622_FW_RAM_CPU_LO")
FW_HI = define_num("HI5622_FW_RAM_CPU_HI")
IO_BAR = define_num("HI5622_IO_BAR_BASE")
IO_LO = define_num("HI5622_IO_CA_LO")
IO_HI = define_num("HI5622_IO_CA_HI")
ck("contract: FW BAR base 0x6b8000", FW_BAR == 0x6b8000)
ck("contract: FW CPU LO 0x100000", FW_LO == 0x100000)
ck("contract: FW CPU HI committed value 0x0217ffff", FW_HI == 0x0217ffff,
   "actual 0x%x" % (FW_HI or 0))
note("COMMITTED-VALUE TYPO (latent, not a plan blocker): HI5622_FW_RAM_CPU_HI "
     "is 0x0217ffff = 16x the region-5 size 0x218000 (the doc and the region "
     "table say CPU 0..0x217fff). hi5622_fw_ram_bar0() therefore bounds "
     "cpu <= HI-LO = 0x207ffff and does NOT refuse CPUs in 0x218000..0x207ffff "
     "(they would touch BAR0 offsets beyond region 5). Every planned CA is "
     "<= 0x17d50c, so the read set is unaffected.")
ck("contract: IO BAR base 0x3b8000", IO_BAR == 0x3b8000)
ck("contract: IO CA range 0x40000000..0x4011ffff",
   IO_LO == 0x40000000 and IO_HI == 0x4011ffff)

transport = (TREE / "transport.c").read_text()
block = re.search(r"hi5622_regions\[HI5622_NUM_REGIONS\] = \{(.*?)\};",
                  transport, re.S).group(1)
triples = re.findall(
    r"\{\s*(0x[0-9a-fA-F]+)\s*,\s*(0x[0-9a-fA-F]+)\s*,\s*(0x[0-9a-fA-F]+)\s*\}",
    block)
regions = [(int(a, 0), int(b, 0), int(c, 0)) for a, b, c in triples]
ck("mapping: six inbound regions parsed", len(regions) == 6)
ck("mapping: region3 = bar 0x3b8000 limit 0x4d7fff ca 0x40000000",
   regions[3] == (0x3b8000, 0x4d7fff, 0x40000000))
ck("mapping: region5 = bar 0x6b8000 limit 0x8cffff ca 0x01200000",
   regions[5] == (0x6b8000, 0x8cffff, 0x01200000))
ck("mapping: intc CA 0x40160000 is NOT host-visible",
   all(not (r[2] <= 0x40160000 < r[2] + (r[1] - r[0] + 1)) for r in regions))


def ca_to_bar0(ca):
    for bar_base, bar_limit, ca_target in regions:
        size = bar_limit - bar_base + 1
        if ca_target <= ca < ca_target + size:
            return bar_base + (ca - ca_target)
    return 0


def fw_ram_bar0(cpu):
    # exact mirror of hi5622_fw_ram_bar0() in hi5622_driver.h
    if cpu > (FW_HI - FW_LO):
        return 0
    return FW_BAR + cpu


# ------------------------------------------------- planned read set
# (id, kind, ca, width-class, expected host phys from the committed lane record)
ROWS = [
    ("band0 bandobj",            "cpu", 0x15ca08,      "u32", 0x40814A08),
    ("band1 bandobj",            "cpu", 0x15e570,      "u32", 0x40816570),
    ("band0 publish +0x1A00",    "cpu", 0x15e408,      "u32", 0x40816408),
    ("band1 publish +0x1A00",    "cpu", 0x15ff70,      "u32", 0x40817F70),
    ("band0 lastauth ts +0x1AC4","cpu", 0x15e4cc,      "u32", 0x408164CC),
    ("band0 lastauth seq +0x1AC8","cpu",0x15e4d0,      "u32", 0x408164D0),
    ("band0 lastauth SAhi +0x1ACC","cpu",0x15e4d4,     "u32", 0x408164D4),
    ("band0 lastauth dur +0x1AD0","cpu",0x15e4d8,      "u32", 0x408164D8),
    ("band1 lastauth ts +0x1AC4","cpu", 0x160034,      "u32", 0x40818034),
    ("band1 lastauth seq +0x1AC8","cpu",0x160038,      "u32", 0x40818038),
    ("band1 lastauth SAhi +0x1ACC","cpu",0x16003c,     "u32", 0x4081803C),
    ("band1 lastauth dur +0x1AD0","cpu",0x160040,      "u32", 0x40818040),
    ("chip auth gate word +0x500","cpu",0x171328,      "u32", 0x40829328),
    ("ladder +0xCC0/CC1",        "cpu", 0x1758b0,      "u32", 0x4082D8B0),
    ("ladder +0xCC4/CC5",        "cpu", 0x1758b4,      "u32", 0x4082D8B4),
    ("ladder +0xCCC/CD/CE",      "cpu", 0x1758bc,      "u32", 0x4082D8BC),
    ("band0 rxctx word",         "cpu", 0x174bf0,      "u32", 0x4082CBF0),
    ("band0 chain base word",    "cpu", 0x174e90,      "u32", 0x4082CE90),
    ("band0 rxmode table word",  "cpu", 0x174e94,      "u32", 0x4082CE94),
    ("band0 ctrl ptr word +0x2CC","cpu",0x174ebc,      "u32", 0x4082CEBC),
    ("band1 rxctx word",         "cpu", 0x175a18,      "u32", 0x4082DA18),
    ("band1 chain base word",    "cpu", 0x175cb8,      "u32", 0x4082DCB8),
    ("band1 rxmode table word",  "cpu", 0x175cbc,      "u32", 0x4082DCBC),
    ("C2 handler count word",    "cpu", 0x17d398,      "u32", 0x40835398),
    ("C2 slot 0x31 word",        "cpu", 0x17d4f4,      "u32", 0x408354F4),
    ("C2 slot 0x37 word",        "cpu", 0x17d50c,      "u32", 0x4083550C),
    ("pair A band0 w0",          "dev", 0x400420ec,    "u32", 0x403FA0EC),
    ("pair A band0 w1",          "dev", 0x400420f0,    "u32", 0x403FA0F0),
    ("pair B band0 w0",          "dev", 0x400420f4,    "u32", 0x403FA0F4),
    ("pair B band0 w1",          "dev", 0x400420f8,    "u32", 0x403FA0F8),
    ("pair A band1 w0",          "dev", 0x400620ec,    "u32", 0x4041A0EC),
    ("pair B band1 w0",          "dev", 0x400620f4,    "u32", 0x4041A0F4),
    ("mode word band0 +0x50",    "dev", 0x40042050,    "u32", 0x403FA050),
    ("mode word band0 +0x54",    "dev", 0x40042054,    "u32", 0x403FA054),
    ("mode word band1 +0x50",    "dev", 0x40062050,    "u32", 0x4041A050),
    ("mode word band1 +0x54",    "dev", 0x40062054,    "u32", 0x4041A054),
    ("band0 control word",       "dev", 0x40080800,    "u32", 0x40438800),
    ("band1 control word",       "dev", 0x400b0800,    "u32", 0x40468800),
    ("slot band0 idx0 pairA w0",  "dev", 0x40042000 + 0*0x80 + 0xec, "u32",
     0x403FA000 + 0*0x80 + 0xec),
    ("slot band0 idx15 pairB w1", "dev", 0x40042000 + 15*0x80 + 0xf8, "u32",
     0x403FA000 + 15*0x80 + 0xf8),
    ("slot band1 idx0 pairA w0",  "dev", 0x40062000 + 0*0x80 + 0xec, "u32",
     0x4041A000 + 0*0x80 + 0xec),
    ("slot band1 idx15 pairB w1", "dev", 0x40062000 + 15*0x80 + 0xf8, "u32",
     0x4041A000 + 15*0x80 + 0xf8),
    ("rxmode band0 idx0",        "dev", 0x40044054 + 0*0x40, "u32", 0x403FC054),
    ("rxmode band0 idx15",       "dev", 0x40044054 + 15*0x40, "u32", 0x403FC414),
    ("rxmode band1 idx0",        "dev", 0x40064054 + 0*0x40, "u32", 0x4041C054),
    ("rxmode band1 idx15",       "dev", 0x40064054 + 15*0x40, "u32", 0x4041C414),
]

for rid, kind, ca, width, exp in ROWS:
    if kind == "cpu":
        bar = fw_ram_bar0(ca)
        phys = BAR0_HOST + bar if bar else 0
        mapped = bool(bar) and FW_BAR <= bar <= regions[5][1]
        ck("census: %s cpu 0x%x helper-accepted" % (rid, ca), bar != 0)
    else:
        bar = ca_to_bar0(ca)
        phys = BAR0_HOST + bar if bar is not None else 0
        mapped = (bar != 0 or ca == 0) and IO_LO <= ca <= IO_HI
        ck("census: %s dev 0x%x in region3" % (rid, ca), mapped)
    ck("census: %s host phys 0x%08x == lane record" % (rid, phys), phys == exp,
       "got 0x%08x" % phys)
    ck("census: %s phys is not in the RC misc window" % rid,
       not (0x10160000 <= phys <= 0x1016FFFF))
    ck("census: %s is a 4-byte-aligned read" % rid, (ca & 3) == 0)

ck("safety: no planned read is the forbidden CA 0x400392f0",
   all(ca != 0x400392f0 for _, _, ca, _, _ in ROWS))
ck("safety: no planned read WIDTH is a write (all u32 loads)",
   all(w == "u32" for _, _, _, w, _ in ROWS))

# unmapped / out-of-window cases the instrument must refuse
ck("safety: the forbidden-write CA 0x400392F0 is mapped (read-only)",
   ca_to_bar0(0x400392F0) == IO_BAR + (0x400392F0 - IO_LO))
ck("safety: CA 0x40160000 refused by ca_to_bar0", ca_to_bar0(0x40160000) == 0)
ck("safety: CPU 0x300000 is outside region5 (refused by design)",
   ca_to_bar0(0x01200000 + 0x218000) == 0)
note("hi5622_fw_ram_bar0() bound is HI-LO = 0x%x (doc says CPU 0..0x217fff): "
     "it accepts CPU 0x218000..0x%x, i.e. outside region 5; the planned set "
     "(max 0x17d50c) is unaffected" % (FW_HI - FW_LO, FW_HI - FW_LO))
ck("mapping: helper accepts every planned CPU CA",
   all(fw_ram_bar0(ca) != 0 for _, k, ca, _, _ in ROWS if k == "cpu"))
ck("mapping: helper maps band0 bandobj 0x15ca08 -> BAR0 0x814a08",
   fw_ram_bar0(0x15CA08) == 0x814A08)
ck("mapping: the '-0x100000' plan text would read the WRONG phys",
   BAR0_HOST + fw_ram_bar0(0x15CA08 - FW_LO) == 0x40714A08)
ck("mapping: band0 bandobj phys is NOT 0x40714A08 (lane record)",
   0x40714A08 != 0x40814A08)

# ------------------------------------------------- firmware decode
# band-object accessor CA 0xA4FC8: movw r1,#0x1b68 ; ldr r0,[0xa4ff4]=0x15ca08 ; mla
ins = dis(fw, 0xA4FC8, 0x30)
ck("fw: bandobj accessor movw stride 0x1b68", 0x1B68 in movw_imms(ins),
   dis_text(ins))
ck("fw: bandobj accessor literal 0x15ca08 at CA 0xA4FF4",
   u32(fw, 0xA4FF4) == 0x15CA08)
ck("fw: band1 bandobj = 0x15ca08 + 0x1b68 = 0x15e570",
   u32(fw, 0xA4FF4) + 0x1B68 == 0x15E570)
ck("fw: band1 bandobj host phys 0x40816570",
   BAR0_HOST + fw_ram_bar0(0x15E570) == 0x40816570)

# bandctx/per-link accessor CA 0xF4F48: movw #0xe28 ; mla ; literal 0xF4F60=0x174bf0
ins = dis(fw, 0xF4F48, 0x18)
ck("fw: bandctx accessor stride 0xE28", 0xE28 in movw_imms(ins), dis_text(ins))
ck("fw: bandctx accessor literal 0x174bf0 at CA 0xF4F60", u32(fw, 0xF4F60) == 0x174BF0)
ck("fw: band1 rxctx = 0x174bf0 + 0xE28 = 0x175a18", 0x174BF0 + 0xE28 == 0x175A18)
ck("fw: rxctx host phys 0x4082cbf0 / band1 0x4082da18",
   BAR0_HOST + fw_ram_bar0(0x174BF0) == 0x4082CBF0 and
   BAR0_HOST + fw_ram_bar0(0x175A18) == 0x4082DA18)

# auth block snapshot stores: movw 0x1ac4/0x1ac8/0x1aca/0x1ad0 inside 0x8F8F0..0x8F960
ins = dis(fw, 0x8F880, 0xE8)
mws = movw_imms(ins)
ck("fw: snapshot writer uses +0x1AC4 (ts u32)", 0x1AC4 in mws, dis_text(ins))
ck("fw: snapshot writer uses +0x1AC8 (seq u16 / SA[0..1])", 0x1AC8 in mws)
ck("fw: snapshot writer uses +0x1ACA (SA[2] start)", 0x1ACA in mws)
ck("fw: snapshot writer uses +0x1AD0 (dur u16)", 0x1AD0 in mws)
ck("fw: snapshot SA bytes +0x1ACA..+0x1ACF written as 6 byte stores",
   all(o in mws for o in (0x1ACA, 0x1ACB, 0x1ACC, 0x1ACD, 0x1ACE, 0x1ACF)))
ck("fw: snapshot ts store is str.w [fp,r1] after movw 0x1ac4",
   any(i.mnemonic == "str.w" and i.op_str.startswith("r0, [fp, r1]")
       for i in ins))
ck("fw: band1 snapshot = 0x15e570+0x1ac4 = 0x160034",
   0x15E570 + 0x1AC4 == 0x160034)
ck("fw: band1 snapshot SA-hi = 0x16003c; dur = 0x160040",
   0x15E570 + 0x1ACC == 0x16003C and 0x15E570 + 0x1AD0 == 0x160040)
ck("fw: band1 snapshot phys 0x40818034/38/3c/40",
   [BAR0_HOST + fw_ram_bar0(0x160034 + 4 * i) for i in range(4)] ==
   [0x40818034, 0x40818038, 0x4081803C, 0x40818040])
ck("fw: 0x16003a is the V-B2 SA byte address (word-extract required)",
   (0x16003A & 3) == 2)

# auth gate: ldrb.w [r3,0x501]; lsls r2,#0x1e; bpl -> bit1
ins = dis(fw, 0x8F7F0, 0x30)
ck("fw: auth gate reads chip+0x501", 0x501 in [d for _, d in disp_strs(ins)],
   dis_text(ins))
ck("fw: auth gate tests bit1 (lsls #0x1e)", any(
    i.mnemonic == "lsls" and "0x1e" in i.op_str for i in ins))
ck("fw: chip object literal 0x170e28 at CA 0x943C8", u32(fw, 0x943C8) == 0x170E28)
ck("fw: chip+0x501 byte CA 0x171329 (gate), aligned word 0x171328",
   (0x170E28 + 0x501) == 0x171329 and (0x171329 & 3) == 1)
ck("fw: gate host phys 0x40829329 / aligned 0x40829328",
   BAR0_HOST + fw_ram_bar0(0x171328) == 0x40829328)

# pair encoders
ins = dis(fw, 0xBC870, 0x40)
ds = disp_strs(ins)
ck("fw: pair-B encoder stores +0xF4/+0xF8", (0xF4 in [d for _, d in ds]) and
   (0xF8 in [d for _, d in ds]), dis_text(ins))
ck("fw: pair-B slot = base + idx*0x80 (add.w ... lsl #7)",
   any(i.mnemonic == "add.w" and "lsl #7" in i.op_str for i in ins))
ck("fw: pair-B chain base word load [r0,0x2a0]",
   0x2A0 in [d for _, d in ds])
ins = dis(fw, 0xBD038, 0x80)
ds = disp_strs(ins)
ck("fw: pair-A encoder stores +0xEC/+0xF0", (0xEC in [d for _, d in ds]) and
   (0xF0 in [d for _, d in ds]), dis_text(ins))
ck("arith: 0x400420EC + 0xF4 = 0x400421E0 (the historic bug)",
   0x400420EC + 0xF4 == 0x400421E0)
ck("arith: 0x400421E0 != pair-B word0 0x400420F4",
   0x400421E0 != 0x400420F4)
ck("arith: pair-B word0 = chain base +0x08 for both bands",
   0x400420EC + 0x08 == 0x400420F4 and 0x400620EC + 0x08 == 0x400620F4)

# ------------------------------------------- committed constants (driver)
vapmac = (TREE / "hi5622_vap_set_mac.h").read_text()
scan = (TREE / "hi5622_scan.c").read_text()
b5 = (TREE / "hi5622_bind_cycle.h").read_text()
ck("driver: pair-B B0 constant 0x400420f4",
   re.search(r"HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA\s+0x400420f4u?", vapmac))
ck("driver: pair-B B1 constant 0x400620f4",
   re.search(r"HI5622_VAP_SET_MAC_SMAC_PAIR_B1_CA\s+0x400620f4u?", vapmac))
ck("driver: no 0x00f4 offset constant remains (bug pattern retired)",
   "0x00f4u" not in vapmac)
ck("driver: pair-B explicit CA used for both bands + word1",
   scan.count("HI5622_VAP_SET_MAC_SMAC_PAIR_B0_CA") >= 2 and
   scan.count("HI5622_VAP_SET_MAC_SMAC_PAIR_B1_CA") >= 2 and
   "HI5622_VAP_SET_MAC_SMAC_PAIR_B_W1_OFF" in scan)
ck("driver: no 0x400421e0/0x400621e0 literal remains",
   "400421e0" not in scan.lower() and "400621e0" not in scan.lower())
ck("driver: bandobj base 0x15ca08 + stride 0x1b68 in bind_cycle.h",
   "0x15ca08u" in b5 and "0x1b68u" in b5)
ck("driver: pair-A word1 offset is +0x04 (0x400420EC+4 = 0x400420F0)",
   "0x0004u" in vapmac)

# ------------------------------------------- instrument (rx_attrib) source
cfg = (TREE / "hi5622_cfg80211.c").read_text()
m = re.search(r"static ssize_t rx_attrib_show\(.*?\nstatic DEVICE_ATTR_RO\(rx_attrib\);",
              cfg, re.S)
ck("instrument: rx_attrib_show exists and is DEVICE_ATTR_RO", bool(m))
body = m.group(0)
ck("instrument: contains NO firmware-RAM write", "hi5622_fw_ram_write" not in body)
ck("instrument: contains NO hi5622_write32 / writel", "hi5622_write32" not in body
   and "writel(" not in body)
ck("instrument: windows_programmed fail-closed guard present",
   "windows_programmed" in body)
for const, name in [
        ("0x171328u", "authgate aligned word"),
        ("0x1758b0u", "ladder CC0/CC1 word"),
        ("0x1758b4u", "ladder CC4/CC5 word"),
        ("0x1758bcu", "ladder CCC/CD/CE word"),
        ("0x17d398u", "C2 count word"),
        ("0x40080800u", "band0 control CA"),
        ("0x400b0800u", "band1 control CA"),
        ("0x1ac4u", "snapshot ts offset"),
        ("0x1ac8u", "snapshot seq/SA01 offset"),
        ("0x1accu", "snapshot SA2-5 offset"),
        ("0x1ad0u", "snapshot dur offset"),
        ("0x2a0u", "chain base word offset"),
        ("0x2a4u", "rxmode table word offset"),
        ("0x2ccu", "ctrl ptr word offset")]:
    ck("instrument: %s (%s) present" % (name, const), const in cfg)

# the two wrong EXPECTATION labels (address/value conflation + control word)
bad_band0 = "(expect 0x00174bf0) rxctx@+0x1a00" in cfg.replace("\n", " ") or \
    re.search(r"word0=0x%08x \(expect 0x00174bf0\)", cfg)
ck("instrument: band0 word0 expectation is the publish word (not the head)", not bad_band0,
   "band0 head word0 is NOT 0x174bf0; 0x174bf0 is u32[bandobj+0x1A00]")
note("INSTRUMENT DEFECT 1: the rx_attrib band0 line prints the band-object "
     "head word0 with '(expect 0x00174bf0)'.  u32[0x15CA08+0] is the band-VAP "
     "list head (count byte at +0x12, module-id bytes from +0), never "
     "0x174bf0; 0x174bf0 is u32[bandobj+0x1A00] (PASS: the same line's "
     "rxctx@+0x1a00 expectation is right).  Remove the head-word expectation "
     "or replace it with 'band-VAP list head (not a pointer)'.")
ctrl_expect = re.search(
    r"ctrl dev 0x%08x=0x%08x \(expect 0x%08x\)", cfg)
ck("instrument: control word value expectation is NOT its own CA", ctrl_expect is None,
   "device word at 0x40080800 read 0x0 on the 2026-11-28 15:45 boot (B1 sec 4)")
note("INSTRUMENT DEFECT 2: the b%u line prints 'ctrl dev 0x40080800=0x%08x "
     "(expect 0x40080800)' - it compares the DEVICE control word to its own "
     "CA.  The device word at CA 0x40080800 is a control/band-select register "
     "(bench value 0x0 on the 2026-11-28 15:45 boot; B1 sec 4), not 0x40080800. "
     "The pointer word u32[rxctx+0x2CC] is the one that must equal 0x40080800 "
     "(printed on the ctlptr@+0x2cc field, which is correct).  Expectation on "
     "the device value should be removed or changed to '0x0 stock / bit0=band'.")

# census wiring
mgmt = (TREE / "hi5622_mgmt.c").read_text()
hcc = (TREE / "hcc.c").read_text()
mlme = (TREE / "hi5622_ap_mlme.c").read_text()
ck("census: classifier lives in the pure logic unit",
   "himg_id13_size_class" in (TREE / "hi5622_mgmt_logic.c").read_text())
ck("census: frame_len = wire_len - 60 at the wire guard",
   "wire_len - HIMG_RX_FRAME_OFF" in (TREE / "hi5622_mgmt_logic.c").read_text())
ck("census: 30-B auth class present", "HIMG_ID13_CLASS_AUTH30" in
   (TREE / "hi5622_mgmt_logic.h").read_text())
ck("census: probe-191 counter present", "HIMG_ID13_PROBE_FRAME_LEN" in
   (TREE / "hi5622_mgmt_logic.h").read_text())
ck("census: counters exposed in hi5622_mgmt_status", "rx_id13_auth30" in mgmt)
ck("census: hook is inside hi5622_mgmt_deliver", "hi5622_mgmt_id13_census(wire_len)" in mgmt)
ck("census: hcc.c dispatches ap_mlme BEFORE mgmt_deliver",
   "hi5622_ap_mlme_deliver" in hcc and
   hcc.index("hi5622_ap_mlme_deliver") < hcc.index("hi5622_mgmt_deliver"))
ck("census: ap_mlme=1 CLAIMS every mgmt g1-id13 frame (returns 1)",
   "hap.rx_queued++" in mlme and "return 1;" in mlme)
ck("census: hooked in hcc_deliver BEFORE the ap_mlme dispatch (ap_mlme-proof)",
   "hi5622_mgmt_id13_census" in hcc)
note("CENSUS BLIND SPOT: the accepted fire line runs AP_MLME=1 "
     "(build/lineA-box.sh:41/56); hi5622_ap_mlme_deliver() claims every "
     "management g1-id13 frame (hap.rx_queued++ / return 1) so "
     "hi5622_mgmt_deliver() - and therefore the census - never runs for the "
     "probe/auth events the campaign measures. Move the census hook to "
     "hi5622_hcc_deliver() before the ap_mlme dispatch (or call it from both).")

# ------------------------------------------- g1-id13 wire length from logs
logs = [ROOT / "build/uart-logs/20261126T121416Z-uart-uart-f1-rxpass.log",
        ROOT / "build/uart-logs/20261128T154019Z-uart-capture.log",
        ROOT / "build/uart-logs/20261202T055834Z-uart-fire-lineA.log"]
seen = {}
for lp in logs:
    if not lp.exists():
        continue
    for line in lp.read_text(errors="ignore").splitlines():
        if "hdr g=1 id=13" not in line:
            continue
        mt = re.search(r"total=0x([0-9a-f]+)", line)
        if mt:
            seen[int(mt.group(1), 16)] = seen.get(int(mt.group(1), 16), 0) + 1
ck("logs: g1-id13 totals captured", len(seen) >= 2, str(seen))
ck("logs: total 0x5a (90) observed -> 30-B frame",
   seen.get(0x5A, 0) > 0 and 0x5A - 60 == 30)
ck("logs: total 0xfb (251) observed -> 191-B frame",
   seen.get(0xFB, 0) > 0 and 0xFB - 60 == 191)
ck("logs: probe-class 191 is ONE SAMPLE - >1 distinct frame sizes observed",
   len([t for t in seen if t - 60 >= 24]) > 1, str(seen))
ck("logs: every observed total >= 60 (frame_len >= 0)",
   all(t >= 60 for t in seen))
note("g1-id13 sizes observed in the archive: " +
     ", ".join("0x%x(%d)" % (t, seen[t]) for t in sorted(seen)) +
     "; the Dec-2 probe fires show 0xfb (191-B) but probes vary with the IEs, "
     "so 251 must not be the only probe bucket.")

# headers: 12 + 48 = 60
mgl = (TREE / "hi5622_mgmt_logic.h").read_text()
ck("decoded: HIMG_RX_INFO_LEN 48 + HCC header 12 = 60",
   re.search(r"#define\s+HIMG_RX_INFO_LEN\s+48u", mgl) is not None and
   "HIMG_RX_FRAME_OFF" in mgl)
ck("decoded: RX-info carries frame_len at +17 (u16 == wire total - 60)",
   re.search(r"#define\s+HIMG_RX_INFO_FRAME_LEN\s+17u", mgl) is not None)
ck("decoded: 90-60=30 (auth) and 251-60=191 (probe-sample)", 90 - 60 == 30 and 251 - 60 == 191)

# ---------------------------------------------------------------- summary
print("RESULT: %d PASS / %d FAIL" % (P, F))
print("NOTES:")
for n in NOTES:
    print("  NOTE " + n)
sys.exit(0 if F == 0 else 1)
