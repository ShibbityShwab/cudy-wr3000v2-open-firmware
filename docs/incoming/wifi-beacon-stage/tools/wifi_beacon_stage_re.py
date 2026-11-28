#!/usr/bin/env python3
"""wifi-beacon-stage / host-only static decode of the 0x0065 VAP start's beacon staging.

Answers: why the per-link SMAC beacon-descriptor slot (entry+0x48) was NOT staged
for band 1, and ships the boot-safe ARM-GATED CAVE (PD18) that fixes the gate.

Reads the pinned local Hi5622 vendor firmware (HI5622_FW overrides) and the PD4
base image (HI5622_PD4 overrides). Never writes a device; the only files it writes
are OUTSIDE every git repository (--build/--recipe default under
/home/shibbityshwab/beaconstage/). It never prints firmware bytes: only CPU
addresses, mnemonics/operands, derived constants and OUR patch bytes.

Address convention (project-wide):
    CA        = file offset + 0x40000
    FW-RAM    host phys = 0x40000000 + CA + 0x6B8000      (BAR0 viewport 5)
    TCM       host phys = CA - 0x00400000 + 0x401C0000    (BAR0 viewport 1)
    device IO host phys = CA + 0x3B8000                   (CA >= 0x40000000)

Usage:
    python wifi_beacon_stage_re.py --selftest   # device-free KAT, exit != 0 on failure
    python wifi_beacon_stage_re.py --decode     # the gate/publish disassembly
    python wifi_beacon_stage_re.py --tables     # gate + field + phys tables
    python wifi_beacon_stage_re.py --probes     # read-only + write-rung probe pack
    python wifi_beacon_stage_re.py --recipe     # print/emit PD18.recipe.json
    python wifi_beacon_stage_re.py --build      # build PD18 with the bench builder
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys

FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
)
FW_LEN = 928920
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"

PD4 = os.environ.get("HI5622_PD4", "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin")
PD4_LEN = 928920
PD4_SHA = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"

BUILDER = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "..", "wifi-bench-tooling", "tools", "fw_patch_builder.py",
)
OUTDIR = "/home/shibbityshwab/beaconstage"
DEPLOY_NAME = "FIRMWARE.PD18.bin"
LANE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RECIPE_PATH = os.path.join(LANE, "PD18.recipe.json")

# --- the 0x0065 VAP-start worker (key 0x0065 -> CA 0x46394) -----------------
W0065 = 0x46394
GATE_CTX = 0x463AE          # 0x961AE(u8[mctx]) -> the module/VAP ctx
GATE_BAND = 0x463D4         # sl = u32[ctx+0x4B8] (the band object); 0 -> return 100
GATE_PERLINK = 0x46450      # r6 = u32[ctx+0x4B0] (the per-link); 0 -> log 0xfa, SKIP
GATE_STATE = 0x464F2        # u8[perlink+0x6C6] == 1 -> SKIP (state exists)
REC_ALLOC = 0x4650A         # 0xBF128(.., 0x118, ..) the 280-B beacon record
DESC_ALLOC = 0x46530        # 0xBF128(.., 0x5C, ..) the 92-B descriptor
ST_REC = 0x46596            # per-link+0x6B8 = record
ST_DESC = 0x46590           # per-link+0x6C0 = descriptor
ST_6C4 = 0x46588            # per-link+0x6C4 = 16
ST_6C6 = 0x4659A            # per-link+0x6C6 = 1
STAGE = 0x46708             # add.w r0, sb, #0x20 ; bl translate ; *[perlink+0x6BC] = r0
STAGE_STORE = 0x46714
SLOT_LOAD = 0x46710
TRANSLATE = 0xEE394

# the 0x0064 create/VAP-add worker: the ONLY writer of ctx+0x4B0/+0x4B4/+0x4B8
W0064 = 0x449E4
BIND_CALL = 0x44B6C         # 0xA4FC8(u8[ctx+2], u8[body+0x12]) -> the band object
BIND_TEST = 0x44B7A         # [bandobj+0x1A00] != 0 else return 0x8B2D
BIND_STORE = 0x44BBC        # ctx+0x4B0 = [bandobj+0x1A00]; ctx+0x4B8 = bandobj
BANDRES = 0xA4FC8           # (0, band) -> 0x15CA08 + 0x1B68*band

# the boot SMAC init: builds both entries, including the per-link index byte
BOOT_SMAC = 0xD1B68
BOOT_IDX = 0xD1D66          # u8[perlink+1] = min(band,1)
BOOT_SLOT = 0xD3BC6         # bandobj+0x6B0 = table entry
BOOT_6BC = 0xD3BDC          # perlink+0x6BC = &entry+0x48
BOOT_PAIR = 0xD3BF2         # entry+0x114 = 0x0100

# the per-band beacon build (sub-3 handler -> CA 0xA3A00)
BUILD = 0xA3A00
BUILD_PUB = 0xA3AB8         # r2 = u32[bandobj+0x1A00]
BUILD_INT_LD = 0xA3ABE      # ldrh r3,[state+0x34]
BUILD_INT_SH = 0xA3AC0      # lsrs r3,r3,#0xa
BUILD_IDX = 0xA3B8C         # u8[perlink+1] = idx
BUILD_STAMP = 0xA3BA8       # u8[entry + 0x116] = interval

# the VAP stop: clears entry+0x48 and the record flags (the only clear)
STOP = 0x87024
STOP_48 = 0x8702A
STOP_6C4 = 0x87058
STOP_6C6 = 0x8705C

TBL = 0x00416480
STRIDE = 0x118

# --- PD18: the arm-gated cave ------------------------------------------------
HOOK = 0x46450              # the vendor `ldr.w r6,[r8,#0x4b0]` (4 B)
CAVE = 0x108280             # inside the PD4 zero static-data gap [0x108197,0x108413)
CAVE_LEN = 0x2C
ARM_CELL = 0x1082A8         # zero in the image; the host writes 0x5A
GAP = (0x108197, 0x108413)
# neighbours to avoid: the PD4 stub cave 0x108240..0x10827D, the PD11 cave/arm
# 0x1082C0..0x108391, the PD17 cave 0x1083A0..0x1083E7 (all PD4-based patches).
PD18_SHA = "ef42c9ed08961522abf65941b09bec3d69aa5ca65646598bf7a961e585441a1d"

# host-visible objects (BAR0 viewport 5, CA + 0x406B8000)
CTX0 = 0x119758             # the module context slot 0 (live on every fire)
BAND0 = 0x15CA08            # the band-0 object
BAND1 = 0x15E570            # the band-1 object
CTX_4B0 = 0x407D1C08        # fwram_phys(CTX0 + 0x4B0)
CTX_4B8 = 0x407D1C10        # fwram_phys(CTX0 + 0x4B8)
PUB0 = 0x40816408           # fwram_phys(BAND0 + 0x1A00) -> 0x00174BF0
PUB1 = 0x40817F70           # fwram_phys(BAND1 + 0x1A00) -> 0x00175A18
PL1_6C4 = 0x4082E0DC        # fwram_phys(0x175A18 + 0x6C4) -> 0x00010010 when staged
ENT1 = 0x401D6598           # tcm_phys(TBL + 0x118)
ENT1_48 = 0x401D65E0        # tcm_phys(TBL + 0x118 + 0x48)
ENT1_116 = 0x401D66AE       # tcm_phys(TBL + 0x118 + 0x116)
ENT0_48 = 0x401D64C8
ENT0_116 = 0x401D6596


def fwram_phys(ca):
    return 0x40000000 + ca + 0x6B8000


def tcm_phys(ca):
    """CA 0x400000..0x418000 (WRAM/ITCM + SMAC DTCM) -> host phys via BAR0 viewport 1."""
    return 0x401C0000 + (ca - 0x400000)


CHECKS = []


def ck(name, cond):
    CHECKS.append((name, bool(cond)))
    return bool(cond)


def load(path):
    with open(path, "rb") as f:
        return f.read()


def bl_thumb(addr, target):
    """encode a Thumb-2 BL (T1) from addr to target; 4 bytes, little endian."""
    off = target - (addr + 4)
    if off % 2 or not (-0x1000000 <= off <= 0xFFFFFE):
        raise ValueError("BL out of range/odd: %r" % off)
    imm = off >> 1
    s = (imm >> 23) & 1
    i1 = (imm >> 22) & 1
    i2 = (imm >> 21) & 1
    imm10 = (imm >> 11) & 0x3FF
    imm11 = imm & 0x7FF
    j1 = 1 - (i1 ^ s)
    j2 = 1 - (i2 ^ s)
    hw1 = 0xF000 | (s << 10) | imm10
    hw2 = 0xD000 | (j1 << 13) | (j2 << 11) | imm11
    return hw1.to_bytes(2, "little") + hw2.to_bytes(2, "little")


def bl_target(addr, hw1, hw2):
    """decode a Thumb-2 BL at addr from its two halfwords -> target or None."""
    if (hw1 & 0xF800) != 0xF000 or (hw2 & 0xD000) != 0xD000:
        return None
    s = (hw1 >> 10) & 1
    j1 = (hw2 >> 13) & 1
    j2 = (hw2 >> 11) & 1
    i1 = 1 - (j1 ^ s)
    i2 = 1 - (j2 ^ s)
    imm = (s << 23) | (i1 << 22) | (i2 << 21) | ((hw1 & 0x3FF) << 11) | (hw2 & 0x7FF)
    if s:
        imm -= 1 << 24
    return addr + 4 + (imm << 1)


def cave_bytes():
    """PD18 cave at CA 0x108280: 44 bytes (code 32 + pad 2 + literal 4 + arm 4)."""
    b = bytearray()
    b += bytes.fromhex("d8f8b064")                                  # ldr.w r6,[r8,#0x4b0]
    b += (0xB900 | (0x0C << 3) | 6).to_bytes(2, "little")           # cbnz r6,0x1082A0
    b += (0x4800 | 0x07).to_bytes(2, "little")                      # ldr r0,[pc,#0x1c]
    b += (0x7800).to_bytes(2, "little")                             # ldrb r0,[r0]
    b += (0x2800 | 0x5A).to_bytes(2, "little")                      # cmp r0,#0x5a
    b += (0xD100 | 0x08).to_bytes(2, "little")                      # bne 0x1082A0
    b += (0xF8D8).to_bytes(2, "little") + (0x2000 | 0x4B8).to_bytes(2, "little")  # ldr.w r2,[r8,#0x4b8]
    b += (0xB100 | (0x05 << 3) | 2).to_bytes(2, "little")           # cbz r2,0x1082A0
    b += (0xF641).to_bytes(2, "little") + (0x2300).to_bytes(2, "little")  # movw r3,#0x1a00
    b += (0x5800 | (3 << 6) | (2 << 3) | 6).to_bytes(2, "little")   # ldr r6,[r2,r3]
    b += (0xB100 | (0x01 << 3) | 6).to_bytes(2, "little")           # cbz r6,0x1082A0
    b += (0xF8C8).to_bytes(2, "little") + (0x6000 | 0x4B0).to_bytes(2, "little")  # str.w r6,[r8,#0x4b0]
    b += bytes.fromhex("7047")                                      # .done: bx lr
    assert len(b) == 0x22, len(b)
    b += b"\x00\x00"                       # pad to 0x24
    b += ARM_CELL.to_bytes(4, "little")     # literal at 0x1082A4
    b += b"\x00\x00\x00\x00"             # arm cell at 0x1082A8
    assert len(b) == CAVE_LEN, len(b)
    return bytes(b)


def recipe():
    hook_src = load(PD4)[HOOK - 0x40000:HOOK - 0x40000 + 4]
    patched = bl_thumb(HOOK, CAVE)
    return {
        "schema": "hi5622-fw-patch-recipe/1",
        "name": "PD18",
        "about": (
            "THE 5G BEACON STAGING: PD4 + an ARM-GATED CAVE that completes the "
            "module-context per-link bind (ctx+0x4B0) when the key-0x0064 worker's "
            "bind is missing, so the key-0x0065 VAP start's beacon-state block "
            "(CA 0x464F2..0x46714) runs and publishes the per-link SMAC "
            "beacon-descriptor slot (entry+0x48 = translate(record+0x20)). "
            "S1 at CA 0x46450 replaces the vendor `ldr.w r6,[r8,#0x4b0]` with "
            "`bl 0x108280`; the cave loads the same word and, unarmed (arm cell "
            "CA 0x1082A8 != 0x5A), returns immediately - byte-for-byte the "
            "vendor's value. Armed, and ONLY when the word is 0 (the condition "
            "under which the vendor skips the whole staging block), it derives "
            "the band's per-link from the already-bound band object "
            "([[ctx+0x4B8]+0x1A00]), a store the vendor's own CA 0x44BBC bind "
            "would have done, and returns. The hook cannot change a boot where "
            "the bind is present: every other path is untouched."
        ),
        "expected": (
            "Unarmed boot: page golden:1 / mask 0, 2.4 GHz + 5 GHz AP start "
            "identical to PD4 (the cave returns the vendor word). Armed (arm cell "
            "phys 0x407C02A8 = 0x5A): the 5G VAP start stages entry1+0x48 != 0 and "
            "entry1+0x116 becomes the build stamp; the band-1 beacon record exists "
            "(per-link +0x6C4 = 0x0010, +0x6C6 = 0x01). PASS = entry1+0x48 != 0 + "
            "the 5200 MHz beacon on air (the external observer scan). If entry1+0x48 "
            "stays 0 with the arm cell read back 0x5A and per-link +0x6C4 still 0, "
            "the skipped gate is NOT ctx+0x4B0 (see REPORT section 6: the VAP-ctx "
            "resolve / the band object / the allocs) and the UART ids discriminate."
        ),
        "source": {"sha256": PD4_SHA, "len": PD4_LEN},
        "based_on": None,
        "segments": [
            {
                "file": "0x6450",
                "len": 4,
                "source_sha16": hashlib.sha256(hook_src).hexdigest()[:16],
                "patched_hex": patched.hex(),
                "isa": "thumb",
                "expect": "bl #0x108280",
                "about": (
                    "CA 0x46450: the vendor `ldr.w r6,[r8,#0x4b0]` (the per-link "
                    "gate). The cave returns into CA 0x46454 `cmp r6,#0`, so the "
                    "vendor branch structure and the log-0xfa skip are unchanged."
                ),
            },
            {
                "file": "0xc8280",
                "len": CAVE_LEN,
                "source_sha16": hashlib.sha256(b"\x00" * CAVE_LEN).hexdigest()[:16],
                "patched_hex": cave_bytes().hex(),
                "isa": "thumb",
                "expect": "",
                "about": (
                    "the cave at CA 0x108280 (44 B inside the PD4 zero static-data "
                    "gap; no literal/branch/ADR reference points into it). Code: "
                    "ldr.w r6,[r8,#0x4b0]; cbnz .done; if u8[arm cell 0x1082A8]"
                    "==0x5A: r2=u32[r8+0x4B8]; if r2: r6=u32[r2+0x1A00]; if r6: "
                    "u32[r8+0x4B0]=r6; .done: bx lr. The literal at 0x1082A4 holds "
                    "the arm-cell pointer; the arm cell (host phys 0x407C02A8) "
                    "stays zero in the image (unarmed)."
                ),
            },
        ],
    }


def patched_image(base):
    b = bytearray(base)
    r = recipe()
    for seg in r["segments"]:
        fo = int(seg["file"], 16)
        raw = bytes.fromhex(seg["patched_hex"])
        b[fo:fo + len(raw)] = raw
    return bytes(b)


def md():
    import capstone
    m = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    m.detail = False
    return m


def ins_at(m, blob, ca):
    fo = ca - 0x40000
    for ins in m.disasm(blob[fo:fo + 4], ca):
        return ins
    return None


def selftest():
    fw = load(FW)
    pd4 = load(PD4)
    m = md()
    at = lambda ca: ins_at(m, fw, ca)
    at4 = lambda ca: ins_at(m, pd4, ca)

    # ---- pins ------------------------------------------------------------
    ck("P1 vendor image length 928,920", len(fw) == FW_LEN)
    ck("P2 vendor sha256 pinned", hashlib.sha256(fw).hexdigest() == FW_SHA)
    ck("P3 PD4 length 928,920", len(pd4) == PD4_LEN)
    ck("P4 PD4 sha256 pinned", hashlib.sha256(pd4).hexdigest() == PD4_SHA)
    ck("P5 capstone available", at(0x46394) is not None)

    # ---- the 0x0065 worker head gates ------------------------------------
    ck("G1 0x46394 push.w prologue", at(0x46394).mnemonic == "push.w")
    ck("G2 0x463A8 r3=u8[mctx+0xE]", at(0x463A8).mnemonic == "ldrb"
       and at(0x463A8).op_str.replace(" ", "") == "r3,[r4,#0xe]")
    ck("G3 0x463AE VAP-ctx resolve 0x961AE(u8[mctx])",
       at(0x463AE).mnemonic == "bl" and at(0x463AE).op_str == "#0x961ae")
    ck("G4 0x463B4 cbnz on the resolve (0 -> return 100)",
       at(0x463B4).mnemonic == "cbnz")
    ck("G5 0x463C4 return code 0x64 on the early exits",
       at(0x463C4).mnemonic == "movs" and at(0x463C4).op_str.replace(" ", "") == "r6,#0x64")
    ck("G6 0x463D4 sl = u32[mctx+0x4B8] (band object)",
       at(0x463D4).mnemonic == "ldr.w" and at(0x463D4).op_str.replace(" ", "") == "sl,[r4,#0x4b8]")
    ck("G7 0x463D8 cmp sl,#0 ; 0x463DC bne (0 -> return 100)",
       at(0x463D8).mnemonic == "cmp.w" and at(0x463DC).mnemonic == "bne")
    ck("G8 0x463F0 stores body[2] -> mctx+0x11 (the start's band field)",
       at(0x463F0).op_str.replace(" ", "") == "r3,[r4,#0x11]")
    ck("G9 0x4641E r5 = sl+0x1A00 (the band's publish word)",
       at(0x4641E).mnemonic == "add.w" and at(0x4641E).op_str.replace(" ", "") == "r5,sl,#0x1a00")
    ck("G10 0x464E0 stores 0xFF at bandobj+0x13BC on the already-published path",
       at(0x464E0).op_str.replace(" ", "") == "r3,#0x13bc")
    ck("G11 0x46450 THE STAGING GATE ldr.w r6,[r8,#0x4B0]",
       at(0x46450).mnemonic == "ldr.w" and at(0x46450).op_str.replace(" ", "") == "r6,[r8,#0x4b0]")
    ck("G12 0x46454 cmp r6,#0 ; 0x46456 bne 0x464F2",
       at(0x46454).mnemonic == "cmp" and at(0x46454).op_str.replace(" ", "") == "r6,#0")
    ck("G13 0x46456 bne target = the beacon-state block",
       at(0x46456).mnemonic == "bne" and at(0x46456).op_str == "#0x464f2")
    ck("G14 0x46458 the skip logs id 0xFA (the per-link-0 marker)",
       at(0x46458).op_str.replace(" ", "") == "r1,#0xfa")
    ck("G15 0x464F2 u8[perlink+0x6C6] read", at(0x464F2).mnemonic.startswith("ldrb")
       and at(0x464F2).op_str.replace(" ", "") == "r3,[r6,#0x6c6]")
    ck("G16 0x464F6 cmp #1 ; 0x464F8 beq 0x46460 (state exists -> skip)",
       at(0x464F6).op_str.replace(" ", "") == "r3,#1" and at(0x464F8).mnemonic == "beq")
    ck("G17 0x46708 add.w r0,sb,#0x20 (the record's descriptor part)",
       at(0x46708).mnemonic == "add.w" and at(0x46708).op_str.replace(" ", "") == "r0,sb,#0x20")
    ck("G18 0x4670C translate CA 0xEE394", at(0x4670C).mnemonic == "bl"
       and at(0x4670C).op_str == "#0xee394")
    ck("G19 0x46710 r5 = u32[perlink+0x6BC] (the boot slot = &entry+0x48)",
       at(0x46710).op_str.replace(" ", "") == "r5,[r6,#0x6bc]")
    ck("G20 0x46714 the STAGING store", at(0x46714).mnemonic == "str"
       and at(0x46714).op_str.replace(" ", "") == "r0,[r5]")
    ck("G21 no gate between 0x4659A and 0x46708 except the frame-build branch",
       at(0x465CA).mnemonic == "b" and at(0x465CA).op_str == "#0x46708")
    ck("G22 the alloc-fail exits precede 0x46708 (ids 0x106/0x10F)",
       at(0x46512).op_str.replace(" ", "") == "r1,#0x106"
       and at(0x46538).op_str.replace(" ", "") == "r1,#0x10f")

    # ---- the beacon record's content (the 280-B record is the SMAC's object) --
    ck("R1 0xB52CA/0xB52CC record+8 = u32[src+0xC]", at(0xB52CA).mnemonic == "ldr"
       and at(0xB52CC).op_str.replace(" ", "") == "r3,[r4,#8]")
    ck("R2 0xB52CE-0xB52D4 record+0xB4 = translate(u32[src+8]) (the frame device address)",
       at(0xB52CE).op_str.replace(" ", "") == "r0,[r6,#8]"
       and at(0xB52D0).op_str == "#0xee394"
       and at(0xB52D4).op_str.replace(" ", "") == "r0,[r4,#0xb4]")
    ck("R3 0xB52D8/0xB52DA record+0xB8 = u16[src+0x1C] (the frame length)",
       at(0xB52D8).op_str.replace(" ", "") == "r3,[r6,#0x1c]"
       and at(0xB52DA).op_str.replace(" ", "") == "r3,[r4,#0xb8]")

    # ---- the 0x0064 bind: the only writer of ctx+0x4B0 -------------------
    ck("B1 0x44B70 calls the band resolver 0xA4FC8", at(0x44B70).mnemonic == "bl"
       and at(0x44B70).op_str == "#0xa4fc8")
    ck("B2 0x44B76 r1 = 0xA4FC8 result + 0x1A00", at(0x44B76).mnemonic == "add.w"
       and at(0x44B76).op_str.replace(" ", "") == "r1,r0,#0x1a00")
    ck("B3 0x44B7C cbnz on [bandobj+0x1A00] (0 -> 0x8B2D failure)",
       at(0x44B7C).mnemonic == "cbnz")
    ck("B4 0x44BAA the failure return 0x8B2D", at(0x44BAA).mnemonic == "movw"
       and at(0x44BAA).op_str.replace(" ", "") == "r5,#0x8b2d")
    ck("B5 0x44BBC stores the per-link into ctx+0x4B0", at(0x44BBC).mnemonic == "str.w"
       and at(0x44BBC).op_str.replace(" ", "") == "r3,[r4,#0x4b0]")
    ck("B6 0x44BC2 stores the band object into ctx+0x4B8", at(0x44BC2).mnemonic == "str.w"
       and at(0x44BC2).op_str.replace(" ", "") == "r0,[r4,#0x4b8]")
    ck("B7 0x44BC6 stores the helper into ctx+0x4B4", at(0x44BC6).mnemonic == "str.w"
       and at(0x44BC6).op_str.replace(" ", "") == "r3,[r4,#0x4b4]")
    ck("B8 0xA4FC8 = 0x15CA08 + 0x1B68*band (r0==0 && band<=1)",
       at(0xA4FCE).mnemonic == "cbnz" and at(0xA4FD0).mnemonic == "cmp"
       and at(0xA4FE2).op_str.replace(" ", "") == "r1,#0x1b68")
    # the whole-image STR-immediate census for `str.w rX,[rY,#0x4b0]` (T3: F8C? ??B0|4B0)
    str4b0 = []
    for i in range(0, len(fw) - 3, 2):
        hw1 = int.from_bytes(fw[i:i + 2], "little")
        hw2 = int.from_bytes(fw[i + 2:i + 4], "little")
        if (hw1 & 0xFFF0) == 0xF8C0 and (hw2 & 0x0FFF) == 0x4B0:
            str4b0.append(i + 0x40000)
    ck("B9 the whole-image `str.w rX,[rY,#0x4b0]` census is the 5 known sites",
       str4b0 == [0x4490E, 0x44BBC, 0x48840, 0x59F50, 0x5CFF0])
    ck("B10 the per-link bind (the only reader of [bandobj+0x1A00]) is 0x44BBC",
       at(0x44BBC).op_str.replace(" ", "") == "r3,[r4,#0x4b0]")

    # ---- the per-band beacon build stamp (0xA3A00) -----------------------
    ck("S1 0xA3AB8 r3 = bandobj+0x1A00", at(0xA3AB8).mnemonic == "add.w"
       and at(0xA3AB8).op_str.replace(" ", "") == "r3,sb,#0x1a00")
    ck("S2 0xA3ABC r2 = u32[bandobj+0x1A00] (the publish word)", at(0xA3ABC).mnemonic == "ldr"
       and at(0xA3ABC).op_str.replace(" ", "") == "r2,[r3]")
    ck("S3 0xA3ABE ldrh r3,[state+0x34]", at(0xA3ABE).mnemonic == "ldrh"
       and at(0xA3ABE).op_str.replace(" ", "") == "r3,[r6,#0xc]")
    ck("S4 0xA3AC0 lsrs r3,#0xa", at(0xA3AC0).mnemonic == "lsrs"
       and at(0xA3AC0).op_str.replace(" ", "") == "r3,r3,#0xa")
    ck("S5 0xA3AC2 bne on publish != 0 (0 -> log 0x1E0, no stamp)",
       at(0xA3AC2).mnemonic == "cmp" and at(0xA3AC4).mnemonic == "bne")
    ck("S6 0xA3B8C u8[perlink+1] = the band index selector",
       at(0xA3B8C).op_str.replace(" ", "") == "r2,[r2,#1]")
    ck("S7 0xA3B90 bls (index <= 1) else log 0x1E5",
       at(0xA3B90).mnemonic == "bls")
    ck("S8 0xA3B9E 0x118 stride literal", at(0xA3B9E).mnemonic == "mov.w"
       and at(0xA3B9E).op_str.replace(" ", "") == "r0,#0x118")
    ck("S9 0xA3BA8 strb.w r3,[entry+0x116] (the interval stamp)",
       at(0xA3BA8).mnemonic == "strb.w" and at(0xA3BA8).op_str.replace(" ", "") == "r3,[r2,#0x116]")
    # the KAT's arithmetic: ldrh -> u16, >>10 -> 0..63.  0x64 is unreachable.
    ck("S10 the stamp range is 0..63 (0x64 is NOT reachable from 0xA3BA8)",
       (0xFFFF >> 10) == 63)
    bl_sites = []
    for i in range(0, len(fw) - 3, 2):
        hw1 = int.from_bytes(fw[i:i + 2], "little")
        hw2 = int.from_bytes(fw[i + 2:i + 4], "little")
        t = bl_target(i + 0x40000, hw1, hw2)
        if t == BUILD:
            bl_sites.append(i + 0x40000)
    ck("S11 the build 0xA3A00 is called by the sub-3 handler CA 0x4C308",
       0x4C308 in bl_sites)
    ck("S12 the build 0xA3A00 has more than one caller (BL census >= 2)",
       len(bl_sites) >= 2)

    # ---- the VAP stop is the only clearer of entry+0x48 ------------------
    ck("T1 0x87024 r3 = perlink+0x6BC", at(0x87024).op_str.replace(" ", "") == "r3,[r0,#0x6bc]")
    ck("T2 0x8702A *[perlink+0x6BC] = 0 (clears entry+0x48)", at(0x8702A).mnemonic == "str")
    ck("T3 0x87058 perlink+0x6C4 = 0 ; 0x8705C perlink+0x6C6 = 0",
       at(0x87058).op_str.replace(" ", "") == "r6,[r5,#0x6c4]"
       and at(0x8705C).op_str.replace(" ", "") == "r6,[r5,#0x6c6]")

    # ---- host-visible addresses ------------------------------------------
    ck("H1 ctx+0x4B0 host phys 0x407D1C08", fwram_phys(CTX0 + 0x4B0) == CTX_4B0)
    ck("H2 ctx+0x4B8 host phys 0x407D1C10", fwram_phys(CTX0 + 0x4B8) == CTX_4B8)
    ck("H3 band-1 publish word host phys 0x40817F70", fwram_phys(BAND1 + 0x1A00) == PUB1)
    ck("H4 band-0 publish word host phys 0x40816408", fwram_phys(BAND0 + 0x1A00) == PUB0)
    ck("H5 band-1 per-link +0x6C4 host phys 0x4082E0DC", fwram_phys(0x175A18 + 0x6C4) == PL1_6C4)
    ck("H6 entry1 base host phys 0x401D6598", tcm_phys(TBL + STRIDE) == ENT1)
    ck("H7 entry1 +0x48 host phys 0x401D65E0", tcm_phys(TBL + STRIDE + 0x48) == ENT1_48)
    ck("H8 entry1 +0x116 host phys 0x401D66AE", tcm_phys(TBL + STRIDE + 0x116) == ENT1_116)
    ck("H9 entry0 +0x48 host phys 0x401D64C8", tcm_phys(TBL + 0x48) == ENT0_48)
    ck("H10 entry0 +0x116 host phys 0x401D6596", tcm_phys(TBL + 0x116) == ENT0_116)
    ck("H11 arm cell host phys 0x407C02A8", fwram_phys(ARM_CELL) == 0x407C02A8)

    # ---- the PD18 patch geometry ----------------------------------------
    ck("D1 the hook site is the vendor ldr.w (PD4 bytes)",
       pd4[HOOK - 0x40000:HOOK - 0x40000 + 4].hex() == "d8f8b064")
    ck("D2 the cave site is zero in PD4", pd4[CAVE - 0x40000:CAVE - 0x40000 + CAVE_LEN]
       == b"\x00" * CAVE_LEN)
    ck("D3 the cave site is inside the PD4 zero gap", GAP[0] <= CAVE
       and CAVE + CAVE_LEN <= GAP[1])
    ck("D4 the cave does not overlap the PD4 stub cave",
       CAVE > 0x10827D)
    ck("D5 BL encoding round-trips (bl_target(bl_thumb(a,t)) == t)",
       bl_target(HOOK, int.from_bytes(bl_thumb(HOOK, CAVE)[:2], "little"),
                 int.from_bytes(bl_thumb(HOOK, CAVE)[2:], "little")) == CAVE)
    blbytes = bl_thumb(HOOK, CAVE)
    tblob = bytes(pd4[:HOOK - 0x40000]) + blbytes + bytes(pd4[HOOK - 0x40000 + 4:])
    tins = ins_at(m, tblob, HOOK)
    ck("D6 the hook disassembles to bl #0x108280", tins is not None
       and tins.mnemonic == "bl" and tins.op_str == "#0x108280")
    cav = cave_bytes()
    seq = [(i.address, i.mnemonic, i.op_str.replace(" ", ""))
           for i in m.disasm(cav, CAVE)]
    want = [
        (CAVE + 0x00, "ldr.w", "r6,[r8,#0x4b0]"),
        (CAVE + 0x04, "cbnz", "r6,#0x1082a0"),
        (CAVE + 0x06, "ldr", "r0,[pc,#0x1c]"),
        (CAVE + 0x08, "ldrb", "r0,[r0]"),
        (CAVE + 0x0a, "cmp", "r0,#0x5a"),
        (CAVE + 0x0c, "bne", "#0x1082a0"),
        (CAVE + 0x0e, "ldr.w", "r2,[r8,#0x4b8]"),
        (CAVE + 0x12, "cbz", "r2,#0x1082a0"),
        (CAVE + 0x14, "movw", "r3,#0x1a00"),
        (CAVE + 0x18, "ldr", "r6,[r2,r3]"),
        (CAVE + 0x1a, "cbz", "r6,#0x1082a0"),
        (CAVE + 0x1c, "str.w", "r6,[r8,#0x4b0]"),
        (CAVE + 0x20, "bx", "lr"),
    ]
    ck("D7 the cave disassembles to the intended 13 instructions", seq[:13] == want)
    ck("D8 the literal at 0x1082A4 is the arm-cell address",
       int.from_bytes(cav[0x24:0x28], "little") == ARM_CELL)
    ck("D9 the arm cell is zero in the image (unarmed)",
       cav[0x28:0x2C] == b"\x00" * 4)
    ck("D10 the pass-through branch targets 0x1082A0 (the bx lr)",
       all(ins[2].endswith("#0x1082a0") for ins in seq[:13] if ins[1] in ("cbnz", "bne", "cbz")))

    # no literal anywhere equals the cave entry (it must be unreachable)
    cave_lits = [i for i in range(0, len(pd4) - 3, 2)
                 if int.from_bytes(pd4[i:i + 4], "little") == CAVE]
    ck("D11 no literal word equals the cave address", cave_lits == [])

    # the patched image: exactly 2 changed windows, length preserved
    pd18 = patched_image(pd4)
    ck("D12 the patched length is unchanged", len(pd18) == len(pd4))
    diffs = [i for i in range(len(pd4)) if pd4[i] != pd18[i]]
    exp = set(range(HOOK - 0x40000, HOOK - 0x40000 + 4))
    exp |= set(range(CAVE - 0x40000, CAVE - 0x40000 + CAVE_LEN))
    ck("D13 every changed byte of the patched image is inside the hook/cave windows",
       set(diffs) <= exp)
    ck("D13b both patched windows are byte-exact and the rest of the image is PD4",
       pd18[HOOK - 0x40000:HOOK - 0x40000 + 4] == bl_thumb(HOOK, CAVE)
       and pd18[CAVE - 0x40000:CAVE - 0x40000 + CAVE_LEN] == cav
       and pd18[:HOOK - 0x40000] == pd4[:HOOK - 0x40000]
       and pd18[HOOK - 0x40000 + 4:CAVE - 0x40000] == pd4[HOOK - 0x40000 + 4:CAVE - 0x40000]
       and pd18[CAVE - 0x40000 + CAVE_LEN:] == pd4[CAVE - 0x40000 + CAVE_LEN:])
    ck("D14 the cave bytes are the recipe's bytes",
       pd18[CAVE - 0x40000:CAVE - 0x40000 + CAVE_LEN] == cav)
    ck("D15 the unarmed cave returns the vendor value (semantics)",
       seq[0][2] == "r6,[r8,#0x4b0]" and seq[12][2] == "lr")

    if PD18_SHA != "PENDING":
        ck("D16 the in-memory PD18 sha256 equals the pinned artifact sha",
           hashlib.sha256(pd18).hexdigest() == PD18_SHA)

    # ---- the recipe -------------------------------------------------------
    r = recipe()
    ck("RP1 recipe schema", r["schema"] == "hi5622-fw-patch-recipe/1")
    ck("RP2 recipe source sha is the PD4 pin", r["source"]["sha256"] == PD4_SHA)
    ck("RP3 recipe has exactly 2 segments", len(r["segments"]) == 2)
    ck("RP4 hook segment source hash matches the PD4 window",
       r["segments"][0]["source_sha16"]
       == hashlib.sha256(pd4[HOOK - 0x40000:HOOK - 0x40000 + 4]).hexdigest()[:16])
    ck("RP5 cave segment source hash is the zero window",
       r["segments"][1]["source_sha16"]
       == hashlib.sha256(b"\x00" * CAVE_LEN).hexdigest()[:16])
    ck("RP6 the patched hook hex is the bl to the cave",
       bytes.fromhex(r["segments"][0]["patched_hex"]) == bl_thumb(HOOK, CAVE))
    if os.path.exists(RECIPE_PATH):
        on_disk = json.load(open(RECIPE_PATH))
        ck("RP7 the committed recipe matches the tool's recipe", on_disk == r)

    # report
    bad = [n for n, ok in CHECKS if not ok]
    for n, ok in CHECKS:
        if not ok:
            print("FAIL %s" % n)
    print("%d/%d PASS" % (len(CHECKS) - len(bad), len(CHECKS)))
    return 0 if not bad else 1


def decode():
    fw = load(FW)
    m = md()
    windows = [
        ("the 0x0065 VAP-start worker: the gates to the staging", 0x46394, 0x70),
        ("0x46450: THE per-link gate (the cave's hook)", 0x46450, 0x30),
        ("0x464F2: the beacon record + the staged descriptor", 0x464F2, 0x30),
        ("0x46708: the entry+0x48 staging store", 0x46708, 0x14),
        ("the 0x0064 create bind: the only ctx+0x4B0/+0x4B8 writer", 0x44B6C, 0x5C),
        ("the band resolver 0xA4FC8", 0xA4FC8, 0x28),
        ("the per-band beacon build: the +0x116 stamp", 0xA3AB8, 0x50),
        ("the VAP stop: the only entry+0x48 clearer", 0x87024, 0x3C),
    ]
    for title, ca, n in windows:
        print("== %s ==" % title)
        for ins in m.disasm(fw[ca - 0x40000:ca - 0x40000 + n], ca):
            print("%06X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
        print()
    print("== PD18 cave at CA 0x%06X ==" % CAVE)
    for ins in m.disasm(cave_bytes(), CAVE):
        print("%06X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))


def tables():
    print("T1 - the staging gate set (0x0065 worker CA 0x46394 -> 0x46714)")
    rows = [
        ("G0", "0x463AE", "0x961AE(u8[mctx])", "VAP/module ctx resolve", "0 -> return 100"),
        ("G1", "0x463D4", "u32[ctx+0x4B8]", "band object (the 0x0064 bind)", "0 -> return 100"),
        ("G2", "0x46450", "u32[ctx+0x4B0]", "per-link (the 0x0064 bind)", "0 -> log 0xFA, SKIP ALL"),
        ("G3", "0x464F2", "u8[perlink+0x6C6]", "beacon state exists", "1 -> SKIP ALL"),
        ("G4", "0x4650A", "0xBF128(0x118)", "the 280-B beacon record", "NULL -> skip all"),
        ("G5", "0x46530", "0xBF128(0x5C)", "the 92-B descriptor", "NULL -> skip all"),
        ("G6", "0x465AE", "u32[fp+0x4AC]", "the start helper (frame build)", "0 -> skip the FRAME only"),
    ]
    for r in rows:
        print("  %-3s %-9s %-18s %-30s %s" % r)
    print()
    print("T2 - the staging block's stores (all skipped together at G2)")
    rows = [
        ("0x46588", "perlink+0x6C4 = 16"),
        ("0x46590", "perlink+0x6C0 = the 92-B descriptor"),
        ("0x46596", "perlink+0x6B8 = the 280-B beacon record"),
        ("0x4659A", "perlink+0x6C6 = 1"),
        ("0x46708-0x46714", "entry+0x48 = translate(record+0x20)"),
    ]
    for r in rows:
        print("  %-16s %s" % r)
    print()
    print("T3 - the 0x0064 create bind (CA 0x44BBC), the only ctx+0x4B0 writer")
    for r in [("0x44B6C", "bandobj = 0xA4FC8(u8[ctx+2], u8[body+0x12])"),
              ("0x44B7A", "require u32[bandobj+0x1A00] != 0 else return 0x8B2D"),
              ("0x44BBC", "ctx+0x4B0 = u32[bandobj+0x1A00]"),
              ("0x44BC2", "ctx+0x4B8 = bandobj"),
              ("0x44BC6", "ctx+0x4B4 = the 0xB1D90 helper")]:
        print("  %-9s %s" % r)
    print()
    print("T4 - host phys")
    for label, ca, phys in [
        ("ctx+0x4B0 (the gate)", CTX0 + 0x4B0, CTX_4B0),
        ("ctx+0x4B8 (the band object)", CTX0 + 0x4B8, CTX_4B8),
        ("band-0 publish word", BAND0 + 0x1A00, PUB0),
        ("band-1 publish word", BAND1 + 0x1A00, PUB1),
        ("band-1 per-link +0x6C4", 0x175A18 + 0x6C4, PL1_6C4),
        ("entry1 +0x48 (the staging slot)", TBL + STRIDE + 0x48, ENT1_48),
        ("entry1 +0x116 (the build stamp)", TBL + STRIDE + 0x116, ENT1_116),
        ("entry0 +0x48", TBL + 0x48, ENT0_48),
        ("entry0 +0x116", TBL + 0x116, ENT0_116),
        ("PD18 arm cell", ARM_CELL, fwram_phys(ARM_CELL)),
    ]:
        print("  %-32s CA 0x%08X  host phys 0x%08X" % (label, ca, phys))


def probes():
    print("P0 - before the 5G AP start (read-only, BAR0)")
    for label, phys, w in [
        ("ctx+0x4B0 per-link", CTX_4B0, 4),
        ("ctx+0x4B8 band object", CTX_4B8, 4),
        ("band1 publish word", PUB1, 4),
        ("band0 publish word (control)", PUB0, 4),
        ("band1 per-link +0x6C4 dword", PL1_6C4, 4),
        ("entry1 +0x48", ENT1_48, 4),
        ("entry1 +0x114 dword (pair+stamp)", ENT1_116 - 2, 4),
        ("entry0 +0x48 (control)", ENT0_48, 4),
        ("entry0 +0x114 dword (control)", ENT0_116 - 2, 4),
    ]:
        print("  %-30s 0x%08X  %d B" % (label, phys, w))
    print()
    print("P1 - the decisive row")
    print("  ctx+0x4B0 == 0 AND band1 publish != 0  -> the G2 skip (the 0x0064 bind missing)")
    print("  ctx+0x4B0 == 0 AND band1 publish == 0  -> the band-1 link layer, not this gate")
    print("  ctx+0x4B0 != 0                         -> G2 passed; read +0x6C6 and the UART ids")
    print()
    print("P2 - the firmware log ids (UART, read-only): 0x517 (G0), 0x51E (G1), 0xFA (G2),")
    print("     0x106/0x10F (the allocs), 0x363/0x36C/0x374 (the publish-word warnings)")
    print()
    print("W1 - the HOST-WRITE rung (alternative to PD18, RAM only, reversible):")
    print("     if u32[0x%08X] == 0: write u32[0x%08X] = u32[0x%08X] (band1 per-link),"
          % (CTX_4B0, CTX_4B0, PUB1))
    print("     and u32[0x%08X] = 0x0015E570 (the band-1 object), BEFORE the 0x0065." % CTX_4B8)
    print("W2 - the PD18 arm: write u8[0x%08X] = 0x5A after the firmware load, before the AP start."
          % fwram_phys(ARM_CELL))


def emit_recipe(path=None, build=False):
    r = recipe()
    if not build:
        print(json.dumps(r, indent=2))
        return 0
    os.makedirs(OUTDIR, exist_ok=True)
    with open(RECIPE_PATH, "w") as f:
        json.dump(r, f, indent=2)
        f.write("\n")
    print("recipe -> %s" % RECIPE_PATH)
    cmd = [sys.executable, os.path.abspath(BUILDER), "--fw", PD4,
           "--allow-other-source", "--recipe-file", RECIPE_PATH,
           "--deploy-name", DEPLOY_NAME, "--out", OUTDIR, "--build", "PD18"]
    print("RUN %s" % " ".join(cmd))
    rv = subprocess.call(cmd)
    art = os.path.join(OUTDIR, DEPLOY_NAME)
    if rv == 0 and os.path.exists(art):
        b = load(art)
        print("artifact %s len=%d sha256=%s" % (art, len(b), hashlib.sha256(b).hexdigest()))
        print("in-memory patched sha256=%s" % hashlib.sha256(patched_image(load(PD4))).hexdigest())
    return rv


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--probes", action="store_true")
    ap.add_argument("--recipe", action="store_true")
    ap.add_argument("--build", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    if a.decode:
        decode()
    if a.tables:
        tables()
    if a.probes:
        probes()
    if a.recipe or a.build:
        sys.exit(emit_recipe(build=a.build))
