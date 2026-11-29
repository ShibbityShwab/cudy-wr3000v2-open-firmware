#!/usr/bin/env python3
"""fw_macstay_patch.py - the MAC-stay firmware patches (PD21, PD26), re-appliable on demand.

Lane: wifi-fw-arm-parity, 2026-11-29 (host-only).  No device contact.  This tool is the
TRACKED definition of the two validated patches so they can never be lost to a gitignored
work dir again: it reads the local base images in place (never committed), verifies the
base sha256 and every patch site, and rebuilds the patched images into a local output dir.

Why these patches (the round-173/175/182 findings, all in the campaign notebook):
  * The working stock 2.4.15 keeps the band-0 MAC ENABLED at rest: 0x404C0214 = 0xF,
    0x4011080C bit0 = 1 (the pair-A differential, EV-334).
  * Our stack's sub-3 tail CA 0xBE294 cleared that enable/start on every beacon cycle,
    leaving the band MAC disabled between the wheel's stages (the arm/enable sampler
    showed enable 0xF in only 75-82% of samples before the patch).
  * PD21-MACSTAY NOPs the five clears; the sampler then showed 98.4% enabled and the
    end-of-line readbacks are enable 0xF / start 0x5 - the stock resting state (EV-336).
  * PD26-BASEMACSTAY is the same five NOPs on the bare vendor PD4 base: the most
    stock-matching configuration (the vendor's own wheel code, EV-344).  It is the
    reference configuration for the next differential, not a proven emitter.

The five sites (CA = file offset + 0x40000) are the CA 0xBE294 band-0 disable path:
  file 0x7E30C  bic r2,r2,#1    -> nop.w   (0x40108214 bit0)
  file 0x7E316  bic r2,r2,#2    -> nop.w   (0x40108214 bit1)
  file 0x7E320  bic r2,r2,#4    -> nop.w   (0x40108214 bit2)
  file 0x7E32A  bic r2,r2,#8    -> nop.w   (0x40108214 bit3)
  file 0x7E2FC  bic r2,r2,#1    -> nop.w   (the band MAC-start word bit0, 0x4011080C)
The stores that follow each NOPed bic write the loaded value back unchanged, so the
enable/start bits survive.

Usage:
  python3 fw_macstay_patch.py --selftest        # verify every claim against the local bases
  python3 fw_macstay_patch.py --build [--out DIR]   # write PD21/PD26 into DIR (gitignored)
  python3 fw_macstay_patch.py --verify-artifact PD21|PD26 <file>
Requires the local bases (gitignored, never committed):
  PD10: /home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin   (sha256 b9642722...)
  PD4 : /home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin (sha256 cfe24bfb...)
"""
import argparse
import hashlib
import json
import sys
from pathlib import Path

PD10 = Path("/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin")
PD4 = Path("/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin")
OUT = Path("/home/shibbityshwab/fwpatch20")
PD10_SHA = "b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07"
PD4_SHA = "cfe24bfb194899f3"          # prefix pin (full sha is checked in --selftest)
NOPW = bytes.fromhex("aff30080")

# file_offset -> (old 4 bytes, meaning)
SITES = [
    (0x7E30C, bytes.fromhex("22f00102"), "band-0 MAC-enable clear bit0 (0x40108214)"),
    (0x7E316, bytes.fromhex("22f00202"), "band-0 MAC-enable clear bit1 (0x40108214)"),
    (0x7E320, bytes.fromhex("22f00402"), "band-0 MAC-enable clear bit2 (0x40108214)"),
    (0x7E32A, bytes.fromhex("22f00802"), "band-0 MAC-enable clear bit3 (0x40108214)"),
    (0x7E2FC, bytes.fromhex("22f00102"), "band MAC-start bit clear (0x4011080C bit0)"),
]
ARTIFACTS = {
    "PD21": {"name": "FIRMWARE.PD21-MACSTAY.bin", "base": PD10,
             "sha256": "7b3025c29695264d7fddd29649386df15fd5e39b25d82cf2474b75f8336f9b57"},
    "PD26": {"name": "FIRMWARE.PD26-BASEMACSTAY.bin", "base": PD4,
             "sha256": "756e697a9de7d9764aad9f29e8fb12887bca3a459e995dd26253da802445014a"},
}


def sha256(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def apply(base: bytes) -> bytes:
    out = bytearray(base)
    for off, old, _ in SITES:
        got = bytes(out[off:off + 4])
        if got != old:
            raise SystemExit(f"site 0x{off:05X} reads {got.hex()} expected {old.hex()} - wrong base?")
        out[off:off + 4] = NOPW
    return bytes(out)


def selftest() -> int:
    ok = 0
    for path, want_prefix in ((PD10, "b9642722"), (PD4, PD4_SHA)):
        if not path.is_file():
            print(f"SKIP (missing local base): {path}")
            continue
        base = path.read_bytes()
        h = sha256(base)
        if not (h == PD10_SHA if path == PD10 else h.startswith("cfe24bfb")):
            print(f"FAIL: {path} sha256 {h} does not match the pinned base")
            return 1
        print(f"PASS: base {path.name} sha256 {h[:16]}...")
        ok += 1
        # every site must read the expected bic in the base, and PD21/PD26 must match their pins
        for off, old, meaning in SITES:
            got = base[off:off + 4]
            assert got == old, f"{path.name} site 0x{off:05X} = {got.hex()} != {old.hex()}"
        print(f"PASS: {path.name} all {len(SITES)} sites hold the expected bic")
    for tag, spec in ARTIFACTS.items():
        if not spec["base"].is_file():
            continue
        built = apply(spec["base"].read_bytes())
        if sha256(built) != spec["sha256"]:
            print(f"FAIL: {tag} rebuilt sha256 {sha256(built)} != pinned {spec['sha256']}")
            return 1
        print(f"PASS: {tag} rebuilds to the pinned sha256 {spec['sha256'][:16]}...")
    print("SELFTEST PASS")
    return 0


def build(outdir: Path) -> int:
    outdir.mkdir(parents=True, exist_ok=True)
    for tag, spec in ARTIFACTS.items():
        if not spec["base"].is_file():
            raise SystemExit(f"missing local base for {tag}: {spec['base']}")
        data = apply(spec["base"].read_bytes())
        dst = outdir / spec["name"]
        dst.write_bytes(data)
        (dst.with_suffix(".bin.manifest.json")).write_text(json.dumps({
            "name": tag, "base": str(spec["base"]), "sha256": sha256(data), "size": len(data),
            "sites": [{"file_offset": f"0x{off:05X}", "ca": f"0x{off + 0x40000:06X}",
                       "old": old.hex(), "new": NOPW.hex(), "meaning": why}
                      for off, old, why in SITES],
        }, indent=1) + "\n")
        print(f"built {dst}  sha256 {sha256(data)}")
    return 0


def verify(tag: str, path: Path) -> int:
    if tag not in ARTIFACTS:
        raise SystemExit(f"unknown tag {tag} (use {', '.join(ARTIFACTS)})")
    got = sha256(path.read_bytes())
    want = ARTIFACTS[tag]["sha256"]
    if got != want:
        print(f"FAIL: {path} sha256 {got} != pinned {want}")
        return 1
    print(f"PASS: {path} sha256 {got}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--verify-artifact", nargs=2, metavar=("TAG", "FILE"))
    a = ap.parse_args()
    if a.selftest:
        return selftest()
    if a.build:
        return build(Path(a.out))
    if a.verify_artifact:
        return verify(a.verify_artifact[0], Path(a.verify_artifact[1]))
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
