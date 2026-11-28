#!/usr/bin/env python3
"""macadmit_final_re.py - re-derive the wifi-macadmit-final claims from the pinned
vendor firmware (HOST-ONLY, read-only).

CA convention: CA = file offset + 0x40000 of the pinned FIRMWARE.bin.
Host read paths: firmware RAM phys = CA + 0x406B8000;
                 device IO phys  = CA + 0x3B8000;
                 PKTRAM phys     = 0x401D8000 + (CA - 0x01000000).
The tool prints derived addresses/keys/handler CAs and asserts the claims; it
never copies a byte of the vendor image anywhere.

usage: macadmit_final_re.py --selftest | --tables | --probes
"""
import hashlib
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_SHA256 = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_LEN = 928920
CA_BASE = 0x40000

data = open(FW, "rb").read()
MD = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
MD.detail = True


def u32(ca):
    o = ca - CA_BASE
    if o < 0 or o + 4 > len(data):
        raise ValueError(f"CA 0x{ca:X} outside the image")
    return int.from_bytes(data[o:o + 4], "little")


def u16(ca):
    o = ca - CA_BASE
    return int.from_bytes(data[o:o + 2], "little")


def u8(ca):
    return data[ca - CA_BASE]


def insn_at(ca):
    for i in MD.disasm(data[ca - CA_BASE:ca - CA_BASE + 4], ca, count=1):
        return i
    return None


def mn(ca):
    i = insn_at(ca)
    return (i.mnemonic, i.op_str) if i else ("?", "?")


def fw_phys(ca):
    return 0x40000000 + ca + 0x6B8000


def dev_phys(ca):
    return ca + 0x3B8000


# ---- the pins -------------------------------------------------------------
def check_pins():
    assert len(data) == FW_LEN, f"length {len(data)} != {FW_LEN}"
    assert hashlib.sha256(data).hexdigest() == FW_SHA256, "image sha256 mismatch"
    # CA mapping: the pair-A encoder's store site must decode at file offset 0x7D0AC
    assert data[0x7D0AC:0x7D0B0].hex() == "c2f8ec00", data[0x7D0AC:0x7D0B0].hex()
    return "pins: image sha256/size + CA=file+0x40000 (pair-A store site)"


# ---- the two message dispatch tables --------------------------------------
G0ID1_KEY_TABLE = 0x10C244          # stride 8  {key, handler|1}
USER_KEY_TABLE = 0x10CD34           # stride 12 {w0, key, handler|1}

G0ID1 = {0x0064: 0x449E4, 0x0065: 0x46394, 0x0069: 0x839B4, 0x0000: 0x840B4,
         0x0073: 0x84920, 0x0242: 0x4C524, 0x07E8: 0x429B0, 0x0066: 0x4455A,
         0x0067: 0x45F74, 0x0005: 0x82878, 0x0127: 0x84DA4, 0x0124: 0x841B8}
USER = {0x000F: 0x62EC0, 0x0010: 0x5E28C, 0x0011: 0x62E1C, 0x0012: 0x5DE7C,
        0x000B: 0x5E2F4, 0x0017: 0x5F950, 0x0018: 0x5F8BC}


def table_lookup(base, stride, n, key_off, h_off):
    out = {}
    for i in range(n):
        off = base + i * stride
        k = u32(off + key_off)
        h = u32(off + h_off) & ~1
        out[k] = h
    return out


def check_tables():
    a = table_lookup(G0ID1_KEY_TABLE, 8, 198, 0, 4)
    for k, fn in G0ID1.items():
        assert a.get(k) == fn, f"g0id1 key 0x{k:04X}: {a.get(k):#x} != {fn:#x}"
    b = table_lookup(USER_KEY_TABLE, 12, 24, 4, 8)
    for k, fn in USER.items():
        assert b.get(k) == fn, f"user key 0x{k:04X}: {b.get(k):#x} != {fn:#x}"
    # the user table's entries carry a leading zero word (w0 == 0) - the family marker
    for i in range(24):
        assert u32(USER_KEY_TABLE + i * 12) == 0
    return (f"tables: g0 id1 {len(a)} keys (set_mac 0x0000->0x840B4, create 0x0064->"
            f"0x449E4, vap start 0x0065->0x46394, band start 0x0242->0x4C524); "
            f"user family {len(b)} keys (mac-set 0x0010->0x5E28C, connect 0x000F->0x62EC0)")


# ---- the per-band device block: every store through u32[ctx+0x2A0] -------
def block_store_census():
    """Every site in the image that loads u32[ctx+0x2A0] and then stores through it
    (directly or via one mov copy), with the store offset."""
    insns = []
    for off in range(0, len(data) - 4, 2):
        for i in MD.disasm(data[off:off + 4], off + CA_BASE, count=1):
            insns.append(i)
    sites = []
    for k, i in enumerate(insns):
        if i.mnemonic != "ldr.w" or len(i.operands) != 2 or i.operands[1].type != 3:
            continue
        if i.operands[1].mem.disp != 0x2A0:
            continue
        base_reg = i.operands[0].reg
        alias = {base_reg}
        for j in insns[k:k + 80]:
            if j.mnemonic == "mov" and len(j.operands) == 2:
                d, s = j.operands
                if d.type == 1 and s.type == 1 and s.reg in alias:
                    alias.add(d.reg)
            if j.mnemonic.startswith("str") and len(j.operands) >= 2:
                m = j.operands[1]
                if m.type == 3 and m.mem.base in alias and m.mem.disp is not None:
                    sites.append((i.address, j.address, j.mnemonic, m.mem.disp))
    return sites


def check_block_census():
    sites = block_store_census()
    loads = len({s[0] for s in sites})
    assert loads == 114, f"store-bearing u32[ctx+0x2A0] load sites {loads} != 114"
    total = sum(1 for off in range(0, len(data) - 4, 2)
                for i in MD.disasm(data[off:off + 4], off + CA_BASE, count=1)
                if i.mnemonic == "ldr.w" and len(i.operands) == 2
                and i.operands[1].type == 3 and i.operands[1].mem.disp == 0x2A0)
    assert total == 133, f"u32[ctx+0x2A0] load sites {total} != 133"
    # the identity pairs have exactly ONE code writer each. The one extra +0xF8 hit
    # (0xD3FFA) is inside the literal/data blob at 0xD3FA4..0xD4034 (capstone misdecode -
    # the surrounding bytes decode to impossible instructions such as `ands.w r0,sp,sl`),
    # not reachable code.
    for off in (0xEC, 0xF0, 0xF4):
        w = [s for s in sites if s[3] == off]
        assert len(w) == 1, f"base+0x{off:X}: {len(w)} writers (expected 1)"
    assert [s[1] for s in sites if s[3] == 0xEC] == [0xBD0AC]
    assert [s[1] for s in sites if s[3] == 0xF0] == [0xBD0B0]
    assert [s[1] for s in sites if s[3] == 0xF4] == [0xBC8A2]
    assert [s[1] for s in sites if s[3] == 0xF8] == [0xBC8A6, 0xD3FFA]
    # no firmware writer at base+0x40/+0x44 (the TX-descriptor hypothesis)
    for off in (0x40, 0x44):
        assert not [s for s in sites if s[3] == off], f"unexpected writer at +0x{off:X}"
    # the mode/status pair +0x50/+0x54 is fanned by several owners
    w50 = {s[1] for s in sites if s[3] == 0x50}
    w54 = {s[1] for s in sites if s[3] == 0x54}
    for need in (0x4DEA0, 0x62FD4, 0x62FE0):
        assert need in w50, f"missing +0x50 writer 0x{need:X}"
    for need in (0x43ACA, 0x4DEA6, 0x4DF72, 0xF4F18):
        assert need in w54, f"missing +0x54 writer 0x{need:X}"
    return (f"block census: {len(sites)} stores / {loads} base loads; identity pair writers "
            f"unique (0xBD0AC/F0, 0xBC8A2/A6); no writer at +0x40/+0x44; "
            f"+0x50 x{len(w50)} sites, +0x54 x{len(w54)} sites")


# ---- the encoders and the set_mac hole -----------------------------------
def check_encoders():
    # pair A
    assert mn(0xBD0AC) == ("str.w", "r0, [r2, #0xec]"), mn(0xBD0AC)
    assert mn(0xBD0B0) == ("str.w", "r3, [r2, #0xf0]"), mn(0xBD0B0)
    # pair B
    assert mn(0xBC8A2) == ("str.w", "r0, [r2, #0xf4]"), mn(0xBC8A2)
    assert mn(0xBC8A6) == ("str.w", "r3, [r2, #0xf8]"), mn(0xBC8A6)
    # the set_mac branch selection: mode byte at mctx+0x3E9, != 2 -> chain-A branch
    assert mn(0x840DE) == ("ldrb.w", "r3, [r5, #0x3e9]"), mn(0x840DE)
    assert mn(0x840E4) == ("bne", "#0x8416a"), mn(0x840E4)
    assert mn(0x84168) == ("b", "#0x84156"), mn(0x84168)
    assert mn(0x8416E) == ("bl", "#0xbd038"), mn(0x8416E)
    assert mn(0x8417C) == ("bl", "#0xbc830"), mn(0x8417C)
    return "set_mac/encoders: pair A 0xBD0AC/F0, pair B 0xBC8A2/A6; mode==2 returns at 0x84168"


def check_runtime_mac_set():
    # 0x5E28C (user key 0x10): pair B + 0xBD114 + the peer flag
    assert mn(0x5E2CA) == ("bl", "#0xbc830"), mn(0x5E2CA)
    assert mn(0x5E2D8) == ("bl", "#0xbd114"), mn(0x5E2D8)
    assert mn(0x5E2D2) == ("strb.w", "r3, [r4, #0x52e]"), mn(0x5E2D2)
    # 0x62EC0 (user key 0x0F): 0xBD114, pair B, the 0x52E flag, the +0x50 bits
    assert mn(0x62F50) == ("bl", "#0xbd114"), mn(0x62F50)
    assert mn(0x62F5A) == ("bl", "#0xbc830"), mn(0x62F5A)
    assert mn(0x62F60) == ("strb.w", "r3, [r4, #0x52e]"), mn(0x62F60)
    assert mn(0x62FD0) == ("orr", "r3, r3, #0x20000"), mn(0x62FD0)
    assert mn(0x62FDC) == ("orr", "r3, r3, #0x10000"), mn(0x62FDC)
    # the write is gated on body[0x1c] == 1
    assert mn(0x62FC0) == ("ldr", "r3, [r5, #0x1c]"), mn(0x62FC0)
    assert mn(0x62FC2) == ("cmp", "r3, #1"), mn(0x62FC2)
    # 0xBD114 copies 6 bytes into vap+0x494
    i = insn_at(0xBD11E)
    assert ("0x494" in i.op_str), i.op_str
    return ("runtime MAC-set: keys 0x0F/0x10 -> 0x62EC0/0x5E28C; pair B + vap+0x494(6B) + "
            "flag 0x52E; key 0x0F also ORs 0x10000|0x20000 into base+0x50 when body[0x1C]==1")


def check_band_start():
    # start: save +0x50/+0x54, then both = -1
    assert mn(0x4DEA0) == ("str", "r3, [r2, #0x50]"), mn(0x4DEA0)
    assert mn(0x4DEA6) == ("str", "r3, [r2, #0x54]"), mn(0x4DEA6)
    assert mn(0x4DE9C) == ("mov.w", "r3, #-1"), mn(0x4DE9C)
    # stop: restore
    assert mn(0x4DF68) == ("str", "r2, [r3, #0x50]"), mn(0x4DF68)
    assert mn(0x4DF72) == ("str", "r2, [r3, #0x54]"), mn(0x4DF72)
    # the band start worker is the g0 id1 key 0x0242 handler
    return "band start (key 0x0242 / 0x4C524): +0x50,+0x54 saved then set -1; stop restores"


def check_vap_start_staging():
    assert mn(0x46414) == ("bl", "#0xbd114"), mn(0x46414)      # vap+0x494 = VAP MAC
    assert mn(0x464B6) == ("bl", "#0x5f450"), mn(0x464B6)      # the user registration
    assert mn(0x5F576) == ("bl", "#0xb524c"), mn(0x5F576)      # the per-user pointer write
    assert mn(0x46588) == ("strh.w", "r3, [r6, #0x6c4]"), mn(0x46588)
    assert mn(0x46590) == ("str.w", "r7, [r6, #0x6c0]"), mn(0x46590)
    assert mn(0x46596) == ("str.w", "sb, [r6, #0x6b8]"), mn(0x46596)
    assert mn(0x4659A) == ("strb.w", "r3, [r6, #0x6c6]"), mn(0x4659A)
    assert mn(0x466CE) == ("bl", "#0xb5290"), mn(0x466CE)
    assert mn(0x4670C) == ("bl", "#0xee394"), mn(0x4670C)      # translate(record+0x20)
    assert mn(0x46714) == ("str", "r0, [r5]"), mn(0x46714)     # publish to [perlink+0x6BC]
    # 0xB524C: [u32[mctx+0x4B0]+0x6B0 + slot*4] = translate(u32[mctx+0x4A0]+0x20)
    assert mn(0xB526C) == ("ldr.w", "r3, [r4, #0x6b0]"), mn(0xB526C)
    assert mn(0xB5270) == ("str.w", "r0, [r3, r5, lsl #2]"), mn(0xB5270)
    return ("VAP start (key 0x0065): vap+0x494=VAP MAC (0x46414); user registration 0x5F450->"
            "0xB524C -> [perlink+0x6B0+4*slot]; 0x118 record staged, translated and published")


def check_host_phys():
    perlink0 = 0x174BF0
    assert fw_phys(perlink0 + 0x6B0) == 0x4082D2A0
    assert fw_phys(perlink0 + 0x6BC) == 0x4082D2AC
    assert dev_phys(0x40042000 + 0x50) == 0x403FA050
    assert dev_phys(0x40042000 + 0xEC) == 0x403FA0EC
    assert dev_phys(0x40062000 + 0x50) == 0x4041A050
    return ("host phys: per-user ptr table 0x4082D2A0; staging words 0x4082D2A8..B6; "
            "band0 mode 0x403FA050/54; band1 0x4041A050/54")


# ---- the probe pack -------------------------------------------------------
PROBES = [
    ("P1", 0x403FA0EC, 4, "0x00000200", "band0 chain slot pair A word0 (AP MAC head)"),
    ("P2", 0x403FA0F0, 4, "0x68693501", "band0 pair A word1"),
    ("P3", 0x403FA0F4, 4, "0x00000200", "band0 pair B word0 (PD18 target)"),
    ("P4", 0x403FA0F8, 4, "0x68693501", "band0 pair B word1"),
    ("P5", 0x403FA050, 4, "UNREAD", "band0 block mode/status word0 (band start sets -1)"),
    ("P6", 0x403FA054, 4, "UNREAD", "band0 block mode/status word1 (band start sets -1)"),
    ("P7", 0x403FA0E4, 4, "UNREAD", "band0 block word (band start sets -1)"),
    ("P8", 0x403FA0E8, 4, "UNREAD", "band0 block word (band start sets 0x3B)"),
    ("P9", 0x4082D2A0, 64, "UNREAD", "per-user device-pointer table, 16 u32 (perlink+0x6B0)"),
    ("P10", 0x4082D2A8, 4, "UNREAD", "perlink+0x6B8: host ptr of the 0x118 VAP record"),
    ("P11", 0x4082D2AC, 4, "UNREAD", "perlink+0x6BC: device register that receives the record"),
    ("P12", 0x4082D2B0, 4, "UNREAD", "perlink+0x6C0: host ptr of the 0x5C descriptor"),
    ("P13", 0x4082D2B6, 1, "UNREAD", "perlink+0x6C6: the VAP-record-staged flag (expect 1)"),
    ("P14", 0x401E93AC, 6, "000268693501", "VAP object +0x494: the VAP MAC copy (0xBD114)"),
    ("P15", 0x4082CE90, 4, "0x40042000", "perlink+0x2A0: the band block base (band0)"),
]


def probes():
    print("# read-only probe pack (host phys, width bytes, expected) - one coherent AP boot")
    print("# columns: id  phys  width  expected  meaning")
    for pid, pa, w, exp, why in PROBES:
        print(f"{pid:3s} 0x{pa:08X} {w:2d} {exp:18s} {why}")
    print()
    print("# decision rules")
    print("# D1 P1..P4 != 0x200/0x68693501 -> the pair write did not persist: re-run PD18.")
    print("# D2 P5/P6 != 0xFFFFFFFF -> the band-start save/restore never ran over the AP's")
    print("#    band block: host-write 0xFFFFFFFF to 0x403FA050 and 0x403FA054 after the AP")
    print("#    start, then fire the auth (the last host-writable admission word).")
    print("# D3 P13 != 1 or P10/P11 == 0 -> the VAP record was never staged/published:")
    print("#    the per-VAP record publication is the missing firmware step (record the values).")
    print("# D4 P9 all zero -> the per-user table is empty (0xB524C never ran for this AP VAP).")
    print("# D5 all nominal and the auth still silent -> the MAC comparator is hardware-internal.")


def selftest():
    checks = [check_pins, check_tables, check_block_census, check_encoders,
              check_runtime_mac_set, check_band_start, check_vap_start_staging,
              check_host_phys]
    n = 0
    for c in checks:
        msg = c()
        print(f"PASS {c.__name__}: {msg}")
        n += 1
    print(f"\nselftest: {n}/{len(checks)} groups PASS")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    elif "--tables" in sys.argv:
        print(f"g0 id1 key table @ CA 0x{G0ID1_KEY_TABLE:08X} (stride 8)")
        for k, v in sorted(G0ID1.items()):
            print(f"  0x{k:04X} -> 0x{v:08X}")
        print(f"user family table @ CA 0x{USER_KEY_TABLE:08X} (stride 12)")
        for k, v in sorted(USER.items()):
            print(f"  0x{k:04X} -> 0x{v:08X}")
    elif "--probes" in sys.argv:
        probes()
    else:
        print(__doc__)
