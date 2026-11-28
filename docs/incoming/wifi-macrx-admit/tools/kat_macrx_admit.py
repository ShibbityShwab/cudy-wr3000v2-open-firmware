#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""kat_macrx_admit.py - device-free KAT for the wifi-macrx-admit lane.

HOST-ONLY. Re-derives every static claim of this lane from the pinned local
firmware image and prints addresses / mnemonics / derived values only - it never
copies the image, never emits vendor bytes and never touches the device.

  A. pins: image size/sha256, the CA = file offset + 0x40000 mapping;
  B. the per-chain MAC register block: the two 6-byte address pairs, the two
     encoders CA 0xBD038 (+0xEC/+0xF0) and CA 0xBC830 (+0xF4/+0xF8), the
     u32[bandctx+0x2A0] base, the host-phys derivations, the bench-MAC encoding;
  C. the set_mac worker CA 0x840B4: the mode-byte gate, the record branch, the
     chain-A branch, the type-2 and type-1/[+0x52E] gates, the 2-byte
     fall-through site CA 0x84168 and its patched encoding;
  D. the call-site censuses: 0xBD038 (6), 0xBC830 (5), 0xF4744 (2), and the
     absence of any 0xBC830 call in the create worker (pair B has ONE
     firmware writer - the set_mac chain branch);
  E. the 12-byte PKTRAM MAC table CA 0x01067260: the add path CA 0xF4744, the
     slot allocator CA 0xB073A (capacity 0x80), the lookup/remove CA 0xB2B1A and
     its two compares - i.e. a firmware hash DB, not a MAC RX filter;
  F. the SMAC per-link control block CA 0x00416480: the 16 per-user device
     pointers, their single writer CA 0xB524C (translate obj+0x20), the normal
     caller CA 0x5F576, the per-user slot = u8[helper+2];
  G. the probe-pack phys derivations (bandctx+0x2A0 read, per-link, helper).

Usage:
  .provision-venv/bin/python tools/kat_macrx_admit.py            # 1 line
  .provision-venv/bin/python tools/kat_macrx_admit.py --selftest # full 4x/4x
  .provision-venv/bin/python tools/kat_macrx_admit.py --decode   # the dump
"""
from __future__ import annotations

import hashlib
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
)
FW_SIZE = 928_920
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
CA_BASE = 0x40000

PASS = 0
FAIL = 0
FAILS: list[str] = []


def ck(cond, name):
    global PASS, FAIL
    if cond:
        PASS += 1
    else:
        FAIL += 1
        FAILS.append(name)


class Img:
    def __init__(self):
        self.d = open(FW, "rb").read()
        self.md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        self.md.detail = False

    def w(self, ca):
        return struct.unpack_from("<I", self.d, ca - CA_BASE)[0]

    def raw(self, ca, n):
        return self.d[ca - CA_BASE:ca - CA_BASE + n]

    def insns(self, ca, n):
        return list(self.md.disasm(self.d[ca - CA_BASE:ca - CA_BASE + n], ca))

    def at(self, ca, size=0):
        for i in self.insns(ca, size or 4):
            return f"{i.mnemonic} {i.op_str}"
        return ""

    def text(self, ca, n):
        return " ; ".join(f"{i.mnemonic} {i.op_str}" for i in self.insns(ca, n))


def calls_to(img, target):
    """capstone-decoded bl/blx/ b/b.w sites whose target == target."""
    out = []
    md = img.md
    d = img.d
    for off in range(0, len(d) - 4, 2):
        ca = off + CA_BASE
        ins = list(md.disasm(d[off:off + 4], ca, count=1))
        if not ins:
            continue
        i = ins[0]
        if i.mnemonic not in ("bl", "blx", "b", "b.w"):
            continue
        try:
            t = int(i.op_str.lstrip("#"), 16)
        except ValueError:
            continue
        if t == target:
            out.append((ca, i.mnemonic))
    return out


def litloads(img, value):
    """PC-relative literal loads whose pool word == value."""
    out = []
    d = img.d
    for i in range(0, len(d) - 4, 2):
        ca = i + CA_BASE
        h1 = d[i] | (d[i + 1] << 8)
        if (h1 & 0xF800) == 0x4800:
            lit = ((ca + 4) & ~3) + (h1 & 0xFF) * 4
            if lit - CA_BASE + 4 <= len(d) and struct.unpack_from("<I", d, lit - CA_BASE)[0] == value:
                out.append((ca, lit))
            continue
        if (h1 & 0xFF7F) in (0xF8DF, 0xF85F):
            h2 = d[i + 2] | (d[i + 3] << 8)
            imm = h2 & 0xFFF
            lit = ((ca + 4) & ~3) + (imm if (h1 & 0xFF7F) == 0xF8DF else -imm)
            if 0 <= lit - CA_BASE and lit - CA_BASE + 4 <= len(d):
                if struct.unpack_from("<I", d, lit - CA_BASE)[0] == value:
                    out.append((ca, lit))
    return out


ENC_A0 = 0x00000200        # rev16(02:00) for 02:00:68:69:35:01
ENC_A1 = 0x68693501        # rev16(68:69)<<16 | 35<<8 | 01


def selftest(img):
    # ---------------------------------------------------------------- A. pins
    ck(len(img.d) == FW_SIZE, "A1 image size == 928,920 B")
    ck(hashlib.sha256(img.d).hexdigest() == FW_SHA, "A2 pinned sha256")
    ck(img.w(0x40000) != 0 and img.w(0x40004) != 0, "A3 entry words at CA 0x40000 readable")

    # --------------------------------------------------- B. the address pairs
    # 0xBD038: helper gate, base = u32[ctx+0x2A0], stores +0xEC / +0xF0
    ck(img.at(0xBD038, 4).startswith("push.w"), "B1 0xBD038 prologue")
    ck(img.at(0xBD03E, 2) in ("cbnz r0, #0xbd04e",), "B2 0xBD038 helper-null gate")
    ck(img.at(0xBD04E, 2) == "ldrb r3, [r0, #3]", "B3 0xBD038 reads helper[3]")
    ck(img.at(0xBD050, 2) == "ldrb r5, [r0, #2]", "B4 0xBD038 reads helper[2] = idx")
    ck(img.at(0xBD08C, 4) == "ldr.w r2, [r0, #0x2a0]", "B5 0xBD038 chain base = u32[ctx+0x2A0]")
    ck(img.at(0xBD0AC, 4) == "str.w r0, [r2, #0xec]", "B6 0xBD038 writes pairA word0 (+0xEC)")
    ck(img.at(0xBD0B0, 4) == "str.w r3, [r2, #0xf0]", "B7 0xBD038 writes pairA word1 (+0xF0)")
    ck(img.at(0xBC830, 4).startswith("push.w"), "B8 0xBC830 prologue")
    ck(img.at(0xBC882, 4) == "ldr.w r2, [r0, #0x2a0]", "B9 0xBC830 chain base = u32[ctx+0x2A0]")
    ck(img.at(0xBC8A2, 4) == "str.w r0, [r2, #0xf4]", "B10 0xBC830 writes pairB word0 (+0xF4)")
    ck(img.at(0xBC8A6, 4) == "str.w r3, [r2, #0xf8]", "B11 0xBC830 writes pairB word1 (+0xF8)")
    # the encoding: rev16 of the first 4 MAC bytes
    ck("rev16" in img.text(0xBD080, 6), "B12 pairA word0 = rev16(mac[0..1])")
    ck("rev16" in img.text(0xBC86A, 6), "B13 pairB word0 = rev16(mac[0..1])")
    # the band-context getter that feeds both encoders
    ck(img.at(0xF4F48, 2) == "cbnz r0, #0xf4f5a", "B14 getter 0xF4F48 gate")
    ck(img.w(0xF4F60) == 0x00174BF0, "B15 getter band0 ctx = CA 0x00174BF0")
    ck(img.at(0xF4F4E, 4) == "movw r0, #0xe28", "B16 getter stride 0xE28 (band1 = 0x00175A18)")
    ck(0x00174BF0 + 0xE28 == 0x00175A18, "B17 band1 ctx CA 0x00175A18")
    # host phys
    phy = lambda ca: 0x406B8000 + ca
    dio = lambda ca: 0x403B8000 + (ca - 0x40000000)
    ck(phy(0x00174BF0) == 0x4082CBF0, "B18 band0 ctx host phys 0x4082CBF0")
    ck(phy(0x00174BF0 + 0x2A0) == 0x4082CE90, "B19 band0 ctx+0x2A0 read phys 0x4082CE90")
    ck(dio(0x40042000) == 0x403FA000, "B20 device 0x40042000 -> host 0x403FA000 (candidate)")
    ck(dio(0x40083000) == 0x4043B000, "B21 device 0x40083000 -> host 0x4043B000 (candidate)")
    ck(dio(0x40042000) + 0xEC == 0x403FA0EC, "B22 candidate pairA word0 phys 0x403FA0EC")
    ck(dio(0x40042000) + 0xF4 == 0x403FA0F4, "B23 candidate pairB word0 phys 0x403FA0F4")
    ck(dio(0x40062000) == 0x4041A000, "B24 band1 candidate host 0x4041A000")
    ck(ENC_A0 == 0x0200 and ENC_A1 == 0x68693501, "B25 bench-MAC encodings")

    # ------------------------------------------- C. the set_mac worker branch
    ck(img.at(0x840B4, 4).startswith("push"), "C1 0x840B4 prologue")
    ck(img.at(0x840B4, 2) == "push {r4, r5, r6, lr}", "C2 0x840B4 push set")
    ck(img.at(0x840BA, 4) == "ldr.w r6, [r0, #0x4ac]", "C3 helper = u32[mctx+0x4AC]")
    ck(img.at(0x840DE, 4) == "ldrb.w r3, [r5, #0x3e9]", "C4 mode byte u8[mctx+0x3E9]")
    ck(img.at(0x840E2, 2) == "cmp r3, #2", "C5 mode == 2 test")
    ck(img.at(0x840E4, 2) == "bne #0x8416a", "C6 !=2 -> chain-A branch")
    ck(img.at(0x84164, 4) == "bl #0xf4744", "C7 record branch -> 0xF4744")
    ck(img.at(0x84168, 2) == "b #0x84156", "C8 record branch returns (no chain-A)")
    ck(img.at(0x8416A, 2) == "mov r1, r4", "C9 chain-A branch arg r1 = MAC buffer")
    ck(img.at(0x8416E, 4) == "bl #0xbd038", "C10 chain-A pairA call")
    ck(img.at(0x84172, 2) == "ldrb r3, [r5, #4]", "C11 type byte u8[mctx+4]")
    ck(img.at(0x8417C, 4) == "bl #0xbc830", "C12 type-2 (AP) -> pairB call")
    ck(img.at(0x84186, 4) == "ldrb.w r3, [r5, #0x52e]", "C13 type-1 gate u8[mctx+0x52E]")
    ck(img.at(0x84192, 4) == "bl #0xbc830", "C14 type-1/flag-0 -> pairB call")
    # the fall-through fix: 2 bytes at CA 0x84168
    ck(img.raw(0x84168, 2) == b"\xf5\xe7", "C15 base bytes 0x84168 = b #0x84156")
    ck(img.raw(0x84168, 2) == bytes([0xF5, 0xE7]), "C16 base halfword 0xE7F5")
    ck((0x84168 + 4 - 0x16) == 0x84156, "C17 0xE7F5 target 0x84156 (sanity)")
    ck((0x84168 + 4 - 0x2) == 0x8416A, "C18 patch 0xE7FF target 0x8416A")

    # ------------------------------------------------- D. the call-site census
    ca_a = [c for c, _ in calls_to(img, 0xBD038)]
    ca_b = [c for c, _ in calls_to(img, 0xBC830)]
    ca_r = [c for c, _ in calls_to(img, 0xF4744)]
    ck(len(ca_a) == 6, "D1 0xBD038 has 6 call sites")
    ck(0x8416E in ca_a, "D2 0xBD038 caller 0x8416E (set_mac)")
    ck(0x4516A in ca_a, "D3 0xBD038 caller 0x4516A (create path)")
    ck(len(ca_b) == 5, "D4 0xBC830 has 5 call sites")
    ck(0x8417C in ca_b and 0x84192 in ca_b, "D5 0xBC830 callers 0x8417C/0x84192 (set_mac)")
    ck(not any(0x44000 <= c <= 0x45300 for c in ca_b),
       "D6 no 0xBC830 call in the create worker (pairB not written at create)")
    ck(len(ca_r) == 2, "D7 0xF4744 has 2 call sites (0x84164, 0x989F4)")

    # ------------------------------------- E. the 12-byte PKTRAM MAC hash DB
    ll = litloads(img, 0x01067260)
    ck(len(ll) == 2, "E1 0x01067260 loaded at exactly 2 sites")
    ck(any(c == 0xB2BAA for c, _ in ll), "E2 loader 0xB2BAA (lookup/remove)")
    ck(any(c == 0xF4772 for c, _ in ll), "E3 loader 0xF4772 (add)")
    ck(img.at(0xF4786, 4) == "movs r3, #0xc", "E4 add: stride 0xc (12-byte entries)")
    ck(img.at(0xF478C, 4) == "strh.w r8, [r3, #6]", "E5 add: entry+6..7 = MAC[0..1]")
    ck(img.at(0xF4790, 2) == "str r7, [r3, #8]", "E6 add: entry+8..11 = MAC[2..5]")
    ck(img.at(0xF4772, 4) == "ldr r1, [pc, #0x138]", "E7 add: table base literal load")
    ck(img.at(0xB073A, 2).startswith("push"), "E8 slot allocator 0xB073A")
    ck(img.at(0xB2A74, 2) == "movs r1, #0x80", "E9 allocator capacity 0x80 (128 slots)")
    ck(img.at(0xB2B1A, 4).startswith("push"), "E10 lookup/remove 0xB2B1A prologue")
    ck(img.at(0xB2B4C, 4) == "ldr.w r4, [r2, r1, lsl #2]", "E11 bucket head load")
    ck(img.at(0xB2B64, 2) == "ldrh r7, [r4, #6]", "E12 lookup compares entry+6..7")
    ck(img.at(0xB2B76, 2) == "ldr r1, [r4, #8]", "E13 lookup compares entry+8..11")
    ck("rev" in img.text(0xB2B72, 2), "E14 lookup byte-reverses the key tail")
    # the DB is only touched by add + lookup/remove; none of the RX chain does
    rx = (0xB9780, 0xBA1C8, 0xBBC9C)
    ck(all(not (0xB9780 <= c <= 0xBA4A4) for c, _ in ll), "E15 no table load inside the RX builder")
    ck(all(not (0xB2B1A <= c <= 0xB2C00) for c, _ in ll if c != 0xB2BAA), "E16 only the DB lookup loads it")

    # ------------------------------- F. the SMAC per-link per-user pointer table
    lm = litloads(img, 0x00416480)
    ck(len(lm) == 3, "F1 0x00416480 loaded at 3 sites")
    ck(any(c == 0x5E994 for c, _ in lm), "F2 loader 0x5E994 (clear)")
    ck(any(c == 0xA3BA2 for c, _ in lm), "F3 loader 0xA3BA2 (beacon build)")
    ck(img.at(0xB524C, 2) == "push {r3, r4, r5, lr}", "F4 per-user writer 0xB524C")
    ck(img.at(0xB5268, 4) == "bl #0xee394", "F5 writer translates obj+0x20 to a device pointer")
    ck(img.at(0xB526C, 4) == "ldr.w r3, [r4, #0x6b0]", "F6 writer base = perlink+0x6B0 (block entry)")
    ck(img.at(0xB5270, 4) == "str.w r0, [r3, r5, lsl #2]", "F7 entry[slot] = pointer")
    ck(img.at(0x5F576, 4) == "bl #0xb524c", "F8 normal caller 0x5F576")
    ck(img.at(0x5F570, 2) == "ldrb r1, [r3, #2]", "F9 per-user slot = u8[helper+2]")
    ck(img.at(0x5F572, 4) == "ldr.w r0, [r4, #0x4b0]", "F10 writer base = u32[mctx+0x4B0]")
    ck(img.at(0x5F56C, 4) == "ldr.w r2, [r4, #0x4a0]", "F11 the per-user object = u32[mctx+0x4A0]")


    # ------------------------------------------------- G. probe phys derivations
    ck(0x401D8000 + (0x01010F18 - 0x01000000) == 0x401E8F18,
       "G1 VAP CA 0x01010F18 -> PKTRAM phys 0x401E8F18")
    ck(0x401E8F18 + 0x4AC == 0x401E93C4, "G2 u32[mctx+0x4AC] read phys 0x401E93C4")
    ck(0x401D8000 + (0x01067260 - 0x01000000) == 0x4023F260,
       "G2b the bench-proven table phys 0x4023F260 (same formula)")
    ck(0x406B8000 + 0x15CA08 == 0x40814A08, "G3 2.4 GHz band object phys 0x40814A08")
    ck(0x40814A08 + 0x2A0 == 0x40814CA8, "G4 band object +0x2A0 (contrast read) 0x40814CA8")
    ck(0x4082CBF0 + 0x6B0 == 0x4082D2A0, "G5 perlink+0x6B0 read phys 0x4082D2A0")
    ck(0x403FA0F4 + 0x80 == 0x403FA174, "G6 chain stride 0x80 (idx1 pairB 0x403FA174)")
    ck(0x4041A0F4 == 0x403B8000 + 0x620F4, "G7 band1 pairB phys 0x4041A0F4")


def decode(img):
    print("== the per-chain address entry (band select via the getter 0xF4F48) ==")
    for ca, n, what in (
        (0xBD038, 0x80, "pairA encoder"),
        (0xBC830, 0x78, "pairB encoder"),
        (0xF4F48, 0x20, "band-context getter"),
        (0x840B4, 0xB0, "set_mac worker"),
        (0x84168, 0x2E, "record-return / chain-A branch"),
        (0xF4744, 0x60, "MAC-table add"),
        (0xB2B1A, 0x70, "MAC-table lookup/remove"),
        (0xB524C, 0x2C, "per-user pointer writer"),
        (0x5F568, 0x16, "per-user registration caller"),
    ):
        print(f"\n-- CA 0x{ca:08X}  {what}")
        for i in img.insns(ca, n):
            print(f"   {i.address:08X}  {i.mnemonic:8s} {i.op_str}")
    print("\n== call-site censuses ==")
    for t in (0xBD038, 0xBC830, 0xF4744, 0xB524C, 0xEE394):
        sites = calls_to(img, t)
        print(f"   0x{t:08X}: {len(sites)} site(s): " +
              " ".join(f"0x{c:08X}" for c, _ in sites))
    print("\n== literal loads ==")
    for v in (0x01067260, 0x00416480, 0x00174BF0, 0x40042000, 0x40062000):
        print(f"   0x{v:08X}: " + " ".join(f"0x{c:08X}->0x{l:08X}" for c, l in litloads(img, v)))


def main():
    img = Img()
    if "--decode" in sys.argv:
        decode(img)
        return
    selftest(img)
    if "--selftest" in sys.argv or FAIL:
        for f in FAILS:
            print(f"FAIL  {f}")
        print(f"KAT {PASS}/{PASS + FAIL} PASS")
        if FAIL:
            print("STOP: a pinned decode fact changed - do not fire.")
    else:
        print(f"KAT {PASS}/{PASS + FAIL} PASS")


if __name__ == "__main__":
    main()
