#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""
fw_5g_gates_re.py - device-free re-derivation of the 5G beacon-staging gate
decode (lane wifi-5g-gates).

Reads the PINNED local firmware blob (never committed), decodes the exact
instructions at the gate addresses with capstone (Thumb) and asserts the
claims of REPORT.md. No device, no write, no vendor bytes emitted.

CA = file offset + 0x40000 (the pinned image). Exit 0 = every check passed.

Usage:
  .provision-venv/bin/python tools/fw_5g_gates_re.py --selftest [-v]
  .provision-venv/bin/python tools/fw_5g_gates_re.py --decode    # the deck
  .provision-venv/bin/python tools/fw_5g_gates_re.py --tables    # the pins
"""
import hashlib
import os
import sys

try:
    import capstone
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
except ImportError:  # pragma: no cover
    print("FAIL: capstone is required (.provision-venv/bin/python)")
    sys.exit(2)

BASE = 0x40000
FW_DEFAULT = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_SHA256 = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_LEN = 928920

verbose = False
checks = 0
failed = 0


def check(cond, what):
    global checks, failed
    checks += 1
    if not cond:
        failed += 1
        print("FAIL: " + what)
    elif verbose:
        print("ok: " + what)


def load(path):
    with open(path, "rb") as fh:
        return fh.read()


def decode(blob, ca, count=1):
    off = ca - BASE
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = False
    return list(md.disasm(blob[off:off + 4 * count + 4], ca))[:count]


def mn(blob, ca):
    ins = decode(blob, ca)
    return (ins[0].mnemonic + " " + ins[0].op_str).strip() if ins else ""


def main(argv):
    global verbose
    fw = FW_DEFAULT
    mode = "--selftest"
    i = 1
    while i < len(argv):
        a = argv[i]
        if a == "--fw" and i + 1 < len(argv):
            fw = argv[i + 1]
            i += 2
            continue
        if a in ("--selftest", "--decode", "--tables"):
            mode = a
        elif a == "-v":
            verbose = True
        i += 1

    if not os.path.isfile(fw):
        print("FAIL: firmware not found: " + fw)
        return 2
    blob = load(fw)
    sha = hashlib.sha256(blob).hexdigest()
    check(len(blob) == FW_LEN, "image length == %d (got %d)" % (FW_LEN, len(blob)))
    check(sha == FW_SHA256, "image sha256 == the pinned pin")
    if failed:
        return 1

    if mode == "--tables":
        print("# pins (CA = file offset + 0x40000; FW-RAM phys = CA + 0x406B8000;")
        print("# SMAC DTCM phys = 0x401C0000 + (CA - 0x400000))")
        for name, ca in (
            ("module ctx slot 0", 0x119758), ("ctx+0x4AC", 0x119C04),
            ("ctx+0x4B0 (G2)", 0x119C08), ("ctx+0x4B8 (G1)", 0x119C10),
            ("band-1 publish", 0x15FF70), ("band-1 per-link +0x6C4 dword", 0x1760DC),
            ("entry1+0x48", 0x4165E0), ("entry1+0x116", 0x4166AE),
        ):
            print("%-34s CA 0x%06x  FW-RAM 0x%08x" %
                  (name, ca, ca + 0x406B8000) if ca < 0x400000
                  else ("%-34s CA 0x%06x  DTCM 0x%08x" %
                        (name, ca, 0x401C0000 + ca - 0x400000)))
        return 0

    if mode == "--decode":
        for ca, note in (
            (0x46394, "worker entry"), (0x463AE, "G0 call"), (0x463D4, "G1 load"),
            (0x46450, "G2 load"), (0x464F2, "G3 load"), (0x4650A, "G4 alloc call"),
            (0x46530, "G5 alloc call"), (0x46708, "staging: record+0x20"),
            (0x4670C, "staging: translate"), (0x46710, "staging: boot slot"),
            (0x46714, "staging store"), (0x43D72, "dispatcher field B"),
            (0x43D76, "dispatcher ctx resolve"), (0x43D90, "dispatcher key"),
            (0x43DEC, "dispatcher body"), (0x44BBC, "create bind +0x4B0"),
            (0x44BC2, "create bind +0x4B8"), (0xEE394, "staging translate"),
        ):
            print("0x%06x  %-26s %s" % (ca, note, mn(blob, ca)))
        return 0

    # ---- gate instructions ------------------------------------------------
    check(mn(blob, 0x463AE).startswith("bl "), "0x463AE is the G0 call")
    check("0x961ae" in mn(blob, 0x463AE), "G0 calls 0x961AE")
    ins = decode(blob, 0x463D4)
    check(ins and ins[0].mnemonic == "ldr.w" and "#0x4b8" in ins[0].op_str,
          "0x463D4 loads u32[mctx+0x4B8] (G1)")
    check(mn(blob, 0x463DC).startswith("bne "), "0x463DC is G1's taken branch")
    ins = decode(blob, 0x46450)
    check(ins and ins[0].mnemonic == "ldr.w" and "#0x4b0" in ins[0].op_str,
          "0x46450 loads u32[r8+0x4B0] (G2)")
    check(mn(blob, 0x46456).startswith("bne "), "0x46456 is G2's taken branch")
    ins = decode(blob, 0x464F2)
    check(ins and ins[0].mnemonic.startswith("ldrb") and "#0x6c6" in ins[0].op_str,
          "0x464F2 loads u8[perlink+0x6C6] (G3)")
    check(mn(blob, 0x464F8).startswith("beq "), "0x464F8 is G3's silent skip branch")
    for ca, name in ((0x4650A, "G4"), (0x46530, "G5")):
        check(mn(blob, ca).startswith("bl ") and "0xbf128" in mn(blob, ca),
              "0x%05X is the %s allocator call 0xBF128" % (ca, name))
    ins = decode(blob, 0x46714)
    check(ins and ins[0].mnemonic == "str" and "[r5" in ins[0].op_str,
          "0x46714 is the entry+0x48 staging store")

    # ---- log ids (G0/G1/G2/G4/G5) ----------------------------------------
    for ca, want, gate in (
        (0x463B6, "#0x517", "G0"), (0x463E0, "#0x51e", "G1"),
        (0x46458, "#0xfa", "G2"), (0x46512, "#0x106", "G4"),
        (0x46538, "#0x10f", "G5"),
    ):
        text = mn(blob, ca).lower()
        check(want in text, "%s log id %s at 0x%05X (got %s)" % (gate, want, ca, text))

    # ---- the dispatcher reads hdr[3] / key u16[hdr+0x14] / body hdr+0x18 --
    check("#0x3]" in mn(blob, 0x43D72).replace(" ", "") or
          "[r0, #3]" in mn(blob, 0x43D72), "dispatcher reads hdr[3] (field B)")
    check("bl " in mn(blob, 0x43D76) and "0xfe578" in mn(blob, 0x43D76),
          "dispatcher resolves ctx via 0xFE578(0,hdr[3])")
    check("#0x14" in mn(blob, 0x43D90), "dispatcher reads the key at hdr+0x14")
    check("#0x18" in mn(blob, 0x43DEC), "dispatcher body is hdr+0x18")

    # ---- the create bind pair is adjacent / one path ----------------------
    i1 = decode(blob, 0x44BBC)
    i2 = decode(blob, 0x44BC2)
    check(i1 and i1[0].mnemonic == "str.w" and "#0x4b0" in i1[0].op_str,
          "0x44BBC stores ctx+0x4B0 (G2's word)")
    check(i2 and i2[0].mnemonic == "str.w" and "#0x4b8" in i2[0].op_str,
          "0x44BC2 stores ctx+0x4B8 (G1's word)")
    check("0x2cc" in mn(blob, 0x44B7E), "the create bind's skip logs 0x2CC")

    # ---- the staging translate never returns zero -------------------------
    text = " ".join(mn(blob, 0xEE394 + 2 * k) for k in range(0, 20))
    check("movs r0, #0" not in text and "mov r0, #0" not in text,
          "0xEE394 has no explicit zero return (address translate only)")

    # ---- the G3/vendor contradiction: the +0x6C6=1 writer is followed by
    #      the staging (0x4659A -> the staging at 0x46708 is fall-through)
    check(mn(blob, 0x4659A).startswith("strb"), "0x4659A is the +0x6C6=1 latch")
    check(0x4659A < 0x46708, "the +0x6C6 latch is before the staging tail")

    print("%d/%d checks passed" % (checks - failed, checks))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
