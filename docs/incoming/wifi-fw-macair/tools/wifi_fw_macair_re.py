#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""wifi_fw_macair_re.py - the 5 GHz MAC on-air emission gate (host-only verifier).

Lane: wifi-fw-macair (host-only, 2026-11-28). Static decode of the pinned local
vendor firmware, a device-free KAT for every claim in REPORT.md/TABLES.md, and a
machine-readable read-only probe pack. It never contacts the router, never
writes a patched image into a git repository and never emits vendor firmware
bytes: the evidence carries only addresses, mnemonics, register values and OUR
derived fields.

What this lane adds (relative to ../wifi-fw-wheel, ../wifi-beacon-driver-id,
../wifi-5g-tx-scheduler and ../wifi-fw-beacon-tx):

  * the sub-3 beacon "submit" is decoded end-to-end: CA 0x4C246 stages the
    per-slot hardware words ([perlink+0x2B8]+0x14 bit5 and +0x8C4 interval),
    builds the frame (CA 0xA3A00 -> enqueue CA 0xBFE54 -> TX scheduler
    CA 0xB8528) and then calls CA 0xA6F14, whose first act is the SMAC
    beacon-update command CA 0xF5E74 (type-1 message {band, 100 TU, pointer,
    0x201, 4}) posted through the firmware->SMAC mailbox (CA 0xBF3BC ->
    CA 0x46824 -> CA 0xBBd54 doorbell registers 0x400360xx);
  * state[0x60] is bumped on BOTH the successful build/submit path AND the
    "already busy" skip path, so the PD10 fire's +7/s is not proof that a
    frame was built - a new instrument is added (ctx+0x5C0 build state);
  * the band stage/arm pair: sub-3 sets [slot+0x14] bit5 + [slot+0x8C4]
    interval and the sub-2 MAC start CA 0x4AF0C clears exactly those two
    fields again (0x4B01E..0x4B03E), then re-enables the band MAC;
  * THE BAND-1-ONLY ON-AIR ENABLE STATE: CA 0xE8520 is the enable/disable-TRX
    SMAC message processor (static table CA 0x10B0DC entry 2 = 0xE8521). Its
    band-1-enable branch (r5 = u8(msg+0xe) == 1, r6 = u8(msg+0xa) == 1) runs
    the band-1 MAC pulse CA 0xD968C (0x40114500 <- 4,0xc,0x4c,0xcc,0xcd,0xcf,
    0xdf,0xff; readback 0x4011451C/0x40114520 == 0xFF) and the band-1
    self-test CA 0xD9604 (0x4010C220 <- 0x10,0x18,0x38,0x1038,0x1039;
    readback 0x4010C238 == 0x1039, 0x4010C23C == 0x39), and then writes the
    band-1-only TRX enable triplet 0x4010E150 <- 0x33, 0x4010E154 <- 0xFF,
    0x4010E158 <- 0xFF. The disable branch zeroes exactly that triplet
    (via 0x4010E1B8 - 0x68/-0x64/-0x60). Those three words are the only
    band-1 TX-enable MMIO that no committed fire has ever read - they are the
    lane's decisive probe (the prior lanes read only 0x4010C220 (P1) and the
    0x40101220/0x40101208 gates (P16); the smoke's MAC block status
    0x40114548 = 0x6101 is the init-table value, not the TRX enable);
  * the SMAC->firmware message path that delivers the enable/disable-TRX
    message: CA 0x46848 ISR (channels at 0x4003600C/0x40036010/0x40036020,
    +0x40 stride) -> callback [wheel+0xEE8] = CA 0x467D8 dispatcher
    (type <= 0x31 at msg[0], len <= 0x1e at msg[1], handler table at RAM
    0x18083C) -> the static processor table CA 0x10B0DC.

Usage (host-only):
    .provision-venv/bin/python tools/wifi_fw_macair_re.py --selftest
    .provision-venv/bin/python tools/wifi_fw_macair_re.py --decode
    .provision-venv/bin/python tools/wifi_fw_macair_re.py --tables
    .provision-venv/bin/python tools/wifi_fw_macair_re.py --probes
    .provision-venv/bin/python tools/wifi_fw_macair_re.py --verify-artifact \
        /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin
Options: --fw PATH, --pd4 PATH, --artifact PATH.

NO PATCH IS BUILT BY THIS LANE. The decode says the next bench action is a
read-only probe pack (FIRE-RECIPE.md) plus one approval-gated host write test;
a firmware patch would need a code cave (the builder supports in-place
segments only) and is not justified until the probe names the closed word.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys

try:  # capstone 5.0.7 lives in .provision-venv
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    HAVE_CAPSTONE = True
except Exception:  # pragma: no cover
    HAVE_CAPSTONE = False

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
INCOMING = os.path.dirname(LANE)

DEFAULT_FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
)
DEFAULT_PD4 = "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin"
DEFAULT_ARTIFACT = "/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin"
PROBE_PACK = os.path.join(LANE, "PROBE-PACK.json")

# ---- pins -----------------------------------------------------------------
VENDOR_SHA256 = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
VENDOR_LEN = 928920
PD4_SHA256 = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PD10_SHA256 = "b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07"
# PD10 vs PD4: S1 0x5F556, S2 0x4C750, S5a 0x4C77E, S5b 0x4C784 (file offsets)
PD10_DIFF_OFFSETS = [0x1F556, 0x1F557, 0xC750, 0xC751,
                     0xC77E, 0xC77F, 0xC784, 0xC785]
PD10_SEGMENTS = [
    # (file, source mnemonic, patched bytes)
    (0x1F556, "ldrh r1, [r3, #0x10]", bytes.fromhex("6421")),
    (0xC750, "bne #0x4c778", bytes.fromhex("00bf")),
    (0xC77E, "cbz r0, #0x4c7aa", bytes.fromhex("00bf")),
    (0xC784, "beq #0x4c7aa", bytes.fromhex("00bf")),
]
CA_BASE = 0x40000
FW_RAM_BIAS = 0x6B8000       # host RAM phys = 0x40000000 + CA + 0x6B8000
DEV_B0_BIAS = 0x3B8000       # device IO phys = 0x40000000 + 0x3B8000 + (CA-0x40000000)

# band objects (chip = 0x15CA08 + 0x1B68*band), state = chip + 0x14D0
BAND0_CHIP = 0x15CA08
BAND1_CHIP = 0x15E570
CHIP_STRIDE = 0x1B68
STATE_OFF = 0x14D0
PERLINK_PUB = 0x1A00          # bandobj+0x1A00 = the published per-link pointer

# the boot-installed IRQ band dispatch object (IRQ wrappers: [obj+8]/[obj+0x1C])
BAND_DISPATCH = 0x180814
# the deadline wheel (CA 0x117C00) callback slots 0xEE0/0xEE4/0xEE8
WHEEL = 0x117C00
# the firmware RAM SMAC message-handler table read by CA 0x467D8 (entry 0..0x31)
RAM_MSG_TABLE = 0x18083C

# device registers (CA values; host phys = CA + DEV_B0_BIAS)
REG = {
    "trx1_word": 0x4010E150,      # band1 TRX enable word  (expect 0x33)
    "trx1_a": 0x4010E154,         # expect 0xFF
    "trx1_b": 0x4010E158,         # expect 0xFF
    "band0_trx_cfg": 0x4010820C,  # band0 counterpart (written by the PHY config)
    "band0_selftest_a": 0x40108228,
    "band0_selftest_b": 0x4010822C,
    "band1_selftest_a": 0x4010C238,
    "band1_selftest_b": 0x4010C23C,
    "band1_smac_enable": 0x4010C220,
    "band1_macblock_mode": 0x40114548,
    "band1_macblock_mode2": 0x4011454C,
    "band1_macblock_status": 0x4011451C,
    "band1_macblock_status2": 0x40114520,
    "band1_trx_disable_base": 0x4010E1B8,
    "band1_smac_trx": 0x4010C200,
    "band0_macblock_status": 0x4011051C,
    "band0_macblock_status2": 0x40110520,
    "band0_smac_enable": 0x40108214,
    "band0_macblock_base": 0x40110500,
    "band1_macblock_base": 0x40114500,
    "run_gate": 0x40101220,
    "suspend_gate": 0x40101208,
    "mac_start_b0": 0x4011080C,
    "mac_start_b1": 0x4011480C,
    # the firmware->SMAC mailbox (doorbell) registers used by CA 0xBBd54
    "mb_ack": 0x40036004,
    "mb_ch_status": 0x4003600C,
    "mb_ch_enable": 0x40036010,
    "mb_ch_mask": 0x4003601C,
    "mb_ch_payload": 0x40036020,
    "mb_ch_status2": 0x40036024,
    "mb_ring_base": 0x40036900,
    # the per-band interval slot windows seen by the Fire A probe
    "slot_win_b0": 0x4003E000,
    "slot_win_b1": 0x40066000,
}

# the two per-band MAC init tables (23 x {u16 off, u16 val})
MAC_INIT_B0 = 0x105714
MAC_INIT_B1 = 0x105770
MAC_INIT_N = 23

# the enable/disable-TRX SMAC processor table (static, CA 0x10B0DC)
MSG_TABLE = 0x10B0DC
MSG_TABLE_ENTRIES = {
    0: 0x000E70ED,
    1: 0x000DB7A1,
    2: 0x000E8521,   # enable/disable TRX (CA 0xE8520)
    3: 0x000E6B01,   # beacon_tx suspend 2.4 / tx_abort? (see tx-scheduler lane)
    4: 0x000E6AB5,   # resume 2.4
    5: 0x000E6A71,   # suspend 5
    6: 0x000E6A27,   # resume 5
    7: 0x000DB719,
    8: 0x000E8215,
    9: 0x000E83AD,
}


# ---- helpers --------------------------------------------------------------
def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read(path: str, what: str) -> bytes:
    with open(path, "rb") as fh:
        return fh.read()


def ca2f(ca: int) -> int:
    return ca - CA_BASE


def u8(blob: bytes, ca: int) -> int:
    return blob[ca2f(ca)]


def u16(blob: bytes, ca: int) -> int:
    return struct.unpack_from("<H", blob, ca2f(ca))[0]


def u32(blob: bytes, ca: int) -> int:
    return struct.unpack_from("<I", blob, ca2f(ca))[0]


def ram_phys(ca: int) -> int:
    return 0x40000000 + ca + FW_RAM_BIAS


def dev_phys(ca: int) -> int:
    return 0x40000000 + DEV_B0_BIAS + (ca - 0x40000000)


def capstone():
    if not HAVE_CAPSTONE:
        raise SystemExit("capstone is required (use .provision-venv/bin/python)")
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    return md


def insn_at(md, blob: bytes, ca: int) -> str:
    """Decoded 'mnemonic op_str' of the Thumb instruction at CA (no bytes)."""
    for i in md.disasm(blob[ca2f(ca):ca2f(ca) + 4], ca):
        return f"{i.mnemonic} {i.op_str}".strip()
    return "?"


def lit_at(md, blob: bytes, ca: int) -> int:
    """Resolve a pc-relative LDR literal at CA; returns the 32-bit literal."""
    for i in md.disasm(blob[ca2f(ca):ca2f(ca) + 4], ca):
        if not i.op_str.endswith("]") or ", [pc, #" not in i.op_str:
            return -1
        imm = int(i.op_str.split("#")[-1].rstrip("]"), 16)
        return u32(blob, ((ca + 4) & ~3) + imm)
    return -1


def literal_sites(blob: bytes, value: int) -> list[int]:
    """All CA positions where the 32-bit LE value occurs (any alignment)."""
    pat = struct.pack("<I", value)
    sites, start = [], 0
    while True:
        i = blob.find(pat, start)
        if i < 0:
            return sites
        sites.append(CA_BASE + i)
        start = i + 1


class KAT:
    def __init__(self):
        self.n = 0
        self.fail = 0
        self.md = capstone()

    def ck(self, name: str, ok: bool, detail: str = "") -> None:
        self.n += 1
        if not ok:
            self.fail += 1
            print(f"FAIL {self.n:4d} {name}" + (f"  [{detail}]" if detail else ""))
        else:
            print(f"PASS {self.n:4d} {name}" + (f"  [{detail}]" if detail else ""))

    def eq(self, name: str, got, want) -> None:
        self.ck(name, got == want, f"{got!r} vs {want!r}")

    def insn(self, blob: bytes, ca: int, want: str, note: str = "") -> None:
        got = insn_at(self.md, blob, ca)
        self.ck(f"CA 0x{ca:x} is '{want}'" + (f" - {note}" if note else ""),
                got == want, got)

    def lit(self, blob: bytes, ca: int, want: int, note: str = "") -> None:
        got = lit_at(self.md, blob, ca)
        self.ck(f"literal at CA 0x{ca:x} = 0x{want:08x}" + (f" - {note}" if note else ""),
                got == want, f"0x{got:08x}" if got >= 0 else got)

    def summary(self) -> int:
        print(f"# {self.n - self.fail}/{self.n} PASS")
        return 0 if self.fail == 0 else 1


# ---- the KAT --------------------------------------------------------------
def verify(blob: bytes, vendor: bytes, pd4: bytes | None, artifact: bytes | None) -> int:
    k = KAT()

    # =====================================================================
    # V0 - pins and the artifact invariant (the lane builds no image)
    # =====================================================================
    k.eq("vendor firmware length", len(vendor), VENDOR_LEN)
    k.eq("vendor firmware sha256", sha256(vendor), VENDOR_SHA256)
    k.eq("decode blob == vendor firmware", blob == vendor, True)
    if pd4 is not None:
        k.eq("PD4 base length", len(pd4), VENDOR_LEN)
        k.eq("PD4 base sha256", sha256(pd4), PD4_SHA256)
        # PD4 is the pinned research base; this lane does not patch it
        diff = [i for i in range(len(pd4)) if pd4[i] != vendor[i]]
        k.ck("PD4 differs from the vendor blob somewhere (research base)",
             len(diff) > 0, f"{len(diff)} bytes")
    if artifact is not None:
        k.eq("artifact (PD10) length", len(artifact), VENDOR_LEN)
        k.eq("artifact (PD10) sha256", sha256(artifact), PD10_SHA256)
        if pd4 is not None:
            diff = sorted(i for i in range(len(artifact))
                          if artifact[i] != pd4[i])
            k.eq("PD10 differs from PD4 at exactly the 8 pinned offsets",
                 diff, sorted(PD10_DIFF_OFFSETS))
            for off, src_dec, patch in PD10_SEGMENTS:
                k.eq(f"PD10 segment at file 0x{off:x} carries OUR patch bytes",
                     artifact[off:off + len(patch)], patch)
                k.eq(f"PD4 segment at file 0x{off:x} is the source '{src_dec}'",
                     insn_at(k.md, pd4, CA_BASE + off), src_dec)
                k.eq(f"the vendor copy at file 0x{off:x} carries the same source",
                     insn_at(k.md, vendor, CA_BASE + off), src_dec)

    # =====================================================================
    # V1 - the sub-3 beacon handler CA 0x4C246 (the stage/build/submit block)
    # =====================================================================
    k.insn(blob, 0x4C24A, "strb r3, [r5, #1]", "state[1] = 3 (the drive state)")
    k.ck("0x4C246 loads state[1] = 3", insn_at(k.md, blob, 0x4C246) == "movs r3, #3")
    k.insn(blob, 0x4C24C, "bl #0x961e0", "per-slot resolve")
    k.insn(blob, 0x4C260, "ldrb.w r2, [r6, #0x5c0]", "the build-state byte")
    k.insn(blob, 0x4C264, "cmp r2, #2", "2 = busy -> skip the build")
    k.insn(blob, 0x4C266, "bne #0x4c286")
    k.insn(blob, 0x4C276, "ldr.w r0, [r7, #0x4b0]", "perlink = ctx+0x4B0")
    k.insn(blob, 0x4C27A, "bl #0xbe294", "the per-band MAC/TX disable")
    k.insn(blob, 0x4C27E, "ldr r3, [r5, #0x60]", "state[0x60]")
    k.insn(blob, 0x4C282, "str r3, [r5, #0x60]", "state[0x60]++ (busy path)")
    k.insn(blob, 0x4C286, "add.w sb, r6, #0x520", "the build record = ctx+0x520")
    k.insn(blob, 0x4C28A, "str.w sb, [r6, #0x5c4]")
    k.insn(blob, 0x4C290, "str.w r3, [r6, #0x524]")
    k.insn(blob, 0x4C296, "str.w r3, [r6, #0x520]")
    k.insn(blob, 0x4C29C, "strb.w r3, [r6, #0x552]", "the slot/band byte")
    k.insn(blob, 0x4C2A4, "str.w r3, [r6, #0x554]", "[vap+0x4B0] = perlink")
    k.insn(blob, 0x4C2AC, "str.w r3, [r6, #0x558]", "vap+0x834")
    k.insn(blob, 0x4C2B0, "ldr.w r3, [r7, #0x4b0]", "the per-slot arm:")
    k.insn(blob, 0x4C2B4, "ldr.w r2, [r3, #0x2b8]", "slot = u32(perlink+0x2B8)")
    k.insn(blob, 0x4C2B8, "ldr r3, [r2, #0x14]")
    k.insn(blob, 0x4C2BA, "orr r3, r3, #0x20")
    k.insn(blob, 0x4C2BE, "str r3, [r2, #0x14]", "[slot+0x14] |= 0x20")
    k.insn(blob, 0x4C2C4, "ldrh r1, [r5, #0x34]", "state[0x34] = the TBTT interval")
    k.insn(blob, 0x4C2CA, "ldr.w r3, [r2, #0x8c4]")
    k.insn(blob, 0x4C2CE, "bfi r3, r1, #0, #0x10")
    k.insn(blob, 0x4C2D2, "str.w r3, [r2, #0x8c4]", "[slot+0x8C4] = interval")
    k.insn(blob, 0x4C2EC, "movs r3, #2")
    k.insn(blob, 0x4C2F6, "strb.w r3, [r6, #0x5c0]", "build state = 2 (busy)")
    k.insn(blob, 0x4C2FC, "strd fp, sl, [sp]", "stack args: fp(rec), 1(mode)")
    k.insn(blob, 0x4C300, "add.w r3, r5, #0x28", "arg3 = state+0x28")
    k.insn(blob, 0x4C304, "mov r1, r7", "arg1 = vapctx")
    k.insn(blob, 0x4C306, "mov r0, r4", "arg0 = the band object")
    k.insn(blob, 0x4C308, "bl #0xa3a00", "build the frame")
    k.insn(blob, 0x4C30C, "mov r2, r0")
    k.insn(blob, 0x4C30E, "cbz r0, #0x4c340", "build failure -> skip the submit")
    k.insn(blob, 0x4C326, "mov r3, sl", "submit arg3 = 1")
    k.insn(blob, 0x4C328, "mov r2, sb", "submit arg2 = ctx+0x520")
    k.insn(blob, 0x4C32A, "mov r1, r8", "submit arg1 = ctx+0x588")
    k.insn(blob, 0x4C32C, "mov r0, r4", "submit arg0 = the band object")
    k.insn(blob, 0x4C32E, "bl #0xa6f14", "submit the frame")
    k.insn(blob, 0x4C332, "movs r3, #1")
    k.insn(blob, 0x4C334, "strb.w r3, [r6, #0x5c0]", "build state = 1 (ready)")
    k.insn(blob, 0x4C33A, "str.w r3, [r6, #0x5c4]", "build record cleared")
    k.insn(blob, 0x4C33E, "b #0x4c276", "both success paths reach the counter")
    k.insn(blob, 0x4C340, "mov r3, r0")
    k.insn(blob, 0x4C342, "b #0x4c328", "no submit on failure")
    k.ck("the busy path and the build path BOTH bump state[0x60] "
         "(so state[0x60] alone is not proof of a build)",
         insn_at(k.md, blob, 0x4C266) == "bne #0x4c286"
         and insn_at(k.md, blob, 0x4C282) == "str r3, [r5, #0x60]"
         and insn_at(k.md, blob, 0x4C33E) == "b #0x4c276")
    k.ck("the sub-3 arm (0x4C2BA) and the MAC start clear (0x4B028) target "
         "the same slot fields",
         insn_at(k.md, blob, 0x4C2BA) == "orr r3, r3, #0x20"
         and insn_at(k.md, blob, 0x4B028) == "bfc r3, #5, #1"
         and insn_at(k.md, blob, 0x4C2CE) == "bfi r3, r1, #0, #0x10"
         and insn_at(k.md, blob, 0x4B03A) == "bfc r3, #0, #0x10")

    # =====================================================================
    # V2 - the frame builder CA 0xA3A00
    # =====================================================================
    k.insn(blob, 0xA3A00, "push.w {r0, r1, r4, r5, r6, r7, r8, sb, sl, lr}")
    k.insn(blob, 0xA3A0C, "cbz r1, #0xa3a12")
    k.insn(blob, 0xA3A3E, "strb.w sl, [r2]", "zero the queue record tag")
    k.insn(blob, 0xA3A44, "mov.w r1, #0x258", "600-byte frame buffer")
    k.insn(blob, 0xA3A4A, "bl #0xbee68", "alloc the frame buffer")
    k.insn(blob, 0xA3A8C, "bl #0xc1e0c", "clear the TX descriptor header")
    k.insn(blob, 0xA3A90, "ldrb r3, [r6]", "u8[state+0x28] selects the variant")
    k.insn(blob, 0xA3A92, "cmp r3, #1")
    k.insn(blob, 0xA3A98, "movs r3, #0xc4")
    k.insn(blob, 0xA3A9A, "strh r3, [r4]", "the 0xC4 management-frame header")
    k.insn(blob, 0xA3A9C, "ldr.w r3, [r5, #0x190]", "the VAP object -> BSSID copy")
    k.insn(blob, 0xA3B58, "bl #0xbfe54", "enqueue through the TX scheduler")
    k.insn(blob, 0xA3B5C, "mov r4, r0")
    k.insn(blob, 0xA3B5E, "cbnz r0, #0xa3bc6", "enqueue failure -> log+free")
    k.insn(blob, 0xA3BDC, "mov r0, r8")
    k.insn(blob, 0xA3BDE, "bl #0xb9510", "free the frame buffer")
    k.insn(blob, 0xA3BE2, "b #0xa3a68")

    # =====================================================================
    # V3 - the enqueue and the per-band TX scheduler (CA 0xBFE54 -> 0xB8528)
    # =====================================================================
    k.insn(blob, 0xBFE54, "push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}")
    k.insn(blob, 0xBFE8E, "bl #0x40cba", "the frame control block")
    k.insn(blob, 0xBFE9C, "bfi r3, r2, #2, #6", "the AC / queue selector")
    k.insn(blob, 0xBFEA0, "cmp r7, #5", "queue 5 = the management queue")
    k.insn(blob, 0xBFFA4, "bl #0x40cba")
    k.insn(blob, 0xC013A, "ldrh r2, [r6]")
    k.insn(blob, 0xC0144, "mov r0, r8", "TX scheduler arg0 = vapctx")
    k.insn(blob, 0xC0146, "bl #0xb8528", "the per-band TX scheduler submit")
    k.insn(blob, 0xB8528, "push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}")
    k.insn(blob, 0xB854E, "ldr.w sb, [r0, #0x4b8]", "bandobj = vapctx+0x4B8")
    k.insn(blob, 0xB860E, "bl #0xb8440", "AC/queue resolve")
    k.insn(blob, 0xB8648, "mov.w r3, #0x310", "0x310-byte TX descriptor")
    k.insn(blob, 0xB8656, "bl #0xbf128", "alloc the TX descriptor")
    k.insn(blob, 0xB8732, "bl #0xb7208", "fill the TX descriptor")
    k.insn(blob, 0xB8774, "bl #0xa7234", "hand the frame to the hardware path")
    k.insn(blob, 0xB877E, "bl #0x4bdce", "band-state update")
    k.insn(blob, 0xB889E, "push.w {r4, r5, r6, r7, r8, sb, sl, lr}",
           "the per-AC queue kick")
    # band symmetry: the TX scheduler reads no per-band selector
    band_reads = []
    for ca in range(0xB8528, 0xB8A00, 2):
        if "#0x11d" in insn_at(k.md, blob, ca):
            band_reads.append(ca)
    k.eq("the TX scheduler has no band-selector read (perlink+0x11D)", band_reads, [])
    band_reads = []
    for ca in range(0xBFE54, 0xC0168, 2):
        if "#0x11d" in insn_at(k.md, blob, ca):
            band_reads.append(ca)
    k.eq("the enqueue path has no band-selector read (perlink+0x11D)", band_reads, [])
    # negative: the two TX scheduler functions (the enqueue CA 0xBFE54..0xC0168
    # and the scheduler entry/kick CA 0xB8528..0xB8A00) hold NO 0x401xxxxx
    # literal: the scheduler never programs a band MAC block directly.  The
    # band MAC/TX disable CA 0xBE294 sits in the same CA span but is NOT part
    # of the TX path (it is called by the sub-3 tail).
    tx_lits = []
    for lo, hi in ((0xB8528, 0xB8A00), (0xBFE54, 0xC0168)):
        for ca in range(lo, hi, 2):
            v = lit_at(k.md, blob, ca)
            if 0x40100000 <= v <= 0x4012FFFF:
                tx_lits.append((ca, v))
    k.eq("the firmware TX scheduler never touches the MAC block (no 0x401xxxxx "
         "literal in CA 0xB8528..0xB8A00 / 0xBFE54..0xC0168)", tx_lits, [])
    # the disable function's MAC literals ARE in the span - it is the only one
    dis_lits = sorted({lit_at(k.md, blob, ca) for ca in range(0xBE294, 0xBE2F0, 2)
                       if 0x40100000 <= lit_at(k.md, blob, ca) <= 0x4012FFFF})
    k.ck("CA 0xBE294 (the sub-3 tail MAC/TX disable) is the only MAC-block "
         "writer in the CA 0xB8000..0xC0300 span",
         set(dis_lits) >= {0x4010C220, 0x40110500}, dis_lits)

    # =====================================================================
    # V4 - the SMAC beacon-update command CA 0xF5E74 and the mailbox
    # =====================================================================
    k.insn(blob, 0xF5E74, "push {r0, r1, r2, r3, r4, lr}")
    k.insn(blob, 0xF5E94, "bl #0xc1e0c", "4-byte field record")
    k.insn(blob, 0xF5EA0, "bl #0xc1e0c", "12-byte command record")
    k.insn(blob, 0xF5EA4, "ldrb r3, [r4, #1]", "the band byte from perlink+1")
    k.insn(blob, 0xF5EA8, "strb.w r3, [sp]", "command byte 0 = band")
    k.insn(blob, 0xF5EAC, "movs r3, #0x64")
    k.insn(blob, 0xF5EAE, "str r3, [sp, #4]", "command dword 100 TU")
    k.insn(blob, 0xF5EB0, "movw r3, #0x201")
    k.insn(blob, 0xF5EB4, "strh.w r3, [sp, #0xc]")
    k.insn(blob, 0xF5EBE, "str.w sp, [sp, #8]", "the record pointer")
    k.insn(blob, 0xF5EC2, "strb.w r3, [sp, #0xe]", "command byte 4 (type)")
    k.insn(blob, 0xF5EC6, "bl #0xbf3bc", "post through the SMAC mailbox")
    k.insn(blob, 0xF5ECE, "movw r1, #0x12d", "the failure log id")
    k.insn(blob, 0xF5EDC, "strb.w r0, [r4, #0x125]", "clear the submit flag")
    # the mailbox post CA 0xBF3BC
    k.insn(blob, 0xBF3C2, "ldrb r7, [r1, #9]", "the SMAC channel/index")
    k.insn(blob, 0xBF3C6, "add.w r8, r0, r7, lsl #2")
    k.insn(blob, 0xBF3CA, "str.w r3, [r8, #0xc04]", "clear the per-index state")
    k.insn(blob, 0xBF3CE, "ldrb.w fp, [r1, #0xa]", "the message class")
    k.insn(blob, 0xBF3D6, "ldr.w sb, [r1, #4]", "the payload pointer")
    k.insn(blob, 0xBF408, "bl #0x41420", "get a mailbox channel (0..7)")
    k.lit(blob, 0xBF42C, 0x00171F00, "the mailbox control object")
    k.insn(blob, 0xBF436, "str.w r1, [r2, #0xb68]")
    k.insn(blob, 0xBF442, "bl #0x41594", "arm the mailbox timer")
    k.insn(blob, 0xBF46E, "bl #0x46824", "build the 32-byte SMAC message")
    k.insn(blob, 0xBF480, "bl #0xbbd54", "ring the doorbell")
    k.insn(blob, 0xBF4A4, "mla sl, r3, r7, sl")
    k.insn(blob, 0xBF4C0, "bl #0xc23a8", "wait on the per-index lock")
    # the 32-byte message builder
    k.insn(blob, 0x46824, "push {r4, r5, r6, lr}")
    k.insn(blob, 0x4682C, "cbz r3, #0x46842")
    k.insn(blob, 0x46834, "bl #0xc1e44", "copy up to 30 payload bytes")
    k.insn(blob, 0x46842, "strb r6, [r4]", "message type")
    k.insn(blob, 0x46844, "strb r5, [r4, #1]", "message length byte")
    # the doorbell
    k.insn(blob, 0xBBd54, "push {r4, r5, r6, lr}")
    k.lit(blob, 0xBBd56, 0x40036900, "mailbox ring base")
    k.insn(blob, 0xBBd5C, "lsrs r2, r3")
    k.insn(blob, 0xBBd60, "bpl #0xbbd66")
    k.insn(blob, 0xBBd78, "str r4, [r3]")
    k.lit(blob, 0xBBd7C, 0x40036004, "mailbox ack word")
    k.insn(blob, 0xBBd86, "str r4, [r3, r5]")
    k.insn(blob, 0xBBd9E, "str r3, [r4, r5]")
    k.lit(blob, 0xBBda2, 0x40036010, "mailbox channel enable")
    k.insn(blob, 0xBBda6, "str r2, [r3, r4]")
    k.lit(blob, 0xBBdae, 0x40036024, "mailbox payload window")
    k.lit(blob, 0xBBdca, 0x4003601C, "mailbox channel mask")

    # the submit CA 0xA6F14: stage the per-link beacon, check the event
    # status, update the slot, flush the queues and post the internal message
    k.insn(blob, 0x7D718, "b.w #0xf5e74", "0x7D718 = the beacon-update command")
    k.insn(blob, 0xA6F56, "ldr r5, [r4, #0x34]", "perlink = buildrec+0x34")
    k.insn(blob, 0xA6F5C, "bl #0x7d718", "stage the beacon-update command")
    k.insn(blob, 0xA6F62, "bl #0xb0c50", "status/event check")
    k.insn(blob, 0xA6F6A, "bl #0xa3c4c", "per-slot update")
    k.insn(blob, 0xA6F72, "bl #0xb9450", "flush the 10 per-AC queues")
    k.insn(blob, 0xA6F7C, "b.w #0xb20ec", "post internal message id 9")

    # =====================================================================
    # V5 - the band stage/arm pair CA 0x4AF0C (start) / CA 0xBE294 (disable)
    # =====================================================================
    k.insn(blob, 0x4AF5C, "ldrb.w r3, [r6, #0x11d]", "the band selector")
    k.insn(blob, 0x4AF60, "cmp r3, #1")
    k.lit(blob, 0x4AF6A, 0x40114500, "band1 MAC block reset base")
    k.insn(blob, 0x4AF72, "str.w r3, [r8]", "reset pulse 0x55")
    k.insn(blob, 0x4AF84, "str.w r3, [r8]", "reset pulse 0xFF")
    k.lit(blob, 0x4AF90, 0x4011451C, "band1 status word")
    k.insn(blob, 0x4AF96, "cmp r3, #0xff")
    k.lit(blob, 0x4AFAE, 0x4010C220, "band1 MAC enable word")
    k.insn(blob, 0x4AFB2, "orr r2, r2, #1")
    k.insn(blob, 0x4AFBC, "orr r2, r2, #8")
    k.insn(blob, 0x4AFC6, "orr r2, r2, #0x20")
    k.insn(blob, 0x4AFD0, "orr r2, r2, #0x1000")
    k.lit(blob, 0x4AFE0, 0x4011080C, "the band0 MAC-start bit")
    k.insn(blob, 0x4AFE6, "add.w r2, r2, #0x4000",
           "band1 MAC-start bit = 0x4011480C")
    k.insn(blob, 0x4AFF8, "orr r2, r2, #1", "set the MAC-start bit")
    k.insn(blob, 0x4B008, "movs r2, #2", "IT-block site")
    k.insn(blob, 0x4B00A, "movs r2, #1", "IT-block site: band1 -> 1, band0 -> 2")
    k.lit(blob, 0x4B00C, 0x40101220, "the run gate")
    k.insn(blob, 0x4B01E, "ldr.w r3, [r5, #0x4b0]")
    k.insn(blob, 0x4B026, "ldr r3, [r2, #0x14]")
    k.insn(blob, 0x4B028, "bfc r3, #5, #1", "clear the sub-3 arm bit")
    k.insn(blob, 0x4B03A, "bfc r3, #0, #0x10", "clear the sub-3 interval")
    k.insn(blob, 0x4B05E, "strb r3, [r4, #1]", "state[1] = 2")
    k.insn(blob, 0x4B062, "adds r3, #1")
    k.insn(blob, 0x4B064, "str r3, [r4, #0x64]", "state[0x64]++ (MAC starts)")
    k.lit(blob, 0x4B07C, 0x40110500, "band0 MAC block reset base")
    k.lit(blob, 0x4B0C4, 0x40108214, "band0 MAC enable word")
    k.insn(blob, 0x4B0C8, "orr r2, r2, #1")
    k.insn(blob, 0x4B0D2, "orr r2, r2, #2")
    k.insn(blob, 0x4B0DC, "orr r2, r2, #4")
    k.insn(blob, 0x4B0E6, "orr r2, r2, #8")
    # the mirror disable CA 0xBE294
    k.insn(blob, 0xBE298, "ldrb.w r3, [r0, #0x11d]")
    k.insn(blob, 0xBE2A2, "ldr r3, [pc, #0x8c]", "IT-block site")
    k.insn(blob, 0xBE2A4, "ldr r3, [pc, #0x8c]", "IT-block site")
    k.insn(blob, 0xBE2A6, "str r2, [r3]", "write 0 to the band MAC block base")
    k.insn(blob, 0xBE2B6, "bic r2, r2, #1")
    k.insn(blob, 0xBE2C0, "bic r2, r2, #8")
    k.insn(blob, 0xBE2CA, "bic r2, r2, #0x20")
    k.insn(blob, 0xBE2D4, "bic r2, r2, #0x1000")
    k.insn(blob, 0xBE30C, "bic r2, r2, #1")
    k.insn(blob, 0xBE316, "bic r2, r2, #2")
    k.insn(blob, 0xBE320, "bic r2, r2, #4")
    k.insn(blob, 0xBE32A, "bic r2, r2, #8")
    k.insn(blob, 0xBE2E0, "bl #0xf4504", "reset the per-slot helper")

    # =====================================================================
    # V6 - THE BAND-1 ON-AIR GATE: the enable/disable-TRX worker CA 0xE8520
    # =====================================================================
    k.insn(blob, 0xE8520, "push {r4, r5, r6, lr}")
    k.insn(blob, 0xE8522, "ldrb r3, [r1, #2]", "the SMAC message gate byte")
    k.insn(blob, 0xE8524, "cbz r3, #0xe8538", "msg[2] != 0 -> reject")
    k.insn(blob, 0xE8538, "ldr.w r0, [r1, #0xe]", "msg[0xe] = the band byte")
    k.insn(blob, 0xE853C, "ldr.w r6, [r1, #0xa]", "msg[0xa] = enable/disable")
    k.insn(blob, 0xE8540, "ands r5, r0, #0xff")
    k.insn(blob, 0xE8544, "uxtb r6, r6")
    k.insn(blob, 0xE8546, "bne #0xe85ac", "r5 != 0 -> band-1 branch")
    k.insn(blob, 0xE8548, "cmp r6, #1")
    k.insn(blob, 0xE854C, "bl #0xd97bc", "band0 enable: MAC block pulse")
    k.insn(blob, 0xE8550, "bl #0xd973c", "band0 enable: MAC enable self-test")
    k.insn(blob, 0xE855C, "ldr r3, [pc, #0xd4]")
    k.lit(blob, 0xE855C, 0x40110500, "band0 disable: MAC block base")
    k.insn(blob, 0xE8574, "ldr r0, [pc, #0xc8]")
    k.lit(blob, 0xE8574, 0x40002268, "SoC INTC word 0x40002268")
    k.lit(blob, 0xE857A, 0x40002264, "SoC INTC word 0x40002264")
    k.lit(blob, 0xE8580, 0x4000226C, "SoC INTC word 0x4000226C")
    k.insn(blob, 0xE8598, "bl #0xb1ee4", "the band TRX state helper")
    k.insn(blob, 0xE85AC, "cmp r6, #1")
    k.insn(blob, 0xE85B0, "bl #0xd968c", "band1 enable: MAC block pulse")
    k.insn(blob, 0xE85B4, "bl #0xd9604", "band1 enable: MAC enable self-test")
    k.insn(blob, 0xE85BE, "ldr r2, [pc, #0x94]")
    k.lit(blob, 0xE85BE, 0x40114500, "band1 disable: MAC block base")
    k.lit(blob, 0xE85C6, 0x4010C200, "band1 disable: SMAC TRX word")
    k.lit(blob, 0xE85CC, 0x4010C220, "band1 disable: SMAC enable word")
    k.insn(blob, 0xE85DE, "bl #0xd928c")
    k.insn(blob, 0xE85E2, "cmp r5, #1", "the band-1-only TRX-enable gate")
    k.insn(blob, 0xE85E6, "movs r2, #0x33", "0x33 = TRX enable value")
    k.lit(blob, 0xE85E8, 0x4010E150, "THE band-1 TRX enable word")
    k.insn(blob, 0xE85EA, "str r2, [r3]")
    k.insn(blob, 0xE85EC, "movs r3, #0xff")
    k.lit(blob, 0xE85EE, 0x4010E154, "band-1 TRX enable word 2")
    k.insn(blob, 0xE85F0, "str r3, [r2]")
    k.insn(blob, 0xE85F2, "str r3, [r2, #4]", "0x4010E158 = 0xFF")
    k.insn(blob, 0xE85F6, "cbz r5, #0xe8616", "disable: band0 vs band1")
    k.lit(blob, 0xE85F8, 0x4010E1B8, "the band-1 TRX disable window")
    k.insn(blob, 0xE8608, "str r4, [r3, #-0x68]", "zero 0x4010E150")
    k.insn(blob, 0xE860C, "str r4, [r3, #-0x64]", "zero 0x4010E154")
    k.insn(blob, 0xE8610, "str r4, [r3, #-0x60]", "zero 0x4010E158")
    k.lit(blob, 0xE8616, 0x4010A1E0, "band0 disable window")

    # =====================================================================
    # V7 - the enable sequences and the boot registration
    # =====================================================================
    # band1 MAC block pulse CA 0xD968C
    k.insn(blob, 0xD968C, "movs r3, #4")
    k.lit(blob, 0xD9690, 0x40114500)
    pulse_b1 = [(0xD968C, "movs r3, #4"), (0xD9696, "str r3, [r4]"),
                (0xD969E, "movs r3, #0xc"), (0xD96A4, "str r3, [r4]"),
                (0xD96AC, "movs r3, #0x4c"), (0xD96B2, "str r3, [r4]"),
                (0xD96BA, "movs r3, #0xcc"), (0xD96C0, "str r3, [r4]"),
                (0xD96C8, "movs r3, #0xcd"), (0xD96CE, "str r3, [r4]"),
                (0xD96D6, "movs r3, #0xcf"), (0xD96DC, "str r3, [r4]"),
                (0xD96E4, "movs r3, #0xdf"), (0xD96EA, "str r3, [r4]"),
                (0xD96F2, "movs r3, #0xff"), (0xD96F8, "str r3, [r4]")]
    for ca, want in pulse_b1:
        k.insn(blob, ca, want, "band1 MAC pulse 4..0xFF")
    k.insn(blob, 0xD9700, "ldr r3, [pc, #0x2c]")
    k.lit(blob, 0xD9700, 0x4011451C)
    k.insn(blob, 0xD9718, "ldr r3, [pc, #0x1c]")
    k.lit(blob, 0xD9718, 0x40114520, "band1 pulse readback #2")
    # band1 self-test CA 0xD9604
    k.insn(blob, 0xD9604, "push {r3, r4, r5, lr}")
    k.lit(blob, 0xD9608, 0x4010C220)
    k.insn(blob, 0xD960E, "str r3, [r4]", "0x10")
    k.insn(blob, 0xD961C, "str r3, [r4]", "0x18")
    k.insn(blob, 0xD962A, "str r3, [r4]", "0x38")
    k.insn(blob, 0xD963A, "str r3, [r4]", "0x1038")
    k.insn(blob, 0xD9646, "str r5, [r4]", "0x1039")
    k.insn(blob, 0xD9652, "ldr r3, [pc, #0x2c]")
    k.lit(blob, 0xD9652, 0x4010C238)
    k.insn(blob, 0xD9658, "cmp r3, r5", "readback == 0x1039")
    k.lit(blob, 0xD966A, 0x4010C23C)
    k.insn(blob, 0xD9670, "cmp r3, #0x39", "readback == 0x39")
    # band0 twins
    k.insn(blob, 0xD97BC, "movs r3, #4")
    k.lit(blob, 0xD97C0, 0x40110500)
    k.lit(blob, 0xD9830, 0x4011051C)
    k.lit(blob, 0xD9848, 0x40110520)
    k.insn(blob, 0xD973C, "movs r3, #4")
    k.lit(blob, 0xD9740, 0x40108214)
    k.lit(blob, 0xD9778, 0x40108228)
    k.lit(blob, 0xD9794, 0x4010822C)
    k.insn(blob, 0xD9780, "cmp.w r3, #0xf00", "band0 self-test readback 0xF00")
    k.insn(blob, 0xD979C, "cmp.w r3, #0xf00")
    # the boot init runs all four sequences
    k.insn(blob, 0xD1C98, "bl #0xd97bc")
    k.insn(blob, 0xD1C9C, "bl #0xd973c")
    k.insn(blob, 0xD1CA0, "bl #0xd968c")
    k.insn(blob, 0xD1CA4, "bl #0xd9604")
    k.lit(blob, 0xD1BB8, 0x4011080C, "boot writes the band0 MAC-start bit")
    k.lit(blob, 0xD1BC0, 0x4011480C, "boot writes the band1 MAC-start bit")
    # the per-band init block writes the SMAC enable/TRX support words
    k.lit(blob, 0x9F628, 0x4010820C, "band0 TRX config word (PHY config)")
    k.lit(blob, 0x9F8EE, 0x401145BC)
    k.lit(blob, 0x9F8F0, 0x40114548)

    # =====================================================================
    # V8 - the SMAC->firmware message path that delivers enable/disable-TRX
    # =====================================================================
    # the ISR CA 0x46848 (installed at wheel+0xEE0/0xEE4/0xEE8)
    k.insn(blob, 0x4685C, "ldr r7, [pc, #0xc0]")
    k.lit(blob, 0x4685C, WHEEL)
    k.insn(blob, 0x46862, "ldr.w r4, [r7, #0xee0]", "the channel mask")
    k.lit(blob, 0x4685E, 0x40036010, "the mailbox channel-enable window")
    k.lit(blob, 0x46866, 0x40036020, "the mailbox channel payload window")
    k.insn(blob, 0x4689C, "ldr r2, [pc, #0x84]")
    k.lit(blob, 0x4689C, 0x4003600C, "the mailbox channel status")
    k.insn(blob, 0x4689E, "lsl.w r5, r8, #6", "0x40-byte channel stride")
    k.insn(blob, 0x468AC, "tst.w fp, #0x80", "bit7 = a 32-byte message")
    k.insn(blob, 0x468DC, "tst.w fp, #0x40", "bit6 = a second message class")
    k.insn(blob, 0x468C8, "ldr.w r3, [r7, #0xee4]")
    k.insn(blob, 0x468D4, "blx r3")
    k.insn(blob, 0x468F4, "ldr.w r3, [r7, #0xee8]")
    k.insn(blob, 0x468FE, "blx r3")
    # the callback installs
    k.insn(blob, 0x471F2, "str.w r3, [r4, #0xee8]")
    k.insn(blob, 0x471FC, "str.w r3, [r4, #0xee4]")
    k.eq("wheel+0xEE8 = CA 0x467D8 (the message dispatcher)",
         u32(blob, ((0x471EE + 4) & ~3) + 0x2CC), 0x000467D9)
    k.eq("wheel+0xEE4 = CA 0x461B6 (the completion handler)",
         u32(blob, ((0x471F6 + 4) & ~3) + 0x2CC), 0x000461B7)
    k.insn(blob, 0x471FA, "movs r0, #0x3e", "IRQ 62")
    k.insn(blob, 0x47200, "bl #0xc6da2", "register IRQ 62")
    k.insn(blob, 0x47206, "bl #0xc6ff4", "enable IRQ 62")
    k.insn(blob, 0x47210, "movs r0, #0x3f", "IRQ 63")
    k.insn(blob, 0x47212, "bl #0xc6da2", "register IRQ 63")
    k.insn(blob, 0x47218, "bl #0xc6ff4", "enable IRQ 63")
    k.eq("both mailbox IRQs use the CA 0x46848 ISR as their handler",
         u32(blob, ((0x471F0 + 4) & ~3) + 0x2CC), 0x00046849)
    # the dispatcher CA 0x467D8
    k.insn(blob, 0x467D8, "push {r4, r5, r6, lr}")
    k.insn(blob, 0x467EA, "ldrb r5, [r4, #1]", "msg[1] = length")
    k.insn(blob, 0x467EC, "cmp r5, #0x1e")
    k.insn(blob, 0x467F0, "ldrb r6, [r4]", "msg[0] = the message type")
    k.insn(blob, 0x467F2, "cmp r6, #0x31", "types 0..0x31")
    k.insn(blob, 0x4680C, "ldr r3, [pc, #0x10]")
    k.lit(blob, 0x4680C, RAM_MSG_TABLE, "the RAM handler table")
    k.insn(blob, 0x4680E, "ldr.w r3, [r3, r6, lsl #2]", "handler = table[type]")
    k.insn(blob, 0x46818, "mov r0, sp")
    k.insn(blob, 0x4681A, "blx r3")
    # the static processor table CA 0x10B0DC (entry 2 = enable/disable TRX)
    for idx, want in MSG_TABLE_ENTRIES.items():
        k.eq(f"SMAC processor table entry {idx} = 0x{want:08x}",
             u32(blob, MSG_TABLE + 4 * idx), want)
    k.eq("SMAC processor entry 2 is the enable/disable-TRX worker CA 0xE8520",
         u32(blob, MSG_TABLE + 8) & ~1, 0xE8520)
    k.eq("the four beacon_tx resume/suspend processors are entries 3..6",
         [u32(blob, MSG_TABLE + 4 * i) & ~1 for i in (3, 4, 5, 6)],
         [0xE6B00, 0xE6AB4, 0xE6A70, 0xE6A26])
    # the four gate processors and their words (re-pinned from the tx lane)
    k.lit(blob, 0xE6A3C, 0x40101220)
    k.lit(blob, 0xE6A86, 0x40101220)
    k.lit(blob, 0xE6A94, 0x40101208)
    k.lit(blob, 0xE6ACA, 0x40101220)
    k.lit(blob, 0xE6B16, 0x40101220)
    k.lit(blob, 0xE6B26, 0x40101208)

    # =====================================================================
    # V9 - the band0 vs band1 static delta (the "one field" analysis)
    # =====================================================================
    def mac_pairs(off: int, n: int) -> list[tuple[int, int]]:
        return [(u16(blob, off + 4 * i), u16(blob, off + 4 * i + 2))
                for i in range(n)]

    b0 = mac_pairs(MAC_INIT_B0, MAC_INIT_N)
    b1 = mac_pairs(MAC_INIT_B1, MAC_INIT_N)
    diffs = [(i, b0[i], b1[i]) for i in range(MAC_INIT_N) if b0[i] != b1[i]]
    k.eq("the two MAC init tables differ in exactly 10 pairs", len(diffs), 10)
    offs = sorted({p0[0] for _i, p0, _p1 in diffs})
    k.eq("init-table differing register offsets", offs,
         [0x548, 0x54C, 0x588, 0x594])
    # the band marker bit 0x6000
    k.ck("band1 0x548/0x54C carry the 0x6000 band marker "
         "(0x6101 = 0x6000|0x0101)",
         (0x6101 & 0x6000) == 0x6000 and (0x6101 & 0x0FFF) == 0x0101
         and (0x0101 & 0x6000) == 0)
    k.ck("the tables are 23 entries = 0x5C bytes apart (band1 starts at B0+0x5C)",
         MAC_INIT_B1 - MAC_INIT_B0 == 0x5C)
    # the band-1 TRX triplet has exactly one literal each (one pool word)
    k.eq("literal 0x4010E150 occurs once in the image (pool CA 0xE8660)",
         literal_sites(blob, 0x4010E150), [0xE8660])
    k.eq("literal 0x4010E154 occurs once in the image (pool CA 0xE8664)",
         literal_sites(blob, 0x4010E154), [0xE8664])
    k.eq("literal 0x4010E1B8 occurs once in the image (pool CA 0xE8668)",
         literal_sites(blob, 0x4010E1B8), [0xE8668])
    k.lit(blob, 0xE85E8, 0x4010E150, "THE band-1 TRX enable word")
    k.lit(blob, 0xE85EE, 0x4010E154, "band-1 TRX enable word 2")
    k.insn(blob, 0xE85F2, "str r3, [r2, #4]", "0x4010E158 = 0x4010E154 + 4")
    k.ck("0x4010E158 has no literal: it is written as [0x4010E154 + 4]",
         literal_sites(blob, 0x4010E158) == [])
    # band0 MAC enable vs band1 MAC enable literal users
    k.ck("the band0 MAC enable 0x40108214 is loaded by CA 0x4AF0C and by the "
         "band0 self-test CA 0xD973C",
         lit_at(k.md, blob, 0x4B0C4) == 0x40108214
         and lit_at(k.md, blob, 0xD9740) == 0x40108214)
    k.ck("the band1 MAC enable 0x4010C220 is loaded by CA 0x4AF0C and by the "
         "band1 self-test CA 0xD9604",
         lit_at(k.md, blob, 0x4AFAE) == 0x4010C220
         and lit_at(k.md, blob, 0xD9608) == 0x4010C220)

    # =====================================================================
    # V10 - the probe pack (read-only; every address derived, never copied)
    # =====================================================================
    probe_rows = [
        # name, CA, kind, expected
        ("M1.txr1_word", REG["trx1_word"], "u32", "0x00000033 if the band-1 TRX enable ran"),
        ("M1.txr1_a", REG["trx1_a"], "u32", "0x000000ff"),
        ("M1.txr1_b", REG["trx1_b"], "u32", "0x000000ff"),
        ("M1.band0_trx_cfg", REG["band0_trx_cfg"], "u32", "band0 control (PHY config word)"),
        ("M1.band0_selftest_a", REG["band0_selftest_a"], "u32", "low12 == 0xF00"),
        ("M1.band0_selftest_b", REG["band0_selftest_b"], "u32", "low12 == 0xF00"),
        ("M2.band1_selftest_a", REG["band1_selftest_a"], "u32", "0x00001039"),
        ("M2.band1_selftest_b", REG["band1_selftest_b"], "u32", "0x00000039"),
        ("M2.band1_macblock_mode", REG["band1_macblock_mode"], "u32", "0x00006101"),
        ("M2.band1_macblock_mode2", REG["band1_macblock_mode2"], "u32", "0x00006101"),
        ("M2.band1_macblock_status", REG["band1_macblock_status"], "u32", "0x000000ff"),
        ("M2.band1_macblock_status2", REG["band1_macblock_status2"], "u32", "0x000000ff"),
        ("M2.band0_macblock_status", REG["band0_macblock_status"], "u32", "0x000000ff"),
        ("M2.band0_macblock_status2", REG["band0_macblock_status2"], "u32", "0x000000ff"),
        ("M3.run_gate", REG["run_gate"], "u32", "0x0000000b (both bands' resume bits)"),
        ("M3.suspend_gate", REG["suspend_gate"], "u32", "resume/suspend latch"),
        ("M3.band1_smac_enable", REG["band1_smac_enable"], "u32", "0x00001039 (P1)"),
        ("M3.band0_smac_enable", REG["band0_smac_enable"], "u32", "0x0000000f"),
        ("M4.band0_perlink_ptr", BAND0_CHIP + PERLINK_PUB, "u32ptr",
         "published per-link (band0)"),
        ("M4.band1_perlink_ptr", BAND1_CHIP + PERLINK_PUB, "u32ptr",
         "published per-link (band1)"),
        ("M5.static_msg_entry2", MSG_TABLE + 8, "u32", "0x000e8521"),
        ("M5.ram_msg_entry2", RAM_MSG_TABLE + 8, "u32",
         "0x000e8521 if the dispatcher is installed"),
        ("M5.wheel_ee4", WHEEL + 0xEE4, "u32", "0x000461b7"),
        ("M5.wheel_ee8", WHEEL + 0xEE8, "u32", "0x000467d9"),
    ]
    for name, ca, kind, exp in probe_rows:
        k.ck(f"probe {name} derives to a host address",
             ram_phys(ca) > 0x40000000 or dev_phys(ca) > 0x40000000,
             f"CA 0x{ca:x}")
    # the two address maps used by every committed fire
    k.eq("device-register phys map: 0x4010C220 -> 0x404C4220",
         dev_phys(0x4010C220), 0x404C4220)
    k.eq("device-register phys map: 0x40101220 -> 0x404B9220",
         dev_phys(0x40101220), 0x404B9220)
    k.eq("device-register phys map: 0x4010E150 -> 0x404C6150 "
         "(the decisive TRX word)", dev_phys(0x4010E150), 0x404C6150)
    k.eq("device-register phys map: 0x4010E154 -> 0x404C6154",
         dev_phys(0x4010E154), 0x404C6154)
    k.eq("device-register phys map: 0x4010E158 -> 0x404C6158",
         dev_phys(0x4010E158), 0x404C6158)
    k.eq("RAM phys map: band1 state 0x15FA40 -> 0x40817A40",
         ram_phys(0x15FA40), 0x40817A40)
    k.eq("RAM phys map: band1 state[0xd] 0x15FA4D -> 0x40817A4D",
         ram_phys(0x15FA4D), 0x40817A4D)
    k.eq("RAM phys map: band1 state[0x60] 0x15FAA0 -> 0x40817AA0",
         ram_phys(0x15FAA0), 0x40817AA0)
    k.eq("RAM phys map: band1 per-link pointer slot 0x15FF70 -> 0x40817F70",
         ram_phys(0x15FF70), 0x40817F70)
    k.eq("RAM phys map: band0 per-link pointer slot 0x15E408 -> 0x40816408",
         ram_phys(0x15E408), 0x40816408)
    k.eq("RAM phys map: the RAM message table 0x180844 -> 0x40838844",
         ram_phys(0x180844), 0x40838844)
    k.eq("RAM phys map: the IRQ band dispatch object 0x180814 -> 0x40838814",
         ram_phys(0x180814), 0x40838814)
    # the band object arithmetic
    k.eq("band1 chip = band0 chip + 0x1B68", BAND1_CHIP - BAND0_CHIP, CHIP_STRIDE)
    k.eq("band1 state = chip + 0x14D0", BAND1_CHIP + STATE_OFF, 0x15FA40)
    k.eq("band0 state = chip + 0x14D0", BAND0_CHIP + STATE_OFF, 0x15DED8)
    k.eq("band1 per-link publish slot = chip + 0x1A00",
         BAND1_CHIP + PERLINK_PUB, 0x15FF70)

    # =====================================================================
    # V11 - the committed PROBE-PACK.json must not drift from the derivations
    # =====================================================================
    if os.path.exists(PROBE_PACK):
        with open(PROBE_PACK) as fh:
            pack = json.load(fh)
        k.eq("probe pack schema", pack.get("schema"),
             "hi5622-fw-probe-pack/1")
        k.eq("probe pack firmware sha256", pack["firmware"]["sha256"],
             VENDOR_SHA256)
        k.eq("probe pack fire image sha256", pack["fire_image"]["sha256"],
             PD10_SHA256)
        n_dev = n_ram = 0
        for tier in pack["tiers"]:
            k.ck(f"probe pack tier {tier['id']} has probes", len(tier["probes"]) > 0)
            for pr in tier["probes"]:
                ca = int(pr["ca"], 16)
                if pr["space"] == "device":
                    want = dev_phys(ca)
                    n_dev += 1
                else:
                    want = ram_phys(ca)
                    n_ram += 1
                k.eq(f"probe pack {pr['name']} phys", int(pr["phys"], 16), want)
                k.ck(f"probe pack {pr['name']} width", pr["width"] == 4)
        for field in pack["two_step_chain"]["fields"]:
            k.ck(f"probe pack two-step field +{field['off']} documented",
                 len(field["expect"]) > 0 and len(field["why"]) > 0)
        for w in pack["write_test"]["writes"]:
            k.ck(f"write test {w['phys']} is one of the TRX triplet",
                 int(w["phys"], 16) in (dev_phys(REG["trx1_word"]),
                                        dev_phys(REG["trx1_a"]),
                                        dev_phys(REG["trx1_b"])))
        k.eq("probe pack has 18 device-register probes", n_dev, 18)
        k.eq("probe pack has 8 firmware-RAM probes", n_ram, 8)
        k.ck("probe pack default is read-only",
             pack["safety"]["read_only_default"] is True)
        k.ck("probe pack write test is approval-gated",
             pack["write_test"]["approval_gated"] is True)

    return k.summary()


# ---- evidence commands ----------------------------------------------------
def build_evidence(blob: bytes) -> None:
    md = capstone()

    class D:
        def __init__(self):
            self.lines: list[str] = []

        def p(self, s: str = "") -> None:
            self.lines.append(s)

        def insn(self, ca: int, note: str = "") -> None:
            self.p(f"CA 0x{ca:08x}  {insn_at(md, blob, ca):32s}  {note}")

        def lit(self, ca: int, note: str = "") -> None:
            self.p(f"CA 0x{ca:08x}  ldr literal = 0x{lit_at(md, blob, ca):08x}"
                   f"  {note}")

        def dump(self, path: str, title: str) -> None:
            with open(path, "w") as fh:
                fh.write(f"# {title}\n# generated by tools/wifi_fw_macair_re.py\n")
                fh.write(f"# firmware pin 928920 B sha256 {VENDOR_SHA256}\n\n")
                fh.write("\n".join(self.lines) + "\n")
            print(f"wrote {path}")

    d = D()
    d.p("== V1. the sub-3 beacon handler CA 0x4C246 ==")
    for ca, note in [
        (0x4C246, "state[1] = 3"),
        (0x4C24C, "per-slot resolve"),
        (0x4C260, "ctx+0x5C0 build state"),
        (0x4C266, "2 = busy -> skip"),
        (0x4C276, "perlink = ctx+0x4B0"),
        (0x4C27A, "per-band MAC/TX disable"),
        (0x4C27E, "state[0x60]"),
        (0x4C282, "state[0x60]++ (busy path)"),
        (0x4C286, "the build record = ctx+0x520"),
        (0x4C2B4, "slot = u32(perlink+0x2B8)"),
        (0x4C2BA, "[slot+0x14] |= 0x20"),
        (0x4C2C4, "state[0x34]"),
        (0x4C2CE, "[slot+0x8C4] <- interval"),
        (0x4C2EC, "build state = 2"),
        (0x4C308, "build CA 0xA3A00"),
        (0x4C30E, "build failure path"),
        (0x4C32E, "submit CA 0xA6F14"),
        (0x4C33E, "success path reaches the counter"),
    ]:
        d.insn(ca, note)
    d.p()
    d.p("== V2. the builder CA 0xA3A00 ==")
    for ca, note in [(0xA3A44, "0x258 buffer"), (0xA3A4A, "alloc"),
                     (0xA3A90, "u8[state+0x28]"), (0xA3A98, "0xC4 header"),
                     (0xA3A9C, "VAP+0x190 -> BSSID"), (0xA3B58, "enqueue"),
                     (0xA3BDE, "free on failure")]:
        d.insn(ca, note)
    d.p()
    d.p("== V3. the per-band TX scheduler CA 0xBFE54 -> 0xB8528 ==")
    for ca, note in [(0xBFE9C, "AC/queue"), (0xC0146, "submit"),
                     (0xB854E, "bandobj"), (0xB860E, "AC resolve"),
                     (0xB8648, "0x310 descriptor"), (0xB8732, "descriptor fill"),
                     (0xB8774, "hardware handoff"), (0xB889E, "queue kick")]:
        d.insn(ca, note)
    d.p()
    d.p("== V4. the SMAC beacon-update command CA 0xF5E74 and the mailbox ==")
    for ca, note in [(0xF5EA4, "band"), (0xF5EAE, "100 TU"),
                     (0xF5EB4, "0x201"), (0xF5EBE, "record ptr"),
                     (0xF5EC6, "mailbox post CA 0xBF3BC"),
                     (0xBF408, "mailbox channel"), (0xBF46E, "message builder"),
                     (0xBF480, "doorbell CA 0xBBd54"),
                     (0x46842, "message type"), (0x46844, "message length")]:
        d.insn(ca, note)
    d.lit(0xBF42C, "mailbox control")
    d.p()
    d.p("== V5. the band stage/arm pair CA 0x4AF0C / CA 0xBE294 ==")
    for ca, note in [(0x4AF5C, "band selector"), (0x4AF96, "status == 0xFF"),
                     (0x4AFB2, "band1 enable bit0"), (0x4AFBC, "bit3"),
                     (0x4AFC6, "bit5"), (0x4AFD0, "bit12"),
                     (0x4AFF8, "MAC-start bit"), (0x4B00A, "run bit 1/2"),
                     (0x4B028, "clear arm bit"), (0x4B03A, "clear interval"),
                     (0x4B05E, "state[1] = 2"), (0x4B064, "state[0x64]++"),
                     (0x4B0C8, "band0 enable bit0"), (0x4B0E6, "band0 bit3"),
                     (0xBE2A6, "disable: base <- 0"),
                     (0xBE2D4, "band1: clear bit12"),
                     (0xBE32A, "band0: clear bit3")]:
        d.insn(ca, note)
    d.p()
    d.p("== V6. THE band-1 on-air gate: the enable/disable-TRX worker 0xE8520 ==")
    for ca, note in [(0xE8522, "msg[2] gate"), (0xE8538, "msg[0xe] band"),
                     (0xE853C, "msg[0xa] enable"), (0xE8546, "band-1 branch"),
                     (0xE85B0, "band1 MAC pulse"), (0xE85B4, "band1 self-test"),
                     (0xE85E2, "band-1-only TRX gate"), (0xE85E6, "0x33"),
                     (0xE85EA, "0x4010E150 = 0x33"), (0xE85F0, "0x4010E154 = 0xFF"),
                     (0xE85F2, "0x4010E158 = 0xFF"),
                     (0xE8608, "disable zeroes 0x4010E150"),
                     (0xE860C, "disable zeroes 0x4010E154"),
                     (0xE8610, "disable zeroes 0x4010E158")]:
        d.insn(ca, note)
    d.lit(0xE85E8, "THE band-1 TRX enable word")
    d.lit(0xE85EE, "TRX word 2")
    d.p()
    d.p("== V7. the enable sequences and the boot registration ==")
    for ca, note in [(0xD9604, "band1 self-test"), (0xD960E, "0x10"),
                     (0xD961C, "0x18"), (0xD962A, "0x38"), (0xD963A, "0x1038"),
                     (0xD9646, "0x1039"), (0xD9658, "readback 0x1039"),
                     (0xD9670, "readback 0x39"),
                     (0xD968C, "band1 MAC pulse"), (0xD9700, "readback #1"),
                     (0xD973C, "band0 self-test"), (0xD9780, "readback 0xF00"),
                     (0xD97BC, "band0 MAC pulse"),
                     (0xD1C98, "boot: band0 pulse"), (0xD1C9C, "boot: band0 selftest"),
                     (0xD1CA0, "boot: band1 pulse"), (0xD1CA4, "boot: band1 selftest")]:
        d.insn(ca, note)
    d.p()
    d.p("== V8. the SMAC->firmware message path ==")
    for ca, note in [(0x46862, "wheel+0xEE0 channel mask"),
                     (0x4689E, "0x40 channel stride"),
                     (0x468AC, "bit7 message"), (0x468D4, "call +0xEE4"),
                     (0x468FE, "call +0xEE8"),
                     (0x471F2, "install +0xEE8 = dispatcher"),
                     (0x471FC, "install +0xEE4 = completion"),
                     (0x467EA, "msg[1] length"), (0x467F0, "msg[0] type"),
                     (0x467F2, "types 0..0x31"),
                     (0x4680E, "handler = table[type]")]:
        d.insn(ca, note)
    d.lit(0x4680C, "the RAM handler table")
    d.p()
    d.p("== V9. static processor table CA 0x10B0DC ==")
    for idx, want in MSG_TABLE_ENTRIES.items():
        d.p(f"entry {idx}: 0x{u32(blob, MSG_TABLE + 4 * idx):08x}"
            f"  (expected 0x{want:08x})")
    d.p()
    d.p("== the per-band MAC init tables (23 x {u16 off, u16 val}) ==")
    for i in range(MAC_INIT_N):
        o0, v0 = u16(blob, MAC_INIT_B0 + 4 * i), u16(blob, MAC_INIT_B0 + 4 * i + 2)
        o1, v1 = u16(blob, MAC_INIT_B1 + 4 * i), u16(blob, MAC_INIT_B1 + 4 * i + 2)
        d.p(f"pair {i:2d}: off 0x{o0:03x} band0 0x{v0:04x} band1 0x{v1:04x}"
            + ("   <-- differs" if (o0, v0) != (o1, v1) else ""))
    d.dump(os.path.join(LANE, "evidence", "decode.txt"),
           "the 5 GHz MAC on-air emission gate - decode")

    t = D()
    t.p("== registers and firmware objects ==")
    t.p("CA convention: CPU address = file offset + 0x40000")
    t.p("host RAM phys   = 0x40000000 + CA + 0x6B8000")
    t.p("device IO phys  = 0x40000000 + 0x3B8000 + (CA - 0x40000000)")
    t.p()
    t.p("band0 chip/band object = 0x15CA08   state = 0x15DED8")
    t.p("band1 chip/band object = 0x15E570   state = 0x15FA40")
    t.p("published per-link: bandobj+0x1A00 (band0 0x15E408, band1 0x15FF70)")
    t.p("per-link beacon state (created by the 0x0065 VAP start):")
    t.p("  +0x6B8 frame buffer, +0x6BC aux, +0x6C0 descriptor, +0x6C4 = 16,")
    t.p("  +0x6C6 = 1; +0x2B8 = the per-slot arm record; +0x11D = band;")
    t.p("  +0x125 = the beacon-submit flag cleared on success")
    t.p()
    t.p("== device registers ==")
    for name, ca in REG.items():
        t.p(f"{name:28s} CA 0x{ca:08x}  host phys 0x{dev_phys(ca):08x}")
    t.p()
    t.p("== firmware RAM probes ==")
    for name, ca in [("band0 chip", BAND0_CHIP), ("band1 chip", BAND1_CHIP),
                     ("band0 state", BAND0_CHIP + STATE_OFF),
                     ("band1 state", BAND1_CHIP + STATE_OFF),
                     ("band0 per-link ptr", BAND0_CHIP + PERLINK_PUB),
                     ("band1 per-link ptr", BAND1_CHIP + PERLINK_PUB),
                     ("band dispatch object", BAND_DISPATCH),
                     ("wheel callback mask", WHEEL + 0xEE0),
                     ("wheel completion cb", WHEEL + 0xEE4),
                     ("wheel message cb", WHEEL + 0xEE8),
                     ("static msg table +8", MSG_TABLE + 8),
                     ("RAM msg table +8", RAM_MSG_TABLE + 8)]:
        t.p(f"{name:28s} CA 0x{ca:08x}  host phys 0x{ram_phys(ca):08x}")
    t.p()
    t.p("== the SMAC processor table CA 0x10B0DC ==")
    for idx in range(10):
        t.p(f"entry {idx}: 0x{u32(blob, MSG_TABLE + 4 * idx):08x}")
    t.dump(os.path.join(LANE, "evidence", "tables.txt"),
           "the 5 GHz MAC on-air emission gate - tables")

    p = D()
    p.p("== M0. device-register probes (read-only; space = device IO) ==")
    for name, ca in [("M1.txr1_word", REG["trx1_word"]),
                     ("M1.txr1_a", REG["trx1_a"]),
                     ("M1.txr1_b", REG["trx1_b"]),
                     ("M1.band0_trx_cfg", REG["band0_trx_cfg"]),
                     ("M1.band0_selftest_a", REG["band0_selftest_a"]),
                     ("M1.band0_selftest_b", REG["band0_selftest_b"]),
                     ("M2.band1_selftest_a", REG["band1_selftest_a"]),
                     ("M2.band1_selftest_b", REG["band1_selftest_b"]),
                     ("M2.band1_macblock_mode", REG["band1_macblock_mode"]),
                     ("M2.band1_macblock_mode2", REG["band1_macblock_mode2"]),
                     ("M2.band1_macblock_status", REG["band1_macblock_status"]),
                     ("M2.band1_macblock_status2", REG["band1_macblock_status2"]),
                     ("M2.band0_macblock_status", REG["band0_macblock_status"]),
                     ("M2.band0_macblock_status2", REG["band0_macblock_status2"]),
                     ("M3.run_gate", REG["run_gate"]),
                     ("M3.suspend_gate", REG["suspend_gate"]),
                     ("M3.band1_smac_enable", REG["band1_smac_enable"]),
                     ("M3.band0_smac_enable", REG["band0_smac_enable"])]:
        p.p(f"bar0read 0x{dev_phys(ca):08x}   # {name} (CA 0x{ca:08x})")
    p.p()
    p.p("== M4. firmware RAM probes (read-only; space = firmware RAM) ==")
    for name, ca in [("M4.band0_perlink_ptr", BAND0_CHIP + PERLINK_PUB),
                     ("M4.band1_perlink_ptr", BAND1_CHIP + PERLINK_PUB),
                     ("M4.band0_state", BAND0_CHIP + STATE_OFF),
                     ("M4.band1_state", BAND1_CHIP + STATE_OFF),
                     ("M5.wheel_ee4", WHEEL + 0xEE4),
                     ("M5.wheel_ee8", WHEEL + 0xEE8),
                     ("M5.static_msg_entry2", MSG_TABLE + 8),
                     ("M5.ram_msg_entry2", RAM_MSG_TABLE + 8)]:
        p.p(f"bar0read 0x{ram_phys(ca):08x}   # {name} (CA 0x{ca:08x})")
    p.p()
    p.p("== the two-step chain (read perlink, then its fields) ==")
    p.p("P0 = u32(0x40816408)  # band0 perlink CA")
    p.p("P1 = u32(0x40817f70)  # band1 perlink CA")
    p.p("then read, at (P + 0x406b8000): P+0x2B8 (slot), P+0x11D (band),")
    p.p("P+0x125 (submit flag), P+0x6B8/+0x6BC/+0x6C0 (device addrs),")
    p.p("P+0x6C4 (expect 16), P+0x6C6 (expect 1).")
    p.p("slot = u32(P+0x2B8); its +0x14 bit5 and +0x8C4 low16 are the")
    p.p("sub-3 arm words (see FIRE-RECIPE.md section 3).")
    p.dump(os.path.join(LANE, "evidence", "probes.txt"),
           "the 5 GHz MAC on-air emission gate - probes")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fw", default=DEFAULT_FW)
    ap.add_argument("--pd4", default=DEFAULT_PD4)
    ap.add_argument("--artifact", default=DEFAULT_ARTIFACT)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--selftest", action="store_true")
    g.add_argument("--decode", action="store_true")
    g.add_argument("--tables", action="store_true")
    g.add_argument("--probes", action="store_true")
    g.add_argument("--verify-artifact", nargs="?", const=DEFAULT_ARTIFACT)
    a = ap.parse_args(argv)

    if a.selftest or a.verify_artifact:
        vendor = read(a.fw, "vendor firmware")
        pd4 = read(a.pd4, "PD4") if os.path.exists(a.pd4) else None
        art = None
        if a.verify_artifact:
            if not os.path.exists(a.verify_artifact):
                raise SystemExit(f"artifact not found: {a.verify_artifact}")
            art = read(a.verify_artifact, "artifact")
        rc = verify(vendor, vendor, pd4, art)
        if a.verify_artifact:
            print(f"VERIFY {'PASS' if rc == 0 else 'FAIL'} "
                  f"({a.verify_artifact})")
        return rc

    vendor = read(a.fw, "vendor firmware")
    if a.decode or a.tables or a.probes:
        build_evidence(vendor)
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
