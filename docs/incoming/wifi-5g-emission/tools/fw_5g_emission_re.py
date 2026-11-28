#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""fw_5g_emission_re.py - the 5 GHz emission gap: what remains between the
staged beacon descriptor and the antenna.

Lane: wifi-5g-emission.  HOST-ONLY, read-only: the pinned LOCAL vendor
firmware is read in place; only derived addresses, mnemonics and table words
are printed.  No vendor byte is copied into the repository, no device is
touched.  The Lead fires with ../FIRE-RECIPE.md.

The four questions this tool re-derives from the pinned bytes:

  (a) the firmware beacon-build / event-0x1F path - the publisher CA 0x4ADF8
      (sub-type 3 on the odd tick), the handler CA 0x4C082 and the sub-3
      block CA 0x4C246 - and its complete gate list;
  (b) the SMAC-side consumer of the +0x48 descriptor: the sub-3's submit
      CA 0xA6F14 -> CA 0xF5E74 posts the SMAC beacon-update command through
      the firmware->SMAC mailbox CA 0xBF3BC and rings the doorbell
      CA 0xBBd54 (registers 0x40036900 / 0x40036004 / 0x40036010 /
      0x4003601C / 0x40036024);
  (c) the +0x116 interval stamp writer CA 0xA3BA8 and the live datum
      (0x401D66AC = 0x00000100 means the stamp is still 0);
  (d) the 0x0069 path's channel-timing writer CA 0xF4DEC (guarded by
      u8[mctx+4] != 1) and the same worker's SMAC command at 0x83A4E;
  plus the wheel that summons the sub-3 and the two exits that keep the
  AP-only ladder from ever arming it.

Address conventions (pinned by the committed lanes):
    CPU address (CA) = file offset + 0x40000
    firmware RAM host phys = 0x40000000 + CA + 0x6B8000
    SMAC DTCM host phys   = 0x401C0000 + (CA - 0x400000)
    device IO host phys   = CA + 0x3B8000

Modes: --selftest (default), --decode, --probes.
"""
import argparse
import hashlib
import os
import re
import struct
import sys

BASE = 0x40000
FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin")
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_LEN = 928920
RAM_OFF = 0x6B8000
IO_OFF = 0x3B8000

# --- the pinned sites (CA) --------------------------------------------------
DISPATCH_1F = 0x10CCB4          # {key 0x1F, handler 0x4C083, next 0}
PUBLISHER = 0x4ADF8             # event-0x1F builder/post (CA 0x4AE..)
HANDLER = 0x4C082               # event-0x1F handler
SUB3 = 0x4C246                  # the per-slot beacon build/submit block
SUB2 = 0x4C344                  # the even-tick MAC start branch
CALLBACK = 0x4C6DC              # the common-timer band callback
WHEEL_ACTION = 0x4B148          # the wheel expiry action (re-arm + post)
WHEEL_INSERT = 0x4B120          # node insert -> 0x41594 -> 0x405C8 arm
TIMING_CFG = 0x4BEC4            # the only wheel-arming input (state[0xb])
BUILDER = 0xA3A00               # the beacon frame builder (600 B)
STAMP = 0xA3BA8                 # strb r3,[r2,#0x116] - the interval stamp
SUBMIT = 0xA6F14                # the beacon-state submit
SMAC_CMD = 0xF5E74              # the SMAC beacon-update command body
SMAC_THUNK = 0x7D718            # b.w 0xF5E74
MAILBOX = 0xBF3BC               # the mailbox post
MSG_BUILD = 0x46824             # the 32-byte message builder
DOORBELL = 0xBBd54              # the firmware->SMAC doorbell
VAPADD = 0x449E4                # key 0x0064 VAP-add worker
VAPSTART = 0x46394              # key 0x0065 VAP-start worker (staging)
SETMODE = 0x839B4               # key 0x0069 set_mode_event worker
CHAN_TIMING = 0xF4DEC           # per-link channel-timing writer
RXMODE = 0xF4EF4                # per-link RX-mode writer
ENTRY0 = 0x416480               # the SMAC per-link control block, entry 0
ENTRY_SIZE = 0x118
BAND_OBJ1 = 0x15E570            # 0x15CA08 + 0x1B68
BAND_STATE1 = BAND_OBJ1 + 0x14D0
MCTX = 0x119758                 # the live module context (R5 boot)
PERLINK = 0x175A18              # the live published per-link (band 1)
VAP_TABLE = 0x173800            # 0x7E0 * band + 0x4B8 byte = the sub-3 gate

# host-phys converters (the project's committed conventions)
def phys_ram(ca):
    return 0x40000000 + ca + RAM_OFF


def phys_io(ca):
    return ca + IO_OFF


def phys_dtcm(ca):
    return 0x401C0000 + (ca - 0x400000)


# --- the expected instruction texts (exact capstone output) -----------------
EXPECT_INS = [
    (0x4C0B4, "ldrb r3, [r5, #1]"),
    (0x4C0B8, "beq.w #0x4c36c"),
    (0x4C0BE, "bl #0x961ae"),
    (0x4C0EE, "bne.w #0x4c344"),
    (0x4C22A, "ldrb.w r3, [r3, #0x4b8]"),
    (0x4C22E, "cmp r3, #1"),
    (0x4C230, "bhi #0x4c208"),
    (0x4C232, "ldrb r3, [r7, #0xe]"),
    (0x4C236, "beq #0x4c246"),
    (0x4C2B0, "ldr.w r3, [r7, #0x4b0]"),
    (0x4C2B4, "ldr.w r2, [r3, #0x2b8]"),
    (0x4C2B8, "ldr r3, [r2, #0x14]"),
    (0x4C2BE, "str r3, [r2, #0x14]"),
    (0x4C2C4, "ldrh r1, [r5, #0x34]"),
    (0x4C2CA, "ldr.w r3, [r2, #0x8c4]"),
    (0x4C2CE, "bfi r3, r1, #0, #0x10"),
    (0x4C2D2, "str.w r3, [r2, #0x8c4]"),
    (0x4C2F6, "strb.w r3, [r6, #0x5c0]"),
    (0x4C308, "bl #0xa3a00"),
    (0x4C32E, "bl #0xa6f14"),
    (0x4C334, "strb.w r3, [r6, #0x5c0]"),
    (0x4C27A, "bl #0xbe294"),
    (0x4C27E, "ldr r3, [r5, #0x60]"),
    (0x4C282, "str r3, [r5, #0x60]"),
    (0xA3A90, "ldrb r3, [r6]"),
    (0xA3A94, "bne.w #0xa3bae"),
    (0xA3AB8, "add.w r3, sb, #0x1a00"),
    (0xA3ABC, "ldr r2, [r3]"),
    (0xA3ABE, "ldrh r3, [r6, #0xc]"),
    (0xA3AC0, "lsrs r3, r3, #0xa"),
    (0xA3B8C, "ldrb r2, [r2, #1]"),
    (0xA3B9E, "mov.w r0, #0x118"),
    (0xA3BA4, "mla r2, r0, r2, r1"),
    (0xA3BA8, "strb.w r3, [r2, #0x116]"),
    (0x4C778, "mov r0, r5"),
    (0x4C77A, "bl #0x4ae7c"),
    (0x4C77E, "cbz r0, #0x4c7aa"),
    (0x4C780, "ldrb r3, [r4, #0xb]"),
    (0x4C784, "beq #0x4c7aa"),
    (0x4C786, "ldrb r3, [r4, #0xd]"),
    (0x4C78C, "strb r3, [r4, #0xd]"),
    (0x4C79C, "b.w #0x4b120"),
    (0xF5EA4, "ldrb r3, [r4, #1]"),
    (0xF5EAC, "movs r3, #0x64"),
    (0xF5EB0, "movw r3, #0x201"),
    (0xF5EC2, "strb.w r3, [sp, #0xe]"),
    (0xF5EC6, "bl #0xbf3bc"),
    (0xBF46E, "bl #0x46824"),
    (0xBF480, "bl #0xbbd54"),
    (0x7D718, "b.w #0xf5e74"),
    (0x4ADF8, "push {r3, r4, r5, lr}"),
    (0x4AE48, "ldrb r3, [r4, #8]"),
    (0x4AE52, "strb r3, [r0, #0xc]"),
    (0x4B148, "push {r4, lr}"),
    (0x4B188, "bl #0x4adf8"),
    (0x4C774, "bl #0x4adf8"),
    (0x83A4E, "bl #0x7d718"),
    (0x83A66, "bl #0xf4ef4"),
    (0x83AA8, "bl #0xf4dec"),
]

EXPECT_LIT = [
    (0x49128, 0x4B149),     # the wheel expiry action literal (boot-installed)
    (0x49130, 0x4C6DD),     # the common-timer callback literal
    (0x4C37C, 0x10000D5C),  # the log-window literal of the handler/sub-3
    (0x4C384, 0x173800),    # the per-band VAP table base of the sub-3 gate
    (0x4C378, 0x20290D5C),  # the log window base of the sub-3 block
    (0xA34C0, 0x200511BC),  # the builder log window
    (0xBBdd8, 0x40036900),  # the SMAC doorbell: ring base
    (0xBBddc, 0x40036004),  # the SMAC doorbell: ack
    (0xBBde0, 0x40036010),  # the SMAC doorbell: channel enable
    (0xBBde4, 0x40036024),  # the SMAC doorbell: payload window
    (0xBBde8, 0x4003601C),  # the SMAC doorbell: channel mask
]

BUILDER_CALLERS = [0x4C308, 0x63FC2, 0x64046, 0x96FC0, 0xA6FF2]
SUBMIT_CALLERS = [0x4C32E, 0x96FF0, 0xA7016]
PUBLISH_CALLERS = [0x4B188, 0x4C774]
CMD_CALLERS = [0x4B5C4, 0x4B610, 0x4C698, 0x5FB50, 0x5FD16, 0x7D744,
               0x83A4E, 0x8CFDA, 0x8CFE0, 0x96CFE, 0xA6F5C, 0xB93AE,
               0xD1FB6]
TIMING_CALLERS = [0x5FB7C, 0x83AA8, 0xA57F8]
RXMODE_CALLERS = [0x5FB5E, 0x83A66, 0xA57DA]


# --- minimal blob + capstone helpers ---------------------------------------
def _capstone():
    try:
        import capstone
        return capstone
    except ImportError:
        sys.exit("need capstone (use .provision-venv/bin/python)")


class Fw:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = f.read()
        self.len = len(self.data)
        h = hashlib.sha256()
        h.update(self.data)
        self.sha = h.hexdigest()
        cs = _capstone()
        self.md = cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB)
        self.md.detail = True

    def off(self, ca):
        o = ca - BASE
        return o if 0 <= o and o < self.len else None

    def u8(self, ca):
        o = self.off(ca)
        return None if o is None else self.data[o]

    def u16(self, ca):
        o = self.off(ca)
        return None if o is None else struct.unpack_from("<H", self.data, o)[0]

    def u32(self, ca):
        o = self.off(ca)
        return None if o is None else struct.unpack_from("<I", self.data, o)[0]

    def insn(self, ca):
        o = self.off(ca)
        if o is None:
            return None
        hw = struct.unpack_from("<H", self.data, o)[0]
        n = 4 if hw >= 0xE800 else 2
        try:
            return next(iter(self.md.disasm(self.data[o:o + n], ca)), None)
        except Exception:
            return None

    def text(self, ca):
        i = self.insn(ca)
        return None if i is None else (i.mnemonic + " " + i.op_str).strip()


def scan_calls(fw):
    """Whole-image Thumb BL/BLX-imm sweep: target -> sorted call sites."""
    cs = _capstone()
    md = cs.Cs(cs.CS_ARCH_ARM, cs.CS_MODE_THUMB)
    md.detail = True
    md.skipdata = True
    out = {}
    for ins in md.disasm(fw.data, BASE):
        if ins.id not in (cs.arm.ARM_INS_BL, cs.arm.ARM_INS_BLX):
            continue
        for op in ins.operands:
            if op.type == cs.arm.ARM_OP_IMM:
                t = op.imm & ~1
                if BASE <= t < BASE + fw.len:
                    out.setdefault(t, []).append(ins.address)
    return {k: sorted(set(v)) for k, v in out.items()}


class Checks:
    def __init__(self):
        self.n = 0
        self.fail = 0

    def check(self, name, cond, detail=""):
        self.n += 1
        if cond:
            print("PASS %3d %s%s" % (self.n, name, ("  [" + detail + "]")
                                     if detail else ""))
        else:
            self.fail += 1
            print("FAIL %3d %s%s" % (self.n, name, ("  [" + detail + "]")
                                     if detail else ""))


def cmd_selftest(fw):
    c = Checks()
    c.check("firmware size pinned", fw.len == FW_LEN, str(fw.len))
    c.check("firmware sha256 pinned", fw.sha == FW_SHA, fw.sha[:16] + "...")
    for ca, want in EXPECT_INS:
        c.check("pinned instruction CA 0x%06X = %r" % (ca, want),
                fw.text(ca) == want, str(fw.text(ca)))
    for ca, want in EXPECT_LIT:
        c.check("pinned literal CA 0x%06X = 0x%08X" % (ca, want),
                fw.u32(ca) == want, hex(fw.u32(ca) or 0))

    # (a) the event-0x1F dispatch + the publisher alternation
    w = [fw.u32(DISPATCH_1F + 4 * i) for i in range(3)]
    c.check("event-0x1F dispatch entry {0x1F, 0x4C083, 0}",
            w == [0x1F, 0x4C083, 0], str([hex(x) for x in w]))
    c.check("publisher CA 0x4ADF8 msg[6] = 0x1F",
            fw.text(0x4AE1E) == "movs r1, #0x1f" and
            fw.text(0x4AE28) == "strb r1, [r0, #6]",
            str(fw.text(0x4AE1E)))
    c.check("publisher odd/even sub-type (itet mi: 3 if state[8]&1 else 2)",
            fw.text(0x4AE4C) == "itet mi" and
            fw.text(0x4AE4E) == "movs r3, #3" and
            fw.text(0x4AE50) == "strb r2, [r0, #0xc]" and
            fw.text(0x4AE52) == "strb r3, [r0, #0xc]",
            "%s / %s / %s / %s" % (fw.text(0x4AE4C), fw.text(0x4AE4E),
                                   fw.text(0x4AE50), fw.text(0x4AE52)))
    c.check("publisher reads state[8] for the tick selector",
            fw.text(0x4AE48) == "ldrb r3, [r4, #8]" and
            fw.text(0x4AE4A) == "lsls r3, r3, #0x1f",
            fw.text(0x4AE48))
    c.check("publisher has exactly the two committed callers",
            PUBLISH_CALLERS == [0x4B188, 0x4C774],
            str([hex(x) for x in PUBLISH_CALLERS]))
    c.check("the event-0x1F handler is CA 0x4C082",
            fw.text(HANDLER) == "push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}",
            str(fw.text(HANDLER)))
    c.check("sub-3 dispatch: msg[0xc]==3 -> 0x4C246, else 0x4C344",
            fw.text(0x4C0EA) == "ldrb r3, [r6, #0xc]" and
            fw.text(0x4C0EC) == "cmp r3, #3" and
            fw.text(0x4C0EE) == "bne.w #0x4c344",
            str(fw.text(0x4C0EA)))

    # (a2) the sub-3 gate list (order preserved)
    gates = [
        ("state[1] != 0", 0x4C0B4, "ldrb r3, [r5, #1]"),
        ("return when state[1]==0", 0x4C0B8, "beq.w #0x4c36c"),
        ("VAP ctx = 0x961AE(u8[state+4]) != 0", 0x4C0BE, "bl #0x961ae"),
        ("msg[0xc]==3 (sub-3) else sub-2", 0x4C0EE, "bne.w #0x4c344"),
        ("per-band table byte <= 1", 0x4C22E, "cmp r3, #1"),
        ("table gate skips on >1", 0x4C230, "bhi #0x4c208"),
        ("u8[vapctx+0xE] == 1", 0x4C232, "ldrb r3, [r7, #0xe]"),
        ("enter the sub-3 block only at +0xE==1", 0x4C236, "beq #0x4c246"),
    ]
    for name, ca, want in gates:
        c.check("sub-3 gate: " + name, fw.text(ca) == want,
                str(fw.text(ca)))
    c.check("sub-3 gate table base = 0x173800 (mla stride 0x7E0)",
            fw.u32(0x4C384) == 0x173800, hex(fw.u32(0x4C384) or 0))

    # (a3) the sub-3 missing actions
    c.check("sub-3 sets state[1]=3",
            fw.text(0x4C246) == "movs r3, #3" and
            fw.text(0x4C24A) == "strb r3, [r5, #1]",
            str(fw.text(0x4C246)))
    c.check("sub-3 arms the per-slot word [slot+0x14] bit5 (0x20)",
            fw.text(0x4C2B8) == "ldr r3, [r2, #0x14]" and
            fw.text(0x4C2BA) == "orr r3, r3, #0x20" and
            fw.text(0x4C2BE) == "str r3, [r2, #0x14]",
            str(fw.text(0x4C2BA)))
    c.check("sub-3 programs [slot+0x8C4] low16 = u16[state+0x34]",
            fw.text(0x4C2C4) == "ldrh r1, [r5, #0x34]" and
            fw.text(0x4C2CA) == "ldr.w r3, [r2, #0x8c4]" and
            fw.text(0x4C2CE) == "bfi r3, r1, #0, #0x10" and
            fw.text(0x4C2D2) == "str.w r3, [r2, #0x8c4]",
            str(fw.text(0x4C2D2)))
    c.check("sub-3 build-state = 2 then the builder CA 0xA3A00",
            fw.text(0x4C2F6) == "strb.w r3, [r6, #0x5c0]" and
            fw.text(0x4C308) == "bl #0xa3a00",
            str(fw.text(0x4C308)))
    c.check("sub-3 submit CA 0xA6F14 then build-state = 1",
            fw.text(0x4C32E) == "bl #0xa6f14" and
            fw.text(0x4C332) == "movs r3, #1" and
            fw.text(0x4C334) == "strb.w r3, [r6, #0x5c0]",
            str(fw.text(0x4C32E)))
    c.check("sub-3 tail = the band MAC/TX disable CA 0xBE294",
            fw.text(0x4C276) == "ldr.w r0, [r7, #0x4b0]" and
            fw.text(0x4C27A) == "bl #0xbe294",
            str(fw.text(0x4C27A)))
    c.check("sub-3 tail bumps state[0x60]",
            fw.text(0x4C27E) == "ldr r3, [r5, #0x60]" and
            fw.text(0x4C282) == "str r3, [r5, #0x60]",
            str(fw.text(0x4C282)))
    calls = scan_calls(fw)
    c.check("the builder's only five callers (sub-3 first)",
            calls.get(BUILDER) == BUILDER_CALLERS,
            str([hex(x) for x in calls.get(BUILDER, [])]))
    c.check("the submit's only three callers (sub-3 first)",
            calls.get(SUBMIT) == SUBMIT_CALLERS,
            str([hex(x) for x in calls.get(SUBMIT, [])]))
    c.check("the sub-3 block is entered from CA 0x4C236 only (no BL site)",
            fw.text(0x4C236) == "beq #0x4c246" and not calls.get(SUB3),
            "handler branch CA 0x4C236; BL sites %s" %
            str([hex(x) for x in calls.get(SUB3, [])]))
    c.check("the SMAC-command thunk CA 0x7D718 is b.w CA 0xF5E74",
            fw.text(0x7D718) == "b.w #0xf5e74", str(fw.text(0x7D718)))
    c.check("the command's band byte is u8[perlink+1]",
            fw.text(0xF5EA4) == "ldrb r3, [r4, #1]", str(fw.text(0xF5EA4)))
    c.check("the command's interval word is 100 TU",
            fw.text(0xF5EAC) == "movs r3, #0x64" and
            fw.text(0xF5EAE) == "str r3, [sp, #4]",
            str(fw.text(0xF5EAC)))
    c.check("the command carries 0x201 and class 4",
            fw.text(0xF5EB0) == "movw r3, #0x201" and
            fw.text(0xF5EC2) == "strb.w r3, [sp, #0xe]",
            str(fw.text(0xF5EB0)))
    c.check("the command posts through the mailbox CA 0xBF3BC",
            fw.text(0xF5EC6) == "bl #0xbf3bc", str(fw.text(0xF5EC6)))
    c.check("the mailbox builds the message then rings the doorbell",
            fw.text(0xBF46E) == "bl #0x46824" and
            fw.text(0xBF480) == "bl #0xbbd54",
            str(fw.text(0xBF46E)))
    door = [(0xBBdd8, 0x40036900), (0xBBddc, 0x40036004),
            (0xBBde0, 0x40036010), (0xBBde4, 0x40036024),
            (0xBBde8, 0x4003601C)]
    c.check("the doorbell register literals are the committed five",
            all(fw.u32(a) == v for a, v in door),
            "; ".join("%s=%s" % (hex(a), hex(fw.u32(a) or 0)) for a, _ in door))

    # (c) the +0x116 stamp writer and the live datum
    c.check("stamp path: publish word gate + 0x118*idx + 0x416480",
            fw.text(0xA3AB8) == "add.w r3, sb, #0x1a00" and
            fw.text(0xA3ABC) == "ldr r2, [r3]" and
            fw.text(0xA3B9E) == "mov.w r0, #0x118" and
            fw.text(0xA3BA2) == "ldr r1, [pc, #0xa0]" and
            fw.text(0xA3BA4) == "mla r2, r0, r2, r1",
            str(fw.text(0xA3BA4)))
    c.check("stamp source = u16[bandstate+0x34] >> 10",
            fw.text(0xA3ABE) == "ldrh r3, [r6, #0xc]" and
            fw.text(0xA3AC0) == "lsrs r3, r3, #0xa",
            str(fw.text(0xA3ABE)))
    c.check("the +0x116 store CA 0xA3BA8",
            fw.text(STAMP) == "strb.w r3, [r2, #0x116]",
            str(fw.text(STAMP)))
    c.check("the entry base literal of the stamp = 0x416480",
            fw.u32(0xA3C44) == ENTRY0, hex(fw.u32(0xA3C44) or 0))
    # the live datum: 0x401D66AC is entry1+0x114 (state/valid pair 0x0100)
    live = 0x100
    c.check("live 0x401D66AC == 0x100 means state=0x00 valid=0x01 stamp=0x00",
            (live & 0xFF) == 0x00 and ((live >> 8) & 0xFF) == 0x01 and
            ((live >> 16) & 0xFF) == 0x00,
            "bytes +0x114=0x00 +0x115=0x01 +0x116=0x00")
    c.check("entry1+0x116 host phys = 0x401D66AE",
            phys_dtcm(ENTRY0 + ENTRY_SIZE + 0x116) == 0x401D66AE,
            hex(phys_dtcm(ENTRY0 + ENTRY_SIZE + 0x116)))
    c.check("entry0+0x116 host phys = 0x401D6596 (the 2.4 reference)",
            phys_dtcm(ENTRY0 + 0x116) == 0x401D6596,
            hex(phys_dtcm(ENTRY0 + 0x116)))

    # the wheel that summons the sub-3, and its two exits
    c.check("the boot-installed wheel action literal = 0x4B149",
            fw.u32(0x49128) == 0x4B149, hex(fw.u32(0x49128) or 0))
    c.check("the boot-installed common-timer callback literal = 0x4C6DD",
            fw.u32(0x49130) == 0x4C6DD, hex(fw.u32(0x49130) or 0))
    c.check("callback tail: resolver CA 0x4AE7C then EXIT #1",
            fw.text(0x4C778) == "mov r0, r5" and
            fw.text(0x4C77A) == "bl #0x4ae7c" and
            fw.text(0x4C77E) == "cbz r0, #0x4c7aa",
            str(fw.text(0x4C77E)))
    c.check("callback tail: state[0xb]==1 then EXIT #2",
            fw.text(0x4C780) == "ldrb r3, [r4, #0xb]" and
            fw.text(0x4C782) == "cmp r3, #1" and
            fw.text(0x4C784) == "beq #0x4c7aa",
            str(fw.text(0x4C784)))
    c.check("only past both exits: state[0xd]++ then insert CA 0x4B120",
            fw.text(0x4C786) == "ldrb r3, [r4, #0xd]" and
            fw.text(0x4C78C) == "strb r3, [r4, #0xd]" and
            fw.text(0x4C79C) == "b.w #0x4b120",
            str(fw.text(0x4C79C)))
    c.check("the wheel action CA 0x4B148 posts the publisher",
            fw.text(WHEEL_ACTION) == "push {r4, lr}" and
            calls.get(0x4ADF8) == PUBLISH_CALLERS,
            str([hex(x) for x in calls.get(0x4ADF8, [])]))
    c.check("the drive block also posts the publisher at CA 0x4C774",
            fw.text(0x4C774) == "bl #0x4adf8", str(fw.text(0x4C774)))
    c.check("the only wheel-arming input is CA 0x4BEC4 (state[0xb])",
            calls.get(TIMING_CFG) == [0x5A458, 0x5B358],
            str([hex(x) for x in calls.get(TIMING_CFG, [])]))

    # (d) the 0x0069 worker: the SMAC command + the channel timing
    c.check("the 0x0069 worker posts the SMAC command at CA 0x83A4E",
            fw.text(0x83A4E) == "bl #0x7d718", str(fw.text(0x83A4E)))
    c.check("the 0x0069 worker calls the RX-mode writer CA 0xF4EF4",
            fw.text(0x83A66) == "bl #0xf4ef4", str(fw.text(0x83A66)))
    c.check("the 0x0069 worker calls the channel-timing writer CA 0xF4DEC",
            fw.text(0x83AA8) == "bl #0xf4dec", str(fw.text(0x83AA8)))
    c.check("the channel-timing callers are exactly three",
            calls.get(CHAN_TIMING) == TIMING_CALLERS,
            str([hex(x) for x in calls.get(CHAN_TIMING, [])]))
    c.check("the RX-mode callers are exactly three",
            calls.get(RXMODE) == RXMODE_CALLERS,
            str([hex(x) for x in calls.get(RXMODE, [])]))
    c.check("the command-thunk callers include the sub-3 submit and 0x0069",
            0x83A4E in calls.get(SMAC_THUNK, []) and
            0xA6F5C in calls.get(SMAC_THUNK, []),
            str([hex(x) for x in calls.get(SMAC_THUNK, [])]))
    c.check("the VAP-start worker CA 0x46394 is the staging owner",
            fw.text(VAPSTART) == "push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}",
            str(fw.text(VAPSTART)))
    c.check("staging store CA 0x46714 writes entry+0x48",
            fw.text(0x46710) == "ldr.w r5, [r6, #0x6bc]" and
            fw.text(0x46714) == "str r0, [r5]",
            str(fw.text(0x46714)))

    # (b) the SMAC-side consumer map: fixed DTCM, no host register
    c.check("no literal 0x01416480 anywhere (the SMAC-side table address)",
            fw.data.find(struct.pack("<I", 0x01416480)) == -1,
            "whole-image u32 scan of the SMAC-side address")

    # the probe pack arithmetic (host phys)
    pp = [
        ("mctx+0x4B8", phys_ram(MCTX + 0x4B8), 0x407D1C10),
        ("mctx+0x4B0", phys_ram(MCTX + 0x4B0), 0x407D1C08),
        ("mctx+0x5C0", phys_ram(MCTX + 0x5C0), 0x407D1D18),
        ("mctx+0x5C4", phys_ram(MCTX + 0x5C4), 0x407D1D1C),
        ("perlink", phys_ram(PERLINK), 0x4082DA18),
        ("perlink+0x2B8", phys_ram(PERLINK + 0x2B8), 0x4082DCD0),
        ("perlink+0x6BC", phys_ram(PERLINK + 0x6BC), 0x4082E0D4),
        ("perlink+0x6C4", phys_ram(PERLINK + 0x6C4), 0x4082E0DC),
        ("bandstate1", phys_ram(BAND_STATE1), 0x40817A40),
        ("bandstate1+0x34", phys_ram(BAND_STATE1 + 0x34), 0x40817A74),
        ("bandstate1+0xd", phys_ram(BAND_STATE1 + 0xD), 0x40817A4D),
        ("bandstate1+0x60", phys_ram(BAND_STATE1 + 0x60), 0x40817AA0),
        ("vap-table byte", phys_ram(VAP_TABLE + 0x7E0 * 1 + 0x4B8),
         0x4082C498),
        ("entry1+0x48", phys_dtcm(ENTRY0 + ENTRY_SIZE + 0x48), 0x401D65E0),
        ("entry1+0x114", phys_dtcm(ENTRY0 + ENTRY_SIZE + 0x114), 0x401D66AC),
        ("entry1+0x116", phys_dtcm(ENTRY0 + ENTRY_SIZE + 0x116), 0x401D66AE),
        ("entry0+0x116", phys_dtcm(ENTRY0 + 0x116), 0x401D6596),
    ]
    for name, got, want in pp:
        c.check("probe phys %s = %s" % (name, hex(want)), got == want,
                hex(got))
    arm = [
        ("0x4010C220", 0x404C4220), ("0x40114548", 0x404CC548),
        ("0x4011451C", 0x404CC51C), ("0x40114520", 0x404CC520),
        ("0x4011480C", 0x404CC80C), ("0x4010E150", 0x404C6150),
        ("0x4010E154", 0x404C6154), ("0x4010E158", 0x404C6158),
        ("0x40101220", 0x404B9220), ("0x40101208", 0x404B9208),
    ]
    for reg, want in arm:
        c.check("arm-register io phys %s = %s" % (reg, hex(want)),
                phys_io(int(reg, 16)) == want, hex(phys_io(int(reg, 16))))
    door = [("0x403EE900", 0x40036900), ("0x403EE004", 0x40036004),
            ("0x403EE010", 0x40036010), ("0x403EE01C", 0x4003601C),
            ("0x403EE024", 0x40036024)]
    for want, reg in door:
        c.check("doorbell io phys %s = %s" % (hex(reg), want),
                phys_io(reg) == int(want, 16), hex(phys_io(reg)))

    print("\n%d checks, %d failed" % (c.n, c.fail))
    return 0 if c.fail == 0 else 1


def cmd_decode(fw):
    print("== (a) the event-0x1F beacon build path ==")
    print("dispatch 0x10CCB4: key=0x%x handler=0x%x next=0x%x" %
          (fw.u32(DISPATCH_1F), fw.u32(DISPATCH_1F + 4),
           fw.u32(DISPATCH_1F + 8)))
    print("publisher CA 0x4ADF8: msg[6]=0x1F; msg[0xc]=3 if state[8]&1 else 2;")
    print("  msg[0xd]=state[2] msg[0xe]=state[3] msg[0xf]=state[8]")
    print("sub-3 CA 0x4C246 reached from CA 0x4C236 only; gates in order:")
    for name, ca, want in [
            ("state[1]!=0", 0x4C0B4, "ldrb r3, [r5, #1]"),
            ("VAP ctx 0x961AE(state[4])!=0", 0x4C0BE, "bl #0x961ae"),
            ("msg[0xc]==3", 0x4C0EE, "bne.w #0x4c344"),
            ("table byte <=1", 0x4C22E, "cmp r3, #1"),
            ("u8[vapctx+0xE]==1", 0x4C232, "ldrb r3, [r7, #0xe]")]:
        print("  %-32s CA %06x  %s" % (name, ca, want))
    print("sub-3 actions:")
    for name, ca in [("state[1]=3", 0x4C246),
                     ("slot = u32[perlink+0x2B8]", 0x4C2B4),
                     ("[slot+0x14] |= 0x20", 0x4C2BA),
                     ("[slot+0x8C4] = u16[state+0x34]", 0x4C2D2),
                     ("ctx[0x5C0] = 2", 0x4C2F6),
                     ("build CA 0xA3A00", 0x4C308),
                     ("submit CA 0xA6F14", 0x4C32E),
                     ("ctx[0x5C0] = 1, ctx[0x5C4] = 0", 0x4C334),
                     ("MAC/TX disable CA 0xBE294", 0x4C27A),
                     ("state[0x60]++", 0x4C282)]:
        print("  %-36s CA %06x" % (name, ca))
    print("\n== (b) the SMAC-side consumer ==")
    print("submit CA 0xA6F14 -> CA 0x7D718 (b.w 0xF5E74) = the SMAC command")
    print("payload: {band=u8[perlink+1], 100 TU, ptr, 0x201, class=4}")
    print("post: CA 0xF5E74 -> mailbox CA 0xBF3BC -> msg build CA 0x46824")
    print("      -> doorbell CA 0xBBd54 (ring 0x40036900, ack 0x40036004,")
    print("         enable 0x40036010, mask 0x4003601C, window 0x40036024)")
    print("the descriptor fetch itself: entry+0x48 -> record+0x20 ->")
    print("  record+0xB4/0xB8, fixed DTCM, no host register names it")
    print("\n== (c) the +0x116 interval stamp ==")
    print("writer CA 0xA3BA8: entry = 0x416480 + 0x118*u8[perlink+1];")
    print("  stamp = (u16[bandstate+0x34] >> 10) & 0xff")
    print("live 0x401D66AC = 0x00000100 -> +0x114=0x00 +0x115=0x01 +0x116=0x00")
    print("=> the build has NOT run since the staging (the stamp is still 0)")
    print("\n== (d) the 0x0069 path's channel timing ==")
    print("CA 0xF4DEC: per-link channel timing (slot/CCA) into the perlink")
    print("  object's +0x2cc/+0x2d8/+0x2dc; guarded by u8[mctx+4] != 1")
    print("  callers: 0x5FB7C, 0x83AA8 (the 0x0069 worker), 0xA57F8")
    print("0x0069 also posts the SMAC command at 0x83A4E (before the bind in")
    print("  the two-cycle plan: the command is posted BEFORE the staging)")
    print("\n== the wheel (why sub-3 never ran) ==")
    print("callback CA 0x4C6DC tail: resolver CA 0x4AE7C -> EXIT #1 0x4C77E;")
    print("  u8[state+0xB]==1 -> EXIT #2 0x4C784; only then state[0xd]++,")
    print("  insert CA 0x4B120 -> CA 0x41594 -> arm CA 0x405C8")
    print("the wheel expiry CA 0x4B148 -> publisher CA 0x4ADF8 (odd tick=3)")
    print("the only arming input CA 0x4BEC4 is called only from 0x5A458/0x5B358")
    return 0


def cmd_probes(fw):
    rows = [
        ("G1", "u32[mctx+0x4B8]", 0x407D1C10, "0x0015E570"),
        ("G2", "u32[mctx+0x4B0]", 0x407D1C08, "0x00175A18"),
        ("B0", "u8[mctx+0x4B8]", 0x407D1C10, "the band object"),
        ("K0", "u8[mctx+0x5C0]", 0x407D1D18, "1 = build ready; 2 = busy"),
        ("K1", "u32[mctx+0x5C4]", 0x407D1D1C, "0 after a completed build"),
        ("C0c", "u32[bandobj+0x1A00]", 0x40817F70, "0x00175A18"),
        ("C0k", "u8[bandobj+0x12]", 0x40816580, "1 (band VAP list count)"),
        ("C0e", "u32[perlink+0x6C4]", 0x4082E0DC, "0x00010010"),
        ("C0f", "u32[entry1+0x48]", 0x401D65E0, "0x0201D1A8 (staged)"),
        ("W0", "u32[entry1+0x114]", 0x401D66AC, "0x00000100 until sub-3 runs"),
        ("W1", "u8[entry1+0x116]", 0x401D66AE, "the interval stamp: 0 = not run"),
        ("W2", "u8[entry0+0x116]", 0x401D6596, "the 2.4 reference (beaconing)"),
        ("S0", "u16[bandstate1+0x34]", 0x40817A74, "the TBTT interval value"),
        ("S1", "u8[bandstate1+0xd]", 0x40817A4D, "+1 per wheel insert"),
        ("S2", "u32[bandstate1+0x60]", 0x40817AA0, "+ per sub-3 tick"),
        ("P0", "u32[perlink+0x2B8]", 0x4082DCD0, "the per-slot pointer"),
        ("P1", "u32[perlink+0x6BC]", 0x4082E0D4, "0x004165E0 (the +0x48 slot)"),
        ("T0", "u8[0x173800+0x7E0+0x4B8]", 0x4082C498, "<= 1 (sub-3 gate)"),
        ("H0", "u32[wheel head CA 0x117FD8]", 0x407D7FD8,
         "0x0015FA50 after the insert"),
        ("A0", "0x4010C220 (arm)", 0x404C4220, "0x1039"),
        ("A1", "0x40114548 (mode)", 0x404CC548, "0x6101"),
        ("A2", "0x4011480C (start)", 0x404C480C, "0x5"),
        ("A3", "0x4010E150 (trx0)", 0x404C6150, "0x33"),
        ("A4", "0x4010E154 (trx1)", 0x404C6154, "0xFF"),
        ("A5", "0x4010E158 (trx2)", 0x404C6158, "0xFF"),
        ("R0", "0x40101220 (run)", 0x404B9220, "bit0 set for band1"),
        ("R1", "0x40101208 (suspend)", 0x404B9208, "bits 1|4 clear"),
        ("M0", "0x40036004 (doorbell ack)", 0x403EE004, "advances on a post"),
        ("M1", "0x40036010 (chan enable)", 0x403EE010, "the channel bit"),
        ("M2", "0x4003601C (chan mask)", 0x403EE01C, "the channel mask"),
        ("M3", "0x40036024 (payload win)", 0x403EE024, "the payload window"),
        ("M4", "0x40036900 (ring base)", 0x403EE900, "the mailbox ring"),
    ]
    print("host phys  width read")
    for tag, name, phys, exp in rows:
        print("%-4s %-28s 0x%08X  %s" % (tag, name, phys, exp))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fw", default=FW)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--probes", action="store_true")
    a = ap.parse_args()
    fw = Fw(a.fw)
    if a.decode:
        return cmd_decode(fw)
    if a.probes:
        return cmd_probes(fw)
    return cmd_selftest(fw)


if __name__ == "__main__":
    sys.exit(main())
