#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""fw_emission_patch_re.py - PD6_5G verifier: the 5 GHz band1 beacon-emission patch.

Lane: wifi-fw-emission-patch (host-only, 2026-11-28).  Static decode + recipe
verification + device-free KAT for firmware patch PD6_5G.  It never contacts
the router, never writes a patched image into a git repository and never emits
vendor firmware bytes: the recipe/manifest evidence carries only offsets,
window hashes and OUR patch bytes.

PD6_5G (built on the PD4 base image, two 2-byte segments):
  S1 CA 0x5F556  'ldrh r1, [r3, #0x10]' -> 'movs r1, #0x64'
     in the key-0x0065 VAP-start worker's 0x5F450 template-publish chain, right
     before the firmware's 0xF5A18 beacon-interval writer (CA 0x5F55C).  The
     replaced load reads u16(VAP+0x10), which on the live band1 VAP record reads
     0xFFFF (the fire-3 artifact), so the last interval write of the
     ap_cfg -> 0x0006 -> 0x0065 -> 0x0242 ladder overwrote the per-band SMAC
     interval word [u32(bandobj+0x2A8)+0x80*idx+0xC] with 0xFFFF.
  S2 CA 0x4C750  'bne 0x4C778' -> 'nop'
     in the per-band common-timer callback CA 0x4C6DC.  The band-drive block
     (0x4C388 timer-node cancel + 0x4ADF8 event-0x1F publish) was gated on
     state[1]==3; the live state is 2 and the only writer of 3 is the
     firmware's internal event-0x1F sub-3 handler (CA 0x4C24A in CA 0x4C082),
     which the completed 5 GHz AP ladder never triggers.  S2 is additive: the
     drive block runs for every non-zero pre-start state and state 3 still
     behaves exactly as before.

Decode evidence carried by the KAT:
  * the event-0x1F path (0x4ADF8 -> dispatch table CA 0x10CCB4/0x10CCB8 ->
    handler CA 0x4C082 -> state[1]=3 at CA 0x4C24A -> the next common-timer
    callback drives) - the state machine's intended cadence bootstrap;
  * the whole-image/region census of the band-state byte state[1]: writers
    {boot=0, 0x4AF0C=2, 0x4C3FC=1, 0x4C3AC=0, 0x0242-stop=0, event-handler=3};
  * the 0xF5A18 interval writer with exactly three callers, the 0x0065 chain
    call being the last one in the fire-3 ladder.

Usage (host-only):
    .provision-venv/bin/python tools/fw_emission_patch_re.py --selftest
    .provision-venv/bin/python tools/fw_emission_patch_re.py --decode
    .provision-venv/bin/python tools/fw_emission_patch_re.py --tables
    .provision-venv/bin/python tools/fw_emission_patch_re.py --verify-artifact [FILE]
Options: --fw PATH, --pd4-recipe PATH, --artifact PATH, --manifest PATH.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

try:  # capstone is required for the decode/KAT evidence; .provision-venv has 5.0.7
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_OP_REG
    HAVE_CAPSTONE = True
except Exception:  # pragma: no cover - reported as a skipped check
    HAVE_CAPSTONE = False
    ARM_OP_IMM = ARM_OP_MEM = ARM_OP_REG = None

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
INCOMING = os.path.dirname(LANE)

DEFAULT_FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
)
DEFAULT_PD4_RECIPE = os.path.join(INCOMING, "wifi-irq-unmask", "PD4.recipe.json")
DEFAULT_ARTIFACT = "/home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin"
DEFAULT_MANIFEST = "/home/shibbityshwab/fwpatch5g/manifest.json"
RECIPE = os.path.join(LANE, "PD6-5G.recipe.json")

# ---- pins -----------------------------------------------------------------
VENDOR_SHA256 = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
VENDOR_LEN = 928920
IMG_LEN = 928920
PD4_SHA256 = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PD6_SHA256 = "6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1"
CPU_BASE = 0x40000

# the two PD6_5G segments
S1 = {
    "name": "S1 interval",
    "file": 0x1F556, "cpu": 0x5F556,
    "src": bytes.fromhex("198a"), "sha16": "21e37e09a6134865",
    "patch": bytes.fromhex("6421"),
    "src_dec": "ldrh r1, [r3, #0x10]", "patch_dec": "movs r1, #0x64",
}
S2 = {
    "name": "S2 drive gate",
    "file": 0xC750, "cpu": 0x4C750,
    "src": bytes.fromhex("12d1"), "sha16": "9bdf4d7fd293e379",
    "patch": bytes.fromhex("00bf"),
    "src_dec": "bne #0x4c778", "patch_dec": "nop",
}
SEGMENTS = [S1, S2]
PD6_DIFF_OFFSETS = sorted([S1["file"] + i for i in range(2)] + [S2["file"] + i for i in range(2)])

# S1: the 0x0065 worker's template-publish chain (CA 0x5F450)
CHAIN_STORES = [
    (0x5F54A, "strh.w r2, [r4, #0x4a6]"),
    (0x5F54E, "str.w r5, [r4, #0x4a0]"),
    (0x5F552, "str.w r6, [r4, #0x49c]"),
]
CHAIN_HELPER = (0x5F558, "ldr.w r0, [r4, #0x4ac]")
CHAIN_CALL = (0x5F55C, "bl #0xf5a18")

# the firmware's beacon-interval writer CA 0xF5A18 and its three callers
F5A18_SITES = [
    (0xF5A1E, "cmp r4, #0xf"),
    (0xF5A24, "cmp r2, #2"),
    (0xF5A40, "bl #0xf4f48"),
    (0xF5A4A, "ldr.w r3, [r0, #0x2a8]"),
    (0xF5A4E, "add.w r3, r3, r4, lsl #7"),
    (0xF5A54, "bfi r2, r5, #0, #0x10"),
    (0xF5A58, "str r2, [r3, #0xc]"),
]
F5A18_CALLERS = [0x5F55C, 0x8534E, 0x855E0]
APCFG_GATE = (0x84F1A, "bne.w #0x85344")
APCFG_LOAD = (0x8534C, "ldrh r1, [r3, #0x10]")
APCFG_CALL = (0x8534E, "bl #0xf5a18")
B0006_MIRROR = (0x855CA, "str.w r3, [r4, #0xdb8]")
B0006_VALUE = (0x855DC, "uxth.w r1, r8")
B0006_CALL = (0x855E0, "bl #0xf5a18")

# S2: the common-timer callback CA 0x4C6DC, its state[0xb] re-arm gate and drive
CB_GATE_LOAD = (0x4C74C, "ldrb r3, [r4, #1]")
CB_GATE_CMP = (0x4C74E, "cmp r3, #3")
CB_BRANCH = (0x4C750, "bne #0x4c778")
DRIVE_BLOCK = [
    (0x4C752, "ldrb r3, [r4, #4]"),
    (0x4C768, "mov r0, r4"),
    (0x4C76A, "bl #0x4c388"),
    (0x4C772, "strb r3, [r4, #8]"),
    (0x4C774, "bl #0x4adf8"),
]
REARM_GATE = [(0x4C780, "ldrb r3, [r4, #0xb]"), (0x4C782, "cmp r3, #1"),
              (0x4C784, "beq #0x4c7aa")]
REARM_TAIL = [(0x4C790, "ldrb r1, [r4, #5]"), (0x4C794, "subs r1, #0xc"),
              (0x4C79C, "b.w #0x4b120")]

# the event-0x1F cadence path
EVENT_POST_ID = (0x4AE1E, "movs r1, #0x1f")
EVENT_POST_STORE = (0x4AE28, "strb r1, [r0, #6]")
EVENT_TABLE_KEY_CA = 0x10CCB4
EVENT_TABLE_HANDLER_CA = 0x10CCB8
EVENT_TABLE_KEY = 0x1F
EVENT_HANDLER = 0x4C082
EVENT_HANDLER_WORD = 0x0004C083          # Thumb pointer stored in the table
HANDLER_DISPATCH = [(0x4C0EA, "ldrb r3, [r6, #0xc]"), (0x4C0EC, "cmp r3, #3"),
                    (0x4C0EE, "bne.w #0x4c344")]
HANDLER_SUB2 = [(0x4C344, "cmp r3, #2"), (0x4C346, "bne.w #0x4c160"),
                (0x4C34E, "bl #0x4af0c")]
HANDLER_SET_3 = [(0x4C246, "movs r3, #3"), (0x4C248, "mov r0, r7"),
                 (0x4C24A, "strb r3, [r5, #1]")]
BOOT_STATE0B = (0x48E84, "strb r2, [r7, #0xb]")
BOOT_R2_ZERO = (0x48E86, "movs r2, #0")
BOOT_STATE1 = (0x48E9E, "strb r2, [r7, #1]")
ACTION_INSTALL = (0x48EEE, "str r1, [r3, #8]")   # r3 = bandobj+0x14E0 -> state+0x18
ACTION_LITERAL_CA = 0x49128                     # word 0x0004B149 (Thumb pointer)
WHEEL_ACTION_ENTRY = (0x4B148, "push {r4, lr}")
WHEEL_ACTION_TICK = [(0x4B180, "ldrb r3, [r4, #8]"),
                     (0x4B186, "strb r3, [r4, #8]"),
                     (0x4B188, "bl #0x4adf8")]

# state[1] writers (band state struct chip+0x14D0)
STATE_REGION = (0x4A000, 0x4C800)
STATE_WRITES = [
    (0x4B05E, 2, "0x4AF0C MAC start: state[1] = 2 (started)"),
    (0x4C4DC, 1, "0x4C3FC pre-start success: state[1] = 1"),
    (0x4C3F2, 0, "0x4C3AC finish: state[1] = 0"),
    (0x4C65E, 0, "0x0242 subcmd stop path: state[1] = 0"),
    (0x4C24A, 3, "event-0x1F sub-3 handler CA 0x4C082: state[1] = 3 (drive)"),
]
BOOT_STATE_WRITE = (0x48E9E, 0, "boot band init: state[1] = 0")
# byte-1 stores in the band module that belong to message builders, not chip+0x14D0
NON_STATE_BYTE1 = [
    (0x4B9EC, 0, "0x4B9xx message builder: r6=0 stored into the message buffer"),
    (0x4BB66, 0, "0x4BBxx message builder: r8 stored into the message buffer"),
]

# structural anchors
ENTRY_WORDS = (0x00, 0x08)
EXCP_RECORD = (0x08, 0x50)
HANDLER_TABLE = (0x50, 0x1000)
PD4_SEGMENTS = [(0x916A, 4), (0xC8240, 64)]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def read(path: str, what: str) -> bytes:
    if not os.path.isfile(path):
        raise SystemExit("%s not found: %s" % (what, path))
    with open(path, "rb") as f:
        return f.read()


def capstone():
    if not HAVE_CAPSTONE:
        return None
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    return md


def decode_at(blob: bytes, ca: int, ln: int = 4) -> str:
    """Decode exactly the first instruction at CA (never the next one)."""
    md = capstone()
    if md is None:
        return "skipped(no capstone)"
    for insn in md.disasm(blob[ca - CPU_BASE:ca - CPU_BASE + ln], ca):
        return ("%s %s" % (insn.mnemonic, insn.op_str)).strip()
    return "<undecoded>"


def assert_insn(blob: bytes, ca: int, want: str, checks: list, label: str) -> None:
    got = decode_at(blob, ca)
    checks.append(("%s @CA 0x%X == %r" % (label, ca, want), got == want, got))


def word_at(blob: bytes, ca: int) -> int:
    return int.from_bytes(blob[ca - CPU_BASE:ca - CPU_BASE + 4], "little")


def apply_segment(blob: bytes, seg: dict) -> bytes:
    out = bytearray(blob)
    out[seg["file"]:seg["file"] + len(seg["patch"])] = seg["patch"]
    return bytes(out)


def load_json(path: str, what: str) -> dict:
    if not os.path.isfile(path):
        raise SystemExit("%s not found: %s" % (what, path))
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


# ---------------------------------------------------------------------------
# recipe / build
# ---------------------------------------------------------------------------
def build_pd4(pristine: bytes, pd4_recipe: dict) -> bytes:
    out = bytearray(pristine)
    for seg in pd4_recipe["segments"]:
        off, ln = int(seg["file"]), int(seg["len"])
        patched = bytes.fromhex(seg["patched_hex"])
        if sha16(bytes(out[off:off + ln])) != seg["source_sha16"]:
            raise SystemExit("PD4 recipe window mismatch at file 0x%X" % off)
        if len(patched) != ln:
            raise SystemExit("PD4 recipe segment length mismatch at file 0x%X" % off)
        out[off:off + ln] = patched
    return bytes(out)


def expected_pd6(pristine: bytes, pd4_recipe: dict) -> bytes:
    out = build_pd4(pristine, pd4_recipe)
    for seg in SEGMENTS:
        out = apply_segment(out, seg)
    return out


def check_recipe(recipe: dict, checks: list) -> None:
    checks.append(("recipe: name PD6_5G", recipe.get("name") == "PD6_5G", recipe.get("name")))
    checks.append(("recipe: standalone base layer (based_on null)",
                   recipe.get("based_on") is None, recipe.get("based_on")))
    src = recipe.get("source") or {}
    checks.append(("recipe: source pin is the PD4 image sha256", src.get("sha256") == PD4_SHA256,
                   str(src.get("sha256"))[:16]))
    checks.append(("recipe: source len 928920", src.get("len") == IMG_LEN, src.get("len")))
    segs = recipe.get("segments") or []
    checks.append(("recipe: exactly two segments", len(segs) == 2, len(segs)))
    if len(segs) != 2:
        return
    for seg, want in zip(segs, SEGMENTS):
        tag = want["name"]
        checks.append(("recipe[%s]: file 0x%X" % (tag, want["file"]),
                       int(seg["file"]) == want["file"], seg["file"]))
        checks.append(("recipe[%s]: len 2" % tag, int(seg["len"]) == 2, seg["len"]))
        checks.append(("recipe[%s]: source_sha16 pinned" % tag,
                       seg["source_sha16"] == want["sha16"], seg["source_sha16"]))
        checks.append(("recipe[%s]: patched_hex %s" % (tag, want["patch"].hex()),
                       seg["patched_hex"] == want["patch"].hex(), seg["patched_hex"]))
        checks.append(("recipe[%s]: isa thumb" % tag, seg.get("isa") == "thumb", seg.get("isa")))
        checks.append(("recipe[%s]: expect matches decode %r" % (tag, want["patch_dec"]),
                       seg.get("expect") == want["patch_dec"], seg.get("expect")))


def check_site(checks: list) -> None:
    for seg in SEGMENTS:
        tag = seg["name"]
        checks.append(("%s: source window sha16 pinned" % tag,
                       sha16(seg["src"]) == seg["sha16"], sha16(seg["src"])))
        checks.append(("%s: source bytes %s" % (tag, seg["src"].hex()),
                       seg["src"] == bytes.fromhex(seg["src"].hex())))


def check_build(pristine: bytes, pd4: bytes, pd6: bytes, checks: list) -> None:
    checks.append(("KAT: PD4 base rebuilt from the vendor blob == pinned PD4 sha256",
                   sha256(pd4) == PD4_SHA256, sha256(pd4)[:16]))
    checks.append(("build: PD6_5G expected sha256 pin", sha256(pd6) == PD6_SHA256,
                   sha256(pd6)[:16]))
    diffs = [i for i, (a, b) in enumerate(zip(pd4, pd6)) if a != b]
    checks.append(("KAT: PD6_5G changes exactly four bytes (two 2-byte segments)",
                   diffs == PD6_DIFF_OFFSETS, "%d diffs %s" % (len(diffs), [hex(i) for i in diffs][:8])))
    checks.append(("KAT: image length unchanged (928920 B)",
                   len(pd6) == len(pristine) == IMG_LEN, "%d/%d" % (len(pd6), IMG_LEN)))
    lo, hi = ENTRY_WORDS
    checks.append(("KAT: live entry words (file 0x00..0x07) untouched",
                   pd6[lo:hi] == pristine[lo:hi] == pd4[lo:hi], pd6[lo:hi].hex()))
    lo, hi = EXCP_RECORD
    checks.append(("KAT: reserved exception-record area (file 0x08..0x4F) untouched",
                   pd6[lo:hi] == pristine[lo:hi] == pd4[lo:hi], pd6[lo:hi].hex()))
    lo, hi = HANDLER_TABLE
    checks.append(("KAT: live exception handler table (file 0x50..0xFFF) untouched",
                   pd6[lo:hi] == pristine[lo:hi] == pd4[lo:hi]))
    checks.append(("KAT: no segment touches a PD4 base window",
                   all(not (off <= seg["file"] < off + ln)
                       for seg in SEGMENTS for off, ln in PD4_SEGMENTS)))
    for seg in SEGMENTS:
        tag = seg["name"]
        checks.append(("KAT[%s]: patched bytes %s at file 0x%X"
                       % (tag, seg["patch"].hex(), seg["file"]),
                       pd6[seg["file"]:seg["file"] + 2] == seg["patch"],
                       pd6[seg["file"]:seg["file"] + 2].hex()))
        checks.append(("KAT[%s]: patched decode %r" % (tag, seg["patch_dec"]),
                       decode_at(pd6, seg["cpu"], 2) == seg["patch_dec"],
                       decode_at(pd6, seg["cpu"], 2)))
        checks.append(("KAT[%s]: source decode %r" % (tag, seg["src_dec"]),
                       decode_at(pd4, seg["cpu"]) == seg["src_dec"],
                       decode_at(pd4, seg["cpu"])))


# ---------------------------------------------------------------------------
# static decode evidence
# ---------------------------------------------------------------------------
def _resolve_stored_imm(insns: list, idx: int, src_reg: int):
    for k in range(idx - 1, max(idx - 11, -1), -1):
        insn = insns[k]
        try:
            ops = insn.operands
        except Exception:
            return None
        if insn.mnemonic in ("b", "bl", "bx", "blx", "cbz", "cbnz"):
            return None
        if insn.mnemonic in ("movs", "mov", "mov.w") and len(ops) == 2 \
                and ops[0].type == ARM_OP_REG and ops[0].reg == src_reg \
                and ops[1].type == ARM_OP_IMM:
            return ops[1].imm
        for o in ops:
            if o.type == ARM_OP_REG and o.reg == src_reg and insn.mnemonic not in (
                    "strb", "strb.w", "strh", "strh.w", "str", "str.w", "cmp", "cmn", "tst"):
                return None
    return None


def census_state_writers(blob: bytes, checks: list) -> list:
    """Census every write of the band-state byte state[1] in the band module.

    The band state struct is chip+0x14D0.  state[1] is the band state machine's
    stage byte: 0 idle/finished, 1 pre-started, 2 MAC-armed, 3 drive.  The live
    value after the fire-3 ladder is 2; the only writer of 3 is the firmware's
    internal event-0x1F sub-3 handler CA 0x4C24A.
    """
    md = capstone()
    if md is None:
        checks.append(("state census (no capstone)", False, "skipped"))
        return []
    md.skipdata = False
    lo, hi = STATE_REGION
    insns = list(md.disasm(blob[lo - CPU_BASE:hi - CPU_BASE], lo))
    checks.append(("state census: band module decoded (CA 0x%X..0x%X)" % (lo, hi),
                   len(insns) > 1000, "%d insns" % len(insns)))
    rows = []
    for idx, insn in enumerate(insns):
        if insn.mnemonic not in ("strb", "strb.w"):
            continue
        try:
            ops = insn.operands
        except Exception:
            continue
        if len(ops) != 2 or ops[0].type != ARM_OP_REG or ops[1].type != ARM_OP_MEM:
            continue
        if ops[1].mem.disp != 1:
            continue
        rows.append({"cpu": insn.address,
                     "value": _resolve_stored_imm(insns, idx, ops[0].reg)})
    return rows


def check_census(rows: list, checks: list) -> None:
    found = {(r["cpu"], r["value"]) for r in rows if r["value"] is not None}
    expected = {(ca, value) for ca, value, _ in STATE_WRITES}
    expected |= {(ca, value) for ca, value, _ in NON_STATE_BYTE1}
    checks.append(("state census: exactly the five state[1] stage writers + the two "
                   "message-builder byte-1 stores",
                   found == expected, "found %s" % sorted(found)))
    stage = {(ca, value) for ca, value, _ in STATE_WRITES}
    checks.append(("state census: the five state[1] stage writers are present",
                   stage <= found))
    values = {r["value"] for r in rows if r["value"] is not None}
    checks.append(("state census: state[1] stage values == {0,1,2,3}",
                   values == {0, 1, 2, 3}, "values %s" % sorted(values)))
    checks.append(("state census: state[1]=3 IS written (event-0x1F sub-3 handler "
                   "CA 0x4C24A) - the drive state is reachable, not dead",
                   (0x4C24A, 3) in found))
    for ca, value, why in STATE_WRITES:
        checks.append(("%s (CA 0x%X = %d)" % (why, ca, value), (ca, value) in found))


def check_interval_chain(blob: bytes, checks: list) -> None:
    for ca, want in F5A18_SITES:
        assert_insn(blob, ca, want, checks, "0xF5A18 beacon-interval writer")
    for ca, want in CHAIN_STORES:
        assert_insn(blob, ca, want, checks, "0x0065 template-publish chain store")
    assert_insn(blob, CHAIN_HELPER[0], CHAIN_HELPER[1], checks, "0x5F450 helper load")
    assert_insn(blob, CHAIN_CALL[0], CHAIN_CALL[1], checks, "0x5F450 -> 0xF5A18")
    for ca in F5A18_CALLERS:
        tgt = None
        md = capstone()
        if md is not None:
            for insn in md.disasm(blob[ca - CPU_BASE:ca - CPU_BASE + 4], ca):
                tgt = insn.mnemonic + " " + insn.op_str
                break
        checks.append(("0xF5A18 caller @CA 0x%X is a bl" % ca, tgt == "bl #0xf5a18", tgt))
    assert_insn(blob, APCFG_GATE[0], APCFG_GATE[1], checks, "0x0127 band!=0 tail gate")
    assert_insn(blob, APCFG_LOAD[0], APCFG_LOAD[1], checks, "0x0127 tail: VAP+0x10 load")
    assert_insn(blob, APCFG_CALL[0], APCFG_CALL[1], checks, "0x0127 tail -> 0xF5A18")
    assert_insn(blob, B0006_MIRROR[0], B0006_MIRROR[1], checks, "0x0006 band+0xDB8 mirror")
    assert_insn(blob, B0006_VALUE[0], B0006_VALUE[1], checks, "0x0006 body value -> u16")
    assert_insn(blob, B0006_CALL[0], B0006_CALL[1], checks, "0x0006 -> 0xF5A18")


def check_drive_path(blob: bytes, checks: list) -> None:
    for ca, want in (CB_GATE_LOAD, CB_GATE_CMP, CB_BRANCH):
        assert_insn(blob, ca, want, checks, "0x4C6DC state[1] gate")
    for ca, want in DRIVE_BLOCK:
        assert_insn(blob, ca, want, checks, "0x4C6DC drive block")
    for ca, want in REARM_GATE:
        assert_insn(blob, ca, want, checks, "0x4C6DC re-arm gate (state[0xb])")
    for ca, want in REARM_TAIL:
        assert_insn(blob, ca, want, checks, "0x4C6DC re-arm tail (0x4B120)")
    assert_insn(blob, BOOT_STATE0B[0], BOOT_STATE0B[1], checks, "boot: state[0xb] = 1")
    assert_insn(blob, BOOT_R2_ZERO[0], BOOT_R2_ZERO[1], checks, "boot: r2 = 0")
    assert_insn(blob, BOOT_STATE1[0], BOOT_STATE1[1], checks, "boot: state[1] = 0")
    # the wheel action is installed at state+0x18 by the boot
    assert_insn(blob, ACTION_INSTALL[0], ACTION_INSTALL[1], checks, "boot: wheel action install")
    checks.append(("boot: wheel action literal CA 0x%X = 0x0004B149 (CA 0x4B148 Thumb)"
                   % ACTION_LITERAL_CA,
                   word_at(blob, ACTION_LITERAL_CA) == 0x0004B149,
                   "0x%08X" % word_at(blob, ACTION_LITERAL_CA)))
    assert_insn(blob, WHEEL_ACTION_ENTRY[0], WHEEL_ACTION_ENTRY[1], checks, "wheel action entry")
    for ca, want in WHEEL_ACTION_TICK:
        assert_insn(blob, ca, want, checks, "wheel action tick -> event publish")


def check_no_branch_into_sites(blob: bytes, checks: list) -> None:
    """A patch site must be pure fall-through: nothing may branch to it."""
    md = capstone()
    if md is None:
        checks.append(("branch-target census (no capstone)", False, "skipped"))
        return
    md.skipdata = True
    targets = {seg["cpu"] for seg in SEGMENTS} | {seg["cpu"] + 2 for seg in SEGMENTS}
    hits = {t: 0 for t in targets}
    for insn in md.disasm(blob, CPU_BASE):
        if not (insn.mnemonic.startswith("b") or insn.mnemonic in ("cbz", "cbnz")):
            continue
        try:
            ops = insn.operands
        except Exception:
            continue
        for o in ops:
            if o.type == ARM_OP_IMM and o.imm in hits:
                hits[o.imm] += 1
    checks.append(("KAT: no branch targets the patched addresses (pure fall-through)",
                   all(v == 0 for v in hits.values()),
                   {hex(k): v for k, v in hits.items() if v}))


def check_event_path(blob: bytes, checks: list) -> None:
    for ca, want in (EVENT_POST_ID, EVENT_POST_STORE):
        assert_insn(blob, ca, want, checks, "0x4ADF8 posts event id 0x1F")
    key = word_at(blob, EVENT_TABLE_KEY_CA)
    handler = word_at(blob, EVENT_TABLE_HANDLER_CA)
    checks.append(("event table CA 0x%X: key 0x1F -> handler 0x%08X (CA 0x4C082)"
                   % (EVENT_TABLE_KEY_CA, EVENT_HANDLER_WORD),
                   key == EVENT_TABLE_KEY and handler == EVENT_HANDLER_WORD,
                   "key=0x%X handler=0x%08X" % (key, handler)))
    for ca, want in HANDLER_DISPATCH:
        assert_insn(blob, ca, want, checks, "event handler 0x4C082 dispatch")
    for ca, want in HANDLER_SUB2:
        assert_insn(blob, ca, want, checks, "event handler sub-2 -> MAC start")
    for ca, want in HANDLER_SET_3:
        assert_insn(blob, ca, want, checks, "event handler sub-3 -> state[1] = 3")


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------
def run_selftest(args) -> int:
    checks: list = []
    pristine = read(args.fw, "vendor firmware")
    checks.append(("vendor blob: sha256 pin", sha256(pristine) == VENDOR_SHA256,
                   sha256(pristine)[:16]))
    checks.append(("vendor blob: length 928920", len(pristine) == VENDOR_LEN, len(pristine)))
    if sha256(pristine) != VENDOR_SHA256:
        print("FAIL: wrong vendor blob, aborting")
        return 2

    pd4_recipe = load_json(args.pd4_recipe, "PD4 recipe")
    checks.append(("PD4 recipe: schema hi5622-fw-patch-recipe/1, name PD4",
                   pd4_recipe.get("schema") == "hi5622-fw-patch-recipe/1"
                   and pd4_recipe.get("name") == "PD4"))
    pd4 = build_pd4(pristine, pd4_recipe)
    pd6 = expected_pd6(pristine, pd4_recipe)
    recipe = load_json(args.recipe, "PD6 recipe")
    check_recipe(recipe, checks)
    check_site(checks)
    check_build(pristine, pd4, pd6, checks)
    check_interval_chain(pristine, checks)
    check_drive_path(pristine, checks)
    check_event_path(pristine, checks)
    check_no_branch_into_sites(pristine, checks)
    rows = census_state_writers(pristine, checks)
    check_census(rows, checks)

    if args.artifact and os.path.isfile(args.artifact):
        art = read(args.artifact, "PD6 artifact")
        checks.append(("artifact: full-image byte-for-byte verify", art == pd6,
                       "differs" if art != pd6 else "all 928920 bytes match"))
        checks.append(("artifact: sha256 pin", sha256(art) == PD6_SHA256, sha256(art)[:16]))
        checks.append(("artifact: length 928920", len(art) == IMG_LEN, len(art)))
        for seg in SEGMENTS:
            checks.append(("artifact[%s]: patched bytes at file 0x%X"
                           % (seg["name"], seg["file"]),
                           art[seg["file"]:seg["file"] + 2] == seg["patch"]))
    else:
        checks.append(("artifact: %s present" % args.artifact, False, "missing"))
    check_manifest(args.manifest, checks)

    passed = 0
    for entry in checks:
        name, ok = entry[0], bool(entry[1])
        got = entry[2] if len(entry) > 2 else ""
        if ok:
            passed += 1
        else:
            print("FAIL: %s (got %r)" % (name, got))
    print("fw_emission_patch_re selftest: %d/%d PASS" % (passed, len(checks)))
    return 0 if passed == len(checks) else 1


def check_manifest(path: str, checks: list) -> None:
    if not os.path.isfile(path):
        checks.append(("manifest: present", False, path))
        return
    doc = load_json(path, "manifest")
    checks.append(("manifest: schema", doc.get("schema") == "hi5622-fw-patch-manifest/1",
                   doc.get("schema")))
    builds = [b for b in doc.get("builds", []) if b.get("patch") == "PD6_5G"]
    checks.append(("manifest: PD6_5G build present", len(builds) == 1, len(builds)))
    if builds:
        b = builds[0]
        checks.append(("manifest: out_sha256 pin", b.get("out_sha256") == PD6_SHA256,
                       str(b.get("out_sha256"))[:16]))
        checks.append(("manifest: deploy_name FIRMWARE.PD6_5G.bin",
                       b.get("deploy_name") == "FIRMWARE.PD6_5G.bin", b.get("deploy_name")))
        checks.append(("manifest: verified flag", b.get("verified") is True, b.get("verified")))
        checks.append(("manifest: two segments", len(b.get("segments", [])) == 2,
                       len(b.get("segments", []))))


def run_decode(args) -> int:
    pristine = read(args.fw, "vendor firmware")
    if sha256(pristine) != VENDOR_SHA256:
        raise SystemExit("vendor blob sha256 is not the pinned image")
    pd4 = build_pd4(pristine, load_json(args.pd4_recipe, "PD4 recipe"))
    pd6 = expected_pd6(pristine, load_json(args.pd4_recipe, "PD4 recipe"))
    print("PD6_5G decode evidence (host-only; CA = file + 0x40000)")
    print("")
    print("0. BASE CHAIN")
    print("   vendor FIRMWARE.bin  sha256 %s" % VENDOR_SHA256)
    print("   PD4 recipe rebuild   sha256 %s" % sha256(pd4))
    print("   PD6_5G               sha256 %s" % sha256(pd6))
    print("")
    print("1. S1 - THE 0x0065 TEMPLATE-PUBLISH CHAIN (CA 0x5F450), G17 store trio")
    print("   then the firmware's LAST interval write in the fire-3 ladder:")
    for ca, _ in CHAIN_STORES:
        print("   CA 0x%06X  %s" % (ca, decode_at(pristine, ca, 4)))
    print("   CA 0x%06X  %s   <-- SOURCE (reads u16(VAP+0x10)=0xFFFF)"
          % (S1["cpu"], decode_at(pristine, S1["cpu"], 2)))
    print("   CA 0x%06X  %s" % (CHAIN_HELPER[0], decode_at(pristine, CHAIN_HELPER[0], 4)))
    print("   CA 0x%06X  %s" % (CHAIN_CALL[0], decode_at(pristine, CHAIN_CALL[0], 4)))
    print("   patched: %s -> %s" % (decode_at(pristine, S1["cpu"], 2),
                                   decode_at(pd6, S1["cpu"], 2)))
    print("")
    print("2. THE INTERVAL WRITER CA 0xF5A18: per-band SMAC word")
    print("   [u32(bandobj+0x2A8) + 0x80*idx + 0xC]; callers CA "
          + ", 0x".join("%06X" % c for c in F5A18_CALLERS))
    for ca, _ in F5A18_SITES:
        print("   CA 0x%06X  %s" % (ca, decode_at(pristine, ca, 4)))
    print("   ladder order (fire 3): ap_cfg(0x0127) -> 0x0006 -> 0x0065 -> 0x0242")
    print("   the 0x0127 tail (band!=0) and the 0x0065 chain feed VAP+0x10; the")
    print("   0x0006 re-stage feeds the message body -> the 0x0065 chain is last")
    print("")
    print("3. S2 - THE COMMON-TIMER CALLBACK CA 0x4C6DC (state machine drive)")
    for ca, _ in (CB_GATE_LOAD, CB_GATE_CMP, CB_BRANCH):
        print("   CA 0x%06X  %s" % (ca, decode_at(pristine, ca, 4)))
    print("   CA 0x%06X  %s   <-- SOURCE (branch skips the block from live state 2)"
          % (S2["cpu"], decode_at(pristine, S2["cpu"], 2)))
    for ca, _ in DRIVE_BLOCK:
        print("   CA 0x%06X  %s" % (ca, decode_at(pristine, ca, 4)))
    print("   patched: %s -> %s" % (decode_at(pristine, S2["cpu"], 2),
                                   decode_at(pd6, S2["cpu"], 2)))
    print("   after the block the callback reaches the state[0xb] re-arm gate:")
    for ca, _ in REARM_GATE:
        print("   CA 0x%06X  %s" % (ca, decode_at(pristine, ca, 4)))
    print("")
    print("4. THE EVENT-0x1F CADENCE BOOTSTRAP (why the drive state 3 was missing)")
    print("   CA 0x%06X  %s" % (EVENT_POST_ID[0], decode_at(pristine, EVENT_POST_ID[0], 4)))
    print("   CA 0x%06X  %s   <-- event id byte 0x1F"
          % (EVENT_POST_STORE[0], decode_at(pristine, EVENT_POST_STORE[0], 4)))
    print("   dispatch table CA 0x%X: key=0x%X -> handler 0x%08X"
          % (EVENT_TABLE_KEY_CA, word_at(pristine, EVENT_TABLE_KEY_CA),
             word_at(pristine, EVENT_TABLE_HANDLER_CA)))
    for ca, _ in HANDLER_DISPATCH:
        print("   CA 0x%06X  %s" % (ca, decode_at(pristine, ca, 4)))
    for ca, _ in HANDLER_SUB2:
        print("   CA 0x%06X  %s" % (ca, decode_at(pristine, ca, 4)))
    for ca, _ in HANDLER_SET_3:
        print("   CA 0x%06X  %s   <-- state[1] = 3 (drive) on the sub-3 event"
              % (ca, decode_at(pristine, ca, 4)))
    print("   boot: state[0xb] = 1 (CA 0x%X) and the wheel action 0x4B148 is"
          % BOOT_STATE0B[0])
    print("   installed at state+0x18 (literal 0x0004B149 @CA 0x%X); the callback's"
          % ACTION_LITERAL_CA)
    print("   re-arm tail CA 0x4B120 is only reached when state[0xb] != 1")
    print("   => band1 (live state[1]=2) never publishes event 0x1F on its own,")
    print("      so state[1] never reaches 3 and the drive block never runs.")
    print("")
    print("5. THE state[1] STAGE-WRITER CENSUS (band module CA 0x4A000..0x4C800)")
    for ca, value, why in STATE_WRITES:
        print("   CA 0x%06X  state[1] = %d   %s" % (ca, value, why))
    print("   boot: CA 0x%X state[1] = 0 (idle)" % BOOT_STATE_WRITE[0])
    print("")
    print("6. RESULT")
    print("   PD4 base sha256 %s" % (sha256(pd4)))
    print("   PD6_5G   sha256 %s" % (sha256(pd6)))
    for seg in SEGMENTS:
        print("   %s file 0x%06X: %s -> %s (%s -> %s)"
              % (seg["name"], seg["file"], seg["src"].hex(), seg["patch"].hex(),
                 seg["src_dec"], seg["patch_dec"]))
    return 0


def run_tables(args) -> int:
    print("# TABLES - PD6_5G static evidence pins (CA = file + 0x40000)")
    print("")
    print("| item | value |")
    print("| --- | --- |")
    print("| vendor blob | 928,920 B sha256 %s |" % VENDOR_SHA256)
    print("| PD4 base | 928,920 B sha256 %s |" % PD4_SHA256)
    print("| PD6_5G | 928,920 B sha256 %s |" % PD6_SHA256)
    for seg in SEGMENTS:
        print("| %s site | file 0x%06X / CA 0x%06X: %s -> %s |"
              % (seg["name"], seg["file"], seg["cpu"],
                 seg["src"].hex(), seg["patch"].hex()))
    print("| 0x5F450 chain stores (G17) | CA 0x5F54A/0x5F54E/0x5F552 |")
    print("| 0x5F450 interval call | CA 0x5F55C bl 0xF5A18 (helper CA 0x5F558) |")
    print("| interval writer | CA 0xF5A18, word [u32(bandobj+0x2A8)+0x80*idx+0xC] |")
    print("| interval writer callers | CA 0x5F55C, 0x8534E, 0x855E0 |")
    print("| 0x0127 band!=0 tail | CA 0x85344..0x85352, VAP+0x10 source |")
    print("| 0x0006 re-stage | CA 0x8558C, body value + band+0xDB8 mirror (0x855CA) |")
    print("| common-timer callback | CA 0x4C6DC (state[1]==3 gate CA 0x4C74E/0x4C750) |")
    print("| drive block | CA 0x4C752..0x4C774 (0x4C388 + 0x4ADF8) |")
    print("| event 0x1F post | CA 0x4ADF8 (id byte at CA 0x4AE28) |")
    print("| event 0x1F handler | table CA 0x10CCB4/0x10CCB8 -> CA 0x4C082 |")
    print("| handler sub-3 | CA 0x4C24A sets state[1] = 3 |")
    print("| state[1] writers | boot=0, 0x4B05E=2, 0x4C4DC=1, 0x4C3F2=0, 0x4C65E=0, 0x4C24A=3 |")
    print("| boot state[0xb] | CA 0x48E84 state[0xb] = 1 (re-arm gate source) |")
    print("| wheel action install | boot CA 0x48EE6/0x48EEE, literal 0x0004B149 |")
    print("| protected areas | file 0x00..0x07 entry, 0x08..0x4F record, 0x50.. handler table |")
    print("| PD4 windows | file 0x916A+4, 0xC8240+64 (untouched) |")
    return 0


def run_verify_artifact(args) -> int:
    pristine = read(args.fw, "vendor firmware")
    if sha256(pristine) != VENDOR_SHA256:
        raise SystemExit("vendor blob sha256 is not the pinned image")
    pd6 = expected_pd6(pristine, load_json(args.pd4_recipe, "PD4 recipe"))
    path = args.verify_artifact or args.artifact
    got = read(path, "PD6 artifact")
    checks: list = []
    checks.append(("full-image byte-for-byte verify", got == pd6, "differs" if got != pd6 else "match"))
    checks.append(("sha256 pin", sha256(got) == PD6_SHA256, sha256(got)[:16]))
    checks.append(("length 928920", len(got) == IMG_LEN, len(got)))
    for seg in SEGMENTS:
        checks.append(("site %s patched bytes" % seg["name"],
                       got[seg["file"]:seg["file"] + 2] == seg["patch"]))
    bad = [i for i, (a, b) in enumerate(zip(got, pd6)) if a != b][:8]
    for entry in checks:
        name, ok = entry[0], bool(entry[1])
        g = entry[2] if len(entry) > 2 else ""
        print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else " (got %r)" % (g,)))
    print("VERIFY %s: %s (%d B, sha256 %s)" %
          ("PASS" if all(bool(c[1]) for c in checks) else "FAIL", path, len(got), sha256(got)))
    if bad:
        print("first differing offsets: " + ", ".join("0x%X" % i for i in bad))
    return 0 if all(bool(c[1]) for c in checks) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(
        description="PD6_5G verifier: 5 GHz band1 beacon-emission firmware patch (host-only)")
    ap.add_argument("--fw", default=DEFAULT_FW, help="pinned vendor FIRMWARE.bin")
    ap.add_argument("--pd4-recipe", default=DEFAULT_PD4_RECIPE, help="committed PD4 recipe")
    ap.add_argument("--artifact", default=DEFAULT_ARTIFACT, help="built PD6_5G image")
    ap.add_argument("--manifest", default=DEFAULT_MANIFEST, help="builder manifest")
    ap.add_argument("--recipe", default=RECIPE, help="PD6_5G recipe JSON")
    ap.add_argument("--selftest", action="store_true", help="device-free KAT (default)")
    ap.add_argument("--decode", action="store_true", help="print the static decode evidence")
    ap.add_argument("--tables", action="store_true", help="print the evidence pin tables")
    ap.add_argument("--verify-artifact", nargs="?", const="", default=None,
                    metavar="FILE", help="full-image verify of a built PD6_5G copy")
    args = ap.parse_args(argv)
    if args.verify_artifact is not None:
        return run_verify_artifact(args)
    if args.decode:
        return run_decode(args)
    if args.tables:
        return run_tables(args)
    return run_selftest(args)


if __name__ == "__main__":
    sys.exit(main())
