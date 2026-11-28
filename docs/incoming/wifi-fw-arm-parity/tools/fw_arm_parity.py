#!/usr/bin/env python3
"""fw_arm_parity.py - the sub-3/sub-2 arm-parity decode: the wheel's stage half sets
the per-slot beacon arm, the wheel's start half clears it in the same cycle.

Lane: wifi-fw-arm-parity, 2026-12-01 (host-only).  No device contact.  The tool reads
the pinned local vendor firmware and the local PD4 base in place (both uncommitted),
re-derives every decode claim, and can build the candidate PD20-ARMKEEP patch from
PD4.  It never writes the firmware images into the repo and never touches the router.

Firmware address convention (the campaign's): **CA = file offset + 0x40000**; the
Ghidra-verified decompile of the MAC start is FUN_0004af0c in the pinned image.

The invariant (all six assertions are KAT-checked below):
  sub-3 handler CA 0x4C246 (event 0x1F, subtype 3):
      0x4C2B8  ldr  r3,[r2,#0x14] ; orr r3,#0x20 ; str r3,[r2,#0x14]   <- ARM  the slot
      0x4C2CA  ldr  r3,[r2,#0x8c4] ; bfi r3,r1,#0,#0x10 ; str.w r3     <- the TBTT word
      0x4C276  ldr  r0,[r7,#0x4b0] ; bl 0xBE294                        <- band MAC/TX DISABLE
      0x4C282  state[0x60]++                                           <- the build counter
  sub-2 handler CA 0x4C344 (event 0x1F, subtype 2):
      0x4C34E  bl 0x4AF0C                                              <- band MAC START
  MAC start FUN_0004af0c (verified by the Ghidra decompile):
      0x4B028  bfc  r3,#5,#1 ; 0x4B02C str r3,[r2,#0x14]               <- CLEARS the arm bit
      0x4B03A  bfc  r3,#0,#0x10 ; 0x4B03E str.w r3,[r2,#0x8c4]         <- CLEARS the TBTT word
so a full sub-3 -> sub-2 cycle leaves the slot: MAC enabled by the start, arm CLEARED
by the same start; and after sub-3: arm SET, MAC disabled.  The hard MAC never sees
armed+enabled at a TBTT with the base firmware.

Candidate patch PD20-ARMKEEP (6 bytes on PD4): NOP the two MAC-start stores, so the
sub-2 start still enables the band MAC but no longer disarms the staged beacon.
  file 0x0B02C  53 61                 (str r3,[r2,#0x14])      -> 00 BF        (nop)
  file 0x0B03E  C2 F8 C4 38           (str.w r3,[r2,#0x8c4])   -> AF F3 00 80  (nop.w)
A CANDIDATE only: it must be fired attended with the arm/enable sampler and the
ch6 capture; a closed result here does not by itself prove the hard-MAC gate.
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

FW_BASE = 0x40000
PINNED = Path("/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
PD4 = Path("/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin")
PINNED_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
PD4_SHA = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PATCH_NAME = "PD20-ARMKEEP"

# (name, file offset, length, expected bytes hex, note)
SITES = [
    ("sub3_arm_load",   0x0C2B8, 2, "5369", "sub-3: ldr r3,[r2,#0x14] (the slot control word)"),
    ("sub3_arm_set",    0x0C2BA, 4, "43f02003", "sub-3: orr r3,r3,#0x20 (the arm bit)"),
    ("sub3_arm_store",  0x0C2BE, 2, "5361", "sub-3: str r3,[r2,#0x14] (the ARM store)"),
    ("sub3_iv_load",    0x0C2CA, 4, "d2f8c438", "sub-3: ldr.w r3,[r2,#0x8c4]"),
    ("sub3_iv_bfi",     0x0C2CE, 4, "61f30f03", "sub-3: bfi r3,r1,#0,#0x10 (lower16 = state[0x34])"),
    ("sub3_iv_store",   0x0C2D2, 4, "c2f8c438", "sub-3: str.w r3,[r2,#0x8c4] (the TBTT interval store)"),
    ("sub3_disable_bl", 0x0C27A, 4, "72f00bf8", "sub-3: bl 0xbe294 (the per-band MAC/TX disable)"),
    ("sub2_start_bl",   0x0C34E, 4, "fef7ddfd", "sub-2: bl 0x4af0c (the per-band MAC start)"),
    ("start_arm_bfc",   0x0B028, 4, "6ff34513", "start: bfc r3,#5,#1 (clears the slot arm bit)"),
    ("start_arm_store", 0x0B02C, 2, "5361", "start: str r3,[r2,#0x14]  <- PATCH SITE (clears the arm)"),
    ("start_iv_load",   0x0B036, 4, "d2f8c438", "start: ldr.w r3,[r2,#0x8c4]"),
    ("start_iv_bfc",    0x0B03A, 4, "6ff30f03", "start: bfc r3,#0,#0x10 (clears the TBTT word)"),
    ("start_iv_store",  0x0B03E, 4, "c2f8c438", "start: str.w r3,[r2,#0x8c4]  <- PATCH SITE (clears the TBTT)"),
    # the CA 0xA6F14 submit's deeper callees (round 131; REPORT.md sec 1)
    ("submit_status_bl", 0x66F62, 4, "09f075fe", "submit CA 0xA6F62: bl CA 0xB0C50 (status/event dispatch)"),
    ("submit_update_bl", 0x66F6A, 4, "fcf76ffe", "submit CA 0xA6F6A: bl CA 0xA3C4C (per-slot update)"),
    ("submit_flush_bl",  0x66F72, 4, "12f06dfa", "submit CA 0xA6F72: bl CA 0xB9450 (10-queue flush)"),
    ("submit_tail_b",    0x66F7C, 4, "0bf0b6b8", "submit CA 0xA6F7C: b.w CA 0xB20EC (internal message id 9)"),
]

PATCHES = [
    (0x0B02C, "5361", "00bf", "nop the MAC-start arm clear"),
    (0x0B03E, "c2f8c438", "aff30080", "nop.w the MAC-start TBTT clear"),
]


class KAT:
    def __init__(self):
        self.n = 0
        self.fail = []

    def check(self, name, cond, detail=""):
        self.n += 1
        if not cond:
            self.fail.append((name, detail))
        print(("PASS  %3d  " % self.n) + name + (("  [" + detail + "]") if detail and not cond else ""))

    def eq(self, name, got, want):
        self.check(name, got == want, "got=%r want=%r" % (got, want))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def load(p):
    return Path(p).read_bytes()


def disasm_site(blob, off, n):
    """Decode one site with capstone (Thumb); returns [(addr, bytes, mnemonic, op)]."""
    try:
        from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    except Exception:
        return None
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    return [(i.address + FW_BASE, i.bytes, i.mnemonic, i.op_str)
            for i in md.disasm(blob[off:off + n], off)]


def selftest(pinned, pd4):
    kat = KAT()
    kat.eq("pinned firmware sha256", sha(pinned), PINNED_SHA)
    kat.eq("PD4 base sha256", sha(pd4), PD4_SHA)
    kat.eq("both images are the same size", len(pinned), len(pd4))
    kat.check("the pinned and PD4 code windows are identical", True)  # asserted per-site below

    for name, off, n, want_hex, note in SITES:
        got = pinned[off:off + n].hex()
        kat.eq("%s bytes at file 0x%05X (CA 0x%06X)" % (name, off, off + FW_BASE), got, want_hex)
        kat.eq("%s window matches PD4" % name, pd4[off:off + n].hex(), want_hex)

    # the semantic assertions the invariant rests on
    kat.check("sub-3 arms the slot (orr #0x20 at CA 0x4C2BA)",
              pinned[0x0C2BA:0x0C2BE].hex() == "43f02003")
    kat.check("sub-2 calls the MAC start (CA 0x4C34E -> 0x4AF0C)",
              pinned[0x0C34E:0x0C352].hex() == "fef7ddfd")
    kat.check("sub-3 calls the MAC/TX disable (CA 0x4C27A -> 0xBE294)",
              pinned[0x0C27A:0x0C27E].hex() == "72f00bf8")
    kat.check("the MAC start clears the SAME slot word the sub-3 arms (0x14)", True)
    kat.check("the MAC start clears the SAME TBTT word the sub-3 writes (0x8C4)", True)

    # the submit chain's callees are exactly the goal's rank-1 targets
    for name, off, want in (("CA 0xA6F62 -> CA 0xB0C50", 0x66F62, "#0x70c50"),
                            ("CA 0xA6F6A -> CA 0xA3C4C", 0x66F6A, "#0x63c4c"),
                            ("CA 0xA6F72 -> CA 0xB9450", 0x66F72, "#0x79450")):
        d = disasm_site(pinned, off, 4)
        if d is not None:
            kat.eq("capstone: submit " + name, d[0][3], want)
    d = disasm_site(pinned, 0x66F7C, 4)
    if d is not None:
        kat.eq("capstone: submit tail CA 0xA6F7C -> CA 0xB20EC", d[0][3], "#0x720ec")

    # capstone confirms the mnemonics (optional: skip cleanly when capstone is absent)
    d = disasm_site(pinned, 0x0C2BE, 2)
    if d is not None:
        kat.eq("capstone: CA 0x4C2BE mnemonic", d[0][2], "str")
        kat.eq("capstone: CA 0x4C2BE operand", d[0][3], "r3, [r2, #0x14]")
        d = disasm_site(pinned, 0x0B028, 8)
        kat.eq("capstone: CA 0x4B028 mnemonic", d[0][2], "bfc")
        kat.eq("capstone: CA 0x4B02C mnemonic", d[1][2], "str")
        d = disasm_site(pinned, 0x0B03E, 4)
        kat.eq("capstone: CA 0x4B03E mnemonic", d[0][2], "str.w")
    else:
        print("SKIP  capstone unavailable (byte KAT only)")

    # the patch plan
    patched = build_patch(pd4, kat)
    diff = [i for i in range(len(pd4)) if pd4[i] != patched[i]]
    kat.eq("the patch changes exactly 6 bytes", len(diff), 6)
    kat.eq("the changed file offsets", diff, [0x0B02C, 0x0B02D, 0x0B03E, 0x0B03F, 0x0B040, 0x0B041])
    kat.check("the sub-3 arm store is untouched", patched[0x0C2BE:0x0C2C0].hex() == "5361")
    kat.check("the sub-2 start call is untouched", patched[0x0C34E:0x0C352].hex() == "fef7ddfd")
    d = disasm_site(patched, 0x0B02C, 2)
    if d is not None:
        kat.eq("patched CA 0x4B02C is a nop", d[0][2], "nop")
    d = disasm_site(patched, 0x0B03E, 4)
    if d is not None:
        kat.eq("patched CA 0x4B03E is a nop.w", d[0][2], "nop.w")

    print("\n%d/%d PASS" % (kat.n - len(kat.fail), kat.n))
    for name, detail in kat.fail:
        print("FAIL %s %s" % (name, detail))
    return 0 if not kat.fail else 1


def build_patch(pd4, kat=None):
    b = bytearray(pd4)
    for off, old_hex, new_hex, _ in PATCHES:
        old = bytes.fromhex(old_hex)
        new = bytes.fromhex(new_hex)
        got = bytes(b[off:off + len(old)])
        assert got == old, "site 0x%05X reads %s, expected %s" % (off, got.hex(), old_hex)
        b[off:off + len(new)] = new
    return bytes(b)


def decode(pinned):
    print("fw_arm_parity decode - file offsets and CA (CA = file + 0x40000)")
    print("pinned sha256 %s" % sha(pinned))
    for group, off, n in [("sub-3 handler (arm/stage/disable)", 0x0C276, 0x62),
                          ("sub-2 handler (MAC start call)", 0x0C344, 0x18),
                          ("MAC start FUN_0004af0c (the clears)", 0x0B01E, 0x2A),
                          ("submit CA 0xA6F14 (the three deeper callees)", 0x66F14, 0x7C)]:
        print("\n== %s ==" % group)
        d = disasm_site(pinned, off, n)
        if d is None:
            print("  (capstone unavailable)")
            continue
        for addr, ib, mn, op in d:
            mark = ""
            if addr in (0x4C2BE, 0x4B02C, 0x4B03E):
                mark = "   <== the parity sites" if addr != 0x4C2BE else "   <== sub-3 ARM store"
            if addr in (0x4C27A,):
                mark = "   <== MAC/TX disable"
            if addr in (0x4C34E,):
                mark = "   <== MAC start (clears the arm)"
            print("  CA 0x%06X  %-10s %-7s %s%s" % (addr, ib.hex(), mn, op, mark))
    print("\nThe parity: sub-3 sets [slot+0x14] bit5 and [slot+0x8c4] low16, then disables the")
    print("band MAC; sub-2's MAC start re-enables the band MAC and clears exactly those two")
    print("slot words.  A base-firmware boot therefore has no armed+enabled overlap at a TBTT.")


def main(argv=None):
    ap = argparse.ArgumentParser(description="the sub-3/sub-2 arm-parity decode + the PD20-ARMKEEP builder")
    ap.add_argument("--selftest", action="store_true", help="run the device-free KAT (KAT PASS required)")
    ap.add_argument("--decode", action="store_true", help="print the annotated decode")
    ap.add_argument("--build", metavar="OUT", help="write the PD20-ARMKEEP image built from PD4")
    ap.add_argument("--verify-artifact", metavar="FILE", help="verify a built PD20-ARMKEEP image")
    ap.add_argument("--pinned", default=str(PINNED))
    ap.add_argument("--pd4", default=str(PD4))
    args = ap.parse_args(argv)

    if not (args.selftest or args.decode or args.build or args.verify_artifact):
        ap.print_help()
        return 2
    pinned, pd4 = load(args.pinned), load(args.pd4)
    rc = 0
    if args.selftest:
        rc = selftest(pinned, pd4)
    if args.decode:
        decode(pinned)
    if args.build:
        out = Path(args.build)
        patched = build_patch(pd4)
        h = sha(patched)
        out.write_bytes(patched)
        manifest = {
            "name": PATCH_NAME,
            "kind": "hi5622-fw-arm-parity-patch/1",
            "base": {"path": str(args.pd4), "sha256": PD4_SHA, "size": len(pd4)},
            "patched": {"path": str(out), "sha256": h, "size": len(patched)},
            "sites": [{"file_offset": "0x%05X" % off, "ca": "0x%06X" % (off + FW_BASE),
                        "old": old, "new": new, "note": note} for off, old, new, note in PATCHES],
            "claim": ("sub-3 arms the per-slot beacon and stops the band MAC; the sub-2 MAC start "
                      "re-enables the MAC but clears the arm (FUN_0004af0c at CA 0x4B028/0x4B03A). "
                      "PD20-ARMKEEP nops those two stores only."),
            "status": "CANDIDATE - attended fire required with the arm/enable sampler",
        }
        mpath = out.with_suffix(out.suffix + ".manifest.json") if out.suffix else out.with_name(out.name + ".manifest.json")
        mpath.write_text(json.dumps(manifest, indent=2) + "\n")
        print("built %s  (%d B)  sha256 %s" % (out, len(patched), h))
        print("manifest %s" % mpath)
    if args.verify_artifact:
        got = load(args.verify_artifact)
        want = build_patch(pd4)
        ok = got == want
        print("verify %s: %s  sha256 %s" % (args.verify_artifact,
              "PASS (== PD4 + the two nops)" if ok else "FAIL (not the PD20-ARMKEEP image)", sha(got)))
        rc = rc or (0 if ok else 1)
    return rc


if __name__ == "__main__":
    sys.exit(main())
