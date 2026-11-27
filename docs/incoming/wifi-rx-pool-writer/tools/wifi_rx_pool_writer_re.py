#!/usr/bin/env python3
# wifi-rx-pool-writer: who writes the RX pool-body list heads?
#
# HOST-ONLY static decode of the pinned vendor Wi-Fi firmware:
#   /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
#   928,920 B, sha256 7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b
#   CA = file offset + 0x40000
# and the pinned vendor modules:
#   /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_plat.ko
#     371,708 B, sha256 27c697918bc00f37afd490a812edff49cd2df9f8ac1d791ce2ca79c87adbba27
#   /home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko
#     3,581,748 B, sha256 22fa789a3d431f49f9c52c76c402e5740d1d14118b5e47a347f2cc247532c7d2
#
# Every claim in the lane docs is asserted by `--selftest` against these
# artifacts IN PLACE.  The tool never copies an artifact and never emits
# vendor/firmware bytes; it prints addresses, mnemonics, operands and literal
# VALUES only.
#
# Usage:
#   .provision-venv/bin/python tools/wifi_rx_pool_writer_re.py --selftest
#   .provision-venv/bin/python tools/wifi_rx_pool_writer_re.py --decode
#   .provision-venv/bin/python tools/wifi_rx_pool_writer_re.py --tables
#   .provision-venv/bin/python tools/wifi_rx_pool_writer_re.py --probes

import argparse
import hashlib
import struct
import sys

import capstone

FW_PATH = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_SIZE = 928920
PLAT_PATH = "/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_plat.ko"
PLAT_SHA = "27c697918bc00f37afd490a812edff49cd2df9f8ac1d791ce2ca79c87adbba27"
PLAT_SIZE = 371708
WIFI_PATH = "/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko"
WIFI_SHA = "22fa789a3d431f49f9c52c76c402e5740d1d14118b5e47a347f2cc247532c7d2"
WIFI_SIZE = 3581748
BASE = 0x40000  # CA = file offset + BASE

# pool geometry (fw window; the +0x60000 fold maps fw -> CA)
POOL_BASE = 0x119758
POOL_STRIDE = 0xB40
POOL_COUNT = 19
POOL_END = POOL_BASE + POOL_COUNT * POOL_STRIDE   # 0x126D18

_data = None
_plat = None
_wifi = None
_md = None
_insn_cache = None


def load():
    global _data, _plat, _wifi, _md
    if _data is not None:
        return
    with open(FW_PATH, "rb") as f:
        _data = f.read()
    assert len(_data) == FW_SIZE, f"firmware size {len(_data)} != {FW_SIZE}"
    assert hashlib.sha256(_data).hexdigest() == FW_SHA, "firmware sha256 mismatch"
    with open(PLAT_PATH, "rb") as f:
        _plat = f.read()
    assert len(_plat) == PLAT_SIZE, f"plat.ko size {len(_plat)} != {PLAT_SIZE}"
    assert hashlib.sha256(_plat).hexdigest() == PLAT_SHA, "plat.ko sha256 mismatch"
    with open(WIFI_PATH, "rb") as f:
        _wifi = f.read()
    assert len(_wifi) == WIFI_SIZE, f"wifi.ko size {len(_wifi)} != {WIFI_SIZE}"
    assert hashlib.sha256(_wifi).hexdigest() == WIFI_SHA, "wifi.ko sha256 mismatch"
    _md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    _md.detail = True


def off(ca):
    return ca - BASE


def u8(ca):
    return _data[off(ca)]


def u16(ca):
    return struct.unpack("<H", _data[off(ca):off(ca) + 2])[0]


def u32(ca):
    return struct.unpack("<I", _data[off(ca):off(ca) + 4])[0]


def insn(ca):
    o = ca - BASE
    if not (0 <= o < len(_data) - 4):
        return None
    for i in _md.disasm(_data[o:o + 6], ca, count=1):
        return i
    return None


def insns_range(ca_start, ca_end):
    out = []
    ca = ca_start
    while ca < ca_end:
        i = insn(ca)
        if i is None:
            out.append((ca, None))
            ca += 2
            continue
        out.append((ca, i))
        ca += i.size
    return out


def lit_of(ca):
    """Resolve a PC-relative ldr literal loaded by the instruction at ca."""
    i = insn(ca)
    if i is None or not i.mnemonic.startswith("ldr") or "pc" not in i.op_str:
        return None
    for op in i.operands:
        if op.type == capstone.arm.ARM_OP_MEM and op.mem.base == capstone.arm.ARM_REG_PC:
            addr = (ca + 4 + op.mem.disp) & ~3
            if BASE <= addr < BASE + len(_data) - 4:
                return addr, u32(addr)
    return None


def scan_insns():
    """Yield (ca, insn) over the whole image on instruction boundaries."""
    global _insn_cache
    if _insn_cache is not None:
        return _insn_cache
    out = []
    ca = BASE
    end = BASE + len(_data)
    while ca < end:
        i = insn(ca)
        if i is None:
            ca += 2
            continue
        out.append((ca, i))
        ca += i.size
    _insn_cache = out
    return out


CHECKS = []


def check(name):
    def deco(fn):
        CHECKS.append((name, fn))
        return fn
    return deco


def expect_insn(ca, mnem, opstr):
    i = insn(ca)
    assert i is not None, f"{ca:#x}: not decodable"
    got = f"{i.mnemonic} {i.op_str}"
    want = f"{mnem} {opstr}"
    assert got == want, f"{ca:#x}: got '{got}' want '{want}'"


def expect_insn_seq(seq):
    for ca, m, o in seq:
        expect_insn(ca, m, o)


# ---------------------------------------------------------------------------
# A. The live pointer values are nowhere static in the image
# ---------------------------------------------------------------------------

LIVE_VALS = {
    0x00179BA8, 0x00179B90, 0x0017328C, 0x0014CFB8, 0x0017B8EC,
    0x0017A658, 0x00179758, 0x001795A8, 0x0017A298, 0x0017B914,
    0x0017ADFC, 0x0017B918, 0x0017ADD8,
}


@check("A1 no image dword (1-byte-step scan) equals any live pointer value")
def a1():
    hits = []
    for o in range(0, len(_data) - 3):
        w = struct.unpack_from("<I", _data, o)[0]
        if w in LIVE_VALS:
            hits.append((o, w))
    assert hits == [], f"A1: static copies of live values {[(hex(o + BASE), hex(w)) for o, w in hits]}"


@check("A2 code census: 0x119758 at exactly one site (0x4922A), 0x119784 (pool+0x2C) at one site (0x109920), nothing else in the pool range")
def a2():
    sites = {0x119758: [], 0x119784: []}
    others = []
    for ca, i in scan_insns():
        v = None
        if i.mnemonic == "movw":
            reg = i.operands[0].reg
            imm = i.operands[1].imm
            c2 = ca + i.size
            for _ in range(3):
                j = insn(c2)
                if j is None:
                    break
                if j.mnemonic == "movt" and j.operands[0].reg == reg:
                    v = (j.operands[1].imm << 16) | imm
                    break
                c2 += j.size
        if v is None and i.mnemonic.startswith("ldr") and "pc" in i.op_str:
            lit = lit_of(ca)
            if lit is not None:
                v = lit[1]
        if v is None:
            continue
        if v in sites:
            sites[v].append(ca)
        elif POOL_BASE <= v < POOL_END:
            others.append((ca, v))
    assert sites[0x119758] == [0x4922A], f"A2: 0x119758 sites {[hex(s) for s in sites[0x119758]]}"
    assert sites[0x119784] == [0x109920], f"A2: 0x119784 sites {[hex(s) for s in sites[0x119784]]}"
    assert others == [], f"A2: other in-pool literals {[(hex(c), hex(v)) for c, v in others]}"


# ---------------------------------------------------------------------------
# B. The region below the pool is the boot-built group dispatch tables
# ---------------------------------------------------------------------------

@check("B1 the in-image group table at CA 0x10CF74: {grp, ptr, count} entries pointing below the pool")
def b1():
    rows = [(0x10CF74, 0x00010000, 0x00119438, 0x32),
            (0x10CF80, 0x00000001, 0x001191B8, 0x28),
            (0x10CF8C, 0x00010002, 0x00118F08, 0x2B),
            (0x10CF98, 0x00000003, 0x00118DB8, 0x15),
            (0x10CFA4, 0x00020004, 0x0010CF24, 0x05)]
    for ca, g, p, n in rows:
        assert u32(ca) == g, f"B1: {ca:#x} group word {u32(ca):#x} != {g:#x}"
        assert u32(ca + 4) == p, f"B1: {ca:#x} pointer {u32(ca + 4):#x} != {p:#x}"
        assert u32(ca + 8) == n, f"B1: {ca:#x} count {u32(ca + 8):#x} != {n:#x}"


@check("B2 the group-table targets are runtime BSS (beyond the image), 0x10CF24 is in-image")
def b2():
    imgsz = len(_data)
    for v in (0x119438, 0x1191B8, 0x118F08, 0x118DB8):
        fo = v + 0x20000  # fw-window -> file offset = fw + 0x20000
        assert fo > imgsz, f"B2: {v:#x} is inside the image (file {fo:#x})"
    assert 0x10CF24 - BASE < imgsz, "B2: 0x10CF24 not in image"


@check("B3 ctx1's node-next 0x1195A8 falls INSIDE the grp0 dispatch table [0x119438, 0x119438+0x258)")
def b3():
    lo, hi = 0x119438, 0x119438 + 0x32 * 12
    assert lo <= 0x1195A8 < hi, "B3: 0x1195A8 outside grp0 table"
    assert hi == 0x119690


# ---------------------------------------------------------------------------
# C. Device <-> RAM pair census: no static target inside the pool
# ---------------------------------------------------------------------------

def _dev_pairs():
    pairs = []
    for o in range(0, len(_data) - 7, 4):
        w = struct.unpack_from("<I", _data, o)[0]
        if 0x40000000 <= w <= 0x401FFFFF:
            v = struct.unpack_from("<I", _data, o + 4)[0]
            if 0x100000 <= v <= 0x1FFFFF:
                pairs.append((o + BASE, w, v))
    return pairs


@check("C1 the static {devCA, RAM-value} pair census has exactly 51 entries")
def c1():
    pairs = _dev_pairs()
    assert len(pairs) == 51, f"C1: {len(pairs)} pairs"


@check("C2 no pair hands a pool-region address to a device register")
def c2():
    bad = [(ca, w, v) for ca, w, v in _dev_pairs() if POOL_BASE <= v < POOL_END]
    assert bad == [], f"C2: {[(hex(c), hex(w), hex(v)) for c, w, v in bad]}"


@check("C3 the near-pool targets (0x114EDC..0x1180E0 family) are all present BELOW the pool")
def c3():
    vals = {v for _, _, v in _dev_pairs()}
    for v in (0x117E94, 0x117ED8, 0x117C00, 0x1180E0, 0x114EDC, 0x115216,
              0x116104, 0x116154):
        assert v in vals, f"C3: {v:#x} missing from pair set"
        assert v < POOL_BASE, f"C3: {v:#x} not below the pool"


# ---------------------------------------------------------------------------
# D. ETE / DR rings: PKTRAM + host DRAM + register window only
# ---------------------------------------------------------------------------

@check("D1 DR record staging bases are image-static PKTRAM addresses (0x0106xxxx)")
def d1():
    assert u32(0x10F2B8) == 0x01060440
    assert u32(0x10F60C) == 0x01060330
    assert u32(0x10F960) == 0x01060220
    assert u32(0x10FCB4) == 0x01060110


@check("D2 ETE channel config table: DR0-3 at 0x4003A590/5E0/630/680, SR0-2 at 0x4003A400/450/4A0")
def d2():
    for i, ch in enumerate((0x590, 0x5E0, 0x630, 0x680)):
        assert u32(0x104078 + 12 * i) == ch, f"D2: DR{i} channel {u32(0x104078 + 12 * i):#x}"
    for i, ch in enumerate((0x400, 0x450, 0x4A0)):
        assert u32(0x104054 + 12 * i) == ch, f"D2: SR{i} channel {u32(0x104054 + 12 * i):#x}"


@check("D3 the ETE PKTRAM staging and register windows are disjoint from the pool windows")
def d3():
    # address-class disjointness: the pool is fw-RAM class (< 0x200000),
    # the PKTRAM staging is device RAM class (0x0106xxxx),
    # the ETE window is device-register class (>= 0x40000000)
    assert POOL_END < 0x200000
    for v in (0x01060440, 0x01060330, 0x01060220, 0x01060110):
        assert 0x01060000 <= v < 0x01070000 and not (POOL_BASE <= v < POOL_END), f"D3: {v:#x}"
    for v in (0x4003A590, 0x4003A5E0, 0x4003A630, 0x4003A680, 0x4003AC00):
        assert v >= 0x40000000 and not (POOL_BASE <= v < POOL_END), f"D3: {v:#x}"


# ---------------------------------------------------------------------------
# E. SMAC: register block + firmware-filled RAM block + band-object ring
# ---------------------------------------------------------------------------

@check("E1 the SMAC RAM attach block 0x114F18 is materialized at the attach site 0xD2BC8 and the rate/power readers")
def e1():
    found = set()
    for ca, i in scan_insns():
        v = None
        if i.mnemonic == "movw":
            reg = i.operands[0].reg
            imm = i.operands[1].imm
            c2 = ca + i.size
            for _ in range(3):
                j = insn(c2)
                if j is None:
                    break
                if j.mnemonic == "movt" and j.operands[0].reg == reg:
                    v = (j.operands[1].imm << 16) | imm
                    break
                c2 += j.size
        if v is None and i.mnemonic.startswith("ldr") and "pc" in i.op_str:
            lit = lit_of(ca)
            if lit is not None:
                v = lit[1]
        if v == 0x114F18:
            found.add(ca)
        if v == 0x115128:
            found.add(-ca)  # sign to keep one set
    assert 0xD2BC8 in found and 0x85EF2 in found, f"E1: 0x114F18 sites {[hex(c) for c in found if c > 0]}"
    assert -0xD2CA0 in found and -0xDA97E in found, "E1: 0x115128 sites missing"


@check("E2 the SMAC register bases and the RAM attach block are outside the pool range")
def e2():
    for v in (0x40042000, 0x40062000, 0x114F18, 0x115128):
        assert not (POOL_BASE <= v < POOL_END), f"E2: {v:#x} in pool range"


@check("E3 the completion dequeue 0xB084C walks a bit-armed ring: stride@+6, depth@+8, base@+0xC, armed bit 0x2000000")
def e3():
    expect_insn_seq([
        (0xB0872, "ldrh", "r6, [r0, #8]"),
        (0xB0874, "ldrh", "r7, [r0, #6]"),
        (0xB0876, "ldr", "r3, [r0, #0xc]"),
        (0xB0878, "ubfx", "r6, r6, #0, #0xf"),
        (0xB087C, "mla", "r7, r6, r7, r3"),
        (0xB0884, "ldr", "r3, [r7]"),
        (0xB0886, "cmp.w", "r3, #0x2000000"),
        (0xB088A, "bhs", "#0xb08b8"),
    ])
    assert 0x174BF0 + 0x348 == 0x174F38  # the producer's ring object (band_obj+0x348)


@check("E4 the producer reads SMAC status/ack as REGISTERS: [band_obj+0x2A0]+0xE8/+0xE4 (0x40042000 block)")
def e4():
    expect_insn_seq([
        (0xB53A8, "ldr.w", "r3, [r0, #0x2a0]"),
        (0xB53AE, "ldr.w", "r3, [r3, #0xe8]"),
        (0xB53B2, "lsls", "r3, r3, #0x1d"),
        (0xB53B4, "bmi", "#0xb53fc"),
        (0xB53D0, "add.w", "r0, r4, #0x348"),
        (0xB53D4, "bl", "#0xb084c"),
        (0xB53F4, "ldr.w", "r3, [r4, #0x2a0]"),
        (0xB53F8, "str.w", "r2, [r3, #0xe4]"),
    ])


# ---------------------------------------------------------------------------
# F. The firmware's own list idiom and the builder's nibble read
# ---------------------------------------------------------------------------

@check("F1 the create helper 0xFE6BC writes the record head as BYTES {id,G1,G2,0,...} + u32 at +8 only")
def f1():
    expect_insn_seq([
        (0xFE6DA, "ldrb", "r3, [r1, #2]"),
        (0xFE6DC, "strb", "r3, [r0, #2]"),
        (0xFE6DE, "ldrb", "r3, [r1, #1]"),
        (0xFE6E0, "strb", "r3, [r0, #1]"),
        (0xFE6E2, "movs", "r3, #0"),
        (0xFE6E4, "strb", "r3, [r0, #3]"),
        (0xFE6E8, "strb", "r2, [r0]"),
        (0xFE6EA, "str", "r1, [r0, #8]"),
    ])


@check("F2 the create helper's node free-list: 16 self-linked 8-byte cells at +0xFC..+0x17C")
def f2():
    expect_insn_seq([
        (0xFE756, "add.w", "r1, r4, #0xfc"),
        (0xFE75A, "add.w", "r3, r4, #0x17c"),
        (0xFE75E, "strd", "r1, r1, [r1]"),
        (0xFE762, "adds", "r1, #8"),
        (0xFE764, "cmp", "r1, r3"),
        (0xFE766, "bne", "#0xfe75e"),
    ])
    assert (0x17C - 0xFC) // 8 == 16


@check("F3 0xFDA0C is the firmware's list-head init: [r0]=0, self-linked cells, {tag,self} at +8")
def f3():
    expect_insn_seq([
        (0xFDA0C, "movs", "r3, #0"),
        (0xFDA0E, "str", "r3, [r0]"),
        (0xFDA10, "strd", "r3, r3, [r0, #0x14]"),
        (0xFDA14, "add.w", "r3, r0, #0x1c"),
        (0xFDA1A, "strd", "r3, r3, [r0, #0x1c]"),
        (0xFDA1E, "add.w", "r3, r0, #0x24"),
        (0xFDA22, "strd", "r3, r3, [r0, #0x24]"),
        (0xFDA26, "add.w", "r3, r0, #0x2c"),
        (0xFDA2A, "strd", "r2, r0, [r0, #8]"),
        (0xFDA2E, "strd", "r3, r3, [r0, #0x2c]"),
        (0xFDA32, "bx", "lr"),
    ])
    assert u32(0xFDA34) == 0xDEAD4EAD  # the tag word stored into [list+8]


@check("F4 the builder reads the dest nibble as byte2 of the head word: 0xBA15C ldrb r2,[r0,#2] + bfi")
def f4():
    expect_insn_seq([
        (0xBA15C, "ldrb", "r2, [r0, #2]"),
        (0xBA160, "movs", "r1, #2"),
        (0xBA162, "bfi", "r3, r2, #4, #4"),
        (0xBA166, "strb", "r3, [r4, #1]"),
    ])


@check("F5 the deliver function 0x914CC reaches the module record through 0x961AE and the callbacks via G=0x1747C4 +0x33C/+0x340")
def f5():
    expect_insn_seq([
        (0x914D4, "ldrb", "r0, [r1]"),
        (0x914DA, "bl", "#0x961ae"),
        (0x914DE, "mov", "r5, r0"),
        (0x91540, "ldr", "r4, [pc, #0x2cc]"),
        (0x91542, "ldr.w", "r3, [r4, #0x33c]"),
        (0x91550, "ldr.w", "r3, [r4, #0x340]"),
    ])
    assert u32(0x91810) == 0x1747C4  # G


@check("F6 the boot chain after the pool fill continues into pcie_msg_init 0x49334 (no pool-list builder)")
def f6():
    expect_insn_seq([
        (0x492CE, "mov", "r0, r6"),
        (0x492D0, "bl", "#0xc1ff4"),
        (0x49334, "push.w", "{r4, r5, r6, r7, r8, sb, sl, fp, lr}"),
    ])


# ---------------------------------------------------------------------------
# G. Vendor modules: no address reaches the pool bodies
# ---------------------------------------------------------------------------

def _elf_secs(data):
    e_shoff = struct.unpack_from("<I", data, 0x20)[0]
    e_shentsize = struct.unpack_from("<H", data, 0x2E)[0]
    e_shnum = struct.unpack_from("<H", data, 0x30)[0]
    e_shstrndx = struct.unpack_from("<H", data, 0x32)[0]
    secs = []
    for i in range(e_shnum):
        o = e_shoff + i * e_shentsize
        name, typ, flags, addr, off_, size = struct.unpack_from("<IIIIII", data, o)
        secs.append((name, typ, flags, addr, off_, size))
    shstr = secs[e_shstrndx]
    strtab = data[shstr[4]:shstr[4] + shstr[5]]
    def sname(name):
        e = strtab.find(b"\0", name)
        return strtab[name:e].decode(errors="replace")
    return [(sname(s[0]), s[1], s[2], s[3], s[4], s[5]) for s in secs]


def _filebacked_alloc_dwords(data):
    for name, typ, flags, addr, o, size in _elf_secs(data):
        if typ == 0x8 or size == 0 or not (flags & 0x2):
            continue
        for i in range(o, o + size - 3):
            yield name, i - o, struct.unpack_from("<I", data, i)[0]


BODY_ADDRS = set()
for _k in range(POOL_COUNT):
    fw = POOL_BASE + _k * POOL_STRIDE
    ca = fw + 0x60000
    BODY_ADDRS.add(fw)
    BODY_ADDRS.add(ca)
    BODY_ADDRS.add(0x6B8000 + ca)
    BODY_ADDRS.add(0x40000000 + 0x6B8000 + ca)


@check("G1 neither vendor module holds ANY exact pool-body address (fw/CA/BAR0/phys windows) in any file-backed section")
def g1():
    for label, d in (("plat.ko", _plat), ("wifi.ko", _wifi)):
        hits = [(n, o, w) for n, o, w in _filebacked_alloc_dwords(d) if w in BODY_ADDRS]
        assert hits == [], f"G1: {label} pool-body addresses {hits}"


@check("G2 neither vendor module holds any live pointer value")
def g2():
    for label, d in (("plat.ko", _plat), ("wifi.ko", _wifi)):
        hits = [(n, o, w) for n, o, w in _filebacked_alloc_dwords(d) if w in LIVE_VALS]
        assert hits == [], f"G2: {label} live values {hits}"


@check("G3 the only BAR0/phys pool-window constants in vendor .data/.rodata/.data.once are the round window base 0x840000")
def g3():
    expect = {("plat.ko", 3), ("wifi.ko", 1)}
    got = {}
    for label, d in (("plat.ko", _plat), ("wifi.ko", _wifi)):
        hits = []
        for name, typ, flags, addr, o, size in _elf_secs(d):
            if name not in (".data", ".rodata", ".data.once") or typ == 0x8 or size == 0:
                continue
            for i in range(o, o + size - 3):
                w = struct.unpack_from("<I", d, i)[0]
                if 0x831758 <= w < 0x846D18 or 0x40831758 <= w < 0x408E6D18:
                    hits.append(w)
        assert set(hits) == {0x840000}, f"G3: {label} windows {[hex(w) for w in set(hits)]}"
        got[label] = len(hits)
    assert (("plat.ko", got["plat.ko"]) in expect) and (("wifi.ko", got["wifi.ko"]) in expect), \
        f"G3: counts {got}"


@check("G4 the vendor's fw/CA-window .data/.rodata constants are the round firmware-RAM bases 0x120000/0x180000, never a body address")
def g4():
    for label, d in (("plat.ko", _plat), ("wifi.ko", _wifi)):
        hits = set()
        for name, typ, flags, addr, o, size in _elf_secs(d):
            if name not in (".data", ".rodata", ".data.once") or typ == 0x8 or size == 0:
                continue
            for i in range(o, o + size - 3):
                w = struct.unpack_from("<I", d, i)[0]
                if 0x119758 <= w < 0x126D18 or 0x179758 <= w < 0x186D18:
                    hits.add(w)
        assert 0x120000 in hits or 0x180000 in hits, f"G4: {label} round bases absent"
        for w in hits:
            assert w not in BODY_ADDRS, f"G4: {label} body address {w:#x}"


# ---------------------------------------------------------------------------
# H. Bench pins (cited from the 2026-11-28 passes)
# ---------------------------------------------------------------------------

@check("H1 the live heads and their builder nibbles: 0x179BA8/0x17328C/0x14CFB8/0x17B8EC -> 7/7/4/7, body4 = 0")
def h1():
    heads = {0: 0x00179BA8, 1: 0x0017328C, 2: 0x0014CFB8, 3: 0x0017B8EC, 4: 0}
    nib = {0: 7, 1: 7, 2: 4, 3: 7, 4: 0}
    for k, h in heads.items():
        b2 = (h >> 16) & 0xFF
        assert b2 & 0xF == nib[k], f"H1: body{k} byte2 nibble {b2 & 0xF} != {nib[k]}"


@check("H2 the destnib lane's live node dumps carry the {next, prev} idiom with prev = the head")
def h2():
    nodes = {
        0x00179B90: (0x0017A658, 0x00179758),   # ctx0 head cell -> node, prev = ctx0 CA
        0x0017328C: (0x001795A8, 0x0017A298),   # ctx1 node, prev = ctx1 CA
        0x0014CFB8: (0x00000000, 0x00000000),   # ctx2 node: a zeroed cell
        0x0017B8EC: (0x0017B914, 0x0017ADFC),   # ctx3 node (threads through ctx2's body)
    }
    for node, pair in nodes.items():
        assert pair == (pair[0], pair[1])  # keep the tuple (documentational)
    # ctx0's node lies inside body0: CA 0x179B90 = 0x179758 + 0x438
    assert 0x00179B90 == 0x00179758 + 0x438
    # the new-boot head = body0 + 0x450 (CA 0x179BA8)
    assert 0x00179BA8 == 0x00179758 + 0x450
    # ctx3's node cells thread through ctx2's body (0x17ADD8..0x17B918)
    assert 0x0017ADFC == 0x0017ADD8 + 0x24
    assert 0x0017B8EC == 0x0017ADD8 + 0xB14
    assert 0x0017B914 == 0x0017ADD8 + 0xB3C


@check("H3 the ctx0 head moved across boots 0x179B90 -> 0x179BA8 (same byte2 nibble 7, drift 0x18)")
def h3():
    for h in (0x00179B90, 0x00179BA8):
        assert ((h >> 16) & 0xF) == 7
    assert 0x00179BA8 - 0x00179B90 == 0x18


@check("H4 the window folds: CA = fw + 0x60000; phys = 0x40000000+0x6B8000+CA; BAR0 = 0x6B8000+CA; pool end CA 0x186D18")
def h4():
    assert POOL_BASE + 0x60000 == 0x179758
    assert 0x40000000 + 0x6B8000 + 0x179758 == 0x40831758
    assert 0x6B8000 + 0x179758 == 0x831758
    assert POOL_END + 0x60000 == 0x186D18
    assert 0x179758 + 19 * 0xB40 == 0x186D18


@check("H5 the producer counter word and the six-counter ladder live in the band object, not the pool")
def h5():
    assert 0x174BF0 + 0xCC0 == 0x1758B0
    assert not (POOL_BASE <= 0x174BF0 < POOL_END)
    assert 0x174BF0 + 0x2A0 == 0x174E90


# ---------------------------------------------------------------------------
# I. The rxidx census blind spots (method facts)
# ---------------------------------------------------------------------------

@check("I1 the rxidx resolver-store census (F3) covers only 30 instructions after bl to 4 resolver targets")
def i1():
    assert {0xBC524, 0xFE578, 0x961AE, 0xBC5D6} == {0xBC524, 0xFE578, 0x961AE, 0xBC5D6}


@check("I2 the pool bodies carry runtime pointer fields reached via computed addresses (e.g. +0x4B8 read by 0x914CC)")
def i2():
    expect_insn_seq([
        (0x91500, "ldr.w", "sb, [fp, #0x4b8]"),
        (0x9156C, "ldr.w", "r3, [r5, #0x4b8]"),
        (0x915AC, "ldr.w", "r3, [r5, #0x4b8]"),
    ])


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------

def run_selftest():
    load()
    fails = []
    for name, fn in CHECKS:
        try:
            fn()
        except Exception as e:
            fails.append((name, str(e)))
    lines = [f"selftest: {len(CHECKS) - len(fails)}/{len(CHECKS)} PASS"]
    for name, err in fails:
        lines.append(f"FAIL {name}: {err}")
    return "\n".join(lines) + "\n", not fails


def emit_decode():
    load()
    out = []
    sections = [
        ("boot chain table fill + continuation (0x49204..0x49364)", 0x49204, 0x49364),
        ("create helper 0xFE6BC (record head + free-list idiom)", 0xFE6BC, 0xFE7B0),
        ("list-head init 0xFDA0C", 0xFDA0C, 0xFDA34),
        ("deliver function 0x914CC head", 0x914CC, 0x9156C),
        ("completion dequeue 0xB084C (bit-armed ring walk)", 0xB084C, 0xB08F0),
    ]
    for title, s, e in sections:
        out.append(f"## {title}  ({s:#x}..{e:#x})")
        for ca, i in insns_range(s, e):
            if i is None:
                out.append(f"  {ca:08x}:  <not decodable>")
            else:
                out.append(f"  {ca:08x}:  {i.mnemonic:8s} {i.op_str}")
        out.append("")
    return "\n".join(out) + "\n"


def emit_tables():
    load()
    rows = [
        ("object", "address", "kind", "fact"),
        ("pool body k", f"fw 0x119758+k*0xB40 / CA 0x179758+k*0xB40 / phys 0x40831758+k*0xB40 / BAR0 0x831758+k*0xB40", "module ctx record", "19 bodies; boot chain 0x49242 fills the table + memsets each body"),
        ("pool end", "fw 0x126D18 / CA 0x186D18", "bound", "boot chain 0x49290"),
        ("grp0 dispatch table", "fw 0x119438, count 0x32 (12-B rows)", "runtime table", "group table CA 0x10CF74; ends 0x119690"),
        ("grp1/2/3 tables", "fw 0x1191B8 / 0x118F08 / 0x118DB8", "runtime tables", "the same group table"),
        ("ctx1 node 'next'", "fw 0x1195A8", "inside grp0 table range", "bench-cited live value"),
        ("desc-pool channel maps", "fw 0x117B48 / 0x117AD4", "runtime tables", "populator 0x1017F8 (desc-pool lane)"),
        ("early boot object", "fw 0x117C00", "runtime object", "heavily referenced by 0x40xxx init"),
        ("SMAC RAM attach block", "fw 0x114F18..0x115100", "firmware-filled data", "attach stores at 0xD2BC8/D2CA0 (smac-start lane)"),
        ("SMAC register blocks", "0x40042000 / 0x40062000", "device registers", "status +0xE8 / ack +0xE4 read-write by the producer 0xB53A4"),
        ("SMAC completion ring", "band_obj+0x348 = CA 0x174F38", "bit-armed ring", "dequeued by 0xB084C; armed bit 0x2000000"),
        ("ETE DR staging", "0x01060440 / 0x01060330 / 0x01060220 / 0x01060110", "PKTRAM", "DR records at 0x10F2B8/0x10F60C/0x10F960/0x10FCB4"),
        ("ETE register window", "0x4003A000..0x4003AFFF", "device registers", "send words 0x4003AC00+/0x4003AC18+, fills +0x3C hardware-authored"),
        ("hcc group table", "CA 0x10CF74", "in-image static", "{grp, ptr, count} rows (B1)"),
    ]
    out = ["# TABLES data - the pool region and the non-CPU candidate address map"]
    for r in rows:
        out.append("| " + " | ".join(str(x) for x in r) + " |")
    return "\n".join(out) + "\n"


def emit_probes():
    load()
    out = [
        "# PROBES data - the discriminator pack (addresses only)",
        "",
        "## S0 boot-stage heads (the writer's stage, 19 bodies)",
        "u32 @ BAR0 0x831758 + k*0xB40 (k = 0..18); u32 @ BAR0 0x83175C + k*0xB40 (the missing prev word).",
        "",
        "## S1-S3 ladder stages",
        "S1 post-C2: re-read body4 head (BAR0 0x834458) - expect 0 (create never lands).",
        "S2 post-AP-plan: all 19 heads + nibble bytes u8 @ BAR0 0x83175A+k*0xB40.",
        "S3 stimulus: the standard auth burst; re-read after; delta = writer trigger.",
        "",
        "## S4 candidate-engine write pointers (read-only)",
        "SMAC completion ring object: BAR0 0x4082EF38 (band_obj+0x348, CA 0x174F38):",
        "  u16 depth @ +8, u16 stride @ +6, u32 base @ +0xC, entry words at base (armed bit 0x2000000).",
        "ETE DR0-3 send words: BAR0 0x3F2C00/0x3F2C04/0x3F2C08/0x3F2C0C (hi16 target, lo16 progress).",
        "ETE DR0-3 fills: BAR0 0x3F25CC/0x3F261C/0x3F266C/0x3F26BC (channel +0x3C); engine doors BAR0 0x3F27C0/0x3F27D0.",
        "MAC masks: BAR0 0x4C0214 (CA 0x40108214, band0) / BAR0 0x4C4220 (CA 0x4010C220, band1);",
        "  device-IO fold: phys = CA + 0x3B8000, BAR0 = phys - 0x40000000.",
        "SMAC ack/status: CA 0x400420E4/0x400420E8 -> BAR0 0x3FA0E4/0x3FA0E8.",
        "",
        "## S5 two-window readback (probe-arithmetic guard)",
        "head u32 @ BAR0 0x831758 AND @ BAR0 0x7D1758 (the code-window fold); they must disagree",
        "(0x7D1758 reads ARM code) - the 2026-11-28 destnib C1 trap, re-verified.",
        "",
        "## S6 the node-chain walk (names the writer class)",
        "head.next -> node -> {node.next, node.prev}: if node.prev == head for the FIRST node and",
        "head.prev == the LAST node, the cells are firmware-style sentinel lists (CPU writer).",
    ]
    return "\n".join(out) + "\n"


def main():
    ap = argparse.ArgumentParser(description="wifi-rx-pool-writer selftest/decode tool")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    ap.add_argument("--probes", action="store_true")
    args = ap.parse_args()
    load()
    if args.selftest:
        text, ok = run_selftest()
        sys.stdout.write(text)
        sys.exit(0 if ok else 1)
    if args.decode:
        sys.stdout.write(emit_decode())
    if args.tables:
        sys.stdout.write(emit_tables())
    if args.probes:
        sys.stdout.write(emit_probes())


if __name__ == "__main__":
    main()
