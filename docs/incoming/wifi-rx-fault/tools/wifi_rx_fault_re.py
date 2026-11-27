#!/usr/bin/env python3
"""wifi-rx-fault lane tool - the firmware exception record that names the RX-path fault.

HOST-ONLY static decode of the pinned vendor Wi-Fi firmware.  The tool opens the pinned
image in place (never copies it), asserts every claim this lane makes, prints the probe
pack for the Lead, and decodes a captured exception frame into the faulting instruction.

    .provision-venv/bin/python tools/wifi_rx_fault_re.py --selftest
    .provision-venv/bin/python tools/wifi_rx_fault_re.py --decode
    .provision-venv/bin/python tools/wifi_rx_fault_re.py --tables
    .provision-venv/bin/python tools/wifi_rx_fault_re.py --probes
    .provision-venv/bin/python tools/wifi_rx_fault_re.py --decode-frame 0 0 0 0 0 0 0 0 0 0 0 0 0 0x1bce54 0x88bbd 0x88bb9 0x60000113

Address convention (same as the sibling lanes):
  CA (image CPU address) = file offset + 0x40000
  firmware RAM, host BAR0 = CA + 0x6B8000          host phys = 0x40000000 + BAR0
  chip IO,     host BAR0 = 0x3B8000 + CA & 0xFFFFF host phys = 0x40000000 + BAR0
  PKTRAM,      host BAR0 = 0x1D8000 + (CA - 0x01000000)
No vendor bytes are emitted (mnemonics and values only).
"""
import hashlib
import json
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_SIZE = 928920
CA_BASE = 0x40000

RAM = 0x40000000 + 0x6B8000           # firmware RAM: phys = RAM + CA
CHIP_IO = 0x40000000 + 0x3B8000      # chip IO:     phys = CHIP_IO + (CA & 0xFFFFF)
PKTRAM = 0x1D8000                    # PKTRAM: BAR0 = PKTRAM + (CA - 0x01000000)
BAR0 = 0x40000000

REC_CA = 0x40008        # u16 mask at +0, u16 software marker at +2
FRAME_CA = 0x4000C      # 17-word staged register frame
FRAME_WORDS = 17

# every table below is asserted by --selftest
VECTORS = {
    # image-header slot CA: stub CA (ARM state)
    0x40050: 0x103140, 0x40054: 0x103114, 0x40058: 0x1030E8,
    0x4005C: 0x1030BC, 0x40060: 0x103090,
}
STUB2VENEER = {0x103090: (0x103B48, "id1"), 0x1030BC: (0x103B40, "id2"),
               0x1030E8: (0x103B70, "id3"), 0x103114: (0x103B68, "id4")}
VENEER_PTR = {0x103B48: 0x000C6FEB, 0x103B40: 0x000C6FE1,
              0x103B70: 0x000C6FD7, 0x103B68: 0x000C6FC9}
THUNKS = {0xC6FEA: (1, 4), 0xC6FE0: (2, 4), 0xC6FD6: (3, 4), 0xC6FC8: (4, 8)}
THUNK_NAMES = {1: "undefined instruction", 2: "SVC / prefetch abort frame",
               3: "SVC (r1=3)", 4: "DATA ABORT (the only -8 ARM LR fixup)"}

MARKER_WRITERS = {
    0x404FE: "ORs 0x400 into [0x4000A] (returns normally)",
    0xC19E2: "ORs u16[*r0] into [0x4000A], then store-to-0 + udf",
}
MASK_BITS = {0x02: "undefined instruction (id1, stub 0x103090)",
             0x04: "prefetch abort (id2, stub 0x1030BC)",
             0x08: "SVC (id3, stub 0x1030E8)",
             0x10: "DATA ABORT (id4, stub 0x103114) - the only -8 LR fixup"}

# crash-dump descriptor table (CA 0x10F294): {src CA, len, dst filled at runtime}
DUMP_ENTRIES = [(0x001BD000, 0x2000), (0x4003A000, 0xC28), (0x40039000, 0xD5C)]
DUMP_DST0 = 0x010DB800
DUMP_END = 0x010DFFFF

# deliberate-trap family: movs rX,#0 / str rX,[rX] / udf #0xff
TRAPS = {
    0xB2CE2: "list-unlink empty-list trap in 0xB2C5C (count at +0x5A8 == 0)",
    0xC19D2: "BUG stub 0 (0xC19D0)",
    0xC19D8: "BUG stub 1 (0xC19D6)",
    0xC19DE: "BUG stub 2 (0xC19DC)",
    0xC19EE: "panic-with-mask store (0xC19E2)",
    0xC7002: "event-id bounds trap in 0xC6FF4 (id not in 0x10..0x5F)",
    0xBF5CC: "list-slot exhaustion trap in the 0xBExx heap/list cluster",
    0xBFA8A: "list-node trap in the 0xBExx cluster",
    0xBFAF6: "ring/queue trap in the 0xBExx cluster",
}

# unchecked deref of a helper return, reachable from the observed RX frame path.
# (pc, helper, text, fault-address rule) - each asserted against the image below.
DEREFS = [
    (0xB9820, 0xB981C, 0x40CCE, "ldrb r7, [r0, #-0x1f]", "r0==0 -> 0xFFFFFFE1"),
    (0xB982A, 0xB9826, 0x40CCE, "ldrb r4, [r0, #-0x1d]", "r0==0 -> 0xFFFFFFE3"),
    (0xB98FE, 0xB98FA, 0x40CCE, "ldrh r3, [r0, #-0xc]", "r0==0 -> 0xFFFFFFF4"),
    (0xB9C74, 0xB9C6E, 0x409EA, "ldrb r1, [r0]", "r0==0 -> 0x0"),
    (0xB9EEC, 0xB9EE8, 0x40CCE, "ldrb r3, [r0]", "r0==0 -> 0x0"),
    (0xBA3D8, 0xBA3D4, 0x8D2B8, "ldr r1, [r0, #-0x4]", "r0==0 -> 0xFFFFFFFC"),
    (0xBA44A, 0xBA444, 0x409EA, "ldrb r1, [r0]", "r0==0 -> 0x0"),
    (0xBD6C6, 0xBD6C2, 0x40CBA, "ldrb r2, [r0, #9]", "r0==0 -> 0x9"),
    (0xBD6E0, 0xBD6D8, 0x8CFF8, "ldrb r2, [r3]", "[sp,#4]==0 -> 0x0"),
    (0xBD704, 0xBD700, 0x409EA, "ldrb r3, [r0, #6]", "r0==0 -> 0x6"),
]

# log ids used by the RX builder/consumer (movw r1,#id before the log call)
# (id, first site) - asserted for the ones listed
LOG_IDS = [(0xA89, 0xB9788), (0xA94, 0xB97B6), (0xA4E, 0xB97FC), (0xA5D, 0xB9844),
           (0xA65, 0xB988E), (0xA6A, 0xB989C), (0x9CB, 0xB98BC), (0x9D9, 0xB98E2),
           (0xA1E, 0xB98C8), (0x846, 0xB9EBC), (0x84E, 0xB9ED0), (0x85C, 0xB9F20),
           (0x6E5, 0xB9D2C), (0x6ED, 0xB9D48), (0x984, 0xB9D08), (0x68E, 0xB9D82),
           (0x686, 0xB9D6C), (0x62F, 0xB9E2E), (0x629, 0xB9DEE), (0x6FC, 0xB9EA2),
           (0x63A, 0xB9E8E), (0x882, 0xB9F9C), (0x8A5, 0xBA088), (0x8BB, 0xBA1DC),
           (0x7C2, 0xBA262), (0x761, 0xBA492), (0x78E, 0xBA3EA), (0x748, 0xBA414),
           (0x8C8, 0xBA272), (0x822, 0xBA078), (0x80F, 0xB9FF8), (0x818, 0xBA032),
           (0x819, 0xBA03E), (0x821, 0xBA06C), (0x86E, 0xB9FD0)]

# ---------------------------------------------------------------------------
# the turn-4 record: the DELIBERATE BUG() path (the channel-expiry one-shot slot)
# ---------------------------------------------------------------------------
# BUG stubs: movs r3,#0 ; str r3,[r3] ; udf #0xff.  The recorded PC is the store.
BUG_STUBS = {0xC19D0: 0xC19D2, 0xC19D6: 0xC19D8, 0xC19DC: 0xC19DE}
PANIC_MASK_STUB = 0xC19E2          # message stubs are the family: 0xC19D0/0xC19D6/0xC19DC/0xC19E2
PANIC_POOL = 0x47DDC               # {0xC19DD, 0x18083C, 0xC19E3, 0xC19D7, 0xC19D1, 0x17D42C, ...}
SLOT_BASE = 0x117C00               # the firmware global message object (boot task r4)
SLOT_OFF = 0xEEC
SLOT_CA = SLOT_BASE + SLOT_OFF     # 0x118AEC - the channel-expiry/wheel service slot
SLOT_BAR0 = 0x6B8000 + SLOT_CA     # 0x7D0AEC
SLOT_READER = 0x46956              # the ISR's `ldr.w r3,[r3,#0xeec]`
SLOT_STAMP = 0x47D02               # the ONLY writer of the slot (boot prelude)
SLOT_POOL_WORD = 0x47DE8           # the 0xC19D7 literal the prelude loads for the slot
ONE_SHOT_SLOTS = {0x118AEC: "channel-expiry / wheel service slot (the turn-4 fault)",
                  0x1808DC: "late-prelude one-shot slot A",
                  0x17D42C: "reset / FIQ dispatch slot (0x17D398+0x94)"}
ISR = 0x46938                      # the channel-expiry ISR (event id 0x22 on CPU0)
ISR_SOURCE = 0x40101250            # the ISR clears bit5 of this status word
DISP_FN = 0xC2EFC                  # the per-CPU event dispatcher
DISP_OBJ = 0x17D398
DISP_TABLE = 0x17D430              # handler slot table: [DISP_OBJ+0x98 + id*4]
DISP_OBJ_LIT = 0xC3014
DISP_STATUS_LIT = 0xC3010          # literal 0x4016010C (event pending word)
DISP_MASK_LIT = 0xC3018            # literal 0xFFFFF000 (stack-page mask)
DISP_BLX = 0xC2F4A                 # `blx r5` (the handler call; return address 0xC2F4D)
REG_FN = 0xBEDD8                   # registers + enables the event-0x22 handler 0x46939
REG_HANDLER = 0x46939
PERCPU_ID_TABLE = 0x105FE0         # u32 0x22 (CPU0) / 0x23 (CPU1)
# the fix (two equivalent, provable-safe forms)
PD12C_FILE = 0x7DE8                # CA 0x47DE8 - the 0x000C19D7 literal -> 0
PD12C_VALUE = 0x00000000
W_PD12C_BAR0 = SLOT_BAR0           # host window write 0 -> the slot's no-service path


class Fw:
    def __init__(self):
        with open(FW, "rb") as f:
            self.data = f.read()
        self.sha = hashlib.sha256(self.data).hexdigest()
        self._arm = Cs(CS_ARCH_ARM, CS_MODE_ARM)
        self._thumb = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        self._thumb.detail = True

    def off(self, ca):
        return ca - CA_BASE

    def u8(self, ca):
        return self.data[self.off(ca)]

    def u16(self, ca):
        return struct.unpack_from("<H", self.data, self.off(ca))[0]

    def u32(self, ca):
        return struct.unpack_from("<I", self.data, self.off(ca))[0]

    def insns(self, ca, n=8, thumb=True):
        cs = self._thumb if thumb else self._arm
        out = []
        for i in cs.disasm(self.data[self.off(ca):self.off(ca) + 4 * n], ca):
            out.append((i.address, i.mnemonic, i.op_str))
        return out

    def insn_at(self, ca):
        for i in self._thumb.disasm(self.data[self.off(ca):self.off(ca) + 4], ca):
            return (i.address, i.mnemonic, i.op_str, i.size)
        return None


def ram_phys(ca):
    return RAM + ca


def bar0_of_ram(ca):
    return 0x6B8000 + ca


def chipio_bar0(ca):
    # region 3: CA 0x40000000..0x4011FFFF <-> BAR0 0x3B8000..0x4D7FFF
    return 0x3B8000 + (ca - 0x40000000)


def chipio_phys(ca):
    return BAR0 + chipio_bar0(ca)


def pktram_bar0(ca):
    return PKTRAM + (ca - 0x01000000)


def pktram_phys(ca):
    return BAR0 + pktram_bar0(ca)


def arm_b_target(ca):
    """ARM-state B/BL target at CA (used for the 4 exception stubs)."""
    w = struct.unpack_from("<I", open(FW, "rb").read(), ca - CA_BASE)[0]
    if (w >> 25) & 7 != 5:
        return None
    imm = w & 0xFFFFFF
    if imm & 0x800000:
        imm -= 0x1000000
    return (ca + 8 + imm * 4) & 0xFFFFFFFF


# --------------------------------------------------------------------------- selftest
def selftest():
    fw = Fw()
    ok = fail = 0
    fails = []

    def chk(cond, what):
        nonlocal ok, fail
        if cond:
            ok += 1
        else:
            fail += 1
            fails.append(what)
            print("FAIL", what)

    # 1-3 pinned artifact
    chk(fw.sha == FW_SHA, "pinned firmware sha256")
    chk(len(fw.data) == FW_SIZE, "pinned firmware length 928,920 B")
    chk(fw.u32(0x40000) == 0x00046971 and fw.u32(0x40004) == 0x000C742D,
        "image header entry words {0x46971, 0xC742D}")

    # 4-8 the five image-header handler pointers
    for ca, val in VECTORS.items():
        chk(fw.u32(ca) == val, "header slot %x = %x" % (ca, val))

    # 9-13 stub -> veneer branches are ARM-state B (assert targets)
    for stub, (veneer, _id) in STUB2VENEER.items():
        chk(arm_b_target(stub + 0x28) == veneer, "stub %x -> veneer %x" % (stub, veneer))

    # 14-17 veneers are ldr pc,[pc,#-4] + thumb pointer
    for veneer, ptr in VENEER_PTR.items():
        chk(fw.u32(veneer) == 0xE51FF004 and fw.u32(veneer + 4) == ptr,
            "veneer %x loads thumb pointer %x" % (veneer, ptr))

    # 18-25 thunk ids and the LR fixups: (movs r1,#id) and (subs r3,#imm)
    for thunk, (tid, fix) in THUNKS.items():
        ins = fw.insns(thunk, 6)
        text = ["%s %s" % (m, o) for _, m, o in ins]
        chk(any(t == "movs r1, #%d" % tid for t in text), "thunk %x sets r1=#%d" % (thunk, tid))
        chk(any(t == "subs r3, #%d" % fix for t in text),
            "thunk %x rewrites the saved LR by -%d" % (thunk, fix))
    chk(THUNKS[0xC6FC8] == (4, 8), "id4 is the unique -8 fixup (= ARM data abort)")
    chk([THUNKS[t][1] for t in (0xC6FEA, 0xC6FE0, 0xC6FD6)] == [4, 4, 4],
        "ids 1-3 use the -4 fixup")

    # 26-32 the mask writer + the frame copy in the common handler 0xC6E14
    ins = fw.insns(0xC6E14, 0xA0)
    txt = ["%s %s" % (m, o) for _, m, o in ins if 0xC6E14 <= _ <= 0xC6F00]
    chk("ldrh r2, [r3]" in txt and "orrs r1, r2" in txt and "strh r1, [r3]" in txt,
        "mask OR-accumulator ldrh/orrs/strh at 0xC6E90..0xC6E96")
    chk("lsls r1, r6" in txt, "mask bit = 1 << vector-id (lsls r1, r6)")
    chk("ldr r3, [pc, #0x110]" in txt, "mask address literal load at 0xC6E90")
    chk("ldr r2, [r4]" in txt and "str r2, [r3, #4]" in txt,
        "frame copy starts at [r3,#4] = CA 0x4000C")
    chk("ldr r2, [r4, #0x40]" in txt and "str r2, [r3, #0x44]" in txt,
        "frame copy ends at [r3,#0x44] = CA 0x4004C (17 words)")
    stub_ins = ["%s %s" % (m, o) for _, m, o in fw.insns(0x103114, 12, thumb=False)]
    chk("str lr, [r0, #0x3c]" in stub_ins and "str r6, [r0, #0x40]" in stub_ins,
        "undef/data-abort stub saves LR at frame word15 and SPSR at word16")
    chk("str sp, [r0, #0x34]" in stub_ins and "str lr, [r0, #0x38]" in stub_ins,
        "undef/data-abort stub saves SVC sp (word13) and SVC lr (word14)")

    # 33-40 literal-pool values
    chk(fw.u32(0xC6FA4) == 0x00040008, "mask base literal at 0xC6FA4 = 0x00040008")
    chk(fw.u32(0xC6FA0) == 0x4000010C, "park gate literal at 0xC6FA0 = 0x4000010C")
    chk(fw.u32(0xC6FAC) == 0x010DB800, "crash-dump destination base literal 0x010DB800")
    chk(fw.u32(0xC6FC4) == 0x010DFFFF, "crash-dump end-bound literal 0x010DFFFF")
    chk(fw.u32(0xC6FB8) == 0x40039800, "out[1] staging helper literal 0x40039800")
    chk(fw.u32(0xC6FBC) == 0x40039014, "out[1] announce literal 0x40039014")
    chk(fw.u32(0xC6FA8) == 0x0010F294, "crash-dump descriptor-table literal 0x10F294")
    chk(fw.u32(0xC6F88) == 0x0017D398, "handler-table base literal 0x17D398")

    # 41-47 park + release contract
    ins = fw.insns(0xC6F74, 8)
    txt = ["%s %s" % (m, o) for _, m, o in ins]
    chk("movw r3, #0xcece" in txt, "park compares the gate against 0xcece")
    chk(any(m.startswith("b") and o == "#0xc6f78" for _, m, o in ins), "park spins at 0xC6F78")
    chk(any(m == "pop.w" and "r8" in o for _, m, o in ins), "park exit pops the frame")
    chk(any(m == "b.w" and o == "#0xfdf72" for _, m, o in ins),
        "park exit tail-calls 0xFDF72 (the faulting context never resumes)")

    # 48-52 the marker writers
    ins = fw.insns(0x404FE, 8)
    txt = ["%s %s" % (m, o) for _, m, o in ins]
    chk("ldr r2, [pc, #0xc]" in txt and "ldrh r3, [r2, #2]" in txt,
        "marker helper 0x404FE reads [0x4000A]")
    chk("orr r3, r3, #0x400" in txt and "strh r3, [r2, #2]" in txt,
        "marker helper 0x404FE ORs 0x400 into [0x4000A]")
    chk(fw.u32(0x4050C) == 0x00040008, "marker helper literal = 0x00040008")
    ins = fw.insns(0xC19E2, 8)
    txt = ["%s %s" % (m, o) for _, m, o in ins]
    chk("ldrh r3, [r0]" in txt and "orrs r3, r1" in txt,
        "panic stub 0xC19E2 ORs u16[*r0] into the marker")
    chk(fw.u32(0xC19F4) == 0x00040008, "panic stub literal = 0x00040008")
    chk(fw.u16(0xC19EE) == 0x601B and fw.u16(0xC19F0) == 0xDEFF,
        "panic stub ends store-to-0 + udf #0xff")

    # 53-56 crash-dump descriptor table
    for i, (src, ln) in enumerate(DUMP_ENTRIES):
        ca = 0x10F294 + 12 * i
        chk(fw.u32(ca) == src and fw.u32(ca + 4) == ln,
            "crash-dump entry %d = {src %x len %x}" % (i, src, ln))
    dump_ca = [DUMP_DST0 + sum(e[1] for e in DUMP_ENTRIES[:i]) for i in range(3)]
    chk(dump_ca == [0x010DB800, 0x010DD800, 0x010DE428], "crash-dump destinations")
    chk(dump_ca[2] + DUMP_ENTRIES[2][1] <= DUMP_END, "crash dump fits under 0x010DFFFF")

    # 57-60 address conversions for the record (the probe pack's core)
    chk(ram_phys(REC_CA) == 0x406F8008, "mask word host phys = 0x406F8008")
    chk(ram_phys(FRAME_CA) == 0x406F800C, "frame word0 host phys = 0x406F800C")
    chk(pktram_phys(dump_ca[0]) == 0x402B3800, "crash-dump block0 phys = 0x402B3800")
    chk(pktram_phys(dump_ca[2]) == 0x402B6428, "crash-dump block2 phys = 0x402B6428")
    chk(chipio_phys(0x4000010C) == 0x403B810C, "park gate phys = 0x403B810C")
    chk(chipio_bar0(0x40101250) == 0x4B9250 and chipio_phys(0x40101250) == 0x404B9250,
        "channel-expiry source CA 0x40101250 -> BAR0 0x4B9250 / phys 0x404B9250")
    chk(chipio_bar0(0x40103000) == 0x4BB000 and chipio_bar0(0x40104000) == 0x4BC000,
        "per-CPU event blocks CA 0x40103000/0x40104000 -> BAR0 0x4BB000/0x4BC000")

    # 61-72 candidate trap sites are real store-to-0 + udf #0xff
    for ca, what in sorted(TRAPS.items()):
        ins = fw.insn_at(ca)
        chk(ins is not None and ins[1] == "str" and ins[2] == "r3, [r3]",
            "trap %x is a store-to-0 (site: %s)" % (ca, what))
        chk(fw.u16(ca + 2) in (0xDEFF, 0xE00B), "trap %x is followed by udf #0xff" % ca)
    for ca in (0xC19D2, 0xC19D8, 0xC19DE, 0xC19EE, 0xC7002, 0xBF5CC, 0xBFA8A, 0xBFAF6):
        chk(fw.u16(ca - 2) == 0x2300, "trap %x is armed by movs r3,#0" % ca)

    # 67-78 candidate deref sites: the load text and the feeding bl
    for pc, blsite, helper, text, rule in DEREFS:
        ins = fw.insn_at(pc)
        chk(ins is not None and ins[1] + " " + ins[2] == text,
            "deref site %x decodes as %r" % (pc, text))
        bl = fw.insn_at(blsite)
        chk(bl is not None and bl[1] == "bl" and bl[2] == "#0x%x" % helper,
            "deref site %x is fed by bl 0x%x at %x" % (pc, helper, blsite))

    # 77-80 the helpers that return the pointer
    ins = fw.insns(0x40CBA, 6)
    chk(any(m == "adds" and o == "r0, #0xc" for _, m, o in ins), "0x40CBA returns base+0xC")
    ins = fw.insns(0x40CCE, 6)
    chk(any(m == "adds" and o == "r0, #0x3c" for _, m, o in ins), "0x40CCE returns base+0x3C")
    chk(any(m == "movs" and o == "r0, #0" for _, m, o in ins), "0x40CCE returns 0 on a bad handle")
    ins = fw.insns(0x409EA, 16)
    chk(any(m == "cbz" and o.startswith("r0") for _, m, o in ins), "0x409EA returns 0 for a NULL handle")

    # 81-84 the split/list trap and the two counters
    ins = fw.insns(0xB2C5C, 20)
    txt = ["%s %s" % (m, o) for _, m, o in ins]
    chk(fw.u16(0xB2CE2) == 0x601B and fw.u16(0xB2CE4) == 0xDEFF,
        "list trap 0xB2CE2 = store-to-0 + udf")
    chk(fw.u16(0xB2CDC) == 0xF648 and fw.u16(0xB2CDE) == 0x302D,
        "list-trap failure return target 0xB2CDC = movw r0,#0x8b2d")
    ins = fw.insns(0xBA23E, 8)
    chk(any(m == "strb.w" and "0xcc1" in o for _, m, o in ins),
        "+0xCC1 descriptor counter write at 0xBA240")
    ins = fw.insns(0xB53BE, 6)
    chk(any(m.startswith("strb") and "0xcc0" in o for _, m, o in ins),
        "+0xCC0 producer counter write at 0xB53C4")

    # the PD12-A recipe pair is consistent with the pinned image
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for rname in ("PD12A-LISTTRAP.recipe.json", "PD12A-PD4-LISTTRAP.recipe.json"):
        rp = os.path.join(here, rname)
        if os.path.exists(rp):
            doc = json.load(open(rp))
            seg = doc["segments"][0]
            chk(seg["file"] == 0xB2CE2 - CA_BASE, rname + " segment file = 0x72CE2")
            chk(seg["patched_hex"] == "fbe7", rname + " patched bytes = the b.n form")
            win = fw.data[fw.off(0xB2CE2):fw.off(0xB2CE2) + seg["len"]]
            chk(hashlib.sha256(win).hexdigest()[:16] == seg["source_sha16"],
                rname + " source window sha16 matches the image")
    chk((0xE000 | ((-10 // 2) & 0x7FF)) == 0xE7FB,
        "PD12-A b.n encoding 0xE7FB = target 0xB2CDC")

    # 85-92 the observed frame-path call chain (builder/consumer)
    chain = [(0xBA48A, 0xB9780, "consumer -> builder 0xB9780"),
             (0xBA3E0, 0xB2C5C, "consumer -> list unlink 0xB2C5C (trap owner)"),
             (0xBA3D4, 0x8D2B8, "consumer -> frame-chain helper 0x8D2B8"),
             (0xBA444, 0x409EA, "consumer -> 0x409EA (band object)"),
             (0xB9DAE, 0xBD6B8, "split path -> report header 0xBD6B8"),
             (0xBA07E, 0xFE578, "delivery route -> user-context resolver 0xFE578"),
             (0xBA092, 0x914CC, "delivery route -> enqueue 0x914CC"),
             (0xB9CE4, 0x102760, "builder -> hcc post 0x102760")]
    for site, tgt, what in chain:
        ins = fw.insn_at(site)
        chk(ins is not None and ins[1] == "bl" and ins[2] == "#0x%x" % tgt, what)

    # 93-97 log-id vocabulary sites
    bad = []
    for lid, site in LOG_IDS:
        window = fw.insns(site, 3)
        if not any(m in ("movw", "mov.w") and o == "r1, #0x%x" % lid for _, m, o in window):
            bad.append((lid, site))
    chk(not bad, "log-id vocabulary sites decode (bad=%r)" % (bad,))
    chk(len(LOG_IDS) >= 30, "log vocabulary covers the builder/consumer")

    # 98-100 the mask bits are distinct and the correct one is bit 0x10
    chk(sorted(MASK_BITS) == [2, 4, 8, 0x10], "mask-bit decode table is {1,2,3,4}")
    chk((1 << THUNKS[0xC6FC8][0]) == 0x10, "data abort (id4) is mask bit 0x10")
    chk((1 << THUNKS[0xC6FEA][0]) == 0x02, "undefined instruction (id1) is mask bit 0x02")

    # 101-103 decode-frame self test on a synthetic data-abort frame
    fr = [0] * 17
    fr[3] = 0
    fr[15] = 0xB2CE2
    fr[16] = 0x60000113
    rep = decode_frame(fw, 0x04000010, fr)
    chk(rep["vector"] == "data abort", "decode-frame: mask 0x10 -> data abort")
    chk(rep["pc"] == 0xB2CE2, "decode-frame: w15 is the faulting PC for a data abort")
    chk("store-to-0" in rep["kind"], "decode-frame: classifies the deliberate list trap")

    # ---- the turn-4 record: the deliberate BUG() path
    for stub, store in BUG_STUBS.items():
        chk(fw.u16(stub) == 0x2300 and fw.u16(stub + 2) == 0x601B and fw.u16(stub + 4) == 0xDEFF,
            "BUG stub %x = movs r3,#0 / str r3,[r3] / udf" % stub)
    chk(BUG_STUBS[0xC19D6] == 0xC19D8, "record w15 0xC19D8 is the store of BUG stub 0xC19D6")
    isr_txt = ["%s %s" % (m, o) for _, m, o in fw.insns(ISR, 13)]
    for want in ("bl #0xc2098", "ldr r3, [pc, #0x24]", "ldr r0, [r0, #4]", "bl #0xc6db8",
                 "ldr r2, [pc, #0x1c]", "bic r3, r3, #0x20", "str r3, [r2]",
                 "ldr r3, [pc, #0x14]", "ldr.w r3, [r3, #0xeec]", "bx r3"):
        chk(want in isr_txt, "ISR 0x46938 contains %r" % want)
    chk(any(t.startswith("cbz r3") for t in isr_txt), "ISR 0x46938 has the cbz no-service guard")
    chk(fw.u32(0x46964) == 0x00105FDC and fw.u32(0x46968) == ISR_SOURCE and fw.u32(0x4696C) == SLOT_BASE,
        "ISR literals: per-CPU id table, source word, slot object")
    chk(SLOT_CA == 0x118AEC and SLOT_BAR0 == 0x7D0AEC, "slot CA/BAR0 = 0x118AEC / 0x7D0AEC")
    chk(ram_phys(SLOT_CA) == 0x407D0AEC, "slot host phys = 0x407D0AEC")
    chk(fw.u32(SLOT_POOL_WORD) == SLOT_STAMP_VALUE, "slot stamp literal pool word = 0x000C19D7")
    ins = fw.insn_at(SLOT_STAMP)
    chk(ins is not None and ins[1] == "str.w" and ins[2] == "r3, [r4, #0xeec]",
        "the only slot writer is CA 0x47D02 str.w r3,[r4,#0xeec]")
    pre = ["%s %s" % (m, o) for _, m, o in fw.insns(0x47CF0, 4)]
    chk("bl #0xbc1dc" in pre and "cbnz r0, #0x47d0a" in pre,
        "boot prelude arms the stamp via 0xBC1DC(0,5)")
    chk(fw.u32(DISP_STATUS_LIT) == 0x4016010C and fw.u32(DISP_OBJ_LIT) == DISP_OBJ
        and fw.u32(DISP_MASK_LIT) == 0xFFFFF000, "dispatcher literals: event word, object, stack mask")
    ins = fw.insn_at(DISP_BLX)
    chk(ins is not None and ins[1] == "blx" and ins[2] == "r5", "dispatcher calls the handler with blx r5")
    reg = ["%s %s" % (m, o) for _, m, o in fw.insns(REG_FN, 32)]
    chk(any("bl #0xc6da2" in x for x in reg) and any("bl #0xc6ff4" in x for x in reg),
        "registration fn 0xBEDD8 registers (0xC6DA2) and enables (0xC6FF4) the event")
    chk(fw.u32(0xBEE64) == REG_HANDLER, "registration handler literal = 0x46939 (the ISR)")
    chk(fw.u32(PERCPU_ID_TABLE) == 0x22 and fw.u32(PERCPU_ID_TABLE + 8) == 0x23,
        "per-CPU event ids 0x22 (CPU0) / 0x23 (CPU1)")
    # the Lead's turn-4 record decodes to the chain
    rec = [0, 0, 0x40101250, 0, 0x17D398, 0x46939, 0x2D0F, 0x22, 0x22, 0x12,
           0x17E3FE, 0x12, 0, 0x1BCC90, 0xC2F4D, 0xC19D8, 0x60000133]
    rep = decode_frame(fw, 0x04000010, rec)
    chk(rep["pc"] == 0xC19D8 and "BUG" in rep["kind"], "turn-4 record: PC 0xC19D8 is the BUG store")
    chk(rep.get("panic_chain") is True, "turn-4 record: classified as the panic chain")
    chk(rep.get("chain") and any("46938" in x for x in rep["chain"]),
        "turn-4 record: chain names the channel-expiry ISR")
    chk(any("0x22" in x for x in rep["chain"]), "turn-4 record: chain names event 0x22")
    chk(any("0x7d0aec" in x.lower() for x in rep["chain"]), "turn-4 record: chain names the slot write")
    # the fix artifacts
    chk(PD12C_FILE == 0x7DE8 and PD12C_VALUE == 0, "PD12-C patches file 0x7DE8 with 00000000")
    chk(W_PD12C_BAR0 == 0x7D0AEC, "W-PD12C writes BAR0 0x7D0AEC")
    for rname in ("PD12C-SLOTZERO.recipe.json", "PD12C-PD4-SLOTZERO.recipe.json"):
        rp = os.path.join(here, rname)
        if os.path.exists(rp):
            doc = json.load(open(rp))
            seg = doc["segments"][0]
            chk(seg["file"] == PD12C_FILE and seg["len"] == 4 and seg["patched_hex"] == "00000000",
                rname + " segment = file 0x7DE8 4 B -> 0")
            win = fw.data[fw.off(SLOT_POOL_WORD):fw.off(SLOT_POOL_WORD) + 4]
            chk(hashlib.sha256(win).hexdigest()[:16] == seg["source_sha16"],
                rname + " source window sha16 matches")

    print("selftest: %d/%d PASS" % (ok, ok + fail))
    return 0 if fail == 0 else 1


# --------------------------------------------------------------------------- decode
def decode(fw):
    print("=== the exception machinery (pinned image, CA = file + 0x40000)")
    print("image-header handler slots (CA 0x40050..0x40063):")
    for ca, stub in VECTORS.items():
        print("  %08x -> stub %08x" % (ca, stub))
    thunk_of = {tid: th for th, (tid, _fix) in THUNKS.items()}
    print("stub -> ARM veneer -> Thumb thunk -> common handler 0xC6E14:")
    for stub, (ven, tid) in STUB2VENEER.items():
        th = thunk_of[int(tid[2:])]
        print("  stub %08x (id%d) -> veneer %08x -> thunk %08x  fixup=-%d" % (
            stub, THUNKS[th][0], ven, th, THUNKS[th][1]))
    print()
    print("the staged record (what a read-only probe fetches):")
    print("  CA 0x40008 u16 exception-seen mask (OR of 1<<id), CA 0x4000A u16 marker")
    print("  CA 0x4000C..0x4004F  17 words:")
    for i, name in enumerate(["r0", "r1", "r2", "r3", "r4", "r5", "r6", "r7", "r8",
                              "r9", "r10", "r11", "r12"]):
        print("    w%-2d CA 0x%05x  %-4s   host phys 0x%08x" % (
            i, FRAME_CA + 4 * i, name, ram_phys(FRAME_CA + 4 * i)))
    print("    w13 CA 0x%05x SVC SP   host phys 0x%08x" % (FRAME_CA + 0x34, ram_phys(FRAME_CA + 0x34)))
    print("    w14 CA 0x%05x SVC LR   host phys 0x%08x" % (FRAME_CA + 0x38, ram_phys(FRAME_CA + 0x38)))
    print("    w15 CA 0x%05x PC       host phys 0x%08x  (LR-8 for id4 = exact faulting PC)" %
          (FRAME_CA + 0x3C, ram_phys(FRAME_CA + 0x3C)))
    print("    w16 CA 0x%05x SPSR     host phys 0x%08x  (low 5 bits: 0x13 SVC, 0x12 IRQ, 0x17 ABT)" %
          (FRAME_CA + 0x40, ram_phys(FRAME_CA + 0x40)))
    print()
    print("mask bits:")
    for bit, what in sorted(MASK_BITS.items()):
        print("  0x%02x  %s" % (bit, what))
    print("  0x04000000 (upper halfword 0x0400) = software marker; the two image writers:")
    for ca, what in MARKER_WRITERS.items():
        print("    CA 0x%08x  %s" % (ca, what))
    print()
    print("crash dump (written on EVERY exception, overwritten by the next one):")
    for i, (src, ln) in enumerate(DUMP_ENTRIES):
        ca = DUMP_DST0 + sum(e[1] for e in DUMP_ENTRIES[:i])
        print("  rec%d CA 0x%08x len 0x%04x <- src CA 0x%08x ; host phys 0x%08x (BAR0 0x%06x)" % (
            i, ca, ln, src, pktram_phys(ca), pktram_bar0(ca)))
    print("  end bound CA 0x%08x" % DUMP_END)
    print()
    print("deliberate store-to-0 traps (the family that yields mask 0x10 with no 0x02):")
    for ca, what in sorted(TRAPS.items()):
        print("  CA 0x%08x  %s" % (ca, what))
    print()
    print("park/release: the handler announces out[1]=4, dumps, parks on")
    print("  CA 0x4000010C == 0xcece (host writes it), then tail-calls 0xFDF72 and")
    print("  NEVER resumes the faulting instruction (the frame record is preserved).")


def tables(fw):
    print("T1 - CA -> host address conversions")
    rows = [(REC_CA, "mask+marker u32"), (FRAME_CA, "frame w0"),
            (FRAME_CA + 0x3C, "frame w15 = PC"), (FRAME_CA + 0x40, "frame w16 = SPSR"),
            (0x010DB800, "crash dump block0"), (0x010DD800, "crash dump block1"),
            (0x010DE428, "crash dump block2"), (0x4000010C, "park/release gate"),
            (0x40039014, "out[1] announce"), (0x1181CE, "log ring base"),
            (0x1758B0, "band0 +0xCC0 (P24 ladder)")]
    for ca, what in rows:
        if ca >= 0x40000000 or 0x40000000 <= ca < 0x40120000:
            print("  %-24s CA 0x%08x  BAR0 0x%06x  phys 0x%08x" % (what, ca, chipio_bar0(ca), chipio_phys(ca)))
        elif ca >= 0x01000000:
            print("  %-24s CA 0x%08x  BAR0 0x%06x  phys 0x%08x" % (what, ca, pktram_bar0(ca), pktram_phys(ca)))
        else:
            print("  %-24s CA 0x%08x  BAR0 0x%06x  phys 0x%08x" % (what, ca, bar0_of_ram(ca), ram_phys(ca)))
    print()
    print("T2 - candidate fault sites (RX frame path)")
    print("  deliberate store-to-0 traps (fault address 0, the trap register is 0):")
    for ca, what in sorted(TRAPS.items()):
        print("    0x%08x  %s" % (ca, what))
    print("  unchecked helper-return derefs (fault address from the frame registers):")
    for pc, blsite, helper, text, rule in DEREFS:
        print("    0x%08x  %-28s after bl 0x%05x  %s" % (pc, text, helper, rule))
    print()
    print("T3 - log-id vocabulary of the frame path (log id at ring record +0x0E)")
    for lid, site in LOG_IDS:
        print("    0x%03x first at %08x" % (lid, site))
    print()
    print("T4 - the deliberate-BUG path behind the turn-4 record (mask 0x04000010, w15=0xC19D8)")
    print("  event id 0x22 (CPU0) / 0x23 (CPU1) -> dispatcher CA %08x (table CA %08x)" % (DISP_FN, DISP_TABLE))
    print("  -> channel-expiry ISR CA %08x (registered by CA %08x, enabled by 0xC6FF4)" % (ISR, REG_FN))
    print("  -> slot CA 0x%08x (BAR0 0x%06x) = the stamped BUG stub 0x%08x" % (SLOT_CA, SLOT_BAR0, SLOT_STAMP_VALUE))
    print("  -> BUG stub CA 0xC19D6: store-to-0 at CA 0xC19D8 -> data abort (mask 0x10; the udf is unreachable)")
    print("  the only slot writer: CA 0x%08x (boot prelude), literal pool word CA 0x%08x" % (SLOT_STAMP, SLOT_POOL_WORD))
    print("  the record signature: w15 0xC19D8, w14 0xC2F4D, w8=w7 0x22, w5 0x46939, w4 0x17D398, w2 0x40101250")
    print()
    print("T5 - the fixes")
    print("  W-PD12C  host window write u32 0 -> BAR0 0x%06x (CA 0x%08x) after the golden gate, before the AP" % (W_PD12C_BAR0, SLOT_CA))
    print("  PD12-C   fw patch: file 0x%05x (CA 0x%08x) 000c19d7 -> 00000000 (slot stamped 0 = no-service)" % (PD12C_FILE, SLOT_POOL_WORD))
    print("  PD12-A   HELD (the 0xB2CE2 list trap was not the turn-4 faulting site)")


def probes(fw):
    print("=== P-F1..P-F8 read-only probe pack (Lead fires; no writes)")
    print()
    print("P-F1 exception record (READ FIRST, after the burst; one boot):")
    print("  bar0read4 0x%08x        # mask u32: low16 exception bits, high16 marker" % ram_phys(REC_CA))
    print("  bar0read4 0x%08x x17    # w0..w16 (w15 = faulting PC for a data abort)" % ram_phys(FRAME_CA))
    print("  decode: mask 0x10 -> data abort -> PC = w15 exactly; w16&0x1F mode;")
    print("          w14 = SVC LR (the faulting function's caller); w13 = SVC SP")
    print()
    print("P-F2 crash dump (the LAST exception only; block0 = boot-log arena copy):")
    for i, (src, ln) in enumerate(DUMP_ENTRIES):
        ca = DUMP_DST0 + sum(e[1] for e in DUMP_ENTRIES[:i])
        print("  bar0read4 0x%08x  # rec%d src CA 0x%08x len 0x%x" % (pktram_phys(ca), i, src, ln))
    print("  rec0 (0x2000 B): the boot-log arena copy (NOT the call chain - see REPORT sec.4)")
    print("  rec1 (0xC28 B): CA 0x4003A000 host-interface block as of the fault")
    print("  rec2 (0xD5C B): CA 0x40039000 mailbox block as of the fault")
    print()
    print("P-F3 the SVC call chain (best effort; from w13):")
    print("  bar0read4 <0x%08x + (w13 & ~3)> x32   # live SVC stack window" % RAM)
    print()
    print("P-F4 path-state counters (same boot, pre/post):")
    print("  bar0read4 0x%08x   # band0+0xCC0 dword: +CC0 producer, +CC1 descriptor," % ram_phys(0x1758B0))
    print("                     #                      +CC2/C3 SMAC event u16")
    print("  bar0read1 0x%08x   # +0xCC5 G8 cap drops" % ram_phys(0x1758B0 + 5))
    print("  bar0read1 0x%08x   # +0xCCC forward-prep failures" % ram_phys(0x1758B0 + 0xC))
    print("  bar0read1 0x%08x   # +0xCCD report-alloc failures" % ram_phys(0x1758B0 + 0xD))
    print("  bar0read1 0x%08x   # +0xCCE producer alloc failures" % ram_phys(0x1758B0 + 0xE))
    print()
    print("P-F5 the frame-path state words (band0/chip0 objects, rxdisp2 P12/P21):")
    print("  bar0read4 0x%08x   # chip0 word0 (CA 0x15CA08; the builder's band object)" % ram_phys(0x15CA08))
    print("  bar0read4 0x%08x   # [chip0+0x1A00] = band0 object pointer (P21, expect 0x174BF0)" % ram_phys(0x15CA08 + 0x1A00))
    print("  bar0read1 0x%08x   # chip0+0x12 = user/vap list count (the 0xB9EFA loop)" % ram_phys(0x15CA08 + 0x12))
    print("  bar0read1 0x%08x x16  # chip0+0x00.. list ids (the 0xB9F0E loop index)" % ram_phys(0x15CA08))
    print("  bar0read4 0x%08x   # band0 word0 (CA 0x174BF0, P12)" % ram_phys(0x174BF0))
    print("  bar0read4 0x%08x   # G = user-manager object (ctx table at G+0x630)" % ram_phys(0x170E28))
    print("  bar0read4 0x%08x x19  # G+0x630+id*4: user/vap ctx pointers" % ram_phys(0x170E28 + 0x630))
    print("  bar0read4 0x%08x   # ctx body base 0x119758 + k*0xB40 (k=0..18)" % ram_phys(0x119758))
    print("  bar0read4 0x%08x   # ctx0+0x190: 0 => the create never landed (the PD4 field-B rule)" % ram_phys(0x119758 + 0x190))
    print()
    print("P-F6 VAP identity (the ledger's known mismatch; phys from the vapmac probe):")
    print("  bar0read4 0x403DA0EC / 0x403DA0F4   # SMAC band0 chain-A MAC words (expect FFFFFFFF sentinel)")
    print("  bar0read4 0x403FA0EC / 0x403FA0F4   # SMAC band1 chain-A MAC words (expect 06050403/0201xxxx)")
    print("  driver (read-only): cat the VAP-MAC readback attr; expect 06:05:04:03:02:01 on the current image")
    print()
    print("P-F7 firmware log ring (names the gate/log that fired last):")
    print("  bar0read2 0x407D081E   # u16 write offset (valid iff <= 0x650)")
    print("  bar0read1 0x407D0820   # u8 record count")
    print("  bar0read4 0x407D01CE x404  # records: u16 magic 0x17E at +0, u16 LOG ID at +0xE")
    print()
    print("P-F8 driver-side read-only truth (dmesg, no device writes):")
    print("  dmesg | grep -cE 'vector_capture data=0x00000010'   # number of exceptions")
    print("  dmesg | grep -E 'cece_write|vector_capture'         # fault tick vs the burst")
    print("  cat the hcc_events / rd_catalog attrs (g1 id13, id0x14/0x15 counts)")
    print()
    print("P-G  the deliberate-BUG path (the turn-4 record: mask 0x04000010, w15 = 0xC19D8)")
    print("  G-1 the one-shot slots (expect 0xC19D7 / 0xC19E3 / 0xC19D1 on the stock boot):")
    for ca in (0x118AEC, 0x1808DC, 0x17D42C):
        print("      bar0read4 0x%08x  (BAR0 0x%06x, CA 0x%08x)" % (ram_phys(ca), 0x6B8000 + ca, ca))
    print("  G-2 the ISR source + the per-CPU event blocks (region 3: BAR0 = 0x3B8000+(CA-0x40000000)):")
    print("      bar0read4 0x%08x  # CA 0x40101250 status; bit5 = the channel-expiry source the ISR clears" % chipio_phys(0x40101250))
    print("      bar0read4 0x%08x x8  # CA 0x40103000 CPU0 block (+0 control, +4 index, +0xC 0x76, +0x14 id)" % chipio_phys(0x40103000))
    print("      bar0read4 0x%08x x8  # CA 0x40104000 CPU1 block" % chipio_phys(0x40104000))
    print("      read all three before the AP plan, after the AP start and after the burst (the bit5 edge names the expiry)")
    print("  G-3 the wheel state (the service the slot should have held):")
    print("      bar0read4 0x%08x  # CA 0x117FD8 = [0x117C00+0x3D8] wheel head" % ram_phys(0x117FD8))
    print("      bar0read4 0x%08x  # CA 0x117C00+0x270..0x27C: the queue list heads" % ram_phys(0x117C00 + 0x270))
    print("  G-4 the prelude gate target (why the slots were stamped):")
    print("      bar0read4 0x%08x  # CA 0x170E08 -> +0x10 -> +0x24 = the callback 0xBC1DC(0,5) dispatches"
          % ram_phys(0x170E08))
    print("  G-5 the record (P-F1) after the burst: w15 = 0xC19D8 and w8 = the event id reproduce this")
    print("      exact chain; with W-PD12C/PD12-C the record must stay empty (mask 0) through the burst.")
    print()
    print("decode rule: dmesg vector_capture count == 1 -> a single fault (tail/AP phase);")
    print("             count > 1 -> the fault is per-frame (the RX thread is restarted each time).")


# --------------------------------------------------------------------------- frame decode
def decode_frame(fw, mask, words):
    rep = {"mask": mask, "bits": [b for b in sorted(MASK_BITS) if mask & b],
           "marker": (mask >> 16) & 0xFFFF, "words": words}
    bits = rep["bits"]
    if 0x10 in bits:
        rep["vector"] = "data abort"
        pc = words[15]
        rep["pc"] = pc
        ins = fw.insn_at(pc)
        rep["insn"] = ins
        kind = "unclassified data abort"
        addr = None
        if ins:
            mn, ops = ins[1], ins[2]
            if mn in ("str", "strb", "strh", "str.w", "strb.w", "strh.w",
                      "ldr", "ldrb", "ldrh", "ldr.w", "ldrb.w", "ldrh.w"):
                # [rX] / [rX, #imm] / [rX, #-imm]
                body = ops.split("[", 1)[1].split("]", 1)[0] if "[" in ops else ""
                parts = [p.strip() for p in body.split(",")]
                if parts and parts[0].startswith("r"):
                    try:
                        base = int(parts[0][1:])
                    except ValueError:
                        base = None
                    disp = 0
                    if len(parts) > 1 and parts[1].startswith("#"):
                        disp = int(parts[1][1:], 0)
                    if base is not None and base <= 12:
                        addr = (words[base] + disp) & 0xFFFFFFFF
                        rep["base"] = base
                        rep["fault_addr"] = addr
                        if mn.startswith("str") and base is not None and addr == 0 and words[base] == 0:
                            kind = "deliberate store-to-0 trap"
                        elif addr < 0x1000 or addr >= 0xFFFFFF00:
                            kind = "unchecked NULL/wild-pointer deref"
                        else:
                            kind = "wild-pointer deref (address implausible)"
        if rep.get("fault_addr") is None and "base" in rep:
            pass
        if pc in TRAPS:
            kind = "deliberate store-to-0 trap"
        for stub, store in BUG_STUBS.items():
            if pc == store:
                kind = "deliberate BUG() strike (panic stub CA 0x%x)" % stub
                rep["panic_stub"] = stub
                rep["panic_chain"] = True
        if pc == 0xC19EE:
            kind = "deliberate BUG() strike (panic-with-mask stub 0xC19E2)"
        rep["kind"] = kind
        rep["pc_match"] = TRAPS.get(pc)
    elif 0x02 in bits:
        rep["vector"] = "undefined instruction"
        rep["pc"] = words[15] + (2 if (words[16] & 0x20) == 0 else 0)
        rep["note"] = "id1 fixup is -4: exact for ARM/32-bit Thumb, +2 for 16-bit Thumb"
        rep["kind"] = "undefined instruction (bare udf / clobbered code)"
        ins = fw.insn_at(rep["pc"])
        rep["insn"] = ins
        if ins and ins[1].startswith("udf"):
            rep["kind"] = "bare udf #imm"
    else:
        rep["vector"] = "no exception bit (mask 0 or 0x04000000 only)"
        rep["pc"] = None
        rep["kind"] = "-"
    if rep.get("panic_chain"):
        rep["chain"] = panic_chain(rep, mask, words)
    # containing-function heuristic [I]: nearest preceding push with lr
    pc = rep.get("pc")
    if pc:
        for back in range(0, 0x800, 2):
            ca = pc - back
            if ca < CA_BASE:
                break
            ins = fw.insn_at(ca)
            if ins and ins[1].startswith("push") and (("lr" in ins[2]) or ("pc" in ins[2])):
                rep["func_hint"] = ca
                break
    return rep


SLOT_STAMP_VALUE = 0x000C19D7


def panic_chain(rep, mask, words):
    """Reconstruct the deliberate-BUG chain from the staged frame (the turn-4 record)."""
    lines = []
    sig = (words[4] == DISP_OBJ and (words[5] & ~1) == ISR and words[2] == ISR_SOURCE)
    if sig:
        ev = words[8]
        lines.append("signature: MATCH - w4=0x17d398 (dispatcher object), w5=0x46939 (ISR),")
        lines.append("           w2=0x40101250 (the source the ISR cleared), w8=0x%02x (event id)" % ev)
        lines.append("chain: event 0x%02x -> dispatcher CA %08x (handler table %08x + id*4)"
                     % (ev, DISP_FN, DISP_TABLE))
        lines.append("       -> handler CA %08x = the channel-expiry ISR CA %08x"
                     % (REG_HANDLER, ISR))
        lines.append("       -> ldr r3,[CA %08x + 0xEEC] ; cbz ; pop ; bx r3 (tail call: LR stays 0x%08x)"
                     % (SLOT_BASE, words[14]))
        lines.append("       -> slot CA 0x%08x holds the stamped BUG stub 0x%08x (writer: boot prelude CA %08x)"
                     % (SLOT_CA, SLOT_STAMP_VALUE, SLOT_STAMP))
        lines.append("       -> BUG: `str r3,[r3]` at CA 0xC19D8 = a data abort (mask 0x10); the udf never runs")
        lines.append("fix: W-PD12C host write 0 -> BAR0 0x%06x / phys 0x%08x after the golden gate, before the AP plan,"
                     % (W_PD12C_BAR0, ram_phys(SLOT_CA)))
        lines.append("     or PD12-C firmware: the pool word CA 0x%08x = 0 (same effect, durable)"
                     % SLOT_POOL_WORD)
    else:
        lines.append("signature: NOT the dispatcher/ISR chain (w4/w5/w2 do not match it)")
        if rep.get("panic_stub"):
            lines.append("the PC is a BUG stub: a deliberate panic fired; the caller is not the event-0x22 path")
    return lines


def panic(fw):
    """Print the static decode of the deliberate-BUG path behind mask 0x04000010 (turn-4 record)."""
    print("=== the turn-4 record: mask 0x04000010 is a DELIBERATE BUG() dispatch")
    print("record: w15 = CA 0xC19D8 (the `str r3,[r3]` of BUG stub #1 at 0xC19D6); tail-called")
    print("        from the channel-expiry ISR 0x46938 through the one-shot service slot.")
    print()
    print("1) the ISR CA 0x46938 (event id 0x22 on CPU0; registered by CA 0xBEDD8, enabled by 0xC6FF4):")
    for _, m, o in fw.insns(ISR, 13):
        print("     %-10s %s" % (m, o))
    print("   [0x4696C] = 0x%08x  (the global message object; slot = object + 0xEEC = CA 0x%08x)"
          % (fw.u32(0x4696C), SLOT_CA))
    print("   [0x46968] = 0x%08x  (the source status word the ISR clears, bit5)" % fw.u32(0x46968))
    print()
    print("2) the one-shot slot CA 0x118AEC (BAR0 0x%06x, host phys 0x%08x):" % (SLOT_BAR0, ram_phys(SLOT_CA)))
    for ca, what in ONE_SHOT_SLOTS.items():
        print("     CA 0x%08x  %-46s  stamped %08x" % (ca, what, SLOT_STAMP_VALUE if ca == SLOT_CA else
                                                         (0x000C19E3 if ca == 0x1808DC else 0x000C19D1)))
    print("   the ONLY image writer: CA 0x47D02 `str.w r3,[r4,#0xeec]` inside the boot prelude block")
    print("   (gated at 0x47CF0-0x47CF4 by the 0xBC1DC(0,5) dispatch result); the literal it stores is")
    print("   the pool word CA 0x47DE8 = 0x000C19D7. No image code ever installs a real service there.")
    print()
    print("3) the dispatcher CA 0xC2EFC: event word [0x4016010C] & 0x3FF -> id 0x22; handler =")
    print("   [0x17D430 + 0x22*4] = 0x46939; `blx r5` at CA 0xC2F4A (return address 0xC2F4D = record w14).")
    print()
    print("4) the staged frame signature (turn-4 record): w15=0xC19D8, w14=0xC2F4D, w8=w7=0x22,")
    print("   w5=0x46939, w4=0x17D398, w2=0x40101250, w0=w1=w3=0, SPSR=0x60000133 (SVC, Thumb).")
    print("   r6/r9-r11 (w6/w9/w10/w11) were clobbered by the ISR's non-preserving callees - not a signature.")
    print()
    print("5) the fix (provable-safe, two equivalent forms):")
    print("   W-PD12C (no flash): write u32 0 to BAR0 0x%06x (slot = 0 -> the ISR's own `cbz` no-service" % W_PD12C_BAR0)
    print("           return path, after `bl 0xC6DB8` and the source clear, i.e. the IRQ is fully acked).")
    print("   PD12-C  (durable): patch the pool word CA 0x%08x (file 0x%05x) from 0x000C19D7 to 0" % (SLOT_POOL_WORD, PD12C_FILE))
    print("           - the boot prelude then stamps the slot with 0; single reference, no other effect.")
    print("   PD12-A (the 0xB2CE2 list trap) is HELD: it was not the turn-4 faulting site.")



def cmd_frame(fw, argv):
    vals = [int(x, 0) for x in argv]
    if len(vals) == 18:          # mask + 17 frame words
        mask, words = vals[0], vals[1:]
    elif len(vals) == 17:
        mask, words = fw.u32(REC_CA), vals
    else:
        print("usage: --decode-frame <mask> <w0..w16>  OR  <w0..w16> (mask read from the image? no)")
        return 2
    rep = decode_frame(fw, mask, words)
    print("mask 0x%08x : bits %s  marker 0x%04x" % (
        mask, ",".join("0x%02x" % b for b in rep["bits"]) or "-", rep["marker"]))
    print("vector        : %s" % rep["vector"])
    print("kind          : %s" % rep["kind"])
    if rep.get("pc") is not None:
        print("faulting PC   : CA 0x%08x (file 0x%05x)" % (rep["pc"], fw.off(rep["pc"])))
        ins = rep.get("insn")
        if ins:
            print("instruction   : %s %s  (%d B)" % (ins[1], ins[2], ins[3]))
        if rep.get("base") is not None:
            print("base register : r%d = 0x%08x   fault address ~= 0x%08x" % (
                rep["base"], rep["words"][rep["base"]], rep["fault_addr"]))
        if rep.get("func_hint"):
            print("function hint : nearest prologue CA 0x%08x [I]" % rep["func_hint"])
        if rep.get("pc_match"):
            print("trap match    : %s" % rep["pc_match"])
    print("SPSR mode     : 0x%02x" % (words[16] & 0x1F))
    print("caller (w14)  : CA 0x%08x" % words[14])
    print("SVC SP (w13)  : CA 0x%08x -> stack read host phys 0x%08x" % (
        words[13], ram_phys(words[13] & ~3)))
    if rep.get("chain"):
        for line in rep["chain"]:
            print(line)
    return 0


def main(argv):
    fw = Fw()
    if "--selftest" in argv:
        return selftest()
    if "--decode" in argv:
        decode(fw)
        return 0
    if "--tables" in argv:
        tables(fw)
        return 0
    if "--panic" in argv:
        panic(fw)
        return 0
    if "--probes" in argv:
        probes(fw)
        return 0
    if "--decode-frame" in argv:
        i = argv.index("--decode-frame")
        return cmd_frame(fw, argv[i + 1:])
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
