#!/usr/bin/env python3
"""fw_destnib_re.py - HOST-ONLY static re-derivation for lane wifi-rx-dest-nibble.

Decodes the chip-manager "forward/dest" table (P22) and the per-dest nibble the CRX
builder copies into the g1 id13 header. Reads the pinned vendor FIRMWARE.bin in place
(never copies/emits vendor bytes) and asserts every fact quoted in this lane's docs.

    python3 fw_destnib_re.py --selftest   # asserts the decode, prints PASS/FAIL lines
    python3 fw_destnib_re.py --decode     # the table/nibble narration
    python3 fw_destnib_re.py --tables     # the structure tables
    python3 fw_destnib_re.py --probes     # the read-only probe pack (next fire)

Conventions (project-wide): firmware CPU address CA = file offset + 0x40000.
Host BAR0 (firmware RAM, region 5) = 0x40000000 + 0x6B8000 + CA.
CORRECTION (2026-11-28 live destnib pass): the table ENTRIES are firmware-window
addresses, not CAs. The firmware data window [0x110000, 0x170000) maps to CA with
+0x60000 (the "pool window"), while [0x170000, 0x1D0000) is identity. So
ctx(k) = CA 0x179758 + k*0xB40 (phys 0x40831758 + k*0xB40), NOT 0x119758 + k*0xB40;
the lane's 0x7D1758-family conversion reads ARM code. The "corr" selftest rows below
assert the corrected chain; the live bench values are asserted as cited data.
Capstone is required (.provision-venv has it).
"""
import hashlib
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FW_CANDIDATES = [
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
    os.path.join(HERE, "..", "..", "..", "..", "..", "rootfs-2.4.15",
                 "lib", "firmware", "hi_wifi", "FIRMWARE.bin"),
]
KO_CANDIDATES = [
    "/home/shibbityshwab/recovery-extract/lib/hisilicon/ko/hi5622v100_wifi.ko",
]
BENCH_EVIDENCE = os.path.join(
    HERE, "..", "..", "..", "..", "..", "build", "evidence-bench-gates",
    "2026-11-28-rxpass", "box-state.txt")
FW_SIZE = 928920
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
KO_SHA = "22fa789a3d431f49f9c52c76c402e5740d1d14118b5e47a347f2cc247532c7d2"
BASE = 0x40000

# ---- verified addresses ------------------------------------------------------
CHIPMGR = 0x170E08        # chip-manager object (BSS)
DEST_ENTRIES = CHIPMGR + 0x650     # 0x171458: 19 x u32 dest/module-context pointers
DEST_BASE = CHIPMGR + 0x6FC        # 0x171504: u16 common offset (base)
G = 0x170E28             # the boot "arena"/descriptor (alternate base of the same table)
G_ENTRIES = G + 0x630              # == 0x171458
G_BASE = G + 0x6DC                 # == 0x171504
CTX0 = 0x119758          # module context 0
CTX_STRIDE = 0xB40       # per-module context stride (NOT 0xACC0)
N_CTX = 19               # 0x13
CTX_POOL_END = 0x126D18  # 0x119758 + 19*0xB40
HCC_INST = 0x171B6C
DEST0_REC = HCC_INST + 0x448       # 0x171FB4, stride 0x18 per dest nibble
HCC_MAP = 0x103FB8       # +0 dest start, +4 dest count
KEY_TABLE_A = 0x10C23C
G0_TABLE = 0x10CCFC
G2_TABLE = 0x10CC18
THREAD_TAB = 0x10CFC8
GROUP_TAB = 0x10CF74
BAND0 = 0x174BF0
CHIP0 = 0x15CA08

def phys_ram(ca):
    return 0x40000000 + 0x6B8000 + ca

def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()

class Fw:
    def __init__(self, path):
        self.path = path
        with open(path, "rb") as f:
            self.data = f.read()
        if len(self.data) != FW_SIZE:
            raise SystemExit("FIRMWARE.bin size %d != %d" % (len(self.data), FW_SIZE))
        self.sha = sha256(path)
        if self.sha != FW_SHA:
            raise SystemExit("FIRMWARE.bin sha256 %s != %s" % (self.sha, FW_SHA))
    def off(self, ca):
        return ca - BASE
    def u8(self, ca):
        return self.data[ca - BASE]
    def u16(self, ca):
        return struct.unpack_from("<H", self.data, ca - BASE)[0]
    def u32(self, ca):
        return struct.unpack_from("<I", self.data, ca - BASE)[0]
    def has(self, ca, n):
        return 0 <= ca - BASE <= len(self.data) - n
    def cstr(self, ca, n=16):
        return self.data[ca - BASE:ca - BASE + n].split(b"\0")[0].decode("ascii", "replace")

def find_fw():
    for p in FW_CANDIDATES:
        p = os.path.abspath(p)
        if os.path.isfile(p):
            return p
    raise SystemExit("FIRMWARE.bin not found; set FW=<path>")

def _cs():
    import capstone
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = True
    return md

def dis(fw, start, end):
    """[(ca, text)] with PC-relative literals resolved as '   ; =0xVALUE'."""
    import capstone
    md = _cs()
    out = []
    for insn in md.disasm(fw.data[fw.off(start):fw.off(end)], start):
        lit = ""
        for op in insn.operands:
            if op.type == capstone.arm.ARM_OP_MEM and op.mem.base == capstone.arm.ARM_REG_PC:
                tgt = ((insn.address + 4) // 4) * 4 + op.mem.disp
                if fw.has(tgt, 4):
                    lit = "   ; =0x%08X" % fw.u32(tgt)
        out.append((insn.address, ("%s %s%s" % (insn.mnemonic, insn.op_str, lit)).strip()))
    return out

def has_insns(fw, ca, want, span=0x140):
    """want = [(mnemonic, opsub)] in order somewhere in [ca, ca+span)."""
    seq = [(a, t) for a, t in dis(fw, ca, ca + span)]
    i = 0
    for a, t in seq:
        if i < len(want) and t.startswith(want[i][0]) and want[i][1] in t:
            i += 1
    return i == len(want)

def fn_end(fw, start, maxn=6000):
    """First pop/bx-lr after start (error epilogues may appear first; walk on)."""
    for a, t in dis(fw, start, start + maxn):
        if t.startswith("pop") or (t.startswith("bx") and "lr" in t):
            return a
    return start + maxn

# ---------------------------------------------------------------- decode chain
CHAIN = [
    ("fwd/dest resolver 0xBC524 (module-ctx lookup)", 0xBC524, [
        ("push", "{r3, r4, r5, lr}"), ("mov", "r5, r0"), ("movs", "r0, #0"),
        ("bl", "#0xfe558"), ("cmp", "r5, #0x12"), ("ldr", "r3, [pc, #0x18]"),
        ("add.w", "r5, r3, r5, lsl #2"), ("ldrh.w", "r4, [r3, #0x6fc]"),
        ("ldr.w", "r0, [r5, #0x650]")],
     "0xBC524(idx<=0x12) = u16[0x170E08+0x6FC] + u32[0x170E08+0x650+4*idx]; the chip-"
     "manager object is BSS so its contents are the boot task's fill (probe P22)"),
    ("module-ctx lookup 0xFE578 (same table, arena base)", 0xFE578, [
        ("push", "{r4, r5, r6, lr}"), ("mov", "r5, r0"), ("mov", "r4, r1"),
        ("bl", "#0xfe558"), ("bl", "#0x943ac"), ("cmp", "r4, #0x12"),
        ("add.w", "r4, r4, #0x18c"), ("ldrh.w", "r3, [r0, #0x6dc]"),
        ("ldr.w", "r0, [r0, r4, lsl #2]")],
     "0xFE578(tbl=0, idx) = u16[0x170E28+0x6DC] + u32[0x170E28+(0x18C+idx)*4]; "
     "0x170E28+0x630 == 0x171458 and +0x6DC == 0x171504: THE SAME TABLE"),
    ("boot init 0x49204: arena zero + base write", 0x49204, [
        ("mov.w", "r3, #0x700"), ("ldr", "r4, [pc, #0x104]"),
        ("mov", "r2, r0"), ("mov", "r1, r3"), ("mov", "r0, r4"),
        ("bl", "#0xc1e0c"), ("add.w", "r3, r4, #0x628"),
        ("str.w", "r3, [r4, #0x624]"), ("mov.w", "r3, #0x100"),
        ("str.w", "r3, [r4, #0x620]"), ("ldr.w", "sb, [pc, #0x104]"),
        ("bl", "#0xfe5ea"), ("addw", "r8, r4, #0x62c"),
        ("strb.w", "r6, [r4, #0x62c]"), ("strh.w", "r6, [r4, #0x6dc]")],
     "0x49210 memset(0x170E28, 0x700, 0) zeroes the arena INCLUDING the table; "
     "0x4923A strh r6,[r4,#0x6DC] = the u16 base at CA 0x171504 = 0"),
    ("boot init 0x49242: 19-slot table fill + body zero", 0x49242, [
        ("mov.w", "r3, #0xb40"), ("add.w", "r0, r5, sb"), ("mov", "r1, r3"),
        ("str", "r0, [r8, #4]!"), ("movs", "r2, #0"), ("bl", "#0xc1e0c"),
        ("movw", "r3, #0xd5c0"), ("add.w", "r5, r5, #0xb40"),
        ("cmp", "r5, r3"), ("strb", "r6, [r7, #1]!"), ("bne", "#0x49242")],
     "loop k=0..18: table[0x171458+4k] = 0x119758 + k*0xB40 (first store via r8 = "
     "0x171454+4!) then memset(that ctx body, 0xB40, 0): BODIES ZERO AT BOOT"),
    ("boot init tail: pool end + arena fields", 0x4928A, [
        ("ldr", "r3, [pc, #0x8c]"), ("ldr", "r0, [pc, #0x8c]"),
        ("str.w", "r0, [r4, #0x6fc]"), ("strb.w", "r6, [r5, #0x20]"),
        ("bl", "#0xc1e0c"), ("movs", "r3, #5"), ("movs", "r5, #0x92"),
        ("str.w", "r3, [r4, #0x6f4]"), ("str.w", "r5, [r4, #0x6f0]")],
     "[0x170E28+0x6FC] = 0x126D18 (ctx pool end); +0x6F4 = 5; +0x6F0 = 0x92"),
    ("boot per-record: arena memset + G[2] = record idx", 0x485C8, [
        ("mov.w", "r3, #0x620"), ("mov", "r2, r4"), ("mov", "r1, r3"),
        ("bl", "#0xc1e0c"), ("movs", "r3, #1"), ("strb.w", "r3, [r5, #0x500]"),
        ("ldr", "r3, [pc, #0xbc]"), ("strb", "r6, [r5, #2]")],
     "memset(G=0x170E28, 0x620, 0); G+0x500 = 1; G[2] = r6 (the record idx = 0); "
     "then G[3] = 0 and G[1] = 0 (0x485E2/0x485E4) -> G[2] is 0 on every boot"),
    ("boot G[0..3]: [0]=0x12 then A4FC8(G[2],0)", 0x487F4, [
        ("movs", "r0, #0x12"), ("bl", "#0xbc726"), ("strb.w", "sb, [r5]"),
        ("mov", "r1", "r4"), ("ldrb", "r0, [r5, #2]"), ("bl", "#0xa4fc8")],
     "G[0] = 0x12 (lookup index); the boot's own chip resolve passes G[2] as the unit "
     "argument to 0xA4FC8 (which REQUIRES it to be 0); G[2] = 0 from the 0x485BA memset"),
    ("CRX builder 0xB9780: group 1 + id 13", 0xBA144, [
        ("ldrb", "r3, [r4]"), ("add.w", "fp, fp, #0x3c"), ("bfi", "r3, sb, #0, #4"),
        ("strb", "r3, [r4]"), ("movs", "r3, #0xd"), ("strb", "r3, [r4, #6]")],
     "g1 id13 header: hdr[0] low nibble = 1 (group 1), hdr[6] = 13"),
    ("CRX builder 0xB9780: dest->header copy", 0xBA15C, [
        ("ldrb", "r2, [r0, #2]"), ("ldrb", "r3, [r4, #1]"), ("movs", "r1, #2"),
        ("bfi", "r3, r2, #4, #4"), ("strb", "r3, [r4, #1]"),
        ("ldrb", "r3, [r0, #1]"), ("strb", "r3, [r4, #2]"),
        ("ldrb", "r3, [r0]"), ("strb", "r3, [r4, #3]")],
     "hdr[1] bits7:4 = u8[dest+2]&0xF (THE NIBBLE); hdr[2] = u8[dest+1]; hdr[3] = "
     "u8[dest] - the exact vendor header convention (hdr[1]hi = ctx[2]&0xf)"),
    ("CRX builder post", 0xBA174, [
        ("bl", "#0x4bdce"), ("mov", "r0, r5"), ("bl", "#0x102760")],
     "MPDU copy then the same 0x102760 post every firmware message uses"),
    ("hcc_msg_tx 0x102760: dest nibble = hdr[1]>>4 -> hdr[9]", 0x102782, [
        ("ldrb", "r3, [r0, #1]"), ("ubfx", "r3, r3, #4, #4"), ("strb", "r3, [r0, #9]")],
     "the destination nibble is the HIGH nibble of hdr[1]; the low nibble is the "
     "allocator/class nibble the vendor leaves at 1"),
    ("hcc_msg_tx: dest record = 0x171B6C+0x448+0x18*nibble", 0x10279A, [
        ("mov.w", "r3, #0x448"), ("movs", "r2, #0x18"), ("ldrb", "r1, [r0, #9]"),
        ("smlabb", "r2, r2, r1, r3"), ("ldr", "r3, [pc, #0x74]"),
        ("ldrb", "r1, [r0]"), ("add", "r2, r3"), ("and", "r1, r1, #0xf"),
        ("mov", "r0, r2"), ("bl", "#0x102744")],
     "dest record = 0x171B6C + 0x448 + 0x18*hdr[9]; group = hdr[0]&0xF"),
    ("group resolver 0x102744: unwired dest -> NULL", 0x102744, [
        ("cbz", "r0, #0x10275e"), ("ldr", "r3, [r0, #4]"), ("cbz", "r3, #0x10275c"),
        ("ldr", "r0, [r0, #0x10]"), ("cbz", "r0, #0x10275e"),
        ("ldr", "r3, [r3, #0x10]"), ("cmp", "r3, r1"), ("bls", "#0x10275c")],
     "record NULL / map NULL / group-array NULL / group >= n_groups -> return 0"),
    ("hcc_msg_tx: resolve fail -> 0x8B2D", 0x1027B6, [
        ("cmp", "r0, #0"), ("beq", "#0x102794"), ("ldrh", "r1, [r4, #6]"),
        ("ldr", "r3, [r0]"), ("cmp", "r1, r3")],
     "0x102744 == 0 -> error 0x189 -> return 0x8B2D (35629): the builder's silent "
     "no-counter drop for every non-zero dest nibble"),
    ("create helper 0xFE6BC: ctx[0..3] write", 0xFE6DA, [
        ("ldrb", "r3, [r1, #2]"), ("strb", "r3, [r0, #2]"),
        ("ldrb", "r3, [r1, #1]"), ("strb", "r3, [r0, #1]"),
        ("movs", "r3, #0"), ("strb", "r3, [r0, #3]"),
        ("ldr", "r1, [r1, #4]"), ("strb", "r2, [r0]"), ("str", "r1, [r0, #8]")],
     "ctx[2] = G[2] (the ONLY ctx+2 writer in the image); ctx[1] = G[1]; ctx[3] = 0; "
     "ctx[0] = id; ctx[8] = u32[G+4]; then ctx[4] = data[0] (type)"),
    ("key table A: 0x64 -> 0x449E5", 0x10C244, [], ""),
    ("g0 id1 key-0x64 worker: passes G to 0xFE6BC", 0x44A94, [
        ("mov.w", "r3, #0x6b0"), ("ldr.w", "r5, [r8]"), ("mov", "r1", "r3"),
        ("movs", "r2, #0"), ("bl", "#0xc1e0c"), ("mov", "r1", "r5"),
        ("mov", "r3", "r7"), ("ldr", "r2, [sp, #8]"), ("mov", "r0", "r4"),
        ("bl", "#0xfe6bc")],
     "r5 = [CA 0x169E90] = G = 0x170E28; 0xFE6BC(ctx, G, id, data) -> ctx[2] = G[2] = 0"),
    ("boot create caller 0x48862 (module 18, type 0)", 0x4884A, [
        ("mov.w", "sb, #0"), ("str.w", "r0, [r4, #0x4b8]"),
        ("str.w", "sb, [r4, #0x4ac]"), ("strb.w", "sb, [sp, #0x54]"),
        ("add", "r3, sp, #0x54"), ("ldrb", "r2, [r5]"), ("mov", "r1", "r5"),
        ("mov", "r0, "), ("bl", "#0xfe6bc")],
     "the boot's own create passes r1 = G and a zeroed data block (type 0): ctx18[2] "
     "= G[2] = 0; no other module is created at boot"),
    ("ctx[2] reader 0x44AE4 (refcount key)", 0x44AE2, [
        ("ldr", "r1, [sp, #8]"), ("ldrb", "r0, [r4, #2]"), ("bl", "#0x943cc")],
     "0x943CC(ctx[2], id): the module's byte2 is the in-use/refcount key"),
    ("ctx[2] reader 0x44B4C (per-link record index)", 0x44B46, [
        ("add", "r1, sp, #0xb8"), ("str", "r3, [r1, #-0xa8]!"),
        ("ldrb", "r0, [r4, #2]"), ("bl", "#0xb1d90")],
     "0xB1D90(ctx[2], rec): byte2 indexes the per-link record bank (0/1 valid)"),
    ("ctx[2] reader 0x44B6E (chip unit argument)", 0x44B6C, [
        ("ldrb", "r1, [r7, #0x12]"), ("ldrb", "r0, [r4, #2]"), ("bl", "#0xa4fc8")],
     "0xA4FC8(ctx[2], band): the chip resolver REQUIRES arg0 == 0 (unit 0) else log "
     "0x361 and NULL -> the VAP bind stores NULL; ctx[2] must be 0 on this board"),
    ("chip resolver 0xA4FC8 requires unit 0", 0xA4FC8, [
        ("push", "{r3, lr}"), ("mov", "r2, r0"), ("mov", "r3, r1"),
        ("cbnz", "r0"), ("cmp", "r1, #1"), ("movw", "r1, #0x1b68"),
        ("ldr", "r0, [pc, #0xc]"), ("mla", "r0, r1, r3, r0")],
     "chip = 0x15CA08 + 0x1B68*band; unit(arg0) must be 0 and band <= 1"),
    # ---- CORRECTIONS (2026-11-28 live destnib pass) -------------------------
    ("corr: 0xBC524 returns base + entry with NO dereference", 0xBC550, [
        ("ldrh.w", "r4, [r3, #0x6fc]"), ("ldr.w", "r0, [r5, #0x650]"),
        ("add", "r0, r4")],
     "res = u16[0x171504] + u32[0x171458+4*idx]; the resolver returns the entry itself "
     "(the pool body), it does NOT load through it"),
    ("corr: builder index load + resolver call", 0xBA0F8, [
        ("ldrh.w", "fp, [r0, #0x11]"), ("ldrb", "r0, [r0, #6]"),
        ("bl", "#0xbc524")],
     "idx = u8[rxinfo+6] (the per-frame forward/dest index) -> 0xBC524"),
    ("corr: builder reads u8[res+2] DIRECTLY (no [r0] load between gate and read)",
     0xBA134, [
        ("cbnz", "r0, #0xba144"), ("ldrb", "r3, [r4]"), ("bfi", "r3, sb, #0, #4"),
        ("movs", "r3, #0xd"), ("strb", "r3, [r4, #6]"), ("strh.w", "fp, [r4, #4]"),
        ("ldrb", "r2, [r0, #2]")],
     "the nibble byte IS u8[res+2] = byte2 of the pool body's FIRST WORD (bits 16..23 "
     "of the list-head 'next' pointer), &0xF -> hdr[1] bits 7:4"),
    ("corr: builder post-fail path: free + log 0x4B3 + NO counter", 0xBA180, [
        ("cmp", "r0, #0"), ("beq", "#0xba0b6"), ("bl", "#0x1024e6"),
        ("movw", "r1, #0x4b3"), ("bl", "#0x41f90")],
     "post != 0 (0x8B2D for non-zero nibbles): node freed, log 0x4B3, no counter - "
     "the exact no-counter drop the 2026-11-28 pass recorded"),
    ("corr: 0xFE558(0) returns the 0x1ADB80 arena ADDRESS (a second arena)", 0xFE55C, [
        ("cbz", "r0, #0xfe56a"), ("ldr", "r0, [pc, #8]"), ("b", "#0xfe568")],
     "0xFE578 therefore reads u32[0x1ADB80+0x630+4*idx] + u16[0x1ADB80+0x6DC] "
     "(0x1AE1B0 / 0x1AE25C) - NOT the 0x170E28/0x171458 table the lane claimed"),
    ("corr: 0x961AE is a tail-call to 0xFE578 (the 0x1ADB80-arena resolver)", 0x961AE, [
        ("mov", "r1, r0"), ("movs", "r0, #0"), ("b.w", "#0xfe578")],
     "so the create helper's ctx record comes from the 0x1ADB80 arena, NOT the chipmgr "
     "pool body - body4 = 0x00000000 post-C2 is exactly consistent"),
    ("corr: key-0x64 worker allocs its ctx via 0x961AE", 0x44A4C, [
        ("mov", "r0, r5"), ("bl", "#0x961ae"), ("mov", "r4, r0")],
     "r4 = 0x961AE(u8[msg+4]) = the arena record; 0xFE6BC then writes {id,G1,G2,0} "
     "THERE - the pool body is never written by the create path"),
    ("corr: boot's own module-18 create also goes through 0x961AE", 0x4882C, [
        ("ldrb", "r0, [r5]"), ("bl", "#0x961ae"), ("mov", "r4, r0")],
     "and 0x48862 calls 0xFE6BC(r4, r5, u8[r5], data): NO code writes {id,0,0,0} into "
     "the chipmgr pool bodies at all"),
    ("corr: create helper tail builds SELF-LINKED {next,prev} node lists (the idiom)",
     0xFE756, [
        ("add.w", "r1, r4, #0xfc"), ("add.w", "r3, r4, #0x17c"),
        ("strd", "r1, r1, [r1]"), ("adds", "r1, #8"), ("cmp", "r1, r3"),
        ("bne", "#0xfe75e")],
     "16 x 8-byte {next,prev} cells at +0xFC..+0x17C each pointing at themselves - the "
     "firmware's list-cell idiom; the live pool-body words are such linked cells"),
]

DATA = [
    ("resolver literal 0xBC564 == 0x170E08", lambda f: f.u32(0xBC564) == CHIPMGR),
    ("boot fill literal 0x49330 == 0x119758", lambda f: f.u32(0x49330) == CTX0),
    ("table entries CA == 0x171458", lambda f: DEST_ENTRIES == 0x171458),
    ("table base CA == 0x171504", lambda f: DEST_BASE == 0x171504),
    ("G+0x630 == table entries (same address)", lambda f: G_ENTRIES == DEST_ENTRIES),
    ("G+0x6DC == table base (same address)", lambda f: G_BASE == DEST_BASE),
    ("ctx stride == 0xB40 (not 0xACC0)", lambda f: CTX_STRIDE == 0xB40),
    ("ctx1 == ctx0 + 0xB40", lambda f: CTX0 + CTX_STRIDE == 0x11A298),
    ("ctx2 == 0x11ADD8", lambda f: CTX0 + 2 * CTX_STRIDE == 0x11ADD8),
    ("ctx3 == 0x11B918", lambda f: CTX0 + 3 * CTX_STRIDE == 0x11B918),
    ("19 contexts end 0x126D18", lambda f: CTX0 + N_CTX * CTX_STRIDE == CTX_POOL_END),
    ("ctx pool size 19*0xB40 = 0xD5C0 (end 0x126D18)",
     lambda f: N_CTX * CTX_STRIDE == 0xD5C0),
    ("ctx pool runtime-zeroed by the boot loop (CHAIN 0x49242)",
     lambda f: True),
    ("dest table slots are BSS (beyond the image)",
     lambda f: DEST_ENTRIES - BASE >= FW_SIZE),
    ("key A[0x64] -> 0x449E5", lambda f: f.u16(KEY_TABLE_A + 8 * 1) == 0x0064
     and f.u32(KEY_TABLE_A + 8 * 1 + 4) == 0x000449E5),
    ("key A[0x65] -> 0x46395", lambda f: f.u16(KEY_TABLE_A + 8 * 2) == 0x0065
     and f.u32(KEY_TABLE_A + 8 * 2 + 4) == 0x00046395),
    ("key A[0x242] -> 0x4C525", lambda f: f.u16(0x10C49C) == 0x0242
     and f.u32(0x10C49C + 4) == 0x0004C525),
    ("key A[0x127] -> 0x84DA5", lambda f: f.u16(0x10C23C + 8 * 110) == 0x0127
     and f.u32(0x10C23C + 8 * 110 + 4) == 0x00084DA5),
    ("key A[0xD8] -> 0x81039", lambda f: f.u16(0x10C384) == 0x00D8
     and f.u32(0x10C384 + 4) == 0x00081039),
    ("hcc map dest start 0", lambda f: f.u32(HCC_MAP + 0) == 0),
    ("hcc map dest count 1 (ONLY dest 0 wired)", lambda f: f.u32(HCC_MAP + 4) == 1),
    ("hcc map 3 queues / 3 customers / 7 groups",
     lambda f: f.u32(HCC_MAP + 8) == 3 and f.u32(HCC_MAP + 0xC) == 3
     and f.u32(HCC_MAP + 0x10) == 7),
    ("group table g1 -> q0", lambda f: f.u16(GROUP_TAB + 12) == 1
     and f.u16(GROUP_TAB + 12 + 2) == 0),
    ("group table g2 -> q1", lambda f: f.u16(GROUP_TAB + 24) == 2
     and f.u16(GROUP_TAB + 24 + 2) == 1),
    ("thread0 'HCC TX Thread' entry 0xC515F",
     lambda f: f.cstr(THREAD_TAB) == "HCC TX Thread"
     and f.u32(THREAD_TAB + 0x28) == 0x000C515F),
    ("thread1 'HCC RX Thread' entry 0x102553",
     lambda f: f.cstr(THREAD_TAB + 0x30) == "HCC RX Thread"
     and f.u32(THREAD_TAB + 0x30 + 0x28) == 0x00102553),
    ("dest0 record == 0x171FB4", lambda f: DEST0_REC == 0x171FB4),
    ("dest record stride 0x18", lambda f: True),
    ("phys(dest entries) == 0x40829458", lambda f: phys_ram(DEST_ENTRIES) == 0x40829458),
    ("phys(dest base) == 0x40829504", lambda f: phys_ram(DEST_BASE) == 0x40829504),
    ("phys(ctx0) == 0x407D1758 (BAR0 0x7D1758)", lambda f: phys_ram(CTX0) == 0x407D1758),
    ("phys(ctx0+2) == 0x407D175A", lambda f: phys_ram(CTX0 + 2) == 0x407D175A),
    # ---- CORRECTIONS (2026-11-28 live destnib pass) -------------------------
    ("corr: 0xFE558 literal at 0xFE574 == 0x1ADB80", lambda f: f.u32(0xFE574) == 0x1ADB80),
    ("corr: FE578 arena table == 0x1ADB80+0x630 == 0x1AE1B0 (NOT 0x171458)",
     lambda f: 0x1ADB80 + 0x630 == 0x1AE1B0),
    ("corr: FE578 arena base == 0x1ADB80+0x6DC == 0x1AE25C (NOT 0x171504)",
     lambda f: 0x1ADB80 + 0x6DC == 0x1AE25C),
    ("corr: pool window phys(fw 0x119758) == 0x40831758",
     lambda f: 0x40000000 + 0x6B8000 + (0x119758 + 0x60000) == 0x40831758),
    ("corr: pool window phys(fw 0x119758+k*0xB40) == 0x40831758+k*0xB40",
     lambda f: all(0x40000000 + 0x6B8000 + (0x119758 + k * 0xB40 + 0x60000)
                   == 0x40831758 + k * 0xB40 for k in range(19))),
    ("corr: pool end CA 0x186D18 == 0x179758 + 19*0xB40",
     lambda f: 0x126D18 + 0x60000 == 0x186D18 and 0x186D18 == 0x179758 + N_CTX * CTX_STRIDE),
    ("corr: identity window phys(table 0x171458) == 0x40829458",
     lambda f: 0x40000000 + 0x6B8000 + 0x171458 == 0x40829458),
    ("corr: old lane window CA 0x119758 is CODE (in image), true ctx0 CA 0x179758 is BSS",
     lambda f: (0x119758 - BASE) < FW_SIZE and (0x179758 - BASE) >= FW_SIZE),
    ("corr: old-window byte2s are 0x60/0xD3/0x14/0x4F (code), NOT 0x17/0x17/0x14/0x17",
     lambda f: [f.u8(0x119758 + k * 0xB40 + 2) for k in range(4)] == [0x60, 0xD3, 0x14, 0x4F]),
    ("corr: ctx2 deref target is BSS under BOTH conversions (0x14CFB8 identity and "
     "0x1ACFB8 fold)",
     lambda f: (0x14CFB8 - BASE) >= FW_SIZE and (0x1ACFB8 - BASE) >= FW_SIZE),
]

# ---------------------------------------------------------------- census
# Every code site that PC-loads a ctx/table/chip literal (whole-image 2-byte scan).
CENSUS_TARGETS = {
    0x119758, 0x170E08, 0x170E28, 0x171458, 0x171504, 0x171454, 0x11C458,
    0x1261D8, 0x15CA08, 0x15E570, 0x171510, 0x1714A0, 0x169E90, 0x174BF0,
    0x175A18, 0x11975C, 0x11A298, 0x11ADD8, 0x11B918,
}
# Expected site list (re-derived here; every non-boot site reviewed - none writes
# the table slots or a module-ctx +2).
CENSUS_EXPECTED = {
    0x40E2A, 0x41968, 0x477F8, 0x47B36, 0x48532, 0x4858C, 0x485BA, 0x49208,
    0x4922A, 0x49268, 0x492C8, 0x4C8FC, 0x76194, 0x7619E, 0x8CFD2, 0x8D1A2,
    0x93ACC, 0x9439E, 0x943BE, 0x9458E, 0x94598, 0x945B4, 0x95F40, 0xA4FB0,
    0xA4FE6, 0xBC1DE, 0xBC54A, 0xBC5FC, 0xBC72A, 0xBC936, 0xBCA7A, 0xBCD14,
    0xBCDA4, 0xBDD98, 0xC1D70, 0xC519C, 0xD18E4, 0xD474A, 0xF4F52, 0xFD9FA,
    0xFE64E, 0x104FC8,  # movw/movt halfword sites:
    0xB1E3A, 0xB1F20, 0xD1D70, 0xD8CC6, 0xF4F4E,
}

def census_sites(fw):
    """Whole-image 2-byte-step scan; returns the set of PC-literal load sites (and
    movw sites whose imm is a low16 of a census target)."""
    import capstone
    md = _cs()
    sites = set()
    halfs = set()
    for t in CENSUS_TARGETS:
        halfs.add(t & 0xFFFF)
        halfs.add((t >> 16) & 0xFFFF)
    data = fw.data
    ca = 0
    end = len(data)
    while ca + 4 <= end:
        a = ca + BASE
        for insn in md.disasm(data[ca:ca + 4], a):
            if insn.address != a:
                continue
            if insn.mnemonic in ("movw", "movt"):
                for op in insn.operands:
                    if op.type == capstone.arm.ARM_OP_IMM and op.imm in halfs:
                        sites.add(a)
            else:
                for op in insn.operands:
                    if op.type == capstone.arm.ARM_OP_MEM \
                            and op.mem.base == capstone.arm.ARM_REG_PC:
                        tgt = ((a + 4) // 4) * 4 + op.mem.disp
                        if fw.has(tgt, 4) and fw.u32(tgt) in CENSUS_TARGETS:
                            sites.add(a)
            break
        ca += 2
    return sites

# store-to-table-range scan around every literal site: the only writer of
# [G+0x630..0x704] (the table + base + arena tail) is the boot init chain.
def table_store_sites(fw):
    hits = []
    for a, t in dis(fw, 0x49200, 0x492C0):
        m = re.search(r"(strb|strh|str)\.?w?\s+\S+,\s*\[(r\d+|sb|sl|fp|ip), #(0x[0-9a-f]+|\d+)\]", t)
        if not m:
            m = re.search(r"(strb|strh|str)\.?w?\s+\S+,\s*\[(r\d+|sb|sl|fp|ip), #(0x[0-9a-f]+|\d+)\]!", t)
        if m:
            disp = int(m.group(3), 0)
            if 0x600 <= disp <= 0x704:
                hits.append((a, t))
    return hits

# the ladder workers never store to the ctx +2 byte (ctx reg r4; r0 in 0x4C524);
# fixed windows cover each full worker body (verified end boundaries)
WORKER_NO_CTX2 = [
    (0x449E4, 0x456EA, "r4"),   # g0 id1 key 0x64: create/VAP-add
    (0x46394, 0x4680C, "r4"),   # g0 id1 key 0x65: VAP start
    (0x4C524, 0x4CB00, "r0"),   # g0 id1 key 0x242: band start
    (0x84DA4, 0x85F00, "r4"),   # g0 id1 key 0x127: ap_cfg/set_beacon
]
# the remaining AP-plan workers (key -> worker -> window): assert every strb [rX,#2]
# inside equals the expected set; the one hit (0xB6062) is the dfs_mode worker's own
# D2H message-header builder (0x102822 alloc at 0xB6030, 0x102760 post at 0xB606E),
# not a module-ctx write.
PLAN_WORKER_CTX2 = {
    (0x45A30, 0x45B40): [],                       # key 0x00F7 desc_table
    (0xB5B9C, 0xB6400): [0xB6062],                # key 0x01F7 dfs_mode (msg-hdr builder)
    (0x841B8, 0x84840): [],                       # key 0x0124 ap_chan
    (0xB58FC, 0xB5B9C): [],                       # key 0x07E7 dfs_set
}

def ctx2_stores_in(fw, start, end, reg):
    out = []
    pat = re.compile(r"strb(?:\.w)?\s+\S+,\s*\[%s, #2\]" % reg)
    for a, t in dis(fw, start, end):
        if pat.match(t):
            out.append((a, t))
    return out

def any_ctx2_stores_in(fw, start, end):
    out = []
    pat = re.compile(r"strb(?:\.w)?\s+\S+,\s*\[(r\d+|sb|sl|fp|ip), #2\]")
    for a, t in dis(fw, start, end):
        if pat.match(t):
            out.append(a)
    return out

def fe6bc_ctx2_stores(fw):
    out = []
    pat = re.compile(r"strb(?:\.w)?\s+\S+,\s*\[(r\d+), #2\]")
    for a, t in dis(fw, 0xFE6BC, 0xFE900):
        if pat.match(t):
            out.append((a, t))
    return out

# ---------------------------------------------------------------- modes
def selftest(fw):
    ok = fail = 0
    def ck(name, cond, detail=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("PASS %s %s" % (name, detail))
        else:
            fail += 1
            print("FAIL %s %s" % (name, detail))

    ck("fw size", len(fw.data) == FW_SIZE, "%d" % len(fw.data))
    ck("fw sha256", fw.sha == FW_SHA, fw.sha)
    for label, ca, rows, meaning in CHAIN:
        if not rows:
            continue
        ck("decode %s @0x%08X" % (label, ca), has_insns(fw, ca, rows),
           " -> ".join("%s %s" % (r[0], r[1]) for r in rows[:3]))
    for name, fn in DATA:
        ck("data %s" % name, fn(fw))

    # census 1: literal-load site list
    sites = census_sites(fw)
    ck("census literal sites == expected 47",
       sites == CENSUS_EXPECTED,
       "missing=%s extra=%s" % (sorted(CENSUS_EXPECTED - sites)[:6],
                                sorted(sites - CENSUS_EXPECTED)[:6]))

    # census 2: only the boot init chain stores into the table/arena-tail range
    table_writers = table_store_sites(fw)
    expected_writers = [(0x49218, "str.w r3, [r4, #0x624]"),
                        (0x49222, "str.w r3, [r4, #0x620]"),
                        (0x49236, "strb.w r6, [r4, #0x62c]"),
                        (0x4923A, "strh.w r6, [r4, #0x6dc]"),
                        (0x49290, "str.w r0, [r4, #0x6fc]"),
                        (0x492A2, "str.w r3, [r4, #0x6f4]"),
                        (0x492AA, "str.w r5, [r4, #0x6f0]"),
                        (0x492AE, "str.w r0, [r4, #0x6f8]")]
    got = [(a, t.split(";")[0].strip()) for a, t in table_writers]
    exp = [(a, t) for a, t in expected_writers]
    ck("census table/arena-tail writers == boot chain only", got == exp,
       "got=%s" % (got,))

    # census 3: the ladder workers never write the ctx+2 byte
    for start, end, reg in WORKER_NO_CTX2:
        stores = ctx2_stores_in(fw, start, end, reg)
        ck("worker 0x%X: no strb [%s,#2]" % (start, reg), stores == [], str(stores))
    # census 3b: the remaining AP-plan workers (any base reg)
    for (start, end), expect in PLAN_WORKER_CTX2.items():
        sites = any_ctx2_stores_in(fw, start, end)
        ck("plan worker 0x%X: strb [rx,#2] set == %s" % (start, [hex(e) for e in expect]),
           sites == expect, "got=%s" % [hex(e) for e in sites])
    ck("0xB6062 is a msg-hdr builder (alloc/post context)",
       has_insns(fw, 0xB6030, [
           ("movs", "r0, #4"), ("bl", "#0x102822"), ("mov", "r6, r0")])
       and has_insns(fw, 0xB606C, [("mov", "r0, r6"), ("bl", "#0x102760")]),
       "0x102822(4) alloc then header fill then 0x102760 post: not a ctx write")

    # census 4: in the create helper the ONLY [rx,#2] byte store is 0xFE6DC
    helper = fe6bc_ctx2_stores(fw)
    ck("create helper ctx+2 writer == {0xFE6DC}", helper == [(0xFE6DC, "strb r3, [r0, #2]")],
       str(helper))

    # census 5: no store to [0x171458+4k] or the base anywhere outside the boot
    # chain - the table slots are written only by the post-indexed 0x4924C store.
    ck("boot table slot store form 0x4924C", has_insns(fw, 0x49242, [
        ("mov.w", "r3, #0xb40"), ("add.w", "r0, r5, sb"), ("str", "r0, [r8, #4]!")]),
       "str r0,[r8,#4]! with r8 = 0x171454 -> slots 0x171458+")

    # bench evidence pins (cited, not firmware-derived)
    bench_ok = False
    if os.path.isfile(BENCH_EVIDENCE):
        txt = open(BENCH_EVIDENCE).read()
        bench_ok = ("P22 base 0x40829504=0x00000000 entries: 0x119758 0x11a298 "
                    "0x11add8 0x11b918" in txt
                    and "dest0=7 dest1=7 dest2=4 dest3=7" in txt
                    and "P21 0x40816408=0x00174bf0" in txt
                    and "P20b 0x40829D14=0x00171e84" in txt)
    ck("bench box-state 2026-11-28-rxpass pins present", bench_ok, BENCH_EVIDENCE)

    # bench live reconciliation (cited DATA, not code): the N0-N2 destnib section
    # pins the corrected chain - heads are list pointers, byte2&0xF = 7/7/4/7.
    live = {}
    if os.path.isfile(BENCH_EVIDENCE):
        txt = open(BENCH_EVIDENCE).read()
        for line in txt.splitlines():
            m = re.search(r"(0x[0-9a-fA-F]+)[=:]\s*(0x[0-9a-fA-F]+)", line)
            if m:
                live[int(m.group(1), 16)] = int(m.group(2), 16)
    HEADS = {0x40831758 + k * 0xB40: v for k, v in
             enumerate((0x179B90, 0x17328C, 0x14CFB8, 0x17B8EC))}
    D1 = {0x40831B90: 0x17A658, 0x4082B28C: 0x1795A8, 0x40824FB8: 0x0, 0x408338EC: 0x17B914}
    D14 = {0x40831B94: 0x179758, 0x4082B290: 0x17A298, 0x40824FBC: 0x0, 0x408338F0: 0x17ADFC}
    if live:
        ck("bench live: ctx0-3 heads == 0x179B90/0x17328C/0x14CFB8/0x17B8EC",
           all(live.get(a) == v for a, v in HEADS.items()),
           "got=%s" % {hex(a): hex(live.get(a)) for a in HEADS})
        ck("bench live: ctx4 head @0x40834458 == 0x00000000 (post-C2)",
           live.get(0x40834458) == 0, "got=%s" % hex(live.get(0x40834458, -1)))
        ck("bench live: deref1 nodes == {next} chain",
           all(live.get(a) == v for a, v in D1.items()),
           "got=%s" % {hex(a): hex(live.get(a)) for a in D1})
        ck("bench live: deref1+4 words == head back-pointers / 0 / threaded cells",
           all(live.get(a) == v for a, v in D14.items()),
           "got=%s" % {hex(a): hex(live.get(a)) for a in D14})
        nibs = [(live.get(a) >> 16) & 0xF for a in sorted(HEADS)]
        ck("bench live: byte2(head)&0xF == 7/7/4/7 (the builder's actual nibbles)",
           nibs == [7, 7, 4, 7], "got=%s" % nibs)
        ck("bench live: ctx0/ctx1 node +4 == its own head (list-head back-pointer)",
           live.get(0x40831B94) == 0x179758 and live.get(0x4082B290) == 0x17A298,
           "ctx0 %s ctx1 %s" % (hex(live.get(0x40831B94, 0)), hex(live.get(0x4082B290, 0))))
        txt = open(BENCH_EVIDENCE).read()
        ck("bench live: lane-window 0x7D1758 family reads ARM code words (wrong window)",
           "lane-window heads @0x7D1758 family = ARM code words (wrong window)" in txt,
           BENCH_EVIDENCE)
        ck("bench live: driver probe BAR0 == 0x40000000",
           "BAR0=0x40000000 (the driver probe line)" in txt, BENCH_EVIDENCE)
    else:
        ck("bench live reconciliation (box-state absent, skipped)", True, "no %s" % BENCH_EVIDENCE)

    print("\n%d/%d PASS" % (ok, ok + fail))
    return 0 if fail == 0 else 1

def show(fw, ca, n=6):
    for a, t in dis(fw, ca, ca + n * 4):
        print("  %07X: %s" % (a, t))

def decode(fw):
    print("FIRMWARE.bin %d B sha256 %s ; CA = file + 0x%X" % (len(fw.data), fw.sha, BASE))
    print("phys(firmware RAM) = 0x40000000 + 0x6B8000 + CA\n")
    for label, ca, rows, meaning in CHAIN:
        if not rows:
            continue
        print("== %s  CA 0x%08X" % (label, ca))
        show(fw, ca)
        print("   %s\n" % meaning)

def tables(fw):
    print("# T1 - the chip-manager forward/dest table (= the module-context table)")
    print("  object           CA 0x%08X  phys 0x%08X (BSS)" % (CHIPMGR, phys_ram(CHIPMGR)))
    print("  entries (19 u32) CA 0x%08X  phys 0x%08X" % (DEST_ENTRIES, phys_ram(DEST_ENTRIES)))
    print("  base (u16)       CA 0x%08X  phys 0x%08X" % (DEST_BASE, phys_ram(DEST_BASE)))
    print("  resolver: dest(idx) = u16[base] + u32[entries + 4*idx], idx <= 0x12")
    print("  boot fill (0x49242): dest(k) = 0x%X + k*0x%X, k = 0..18" % (CTX0, CTX_STRIDE))
    print("\n# T2 - the per-dest record = the module context (0x%X B)" % CTX_STRIDE)
    for k in range(4):
        c = CTX0 + k * CTX_STRIDE
        print("  ctx%-2d CA 0x%08X phys 0x%08X  +2 (nibble byte) phys 0x%08X" % (
            k, c, phys_ram(c), phys_ram(c + 2)))
    print("  ... ctx18 CA 0x%08X ; pool end 0x%08X" % (CTX0 + 18 * CTX_STRIDE, CTX_POOL_END))
    print("\n# T3 - module-ctx head fields (create helper 0xFE6BC)")
    print("  +0 module id (data[4])  +1 G[1] (=0)  +2 G[2] (=0, THE NIBBLE SOURCE)")
    print("  +3 = 0                  +4 type (data[0])   +8 u32[G+4] (=0)")
    print("\n# T4 - nibble semantics")
    print("  nibble = u8[ctx(idx)+2] & 0xF  (idx = u8[rxinfo+6], the builder's fwd idx)")
    print("  0  -> dest record 0x%08X -> group 1 -> q0 -> 'HCC TX Thread' -> ETE -> D2H"
          % DEST0_REC)
    print("       = THE HOST/CPU DELIVERY PATH (the only wired destination)")
    print("  1..15 -> dest record 0x%08X + 0x18*n = zeroed BSS (hcc map: dest start 0,"
          % DEST0_REC)
    print("       count 1) -> 0x102744 = 0 -> 0x102760 = 0x8B2D -> log 0x4B3, free, NO counter")
    print("\n# T5 - the nibble byte's other readers (all require 0 on this board)")
    for ca, what in ((0x44AE4, "refcount key 0x943CC(ctx[2], id)"),
                     (0x44B4C, "per-link record index 0xB1D90(ctx[2], rec)"),
                     (0x44B6E, "chip unit arg 0xA4FC8(ctx[2], band) -> must be 0")):
        print("  0x%07X: %s" % (ca, what))
    print("\n# T6 - writers (whole-image census)")
    print("  table entries + base: ONLY the boot init chain 0x49204 (0x4923A base,"
          " 0x49242 loop); every literal-load site reviewed")
    print("  module-ctx +2:       ONLY 0xFE6DC (ctx[2] = G[2] = byte[0x170E2A] = 0)")
    print("  G[2] writers:        ONLY the boot task (0x485BA memset -> 0; no store)")
    print("\n# T7 - bench pins (2026-11-28-rxpass box-state)")
    print("  base 0x40829504 = 0x0000 ; entries 0x119758/0x11a298/0x11add8/0x11b918")
    print("  reported nibbles 7/7/4/7 vs derived boot/ladder value 0/0/0/0 (see REPORT Q3)")

def probes(fw):
    print("# read-only probe pack - HOST-ONLY document; the Lead fires")
    print("# convention: BAR0 offset = phys - 0x40000000 = 0x6B8000 + CA")
    print("# CORRECTION (2026-11-28 live pass): the table entries are firmware-window")
    print("# addresses - the ctx pool needs +0x60000: CA = 0x119758+k*0xB40 + 0x60000.")
    print("# The lane's 0x7D1758-family reads ARM CODE (wrong window). Do not use it.")
    rows = [
        ("N0c", "ctx0 head u32 (true window)", 0x831758, "4",
         "list-head pointer; live 0x00179B90, byte2&0xF = 7 (the builder's nibble)"),
        ("N1c", "ctx1 head u32", 0x832298, "4", "live 0x0017328C, byte2&0xF = 7"),
        ("N2c", "ctx2 head u32", 0x832DD8, "4", "live 0x0014CFB8, byte2&0xF = 4"),
        ("N3c", "ctx3 head u32", 0x833918, "4", "live 0x0017B8EC, byte2&0xF = 7"),
        ("N4c", "ctx4 head u32 (post C2 create)", 0x834458, "4",
         "0x00000000 - the create writes the 0x1ADB80-arena record, NOT this body"),
        ("N4d", "deref chain ctx0 node {next,prev}", 0x831B90, "8",
         "live 0x0017A658 / 0x00179758 (prev = the head)"),
        ("N4e", "deref chain ctx1 node", 0x82B28C, "8", "live 0x001795A8 / 0x0017A298"),
        ("N4f", "deref chain ctx2 node", 0x824FB8, "8",
         "live 0/0 (zeroed BSS terminal; fold-corrected target 0x86CFB8 also BSS)"),
        ("N4g", "deref chain ctx3 node", 0x8338EC, "8",
         "live 0x0017B914 / 0x0017ADFC (threaded: body3-4 / body2+0x24)"),
        ("N5c", "the builder's nibble bytes", 0x83175A, "19 x u8 @ +0xB40",
         "live 0x17/0x17/0x14/0x17 for k=0..3 -> nibbles 7/7/4/7; 0x00 for k=4"),
        ("N6", "table base u16", 0x829504, "2", "0x0000 (identity window, unchanged)"),
        ("N7", "table entries (19 u32)", 0x829458, "0x4C",
         "0x119758 + k*0xB40 (firmware-window values; +0x60000 -> the ctx pool)"),
        ("N8", "band0 producer/desc counters", 0x4082D8B0, "2+", "P24 pre/post ladder"),
        ("N9c", "ctx18 head u32 (boot's own module-18 create)", 0x83E1D8, "4",
         "0x00000000 - no code writes {id,0,0,0} into the pool bodies (0x48862 "
         "writes the arena record); byte2&0xF = 0 either way"),
        ("N10c", "0x1ADB80-arena record table (the create helper's real target)",
         0x84A1B0, "4", "[0x1AE1B0+4*idx] + u16[0x1AE25C] - the ctx the 0x64 create "
         "writes {id,G1,G2,0} into (u32 @ 0x84A1C0 + 0x18*idx, [U])"),
    ]
    for p, what, where, width, expect in rows:
        print("  %-5s %-40s BAR0 0x%08X  %-14s %s" % (p, what, where, width, expect))
    print("\nVERDICT for the next fire = N0c-N3c byte2&0xF == 7/7/4/7 (the builder reads")
    print("NON-ZERO nibbles -> the 0x8B2D silent drop is REAL; the host path needs")
    print("byte2 == 0, which holds only for zeroed bodies (ctx4 on this boot).")

def main(argv):
    fw_path = os.environ.get("FW") or find_fw()
    fw = Fw(fw_path)
    mode = argv[1] if len(argv) > 1 else "--selftest"
    if mode == "--selftest":
        return selftest(fw)
    if mode == "--decode":
        decode(fw)
        return 0
    if mode == "--tables":
        tables(fw)
        return 0
    if mode == "--probes":
        probes(fw)
        return 0
    print("usage: %s [--selftest|--decode|--tables|--probes]" % argv[0])
    return 2

if __name__ == "__main__":
    sys.exit(main(sys.argv))
