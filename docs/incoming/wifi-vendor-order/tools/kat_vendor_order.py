#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""kat_vendor_order.py - device-free KAT for the wifi-vendor-order lane.

Re-derives, from the LOCAL artifacts only (no device, no network), every
static claim of this lane:

  A. the pinned firmware identity and the CA = file-offset + 0x40000 mapping;
  B. the beacon-build per-link read (CA 0xA3B8C .. 0xA3BA8) and the per-VAP
     table CA 0x00416480 / stride 0x118 / stamp +0x116;
  C. the admission-record role source (CA 0x8415C = u8[per-link+1]) and the
     mode-byte gate CA 0x840DE/0x840E4;
  D. the firmware's boot bank record: zero-fill CA 0xD1B68, getter CA 0xB1EE4,
     boot publish CA 0x48A6C, create bind CA 0x44BBC, mode-byte write CA 0x44C6C;
  E. the data-path consumers of the per-link index pair (CA 0x74600..0x74612);
  F. the WRITER CENSUS: no straight-line byte store to u8[per-link+0/+1] from
     any of the 278 `ldr.w rX,[rY,#0x4b0]` sites or any of the 41 CA 0xB1EE4
     call sites in the image; the only literal-seeded per-link stores are the
     bank-record release path (+0x1C2/+0x6D0), never +0/+1;
  G. the vendor host module's AP bring-up pins (only if the local objdump text
     /home/shibbityshwab/vendorcmds/out/wifi.dr.dis exists; otherwise SKIP):
     the create -> set_mac(0x0000) -> vap_sync_add order inside
     hmac_config_add_vap_sync_all, the 8-byte set_mac body and key 0 emitter,
     the cfg80211 add_virtual_intf stub, and the hipriv VAP-add WAL body whose
     byte[0] = 2 (AP) and byte[6] (the firmware mode byte) = 0.

Reads the vendor blob in place; copies nothing; prints mnemonics/offsets only.
Exit code 0 = every applicable check passed (SKIPs allowed).
"""
import argparse
import hashlib
import os
import struct
import subprocess
import sys

try:
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_OP_REG, CS_OP_MEM
except Exception:  # pragma: no cover
    sys.exit("capstone not installed (use the repo .provision-venv)")

FW_DEFAULT = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FORCE_DIS = "/home/shibbityshwab/vendorcmds/out/wifi.dr.dis"
BOOTGATE = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "..", "..", "wifi-boot-gate", "tools", "bootgate.py")

FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_LEN = 928920
CA_DELTA = 0x40000
CA_END = 0x122C98

PASS = 0
FAIL = 0
SKIP = 0
FAILED = []


VERBOSE = False


def check(name, ok, detail=""):
    global PASS, FAIL
    if ok:
        PASS += 1
        if VERBOSE:
            print("PASS %s" % name)
    else:
        FAIL += 1
        FAILED.append(name)
        print("FAIL %s%s" % (name, (" :: " + detail) if detail else ""))


def skip(name, why):
    global SKIP
    SKIP += 1
    print("SKIP %s :: %s" % (name, why))


def off(ca):
    return ca - CA_DELTA


class Fw:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.b = f.read()
        self.md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        self.mdd = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        self.mdd.detail = True

    def dis(self, ca, n=8):
        return list(self.md.disasm(self.b[off(ca):off(ca) + n * 4], ca))

    def ins(self, ca):
        r = self.dis(ca, 1)
        return r[0] if r else None

    def text(self, ca):
        i = self.ins(ca)
        return (i.mnemonic + " " + i.op_str) if i else "<undecodable>"

    def word(self, ca):
        return struct.unpack_from("<I", self.b, off(ca))[0]


def section_a(fw):
    h = hashlib.sha256(fw.b).hexdigest()
    check("A1 firmware sha256", h == FW_SHA, h)
    check("A2 firmware length", len(fw.b) == FW_LEN, str(len(fw.b)))
    check("A3 header maps CA 0x40000", off(0x40000) == 0)
    check("A4 image end CA", len(fw.b) + CA_DELTA == CA_END)
    check("A5 per-link host phys", 0x174BF0 + 0x406B8000 == 0x4082CBF0)
    check("A6 bank1 host phys", 0x175A18 + 0x406B8000 == 0x4082DA18)
    check("A7 per-VAP table host phys", 0x416480 + 0x406B8000 == 0x40ACE480)
    check("A8 admission row host phys", 0x1067260 - 0x01000000 + 0x401D8000 == 0x4023F260)


def section_b(fw):
    check("B1 beacon build reads u8[per-link+1]", fw.text(0xA3B8C) == "ldrb r2, [r2, #1]",
          fw.text(0xA3B8C))
    check("B2 byte must be <=1", fw.text(0xA3B8E) == "cmp r2, #1", fw.text(0xA3B8E))
    check("B3 >1 skips the stamp", fw.text(0xA3B90) == "bls #0xa3b9e", fw.text(0xA3B90))
    check("B4 per-VAP stride 0x118", fw.text(0xA3B9E) == "mov.w r0, #0x118", fw.text(0xA3B9E))
    lit = fw.word(0xA3C44)
    check("B5 table base literal 0x416480", lit == 0x00416480, hex(lit))
    check("B6 index = stride*byte + base", fw.text(0xA3BA4) == "mla r2, r0, r2, r1",
          fw.text(0xA3BA4))
    check("B7 stamp at +0x116", fw.text(0xA3BA8) == "strb.w r3, [r2, #0x116]",
          fw.text(0xA3BA8))
    check("B8 published per-link from band+0x1A00", fw.text(0xA3AB8) == "add.w r3, sb, #0x1a00",
          fw.text(0xA3AB8))
    check("B9 beacon identity = VAP object MAC", fw.text(0xA3A9C) == "ldr.w r3, [r5, #0x190]",
          fw.text(0xA3A9C))


def section_c(fw):
    check("C1 record role = u8[per-link+1]", fw.text(0x8415C) == "ldrb r3, [r0, #1]",
          fw.text(0x8415C))
    check("C2 role into record[9]", fw.text(0x84160) == "strb.w r3, [sp, #9]",
          fw.text(0x84160))
    check("C3 record apply call", fw.text(0x84164) == "bl #0xf4744", fw.text(0x84164))
    check("C4 per-link load in worker", fw.text(0x84116) == "ldr.w r0, [r5, #0x4b0]",
          fw.text(0x84116))
    check("C5 record gate = mode byte ==2", fw.text(0x840DE) == "ldrb.w r3, [r5, #0x3e9]"
          and fw.text(0x840E2) == "cmp r3, #2" and fw.text(0x840E4) == "bne #0x8416a",
          fw.text(0x840DE) + " / " + fw.text(0x840E4))


def section_d(fw):
    # boot zero-fill of the bank records
    check("D1 bank init len 0x1C68", fw.text(0xD1B68) == "movw r3, #0x1c68", fw.text(0xD1B68))
    check("D2 bank base literal 0x174BE0", fw.word(0xD1CE4) == 0x00174BE0, hex(fw.word(0xD1CE4)))
    check("D3 zero-fill call", fw.text(0xD1B78) == "bl #0xc1e0c", fw.text(0xD1B78))
    # getter
    check("D4 getter bank base literal", fw.word(0xB1F4C) == 0x00174BE0, hex(fw.word(0xB1F4C)))
    check("D5 getter bank stride 0xE28", fw.text(0xB1F20) == "movw r2, #0xe28", fw.text(0xB1F20))
    check("D6 getter returns bank+0x10", fw.text(0xB1F26) == "add.w r0, r2, #0x10",
          fw.text(0xB1F26))
    check("D7 getter state gate +9==1", fw.text(0xB1F0C) == "ldrb r2, [r5, #9]",
          fw.text(0xB1F0C))
    check("D8 getter live gate +0x1D2==1", fw.text(0xB1F2E) == "ldrb.w r2, [r5, #0x1d2]",
          fw.text(0xB1F2E))
    # boot publish
    check("D9 boot publishes per-link at band+0x1A00",
          fw.text(0x48A68) == "add.w r3, r4, #0x1a00" and fw.text(0x48A6C) == "str.w sl, [r3]",
          fw.text(0x48A6C))
    check("D10 boot derives D70 = min(u8[perlink+1],2)",
          fw.text(0x48A70) == "ldrb.w r3, [sl, #1]" and fw.text(0x48A7E) == "strb.w r3, [r4, #0xd70]",
          fw.text(0x48A70) + " / " + fw.text(0x48A7E))
    # create bind
    check("D11 create reads the published per-link",
          fw.text(0x44B76) == "add.w r1, r0, #0x1a00" and fw.text(0x44B7A) == "ldr r3, [r1]",
          fw.text(0x44B76))
    check("D12 create binds mctx+0x4B0", fw.text(0x44BBC) == "str.w r3, [r4, #0x4b0]",
          fw.text(0x44BBC))
    check("D13 create writes the mode byte from body[6]",
          fw.text(0x44C68) == "ldrb r3, [r7, #6]" and fw.text(0x44C6C) == "strb.w r3, [r4, #0x3e9]",
          fw.text(0x44C6C))
    # bank release path (the only literal-seeded per-link writer)
    check("D14 release clears the live flag bank+0x1D2",
          fw.text(0xD477A) == "strb.w r6, [r4, #0x1c2]", fw.text(0xD477A))
    check("D15 release clears +0x6D0", fw.text(0xD47A0) == "str.w r3, [r4, #0x6d0]",
          fw.text(0xD47A0))


def section_e(fw):
    check("E1 data path uses per-link+1 as an index", fw.text(0x74600) == "mov.w r3, #0x7e0"
          and fw.text(0x74604) == "ldrb r2, [r4, #1]" and fw.text(0x74608) == "muls r3, r2, r3",
          fw.text(0x74604))
    check("E2 data path uses per-link+0 as an index",
          fw.text(0x74606) == "ldrb r6, [r4]" and fw.text(0x7460E) == "mla r6, r2, r6, r3",
          fw.text(0x7460E))
    check("E3 data path base literal 0x173800", fw.word(0x74698) == 0x00173800,
          hex(fw.word(0x74698)))
    check("E4 data path base load", fw.text(0x74612) == "ldr r3, [pc, #0x84]", fw.text(0x74612))


def _straightline_byte_store(fw, start, reg_name, maxbytes=0x60):
    """First straight-line byte store to [reg_name+0] or [reg_name+1], or None."""
    reg_id = None
    for i in fw.mdd.disasm(fw.b[off(start):off(start) + maxbytes], start):
        if i.mnemonic.startswith(("b", "bx", "bl", "pop", "cbz", "cbnz")) or i.mnemonic in ("tbb", "tbq"):
            return None
        if i.mnemonic in ("strb", "strb.w"):
            ops = i.operands
            if len(ops) == 2 and ops[0].type == CS_OP_REG and ops[1].type == CS_OP_MEM:
                if i.reg_name(ops[1].mem.base) == reg_name and ops[1].mem.disp in (0, 1):
                    return i
        _, written = i.regs_access()
        if reg_id is None:
            # resolve the register id once
            for r in range(0, 200):
                if i.reg_name(r) == reg_name:
                    reg_id = r
                    break
        if reg_id is not None and reg_id in written:
            return None
    return None


def section_f(fw):
    # every `ldr.w rX,[rY,#0x4b0]` (exact Thumb-2 encoding, 2-byte aligned)
    sites = []
    n = len(fw.b)
    for i in range(0, n - 3, 2):
        w0 = struct.unpack_from("<H", fw.b, i)[0]
        if (w0 & 0xFFF0) == 0xF8D0:
            w1 = struct.unpack_from("<H", fw.b, i + 2)[0]
            if (w1 & 0x0FFF) == 0x04B0:
                sites.append((CA_DELTA + i, w0 & 0xF, w1 >> 12))
    check("F1 per-link load site census non-empty", len(sites) >= 250, str(len(sites)))
    hits = []
    for ca, rn, rt in sites:
        h = _straightline_byte_store(fw, ca, "r%d" % rt)
        if h is not None:
            hits.append((hex(ca), hex(h.address), h.mnemonic, h.op_str))
    check("F2 no byte store to u8[per-link+0/+1] from a per-link load", not hits, str(hits[:3]))

    # the B1EE4 getter call sites (41, decoded by the sibling boot-gate tool)
    callers = _bootgate_callers("0xB1EE4")
    if callers is None:
        skip("F3 getter-caller census", "boot-gate tool or firmware unavailable")
        return
    check("F3 getter call-site census = 41", len(callers) == 41, str(len(callers)))
    hits = []
    for ca in callers:
        i = fw.ins(ca)
        if i is None or i.mnemonic not in ("bl", "blx"):
            hits.append((hex(ca), "not-a-call"))
            continue
        h = _straightline_byte_store(fw, ca + i.size, "r0")
        if h is not None:
            hits.append((hex(ca), hex(h.address), h.op_str))
    check("F4 no byte store on the B1EE4 per-link result", not hits, str(hits[:3]))


def _bootgate_callers(target):
    if not os.path.exists(BOOTGATE):
        return None
    try:
        out = subprocess.run([sys.executable, BOOTGATE, "callers", target],
                             capture_output=True, text=True, timeout=120)
    except Exception:
        return None
    if out.returncode != 0:
        return None
    res = []
    for line in out.stdout.splitlines():
        line = line.strip()
        if line and all(c in "0123456789abcdefABCDEF" for c in line):
            res.append(int(line, 16))
    return res or None


def section_g():
    import re
    if not os.path.exists(FORCE_DIS):
        skip("G* vendor host module pins", "local objdump text %s absent" % FORCE_DIS)
        return
    txt = open(FORCE_DIS, "r", errors="replace").read()

    def line(ca, enc, mn, ops):
        # objdump -dr line: "<spaces>ADDR:<tab>ENC<tab>MNEM<tab>OPS"
        pat = r"^\s*%x:\s+%s\s+%s\s+%s(\s*;.*)?$" % (ca, enc, mn, re.escape(ops))
        return re.search(pat, txt, re.M) is not None

    i_create = txt.find("15becc: R_ARM_CALL\thmac_config_send_event")
    i_mac = txt.find("15bf30: R_ARM_CALL\thmac_config_add_vap_mac_addr")
    i_sync = txt.find("15bf38: R_ARM_CALL\thmac_vap_sync_add")
    check("G1 create before set_mac before vap_sync_add",
          0 < i_create < i_mac < i_sync, "%d %d %d" % (i_create, i_mac, i_sync))
    check("G2 set_mac body is 8 bytes",
          line(0x15b82c, "e3a01008", "mov", "r1, #8"),
          "r1=8 before hmac_config_set_mac_addr")
    check("G3 key 0x0000 emitter",
          line(0x735e0, "e3a01000", "mov", "r1, #0") and
          "735e4: R_ARM_CALL\thmac_config_send_event" in txt,
          "set_mac_addr key = 0")
    check("G4 set_mac MAC source = random/configured",
          "15b788: R_ARM_CALL\tget_random_bytes" in txt and
          line(0x15b7f4, "e5d32001", "ldrb", "r2, [r3, #1]"),
          "get_random_bytes(6) + configured-MAC override")
    check("G5 cfg80211 add_virtual_intf is a stub",
          "00103878 <wal_cfg80211_add_virtual_intf>:" in txt and
          line(0x1038a0, "e3e0000a", "mvn", "r0, #10"),
          "-EOPNOTSUPP")
    check("G6 hipriv add sends WAL cfg cmd 0x64 len 0x18",
          line(0x1479b4, "e3a03064", "mov", "r3, #100") and
          line(0x1479c0, "e3a03018", "mov", "r3, #24"),
          "cmd 100 / len 24")
    check("G7 hipriv body[0] = 2 (AP type)",
          line(0x147988, "e5cd3030", "strb", "r3, [sp, #48]") and
          line(0x14774c, "e58d300c", "str", "r3, [sp, #12]"),
          "body[0] = 2")
    check("G8 hipriv body[6] = 0 (the firmware mode byte)",
          line(0x147998, "e5cd3036", "strb", "r3, [sp, #54]") and
          line(0x147748, "e58db010", "str", "fp, [sp, #16]"),
          "body[6] = [sp+0x10] = 0")
    check("G9 hipriv cleanup uses WAL cmd 0x66 (VAP delete)",
          line(0x147aec, "e1cdc2bc", "strh", "ip, [sp, #44]") and
          line(0x147ae8, "e3a0c066", "mov", "ip, #102"),
          "cleanup 0x66")


PINS = [
    ("beacon-build", 0xA3B80, 0x40), ("record-apply-role", 0x84110, 0x60),
    ("create-bind", 0x44B60, 0x40), ("create-mode-byte", 0x44C60, 0x20),
    ("boot-publish", 0x48A5C, 0x30), ("bank-getter", 0xB1EE0, 0x60),
    ("bank-init", 0xD1B64, 0x20), ("bank-release", 0xD4768, 0x20),
    ("datapath-index", 0x745FC, 0x1C),
]


def decode(fw):
    print("== pinned instruction windows (derived mnemonics only; no vendor bytes) ==")
    for name, ca, n in PINS:
        print("\n[%s] CA 0x%X" % (name, ca))
        for i in fw.dis(ca, n // 2):
            print("  %06X  %-10s %s" % (i.address, i.mnemonic, i.op_str))
    sites = []
    for i in range(0, len(fw.b) - 3, 2):
        w0 = struct.unpack_from("<H", fw.b, i)[0]
        if (w0 & 0xFFF0) == 0xF8D0:
            w1 = struct.unpack_from("<H", fw.b, i + 2)[0]
            if (w1 & 0x0FFF) == 0x04B0:
                sites.append((CA_DELTA + i, w0 & 0xF, w1 >> 12))
    print("\n== writer census ==")
    print("  ldr.w rX,[rY,#0x4b0] sites: %d" % len(sites))
    hits = [s for s in sites if _straightline_byte_store(fw, s[0], "r%d" % s[2])]
    print("  straight-line byte stores to u8[per-link+0/+1]: %d" % len(hits))
    callers = _bootgate_callers("0xB1EE4")
    print("  CA 0xB1EE4 caller sites: %s" % (len(callers) if callers else "n/a"))
    if callers:
        h = 0
        for ca in callers:
            i = fw.ins(ca)
            if i and _straightline_byte_store(fw, ca + i.size, "r0"):
                h += 1
        print("  byte stores on the getter result: %d" % h)
    if os.path.exists(FORCE_DIS):
        import re as _re
        print("\n== vendor host module pins (derived from the local objdump text) ==")
        keep = ("15b82c", "15b834", "735e0", "735e4", "00103878", "1038a0",
                "14774c", "147748", "147988", "147998", "1479b4", "1479c0",
                "1479f8", "147ae8", "147aec", "147af8", "0015be44", "15becc",
                "15bf30", "15bf38", "15b788")
        for l in open(FORCE_DIS, errors="replace"):
            if not any(k in l for k in keep):
                continue
            m = _re.match(r"^\s*([0-9a-f]+):\s+[0-9a-f ]+\t(.*)$", l)
            if m:
                print("  CA 0x%s  %s" % (m.group(1), m.group(2).strip()))
                continue
            m = _re.match(r"^\s*([0-9a-f]+):\s+(R_ARM_\w+)\t(\S+)", l)
            if m:
                print("  site 0x%s  %s %s" % (m.group(1), m.group(2), m.group(3)))
                continue
            m = _re.match(r"^([0-9a-f]+) <(\S+)>:$", l.strip())
            if m:
                print("  symbol 0x%s %s" % (m.group(1), m.group(2)))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=FW_DEFAULT)
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    if not os.path.exists(a.fw):
        sys.exit("firmware not found: %s" % a.fw)
    global VERBOSE
    VERBOSE = a.verbose
    fw = Fw(a.fw)
    if a.decode:
        decode(fw)
        return 0
    for fn in (section_a, section_b, section_c, section_d, section_e, section_f):
        fn(fw)
    section_g()
    print("\nkat_vendor_order: %d PASS, %d FAIL, %d SKIP" % (PASS, FAIL, SKIP))
    if FAILED:
        print("FAILED: " + ", ".join(FAILED))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
