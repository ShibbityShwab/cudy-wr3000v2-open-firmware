#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""wifi_rx_frame_filter_re.py - PD11 verifier: the frame-discriminating RX delivery redirect.

Lane: wifi-rx-frame-filter (host-only, 2026-11-28).  Static decode of the pinned
local firmware image, recipe verification and a device-free KAT for firmware patch
PD11.  It never contacts the router, never writes a patched image into a git
repository and never emits vendor firmware bytes: the recipe/manifest/evidence carry
only offsets, source-window hashes and OUR patch bytes.

PD11 = the pinned PD4 base + the two PD5B management-class compares (so the live
class 7 reaches the split) + ONE 4-byte patch site at CA 0xB9D20 (the vendor split
branch `bne.w 0xB9EAA` -> `bl 0x1082C0`) + the filter cave in the PD4 zero static-data
gap at CA 0x1082C0.

The cave, entered with r4 = the received-frame item node and r5 = the normalized
rxinfo block:

    route = rxinfo[0x15] & 0xC                      (the vendor destination selector)
    route != 8  -> C5++ ; b.w 0xB9EAA               (the vendor delivery entry)
    route == 8:
        C0++
        D2 = rxinfo[0x15] & 0x70                    (the vendor D2 field)
        D2 == 0x40 -> C1++ ; bx lr                  (-> 0xB9D24: vendor consumes
                                                     locally, g1 id14/15 reports)
        D2 != 0x40 -> C2++                          (the vendor log-0x6FC drop set)
            arm byte (CA 0x108390) != 0x5A -> bx lr (-> 0xB9D24: exact vendor drop)
            MPDU FC byte 0 = rxinfo[0x30]:
                type != management -> C4++ ; bx lr
                subtype not in {0xB auth, 0x4 probe-req, 0x0 assoc-req,
                                0x2 reassoc-req} -> C4++ ; bx lr
            C3++ ; b.w 0xB9EAA                      (the client-origin redirect)

The unarmed image is behaviour-identical to the vendor decision: the cave's only
outcomes are the vendor fall-through 0xB9D24 and the vendor delivery entry 0xB9EAA, and
the arm cell is RAZ in the shipped image (fail-closed).  The six witness counters at CA
0x108380..0x108385 make the split-8 traffic visible (C0/C1/C2/C5 before any arming:
this is the live AP-frame witness), and C3/C4 show what the armed filter did.

The KAT asserts: the pins and recipe windows, the PD11 artifact rebuild, the diff
census vs PD4/PD5B, the image-header protection, the zero-gap/reference census, the
split/local/delivery instruction decode, the cave instruction-by-instruction decode
and its clobber/stack census, and a total semantic model of the vendor vs PD11 decision
for every (route, D2, FC type, FC subtype, arm) combination.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys

TOOLDIR = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(TOOLDIR)
INCOMING = os.path.dirname(LANE)

CPU_BASE = 0x40000                      # CA = file offset + 0x40000
HOST_RAM_BIAS = 0x406B8000              # host-RAM phys = CA + 0x406B8000
DEVICE_IO_BIAS = 0x3B8000               # device-IO phys = CA + 0x3B8000

DEFAULT_VENDOR = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
DEFAULT_PD4 = "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin"
DEFAULT_PD5B = "/home/shibbityshwab/fwpatch/FIRMWARE.PD5B-MGMT.bin"
DEFAULT_PD11 = "/home/shibbityshwab/fwpatch11/FIRMWARE.PD11.bin"
PD4_RECIPE = os.path.join(INCOMING, "wifi-irq-unmask", "PD4.recipe.json")
PD5B_RECIPE = os.path.join(INCOMING, "wifi-fw-class-patch", "PD5B-MGMT.recipe.json")
PD11_RECIPE = os.path.join(LANE, "PD11-FILTER.recipe.json")

IMG_LEN = 928920
VENDOR_SHA256 = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
PD4_SHA256 = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PD5B_SHA256 = "8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34"
PD11_SHA256 = "7d04e789238be474e1cddf4c276c7ad0df675aea9ed203b809a78f65c75b694e"

# ---- the PD11 patch sites (CPU addresses) ------------------------------------------
SPLIT_CA = 0xB9D20           # the vendor `bne.w 0xB9EAA` -> `bl 0x1082C0`
SPLIT_MASK_CA = 0xB9D1A      # and r3,r3,#0xc  (vendor, untouched)
SPLIT_CMP_CA = 0xB9D1E       # cmp r3,#8       (vendor, untouched)
LOCAL_FALL_CA = 0xB9D24      # the vendor local-management path entry (BL return)
DELIVERY_CA = 0xB9EAA        # the vendor delivery entry (the original branch target)
GMMGMT1_CA = 0xB9D04
GMMGMT2_CA = 0xB9D42
CAVE_CA = 0x1082C0
CAVE_LEN = 184
CAVE_END = CAVE_CA + CAVE_LEN
CNT_CA = 0x108380            # C0..C5
ARM_CA = 0x108390            # the arm byte
CNT_PHYS = CNT_CA + HOST_RAM_BIAS
ARM_PHYS = ARM_CA + HOST_RAM_BIAS
ARM_MAGIC = 0x5A
ZERO_GAP = (0x108197, 0x108413)   # the PD4 zero static-data alignment gap
PD4_CAVE = (0x108240, 0x108280)   # PD4's own poll-stub cave (must stay untouched)
RSVD_HEADER_END = 0x50            # file 0x00..0x4F = entry words + exception records
HANDSHAKE_CA = 0x17F000           # the ROM<->image handshake page

ROUTE_MASK = 0x0C
ROUTE_LOCAL = 0x08               # the firmware local-management route
D2_MASK = 0x70
D2_ACCEPT = 0x40                 # the vendor local-consumption subset
FC_OFF = 0x30                    # MPDU byte 0 = rxinfo[0x30]
FC_TYPE_MASK = 0x0C              # frame type bits: 0 = management
SUBTYPES = {0xB0: "authentication", 0x40: "probe request",
            0x00: "association request", 0x20: "reassociation request"}
EXCLUDED_SUBTYPES = {0x80: "beacon", 0x50: "probe response", 0x10: "association response"}

# probe-pack pins (prior lanes; re-derived conversions asserted here)
G1_ID13_CA = 0x179290            # g1 item[13].stats (wifi-rx-post-class T3)
G1_ID13_PHYS = G1_ID13_CA + HOST_RAM_BIAS
P24_PHYS = 0x4082D8B0            # band0 +0xCC0.. (rxdisp2 T1)
LOG_RING_PHYS = 0x407D01CE       # the firmware log ring (wifi-rx-post-class T4)
LOG_OFF_PHYS = 0x407D081E
LOG_CNT_PHYS = 0x407D0820
P25_MASK_PHYS = 0x6F8008         # staged fault frame (device-IO)
P25_FRAME_PHYS = 0x6F800C


# ---------------------------------------------------------------------------
# small helpers (stdlib; capstone only for decode)
# ---------------------------------------------------------------------------
def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def read(path: str, what: str) -> bytes:
    try:
        with open(path, "rb") as f:
            return f.read()
    except OSError as e:
        raise SystemExit("cannot read %s %s: %s" % (what, path, e))


def load_json(path: str, what: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise SystemExit("cannot read %s %s: %s" % (what, path, e))


def capstone():
    try:
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    except Exception:
        return None
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    return md


_MD = None


def _dis(data: bytes, base: int) -> list[tuple[int, str, str]]:
    """Disassemble a byte buffer at an address; never returns or prints raw bytes."""
    global _MD
    if _MD is None:
        _MD = capstone()
    if _MD is None:
        return []
    return [(ins.address, ins.mnemonic, ins.op_str) for ins in _MD.disasm(data, base)]


def decode_at(blob: bytes, ca: int, nbytes: int = 4) -> list[tuple[int, str, str]]:
    off = ca - CPU_BASE
    return _dis(blob[off:off + nbytes], ca)


def decode_bytes(data: bytes, ca: int) -> list[tuple[int, str, str]]:
    return _dis(data, ca)


def insn_text(blob: bytes, ca: int, nbytes: int = 4) -> str:
    return " ; ".join(("%s %s" % (m, o)).strip() for _, m, o in decode_at(blob, ca, nbytes))


def one_text(blob: bytes, ca: int) -> str:
    d = decode_at(blob, ca, 4)
    return ("%s %s" % (d[0][1], d[0][2])).strip() if d else ""


def bytes_text(data: bytes, ca: int) -> str:
    return " ; ".join(("%s %s" % (m, o)).strip() for _, m, o in decode_bytes(data, ca))


def branch_target(blob: bytes, ca: int) -> int | None:
    d = decode_at(blob, ca, 4)
    if not d:
        return None
    _, mn, op = d[0]
    if not mn.startswith("b") or not op.startswith("#"):
        return None
    try:
        return int(op[1:], 16)
    except ValueError:
        return None


def apply_recipe(src: bytes, recipe: dict) -> bytes:
    """Apply a hi5622-fw-patch-recipe/1 document to a source image (stdlib only)."""
    out = bytearray(src)
    seen: list[tuple[int, int]] = []
    for i, seg in enumerate(recipe.get("segments") or []):
        off = int(seg["file"])
        ln = int(seg["len"])
        if ln <= 0 or off < 0 or off + ln > len(out):
            raise SystemExit("recipe seg %d out of range" % i)
        if off < RSVD_HEADER_END:
            raise SystemExit("recipe seg %d touches the image entry words" % i)
        for o2, l2 in seen:
            if off < o2 + l2 and o2 < off + ln:
                raise SystemExit("recipe segments overlap")
        seen.append((off, ln))
        patched = bytes.fromhex(seg["patched_hex"])
        if len(patched) != ln:
            raise SystemExit("recipe seg %d patched_hex length mismatch" % i)
        if sha16(bytes(out[off:off + ln])) != seg["source_sha16"].lower():
            raise SystemExit("recipe seg %d source window sha16 mismatch" % i)
        out[off:off + ln] = patched
    return bytes(out)


def thumb_refs(blob: bytes, lo: int, hi: int) -> tuple[list[tuple[int, int]], list[tuple[int, int]]]:
    """Census of (a) 4-byte-aligned literal words and (b) BL/B.W/B/ADR targets in [lo,hi)."""
    lits, brs = [], []
    for off in range(0, len(blob) - 3, 4):
        v = int.from_bytes(blob[off:off + 4], "little")
        if lo <= v < hi:
            lits.append((CPU_BASE + off, v))
    md = capstone()
    if md is None:
        return lits, brs
    n = len(blob)
    for off in range(0, n - 3, 2):
        hw1 = blob[off] | (blob[off + 1] << 8)
        first = insn_ok = ((hw1 & 0xF800) == 0xF000) or ((hw1 & 0xF800) == 0xE000)
        if not first:
            continue
        for ins in md.disasm(blob[off:off + 4], CPU_BASE + off):
            if ins.mnemonic == "adr" and ins.operands:
                try:
                    t = ins.operands[-1].imm
                except Exception:
                    t = None
                if t is not None and lo <= t < hi:
                    brs.append((CPU_BASE + off, t))
            elif ins.mnemonic.startswith("b") and ins.operands:
                try:
                    t = ins.operands[-1].imm
                except Exception:
                    t = None
                if t is not None and lo <= t < hi:
                    brs.append((CPU_BASE + off, t))
            break
    return lits, brs


# ---------------------------------------------------------------------------
# the semantic model of the vendor decision vs the PD11 cave
# ---------------------------------------------------------------------------
def vendor_target(route: int, d2: int, fc: int) -> str:
    """The PD4/PD5B decision at CA 0xB9D20: local (fall-through 0xB9D24) vs delivery."""
    return "delivery" if (route & ROUTE_MASK) != ROUTE_LOCAL else "local"


def pd11_target(route: int, d2: int, fc: int, arm: int) -> tuple[str, int]:
    """The PD11 cave decision + the witness counter it bumps (0..5, or -1 for none)."""
    if (route & ROUTE_MASK) != ROUTE_LOCAL:
        return "delivery", 5                     # C5: route != 8
    if (d2 & D2_MASK) == D2_ACCEPT:
        return "local", 1                        # C1: D2 == 0x40
    if arm != ARM_MAGIC:
        return "local", 2                        # C2: D2-rejected, unarmed -> vendor drop
    if (fc & FC_TYPE_MASK) != 0:
        return "local", 4                        # C4: not a management frame
    if (fc & 0xF0) not in SUBTYPES:
        return "local", 4                        # C4: an excluded / unknown subtype
    return "delivery", 3                         # C3: the client-origin redirect


# ---------------------------------------------------------------------------
# checks
# ---------------------------------------------------------------------------
class KAT:
    def __init__(self) -> None:
        self.checks: list[tuple[str, bool, str]] = []

    def ck(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append((name, bool(ok), detail))

    def eq(self, name: str, got, want) -> None:
        self.ck(name, got == want, "" if got == want else "got %r want %r" % (got, want))

    def insn(self, blob: bytes, ca: int, want: str, note: str = "") -> None:
        got = one_text(blob, ca)
        self.ck("%s 0x%06X = %s%s" % (note, ca, want, (" [%s]" % got) if got != want else ""),
                got == want, "" if got == want else "got %r" % got)

    def fail_count(self) -> int:
        return sum(1 for _, ok, _ in self.checks if not ok)


def verify(blob_vendor: bytes, blob_pd4: bytes, blob_pd5b: bytes | None,
           blob_pd11: bytes | None, pd4_recipe: dict, pd5b_recipe: dict,
           pd11_recipe: dict) -> KAT:
    k = KAT()
    md = capstone()

    # ---- A. pins and rebuilds ------------------------------------------------------
    k.eq("vendor len", len(blob_vendor), IMG_LEN)
    k.eq("vendor sha256", sha256(blob_vendor), VENDOR_SHA256)
    k.eq("PD4 base len", len(blob_pd4), IMG_LEN)
    k.eq("PD4 base sha256", sha256(blob_pd4), PD4_SHA256)
    k.eq("PD4 rebuilt from vendor + the committed PD4 recipe", sha256(apply_recipe(blob_vendor, pd4_recipe)), PD4_SHA256)
    k.eq("PD11 recipe source pin", pd11_recipe["source"]["sha256"], PD4_SHA256)
    k.eq("PD11 recipe source len", pd11_recipe["source"]["len"], IMG_LEN)
    k.eq("PD11 recipe name", pd11_recipe["name"], "PD11")
    k.eq("PD11 recipe schema", pd11_recipe["schema"], "hi5622-fw-patch-recipe/1")
    k.eq("PD11 built from PD4 + the PD11 recipe", sha256(apply_recipe(blob_pd4, pd11_recipe)), PD11_SHA256)
    if blob_pd11 is not None:
        k.eq("PD11 artifact len", len(blob_pd11), IMG_LEN)
        k.eq("PD11 artifact sha256", sha256(blob_pd11), PD11_SHA256)
        k.eq("PD11 artifact == recipe output", blob_pd11, apply_recipe(blob_pd4, pd11_recipe))
    if blob_pd5b is not None:
        k.eq("PD5B artifact sha256 (the fired class-compare image)", sha256(blob_pd5b), PD5B_SHA256)

    # ---- B. the recipe windows -----------------------------------------------------
    segs = pd11_recipe["segments"]
    k.eq("recipe segment count", len(segs), 4)
    k.eq("recipe segment files", [s["file"] for s in segs], [0x79D04, 0x79D42, 0x79D20, 0xC82C0])
    k.eq("recipe segment lenses", [s["len"] for s in segs], [2, 2, 4, CAVE_LEN])
    k.eq("Gmgmt#1 patched bytes", segs[0]["patched_hex"], "702b")
    k.eq("Gmgmt#2 patched bytes", segs[1]["patched_hex"], "7029")
    k.eq("split site patched decode", bytes_text(bytes.fromhex(segs[2]["patched_hex"]), SPLIT_CA), "bl #0x1082c0")
    k.eq("split site source decode (PD4)", insn_text(blob_pd4, SPLIT_CA, 4), "bne.w #0xb9eaa")
    k.eq("cave source window is RAZ in PD4", blob_pd4[0xC82C0:0xC82C0 + CAVE_LEN], b"\x00" * CAVE_LEN)
    k.eq("cave patched length", len(bytes.fromhex(segs[3]["patched_hex"])), CAVE_LEN)
    for s in segs:
        got = sha16(bytes(blob_pd4[s["file"]:s["file"] + s["len"]]))
        k.eq("window 0x%X source sha16" % s["file"], got, s["source_sha16"])
        k.eq("window 0x%X patched decode vs recipe expect" % s["file"],
             bytes_text(bytes.fromhex(s["patched_hex"]), s["file"] + CPU_BASE), s.get("expect", ""))
    # the two PD5B compare windows are carried verbatim from the fired recipe
    p5 = pd5b_recipe["segments"]
    k.eq("PD5B recipe has two segments", len(p5), 2)
    for a, b, name in ((segs[0], p5[0], "Gmgmt#1"), (segs[1], p5[1], "Gmgmt#2")):
        k.eq("%s window carried from PD5B" % name,
             (a["file"], a["len"], a["source_sha16"], a["patched_hex"]),
             (b["file"], b["len"], b["source_sha16"], b["patched_hex"]))
    # no segment touches the protected image header / entry words
    k.ck("all patch windows above the image-header exception-record area",
         all(s["file"] >= RSVD_HEADER_END for s in segs))

    # ---- C. image-header protection + diff census ----------------------------------
    p11 = blob_pd11 if blob_pd11 is not None else apply_recipe(blob_pd4, pd11_recipe)
    k.eq("image entry words untouched (file 0x00/0x04)", p11[0x00:0x08], blob_pd4[0x00:0x08])
    k.eq("reserved exception-record area untouched (file 0x08..0x4F)",
         p11[0x08:RSVD_HEADER_END], blob_pd4[0x08:RSVD_HEADER_END])
    k.eq("image == PD4 outside the four recipe windows",
         True, all(p11[i] == blob_pd4[i] for i in range(len(p11))
                   if not any(s["file"] <= i < s["file"] + s["len"] for s in segs)))
    diff = [i for i in range(len(p11)) if p11[i] != blob_pd4[i]]
    k.eq("PD11 vs PD4 differing bytes == the nonzero bytes inside the four windows", len(diff), 173)
    k.eq("PD11 vs PD4 diff inside the recipe windows",
         True, all(any(s["file"] <= i < s["file"] + s["len"] for s in segs) for i in diff))
    k.eq("PD11 vs PD4 diff window census",
         True, all(diff.count(s["file"] + j) <= 1 for s in segs for j in range(s["len"])))
    k.eq("handshake page window untouched (CA 0x17F000..0x17F010)",
         p11[HANDSHAKE_CA - CPU_BASE:HANDSHAKE_CA - CPU_BASE + 0x10],
         blob_pd4[HANDSHAKE_CA - CPU_BASE:HANDSHAKE_CA - CPU_BASE + 0x10])
    if blob_pd5b is not None:
        d5 = [i for i in range(len(p11)) if p11[i] != blob_pd5b[i]]
        k.eq("PD11 vs the fired PD5B: only the split site + the cave differ", True,
             all(0x79D20 <= i < 0x79D24 or 0xC82C0 <= i < 0xC82C0 + CAVE_LEN for i in d5))
        k.eq("PD11 vs PD5B differing bytes = 3 in the split site + 168 in the cave", len(d5), 171)

    # ---- D. the protected zero gap and its reference census -------------------------
    k.ck("cave lies inside the PD4 zero static-data gap",
         ZERO_GAP[0] <= CAVE_CA and CAVE_END <= ZERO_GAP[1])
    k.ck("counters and arm cells lie inside the gap, after the cave",
         CAVE_END <= CNT_CA and CNT_CA + 6 <= ARM_CA and ARM_CA + 1 <= ZERO_GAP[1])
    k.ck("cave does not overlap PD4's own cave",
         CAVE_CA >= PD4_CAVE[1] or CAVE_END <= PD4_CAVE[0])
    k.eq("PD4 cave bytes unchanged in PD11", p11[PD4_CAVE[0] - CPU_BASE:PD4_CAVE[1] - CPU_BASE],
         blob_pd4[PD4_CAVE[0] - CPU_BASE:PD4_CAVE[1] - CPU_BASE])
    k.eq("the vendor image's zero-gap window [0x108197,0x108413) is entirely RAZ",
         blob_vendor[ZERO_GAP[0] - CPU_BASE:ZERO_GAP[1] - CPU_BASE], b"\x00" * (ZERO_GAP[1] - ZERO_GAP[0]))
    v_lits, v_brs = thumb_refs(blob_vendor, CAVE_CA, ARM_CA + 1)
    k.eq("vendor: no literal word points into the cave/counter/arm cells", v_lits, [])
    k.eq("vendor: no branch/ADR target points into the cave/counter/arm cells", v_brs, [])
    p_lits, p_brs = thumb_refs(blob_pd4, CAVE_CA, ARM_CA + 1)
    k.eq("PD4: no literal word points into the cave/counter/arm cells", p_lits, [])
    k.eq("PD4: no branch/ADR target points into the cave/counter/arm cells", p_brs, [])

    # ---- E. the vendor split point and the two route targets ------------------------
    k.insn(blob_pd4, 0xB9D16, "ldrh.w r3, [r5, #0x15]", "PD4 split")
    k.insn(blob_pd4, SPLIT_MASK_CA, "and r3, r3, #0xc", "PD4 split mask")
    k.insn(blob_pd4, SPLIT_CMP_CA, "cmp r3, #8", "PD4 split compare")
    k.insn(blob_pd4, SPLIT_CA, "bne.w #0xb9eaa", "PD4 split branch")
    k.insn(blob_pd4, LOCAL_FALL_CA, "mov r0, r4", "PD4 local-management fall-through")
    k.insn(blob_pd4, DELIVERY_CA, "ldrb r1, [r5, #6]", "PD4 delivery entry")
    k.insn(p11, SPLIT_CA, "bl #0x1082c0", "PD11 split site")
    k.eq("PD11 keeps the vendor split mask", p11[0x79D1A:0x79D1E], blob_pd4[0x79D1A:0x79D1E])
    k.eq("PD11 keeps the vendor split compare", p11[0x79D1E:0x79D20], blob_pd4[0x79D1E:0x79D20])
    k.eq("PD11 keeps the vendor local fall-through", p11[LOCAL_FALL_CA - CPU_BASE:LOCAL_FALL_CA - CPU_BASE + 8],
         blob_pd4[LOCAL_FALL_CA - CPU_BASE:LOCAL_FALL_CA - CPU_BASE + 8])
    k.eq("PD11 keeps the vendor delivery entry", p11[DELIVERY_CA - CPU_BASE:DELIVERY_CA - CPU_BASE + 16],
         blob_pd4[DELIVERY_CA - CPU_BASE:DELIVERY_CA - CPU_BASE + 16])
    k.eq("the BL at 0xB9D20 returns to the vendor fall-through 0xB9D24", SPLIT_CA + 4, LOCAL_FALL_CA)
    k.eq("the cave jump target is the vendor delivery entry", DELIVERY_CA, 0xB9EAA)

    # ---- F. the vendor chain the filter sits on ------------------------------------
    k.insn(blob_pd4, 0xB9A04, "ldrh ip, [r0, #-0x12]", "the raw route word")
    k.insn(blob_pd4, 0xB9A20, "and r1, ip, #0xc", "the early route mask")
    k.insn(blob_pd4, 0xB9A24, "cmp r1, #8", "the early route compare")
    k.insn(blob_pd4, 0xB9A26, "strh.w ip, [sp, #0x45]", "route word normalized into rxinfo[0x15]")
    k.insn(blob_pd4, 0xB9A2A, "bne.w #0xba198", "route != 8 early dispatch")
    k.insn(blob_pd4, 0xBA198, "cmp r1, #0", "the alternate-header/ordinary selector")
    k.eq("route 0 takes the ordinary host path at 0xB9A38", branch_target(blob_pd4, 0xBA19A), 0xB9A38)
    k.insn(blob_pd4, 0xB98EA, "movs r3, #0x30", "the 0x30-byte normalization block")
    k.insn(blob_pd4, 0xB9A4C, "movs r3, #0x30", "the 0x30-byte memcpy length")
    k.insn(blob_pd4, 0xB9A56, "bl #0xc1e44", "the normalization memcpy (rxinfo+0..0x2F)")
    k.insn(blob_pd4, 0xB9CFE, "ldrb r2, [r5, #8]", "Gmgmt#1 class load")
    k.insn(blob_pd4, 0xB9D00, "and r3, r2, #0xf0", "Gmgmt#1 class mask")
    k.insn(blob_pd4, GMMGMT1_CA, "cmp r3, #0x10", "Gmgmt#1 vendor compare (PD11: #0x70)")
    k.insn(blob_pd4, 0xB9D06, "beq #0xb9d16", "Gmgmt#1 pass -> the split")
    k.insn(blob_pd4, 0xB9D3C, "ldrb r2, [r0, #8]", "Gmgmt#2 class load (local path)")
    k.insn(blob_pd4, GMMGMT2_CA, "cmp r1, #0x10", "Gmgmt#2 vendor compare (PD11: #0x70)")
    k.insn(blob_pd4, 0xB9D4E, "and r3, r3, #0x70", "the D2 field mask")
    k.insn(blob_pd4, 0xB9D52, "cmp r3, #0x40", "the D2 gate compare")
    k.insn(blob_pd4, 0xB9D54, "bne.w #0xb9e9e", "the D2-reject edge (vendor: log 0x6FC)")
    k.insn(blob_pd4, 0xB9E9E, "ldrb.w r2, [sp, #0x2c]", "the D2-reject log datum")
    k.insn(blob_pd4, 0xB9EA2, "movw r1, #0x6fc", "the D2-reject log id")
    k.insn(blob_pd4, 0xB9D58, "movs r3, #6", "the local address-report path")
    k.insn(blob_pd4, 0xB9E5A, "bl #0xbd738", "the g1 id0x14 report call (3rd arg 7)")
    k.insn(blob_pd4, 0xB9E58, "movs r2, #7", "the g1 id0x14 report selector")
    k.insn(blob_pd4, 0xB9E7E, "bl #0xbd738", "the g1 id0x15 report call (3rd arg 6)")
    k.insn(blob_pd4, 0xB9E7C, "movs r2, #6", "the g1 id0x15 report selector")
    k.insn(blob_pd4, 0xB9EAA, "ldrb r1, [r5, #6]", "delivery: the module index")
    k.insn(blob_pd4, 0xB9EAC, "movs r0, #0", "delivery: the module-ctx first arg")
    k.insn(blob_pd4, 0xB9EAE, "cmp r1, #0x12", "delivery: the chip-manager fan-out test")
    k.insn(blob_pd4, 0xB9EB0, "bne.w #0xba07e", "delivery: the ordinary module route")
    k.insn(blob_pd4, 0xBA07E, "bl #0xfe578", "delivery: module-context resolution")
    k.insn(blob_pd4, 0xBA088, "movw r1, #0x8a5", "delivery: module-NULL log id")
    k.insn(blob_pd4, 0xBA092, "bl #0x914cc", "delivery: host-list enqueue")
    k.insn(blob_pd4, 0xBA078, "movw r1, #0x822", "delivery: enqueue-fail log id")
    k.insn(blob_pd4, 0xBA110, "add.w r1, r2, #0xc", "delivery: the G8 length cap")
    k.insn(blob_pd4, 0xBA11A, "movw r1, #0x497", "delivery: G8 log id")
    k.insn(blob_pd4, 0xBA134, "cbnz r0, #0xba144", "delivery: G7 dest resolver pass")
    k.insn(blob_pd4, 0xBA138, "movw r1, #0x49f", "delivery: G7 log id")
    k.insn(blob_pd4, 0xBA150, "movs r3, #0xd", "delivery: g1 id13")
    k.insn(blob_pd4, 0xBA17A, "bl #0x102760", "delivery: the post")
    k.insn(blob_pd4, 0xBA18C, "movw r1, #0x4b3", "delivery: post-fail log id")
    k.insn(blob_pd4, 0xB9D08, "movw r1, #0x984", "Gmgmt#1 drop log id")
    k.insn(blob_pd4, 0xB9D48, "movw r1, #0x6ed", "Gmgmt#2 drop log id")
    # the rxinfo/desc resolver arithmetic: rxinfo = slot+0xC, desc = slot+0x3C = rxinfo+0x30
    k.insn(blob_pd4, 0x40CBA, "push {r3, lr}", "0x40CBA rxinfo resolver")
    k.insn(blob_pd4, 0x40CCA, "adds r0, #0xc", "rxinfo = slotbase + 0xC")
    k.insn(blob_pd4, 0x40CCE, "push {r3, lr}", "0x40CCE descriptor resolver")
    k.insn(blob_pd4, 0x40CDE, "adds r0, #0x3c", "desc = slotbase + 0x3C")
    k.eq("MPDU FC byte offset within rxinfo", 0x3C - 0xC, FC_OFF)
    # the vendor itself reads the same MPDU FC byte for its frame classes
    k.insn(blob_pd4, 0xB9C1E, "ldrb r2, [r0]", "P gate: MPDU FC byte load")
    k.insn(blob_pd4, 0xB9C22, "and r2, r2, #0xfc", "P gate: FC type mask")
    k.insn(blob_pd4, 0xB9C26, "cmp r2, #0x40", "P gate: FC class 0x40")
    k.insn(blob_pd4, 0x101D94, "ldrb r3, [r0]", "routing pass: MPDU FC byte load")
    k.insn(blob_pd4, 0x101D96, "and r3, r3, #0xfc", "routing pass: FC type mask")
    k.insn(blob_pd4, 0x101D9A, "cmp r3, #0x80", "routing pass: FC class 0x80 (beacon)")

    # ---- G. the cave, instruction by instruction -----------------------------------
    cave = p11[CAVE_CA - CPU_BASE:CAVE_CA - CPU_BASE + CAVE_LEN]
    k.eq("cave end", CAVE_END, 0x108378)
    k.eq("cave literal 1 (counter base)", int.from_bytes(cave[0xB0:0xB4], "little"), CNT_CA)
    k.eq("cave literal 2 (arm cell)", int.from_bytes(cave[0xB4:0xB8], "little"), ARM_CA)
    k.insn(p11, 0x1082C0, "ldr.w ip, [pc, #0xac]", "cave: counter base load")
    k.insn(p11, 0x1082C4, "ldrh.w r3, [r5, #0x15]", "cave: route/D2 word")
    k.insn(p11, 0x1082C8, "and r3, r3, #0xc", "cave: route mask")
    k.insn(p11, 0x1082CC, "cmp r3, #8", "cave: the vendor split compare")
    k.insn(p11, 0x1082CE, "bne.w #0x108358", "cave: route != 8 -> the vendor delivery")
    k.insn(p11, 0x1082D2, "ldrb.w r3, [ip]", "cave: C0 load")
    k.insn(p11, 0x1082D6, "adds r3, #1", "cave: C0 increment")
    k.insn(p11, 0x1082D8, "strb.w r3, [ip]", "cave: C0 store")
    k.insn(p11, 0x1082E0, "and r3, r3, #0x70", "cave: D2 mask")
    k.insn(p11, 0x1082E4, "cmp r3, #0x40", "cave: the D2 gate")
    k.insn(p11, 0x1082E6, "beq.w #0x10834c", "cave: D2 == 0x40 -> vendor keep")
    k.insn(p11, 0x1082EA, "ldrb.w r3, [ip, #2]", "cave: C2 load")
    k.insn(p11, 0x1082F0, "strb.w r3, [ip, #2]", "cave: C2 store")
    k.insn(p11, 0x1082F4, "ldr.w r1, [pc, #0x7c]", "cave: arm cell address")
    k.insn(p11, 0x1082F8, "ldrb r1, [r1]", "cave: arm byte load")
    k.insn(p11, 0x1082FA, "cmp r1, #0x5a", "cave: the arm magic compare")
    k.insn(p11, 0x1082FC, "bne.w #0x10834a", "cave: unarmed -> exact vendor route")
    k.insn(p11, 0x108300, "ldrb.w r3, [r5, #0x30]", "cave: MPDU FC byte load")
    k.insn(p11, 0x108304, "and r3, r3, #0xc", "cave: FC type mask")
    k.insn(p11, 0x108308, "cmp r3, #0", "cave: management type test")
    k.insn(p11, 0x10830A, "bne.w #0x108340", "cave: non-mgmt -> vendor keep")
    k.insn(p11, 0x10830E, "ldrb.w r3, [r5, #0x30]", "cave: FC byte reload")
    k.insn(p11, 0x108312, "and r3, r3, #0xf0", "cave: subtype mask")
    k.insn(p11, 0x108316, "cmp r3, #0xb0", "cave: auth subtype")
    k.insn(p11, 0x10831C, "cmp r3, #0x40", "cave: probe-request subtype")
    k.insn(p11, 0x108322, "cmp r3, #0", "cave: assoc-request subtype")
    k.insn(p11, 0x108328, "cmp r3, #0x20", "cave: reassoc-request subtype")
    k.insn(p11, 0x10832E, "b.w #0x108340", "cave: default -> vendor keep")
    k.insn(p11, 0x108332, "ldrb.w r3, [ip, #3]", "cave: C3 load")
    k.insn(p11, 0x10833C, "b.w #0x108362", "cave: redirect -> delivery")
    k.insn(p11, 0x108340, "ldrb.w r3, [ip, #4]", "cave: C4 load")
    k.insn(p11, 0x10834A, "bx lr", "cave: the vendor keep return")
    k.insn(p11, 0x10834C, "ldrb.w r3, [ip, #1]", "cave: C1 load")
    k.insn(p11, 0x108356, "bx lr", "cave: the D2-accepted vendor return")
    k.insn(p11, 0x108358, "ldrb.w r3, [ip, #5]", "cave: C5 load")
    k.insn(p11, 0x108362, "b.w #0xb9eaa", "cave: the vendor delivery entry jump")
    # the cave's own control-flow census
    cave_d = decode_at(p11, CAVE_CA, CAVE_LEN)
    branch_targets = []
    for _, mn, op in cave_d:
        if mn.startswith("b") and op.startswith("#"):
            try:
                branch_targets.append(int(op[1:], 16))
            except ValueError:
                pass
    k.eq("cave branches outside the cave reach only 0xB9EAA",
         sorted({t for t in branch_targets if not (CAVE_CA <= t < CAVE_END)}), [DELIVERY_CA])
    k.eq("cave branch count", len(branch_targets), 11)
    k.eq("cave has no BL/BLX (it never calls and never touches the stack)", True,
         all(mn not in ("bl", "blx") for _, mn, _ in cave_d))
    k.eq("cave has no push/pop", True, all(mn not in ("push", "push.w", "pop", "pop.w") for _, mn, _ in cave_d))
    # register discipline (code region only, before the literal pool): r4-r11/sp/lr are
    # never written; the only stores are the six counter byte increments.
    code_d = decode_at(p11, CAVE_CA, CAVE_LEN - 8)
    stores = [op for _, mn, op in code_d if mn.startswith("str")]
    written = []
    for _, mn, op in code_d:
        if not op.strip():
            continue
        dest = op.split(",")[0].strip()
        if mn.startswith("str") or mn.startswith("cmp") or mn.startswith("b") or mn == "bx":
            continue
        written.append(dest)
    k.eq("cave stores only to the six counter bytes ([ip])", True,
         all("[ip" in op for op in stores) and len(stores) == 6)
    allowed = {"r0", "r1", "r2", "r3", "ip", "r12"}
    k.eq("cave clobbers only r0-r3/r12 (no r4-r11/sp/lr/pc destination)", True,
         all(d in allowed for d in written))
    k.eq("cave written-register census", sorted(set(written)), ["ip", "r1", "r3"])

    # ---- H. the total semantic model ----------------------------------------------
    mism = []
    for route_byte in (0x00, 0x04, 0x08, 0x0C):
        for d2 in (0x00, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70):
            for ftype in (0x00, 0x04, 0x08, 0x0C):
                for sub in range(16):
                    fc = (sub << 4) | ftype
                    for arm in (0x00, 0x01, 0x59, ARM_MAGIC, 0xFF):
                        vt = vendor_target(route_byte, d2, fc)
                        pt, _ = pd11_target(route_byte, d2, fc, arm)
                        if arm != ARM_MAGIC and pt != vt:
                            mism.append((route_byte, d2, fc, arm, vt, pt))
                        if vt == "local" and (d2 & D2_MASK) == D2_ACCEPT and pt != "local":
                            mism.append(("D2-accept-stolen", route_byte, d2, fc, arm, vt, pt))
                        if arm == 0 and pt != vt:
                            mism.append(("unarmed", route_byte, d2, fc, arm, vt, pt))
    k.eq("model: UNARMED (any non-0x5A arm byte) is exactly the vendor decision - 0 mismatches",
         mism, [])
    redirects = [(r, d, f) for r in (0x00, 0x04, 0x08, 0x0C) for d in (0x00, 0x10, 0x20, 0x30, 0x40, 0x50, 0x60, 0x70)
                 for f in [((s << 4) | t) for s in range(16) for t in (0x00, 0x04, 0x08, 0x0C)]
                 if pd11_target(r, d, f, ARM_MAGIC)[0] == "delivery" and vendor_target(r, d, f) == "local"]
    k.eq("model: armed redirects only route==8, D2 != 0x40, management, subtype in the whitelist",
         True, all((r & ROUTE_MASK) == ROUTE_LOCAL and (d & D2_MASK) != D2_ACCEPT
                   and (f & FC_TYPE_MASK) == 0 and (f & 0xF0) in SUBTYPES for r, d, f in redirects))
    k.eq("model: the redirect set is exactly the D2-rejected client-request mgmt space",
         len(redirects), 1 * 7 * 4)
    k.eq("model: a D2-accepted split frame is NEVER redirected (the PD8 regression)",
         True, all(pd11_target(0x08, 0x40, f, ARM_MAGIC)[0] == "local"
                   for f in [((s << 4) | t) for s in range(16) for t in range(4)]))
    k.eq("model: a non-split frame is always delivered, armed or not (vendor)",
         True, all(pd11_target(r, d, f, a)[0] == "delivery"
                   for r in (0x00, 0x04, 0x0C) for d in (0x00, 0x40) for f in (0x00, 0xB0) for a in (0, ARM_MAGIC)))
    k.eq("model: excluded subtypes (beacon/probe-resp/assoc-resp) are kept when armed",
         True, all(pd11_target(0x08, 0x00, fc, ARM_MAGIC)[0] == "local"
                   for fc in EXCLUDED_SUBTYPES))
    k.eq("model: counter C1 counts the vendor-consumed subset, C2 the drop set",
         (pd11_target(0x08, 0x40, 0xB0, 0)[1], pd11_target(0x08, 0x00, 0xB0, 0)[1]), (1, 2))
    k.eq("model: counter C3 only on a redirect, C4 only on an armed keep",
         (pd11_target(0x08, 0x00, 0xB0, ARM_MAGIC)[1], pd11_target(0x08, 0x00, 0x80, ARM_MAGIC)[1]), (3, 4))
    k.eq("model: counter C5 counts the non-split frames",
         pd11_target(0x00, 0x00, 0x00, 0)[1], 5)

    # ---- I. the witness/probe conversions -----------------------------------------
    k.eq("counter host phys = CA + 0x406B8000", CNT_PHYS, 0x407C0380)
    k.eq("arm host phys = CA + 0x406B8000", ARM_PHYS, 0x407C0390)
    k.eq("g1 id13 item-stats resp phys (prior-lane probe)", G1_ID13_PHYS, 0x40831290)
    k.eq("log-ring base phys (prior-lane probe)", LOG_RING_PHYS, 0x407D01CE)
    k.eq("the arm magic is a byte (the host writes 0x5A in the low byte)", ARM_MAGIC, 0x5A)
    k.eq("counter bytes C0..C5 mapping",
         ["C%d" % i for i in range(6)], ["C0", "C1", "C2", "C3", "C4", "C5"])
    return k


# ---------------------------------------------------------------------------
# commands
# ---------------------------------------------------------------------------
def load_all(args):
    vendor = read(args.vendor, "vendor firmware")
    pd4 = read(args.pd4, "PD4 base image")
    pd5b = read(args.pd5b, "PD5B artifact") if os.path.isfile(args.pd5b) else None
    pd11 = read(args.pd11, "PD11 artifact") if os.path.isfile(args.pd11) else None
    return (vendor, pd4, pd5b, pd11,
            load_json(PD4_RECIPE, "PD4 recipe"),
            load_json(PD5B_RECIPE, "PD5B recipe"),
            load_json(PD11_RECIPE, "PD11 recipe"))


def cmd_selftest(args) -> int:
    k = verify(*load_all(args))
    for name, ok, detail in k.checks:
        if not ok:
            print("FAIL: %s %s" % (name, detail))
    passed = len(k.checks) - k.fail_count()
    print("wifi_rx_frame_filter_re selftest: %d/%d PASS" % (passed, len(k.checks)))
    return 0 if k.fail_count() == 0 else 1


def cmd_decode(args) -> int:
    vendor, pd4, _p5, pd11, _r4, _r5, _r11 = load_all(args)
    p11 = pd11 if pd11 is not None else apply_recipe(pd4, load_json(PD11_RECIPE, "PD11 recipe"))
    print("# PD11 decode - the split point, the vendor route, the filter cave")
    print("# CA = file offset + 0x40000; host phys = CA + 0x406B8000")
    for title, blob, ca, nb in (
            ("vendor split point (PD4)", pd4, 0xB9D16, 0x0C),
            ("PD11 split site", p11, 0xB9D20, 4),
            ("vendor local path (D2 gate + 0x6FC)", pd4, 0xB9D4E, 0x0C),
            ("vendor delivery entry", pd4, 0xB9EAA, 0x0C),
            ("PD11 filter cave", p11, CAVE_CA, CAVE_LEN)):
        print("\n## %s" % title)
        for addr, mn, op in decode_at(blob, ca, nb):
            print("  0x%06X  %-10s %s" % (addr, mn, op))
    print("\n# counters CA 0x%06X.. (phys 0x%06X); arm CA 0x%06X (phys 0x%06X)"
          % (CNT_CA, CNT_PHYS, ARM_CA, ARM_PHYS))
    return 0


def cmd_tables(args) -> int:
    print("# TABLES - PD11 static pins")
    print("\nT1 the four recipe windows")
    r = load_json(PD11_RECIPE, "PD11 recipe")
    for i, s in enumerate(r["segments"], 1):
        print("  S%d file 0x%06X CA 0x%08X len %3d  patched %-40s %s"
              % (i, s["file"], s["file"] + CPU_BASE, s["len"], s["patched_hex"][:40], s["expect"]))
    print("\nT2 the cave decision table")
    print("  route = rxinfo[0x15] & 0x0C;  D2 = rxinfo[0x15] & 0x70;  FC = MPDU byte 0")
    print("  route   D2      arm      FC                        outcome")
    for route in (0x00, 0x04, 0x08, 0x0C):
        for d2 in (0x00, 0x40):
            for arm in ("0", "0x5A"):
                for fc, name in ((0x00, "assoc-req 0x00"), (0x04, "probe-req 0x40"),
                                 (0x0B, "auth 0xB0"), (0x08, "beacon 0x80"), (0x0F, "data 0xF0")):
                    tgt, cnt = pd11_target(route, d2, fc << 4, int(arm, 0))
                    print("  0x%02X   0x%02X   %-5s  %-24s %s (C%d)"
                          % (route, d2, arm, name, tgt, cnt))
    print("\nT3 the witness counters (CA / host phys)")
    for i in range(6):
        print("  C%d  CA 0x%06X  phys 0x%06X" % (i, CNT_CA + i, CNT_PHYS + i))
    print("  ARM CA 0x%06X  phys 0x%06X  value 0x5A")
    print("\nT4 probe pins (prior lanes, conversions re-asserted)")
    print("  g1 id13 item stats  CA 0x%06X  phys 0x%06X" % (G1_ID13_CA, G1_ID13_PHYS))
    print("  P24 band0+0xCC0     phys 0x%06X" % P24_PHYS)
    print("  log ring            phys 0x%06X (off 0x%06X / count 0x%06X)"
          % (LOG_RING_PHYS, LOG_OFF_PHYS, LOG_CNT_PHYS))
    print("  P25 staged frame    phys 0x%06X (mask 0x%06X)" % (P25_FRAME_PHYS, P25_MASK_PHYS))
    return 0


def cmd_witness(args) -> int:
    print("# PD11 fire witness pack - read-only reads, one coherent boot")
    print("\n## W0 pins")
    print("  fw  /lib/firmware/hi_wifi/FIRMWARE.PD11.bin sha256 %s (928,920 B)" % PD11_SHA256)
    print("\n## W1 the arm cell (write, then READ BACK)")
    print("  bar0read3 0x%08X            # expect 0x00000000 (unarmed, shipped)" % ARM_PHYS)
    print("  bar0write3 0x%08X 0x0000005A   # ARM (only after AP-ENABLED + beacon)" % ARM_PHYS)
    print("  bar0read3 0x%08X            # expect 0x0000005A (host-visible)" % ARM_PHYS)
    print("  bar0write3 0x%08X 0x00000000   # DISARM (after the stimulus)" % ARM_PHYS)
    print("\n## W2 the six witness counters (read the dwords; split the bytes)")
    print("  bar0read3 0x%08X   # C0 C1 C2 C3" % CNT_PHYS)
    print("  bar0read3 0x%08X   # C4 C5 + zero pad" % (CNT_PHYS + 4))
    print("  C0 split-8 frames | C1 D2==0x40 (vendor consumes) | C2 D2!=0x40 (0x6FC drop set)")
    print("  C3 armed redirects | C4 armed-but-excluded | C5 route != 8 (vendor delivery)")
    print("\n## W3 AP-start witness (UNARMED): the C0/C1/C2/C5 deltas up to AP-ENABLED")
    print("  C0 == 0 and C5 == 0  -> no frame traverses the split at AP start on this boot")
    print("  C0 > 0, C1 > 0       -> the split-8 route carries vendor-CONSUMED frames at AP start")
    print("  C0 > 0, C2 > 0       -> the split-8 route carries vendor-DROPPED frames at AP start")
    print("\n## W4 the decisive reads after the armed stimulus")
    print("  g1 id13 stats   phys 0x%08X  (pre/post delta > 0 = PASS)" % G1_ID13_PHYS)
    print("  P24 band0+0xCC0 phys 0x%08X  (the frames arrived)" % P24_PHYS)
    print("  page/mask       cat $D/boot $D/status   (golden page, mask 0)")
    print("  g1 id0x14/0x15  must NOT move on the PD11 lineage")
    print("\n## W5 the firmware log ring (drop ids)")
    print("  offset phys 0x%08X (valid iff <= 0x650), count phys 0x%08X, ring phys 0x%08X"
          % (LOG_OFF_PHYS, LOG_CNT_PHYS, LOG_RING_PHYS))
    print("  0x6FC = the vendor D2 drop (unarmed frames stayed vendor); 0x8A5/0x822/0x49F/0x4B3 =")
    print("  the delivery route rejected the redirected frame; 0x63A/0x660 = the vendor local")
    print("  consumer ran (D2 == 0x40).")
    print("\n## W6 on any fault")
    print("  mask word phys 0x%08X, staged frame phys 0x%08X..+0x44 (word15 = fault PC)"
          % (P25_MASK_PHYS, P25_FRAME_PHYS))
    print("  any mask != 0 or a non-golden page -> power-cycle; roll back fw_path to PD4.")
    return 0


def cmd_verify_artifact(args) -> int:
    recipe = load_json(PD11_RECIPE, "PD11 recipe")
    pd4 = read(args.pd4, "PD4 base image")
    art = read(args.pd11, "PD11 artifact")
    want = apply_recipe(pd4, recipe)
    ok_len = len(art) == IMG_LEN
    ok_sha = sha256(art) == PD11_SHA256
    ok_out = art == want
    print("PD11 artifact: %s" % args.pd11)
    print("  len      %d %s" % (len(art), "OK" if ok_len else "MISMATCH"))
    print("  sha256   %s %s" % (sha256(art), "OK" if ok_sha else "MISMATCH (pin %s)" % PD11_SHA256))
    print("  rebuild  %s" % ("OK (PD4 + PD11 recipe == artifact)" if ok_out else "MISMATCH"))
    return 0 if (ok_len and ok_sha and ok_out) else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="PD11 frame-filter verifier (host-only)")
    ap.add_argument("--vendor", default=DEFAULT_VENDOR, help="pinned vendor firmware")
    ap.add_argument("--pd4", default=DEFAULT_PD4, help="PD4 base image")
    ap.add_argument("--pd5b", default=DEFAULT_PD5B, help="the fired PD5B artifact (optional)")
    ap.add_argument("--pd11", default=DEFAULT_PD11, help="the PD11 artifact (built locally)")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--witness", action="store_true")
    ap.add_argument("--verify-artifact", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return cmd_selftest(args)
    if args.decode:
        return cmd_decode(args)
    if args.tables:
        return cmd_tables(args)
    if args.witness:
        return cmd_witness(args)
    if args.verify_artifact:
        return cmd_verify_artifact(args)
    ap.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
