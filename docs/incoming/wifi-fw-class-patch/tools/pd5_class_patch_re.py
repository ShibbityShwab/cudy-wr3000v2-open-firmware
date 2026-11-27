#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""pd5_class_patch_re.py - PD5-CLASS: the RX class-gate firmware patch, re-derivation + KAT.

Lane: wifi-fw-class-patch (HOST-ONLY).  This tool is DEVICE-FREE: it reads the
pinned local firmware images in place, decodes the two candidate patch sites
(the RX gate vs the init template packer), re-derives the recipe, and runs the
KAT (known-answer assertions) for the built PD5 artifact.  It never contacts
the router, copies no vendor bytes into tracked text and writes nothing.

Modes
-----
    --decode    disassemble the gate site (0xB9864-0xB9D54), the packer variant
                (0x470B0/0x4752C-0x475DE) and the patched window, pre/post
    --census    literal/reference census (0x16FBB8, 0x40000280 block, the
                class-mask compare pairs) that grounds the placement decision
    --recipe    print the recipe JSON this lane ships (read from disk)
    --selftest  the KAT: static decode + recipe + full-image/artifact checks.
                Requires the built artifacts under /home/shibbityshwab/fwpatch/
                (build first: see README.md).  Exit 0 iff every check passes.
    --static    the host-only subset of the KAT that needs no built artifact
                (decode + recipe + PD4 re-derivation); the reproducible core.

Every CA below is a CPU address; file offset = CA - 0x40000 (the image loads
at CPU 0x40000).  The class byte gate/landing facts are cited from the
wifi-rx-class-gate lane (49/49) and the bench ledgers; this tool re-derives
the instruction bytes it patches and the vendor value it restores.

Usage:
    .provision-venv/bin/python opensource/docs/incoming/wifi-fw-class-patch/tools/pd5_class_patch_re.py --selftest
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile

CPU_BASE = 0x40000

# ---------------------------------------------------------------------------
# Pins (local evidence paths; nothing here is committed)
# ---------------------------------------------------------------------------
VENDOR_FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
PD4_FW = os.environ.get(
    "HI5622_PD4_FW",
    "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin")
FW_DIR = os.environ.get("HI5622_FWPATCH", "/home/shibbityshwab/fwpatch")
ARTIFACT = os.path.join(FW_DIR, "FIRMWARE.PD5-CLASS.bin")
ARTIFACT_ALT = os.path.join(FW_DIR, "FIRMWARE.PD5_CLASS.bin")
ARTIFACT_PD5B = os.path.join(FW_DIR, "FIRMWARE.PD5B-MGMT.bin")
ARTIFACT_PD5B_ALT = os.path.join(FW_DIR, "FIRMWARE.PD5B_MGMT.bin")
MANIFEST = os.path.join(FW_DIR, "manifest.json")

VENDOR_PIN = {
    "sha256": "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b",
    "len": 928920,
}
PD4_PIN = {
    "sha256": "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1",
    "len": 928920,
}

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(LANE))))
RECIPE_PATH = os.path.join(LANE, "PD5-CLASS.recipe.json")
PD5B_RECIPE_PATH = os.path.join(LANE, "PD5B-MGMT.recipe.json")
PD4_RECIPE_PATH = os.path.normpath(os.path.join(
    REPO, "opensource", "docs", "incoming", "wifi-irq-unmask", "PD4.recipe.json"))
BUILDER = os.path.normpath(os.path.join(
    REPO, "opensource", "docs", "incoming", "wifi-bench-tooling", "tools",
    "fw_patch_builder.py"))

# ---------------------------------------------------------------------------
# The sites (CA; the recipe works on file offsets)
# ---------------------------------------------------------------------------
# Site A: the RX class gate (the current drop surface).
GCLASS = 0xB9864          # cmp r4,#3 ; beq DROP ; cbz r4 DROP   (drop set {0,3})
GCLASS_DROP = 0xB989A
GCLS_READ = 0xB982A       # ldrb r4,[r0,#-0x1d] = u8[slot+0x1F] (class byte)
GMGMT1 = 0xB9CFE          # ldrb r2,[r5,#8] ; and #0xf0 ; cmp #0x10 ; beq PASS
GMGMT1_PASS = 0xB9D16
GMGMT1_DROP_LOG = 0x984
GMGMT2 = 0xB9D3C          # ldrb r2,[r0,#8] ; and #0xf0 ; cmp #0x10 ; beq PASS
GMGMT2_PASS = 0xB9D4E
GMGMT2_DROP_LOG = 0x6ED
NORM = 0xB99CC            # the class-byte repack into rxinfo[8]
# Site B: the init template packer (the chosen placement).
PACKER_HEAD = 0x46F84     # r2 = 0x40000280 (literal 0x4719C); r1 = 0x16FBB8 (0x471A0)
TPL_POOL_BASE = 0x4719C   # the 0x40000280 literal slot
TPL_POOL_REC = 0x471A0    # the 0x16FBB8 literal slot (r1 = the template record)
TPL_SANITY_LIT = 0x723E4  # the 0x723CE sanity gate's copy of the same literal
SL_CONST = 0x46EC8        # mov.w sl, #1 (the dispatch compares the chip type against it)
DISPATCH = 0x470B0        # bl 0x40D60 ; cmp r0,sl ; bne.w 0x4752C
VARIANT = 0x4752C         # the chip-type != 1 packer variant
CLASS_LOAD = 0x47586      # ldr r3,[r2,#0x4c] = u32[0x400002CC]
CLASS_UBFX = 0x47588      # ubfx r3,r3,#9,#4   <- THE PATCHED INSTRUCTION
CLASS_STORE = 0x4758C     # strb r3,[r1,#0x1f] -> template record +0x1F
VARIANT_TAIL = 0x475DE    # b 0x47124 (re-join)
TYPE1_CLASS_LOAD = 0x4710A   # the chip-type-1 class store pair (skipped on our chip)
TYPE1_CLASS_STORE = 0x47110

# The recipe window (file offsets/len; see PD5-CLASS.recipe.json).
SEG_FILE = 0x7586
SEG_LEN = 8
SEG_SRC_SHA16 = "7a8f44e15d238458"
SEG_SRC = bytes.fromhex("d36cc3f34323cb77")
SEG_PATCHED = bytes.fromhex("d36c012300bfcb77")
# The two gate-side compare immediates the rejected placement (a) would change.
GATE_ALT_1 = (0xB9D04, bytes.fromhex("102b"), bytes.fromhex("702b"))  # cmp r3,#0x10 -> #0x70
GATE_ALT_2 = (0xB9D42, bytes.fromhex("1029"), bytes.fromhex("7029"))  # cmp r1,#0x10 -> #0x70

# PD5B-MGMT (diagnostic B): the two compares above ARE the patch; everything else stays.
PD5B_SEGS = [
    (0x79D04, bytes.fromhex("102b"), bytes.fromhex("702b"),
     "cmp r3, #0x70", "d4c91cf4c789c996"),   # Gmgmt #1 @ CPU 0xB9D04
    (0x79D42, bytes.fromhex("1029"), bytes.fromhex("7029"),
     "cmp r1, #0x70", "48bdf18e74045282"),   # Gmgmt #2 @ CPU 0xB9D42
]
PD5B_PIN = "8cbcb8fd42baecc40a3e135f69f41f669a66835d1416ddcb39022de66c0a6f34"
PD5B_NAME = "PD5B_MGMT"

# Bench pins (read-only evidence, from the ledgers - not re-fired here).
LIVE_CLASS_WORD = 0x00004F2E   # u32 @ phys 0x403B82CC (the corrected W3 fire)
LIVE_CLASS_NIBBLE = (LIVE_CLASS_WORD >> 9) & 0xF   # 7
LIVE_FWD_NIBBLE = (LIVE_CLASS_WORD >> 1) & 0xF     # 7
TEMPLATE_BYTE_CPU = 0x16FBB8 + 0x1F
TEMPLATE_BYTE_IDENTITY_PHYS = 0x40000000 + 0x6B8000 + TEMPLATE_BYTE_CPU   # 0x40827BD7
TEMPLATE_BYTE_FOLD_PHYS = TEMPLATE_BYTE_IDENTITY_PHYS + 0x60000           # 0x40887BD7 (falsified)

REQUIRED_IMAGE_LEN = 928920
ENTRY_WORDS_END = 0x08
EXCP_RECORD_END = 0x50


# ---------------------------------------------------------------------------
# Tiny check harness
# ---------------------------------------------------------------------------
class Checks:
    def __init__(self, label: str):
        self.label = label
        self.rows: list[tuple[str, bool, str]] = []

    def ck(self, name: str, ok: bool, detail: str = "") -> bool:
        self.rows.append((name, bool(ok), detail))
        return bool(ok)

    @property
    def passed(self) -> int:
        return sum(1 for _, ok, _ in self.rows if ok)

    @property
    def failed(self) -> int:
        return sum(1 for _, ok, _ in self.rows if not ok)

    def report(self, verbose: bool = False) -> int:
        for name, ok, detail in self.rows:
            if not ok:
                print("FAIL:", name, ("- " + detail) if detail else "")
            elif verbose:
                print("PASS:", name)
        total = len(self.rows)
        print("%s: %d/%d PASS" % (self.label, self.passed, total))
        return 0 if self.failed == 0 else 1


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha16(data: bytes) -> str:
    return sha256(data)[:16]


def read(path: str) -> bytes:
    with open(path, "rb") as f:
        return f.read()


def has_capstone() -> bool:
    try:
        import capstone  # noqa: F401
        return True
    except Exception:
        return False


def md():
    from capstone import CS_ARCH_ARM, CS_MODE_THUMB, Cs
    d = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    d.detail = False
    return d


def disasm(blob: bytes, cpu: int, nbytes: int):
    """Decode nbytes of image at CA cpu; returns [(addr, mnemonic, op_str, bytes)]."""
    off = cpu - CPU_BASE
    return [(i.address, i.mnemonic, i.op_str, bytes(i.bytes))
            for i in md().disasm(blob[off:off + nbytes], cpu)]


def insn_str(blob: bytes, cpu: int, nbytes: int) -> str:
    return " ; ".join(m + (" " + o if o else "") for _, m, o, _ in disasm(blob, cpu, nbytes))


def insn_str_raw(data: bytes) -> str:
    """Decode a raw Thumb byte string (addresses irrelevant, 16-bit alignment)."""
    return " ; ".join(m + (" " + o if o else "") for _, m, o, _ in
                      [(i.address, i.mnemonic, i.op_str, i.bytes) for i in md().disasm(data, 0)])


def insns_raw(data: bytes):
    return [(i.address, i.mnemonic, i.op_str, bytes(i.bytes)) for i in md().disasm(data, 0)]


def u32(blob: bytes, cpu: int) -> int:
    return struct.unpack_from("<I", blob, cpu - CPU_BASE)[0]


def apply_recipe_source(blob: bytes, rec: dict, checks: Checks, origin: str) -> bytes:
    """Apply one hi5622-fw-patch-recipe/1 document to a blob (sha16-verified)."""
    out = bytearray(blob)
    for i, seg in enumerate(rec["segments"]):
        off = int(seg["file"])
        ln = int(seg["len"])
        pat = bytes.fromhex(seg["patched_hex"])
        src = bytes(out[off:off + ln])
        checks.ck("%s seg%d window sha16" % (origin, i), sha16(src) == seg["source_sha16"],
                  "got %s want %s" % (sha16(src), seg["source_sha16"]))
        checks.ck("%s seg%d len" % (origin, i), len(pat) == ln)
        out[off:off + ln] = pat
    return bytes(out)


def recipe_of(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def recipe_file_args() -> list[str]:
    """Every lane recipe (the builder must load all to verify the manifest)."""
    args: list[str] = []
    for path in (RECIPE_PATH, PD5B_RECIPE_PATH):
        if os.path.isfile(path):
            args += ["--recipe-file", path]
    return args


# ---------------------------------------------------------------------------
# --decode
# ---------------------------------------------------------------------------
def cmd_decode() -> int:
    pd4 = read(PD4_FW)
    art = read(ARTIFACT if os.path.isfile(ARTIFACT) else ARTIFACT_ALT) \
        if (os.path.isfile(ARTIFACT) or os.path.isfile(ARTIFACT_ALT)) else None
    print("# PD5-CLASS decode (PD4 base, host-only; CA = file offset + 0x%X)" % CPU_BASE)
    print()
    print("## SITE A - the RX class gate that drops the live class (PD4 base)")
    for cpu, n, label in [
        (GCLS_READ, 0x0A, "Gclass input half (class byte = rxinfo[0x13])"),
        (GCLASS, 0x0C, "Gclass: cmp #3 / beq / cbz -> DROP set {0,3}"),
        (NORM, 0x1E, "normalization: class nibble -> rxinfo[8] bits 4-7"),
        (GMGMT1, 0x0A, "Gmgmt #1: rxinfo[8] & 0xF0 == 0x10 (class == 1)"),
        (GMGMT2, 0x0A, "Gmgmt #2: the second class == 1 check"),
    ]:
        print("  -- %s @CA 0x%X" % (label, cpu))
        for a, m, o, b in disasm(pd4, cpu, n):
            print("    CA 0x%08X file 0x%06X  %-8s %-24s %s"
                  % (a, a - CPU_BASE, m, o, b.hex()))
    print()
    print("## SITE B - the chip-type-3 init template packer (chosen placement)")
    for cpu, n, label in [
        (PACKER_HEAD, 0x0A, "packer head: r2 = 0x40000280, r1 = 0x16FBB8"),
        (SL_CONST, 8, "the dispatch constant: sl = 1 (the chip-type-1 value)"),
        (DISPATCH, 0x0A, "chip-type dispatch: type != 1 -> variant"),
        (VARIANT, 0x68, "the chip-type-3 variant (class store at 0x4758C)"),
        (VARIANT_TAIL, 0x04, "variant tail: b 0x47124 (re-join)"),
        (TYPE1_CLASS_LOAD, 0x0C, "chip-type-1 class pair (skipped on our chip)"),
    ]:
        print("  -- %s @CA 0x%X" % (label, cpu))
        for a, m, o, b in disasm(pd4, cpu, n):
            print("    CA 0x%08X file 0x%06X  %-8s %-24s %s"
                  % (a, a - CPU_BASE, m, o, b.hex()))
    print()
    print("## THE PATCHED WINDOW (file 0x%X, len %d)" % (SEG_FILE, SEG_LEN))
    print("  base   :", SEG_SRC.hex(), " ->", insn_str(pd4, SEG_FILE + CPU_BASE, SEG_LEN))
    print("  patched:", SEG_PATCHED.hex(), " ->", insn_str_raw(SEG_PATCHED))
    if art is not None:
        print("  built  :", art[SEG_FILE:SEG_FILE + SEG_LEN].hex(), " ->",
              insn_str(art, SEG_FILE + CPU_BASE, SEG_LEN))
    else:
        print("  built  : (artifact not present)")
    print()
    print("## SITE A alternative (NOT applied - rejected placement (a))")
    for cpu, raw, pat in [GATE_ALT_1, GATE_ALT_2]:
        print("  CA 0x%08X: %s -> %s  (%s -> %s)"
              % (cpu, raw.hex(), pat.hex(), insn_str_raw(raw), insn_str_raw(pat)))
    return 0


# ---------------------------------------------------------------------------
# --census
# ---------------------------------------------------------------------------
def find_dword(blob: bytes, value: int) -> list[int]:
    needle = struct.pack("<I", value)
    out, i = [], 0
    while True:
        i = blob.find(needle, i)
        if i < 0:
            return out
        out.append(i)
        i += 1


def class_mask_pairs(blob: bytes, lo_cpu: int, hi_cpu: int) -> list[tuple[int, int]]:
    """All `and rX, rY, #0xf0` immediately followed by `cmp rX, #0x10` pairs."""
    ins = disasm(blob, lo_cpu, hi_cpu - lo_cpu)
    out = []
    for k, (a, m, o, _b) in enumerate(ins):
        if m != "and" or not o.endswith("#0xf0"):
            continue
        dst = o.split(",")[0].strip()
        for a2, m2, o2, _b2 in ins[k + 1:k + 3]:
            if m2 == "cmp" and o2 == "%s, #0x10" % dst:
                out.append((a, a2))
                break
    return out


def cmd_census() -> int:
    pd4 = read(PD4_FW)
    vendor = read(VENDOR_FW)
    print("# PD5-CLASS census (PD4 base; CA = file + 0x%X)" % CPU_BASE)
    print()
    print("## template record literal 0x16FBB8: every dword reference in the image")
    for off in find_dword(pd4, 0x16FBB8):
        print("  literal @CA 0x%08X (file 0x%06X)" % (off + CPU_BASE, off))
    print()
    print("## RC-config block 0x40000280: every dword reference (base of the packer r2)")
    for off in find_dword(pd4, 0x40000280):
        print("  literal @CA 0x%08X (file 0x%06X)" % (off + CPU_BASE, off))
    print()
    print("## 0x400002CC / 0x400002C4 / 0x400002C8 / 0x400002D0 / 0x400002D4 literals")
    for v in (0x400002C4, 0x400002C8, 0x400002CC, 0x400002D0, 0x400002D4):
        hits = find_dword(pd4, v)
        print("  0x%08X: %s" % (v, [hex(h + CPU_BASE) for h in hits] or "none"))
    print("  (the class word is addressed as [r2,#0x4c] with r2 = 0x40000280 from 0x46F84;"
          " no absolute literal exists)")
    print()
    print("## class-mask compare pairs (and #0xf0 ; cmp #0x10) in the RX builder 0xB9780-0xBA200")
    for a1, a2 in class_mask_pairs(pd4, 0xB9780, 0xBA200):
        print("  CA 0x%08X and ... ; CA 0x%08X cmp ..." % (a1, a2))
    print()
    print("## PD4 vs vendor byte differences (the PD4 base is vendor + 2 segments)")
    diffs = [i for i, (a, b) in enumerate(zip(pd4, vendor)) if a != b]
    shown = [hex(d) for d in diffs[:8]]
    if len(diffs) > 8:
        shown.append("...")
    print("  differing bytes: %d at %s" % (len(diffs), shown))
    print()
    print("## our patch window vs PD4 (must be exactly the class-stamp instruction)")
    diffs = [i for i in range(len(pd4)) if i >= SEG_FILE and i < SEG_FILE + SEG_LEN]
    print("  window source :", pd4[SEG_FILE:SEG_FILE + SEG_LEN].hex())
    print("  window patched:", SEG_PATCHED.hex())
    print("  changed bytes :", [hex(i) for i in range(SEG_FILE, SEG_FILE + SEG_LEN)
                                if pd4[i] != SEG_PATCHED[i - SEG_FILE]])
    print()
    print("## live pins (bench, cited not re-fired)")
    print("  u32[0x400002CC] = 0x%08X -> class nibble (>>9)&0xF = %d, fwd source (>>1)&0xF = %d"
          % (LIVE_CLASS_WORD, LIVE_CLASS_NIBBLE, LIVE_FWD_NIBBLE))
    print("  template class byte: fw 0x%X -> identity phys 0x%08X (BAR0 0x%X);"
          " the +0x60000 fold 0x%08X read 0xff live (window miss)"
          % (TEMPLATE_BYTE_CPU, TEMPLATE_BYTE_IDENTITY_PHYS,
             TEMPLATE_BYTE_IDENTITY_PHYS - 0x40000000, TEMPLATE_BYTE_FOLD_PHYS))
    return 0


def cmd_recipe() -> int:
    doc = recipe_of(RECIPE_PATH)
    print(json.dumps(doc, indent=2))
    return 0


# ---------------------------------------------------------------------------
# --static: the host-only KAT core (no built artifact needed)
# ---------------------------------------------------------------------------
def static_checks(ck: Checks) -> dict:
    vendor = read(VENDOR_FW)
    pd4 = read(PD4_FW)
    rec = recipe_of(RECIPE_PATH)
    pd4_rec = recipe_of(PD4_RECIPE_PATH)

    # ---- pins -------------------------------------------------------------
    ck.ck("vendor pin sha256/len", sha256(vendor) == VENDOR_PIN["sha256"]
          and len(vendor) == VENDOR_PIN["len"])
    ck.ck("PD4 base pin sha256/len", sha256(pd4) == PD4_PIN["sha256"]
          and len(pd4) == PD4_PIN["len"])
    ck.ck("image length is the pinned 928,920 B", len(pd4) == REQUIRED_IMAGE_LEN)

    # ---- PD4 re-derivation (route B provenance) ---------------------------
    pd4_rb = apply_recipe_source(vendor, pd4_rec, ck, "PD4 recipe")
    ck.ck("PD4 artifact == vendor + committed PD4 recipe (byte-exact)", pd4_rb == pd4)

    # ---- recipe document --------------------------------------------------
    ck.ck("recipe schema", rec.get("schema") == "hi5622-fw-patch-recipe/1")
    ck.ck("recipe name PD5_CLASS", rec.get("name") == "PD5_CLASS")
    ck.ck("recipe source pins the PD4 base sha256/len",
          rec.get("source", {}).get("sha256") == PD4_PIN["sha256"]
          and rec.get("source", {}).get("len") == PD4_PIN["len"])
    ck.ck("recipe based_on is null (single delta on the PD4 artifact)",
          rec.get("based_on") is None)
    ck.ck("recipe has exactly one segment", len(rec.get("segments") or []) == 1)
    seg = (rec.get("segments") or [{}])[0]
    ck.ck("segment file/len = 0x7586/8", int(seg.get("file", -1)) == SEG_FILE
          and int(seg.get("len", -1)) == SEG_LEN)
    ck.ck("segment source_sha16 matches the PD4 window", seg.get("source_sha16") == SEG_SRC_SHA16
          and SEG_SRC_SHA16 == sha16(pd4[SEG_FILE:SEG_FILE + SEG_LEN]))
    ck.ck("segment patched_hex is our 8 patch bytes", seg.get("patched_hex") == SEG_PATCHED.hex())
    ck.ck("segment isa=thumb and the builder decode expectation is exact",
          seg.get("isa") == "thumb" and seg.get("expect")
          == "ldr r3, [r2, #0x4c] ; movs r3, #1 ; nop ; strb r3, [r1, #0x1f]")
    # recipe window must not touch the protected image header / entry words
    ck.ck("segment outside the image header 0x00-0x%X" % EXCP_RECORD_END,
          int(seg["file"]) >= EXCP_RECORD_END)
    ck.ck("PD4 recipe does not touch the image header either",
          all(int(s["file"]) >= EXCP_RECORD_END for s in pd4_rec["segments"]))

    # ---- site A: the gate (the drop surface) ------------------------------
    ins = disasm(pd4, GCLASS, 6)
    ck.ck("Gclass is cmp r4,#3 ; beq DROP ; cbz r4,DROP (drop set {0,3})",
          [(m, o) for _, m, o, _ in ins]
          == [("cmp", "r4, #3"), ("beq", "#0xb989a"), ("cbz", "r4, #0xb989a")])
    ck.ck("Gclass drop target is the shared drop block 0x%X" % GCLASS_DROP,
          ins[1][2] == "#0x%x" % GCLASS_DROP
          and ins[2][2].endswith("#0x%x" % GCLASS_DROP))
    # exact two-instruction read+shift
    read_ins = disasm(pd4, 0xB982A, 4) + disasm(pd4, 0xB9832, 2)
    ck.ck("class nibble = high nibble of the descriptor byte at slot+0x1F",
          [(m, o) for _, m, o, _ in read_ins]
          == [("ldrb", "r4, [r0, #-0x1d]"), ("lsrs", "r4, r4, #4")])
    ck.ck("the live class 7 is NOT in Gclass's drop set {0,3} (7 passes Gclass)",
          LIVE_CLASS_NIBBLE not in (0, 3))
    nins = disasm(pd4, NORM, 0x1E)
    ck.ck("normalization places the class nibble in rxinfo[8] bits 4-7",
          any(m == "bfi" and o == "r1, r2, #4, #4" for _, m, o, _ in nins)
          and any(m == "lsrs" and o == "r2, r2, #4" for _, m, o, _ in nins))
    pairs = class_mask_pairs(pd4, 0xB9780, 0xBA200)
    ck.ck("exactly TWO class==1 checks in the mgmt delivery path (0xB9CFE + 0xB9D3C)",
          len(pairs) == 2 and pairs[0][1] == GMGMT1 + 6 and pairs[1][1] == GMGMT2 + 6,
          "pairs=%s" % pairs)
    g1 = disasm(pd4, GMGMT1, 0x0A)
    ck.ck("Gmgmt #1 = ldrb rxinfo[8] ; and #0xf0 ; cmp #0x10 ; beq PASS",
          [(m, o) for _, m, o, _ in g1]
          == [("ldrb", "r2, [r5, #8]"), ("and", "r3, r2, #0xf0"),
              ("cmp", "r3, #0x10"), ("beq", "#0xb9d16")])
    g2 = disasm(pd4, GMGMT2, 0x0A)
    ck.ck("Gmgmt #2 = the same class==1 check (the second site)",
          [(m, o) for _, m, o, _ in g2]
          == [("ldrb", "r2, [r0, #8]"), ("and", "r1, r2, #0xf0"),
              ("cmp", "r1, #0x10"), ("beq", "#0xb9d4e")])
    ck.ck("the live class 7 fails BOTH mgmt ==1 checks (7 != 1)", LIVE_CLASS_NIBBLE != 1)
    ck.ck("Gmgmt #1 drop log id 0x984, Gmgmt #2 drop log id 0x6ED (from the call sites)",
          insn_str(pd4, 0xB9D08, 4) == "movw r1, #0x984"
          and insn_str(pd4, 0xB9D48, 4) == "movw r1, #0x6ed")
    # the rejected alternative (a): two compare immediates, both required
    for cpu, raw, pat in (GATE_ALT_1, GATE_ALT_2):
        ck.ck("alternative (a) raw compare at 0x%X is cmp #0x10" % cpu,
              pd4[cpu - CPU_BASE:cpu - CPU_BASE + 2] == raw)
        ck.ck("alternative (a) hypothetical bytes at 0x%X decode to cmp #0x70" % cpu,
              insn_str_raw(pat) == {"0xb9d04": "cmp r3, #0x70",
                                    "0xb9d42": "cmp r1, #0x70"}[("0x%x" % cpu)],
              insn_str_raw(pat))
    ck.ck("recipe does NOT contain the gate alternative bytes",
          bytes.fromhex(seg["patched_hex"]) not in (GATE_ALT_1[2], GATE_ALT_2[2])
          and int(seg["file"]) != GATE_ALT_1[0] - CPU_BASE
          and int(seg["file"]) != GATE_ALT_2[0] - CPU_BASE)

    # ---- site B: the packer (the chosen placement) ------------------------
    head = disasm(pd4, PACKER_HEAD, 8)
    ck.ck("packer head: ldr r2 = [pc,#0x214] ; ldr r1 = [pc,#0x218]",
          [(m, o) for _, m, o, _ in head]
          == [("ldr", "r2, [pc, #0x214]"), ("ldr", "r1, [pc, #0x218]"),
              ("ldr", "r3, [r2, #0x28]"), ("strb", "r3, [r1]")])
    ck.ck("packer r2 literal = RC-config block 0x40000280, r1 literal = template 0x16FBB8",
          u32(pd4, TPL_POOL_BASE) == 0x40000280 and u32(pd4, TPL_POOL_REC) == 0x16FBB8)
    ck.ck("template record literal is referenced by exactly two code sites (packer + sanity gate)",
          find_dword(pd4, 0x16FBB8) == [TPL_POOL_REC - CPU_BASE, TPL_SANITY_LIT - CPU_BASE])
    ck.ck("0x723CE sanity gate reads u8[0x16FBB8] (record byte 0)",
          u32(pd4, TPL_SANITY_LIT) == 0x16FBB8
          and any(m == "ldrb" and o == "r3, [r3]"
                  for _, m, o, _ in disasm(pd4, 0x723CE, 0x0E)))
    ck.ck("the dispatch constant sl = 1 (mov.w sl,#1 at 0x46EC8, the type-1 value)",
          insn_str(pd4, SL_CONST, 4) == "mov.w sl, #1")
    sl_writers = []
    for a, m, o, _b in disasm(pd4, SL_CONST, DISPATCH - SL_CONST):
        if o and o.split(",")[0].strip() in ("sl", "r10") \
                and not m.startswith(("str", "stm", "push", "cmp", "tst")):
            sl_writers.append((a, m, o))
    ck.ck("no other sl writer between the constant and the dispatch (sl stays 1)",
          len(sl_writers) == 1 and sl_writers[0][0] == SL_CONST,
          "writers=%s" % sl_writers)
    disp = disasm(pd4, DISPATCH, 0x0A)[:3]
    ck.ck("chip-type dispatch: bl 0x40D60 ; cmp r0,sl ; bne.w 0x4752C (variant)",
          [(m, o) for _, m, o, _ in disp]
          == [("bl", "#0x40d60"), ("cmp", "r0, sl"), ("bne.w", "#0x4752c")])
    ck.ck("type dispatch returns 3 for efuse u8 0x86 (not 2/0x34/5/0x85 -> type 3)",
          any(m == "movs" and o == "r0, #3" for _, m, o, _ in disasm(pd4, 0x40D80, 4)))
    ck.ck("our chip's type-1 tail class pair (0x4710A/0x47110) is not executed on the variant path",
          disasm(pd4, TYPE1_CLASS_LOAD, 4)[0][0] == TYPE1_CLASS_LOAD
          and DISPATCH < TYPE1_CLASS_LOAD < VARIANT)
    ck.ck("variant class load is [r2,#0x4c] = u32[0x400002CC] (r2 = 0x40000280)",
          insn_str(pd4, CLASS_LOAD, 2) == "ldr r3, [r2, #0x4c]"
          and 0x40000280 + 0x4C == 0x400002CC)
    ck.ck("variant class extract is ubfx r3,r3,#9,#4",
          insn_str(pd4, CLASS_UBFX, 4) == "ubfx r3, r3, #9, #4")
    ck.ck("variant class store is strb r3,[r1,#0x1f] = template record +0x1F",
          insn_str(pd4, CLASS_STORE, 2) == "strb r3, [r1, #0x1f]")
    ck.ck("variant tail re-joins the packer at 0x47124",
          insn_str(pd4, VARIANT_TAIL, 2) == "b #0x47124")
    # r1/r2 (record ptr / config base) must be stable across the executed path
    writers = []
    for cpu0, cpu1 in ((VARIANT, CLASS_STORE + 2),):
        for a, m, o, _b in disasm(pd4, cpu0, cpu1 - cpu0):
            if o and o.split(",")[0].strip() in ("r1", "r2"):
                writers.append((a, m, o))
    for a, m, o, _b in disasm(pd4, DISPATCH, 6):
        if o and o.split(",")[0].strip() in ("r1", "r2"):
            writers.append((a, m, o))
    ck.ck("no r1/r2 writer in the executed variant/dispatch path (template ptr stable)",
          writers == [], "writers=%s" % writers)
    ck.ck("template record +0x1F = rxinfo[0x13] (0x1F == 0xC + 0x13)",
          TEMPLATE_BYTE_CPU - 0x16FBB8 == 0xC + 0x13)
    ck.ck("template class byte conversions: identity 0x40827BD7 / falsified fold 0x40887BD7",
          TEMPLATE_BYTE_IDENTITY_PHYS == 0x40827BD7 and TEMPLATE_BYTE_FOLD_PHYS == 0x40887BD7)

    # ---- the patch: exact bytes and decode --------------------------------
    ck.ck("patch window source bytes are the PD4 template code",
          pd4[SEG_FILE:SEG_FILE + SEG_LEN] == SEG_SRC)
    ck.ck("pre-patch decode", insn_str(pd4, SEG_FILE + CPU_BASE, SEG_LEN)
          == "ldr r3, [r2, #0x4c] ; ubfx r3, r3, #9, #4 ; strb r3, [r1, #0x1f]")
    ck.ck("post-patch decode", insn_str_raw(SEG_PATCHED)
          == "ldr r3, [r2, #0x4c] ; movs r3, #1 ; nop ; strb r3, [r1, #0x1f]")
    ck.ck("the patched instruction `movs r3,#1` stores 1 (the vendor-programmed class)",
          SEG_PATCHED[2:4] == bytes.fromhex("0123") and SEG_PATCHED[0:2] == SEG_SRC[0:2]
          and SEG_PATCHED[6:8] == SEG_SRC[6:8])
    mid = insns_raw(SEG_PATCHED[2:6])
    ck.ck("the patched 4-byte middle is exactly two 16-bit Thumb instructions (alignment kept)",
          len(mid) == 2 and sum(len(b) for _, _, _, b in mid) == 4
          and [m for _, m, _, _ in mid] == ["movs", "nop"],
          "decoded=%s" % [m for _, m, _, _ in mid])
    ck.ck("stamping 1 puts the vendor-programmed class value 1 into the template byte",
          SEG_PATCHED[2] == 0x01 and SEG_PATCHED[3] == 0x23)  # movs r3, #1
    ck.ck("only the 4 bytes of the ubfx change; ldr/strb bytes stay identical",
          [i for i in range(SEG_LEN) if SEG_SRC[i] != SEG_PATCHED[i]] == [2, 3, 4, 5])

    # ---- route A (builder recipe on PD4) == route B (vendor + PD4 + PD5) --
    pd5_a = apply_recipe_source(pd4, rec, ck, "PD5 recipe")
    pd5_b = apply_recipe_source(pd4_rb, rec, ck, "PD5 recipe (route B)")
    ck.ck("route A (PD4 + recipe) == route B (vendor + PD4recipe + recipe)", pd5_a == pd5_b)
    ck.ck("PD5 image keeps the pinned length", len(pd5_a) == REQUIRED_IMAGE_LEN)
    ck.ck("PD5 entry words (file 0x00/0x04) untouched",
          pd5_a[:ENTRY_WORDS_END] == pd4[:ENTRY_WORDS_END] == vendor[:ENTRY_WORDS_END])
    ck.ck("PD5 exception-record/header area (file 0x08-0x%X) untouched" % (EXCP_RECORD_END - 1),
          pd5_a[ENTRY_WORDS_END:EXCP_RECORD_END] == pd4[ENTRY_WORDS_END:EXCP_RECORD_END])
    ck.ck("PD5 differs from PD4 only inside the 8-byte recipe window",
          [i for i, (a, b) in enumerate(zip(pd5_a, pd4)) if a != b] == [0x7588, 0x7589, 0x758a, 0x758b])
    ck.ck("PD5 leaves every gate instruction byte-identical to PD4",
          pd5_a[GCLASS - CPU_BASE:GCLASS - CPU_BASE + 6] == pd4[GCLASS - CPU_BASE:GCLASS - CPU_BASE + 6]
          and pd5_a[GMGMT1 - CPU_BASE:GMGMT1 - CPU_BASE + 10] == pd4[GMGMT1 - CPU_BASE:GMGMT1 - CPU_BASE + 10]
          and pd5_a[GMGMT2 - CPU_BASE:GMGMT2 - CPU_BASE + 10] == pd4[GMGMT2 - CPU_BASE:GMGMT2 - CPU_BASE + 10])
    ck.ck("PD5's only in-image change is the class-stamp store value",
          pd5_a[SEG_FILE:SEG_FILE + SEG_LEN] == SEG_PATCHED)
    return {"pd4": pd4, "vendor": vendor, "recipe": rec, "pd5_route_a": pd5_a}


# ---------------------------------------------------------------------------
# --selftest: the KAT (static + artifact + builder verify + tamper)
# ---------------------------------------------------------------------------
def cmd_selftest(static_only: bool = False, verbose: bool = False) -> int:
    if not has_capstone():
        print("FAIL: capstone missing (use .provision-venv/bin/python, capstone 5.0.7)")
        return 1
    ck = Checks("PD5-CLASS KAT")
    ctx = static_checks(ck)
    pd4 = ctx["pd4"]
    pd5_route_a = ctx["pd5_route_a"]
    rec = ctx["recipe"]

    if static_only:
        return ck.report(verbose)

    # ---- artifacts --------------------------------------------------------
    art_path = ARTIFACT if os.path.isfile(ARTIFACT) else (
        ARTIFACT_ALT if os.path.isfile(ARTIFACT_ALT) else None)
    if art_path is None:
        ck.ck("built artifact present under %s" % FW_DIR, False,
              "missing both FIRMWARE.PD5-CLASS.bin and FIRMWARE.PD5_CLASS.bin "
              "(build it first; see README.md)")
        return ck.report(verbose)
    art = read(art_path)
    ck.ck("artifact length 928,920 B", len(art) == REQUIRED_IMAGE_LEN)
    ck.ck("artifact == route A output (full-image, byte-exact)", art == pd5_route_a)
    ck.ck("artifact sha256 is the recorded pin 36aded21...1125",
          sha256(art) == "36aded216a3b7c56dde34e52c468808593ec9ae2d849ced372a720b7d2491125")
    ck.ck("artifact entry words (file 0x00/0x04) untouched", art[:ENTRY_WORDS_END] == pd4[:ENTRY_WORDS_END])
    ck.ck("artifact exception-record area (file 0x08-0x4F) untouched",
          art[ENTRY_WORDS_END:EXCP_RECORD_END] == pd4[ENTRY_WORDS_END:EXCP_RECORD_END])
    ck.ck("artifact differs from PD4 in exactly the 4 patched bytes",
          [i for i, (a, b) in enumerate(zip(art, pd4)) if a != b] == [0x7588, 0x7589, 0x758a, 0x758b])
    ck.ck("artifact window bytes == recipe patched_hex",
          art[SEG_FILE:SEG_FILE + SEG_LEN] == bytes.fromhex(rec["segments"][0]["patched_hex"]))
    ck.ck("artifact patched window disassembles to movs r3,#1 ; nop",
          insn_str_raw(art[SEG_FILE:SEG_FILE + SEG_LEN])
          == "ldr r3, [r2, #0x4c] ; movs r3, #1 ; nop ; strb r3, [r1, #0x1f]")
    # the dash-named artifact and the builder-named artifact are the same bytes
    if os.path.isfile(ARTIFACT) and os.path.isfile(ARTIFACT_ALT):
        ck.ck("FIRMWARE.PD5-CLASS.bin == FIRMWARE.PD5_CLASS.bin (same sha256)",
              read(ARTIFACT) == read(ARTIFACT_ALT))
    # the manifest binds the artifact to the recipe
    ck.ck("builder manifest present", os.path.isfile(MANIFEST))
    if os.path.isfile(MANIFEST):
        man = recipe_of(MANIFEST)
        entries = [b for b in man.get("builds", []) if b.get("patch") == "PD5_CLASS"]
        ck.ck("manifest has one PD5_CLASS build with our sha256",
              len(entries) == 1 and entries[0].get("out_sha256") == sha256(art)
              and int(entries[0].get("out_len", -1)) == REQUIRED_IMAGE_LEN)
        ck.ck("manifest source is the pinned PD4 base",
              man.get("source", {}).get("sha256") == PD4_PIN["sha256"])

    # ---- full-image verify through the committed builder CLI -------------
    def run_builder(args: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, BUILDER, "--fw", PD4_FW, "--allow-other-source",
             "--no-decode"] + recipe_file_args() + args,
            capture_output=True, text=True)

    r = run_builder(["--verify", art_path, "--patch", "PD5_CLASS"])
    ck.ck("fw_patch_builder --verify PASS on the artifact", r.returncode == 0,
          (r.stdout or "")[-200:] + (r.stderr or "")[-200:])
    if os.path.isfile(MANIFEST):
        r = run_builder(["--verify-manifest", MANIFEST])
        ck.ck("fw_patch_builder --verify-manifest PASS", r.returncode == 0,
              (r.stdout or "")[-200:] + (r.stderr or "")[-200:])

    # ---- negative control: tamper detection ------------------------------
    scratch = tempfile.mkdtemp(prefix="pd5-kat-", dir=FW_DIR)
    try:
        tampered = os.path.join(scratch, "FIRMWARE.PD5_CLASS.bin")
        data = bytearray(art)
        data[SEG_FILE + 0x2] ^= 0xFF
        with open(tampered, "wb") as f:
            f.write(data)
        r = run_builder(["--verify", tampered, "--patch", "PD5_CLASS"])
        ck.ck("tamper control: a flipped patch byte is REFUSED by the builder",
              r.returncode != 0 and "verify-mismatch" in (r.stderr or ""),
              (r.stderr or "")[-160:])
        # tamper control: an entry-word change is also caught
        data = bytearray(art)
        data[0] ^= 0xFF
        with open(tampered, "wb") as f:
            f.write(data)
        r = run_builder(["--verify", tampered, "--patch", "PD5_CLASS"])
        ck.ck("tamper control: an entry-word change is REFUSED", r.returncode != 0)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    return ck.report(verbose)


# ---------------------------------------------------------------------------
# PD5B-MGMT: the diagnostic (apply the two gate compares, nothing else)
# ---------------------------------------------------------------------------
def cmd_decode_pd5b() -> int:
    pd4 = read(PD4_FW)
    art_path = ARTIFACT_PD5B if os.path.isfile(ARTIFACT_PD5B) else (
        ARTIFACT_PD5B_ALT if os.path.isfile(ARTIFACT_PD5B_ALT) else None)
    art = read(art_path) if art_path else None
    print("# PD5B-MGMT decode (PD4 base, host-only; CA = file offset + 0x%X)" % CPU_BASE)
    print("# diagnostic: rewrite ONLY the two mgmt class==1 compares to accept class 7")
    print()
    print("## SITE A - Gmgmt #1 (0xB9CFE-0xB9D08)")
    for a, m, o, b in disasm(pd4, 0xB9CFE, 0x0C):
        mark = "  <-- PATCHED" if a == 0xB9D04 else ""
        print("    CA 0x%08X file 0x%06X  %-8s %-20s %s%s"
              % (a, a - CPU_BASE, m, o, b.hex(), mark))
    print()
    print("## SITE B - Gmgmt #2 (0xB9D3C-0xB9D46)")
    for a, m, o, b in disasm(pd4, 0xB9D3C, 0x0C):
        mark = "  <-- PATCHED" if a == 0xB9D42 else ""
        print("    CA 0x%08X file 0x%06X  %-8s %-20s %s%s"
              % (a, a - CPU_BASE, m, o, b.hex(), mark))
    print()
    print("## THE TWO PATCHES (file window -> patched)")
    for file, src, pat, expect, sha in PD5B_SEGS:
        print("  file 0x%06X len %d  %s -> %s  (%s -> %s)  src sha16 %s"
              % (file, len(pat), src.hex(), pat.hex(),
                 insn_str_raw(src), insn_str_raw(pat), sha))
    if art is not None:
        for file, src, pat, expect, sha in PD5B_SEGS:
            print("  built: %s" % art[file:file + len(pat)].hex())
    else:
        print("  built: (artifact not present)")
    print()
    print("## SAFETY - the Gclass drop set {0,3} is BYTE-IDENTICAL (not patched)")
    for a, m, o, b in disasm(pd4, GCLASS, 6):
        print("    CA 0x%08X file 0x%06X  %-8s %-20s %s"
              % (a, a - CPU_BASE, m, o, b.hex()))
    print()
    print("## the class arithmetic (what the rewritten compare accepts)")
    for c in (0, 1, 2, 3, 7):
        print("  class %d -> masked 0x%02X -> patched cmp #0x70 passes: %s"
              % (c, c << 4, (c << 4) == 0x70))
    return 0


def cmd_selftest_pd5b(verbose: bool = False) -> int:
    if not has_capstone():
        print("FAIL: capstone missing (use .provision-venv/bin/python)")
        return 1
    ck = Checks("PD5B-MGMT KAT")
    vendor = read(VENDOR_FW)
    pd4 = read(PD4_FW)
    pd4_rec = recipe_of(PD4_RECIPE_PATH)
    rec = recipe_of(PD5B_RECIPE_PATH)

    # ---- pins / provenance ------------------------------------------------
    ck.ck("vendor pin sha256/len", sha256(vendor) == VENDOR_PIN["sha256"]
          and len(vendor) == VENDOR_PIN["len"])
    ck.ck("PD4 base pin sha256/len", sha256(pd4) == PD4_PIN["sha256"]
          and len(pd4) == PD4_PIN["len"])
    pd4_rb = apply_recipe_source(vendor, pd4_rec, ck, "PD4 recipe")
    ck.ck("PD4 artifact == vendor + committed PD4 recipe (byte-exact)", pd4_rb == pd4)

    # ---- the recipe document ---------------------------------------------
    ck.ck("recipe schema", rec.get("schema") == "hi5622-fw-patch-recipe/1")
    ck.ck("recipe name %s" % PD5B_NAME, rec.get("name") == PD5B_NAME)
    ck.ck("recipe source pins the PD4 base sha256/len",
          rec.get("source", {}).get("sha256") == PD4_PIN["sha256"]
          and rec.get("source", {}).get("len") == PD4_PIN["len"])
    ck.ck("recipe based_on is null (single diagnostic delta on PD4)",
          rec.get("based_on") is None)
    segs = rec.get("segments") or []
    ck.ck("recipe has exactly two segments", len(segs) == 2)
    ok_segs = len(segs) == 2
    for i, (file, src, pat, expect, sha) in enumerate(PD5B_SEGS):
        seg = segs[i] if ok_segs else {}
        ck.ck("seg%d file/len = 0x%X/%d" % (i, file, len(pat)),
              int(seg.get("file", -1)) == file and int(seg.get("len", -1)) == len(pat))
        ck.ck("seg%d source_sha16 matches the PD4 window" % i,
              seg.get("source_sha16") == sha
              and sha == sha16(pd4[file:file + len(pat)]))
        ck.ck("seg%d patched_hex is our patch bytes" % i, seg.get("patched_hex") == pat.hex())
        ck.ck("seg%d isa=thumb and the builder decode expectation is exact" % i,
              seg.get("isa") == "thumb" and seg.get("expect") == expect)
        ck.ck("seg%d outside the protected image header" % i, file >= EXCP_RECORD_END)
        ck.ck("seg%d window bytes are the PD4 compare instruction" % i,
              pd4[file:file + len(pat)] == src)
    ck.ck("the two windows do not overlap", len(PD5B_SEGS) == 2
          and PD5B_SEGS[0][0] + 2 <= PD5B_SEGS[1][0])
    ck.ck("neither window touches the Gclass compare (0x79864) or the packer (0x7586)",
          all(f not in (0x79864, 0x7586) for f, _, _, _, _ in PD5B_SEGS))

    # ---- the two sites, pre and post -------------------------------------
    pre1 = insn_str_raw(pd4[0x79D04:0x79D06])
    pre2 = insn_str_raw(pd4[0x79D42:0x79D44])
    ck.ck("pre-patch Gmgmt #1 is cmp r3,#0x10 (class 1)", pre1 == "cmp r3, #0x10")
    ck.ck("pre-patch Gmgmt #2 is cmp r1,#0x10 (class 1)", pre2 == "cmp r1, #0x10")
    ck.ck("post-patch Gmgmt #1 decodes to cmp r3,#0x70", insn_str_raw(PD5B_SEGS[0][2])
          == "cmp r3, #0x70")
    ck.ck("post-patch Gmgmt #2 decodes to cmp r1,#0x70", insn_str_raw(PD5B_SEGS[1][2])
          == "cmp r1, #0x70")
    ck.ck("the two patched sites are the only class==1 compare sites in the RX builder",
          [p[1] - 0x40000 for p in class_mask_pairs(pd4, 0xB9780, 0xBA200)]
          == [PD5B_SEGS[0][0], PD5B_SEGS[1][0]])
    for cpu, _src, _pat in (GATE_ALT_1, GATE_ALT_2):
        ck.ck("gate context: the `and` before the patched compare is unchanged",
              insn_str(pd4, cpu - 4, 4) in ("and r3, r2, #0xf0", "and r1, r2, #0xf0"))
    ck.ck("the beq after Gmgmt #1 targets 0xB9D16 (unchanged)",
          insn_str(pd4, 0xB9D06, 2) == "beq #0xb9d16")
    ck.ck("the beq after Gmgmt #2 targets 0xB9D4E (unchanged)",
          insn_str(pd4, 0xB9D44, 2) == "beq #0xb9d4e")

    # ---- safety: the Gclass protection is not touched ---------------------
    ck.ck("Gclass is cmp r4,#3 ; beq DROP ; cbz r4,DROP (drop set {0,3}) - unchanged",
          [(m, o) for _, m, o, _ in disasm(pd4, GCLASS, 6)]
          == [("cmp", "r4, #3"), ("beq", "#0xb989a"), ("cbz", "r4, #0xb989a")])
    for cpu, raw, _p in (GATE_ALT_1, GATE_ALT_2):
        ck.ck("the patched compare's class arithmetic accepts 7 and rejects 1/2",
              (7 << 4) == 0x70 and (1 << 4) != 0x70 and (2 << 4) != 0x70)
        break

    # ---- route A == route B; the image invariants -------------------------
    pd5b_a = apply_recipe_source(pd4, rec, ck, "PD5B recipe")
    pd5b_b = apply_recipe_source(pd4_rb, rec, ck, "PD5B recipe (route B)")
    ck.ck("route A (PD4 + recipe) == route B (vendor + PD4recipe + recipe)", pd5b_a == pd5b_b)
    ck.ck("PD5B image keeps the pinned length", len(pd5b_a) == REQUIRED_IMAGE_LEN)
    ck.ck("PD5B entry words (file 0x00/0x04) untouched",
          pd5b_a[:ENTRY_WORDS_END] == pd4[:ENTRY_WORDS_END] == vendor[:ENTRY_WORDS_END])
    ck.ck("PD5B exception-record/header area (file 0x08-0x4F) untouched",
          pd5b_a[ENTRY_WORDS_END:EXCP_RECORD_END] == pd4[ENTRY_WORDS_END:EXCP_RECORD_END])
    ck.ck("PD5B differs from PD4 in exactly the two compare-immediate bytes",
          [i for i, (a, b) in enumerate(zip(pd5b_a, pd4)) if a != b]
          == [0x79D04, 0x79D42])
    ck.ck("PD5B does NOT carry the PD5 packer stamp (independent diagnostic)",
          pd5b_a[SEG_FILE:SEG_FILE + SEG_LEN] == pd4[SEG_FILE:SEG_FILE + SEG_LEN])
    ck.ck("PD5B leaves every other gate instruction byte-identical to PD4",
          pd5b_a[GCLASS - CPU_BASE:GCLASS - CPU_BASE + 6]
          == pd4[GCLASS - CPU_BASE:GCLASS - CPU_BASE + 6]
          and pd5b_a[GMGMT1 - CPU_BASE:GMGMT1 - CPU_BASE + 2]
          == pd4[GMGMT1 - CPU_BASE:GMGMT1 - CPU_BASE + 2]
          and pd5b_a[GMGMT1 - CPU_BASE + 8:GMGMT2 - CPU_BASE]
          == pd4[GMGMT1 - CPU_BASE + 8:GMGMT2 - CPU_BASE])

    # ---- the artifact -----------------------------------------------------
    art_path = ARTIFACT_PD5B if os.path.isfile(ARTIFACT_PD5B) else (
        ARTIFACT_PD5B_ALT if os.path.isfile(ARTIFACT_PD5B_ALT) else None)
    if art_path is None:
        ck.ck("built PD5B artifact present under %s" % FW_DIR, False,
              "missing both FIRMWARE.PD5B-MGMT.bin and FIRMWARE.PD5B_MGMT.bin")
        return ck.report(verbose)
    art = read(art_path)
    ck.ck("artifact length 928,920 B", len(art) == REQUIRED_IMAGE_LEN)
    ck.ck("artifact == route A output (full-image, byte-exact)", art == pd5b_a)
    ck.ck("artifact sha256 is the recorded pin %s" % PD5B_PIN[:8], sha256(art) == PD5B_PIN)
    ck.ck("artifact entry words (file 0x00/0x04) untouched",
          art[:ENTRY_WORDS_END] == pd4[:ENTRY_WORDS_END])
    ck.ck("artifact exception-record area (file 0x08-0x4F) untouched",
          art[ENTRY_WORDS_END:EXCP_RECORD_END] == pd4[ENTRY_WORDS_END:EXCP_RECORD_END])
    ck.ck("artifact differs from PD4 in exactly the two compare-immediate bytes",
          [i for i, (a, b) in enumerate(zip(art, pd4)) if a != b]
          == [0x79D04, 0x79D42])
    for file, _src, pat, expect, _sha in PD5B_SEGS:
        ck.ck("artifact window 0x%X == patched_hex and decodes to %r" % (file, expect),
              art[file:file + len(pat)] == pat and insn_str_raw(art[file:file + len(pat)]) == expect)
    if os.path.isfile(ARTIFACT_PD5B) and os.path.isfile(ARTIFACT_PD5B_ALT):
        ck.ck("FIRMWARE.PD5B-MGMT.bin == FIRMWARE.PD5B_MGMT.bin (same bytes)",
              read(ARTIFACT_PD5B) == read(ARTIFACT_PD5B_ALT))
    ck.ck("builder manifest present", os.path.isfile(MANIFEST))
    if os.path.isfile(MANIFEST):
        man = recipe_of(MANIFEST)
        entries = [b for b in man.get("builds", []) if b.get("patch") == PD5B_NAME]
        ck.ck("manifest has one PD5B_MGMT build with our sha256",
              len(entries) == 1 and entries[0].get("out_sha256") == sha256(art)
              and int(entries[0].get("out_len", -1)) == REQUIRED_IMAGE_LEN)
        ck.ck("manifest still carries the PD5_CLASS build (both recipes load)",
              any(b.get("patch") == "PD5_CLASS" for b in man.get("builds", [])))

    # ---- the committed builder CLI: full-image verify + negatives ---------
    def run_builder(args: list[str]) -> subprocess.CompletedProcess:
        return subprocess.run(
            [sys.executable, BUILDER, "--fw", PD4_FW, "--allow-other-source",
             "--no-decode"] + recipe_file_args() + args,
            capture_output=True, text=True)

    r = run_builder(["--verify", art_path, "--patch", PD5B_NAME])
    ck.ck("fw_patch_builder --verify PASS on the PD5B artifact", r.returncode == 0,
          (r.stdout or "")[-200:] + (r.stderr or "")[-200:])
    if os.path.isfile(MANIFEST):
        r = run_builder(["--verify-manifest", MANIFEST])
        ck.ck("fw_patch_builder --verify-manifest PASS (both builds)", r.returncode == 0,
              (r.stdout or "")[-240:] + (r.stderr or "")[-240:])
    scratch = tempfile.mkdtemp(prefix="pd5b-kat-", dir=FW_DIR)
    try:
        tampered = os.path.join(scratch, "FIRMWARE.PD5B_MGMT.bin")
        data = bytearray(art)
        data[PD5B_SEGS[0][0] + 1] ^= 0xFF
        with open(tampered, "wb") as f:
            f.write(data)
        r = run_builder(["--verify", tampered, "--patch", PD5B_NAME])
        ck.ck("tamper control: a flipped compare byte is REFUSED by the builder",
              r.returncode != 0 and "verify-mismatch" in (r.stderr or ""),
              (r.stderr or "")[-160:])
        data = bytearray(art)
        data[0] ^= 0xFF
        with open(tampered, "wb") as f:
            f.write(data)
        r = run_builder(["--verify", tampered, "--patch", PD5B_NAME])
        ck.ck("tamper control: an entry-word change is REFUSED", r.returncode != 0)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return ck.report(verbose)


# ---------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    if not any(a in argv for a in ("--decode", "--census", "--recipe",
                                   "--selftest", "--static",
                                   "--decode-pd5b", "--selftest-pd5b")):
        print(__doc__.strip().splitlines()[0])
        return 2
    verbose = "--verbose" in argv
    if "--static" in argv:
        return cmd_selftest(static_only=True, verbose=verbose)
    if "--selftest" in argv:
        return cmd_selftest(verbose=verbose)
    if "--selftest-pd5b" in argv:
        return cmd_selftest_pd5b(verbose=verbose)
    if "--decode-pd5b" in argv:
        return cmd_decode_pd5b()
    if "--decode" in argv:
        return cmd_decode()
    if "--census" in argv:
        return cmd_census()
    if "--recipe" in argv:
        return cmd_recipe()
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
