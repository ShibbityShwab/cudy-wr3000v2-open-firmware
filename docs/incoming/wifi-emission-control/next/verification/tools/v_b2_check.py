#!/usr/bin/env python3
"""V-B2 independent re-derivation checker (adversarial verification of TrackB-2).

Reads the pinned vendor firmware IN PLACE and asserts the facts used in ../V-B2.md.
INDEPENDENT of trackB/tools/b2_rx_classify.py: every assertion was written from the raw
image during verification.  CAs, mnemonics, operands and derived values only - no dumps.

    .provision-venv/bin/python \
        opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_b2_check.py
"""
import hashlib
import re
import struct
import sys

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
BASE = 0x40000
IMAGE_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
IMAGE_LEN = 928920
D = open(FW, "rb").read()

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_ARM


def raw(ca, n=4):
    return D[ca - BASE:ca - BASE + n]


def u16(ca):
    return struct.unpack("<H", raw(ca, 2))[0]


def u32(ca):
    return struct.unpack("<I", raw(ca, 4))[0]


def norm(s):
    return "".join(s.split()).lower()


_md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)


def ins(ca, n=1):
    out = []
    for i in _md.disasm(raw(ca, 4 * n), ca):
        out.append(i)
        if len(out) >= n:
            break
    return out


OK = 0
BAD = []


def chk(cond, msg):
    global OK
    if cond:
        OK += 1
    else:
        BAD.append(msg)


def chk_ins(ca, mnem, ops):
    global OK
    r = ins(ca)
    if r and r[0].mnemonic == mnem and norm(r[0].op_str) == norm(ops):
        OK += 1
    else:
        BAD.append("@%08x got '%s' want '%s %s'" % (
            ca, ("%s %s" % (r[0].mnemonic, r[0].op_str)) if r else "NONE", mnem, ops))


def chk_seq(ca, want):
    global OK
    r = ins(ca, len(want))
    got = [(i.mnemonic, i.op_str) for i in r]
    if len(got) == len(want) and all(g[0] == w[0] and norm(g[1]) == norm(w[1])
                                     for g, w in zip(got, want)):
        OK += 1
    else:
        BAD.append("@%08x seq got %s want %s" % (ca, got, want))


def bl_target(ca):
    r = ins(ca)
    if not r or r[0].mnemonic not in ("bl", "blx") or not r[0].op_str.startswith("#"):
        return None
    try:
        return int(r[0].op_str[1:], 16)
    except ValueError:
        return None


# ---------------------------------------------------------------- pins
chk(len(D) == IMAGE_LEN, "image length")
chk(hashlib.sha256(D).hexdigest() == IMAGE_SHA, "image sha256")

# ---------------------------------------------- buffer geometry (independent)
chk(bl_target(0x40CC2) == 0x409EA and bl_target(0x40CCA + 2) is None,
    "0x40CBA resolves node via 0x409EA")
chk(bl_target(0x40CD6) == 0x409EA, "0x40CCE resolves node via 0x409EA")
chk_ins(0x40CCA, "adds", "r0, #0xc")      # 0x40CBA returns node+0xC
chk_ins(0x40CDE, "adds", "r0, #0x3c")     # 0x40CCE returns node+0x3C

# normalize block: raw route u16 at node+0x2A (MPDU-0x12) -> rxinfo[0x15] (block[0x15]),
# raw user id u16 at node+0x2C (MPDU-0x10) -> rxinfo[0x13]; then 48-byte copy over rxinfo
chk(bl_target(0xB98DA) == 0x40CBA, "normalize gets rxinfo via 0x40CBA")
chk_ins(0xB9A04, "ldrh", "ip, [r0, #-0x12]")
chk_ins(0xB9A26, "strh.w", "ip, [sp, #0x45]")
chk_ins(0xB9A4E, "mov", "r0, r5")
chk_ins(0xB9A56, "bl", "#0xc1e44")
chk_ins(0xB9974, "ldrb", "r3, [r0, #-0x1f]")   # raw node+0x1D forward flag
chk_ins(0xB9978, "ubfx", "r3, r3, #6, #1")
chk_ins(0xB99F8, "ldrh", "r2, [r0, #-0x10]")   # raw node+0x2C user id

# ---------------------------------------------------------------- SPLIT
chk_ins(0xB9CFE, "ldrb", "r2, [r5, #8]")
chk_ins(0xB9D04, "cmp", "r3, #0x10")
chk_ins(0xB9D16, "ldrh.w", "r3, [r5, #0x15]")
chk_ins(0xB9D1A, "and", "r3, r3, #0xc")
chk_ins(0xB9D1E, "cmp", "r3, #8")
chk_ins(0xB9D20, "bne.w", "#0xb9eaa")
chk_ins(0xB9D4E, "and", "r3, r3, #0x70")
chk_ins(0xB9D52, "cmp", "r3, #0x40")
chk_ins(0xB9D54, "bne.w", "#0xb9e9e")
# local route-8 reports: arg 7 -> id 0x14, arg 6 -> id 0x15, posted by 0xBD738
chk_ins(0xB9E58, "movs", "r2, #7")
chk(bl_target(0xB9E5A) == 0xBD738, "local report A call")
chk_ins(0xB9E7C, "movs", "r2, #6")
chk(bl_target(0xB9E7E) == 0xBD738, "local report B call")
chk_seq(0xBD7E0, [("itett", "ne"),
                  ("movne", "r3, #7"),
                  ("moveq", "r3, #0x15"),
                  ("strbne.w", "r3, [sp, #4]"),
                  ("movne", "r3, #0x14"),
                  ("strh.w", "r3, [sp, #6]")])
chk_ins(0xBD858, "strh", "r7, [r0, #6]")
chk(bl_target(0xBD8A6) == 0x102760, "local report posts g1 id 0x14/0x15")
# no g1 id13 build on the local branch
bad_local = []
ca = 0xB9D24
while ca < 0xB9EA0:
    r = ins(ca)
    if not r:
        ca += 2
        continue
    if r[0].mnemonic == "movs" and norm(r[0].op_str) == "r3,#0xd":
        bad_local.append(ca)
    ca += max(r[0].size, 2)
chk(not bad_local, "no g1 id13 build in local branch %s" % [hex(x) for x in bad_local])

# host route: R1, R2=0x914CC, drain g1 id13 build
chk(bl_target(0xBA07E) == 0xFE578, "host route R1")
chk(bl_target(0xBA092) == 0x914CC, "host route calls dispatcher")
chk_ins(0xBA14A, "bfi", "r3, sb, #0, #4")
chk_ins(0xBA150, "movs", "r3, #0xd")
chk_ins(0xBA156, "strh.w", "fp, [r4, #4]")
chk(bl_target(0xBA174) == 0x4BDCE, "MPDU copy")
chk(bl_target(0xBA17A) == 0x102760, "g1 id13 post")

# ---------------------------------------------- 0x914CC dispatcher / append
chk_ins(0x914EE, "movs", "r3, #1")
chk_ins(0x914F0, "strb.w", "r3, [sp, #0x19]")   # delivery flag init = 1
chk_ins(0x914F8, "ldrh.w", "r0, [r3, #0x13]")   # user id u16
chk(bl_target(0x914FC) == 0xD6A1E, "user lookup")
chk_ins(0x91500, "ldr.w", "sb, [fp, #0x4b8]")   # auth-block base is [module+0x4B8]
chk_ins(0x918E6, "tst.w", "r3, #0xc")
chk_ins(0x918EC, "ldrh.w", "r2, [fp, #0x188]")
chk_ins(0x91900, "orr", "r3, r3, #0x20")        # marker only
chk_ins(0x91938, "add.w", "r3, sp, #0x19")
chk_ins(0x91942, "bl", "#0x8f77c")
chk_ins(0x91948, "cbz", "r0, #0x9195e")
chk_ins(0x9195E, "ldrb.w", "r3, [sp, #0x19]")
chk_ins(0x91962, "cmp", "r3, #1")
chk_ins(0x91964, "bne", "#0x9196e")
chk(bl_target(0x9196A) == 0x102662, "host append only if return 0 and flag 1")
chk_ins(0x91600, "ldr.w", "r0, [r5, #0x190]")
chk(bl_target(0x91604) == 0x1035A8, "DA memcmp")
chk(bl_target(0x9162C) == 0x1028F4, "SA station lookup")
md_arm = list(Cs(CS_ARCH_ARM, CS_MODE_ARM).disasm(raw(0x1035A8, 4), 0x1035A8))
chk(md_arm and md_arm[0].mnemonic == "cmp" and norm(md_arm[0].op_str) == "r2,#3",
    "0x1035A8 is ARM byte-compare")

# ---------------------------------------------- auth block in FUN_0008F77C
chk_ins(0x8F780, "mov", "fp, r0")               # param_1 base
chk(bl_target(0x8F7B0) == 0x581C8, "chip instance 0x581C8(0)")
chk_ins(0x8F800, "ldrb.w", "r3, [r3, #0x501]")
chk_ins(0x8F804, "lsls", "r2, r3, #0x1e")
chk_ins(0x8F806, "bpl", "#0x8f82e")
chk_ins(0x8F874, "ldrb", "r3, [r7]")
chk_ins(0x8F87A, "cmp", "r3, #0xb0")
chk_ins(0x8F87E, "ldrh.w", "r3, [sl, #0x11]")
chk_ins(0x8F882, "cmp", "r3, #0x1d")
chk_ins(0x8F884, "bls.w", "#0x8f9b6")           # short auth -> return 0, flag untouched
chk(bl_target(0x8F982) == 0x1035A8, "auth dup memcmp")
chk_ins(0x8F994, "ldr", "r3, [sp, #0xc]")
chk_ins(0x8F996, "strb", "r0, [r3]")            # dup drop clears flag
chk_ins(0x8FA16, "ldr", "r3, [sp, #0xc]")
chk_ins(0x8FA18, "strb", "r7, [r3]")            # rate drop clears flag
chk_ins(0x8FA24, "bpl.w", "#0x8f82e")           # pass -> general path
chk_ins(0x8FA88, "bls.w", "#0x8f82e")           # threshold pass -> general path
append_in_block = []
ca = 0x8F7FE
while ca < 0x8FB00:
    r = ins(ca)
    if not r:
        ca += 2
        continue
    if r[0].mnemonic in ("bl", "blx") and r[0].op_str.startswith("#"):
        try:
            if int(r[0].op_str[1:], 16) == 0x102662:
                append_in_block.append(ca)
        except ValueError:
            pass
    ca += max(r[0].size, 2)
chk(not append_in_block, "auth block never appends to the host list")

# ---------------------------------------------- H2D config-event table A
chk(u32(0x43E18) == 0x10C23C, "table A base literal")
chk_ins(0x43D58, "push", "{r4, r5, r6, lr}")
chk_ins(0x43D90, "ldrh", "r2, [r4, #0x14]")     # key = u16[msg+0x14]
chk_ins(0x43D96, "adds", "r3, #8")              # 8-byte stride
chk_ins(0x43D9A, "ldrh", "r6, [r6, #-0x8]")     # key at entry+0
chk_ins(0x43DA2, "cmp.w", "r3, #0x6c8")         # 217 entries
chk_ins(0x43DCE, "ldr", "r3, [r1, #4]")         # handler at entry+4
A = 0x10C23C
for k, key, handler in ((211, 0x0FDC, 0x84A45), (212, 0x02C2, 0x427D1),
                        (31, 0x07D8, 0x43321), (32, 0x011F, 0x848CD)):
    a = A + 8 * k
    chk(u16(a) == key and u16(a + 2) == 0 and u32(a + 4) == handler,
        "table A[%d] key %#x -> handler %#x" % (k, key, handler))
chk(u32(0x10C8D4) == 0x0FDC, "0x10C8D4 is a key word, not a handler")
chk_ins(0x84A78, "ldrb.w", "r3, [r0, #0x501]")  # 0x0FDC worker: chip+0x501 bit1
chk_ins(0x84A80, "bfi", "r3, r2, #1, #1")
chk_ins(0x84A84, "strb.w", "r3, [r0, #0x501]")
chk_ins(0x427D6, "ldr.w", "r3, [r0, #0x190]")   # 0x02C2 worker: VAP object
chk_ins(0x427E0, "bfi", "r1, r4, #0, #1")
chk_ins(0x427E4, "strb.w", "r1, [r3, #0x59]")   # VAP+0x59 bit0

# ---------------------------------------------- chip instance / boot default
chk(u32(0x943C8) == 0x170E28, "chip instance literal")
chk(bl_target(0xFDDDC) == 0x943AC, "FUN_000FDDD8 delegates to FUN_000943AC")
chk_ins(0x943BE, "ldr", "r0, [pc, #8]")
chk_ins(0x4856C, "mov", "r5, r0")               # r5 = chip instance
chk_ins(0x48628, "ldrb.w", "r3, [r5, #0x501]")
chk_ins(0x48630, "bfi", "r3, r4, #0, #1")
chk_ins(0x48636, "orr", "r3, r3, #2")
chk_ins(0x48646, "strb.w", "r3, [r5, #0x501]")
HOST_RAM = 0x406B8000
chk(HOST_RAM + 0x170E28 + 0x501 == 0x40829329, "chip+0x501 host phys")
chk(HOST_RAM + 0x15CA08 + 0x1AC4 == 0x408164CC, "band0 snapshot ts host phys")
chk(HOST_RAM + 0x15CA08 + 0x1AD0 == 0x408164D8, "band0 snapshot dur host phys")
chk(HOST_RAM + 0x15E570 + 0x1AC4 == 0x40818034, "band1 snapshot ts host phys")

# writers of +0x501 (memory-operand store sites only)
write_sites = []
ca = 0x40000
while ca < 0x122C98:
    r = ins(ca)
    if not r:
        ca += 2
        continue
    if r[0].mnemonic.startswith("str") and "#0x501" in r[0].op_str:
        write_sites.append(ca)
    ca += max(r[0].size, 2)
chk(sorted(write_sites) == [0x43364, 0x48646, 0x84A84],
    "chip+0x501 writers %s" % [hex(x) for x in sorted(write_sites)])

# ---------------------------------------------- snapshot base object
chk(u32(0xA4FF4) == 0x15CA08, "band0 object literal")
chk_ins(0xA4FE2, "movw", "r1, #0x1b68")         # band object stride
chk(u32(0xF4F60) == 0x174BF0, "per-link/bank object literal")
chk_ins(0xF4F4E, "movw", "r0, #0xe28")          # per-link stride 0xE28
chk_ins(0x44BBC, "str.w", "r3, [r4, #0x4b0]")
chk_ins(0x44BC2, "str.w", "r0, [r4, #0x4b8]")   # [module+0x4B8] = band object
chk_ins(0x91500, "ldr.w", "sb, [fp, #0x4b8]")
# snapshot fields: u32 ts (/40), u16 seq(MPDU+0x1A), SA(MPDU+0xA..F), u16 dur(MPDU+0x18)
chk(bl_target(0x8F8DA) == 0x41844, "snapshot timestamp source")
chk(bl_target(0x8F8E2) == 0x10338C, "snapshot timestamp /40 conversion")
chk_ins(0x8F8DE, "movs", "r2, #0x28")
chk_ins(0x8F90E, "str.w", "r0, [fp, r1]")       # +0x1AC4 ts update
chk_ins(0x8F916, "ldrb", "r1, [r7, #0xa]")      # SA first byte
chk_ins(0x8F940, "ldrb", "r0", "[r7, #0x1b]") if False else None
chk_ins(0x8F940, "ldrb", "r0, [r7, #0x1b]")
chk_ins(0x8F94C, "ldrb", "r0, [r7, #0x19]")
chk_ins(0x8F948, "strh.w", "r1, [fp, r2]")      # +0x1AC8 seq
chk_ins(0x8F954, "strh.w", "r1, [fp, r3]")      # +0x1AD0 dur
# the only other 0x1AC8 immediates in the image are log args (movw), not memory offsets
chk(ins(0x8BBCA)[0].mnemonic == "movw" and ins(0x8BE66)[0].mnemonic == "movw",
    "other 0x1AC8 refs are log-arg movw")

# ---------------------------------------------- full-image 0x40CCE census
def resync():
    off = 0
    out = []
    while off < len(D) - 1:
        r = list(_md.disasm(D[off:off + 4], BASE + off))
        if r:
            out.append(r[0])
            off += max(r[0].size, 2)
        else:
            off += 2
    return out


allins = resync()
calls = []
for i in allins:
    if i.mnemonic in ("bl", "blx") and i.op_str.startswith("#"):
        try:
            if int(i.op_str[1:], 16) == 0x40CCE:
                calls.append(i.address)
        except ValueError:
            pass
chk(len(calls) == 127, "0x40CCE call sites = 127 (got %d)" % len(calls))

MEM = re.compile(r"\[([a-z0-9]+)(?:,\s*#(-?0x[0-9a-f]+|-?\d+))?\]")
desc_stores = []
for c in calls:
    seq = []
    ca = c + 4
    for _ in range(22):
        r = list(_md.disasm(raw(ca, 4), ca))
        if not r:
            break
        seq.append(r[0])
        ca += max(r[0].size, 2)
    cur = {"r0": 0}
    for i in seq:
        ops, m = i.op_str, i.mnemonic
        mm = re.match(r"([a-z0-9]+),\s*(.*)", ops)
        dst = mm.group(1) if mm and not ops.startswith("[") else None
        if dst == "r0" and m.startswith(("mov", "ldr", "add", "sub", "adds", "subs")):
            if m.startswith(("add", "adds")) and re.match(r"r0,\s*r0,\s*#", ops):
                mm2 = re.match(r"r0,\s*r0,\s*#(0x[0-9a-f]+|\d+)", ops)
                cur["r0"] = cur.get("r0", 0) + int(mm2.group(1), 0)
            else:
                cur.pop("r0", None)
        elif dst:
            parts = [p.strip() for p in ops.split(",")]
            if m.startswith("mov") and len(parts) == 2 and parts[1] in cur:
                cur[dst] = cur[parts[1]]
            elif m.startswith(("add", "adds")) and len(parts) >= 3 and parts[1] in cur:
                try:
                    cur[dst] = cur[parts[1]] + int(parts[2].replace("#", ""), 0)
                except ValueError:
                    cur.pop(dst, None)
            elif dst in cur:
                cur.pop(dst, None)
        if m.startswith("str"):
            mo = MEM.search(ops)
            if mo:
                base = mo.group(1)
                offv = int(mo.group(2), 0) if mo.group(2) else 0
                if base in cur:
                    eff = cur[base] + offv
                    if -0x3C <= eff <= -0x4:
                        desc_stores.append((i.address, m, ops))
addr = sorted(set(a for a, _, _ in desc_stores))
# 0xB2DCC = class-byte re-stamp; 0xBFE0C = pointer init of a freshly claimed TX/output
# frame node (not a received frame): both documented in V-B2.md comment.
chk(addr == [0xB2DCC, 0xBFE0C], "descriptor-offset r0-stores after 0x40CCE calls: %s"
    % [hex(x) for x in addr])
chk(any(a == 0xB2DCC and m == "strb" and norm(o) == "r3,[r0,#-0x1d]"
        for a, m, o in desc_stores), "0xB2DCC class re-stamp")

# ---------------------------------------------------------------- report
print("V-B2 independent check: %d/%d PASS" % (OK, OK + len(BAD)))
for b in BAD:
    print("  FAIL:", b)
sys.exit(0 if not BAD else 1)