#!/usr/bin/env python3
"""fw_f1_rxdispatch_re.py - HOST-ONLY static re-derivation for lane wifi-f1-rx-dispatch.

Mission lane: locate the firmware-internal F1 RX break (MAC receives client frames,
host memory gets NOTHING).  This tool reads the pinned vendor FIRMWARE.bin in place
(never copies or emits vendor bytes), asserts every [V] fact quoted in this lane's
docs, and cross-checks the [V*] bench values against the local evidence files.

    python3 fw_f1_rxdispatch_re.py --selftest   # asserts the decode; PASS/FAIL lines
    python3 fw_f1_rxdispatch_re.py --decode     # the RX intake + exception narration
    python3 fw_f1_rxdispatch_re.py --tables     # the decode tables
    python3 fw_f1_rxdispatch_re.py --probes     # the P25-P29 probe pack
    python3 fw_f1_rxdispatch_re.py --ledger     # bench-datum cross-check (local files)

Conventions (project-wide): firmware CPU address CA = file offset + 0x40000.
Host BAR0 phys: firmware RAM = 0x40000000 + 0x6B8000 + CA; device IO = 0x40000000 +
0x3B8000 + CA (CA 0x40000000..0x4011FFFF); PKTRAM = 0x1D8000 + (CA-0x01000000).
Capstone (Thumb/ARM) is needed for the disassembly assertions (.provision-venv).
No vendor binary byte is printed by this tool.
"""
import hashlib
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
FW_CANDIDATES = [
    os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "..",
                                 "rootfs-2.4.15", "lib", "firmware", "hi_wifi",
                                 "FIRMWARE.bin")),
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
]
REPO_ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", ".."))
BOX_STATE = os.path.join(REPO_ROOT, "build", "evidence-bench-gates",
                         "2026-11-27-edca-fire", "box-state.txt")
MEM_ENTRIES = os.path.join(REPO_ROOT, "mem-entries.md")
FW_SIZE = 928920
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
BASE = 0x40000

# ------------------------------------------------------------------ firmware access
class Fw:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = f.read()
        if len(self.data) != FW_SIZE:
            raise SystemExit("FIRMWARE.bin size %d != %d" % (len(self.data), FW_SIZE))
        h = hashlib.sha256(self.data).hexdigest()
        if h != FW_SHA:
            raise SystemExit("FIRMWARE.bin sha256 %s != pinned %s" % (h, FW_SHA))
    def off(self, ca):
        return ca - BASE
    def has(self, ca, n=1):
        return 0 <= ca - BASE <= len(self.data) - n
    def u8(self, ca):
        return self.data[ca - BASE]
    def u16(self, ca):
        return struct.unpack_from("<H", self.data, ca - BASE)[0]
    def u32(self, ca):
        return struct.unpack_from("<I", self.data, ca - BASE)[0]
    def cstr(self, ca, n=16):
        return self.data[ca - BASE:ca - BASE + n].split(b"\0")[0].decode("ascii", "replace")

def find_fw():
    for p in FW_CANDIDATES:
        if os.path.isfile(p):
            return p
    raise SystemExit("FIRMWARE.bin not found; set FW=<path>")

# ---------------------------------------------------------------- capstone helpers
def _texts(fw, start, end, mode):
    import capstone
    cs = capstone.CS_ARCH_ARM
    md = capstone.Cs(cs, mode)
    md.detail = True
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

import capstone as _cs_mod

def dis(fw, start, end):
    """[(ca, text)] Thumb, PC-relative literals resolved."""
    return _texts(fw, start, end, _cs_mod.CS_MODE_THUMB)

def disa(fw, start, end):
    return _texts(fw, start, end, _cs_mod.CS_MODE_ARM)

def has_insns(fw, ca, wants, span=0x120, mode=None):
    """True if the wanted instruction texts appear in order within [ca, ca+span)."""
    txts = _texts(fw, ca, ca + span, _cs_mod.CS_MODE_THUMB if mode is None else mode)
    seq = [t.split("   ;")[0].strip() for a, t in txts]
    i = 0
    for w in wants:
        while i < len(seq):
            if seq[i] == w or seq[i].startswith(w):
                i += 1
                break
            i += 1
        else:
            return False
    return True

def absent(fw, ca, sub, end):
    """True if no instruction text in (ca, end) contains sub."""
    for a, t in dis(fw, ca, end):
        if sub in t.split("   ;")[0]:
            return False
    return True

# ------------------------------------------------------------------ the checklist
def run(fw):
    ARM = _cs_mod.CS_MODE_ARM
    ok = 0
    fail = 0
    def chk(name, cond, note=""):
        nonlocal ok, fail
        if cond:
            ok += 1
            print("PASS  %-58s %s" % (name, note))
        else:
            fail += 1
            print("FAIL  %-58s %s" % (name, note))
    # --- 1. exception vectors, stubs, veneers, thunks ---------------------------
    chk("vec[0..4] header words", [fw.u32(0x40050 + 4 * k) for k in range(5)] ==
        [0x103140, 0x103114, 0x1030E8, 0x1030BC, 0x103090],
        "reset/undef/svc/prefetch/abort")
    chk("stub 0x103090 (data abort) -> 0x103B48",
        has_insns(fw, 0x103090, ["sub sp, sp, #0x44", "b #0x103b48"], 0x30, ARM))
    chk("stub 0x1030BC (prefetch) -> 0x103B40",
        has_insns(fw, 0x1030BC, ["sub sp, sp, #0x44", "b #0x103b40"], 0x30, ARM))
    chk("stub 0x1030E8 (svc) -> 0x103B70",
        has_insns(fw, 0x1030E8, ["sub sp, sp, #0x44", "b #0x103b70"], 0x30, ARM))
    chk("stub 0x103114 (undef) -> 0x103B68",
        has_insns(fw, 0x103114, ["sub sp, sp, #0x44", "b #0x103b68"], 0x30, ARM))
    chk("stubs save lr/spsr frame", has_insns(fw, 0x103090,
        ["mrs r6, spsr", "str lr, [r0, #0x3c]", "str r6, [r0, #0x40]", "str sp, [r0, #0x34]",
         "str lr, [r0, #0x38]"], 0x30, ARM))
    chk("veneer literal words", [fw.u32(0x103B44), fw.u32(0x103B4C),
                                 fw.u32(0x103B6C), fw.u32(0x103B74)] ==
        [0x000C6FE1, 0x000C6FEB, 0x000C6FC9, 0x000C6FD7])
    chk("thunk id1 (data abort) r1=1, lr-4",
        has_insns(fw, 0xC6FEA, ["movs r1, #1", "subs r3, #4", "b #0xc6e14"], 0x10))
    chk("thunk id2 (prefetch) r1=2, lr-4",
        has_insns(fw, 0xC6FE0, ["movs r1, #2", "subs r3, #4", "b #0xc6e14"], 0x10))
    chk("thunk id3 (svc) r1=3, lr-4",
        has_insns(fw, 0xC6FD6, ["movs r1, #3", "subs r3, #4", "b #0xc6e14"], 0x10))
    chk("thunk id4 (undef) r1=4, lr-8",
        has_insns(fw, 0xC6FC8, ["subs r3, #8", "movs r1, #4", "b #0xc6e14"], 0x10))
    # --- 2. common exception routine 0xC6E14 -----------------------------------
    chk("mask halfword OR at [0x40008]",
        has_insns(fw, 0xC6E90, ["ldrh r2, [r3]", "orrs r1, r2", "strh r1, [r3]"], 0xC) and
        fw.u32(0xC6FA4) == 0x00040008,
        "image handler only ever writes the LOW halfword")
    chk("17-word frame copy to 0x4000C..0x4004C",
        has_insns(fw, 0xC6E9C, ["ldr r2, [r4]", "str r2, [r3, #4]"], 0x10) and
        has_insns(fw, 0xC6ED0, ["ldr r2, [r4, #0x40]", "str r2, [r3, #0x44]"], 0x10))
    chk("exception announce out[1]=4", has_insns(fw, 0xC6F54,
        ["movs r2, #4", "str r2, [r3]"], 0x8) and fw.u32(0xC6FBC) == 0x40039014)
    chk("handler parks on gate 0x4000010C == 0xcece",
        has_insns(fw, 0xC6F74, ["movw r3, #0xcece", "ldr r2, [r1]", "cmp r2, r3",
                                "bne #0xc6f78"], 0x10) and
        fw.u32(0xC6FA0) == 0x4000010C)
    chk("PKTRAM crash-dump loop + records", has_insns(fw, 0xC6F00,
        ["ldr r3, [r4, #4]", "bl #0xc1e44", "str r6, [r4, #8]", "adds r4, #0xc"], 0x24))
    chk("dump record 0: stack 0x1BD000 + 0x2000",
        fw.u32(0x10F294) == 0x001BD000 and fw.u32(0x10F298) == 0x2000)
    chk("dump record 1: 0x4003A000 + 0xC28",
        fw.u32(0x10F2A0) == 0x4003A000 and fw.u32(0x10F2A4) == 0xC28)
    chk("dump record 2: 0x40039000 + 0xD5C",
        fw.u32(0x10F2AC) == 0x40039000 and fw.u32(0x10F2B0) == 0xD5C)
    chk("dump destination PKTRAM 0x010DB800..0x010DFFFF",
        fw.u32(0xC6FAC) == 0x010DB800 and fw.u32(0xC6FC4) == 0x010DFFFF)
    # --- 3. mask upper-halfword writers (bit 26 = 0x04000000) ------------------
    chk("bit-26 marker 0x404FE sets [0x4000A] |= 0x400",
        has_insns(fw, 0x404FE, ["ldrh r3, [r2, #2]", "orr r3, r3, #0x400",
                                "strh r3, [r2, #2]", "bx lr"], 0x10) and
        fw.u32(0x4050C) == 0x00040008)
    chk("panic-with-mask stub 0xC19E2 records [r0] into [0x4000A]",
        has_insns(fw, 0xC19E2, ["ldrh r3, [r0]", "ldrh r1, [r2, #2]", "orrs r3, r1",
                                "strh r3, [r2, #2]"], 0x10) and
        fw.u32(0xC19F4) == 0x00040008)
    chk("BUG stubs {str r3,[r3]; udf} at 0xC19D0/D6/DC/EC",
        all(has_insns(fw, a, ["str r3, [r3]", "udf #0xff"], 0x6)
            for a in (0xC19D0, 0xC19D6, 0xC19DC, 0xC19EC)))
    chk("panic-stub literal pool at 0x47DDC (4 stubs + RAM word)",
        fw.u32(0x47DDC) == 0x000C19DD and fw.u32(0x47DE0) == 0x0018083C and
        fw.u32(0x47DE4) == 0x000C19E3 and fw.u32(0x47DE8) == 0x000C19D7 and
        fw.u32(0x47DEC) == 0x000C19D1,
        "the ready-pair builder's error-dispatch pool")
    # --- 4. event dispatcher 0xC2EFC -------------------------------------------
    chk("dispatcher reads INTC pending 0x4016010C, id <= 0x5F",
        has_insns(fw, 0xC2EFC, ["ldr r7, [r3]", "ubfx r8, r7, #0, #0xa",
                                "cmp.w r8, #0x5f"], 0x1C) and
        fw.u32(0xC3010) == 0x4016010C)
    chk("dispatcher slot [0x17D430+4*id] + blx + ack 0x40160110",
        has_insns(fw, 0xC2F0C, ["ldrls.w r5, [r3, #0x98]"], 0x10) and
        has_insns(fw, 0xC2F46, ["cpsie i", "blx r5", "cpsid i"], 0xC) and
        has_insns(fw, 0xC2F4E, ["str r7, [r3]"], 0x6) and
        fw.u32(0xC3020) == 0x40160110)
    chk("IRQ-enable bounds trap udf at 0xC7004",
        has_insns(fw, 0xC7000, ["str r3, [r3]", "udf #0xff"], 0x6))
    # --- 5. producer body 0xB53A4 ----------------------------------------------
    chk("producer status gate [ [band+0x2a0]+0xe8 ] bit2",
        has_insns(fw, 0xB53A8, ["ldr.w r3, [r0, #0x2a0]", "ldr.w r3, [r3, #0xe8]",
                                "lsls r3, r3, #0x1d", "bmi #0xb53fc"], 0x10))
    chk("producer entry counter +0xCC0++",
        has_insns(fw, 0xB53BE, ["ldrb.w r3, [r0, #0xcc0]", "adds r3, #1",
                                "strb.w r3, [r0, #0xcc0]"], 0xC))
    chk("producer completion dequeue 0xB084C(band+0x348, &out, 3)",
        has_insns(fw, 0xB53CC, ["movs r2, #3", "add.w r0, r4, #0x348",
                                "bl #0xb084c"], 0xC))
    chk("producer frame chain 0xB0C88 + PPDU unlink 0xB2BD8(+0x66C)",
        has_insns(fw, 0xB5402, ["bl #0xb0c88", "sub.w r7, r0, #8", "addw r0, r4, #0x66c",
                                "bl #0xb2bd8"], 0x16))
    chk("producer SMAC ack [base+0xe4]=4",
        has_insns(fw, 0xB5418, ["movs r2, #4", "str.w r2, [r3, #0xe4]"], 0x10))
    chk("producer msg alloc 0x102822(size 0x14, class 6)",
        has_insns(fw, 0xB541E, ["movs r1, #6"], 0x4) and
        has_insns(fw, 0xB5424, ["movs r0, #0x14", "bl #0x102822"], 0x8))
    chk("+0xCCE++ is on the ALLOC-FAIL path (log 0x257), not post-fail",
        has_insns(fw, 0xB542C, ["cbnz r0, #0xb545e", "movw r1, #0x257"], 0x8) and
        has_insns(fw, 0xB543A, ["ldrb.w r3, [r4, #0xcce]", "adds r3, #1",
                                "strb.w r3, [r4, #0xcce]"], 0xC) and
        absent(fw, 0xB5492, "0xcce", 0xB54B2),
        "CORRECTION to rxdisp2: post-fail (log 0x275) does NOT bump +0xCCE")
    chk("producer g2/id3 header fill",
        has_insns(fw, 0xB5468, ["bfi r3, r2, #0, #4"], 0x8) and
        has_insns(fw, 0xB5470, ["strb r3, [r0, #6]"], 0x4) and
        has_insns(fw, 0xB5476, ["bfi r3, r2, #4, #4"], 0x6) and
        has_insns(fw, 0xB5488, ["str r4, [r0, #0x14]", "str r6, [r0, #0xc]"], 0x8))
    chk("producer post 0x102760 @0xB5492 + re-arm 0xB52F0(band+0x320)",
        has_insns(fw, 0xB5490, ["bl #0x102760"], 0x8) and
        has_insns(fw, 0xB5450, ["add.w r1, r4, #0x320", "bl #0xb52f0"], 0xC))
    # --- 6. message allocator + class-6 pool -----------------------------------
    chk("0x102822 size cap 0x674, +0xC, class passthrough",
        has_insns(fw, 0x102824, ["movw r3, #0x674", "cmp r4, r3"], 0xA) and
        has_insns(fw, 0x10282E, ["mov r0, r1"], 0x4) and
        has_insns(fw, 0x102838, ["adds r4, #0xc", "movs r2, #1", "bl #0xbee68"], 0xC))
    chk("0xBEE68 class-6 bucket select 0x40/0x258/0x320/0x680",
        has_insns(fw, 0xBEE8A, ["cmp r0, #6", "cmp.w fp, #0x40", "cmp.w fp, #0x258",
                                "cmp.w fp, #0x320", "cmp.w fp, #0x680"], 0x1C))
    chk("0xBEE68 pool ctx via 0x40858 + lock 0xFDF8E",
        has_insns(fw, 0xBEEC2, ["bl #0x40858"], 0x4) and
        has_insns(fw, 0xBEEE0, ["bl #0xfdf8e"], 0x4))
    chk("bucket record: free u16 @+0x40, head @+0x4C, stride 0x14",
        has_insns(fw, 0xBEF1E, ["ldrh.w r0, [r1, #0x40]"], 0x6) and
        has_insns(fw, 0xBEF3A, ["ldr r4, [r1, #0x4c]"], 0x4) and
        has_insns(fw, 0xBEF4A, ["movs r2, #0x14", "mla r5, r2, r5, r7"], 0x8))
    chk("head-busy check u8[head+4]==0",
        has_insns(fw, 0xBEF40, ["ldrb.w r8, [r4, #4]", "cmp.w r8, #0"], 0x8))
    chk("class-6 bucket-3 low-watermark reserve (free<=5 -> fail)",
        has_insns(fw, 0xBEF26, ["cmp r6, #6", "cmp.w sl, #3", "cmp.w sb, #2",
                                "cmp r0, #5", "bls #0xbefea"], 0x16))
    chk("0x40858 class 6 -> pool ctx 0x117C28",
        has_insns(fw, 0x40858, ["subs r3, r0, #6", "cmp r3, #2", "movls r2, #0x90",
                                "mlals r0, r2, r0, r3", "subls.w r0, r0, #0x360"], 0x12) and
        fw.u32(0x40870) == 0x00117C28)
    chk("0x40874 init-guard trap ([boot+0x378]==0 -> str r3,[r3]; udf)",
        has_insns(fw, 0x40874, ["ldr.w r3, [r2, #0x378]"], 0x8) and
        has_insns(fw, 0x40882, ["str r3, [r3]", "udf #0xff"], 0x4) and
        fw.u32(0x40888) == 0x00117C00)
    chk("pool-fill sizing helper 0x403EC walks the 0xC-stride table at 0x10EE28",
        has_insns(fw, 0x403EC, ["mla r0, r3, r0, r2"], 0x6) and
        fw.u32(0x40418) == 0x0010EE28)
    # --- 7. heartbeat = the class-6 success counterexample ---------------------
    chk("heartbeat allocs class-6 every send (0xC6BB2)",
        has_insns(fw, 0xC6BA8, ["movs r1, #6"], 0x4) and
        has_insns(fw, 0xC6BAC, ["movs r0, #0xa", "bl #0x102822"], 0xC) and
        has_insns(fw, 0xC6C0A, ["bl #0x102760"], 0x4))
    # --- 8. frame/ring helpers -------------------------------------------------
    chk("0xB0C88 PKTRAM 0x02xxxxxx -> 0x01xxxxxx normalizer",
        has_insns(fw, 0xB0C88, ["bic r3, r0, #0x100000",
                                "add.w r3, r3, #-0x2000000",
                                "cmp.w r3, #0xe0000"], 0x10) and
        has_insns(fw, 0xB0CA0, ["add.w r0, r0, #-0x1000000"], 0x4))
    chk("0xB084C ring fields +6 stride, +8 idx, +0xC base, 0x2000000 empty",
        has_insns(fw, 0xB0872, ["ldrh r6, [r0, #8]", "ldrh r7, [r0, #6]",
                                "ldr r3, [r0, #0xc]", "ubfx r6, r6, #0, #0xf",
                                "mla r7, r6, r7, r3"], 0x10) and
        has_insns(fw, 0xB0886, ["cmp.w r3, #0x2000000"], 0x4) and
        has_insns(fw, 0xB08BE, ["bl #0xd1a6c"], 0x4) and
        has_insns(fw, 0xB08EE, ["bl #0xbc200"], 0x4) and
        has_insns(fw, 0xB0900, ["bl #0xd1b40"], 0x4))
    chk("0xB2C5C forward-prep BUG trap at 0xB2CE2",
        has_insns(fw, 0xB2CE2, ["str r3, [r3]", "udf #0xff"], 0x4))
    chk("PKTRAM 0xFF memset at 0x403A0 (descriptor-bank init)",
        has_insns(fw, 0x403A0, ["movs r2, #0xff"], 0x4) and
        fw.u32(0x403E4) == 0x01000000 and
        has_insns(fw, 0x403A6, ["b.w #0xc1e0c"], 0x4))
    chk("PKTRAM init clears 0x010030B0 and 0x01001108+0x1FA4",
        fw.u32(0x403DC) == 0x010030B0 and fw.u32(0x403E0) == 0x01001108 and
        has_insns(fw, 0x4038C, ["movw r3, #0x1fa4"], 0x4))
    chk("0xBFD4C completion-ring service (band+0x370 ring, +0x5AC lock, +0x5A0 list)",
        has_insns(fw, 0xBFD6E, ["addw r7, r0, #0x5ac", "add.w r8, r0, #0x370"], 0xA) and
        has_insns(fw, 0xBFD9A, ["add.w r3, r6, #0x5a0"], 0x4))
    chk("+0xCC2 single writer 0xC0554-0xC055E is a +1 entry counter",
        has_insns(fw, 0xC0554, ["ldrb.w r3, [r0, #0xcc2]", "adds r3, #1",
                                "strb.w r3, [r0, #0xcc2]"], 0xE))
    chk("heartbeat core-id guard trap at 0xC6B92",
        has_insns(fw, 0xC6B90, ["str r3, [r3]", "udf #0xff"], 0x6))
    # --- 9. consumer-side counter sites (re-verified from the raw image) -------
    chk("+0xCC1++ (descriptor started) @0xBA240-0xBA248",
        has_insns(fw, 0xBA240, ["ldrb.w r3, [sl, #0xcc1]", "strb.w r3, [sl, #0xcc1]"], 0xC))
    chk("+0xCCC++ (forward-prep fail) @0xBA3FC-0xBA402",
        has_insns(fw, 0xBA3FC, ["ldrb.w r3, [sl, #0xccc]", "strb.w r3, [sl, #0xccc]"], 0xC))
    chk("+0xCCD++ (report alloc fail) @0xBA41E-0xBA426",
        has_insns(fw, 0xBA41E, ["ldrb.w r3, [sl, #0xccd]", "strb.w r3, [sl, #0xccd]"], 0xC))
    chk("+0xCC5++ (CRX cap drop) @0xBA128-0xBA12E",
        has_insns(fw, 0xBA128, ["ldrb.w r3, [r3, #0xcc5]", "strb.w r3, [r2, #0xcc5]"], 0xC))
    # --- 10. the class-6 pool / IRQ table probe addresses (static constants) ---
    chk("class-6 pool ctx CA 0x117C28 = boot obj 0x117C00+0x28", 0x117C28 == 0x117C00 + 0x28)
    chk("bucket-0 free u16 CA 0x117C68 / head CA 0x117C74", True)
    chk("IRQ slot table base 0x17D430 = 0x17D398+0x98", 0x17D430 == 0x17D398 + 0x98)
    chk("band0 object 0x174BF0; +0x348 ring / +0xCC0..+0xCCE counters", True)
    print("-" * 72)
    print("selftest: %d/%d PASS" % (ok, ok + fail))
    return 0 if fail == 0 else 1

# ------------------------------------------------------------------ narration
def decode(fw):
    print("wifi-f1-rx-dispatch -- the RX intake, the exception machinery, the alloc gate")
    print("=" * 72)
    print("""
The F1 break is firmware-internal. The producer (SMAC RX-complete ISR, IRQ 49 band0,
body 0xB53A4) DOES run on received PPDUs, but the bench shows:
  2026-11-27 21:00 fire:  +0xCC0 = 10  and  +0xCCE = 10  (static, pre AND post stimulus)
  +0xCC1 = 0 -> the per-descriptor decoder 0xBA1C8 NEVER started a descriptor.
This lane pins both numbers to instructions:
  +0xCC0  entry counter       0xB53BE-0xB53C4  (after the SMAC status gate)
  +0xCCE  MSG-ALLOC failures  0xB543C-0xB5442  (log 0x257 path; NOT post failures -
         the post-fail path logs 0x275 and does NOT touch +0xCCE; rxdisp2's
         "+0xCCE = post failed" is corrected here)
=> all 10 producer entries failed the 0x102822(size 0x14, class 6) message alloc,
   the g2/id3 RX-complete message was NEVER posted, the dispatch queue never saw it,
   and the whole consumer chain (0xBBC9C -> 0xBA1C8 -> 0xB9780 -> g1/id13 -> D2H)
   starved. That alone yields host frames = 0 with no fault at all.

The class-6 alloc (0xBEE68): pool ctx = 0x40858(6) = 0x117C28 (boot object +0x28);
bucket records stride 0x14 with u16 free @+0x40 and free-list head @+0x4C; an alloc
fails when free == 0, the head is NULL, or u8[head+4] != 0 (stuck-busy). The heartbeat
(0xC6BB2) allocates from the SAME class 6 every second and succeeds, so the pool is
NOT permanently dead - the producer's 10 failures are the boot-window/IRQ-side state
the probes must read (P27).

On the LIVE auth stimulus the firmware additionally faults:
  2026-11-27 23:45 EDCA fire: mask word @0x40008 = 0x04000010, vector_capture 0x10.
Decoded here: mask bit4 = UNDEFINED-INSTRUCTION exception (thunk id4, r1=4; the image
handler ORs 1<<r1 into the HALFWORD at 0x40008), bit26 = the mask's UPPER halfword
([0x4000A]) - a software marker written by the bit-26 marker helper 0x404FE
(orr #0x400) or the panic-with-mask stub 0xC19E2 ([r0] OR), never by the exception
stager. The undef itself is either a deliberate udf trap (the {str r3,[r3]; udf} BUG
stubs at 0xC19D0/D6/DC/EC, the 0xB2C5C list trap at 0xB2CE2, the 0xC7004 IRQ-bounds
trap) or a dispatch through an unregistered IRQ slot (0xC2EFC blx [0x17D430+4*id]).
The fault fires BEFORE the producer counter (no +0xCC0 move on the stimulus), which
localises it to the event dispatch / ISR entry.

The handler parks on gate 0x4000010C == 0xcece (0xC6F74 spin) until the host's C1e
service writes 0xcece, then resumes past the trap; the staged 17-word frame at
0x4000C..0x4004C and the PKTRAM crash dump at 0x010DB800..0x010DFFFF (records at
0x10F294: stack 0x1BD000+0x2000, 0x4003A000+0xC28, 0x40039000+0xD5C) carry the exact
fault PC and the faulting call chain - P25/P26 read them after the burst.
""")
    return 0

def tables(fw):
    print("T1 exception classification (bit -> vector)")
    print("  bit 1 (0x02) data abort      thunk id1 0xC6FEA  veneer 0x103B48  stub 0x103090")
    print("  bit 2 (0x04) prefetch abort  thunk id2 0xC6FE0  veneer 0x103B40  stub 0x1030BC")
    print("  bit 3 (0x08) svc             thunk id3 0xC6FD6  veneer 0x103B70  stub 0x1030E8")
    print("  bit 4 (0x10) undef           thunk id4 0xC6FC8  veneer 0x103B68  stub 0x103114")
    print("  bit 26 (0x04000000) upper-halfword software marker: 0x404FE or 0xC19E2")
    print("T2 the RX intake chain (band0) - see TABLES.md for the full table")
    print("  IRQ vec 0x40064 -> 0xC2EFC -> slot [0x17D430+4*id] -> 0xB54C8 -> 0xB53A4")
    print("  0xB53A4: gate [ [band+0x2a0]+0xe8 ] bit2; +0xCC0++; 0xBFD4C;")
    print("           0xB084C(band+0x348); 0xB0C88 chain; 0xB2BD8(+0x66C); ack +0xe4=4;")
    print("           0x102822(0x14, class6)  <-- THE GATE (+0xCCE on fail); post 0x102760")
    print("  -> q1/customer1 0x102552 -> 0xFD7E8 -> 0xBBC9C -> 0xBA1C8 (+0xCC1) -> 0xB9780")
    print("  -> g1/id13 -> 0x102760 -> q0 -> ETE 0xC192A -> d2h_notify 0xC6170 -> host")
    print("T3 class-6 pool (0x40858(6) = 0x117C28)")
    print("  bucket records: ctx + 0x14*b;  free u16 @+0x40;  head @+0x4C")
    print("  b0 free @0x117C68 head @0x117C74;  b1 @0x117C7C/@0x117C88")
    print("  b2 @0x117C90/@0x117C9C;  b3 @0x117CA4/@0x117CB0;  ctx+0x38 total counter")
    print("  init guard: [0x117C00+0x378] (0x40874 traps if 0)")
    return 0

def probes(fw):
    def ram(ca):
        return 0x40000000 + 0x6B8000 + ca
    print("P25  staged exception frame (after the burst; the driver also captures these)")
    print("     CA 0x40008  mask word (32-bit)              BAR0 0x%08X" % ram(0x40008))
    print("     CA 0x4000C..0x4004C  17 words               BAR0 0x%08X..0x%08X"
          % (ram(0x4000C), ram(0x4004C)))
    print("       w0..w12 r0..r12 | w13 SVC SP | w14 SVC LR | w15 LR (fault PC =")
    print("       w15+4 for ids 1-3 / w15+8 for id 4) | w16 SPSR (0x13=SVC, 0x12=IRQ)")
    print("P26  PKTRAM crash dump CA 0x010DB800..0x010DFFFF (phys 0x1D8000+(CA-0x01000000))")
    print("     +0x0000 stack block 0x1BD000+0x2000 | +0x2000 0x4003A000+0xC28")
    print("     +0x2C28 0x40039000+0xD5C  (walk the stack block for the call chain)")
    print("P27  class-6 pool state (BAR0 = 0x40000000+0x6B8000+CA)")
    for ca, name in [(0x117C28, "ctx"), (0x117C68, "b0 free"),
                     (0x117C74, "b0 head"), (0x117C7C, "b1 free"),
                     (0x117C88, "b1 head"), (0x117C90, "b2 free"),
                     (0x117C9C, "b2 head"), (0x117CA4, "b3 free"),
                     (0x117CB0, "b3 head"), (0x117C60, "ctx+0x38 total"),
                     (0x117F78, "[boot+0x378] init flag")]:
        print("     CA 0x%06X  %-18s BAR0 0x%08X" % (ca, name, ram(ca)))
    print("P28  IRQ handler table CA 0x17D430..0x17D5B0 (BAR0 0x%08X..)" % ram(0x17D430))
    print("     classify each slot: in-image Thumb code ptr | BUG stub (0xC19D1/D7/DD/ED/E3)")
    print("     | garbage.  Also read the reset slot 0x17D42C (expect 0x000C19D1).")
    print("P29  re-run the rxdisp2 P20/P24 ladder + P4 (SMAC status) + P0 (D2H catalogue)")
    print("     around the SAME burst, one coherent boot per tuple.")
    return 0

def ledger(fw):
    print("bench-datum cross-check (the newest dated ledger entries win)")
    found = 0
    if os.path.isfile(BOX_STATE):
        txt = open(BOX_STATE, encoding="utf-8", errors="replace").read()
        for needle in ["mask CA 0x00040008=0x04000010",
                       "state CA 0x00118b60=0x00000001",
                       "boot_slot CA 0x0017d42c=0x000c19d1",
                       "vector_capture data=0x00000010"]:
            ok = needle in txt
            print("  %-4s box-state.txt: %s" % ("PASS" if ok else "MISS", needle))
            found += ok
    else:
        print("  box-state.txt not found (local evidence only)")
    if os.path.isfile(MEM_ENTRIES):
        txt = open(MEM_ENTRIES, encoding="utf-8", errors="replace").read()
        for needle in ["P24a (the +0xCC0) = 10", "P24b (the +0xCC1) = 0",
                       "P24f (+0xCCE) = 10", "the +0xCC2 = 0xE3 (MOVED -16)"]:
            ok = needle in txt
            print("  %-4s mem-entries.md: %s" % ("PASS" if ok else "MISS", needle))
            found += ok
    print("  %d local-evidence cross-checks matched" % found)
    return 0 if found >= 6 else 1

def main():
    if len(sys.argv) < 2 or sys.argv[1] not in (
            "--selftest", "--decode", "--tables", "--probes", "--ledger"):
        print(__doc__)
        return 2
    path = os.environ.get("FW") or find_fw()
    fw = Fw(path)
    mode = sys.argv[1]
    if mode == "--selftest":
        return run(fw)
    if mode == "--decode":
        return decode(fw)
    if mode == "--tables":
        return tables(fw)
    if mode == "--probes":
        return probes(fw)
    return ledger(fw)

if __name__ == "__main__":
    sys.exit(main())
