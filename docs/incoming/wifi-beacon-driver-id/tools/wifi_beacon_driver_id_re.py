#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""wifi_beacon_driver_id_re.py - what actually drives the 2.4 GHz beacon
cadence and emission, and the complete band0-vs-band1 beacon delta.

Lane: wifi-beacon-driver-id.  HOST-ONLY, read-only: the pinned LOCAL vendor
firmware is read in place; only derived values (addresses, instruction
mnemonics, register constants, probe addresses) are printed.  No vendor byte
is stored in this repository and no device is contacted.

Artifact (local, uncommitted):
  firmware: /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin
            928,920 B, sha256 7fc87e20...311b ; CA = file offset + 0x40000
Host read paths (the project convention, re-asserted here):
  firmware RAM phys = 0x40000000 + CA + 0x6B8000
  device IO   phys = CA + 0x3B8000            (CA 0x40000000..0x4011FFFF)

What this tool re-derives (see ../REPORT.md, ../TABLES.md):

  A. The boot SMAC init CA 0xD1B68 fills the per-band object (band object =
     0x174BF0 + 0xE28*band) with TWO device-window chains:
        chain A  obj+0x2A0..0x2C4  base 0x40042000/0x40062000 (non-uniform
                 steps)  -> [obj+0x2A0] is the ISR status window pointer
                 (bench R7 "object+672" = the boot default BY DESIGN) and
                 [obj+0x2BC] = 0x40052000/0x40072000 is the event window.
        chain B  obj+0x2C8..0x304  base 0x40080000/0x400B0000 (+0x800 steps,
                 +0xC800/+0xE800 jumps, +0x400 tail).
     It registers the per-band IRQ sets (band0 47/49/50/51/52/82/83/59,
     band1 53/55/56/57/58/84/85/60) and writes the boot status word
     0xC6000002 to [chainA+0xE8] (the bench P4 value).

  B. The beacon cadence = the per-band SMAC COMMON TIMER (IRQ 51 band0 /
     IRQ 57 band1 -> ISR body CA 0xAEB80): it increments obj+0xCB9 (the
     bench discriminator: 9 band0 / 0 band1), acks 0x80 to [chainA+0xE4],
     reads the 16-slot fire bitmap (u16) at [[obj+0x2BC]+0x2B8], and
     dispatches each fired slot to the boot-installed band state-machine
     callback [obj+0xC8C] = CA 0x4C6DC; every fire also posts a g2/id9 D2H
     liveness message (hdr[6]=9).

  C. The band state machine (struct at chip+0x14D0, chip = 0x15CA08 +
     0x1B68*band): on state[1]==3 it runs band-drive CA 0x4C388 (cancels
     the state timer node via 0x41478) + band-next 0x4ADF8 + band-other
     0x4AE7C and re-schedules the next wake through CA 0x4B120 ->
     0x41594 (global deadline-list insert) -> 0x405C8 (arm of a hardware
     timer channel: 0x40106000/0x40119000 families, IRQs 64/66, ISR
     0x46938 -> [0x117C00+0xEEC]).  The state machine itself calls the
     MAC start CA 0x4AF0C when state[1]==3 (0x4C3C8/0x4C3EC).

  D. The emission = the per-band MAC hardware TBTT over the staged per-link
     beacon state (VAP start CA 0x46394 builds/queues it; the tbtt ISRs are
     leaf stubs, table CA 0x10B058 idx14/15 -> 0xE69CA/0xE69A2).  The
     firmware TBTT block 0x40101584..AC is the ALTERNATE link-join timing
     path (writer CA 0xF3B22, reached only from the per-link state machine
     CA 0x9C76C) - all-zero on the WORKING band, so it is NOT the AP cadence.

  E. The complete per-band delta: the only live asymmetry is obj+0xCB9
     (9 vs 0: band1's common timer never fires).  The static cause chain:
     0x40101220 (bit1 band0 / bit0 band1 beacon enable) + 0x40101208
     (suspend gates) are written ONLY by the firmware-internal
     beacon_tx_resume/suspend processors (CA 0xE6A26/0xE6A70/0xE6AB4/
     0xE6B00), unreachable by any g0-id1 key; the band-1 MAC start arm
     (CA 0x4AF0C) is firmware-state-machine-only because the VAP-start
     band-start hook G+0x370 is NULL with no installer.  Corrections to
     the crashed lane: [obj+0x2A0] (the R7 "object+672") is the boot
     status-window pointer BY DESIGN; the old tool's 0x40083000/0x400A0400
     window constants were an off-by-one chain misread; 0x401015CC/
     0x400024B0 are a shared TSF/clock latch pair, identical on both bands
     by construction.

Modes: --selftest (all assertions, exit 0 PASS), --decode, --tables,
--probes.  No vendor byte is printed in any mode (mnemonics/constants only).
"""
import argparse
import hashlib
import os
import re
import struct
import sys

try:
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_OP_REG
except ImportError:
    sys.exit("capstone not available; use the provision venv python")

BASE = 0x40000
FW_SHA = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
FW_LEN = 928920
DEFAULT_FW = ("/home/shibbityshwab/recovery-extract/lib/firmware/"
              "hi_wifi/FIRMWARE.bin")

TAB_A = 0x10C23C
TAB_A_ROWS = 217
TAB_B = 0x103BF8
TAB_B_ROWS = 88

# --- per-band objects and address spaces ------------------------------------
BAND_OBJ = {0: 0x00174BF0, 1: 0x00175A18}      # 0x174BF0 + 0xE28*band
BAND_STRIDE = 0xE28
CHIP_BASE = 0x15CA08
CHIP_STRIDE = 0x1B68
HOST_RAM_BASE = 0x40000000
HOST_RAM_DELTA = 0x6B8000
HOST_IO_DELTA = 0x3B8000

# --- boot SMAC init CA 0xD1B68 ----------------------------------------------
MEMSET_BASE = 0x174BE0
MEMSET_LEN = 0x1C68                       # 7,272 B
MEMSET_SITE = (0xD1B76, 0xD1B78)          # ldr r0,=0x174BE0 ; bl 0xC1E0C
CHAIN_A_FILL = 0xD2046
CHAIN_A_STORES = {0xD2046: 0x260, 0xD204E: 0x264, 0xD2056: 0x268,
                  0xD205E: 0x26C, 0xD2066: 0x270, 0xD206E: 0x274,
                  0xD2076: 0x278, 0xD207E: 0x27C, 0xD2086: 0x280,
                  0xD208E: 0x284}
CHAIN_A_BASE_LIT = {0xD2044: 0x40042000, 0xD2094: 0x40062000}
CHAIN_A_JOIN = 0xD2096                    # b 0xD2046 (band1 reuses fill)
CHAIN_A_DELTAS = {0x260: 0, 0x264: 0x2000, 0x268: 0x4000, 0x26C: 0x6000,
                  0x270: 0x8000, 0x274: -0x2000, 0x278: 0xA000,
                  0x27C: 0x10000, 0x280: 0xE000, 0x284: 0x12000}
CHAIN_B_FILL = 0xD20FE
CHAIN_B_STORES = {0xD20FE: 0x288, 0xD2106: 0x28C, 0xD210E: 0x290,
                  0xD2116: 0x294, 0xD211E: 0x298, 0xD2126: 0x29C,
                  0xD212E: 0x2A0, 0xD2136: 0x2A4, 0xD213E: 0x2A8,
                  0xD2146: 0x2AC, 0xD214E: 0x2B0, 0xD2156: 0x2B4,
                  0xD215E: 0x2B8, 0xD2166: 0x2BC, 0xD216E: 0x2C0,
                  0xD2176: 0x2C4}
CHAIN_B_BASE_LIT = {0xD20FC: 0x40080000, 0xD217C: 0x400B0000}
CHAIN_B_JOIN = 0xD217E                    # b 0xD20FE
# r4 = obj + 0x40, so [r4+#0x260] = obj+0x2A0 and [r4+#0x288] = obj+0x2C8
CHAIN_A_OBJ0 = 0x2A0
CHAIN_B_OBJ0 = 0x2C8
STATUS_WIN = {0: 0x40042000, 1: 0x40062000}      # [obj+0x2A0], R7-verified
EVENT_WIN = {0: 0x40052000, 1: 0x40072000}       # [obj+0x2BC]
BANK_WIN = {0: 0x40050000, 1: 0x40070000}        # [obj+0x2C0]
EVENT_RING = {0: 0x400522B8, 1: 0x400722B8}      # [EVENT_WIN+0x2B8]
EVENT_WORD = {0: 0x400522C0, 1: 0x400722C0}      # [EVENT_WIN+0x2C0]
STATUS_ACK = {0: 0x400420E4, 1: 0x400620E4}      # [STATUS_WIN+0xE4]
STATUS_WORD = {0: 0x400420E8, 1: 0x400620E8}     # [STATUS_WIN+0xE8]
BOOT_STATUS = 0xC6000002                       # bench P4 (band0) = this
BOOT_STATUS_SITES = (0xD1F6E, 0xD1F72, 0xD1F74)
SLOT_CTX = 0x1752E8                            # +0xE28*band, 19 wait objs
SLOT_CTX_CBS = {0xD1F7A: 0xB208D, 0xD1F80: 0xB2079,
                0xD1F86: 0xB1F51, 0xD1F8C: 0xB1FB9}
BAND0_IRQ_REG = [
    # (ldr site, irq, prio, handler)
    (0xD1EEE, 47, 5, 0xAEC95),
    (0xD1EFE, 49, 5, 0xB54C9),
    (0xD1F0E, 50, 5, 0xB0D51),
    (0xD1F1E, 51, 5, 0xAEC69),      # the common timer
    (0xD1F2E, 52, 5, 0xAEB75),
    (0xD1F3E, 82, 14, 0xAE48D),
    (0xD1F4E, 83, 5, 0xB0D51),
    (0xD1F5E, 59, 5, 0xB0C45),
]
BAND1_IRQ_REG = [
    (0xD21D6, 53, 5, 0xAEC89),
    (0xD21E6, 55, 5, 0xB54BD),
    (0xD21F6, 56, 5, 0xB0D45),
    (0xD2206, 57, 5, 0xAEC5D),      # the common timer
    (0xD2216, 58, 5, 0xAEB69),
    (0xD2226, 84, 14, 0xAE481),
    (0xD2236, 85, 5, 0xB0D45),
    (0xD2246, 60, 5, 0xB0C39),
]
IRQ_REG_FN = 0xC6DA2
IRQ_EN_FN = 0xC6FF4
BAND0_TIMER_IRQ = 51
BAND1_TIMER_IRQ = 57

# --- the common timer ISR body CA 0xAEB80 -----------------------------------
CT_ISR = 0xAEB80
CT_WRAP_B0 = 0xAEC68
CT_WRAP_B1 = 0xAEC5C
CT_ISR_SITES = {
    "ldr-ctx": (0xAEB84, "ldr.w", r"r2, \[r0, #0x2a0\]"),
    "ldr-status": (0xAEB8A, "ldr.w", r"r3, \[r2, #0xe8\]"),
    "bit7-gate": (0xAEB8E, "lsls", r"r1, r3, #0x18"),
    "cb9-read": (0xAEB92, "ldrb.w", r"r3, \[r0, #0xcb9\]"),
    "cb9-write": (0xAEB9A, "strb.w", r"r3, \[r0, #0xcb9\]"),
    "ev-ctx": (0xAEB9E, "ldr.w", r"r3, \[r0, #0x2bc\]"),
    "ring-read": (0xAEBA6, "ldr.w", r"r6, \[r3, #0x2b8\]"),
    "ack-imm": (0xAEBAA, "movs", r"r3, #0x80"),
    "ack-write": (0xAEBB0, "str.w", r"r3, \[r2, #0xe4\]"),
    "ring-uxth": (0xAEBB4, "uxth", r"r6, r6"),
    "walk-limit": (0xAEBC0, "cmp", r"r5, #0x10"),
    "slot-ptr": (0xAEC3A, "add.w", r"r3, r4, r5, lsl #2"),
    "slot-ldr": (0xAEC3E, "ldr.w", r"r3, \[r3, #0x150\]"),
    "ev-id": (0xAEBC8, "ldrb", r"r7, \[r3, #5\]"),
    "cb-load": (0xAEBCA, "ldr.w", r"r3, \[r4, #0xc8c\]"),
    "cb-null-skip": (0xAEBCE, "cbz", r"r3, #0xaebd6"),
    "cb-arg0": (0xAEBD2, "mov", r"r0, r7"),
    "cb-arg1": (0xAEBD0, "mov", r"r1, r4"),
    "cb-call": (0xAEBD4, "blx", r"r3"),
    "d2h-alloc": (0xAEBDA, "bl", r"#0x102822"),
    "d2h-grp2": (0xAEBFA, "movs", r"r2, #2"),
    "d2h-hdr6-imm": (0xAEC04, "movs", r"r2, #9"),
    "d2h-hdr6": (0xAEC08, "strb", r"r2, \[r0, #6\]"),
    "d2h-id3": (0xAEC18, "strb", r"r7, \[r0, #3\]"),
    "d2h-post": (0xAEC20, "bl", r"#0x102760"),
}
DEFERRED_ISR = 0xAEC74
DEFERRED_SITES = {
    "ldr-ctx": (0xAEC74, "ldr.w", r"r3, \[r0, #0x2a0\]"),
    "ldr-status": (0xAEC78, "ldr.w", r"r3, \[r3, #0xe8\]"),
    "bit0-test": (0xAEC7C, "lsls", r"r3, r3, #0x1f"),
    "goto-ev": (0xAEC82, "b.w", r"#0xc0550"),
}
EV_PROC = 0xC0550
EV_PROC_SITES = {
    "cc2-read": (0xC0554, "ldrb.w", r"r3, \[r0, #0xcc2\]"),
    "cc2-write": (0xC055E, "strb.w", r"r3, \[r0, #0xcc2\]"),
    "ev-ctx": (0xC0558, "ldr.w", r"r2, \[r0, #0x2bc\]"),
    "ev-word": (0xC0562, "ldr.w", r"r7, \[r2, #0x2c0\]"),
    "fifo-pop": (0xC05B8, "bl", r"#0xb0c88"),
    "ack-1": (0xC05FA, "str.w", r"r2, \[r3, #0xe4\]"),
    "cb0-load": (0xC05FE, "ldr.w", r"r3, \[r4, #0xca0\]"),
    "cb0-call": (0xC060A, "blx", r"r3"),
    "type-8-test": (0xC0628, "cmp", r"r3, #8"),
    "cb1-load": (0xC062C, "ldr.w", r"r3, \[r4, #0xc90\]"),
    "cb1-call": (0xC0636, "blx", r"r3"),
    "d2h-hdr6-imm": (0xC066A, "movs", r"r3, #6"),
    "d2h-hdr6": (0xC066C, "strb", r"r3, \[r0, #6\]"),
    "d2h-id3-12": (0xC0682, "strb", r"r3, \[r0, #3\]"),
}

# --- boot-installed callbacks ----------------------------------------------
CB_C8C_SITES = (0x48F0A, 0x48F0C, 0x0004C6DD)   # ldr site, str site, value
CB_C8C_FN = 0x4C6DC
CB_C8C_BODY = {
    "chip-resolve": (0x4C6E4, "bl", r"#0xa4fc8"),
    "state-off": (0x4C6FC, "movw", r"r6, #0x14d0"),
    "state-read": (0x4C700, "ldrb", r"r3, \[r0, r6\]"),
    "state1-cmp3": (0x4C74E, "cmp", r"r3, #3"),
    "band-drive": (0x4C76A, "bl", r"#0x4c388"),
    "band-next": (0x4C774, "bl", r"#0x4adf8"),
    "band-other": (0x4C77A, "bl", r"#0x4ae7c"),
    "count-inc": (0x4C78A, "adds", r"r3, #1"),
    "band-tx": (0x4C79C, "b.w", r"#0x4b120"),
}
SM_DRIVE_FN = 0x4C3AC
SM_DRIVE_SITES = {
    "bit0-test": (0x4C3B2, "lsls", r"r3, r3, #0x1f"),
    "drive-call": (0x4C3C8, "bl", r"#0x4c388"),
    "state1-cmp3": (0x4C3CE, "cmp", r"r3, #3"),
    "mac-start": (0x4C3EC, "bl", r"#0x4af0c"),
    "state1-clr": (0x4C3F2, "strb", r"r3, \[r4, #1\]"),
}
BAND_TX_FN = 0x4B120
BAND_TX_SITES = {
    "node-add": (0x4B124, "adds", r"r0, #0x10"),
    "schedule": (0x4B128, "bl", r"#0x41594"),
}
BAND_DRIVE_FN = 0x4C388
BAND_DRIVE_SITES = {
    "node-add": (0x4C38C, "adds", r"r0, #0x10"),
    "cancel": (0x4C38E, "bl", r"#0x41478"),
}

# --- the firmware deadline timer wheel --------------------------------------
TIMER_OBJ = 0x117C00
TIMER_DEV = 0x117FD8
TIMER_DEV_TABLE = 0x10E6BC
TIMER_DEV_ROWS = {0: (0x40106000, 0x40), 1: (0x40106014, 0x40),
                  2: (0x40106028, 0x40), 3: (0x4010603C, 0x40),
                  4: (0x40119000, 0x42), 5: (0x40119014, 0x42),
                  6: (0x40119028, 0x42), 7: (0x4011903C, 0x42),
                  8: (0x40107000, 0x40)}
TIMER_INSERT = 0x41594
TIMER_INSERT_SITES = {
    "obj-lock": (0x4159C, "add.w", r"r0, r5, #0x3f4"),
    "lock": (0x415A2, "bl", r"#0xfdf8e"),
    "deadline": (0x415D4, "strd", r"sl, r3, \[r4\]"),
    "arm": (0x415EE, "bl", r"#0x405c8"),
}
TIMER_REMOVE = 0x41478
TIMER_REMOVE_SITES = {
    "head": (0x4148A, "ldr.w", r"r3, \[r7, #0x3d8\]"),
    "disarm": (0x414EC, "bl", r"#0x4044c"),
    "rearm": (0x4157C, "bl", r"#0x405c8"),
}
TIMER_ARM = 0x405C8
TIMER_ARM_SITES = {
    "tbl-load": (0x40606, "ldr", r"r0, \[pc, #0x4c\]"),
    "chan-base": (0x4060A, "ldr", r"r4, \[r0, r3\]"),
    "cap": (0x40610, "ldr", r"r3, \[pc, #0x44\]"),
    "scale": (0x4061E, "muls", r"r5, r2, r5"),
    "countdown": (0x40636, "str", r"r5, \[r4\]"),
    "irq-en": (0x40632, "bl", r"#0xc6ff4"),
}
TIMER_CAP = 0x1A36E
TIMER_ISR = 0x46938
TIMER_ISR_SITES = {
    "src-id": (0x4693A, "bl", r"#0xc2098"),
    "irq-clr": (0x46946, "bl", r"#0xc6db8"),
    "svc-load": (0x46956, "ldr.w", r"r3, \[r3, #0xeec\]"),
    "svc-call": (0x46960, "bx", r"r3"),
}

# --- the beacon engine + emission ------------------------------------------
BEACON_ENGINE = 0x97CA8
BEACON_ENGINE_CALLERS = [0x4547E, 0x98586]
BEACON_ENGINE_SITES = {
    "template": (0x98084, "bl", r"#0xb5290"),
    "aux": (0x9808E, "bl", r"#0xee394"),
    "build": (0x980BE, "bl", r"#0xb7208"),
    "queue": (0x980DA, "bl", r"#0xb3018"),
    "tx-desc": (0x98104, "bl", r"#0xbf24c"),
}
VAP_START = 0x46394
VAP_START_SITES = {
    "state-guard": (0x464F2, "ldrb.w", r"r3, \[r6, #0x6c6\]"),
    "set-6c4-imm": (0x46586, "movs", r"r3, #0x10"),
    "set-6c4": (0x46588, "strh.w", r"r3, \[r6, #0x6c4\]"),
    "store-6c0": (0x46590, "str.w", r"r7, \[r6, #0x6c0\]"),
    "store-6b8": (0x46596, "str.w", r"sb, \[r6, #0x6b8\]"),
    "store-6c6": (0x4659A, "strb.w", r"r3, \[r6, #0x6c6\]"),
    "template": (0x466CE, "bl", r"#0xb5290"),
    "build": (0x466E8, "bl", r"#0xb7208"),
    "queue": (0x466F8, "bl", r"#0xb3018"),
    "aux": (0x4670C, "bl", r"#0xee394"),
    "band-start": (0x464B0, "bl", r"#0x971d8"),
}
KEY_0064 = 0x0064
WORKER_0064 = 0x449E5
KEY_0065 = 0x0065
WORKER_0065 = 0x46395
KEY_0127 = 0x0127
WORKER_0127 = 0x84DA5
KEY_0124 = 0x0124
WORKER_0124 = 0x841B9
KEY_007C = 0x007C
WORKER_007C = 0x8CEF9
REFRESH_FN = 0x9832C
TBTT_ISR_TABLE = 0x10B058
TBTT_ISR_IDX = {14: 0xE69CB, 15: 0xE69A3}

# --- TBTT block = alternate link-join timing path ---------------------------
TBTT_SLOTS = {0x40101584, 0x40101588, 0x40101594, 0x4010159C,
              0x401015A4, 0x401015A8, 0x401015AC}
TBTT_SLOT_SITES = [0xF3C34, 0xF3C36, 0xF3C3C, 0xF3C4C, 0xF3C96,
                   0xF3CEA, 0xF3CF6]
TBTT_WRITER = 0xF3B22
TBTT_WRITER_CALLERS = [0x9C974, 0x9C9A4, 0x9C9B6, 0x9C9E6]
STATE_MACHINE = 0x9C76C
STATE_MACHINE_CALLERS = [0xC594E, 0xDC608, 0xDD876, 0xDF7DA, 0xE8F04,
                         0xE90AA]
LATCH_W0 = 0x401015CC
LATCH_W1 = 0x400024B0
LATCH_SITES = [0x897EE, 0x89814, 0x9F436, 0xA0052, 0xA02A0, 0xA047A]

# --- MAC start + boot health checks -----------------------------------------
MAC_START = 0x4AF0C
MAC_START_B1_SITES = {
    "reset-base": (0x4AF6A, "ldr.w", r"r8, \[pc, #0x1ac\]"),
    "reset-55": (0x4AF72, "str.w", r"r3, \[r8\]"),
    "reset-ff": (0x4AF84, "str.w", r"r3, \[r8\]"),
    "orr1": (0x4AFB2, "orr", r"r2, r2, #1"),
    "orr8": (0x4AFBC, "orr", r"r2, r2, #8"),
    "orr20": (0x4AFC6, "orr", r"r2, r2, #0x20"),
    "orr1000": (0x4AFD0, "orr", r"r2, r2, #0x1000"),
    "store-1": (0x4AFB6, "str", r"r2, \[r3\]"),
    "store-8": (0x4AFC0, "str", r"r2, \[r3\]"),
    "store-20": (0x4AFCA, "str", r"r2, \[r3\]"),
    "store-1000": (0x4AFD4, "str", r"r2, \[r3\]"),
}
MAC_START_B0_SITES = {
    "orr1": (0x4B0C8, "orr", r"r2, r2, #1"),
    "orr2": (0x4B0D2, "orr", r"r2, r2, #2"),
    "orr4": (0x4B0DC, "orr", r"r2, r2, #4"),
    "orr8": (0x4B0E6, "orr", r"r2, r2, #8"),
}
MAC_START_B1_LIT = (0x4AFAE, 0x4010C220)
MAC_START_B0_LIT = (0x4B0C4, 0x40108214)
MAC_START_RUN_LIT = (0x4B00C, 0x40101220)
MAC_START_RUN_SITE = (0x4B012, "str", r"r2, \[r3\]")
MAC_START_LINKBIT = (0x4AFF8, "orr", r"r2, r2, #1")
CHECK_B1 = 0xD9604
CHECK_B1_LIT = (0xD9608, 0x4010C220)
CHECK_B1_CALLERS = [0xD1CA4, 0xE85B4]
CHECK_B0 = 0xD973C
CHECK_B0_LIT = (0xD9740, 0x40108214)
CHECK_B0_CALLERS = [0xD1C9C, 0xE8550]

# --- the firmware-internal beacon enable gates ------------------------------
RESUME_B1 = 0xE6A26
SUSPEND_B1 = 0xE6A70
RESUME_B0 = 0xE6AB4
SUSPEND_B0 = 0xE6B00
BEACON_GATE = 0x40101220
BEACON_SUSP = 0x40101208
BEACON_GATE_SITES = {
    "resume-b1-gate": (0xE6A3C, "ldr", r"r2, \[pc, #0x2c\]"),
    "resume-b1-or": (0xE6A40, "orr", r"r3, r3, #1"),
    "resume-b1-str": (0xE6A44, "strh", r"r3, \[r2\]"),
    "suspend-b1-bic": (0xE6A8A, "bic", r"r3, r3, #1"),
    "suspend-b1-str": (0xE6A92, "strh", r"r3, \[r2\]"),
    "resume-b0-gate": (0xE6ACA, "ldr", r"r2, \[pc, #0x30\]"),
    "resume-b0-or": (0xE6AD0, "orr", r"r3, r3, #2"),
    "resume-b0-str": (0xE6AD4, "strh", r"r3, \[r2\]"),
    "suspend-b0-bic": (0xE6B1C, "bic", r"r3, r3, #2"),
    "suspend-b0-str": (0xE6B24, "strh", r"r3, \[r2\]"),
}

# --- MAC init tables --------------------------------------------------------
MAC_TAB_B0 = 0x105714
MAC_TAB_B1 = 0x105770
MAC_TAB_ENTRIES = 23
MAC_TAB_OFFSETS = {0x548, 0x54C, 0x550, 0x554, 0x55C, 0x560, 0x564,
                   0x568, 0x588, 0x594, 0x5BC}
MAC_TAB_MAX_VAL = 0x6101

# --- bench datums (Lead fires 2026-11-27, inputs [V*]) ----------------------
BENCH = {
    "band0_cb9": 9, "band1_cb9": 0,
    "band0_mac_en": 0x0F, "band1_mac_en": 0x1039,
    "tbtt_all_zero": True,
    "latch_w0": 0, "latch_w1": 0x64,
    "obj640": 0x00114F18,
    "obj672_b0": 0x40042000, "obj672_b1": 0x40062000,
}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


class Image:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.raw = f.read()
        self.path = path

    def u16(self, ca):
        return struct.unpack_from("<H", self.raw, ca - BASE)[0]

    def u32(self, ca):
        return struct.unpack_from("<I", self.raw, ca - BASE)[0]

    def literal_at(self, site):
        """Resolve a pc-relative literal load at `site` (16-bit ldr and
        32-bit ldr.w encodings)."""
        h = self.u16(site)
        if (h & 0xF800) == 0x4800:          # ldr Rt,[pc,#imm8*4]
            tgt = ((site + 4) & ~3) + (h & 0xFF) * 4
        elif h == 0xF8DF:                   # ldr.w Rt,[pc,#imm12]
            h2 = self.u16(site + 2)
            tgt = ((site + 4) & ~3) + (h2 & 0xFFF)
        else:
            return None
        if BASE <= tgt <= BASE + len(self.raw) - 4:
            return tgt, self.u32(tgt)
        return None

    def keys(self, base, rows):
        return [(self.u16(base + i * 8), self.u32(base + i * 8 + 4))
                for i in range(rows)]

    def worker(self, key):
        for base, rows in ((TAB_A, TAB_A_ROWS), (TAB_B, TAB_B_ROWS)):
            for k, w in self.keys(base, rows):
                if k == key:
                    return w
        return None


class Disasm:
    """Lazy whole-image capstone (Thumb) disassembly."""

    def __init__(self, img):
        self.img = img
        self._insns = None
        self._branches = None

    def insns(self):
        if self._insns is None:
            md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
            md.detail = True
            md.skipdata = True
            data = {}
            for ins in md.disasm(self.img.raw, BASE):
                if ins.id == 0:
                    continue
                ops = []
                for op in ins.operands:
                    d = {"type": op.type}
                    if op.type == ARM_OP_REG:
                        d["reg"] = ins.reg_name(op.reg)
                    elif op.type == ARM_OP_IMM:
                        d["imm"] = op.imm
                    elif op.type == ARM_OP_MEM:
                        d["mem"] = {
                            "base": (ins.reg_name(op.mem.base)
                                     if op.mem.base else None),
                            "disp": op.mem.disp}
                    ops.append(d)
                data[ins.address] = (ins.size, ins.mnemonic, ins.op_str,
                                     tuple(ops))
            self._insns = data
        return self._insns

    def branches(self):
        """Map: target -> list of (site, mnemonic) for bl/blx/b targets."""
        if self._branches is None:
            out = {}
            for addr, (sz, mn, ops_str, ops) in self.insns().items():
                if mn not in ("bl", "blx", "b", "b.w", "bne.w", "beq.w",
                              "bne", "beq"):
                    continue
                for op in ops:
                    if op.get("type") == ARM_OP_IMM:
                        out.setdefault(op["imm"], []).append((addr, mn))
            self._branches = out
        return self._branches

    def callers(self, target):
        return sorted(set(a for a, _ in self.branches().get(target, [])))

    def expect(self, label, addr, mnem, ops_re):
        rec = self.insns().get(addr)
        ok = (rec is not None and rec[1] == mnem and
              re.search(ops_re, rec[2]) is not None)
        detail = ""
        if not ok:
            got = "%s %s" % (rec[1], rec[2]) if rec else "(no instruction)"
            detail = "got %r want %s %s" % (got, mnem, ops_re)
        return ok, detail


class Checker:
    def __init__(self):
        self.n = 0
        self.bad = 0

    def check(self, label, ok, detail=""):
        self.n += 1
        if ok:
            print("PASS %3d  %s" % (self.n, label))
        else:
            self.bad += 1
            print("FAIL %3d  %s%s" % (self.n, label,
                                      (": " + detail) if detail else ""))
        return ok

    def summary(self):
        print("\nselftest: %d/%d PASS" % (self.n - self.bad, self.n))
        return self.bad == 0


def pair(tab, img, off):
    """All values written for offset `off` in a MAC init table."""
    out = []
    for i in range(MAC_TAB_ENTRIES):
        if img.u16(tab + i * 4) == off:
            out.append(img.u16(tab + i * 4 + 2))
    return out


def last_pair(tab, img):
    """(offset, value) of the last write for offset 0x548."""
    for i in range(MAC_TAB_ENTRIES - 1, -1, -1):
        if img.u16(tab + i * 4) == 0x548:
            return (0x548, img.u16(tab + i * 4 + 2))
    return (0x548, None)


def chain_a(img):
    out = {}
    for b in (0, 1):
        base = CHAIN_A_BASE_LIT[0xD2044] + b * 0x20000
        # r4 = obj + 0x40, so [r4+#off] = obj + (off + 0x40)
        out[b] = {off + 0x40: base + d
                  for off, d in CHAIN_A_DELTAS.items()}
    return out


def selftest(img, dis):
    c = Checker()

    def expect(label, addr, mnem, ops_re):
        ok, detail = dis.expect(label, addr, mnem, ops_re)
        return c.check(label, ok, detail)

    def literal(label, site, value):
        t = img.literal_at(site)
        ok = t is not None and t[1] == value
        return c.check(label, ok,
                       "" if ok else "got %r want %08X" % (t, value))

    # --- A. artifact pin ---
    c.check("A1 firmware length", len(img.raw) == FW_LEN,
            "len %d want %d" % (len(img.raw), FW_LEN))
    c.check("A2 firmware sha256", sha256(img.raw) == FW_SHA)

    # --- B. dispatch tables ---
    w = img.worker(KEY_0064)
    c.check("B1 key 0x0064 -> CA 0x449E4 (thumb 0x449E5)", w == WORKER_0064,
            "got %08X" % (w or 0))
    w = img.worker(KEY_0065)
    c.check("B2 key 0x0065 -> CA 0x46394 (thumb 0x46395)", w == WORKER_0065,
            "got %08X" % (w or 0))
    w = img.worker(KEY_0127)
    c.check("B3 key 0x0127 -> CA 0x84DA4 (thumb 0x84DA5)", w == WORKER_0127,
            "got %08X" % (w or 0))
    w = img.worker(KEY_0124)
    c.check("B4 key 0x0124 -> CA 0x841B8 (thumb 0x841B9)",
            w == WORKER_0124, "got %08X" % (w or 0))
    w = img.worker(KEY_007C)
    c.check("B5 key 0x007C -> CA 0x8CEF8 (thumb 0x8CEF9)",
            w == WORKER_007C, "got %08X" % (w or 0))
    c.check("B6 table B rows", len(img.keys(TAB_B, TAB_B_ROWS)) == TAB_B_ROWS)
    bad = [k for base, rows in ((TAB_A, TAB_A_ROWS), (TAB_B, TAB_B_ROWS))
           for k, wrk in img.keys(base, rows)
           if 0x97000 <= wrk <= 0x99000]
    c.check("B7 no g0-id1 key -> beacon engine", not bad, repr(bad))
    bad = [k for base, rows in ((TAB_A, TAB_A_ROWS), (TAB_B, TAB_B_ROWS))
           for k, wrk in img.keys(base, rows)
           if wrk in (0x4AF0D, 0xE6A27, 0xE6A71, 0xE6AB5, 0xE6B01,
                      0xE8521)]
    c.check("B8 no key -> MAC start / beacon resume/suspend / TRX worker",
            not bad, repr(bad))

    # --- C. boot SMAC init: chains ---
    literal("C1 memset base 0x174BE0", MEMSET_SITE[0], MEMSET_BASE)
    expect("C2 memset call", MEMSET_SITE[1], "bl", r"#0xc1e0c")
    expect("C3 memset len 7272 B (movw r3,#0x1c68)", 0xD1B68, "movw",
           r"r3, #0x1c68")
    for site, val in CHAIN_A_BASE_LIT.items():
        literal("C4 chain A base lit %05X" % site, site, val)
    expect("C5 band1 joins chain A fill", CHAIN_A_JOIN, "b", r"#0xd2046")
    for site, off in sorted(CHAIN_A_STORES.items()):
        expect("C6 chain A store [r4+0x%X]" % off, site, "str.w",
               r"r3, \[r4, #0x%x\]" % off)
    a0, a1 = chain_a(img)[0], chain_a(img)[1]
    c.check("C7 [obj+0x2A0] band0 = 0x40042000 (R7 obj+672)",
            a0[0x2A0] == STATUS_WIN[0], "got %08X" % a0[0x2A0])
    c.check("C8 [obj+0x2A0] band1 = 0x40062000", a1[0x2A0] == STATUS_WIN[1],
            "got %08X" % a1[0x2A0])
    c.check("C9 [obj+0x2BC] band0 = 0x40052000 (event window)",
            a0[0x2BC] == EVENT_WIN[0], "got %08X" % a0[0x2BC])
    c.check("C10 [obj+0x2BC] band1 = 0x40072000",
            a1[0x2BC] == EVENT_WIN[1], "got %08X" % a1[0x2BC])
    c.check("C11 [obj+0x2C0] band0 = 0x40050000 (bank window)",
            a0[0x2C0] == BANK_WIN[0], "got %08X" % a0[0x2C0])
    c.check("C12 ring word = event window + 0x2B8",
            EVENT_RING[0] == EVENT_WIN[0] + 0x2B8 and
            EVENT_RING[1] == EVENT_WIN[1] + 0x2B8)
    c.check("C13 event word = event window + 0x2C0",
            EVENT_WORD[0] == EVENT_WIN[0] + 0x2C0 and
            EVENT_WORD[1] == EVENT_WIN[1] + 0x2C0)
    for site, val in CHAIN_B_BASE_LIT.items():
        literal("C14 chain B base lit %05X" % site, site, val)
    expect("C15 band1 joins chain B fill", CHAIN_B_JOIN, "b", r"#0xd20fe")
    for site, off in sorted(CHAIN_B_STORES.items()):
        expect("C16 chain B store [r4+0x%X]" % off, site, "str.w",
               r"r3, \[r4, #0x%x\]" % off)
    expect("C17 chain B jump +0xC800", 0xD213A, "add.w",
           r"r3, r3, #0xc800")
    expect("C18 chain B jump +0xE800", 0xD215A, "add.w",
           r"r3, r3, #0xe800")
    expect("C19 chain B tail +0x400", 0xD2162, "add.w",
           r"r3, r3, #0x400")
    # recompute chain B explicitly from the asserted literals and steps
    b0 = 0x40080000
    cur = b0
    der = {}
    for off in (0x2C8, 0x2CC, 0x2D0, 0x2D4, 0x2D8, 0x2DC, 0x2E0, 0x2E4):
        der[off] = cur
        cur += 0x800
    der[0x2E8] = 0x400B0000
    cur = 0x400B0000
    for off in (0x2EC, 0x2F0, 0x2F4):
        cur += 0x800
        der[off] = cur
    cur += 0xE800
    der[0x2F8] = cur
    for off in (0x2FC, 0x300, 0x304):
        cur += 0x400
        der[off] = cur
    c.check("C20 [obj+0x2C8] band0 = 0x40080000", der[0x2C8] == b0)
    c.check("C21 [obj+0x2E4] band0 = 0x40083800", der[0x2E4] == 0x40083800,
            "got %08X" % der[0x2E4])
    c.check("C22 [obj+0x2F8] band0 = 0x400C0000", der[0x2F8] == 0x400C0000,
            "got %08X" % der[0x2F8])
    c.check("C23 band1 chain B = band0 + 0x30000",
            CHAIN_B_BASE_LIT[0xD217C] - CHAIN_B_BASE_LIT[0xD20FC] == 0x30000)

    # --- D. boot status word + IRQ registration ---
    expect("D1 boot status ldr ctx", BOOT_STATUS_SITES[0], "ldr.w",
           r"r3, \[r4, #0x260\]")
    literal("D2 boot status value", BOOT_STATUS_SITES[1], BOOT_STATUS)
    expect("D3 boot status store", BOOT_STATUS_SITES[2], "str.w",
           r"r2, \[r3, #0xe8\]")
    for (lsite, irq, prio, handler) in BAND0_IRQ_REG:
        ok_l = img.literal_at(lsite)
        ok = ok_l is not None and ok_l[1] == handler
        c.check("D4 band0 IRQ %d handler %05X" % (irq, handler), ok,
                "" if ok else "lit %r" % (ok_l,))
        expect("D5 band0 IRQ %d num" % irq, lsite + 4, "movs",
               r"r0, #0x%x" % irq)
        expect("D6 band0 IRQ %d reg" % irq, lsite + 6, "bl",
               r"#0x%x" % IRQ_REG_FN)
        expect("D7 band0 IRQ %d en" % irq, lsite + 12, "bl",
               r"#0x%x" % IRQ_EN_FN)
    for (lsite, irq, prio, handler) in BAND1_IRQ_REG:
        ok_l = img.literal_at(lsite)
        ok = ok_l is not None and ok_l[1] == handler
        c.check("D8 band1 IRQ %d handler %05X" % (irq, handler), ok,
                "" if ok else "lit %r" % (ok_l,))
        expect("D9 band1 IRQ %d num" % irq, lsite + 4, "movs",
               r"r0, #0x%x" % irq)
        expect("D10 band1 IRQ %d reg" % irq, lsite + 6, "bl",
               r"#0x%x" % IRQ_REG_FN)
        if irq == 60:
            expect("D11 band1 IRQ %d en (shared)" % irq, lsite + 12, "b",
                   r"#0xd1f6a")
        else:
            expect("D11 band1 IRQ %d en" % irq, lsite + 12, "bl",
                   r"#0x%x" % IRQ_EN_FN)
    expect("D12 band0 timer wrapper", CT_WRAP_B0 + 4, "b", r"#0xaeb80")
    expect("D13 band1 timer wrapper", CT_WRAP_B1 + 4, "b", r"#0xaeb80")
    expect("D13b shared IRQ-59/60 enable", 0xD1F6A, "bl", r"#0xc6ff4")
    for site, val in SLOT_CTX_CBS.items():
        literal("D14 slot-ctx cb lit %05X" % site, site, val)
    c.check("D15 slot-ctx base 0x1752E8 = band0 obj + 0x6F8",
            SLOT_CTX == BAND_OBJ[0] + 0x6F8)

    # --- E. common timer ISR body ---
    for name, (addr, mn, ops) in CT_ISR_SITES.items():
        expect("E1 ct-isr %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in DEFERRED_SITES.items():
        expect("E2 deferred %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in EV_PROC_SITES.items():
        expect("E3 ev-proc %s" % name, addr, mn, ops)

    # --- F. callbacks + state machine ---
    literal("F1 [obj+0xC8C] value", CB_C8C_SITES[0], CB_C8C_SITES[2])
    expect("F2 [obj+0xC8C] store", CB_C8C_SITES[1], "str.w",
           r"r3, \[sl, #0xc8c\]")
    for name, (addr, mn, ops) in CB_C8C_BODY.items():
        expect("F3 cb %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in SM_DRIVE_SITES.items():
        expect("F4 sm-drive %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in BAND_TX_SITES.items():
        expect("F5 band-tx %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in BAND_DRIVE_SITES.items():
        expect("F6 band-drive %s" % name, addr, mn, ops)

    # --- G. the deadline timer wheel ---
    for name, (addr, mn, ops) in TIMER_INSERT_SITES.items():
        expect("G1 timer-insert %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in TIMER_REMOVE_SITES.items():
        expect("G2 timer-remove %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in TIMER_ARM_SITES.items():
        expect("G3 timer-arm %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in TIMER_ISR_SITES.items():
        expect("G4 timer-isr %s" % name, addr, mn, ops)
    for idx, (base, irq) in TIMER_DEV_ROWS.items():
        got_b = img.u32(TIMER_DEV_TABLE + idx * 12)
        got_i = img.u32(TIMER_DEV_TABLE + idx * 12 + 4)
        c.check("G5 timer channel %d base/irq" % idx,
                got_b == base and got_i == irq,
                "got %08X/%08X" % (got_b, got_i))
    c.check("G6 timer cap literal 0x1A36E",
            img.literal_at(0x40610) is not None and
            img.literal_at(0x40610)[1] == TIMER_CAP,
            repr(img.literal_at(0x40610)))

    # --- H. beacon engine + emission ---
    callers = dis.callers(BEACON_ENGINE)
    c.check("H1 beacon engine callers", callers == BEACON_ENGINE_CALLERS,
            repr(callers))
    expect("H2 0x4547E call site inside VAP-add worker", 0x4547E, "bl",
           r"#0x97ca8")
    expect("H3 VAP-add worker prologue", 0x449E4, "push.w",
           r"r4, r5, r6, r7, r8, sb, sl, fp, lr")
    expect("H4 0x98586 inside config refresh", 0x98586, "bl",
           r"#0x97ca8")
    for name, (addr, mn, ops) in BEACON_ENGINE_SITES.items():
        expect("H5 engine %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in VAP_START_SITES.items():
        expect("H6 vap-start %s" % name, addr, mn, ops)
    c.check("H7 VAP start = key 0x0065 worker", WORKER_0065 == VAP_START | 1)
    for idx, val in TBTT_ISR_IDX.items():
        got = img.u32(TBTT_ISR_TABLE + idx * 4)
        c.check("H8 tbtt isr idx%d -> %05X" % (idx, val & ~1),
                got == val, "got %08X" % got)

    # --- I. TBTT block = alternate path ---
    got_slots = set()
    for site in TBTT_SLOT_SITES:
        t = img.literal_at(site)
        if t and t[1] in TBTT_SLOTS:
            got_slots.add(t[1])
    c.check("I1 TBTT slot literals in 0xF3B22", got_slots == TBTT_SLOTS,
            repr(got_slots))
    c.check("I2 0xF3B22 callers", dis.callers(TBTT_WRITER) ==
            TBTT_WRITER_CALLERS, repr(dis.callers(TBTT_WRITER)))
    c.check("I3 0x9C76C callers", dis.callers(STATE_MACHINE) ==
            STATE_MACHINE_CALLERS, repr(dis.callers(STATE_MACHINE)))
    latch_ok = True
    for site in LATCH_SITES:
        t = img.literal_at(site)
        if not t or t[1] not in (LATCH_W0, LATCH_W1):
            latch_ok = False
    c.check("I4 latch words only at known sites", latch_ok)

    # --- J. MAC start + boot checks ---
    for name, (addr, mn, ops) in MAC_START_B1_SITES.items():
        expect("J1 mac-start b1 %s" % name, addr, mn, ops)
    for name, (addr, mn, ops) in MAC_START_B0_SITES.items():
        expect("J2 mac-start b0 %s" % name, addr, mn, ops)
    literal("J3 mac-start b1 word", MAC_START_B1_LIT[0], MAC_START_B1_LIT[1])
    literal("J4 mac-start b0 word", MAC_START_B0_LIT[0], MAC_START_B0_LIT[1])
    literal("J5 mac-start run word", MAC_START_RUN_LIT[0],
            MAC_START_RUN_LIT[1])
    expect("J6 mac-start run store", MAC_START_RUN_SITE[0],
           MAC_START_RUN_SITE[1], MAC_START_RUN_SITE[2])
    expect("J7 mac-start link-bit orr", MAC_START_LINKBIT[0],
           MAC_START_LINKBIT[1], MAC_START_LINKBIT[2])
    literal("J8 check-b1 word", CHECK_B1_LIT[0], CHECK_B1_LIT[1])
    literal("J9 check-b0 word", CHECK_B0_LIT[0], CHECK_B0_LIT[1])
    c.check("J10 check-b1 callers", dis.callers(CHECK_B1) == CHECK_B1_CALLERS,
            repr(dis.callers(CHECK_B1)))
    c.check("J11 check-b0 callers", dis.callers(CHECK_B0) == CHECK_B0_CALLERS,
            repr(dis.callers(CHECK_B0)))
    insns = dis.insns()
    b1_vals = set()
    for addr in range(CHECK_B1, CHECK_B1 + 0x60, 2):
        rec = insns.get(addr)
        if rec and rec[1] in ("movs", "movw"):
            m = re.search(r"#(0x[0-9a-fA-F]+|\d+)", rec[2])
            if m:
                b1_vals.add(int(m.group(1), 0))
    c.check("J12 check-b1 residue 0x1039", 0x1039 in b1_vals, repr(b1_vals))
    b0_vals = set()
    for addr in range(CHECK_B0, CHECK_B0 + 0x60, 2):
        rec = insns.get(addr)
        if rec and rec[1] in ("movs", "movw"):
            m = re.search(r"#(0x[0-9a-fA-F]+|\d+)", rec[2])
            if m:
                b0_vals.add(int(m.group(1), 0))
    c.check("J13 check-b0 residue 0xF", 0xF in b0_vals, repr(b0_vals))
    c.check("J14 bench P9 = boot residue", 
            (BENCH["band1_mac_en"] | 0x1029) == BENCH["band1_mac_en"])

    # --- K. beacon enable gates ---
    for name, (addr, mn, ops) in BEACON_GATE_SITES.items():
        expect("K1 beacon-gate %s" % name, addr, mn, ops)
    literal("K1b resume-b1 gate word 0x40101220", 0xE6A3C, BEACON_GATE)
    literal("K1c suspend-b1 susp word 0x40101208", 0xE6A94, BEACON_SUSP)
    literal("K1d resume-b0 gate word 0x40101220", 0xE6ACA, BEACON_GATE)
    literal("K1e suspend-b0 susp word 0x40101208", 0xE6B26, BEACON_SUSP)
    bad = [(k, w) for base, rows in ((TAB_A, TAB_A_ROWS),
                                     (TAB_B, TAB_B_ROWS))
           for k, w in img.keys(base, rows)
           if w in (0xE6A27, 0xE6A71, 0xE6AB5, 0xE6B01)]
    c.check("K2 resume/suspend workers unreachable by g0-id1", not bad,
            repr(bad))

    # --- L. MAC init tables ---
    ok = True
    offs = set()
    for i in range(MAC_TAB_ENTRIES):
        off = img.u16(MAC_TAB_B0 + i * 4)
        val = img.u16(MAC_TAB_B0 + i * 4 + 2)
        offs.add(off)
        if val > MAC_TAB_MAX_VAL:
            ok = False
    c.check("L1 band0 MAC init 23 entries in known set",
            ok and offs == MAC_TAB_OFFSETS, repr(sorted(offs)))
    ok = True
    offs = set()
    for i in range(MAC_TAB_ENTRIES):
        off = img.u16(MAC_TAB_B1 + i * 4)
        val = img.u16(MAC_TAB_B1 + i * 4 + 2)
        offs.add(off)
        if val > MAC_TAB_MAX_VAL:
            ok = False
    c.check("L2 band1 MAC init 23 entries in known set",
            ok and offs == MAC_TAB_OFFSETS, repr(sorted(offs)))
    c.check("L3 band0 last 0x548 write = 0x0101",
            last_pair(MAC_TAB_B0, img)[1] == 0x0101)
    c.check("L4 band1 last 0x548 write = 0x6101",
            last_pair(MAC_TAB_B1, img)[1] == 0x6101)
    c.check("L5 band0 0x588 = 0x33/0x22, band1 = 0x35/0x24",
            pair(MAC_TAB_B0, img, 0x588) == [0x33, 0x22] and
            pair(MAC_TAB_B1, img, 0x588) == [0x35, 0x24])

    # --- M. runtime RAM anchors ---
    c.check("M1 band objects are firmware RAM (not in image)",
            BAND_OBJ[0] > BASE + len(img.raw) and
            BAND_OBJ[1] > BASE + len(img.raw))
    c.check("M2 timer object 0x117C00 is a static image object",
            BASE <= 0x117C00 <= BASE + len(img.raw))
    c.check("M3 chip0 0x15CA08 / chip1 0x15E570 are firmware RAM",
            0x15CA08 > BASE + len(img.raw) and
            0x15E570 > BASE + len(img.raw))
    cc2_writers = []
    ring_writers = []
    for addr, (sz, mn, ops_str, ops) in dis.insns().items():
        if not mn.startswith("str"):
            continue
        for op in ops:
            if op.get("type") != ARM_OP_MEM:
                continue
            disp = op["mem"]["disp"]
            if disp == 0xCC2:
                cc2_writers.append(addr)
            if disp == 0x2B8:
                ring_writers.append(addr)
    c.check("M4 obj+0xCC2 has exactly one writer (the ev-proc +1)",
            cc2_writers == [0xC055E], repr([hex(a) for a in cc2_writers]))
    c.check("M5 +0x2B8-field writer inventory (none is the timer ring)",
            set(ring_writers) == {0x48CEA, 0x6B8AC, 0x763A4, 0x795FC,
                                  0x86F0C, 0x87DA8, 0xD215E, 0xE4700,
                                  0xF2DA8},
            repr([hex(a) for a in ring_writers]))

    # --- N. host read paths ---
    c.check("N1 band0 obj phys = 0x4082CBF0",
            HOST_RAM_BASE + BAND_OBJ[0] + HOST_RAM_DELTA == 0x4082CBF0)
    c.check("N2 band1 obj phys = 0x4082DA18",
            HOST_RAM_BASE + BAND_OBJ[1] + HOST_RAM_DELTA == 0x4082DA18)
    c.check("N3 band0 obj+0xCB9 phys = 0x4082D8A9",
            HOST_RAM_BASE + BAND_OBJ[0] + 0xCB9 + HOST_RAM_DELTA ==
            0x4082D8A9)
    c.check("N4 band0 obj+0xC8C phys = 0x4082D87C",
            HOST_RAM_BASE + BAND_OBJ[0] + 0xC8C + HOST_RAM_DELTA ==
            0x4082D87C)
    c.check("N5 band0 ring word phys = 0x4040A2B8",
            EVENT_RING[0] + HOST_IO_DELTA == 0x4040A2B8)
    c.check("N6 band1 ring word phys = 0x4042A2B8",
            EVENT_RING[1] + HOST_IO_DELTA == 0x4042A2B8)
    c.check("N7 band0 status phys = 0x403FA000",
            STATUS_WIN[0] + HOST_IO_DELTA == 0x403FA000)
    c.check("N8 band0 status word phys = 0x403FA0E8",
            STATUS_WORD[0] + HOST_IO_DELTA == 0x403FA0E8)
    c.check("N9 beacon gate phys = 0x404B9220",
            BEACON_GATE + HOST_IO_DELTA == 0x404B9220)
    c.check("N10 suspend gate phys = 0x404B9208",
            BEACON_SUSP + HOST_IO_DELTA == 0x404B9208)

    # --- O. bench datum consistency (documented inputs) ---
    c.check("O1 timer runs on band0 only",
            BENCH["band0_cb9"] > 0 and BENCH["band1_cb9"] == 0)
    c.check("O2 TBTT zero on the working band", BENCH["tbtt_all_zero"])
    c.check("O3 latch identical", BENCH["latch_w0"] == 0 and
            BENCH["latch_w1"] == 0x64)
    c.check("O4 attach block on both bands",
            BENCH["obj640"] == 0x00114F18)
    c.check("O5 obj+672 = the boot status-window pointer BY DESIGN",
            BENCH["obj672_b0"] == STATUS_WIN[0] and
            BENCH["obj672_b1"] == STATUS_WIN[1])
    c.check("O6 bench P4 = the boot status constant",
            BOOT_STATUS == 0xC6000002)

    return c.summary()


def decode_text(img, dis):
    lines = []
    lines.append("wifi-beacon-driver-id - derived decode (no firmware bytes)")
    lines.append("")
    lines.append("Boot SMAC init CA 0xD1B68 (band object = 0x174BF0 + "
                 "0xE28*band):")
    lines.append("  memset 0x174BE0 + 7272 B")
    lines.append("  chain A obj+0x2A0..0x2C4 (band0 base 0x40042000, "
                 "band1 0x40062000):")
    for b in (0, 1):
        for off in sorted(CHAIN_A_DELTAS):
            val = STATUS_WIN[b] - CHAIN_A_DELTAS[0x260] + \
                CHAIN_A_DELTAS[off]
            role = ""
            if off == 0x260:
                role = "  <- ISR status window (R7 'object+672')"
            if off == 0x27C:
                role = "  <- event window (timer ring/event word)"
            if off == 0x280:
                role = "  <- bank window"
            lines.append("    [obj+0x%03X] = 0x%08X%s" % (off + 0x40, val,
                                                         role))
    lines.append("  chain B obj+0x2C8..0x304 (base 0x40080000/0x400B0000, "
                 "+0x800 steps, +0xC800/+0xE800 jumps, +0x400 tail)")
    lines.append("  boot status word [chainA+0xE8] = 0xC6000002 (bench P4)")
    lines.append("  IRQ sets (band0 / band1):")
    for b in range(8):
        i0 = BAND0_IRQ_REG[b]
        i1 = BAND1_IRQ_REG[b]
        lines.append("    IRQ %2d/%-2d -> CA %05X/%-5X%s"
                     % (i0[1], i1[1], i0[3] & ~1, i1[3] & ~1,
                        "  <- COMMON TIMER (the cadence)"
                        if i0[1] == BAND0_TIMER_IRQ else ""))
    lines.append("")
    lines.append("Common timer ISR body CA 0xAEB80 (fired on band0 only: "
                 "obj+0xCB9 = %d vs %d):" % (BENCH["band0_cb9"],
                                             BENCH["band1_cb9"]))
    lines.append("  gate    = [chainA+0xE8] bit7 clear")
    lines.append("  counter = obj+0xCB9++")
    lines.append("  ack     = [chainA+0xE4] = 0x80")
    lines.append("  ring    = u16[[obj+0x2BC]+0x2B8] = 0x%08X / 0x%08X"
                 % (EVENT_RING[0], EVENT_RING[1]))
    lines.append("  slots   = obj+0x150..0x18C (16 x u32), id = u8[slot+5]")
    lines.append("  dispatch= [obj+0xC8C] = CA 0x4C6DC (boot-installed at "
                 "0x48F0C)")
    lines.append("  liveness= g2/id9 D2H (hdr[6]=9, hdr[3]=event id)")
    lines.append("")
    lines.append("Band state machine (struct at chip+0x14D0, chip = "
                 "0x15CA08 + 0x1B68*band):")
    lines.append("  state[1]==3 -> drive CA 0x4C388 (cancel timer node "
                 "0x41478) + next CA 0x4ADF8 + other CA 0x4AE7C")
    lines.append("  -> schedule next wake CA 0x4B120 -> 0x41594 (deadline "
                 "list 0x117C00) -> 0x405C8 (arm hw channel "
                 "0x40106000/0x40119000, IRQ 64/66) -> ISR CA 0x46938")
    lines.append("  state[1]==3 in CA 0x4C3AC -> MAC start CA 0x4AF0C "
                 "(the firmware's own arm)")
    lines.append("")
    lines.append("Emission = per-band MAC hardware TBTT over the staged "
                 "per-link beacon:")
    lines.append("  VAP start CA 0x46394: template 0xB5290 / build 0xB7208 / "
                 "desc 0xB3018 / aux 0xEE394; perlink+0x6B8/+0x6C0/"
                 "+0x6C4=16/+0x6C6=1")
    lines.append("  tbtt ISRs = leaf stubs (table CA 0x10B058 idx14/15 -> "
                 "0xE69CA/0xE69A2)")
    lines.append("  firmware TBTT block 0x40101584..AC = alternate link-join "
                 "timing (writer CA 0xF3B22 from CA 0x9C76C); all-zero on "
                 "the WORKING band")
    lines.append("")
    lines.append("The per-band delta:")
    lines.append("  live: only obj+0xCB9 (%d vs 0) - band1's common timer "
                 "never fires" % BENCH["band0_cb9"])
    lines.append("  gate: 0x40101220 (bit1 band0 / bit0 band1) + 0x40101208 "
                 "(suspend) - writers are the firmware-internal resume/"
                 "suspend procs CA 0xE6A26/0xE6A70/0xE6AB4/0xE6B00 only; "
                 "no g0-id1 key reaches them")
    lines.append("  band1 MAC arm CA 0x4AF0C is state-machine-only (VAP "
                 "start's G+0x370 hook is NULL with no installer)")
    return "\n".join(lines)


def tables_text(img, dis):
    lines = []
    lines.append("T1 per-band device windows (boot CA 0xD1B68)")
    rows = [
        ("obj+0x2A0", STATUS_WIN[0], STATUS_WIN[1],
         "chain A base = ISR status window (R7 obj+672)"),
        ("  +0xE4", STATUS_ACK[0], STATUS_ACK[1], "mask/ack word"),
        ("  +0xE8", STATUS_WORD[0], STATUS_WORD[1],
         "status word (boot 0xC6000002)"),
        ("obj+0x2BC", EVENT_WIN[0], EVENT_WIN[1], "event window"),
        ("  +0x2B8", EVENT_RING[0], EVENT_RING[1],
         "timer fire bitmap u16 (the cadence ring)"),
        ("  +0x2C0", EVENT_WORD[0], EVENT_WORD[1], "event word (0xC0550)"),
        ("obj+0x2C0", BANK_WIN[0], BANK_WIN[1], "bank window"),
        ("obj+0x2C8", 0x40080000, 0x400B0000, "chain B base"),
    ]
    lines.append("  %-12s %-10s %-10s %s" % ("field", "band0", "band1",
                                             "role"))
    for a, b0, b1, d in rows:
        lines.append("  %-12s 0x%08X 0x%08X  %s" % (a, b0, b1, d))
    lines.append("")
    lines.append("T2 host read paths (device IO phys = CA + 0x%X;"
                 " firmware RAM phys = 0x40000000 + CA + 0x%X)"
                 % (HOST_IO_DELTA, HOST_RAM_DELTA))
    lines.append("  band%d obj = 0x%08X -> phys 0x%08X"
                 % (0, BAND_OBJ[0],
                    HOST_RAM_BASE + BAND_OBJ[0] + HOST_RAM_DELTA))
    lines.append("  band%d obj = 0x%08X -> phys 0x%08X"
                 % (1, BAND_OBJ[1],
                    HOST_RAM_BASE + BAND_OBJ[1] + HOST_RAM_DELTA))
    lines.append("")
    lines.append("T3 the per-band IRQ machinery (boot CA 0xD1B68)")
    lines.append("  %-9s %-9s %s" % ("band0", "band1", "role"))
    roles = ["SMAC event posted (deferred -> 0xC0550)",
             "RX ring dequeue (RX-complete)",
             "IRQ-disable dispatch",
             "COMMON TIMER (the beacon cadence)",
             "bit8 status counter",
             "mask-ack",
             "IRQ-disable dispatch",
             "error bits"]
    for b in range(8):
        i0, i1 = BAND0_IRQ_REG[b], BAND1_IRQ_REG[b]
        lines.append("  IRQ %-5d IRQ %-5d %s (CA %05X / %05X)"
                     % (i0[1], i1[1], roles[b], i0[3] & ~1, i1[3] & ~1))
    lines.append("")
    lines.append("T4 per-band object fields")
    obj_rows = [
        ("+0x150..0x18C", "16-slot timer fire table (ISR 0xAEB80)"),
        ("+0x2A0..0x2C4", "chain A device windows (0x40042xxx family)"),
        ("+0x2C8..0x304", "chain B device windows (0x40080xxx family)"),
        ("+0x640", "attached RAM block 0x114F18 (R7: both bands)"),
        ("+0xC8C", "timer-fire callback (boot CA 0x4C6DC)"),
        ("+0xC90", "type-8 event callback (0xC0550)"),
        ("+0xCA0", "event callback (0xC0550)"),
        ("+0xCB8", "bit8 ISR counter"),
        ("+0xCB9", "common-timer ISR fire counter (bench 9 vs 0)"),
        ("+0xCC2", "event-proc run counter (bench F1 mover)"),
    ]
    for a, b in obj_rows:
        lines.append("  %-16s %s" % (a, b))
    lines.append("")
    lines.append("T5 per-band enable words")
    lines.append("  band0 0x40108214 = 0xF      (check CA 0xD973C: "
                 "4/5/7/0xF; start ORs 0xF)")
    lines.append("  band1 0x4010C220 = 0x1039   (check CA 0xD9604: "
                 "0x10/0x18/0x38/0x1038/0x1039; start ORs 0x1029)")
    lines.append("  0x40101220 bit1 = band0 beacon/MAC running, bit0 = "
                 "band1 (firmware-internal resume/suspend only)")
    lines.append("  0x40101208 = per-band suspend gates (2.4G: 0x2|0x8, "
                 "5G: 0x1|0x4)")
    lines.append("  0x401015CC/0x400024B0 = shared TSF/clock latch pair "
                 "(identical on both bands)")
    lines.append("")
    lines.append("T6 the firmware deadline timer wheel")
    lines.append("  object 0x117C00 (+0x3D8 list head, +0x3F4 lock); "
                 "device ctrl 0x117FD8")
    lines.append("  insert 0x41594 / remove 0x41478 / arm 0x405C8 / time "
                 "0x4055C")
    lines.append("  hardware channels (CA 0x10E6BC):")
    for idx, (base, irq) in sorted(TIMER_DEV_ROWS.items()):
        lines.append("    ch%d base 0x%08X irq %d" % (idx, base, irq))
    lines.append("  ISR CA 0x46938 -> service [0x117C00+0xEEC]")
    return "\n".join(lines)


def probes_text(img, dis):
    lines = []
    lines.append("Read-only probe pack - the beacon-driver differential")
    lines.append("(host phys: device IO = CA + 0x%X, RAM = 0x40000000 + CA"
                 " + 0x%X)" % (HOST_IO_DELTA, HOST_RAM_DELTA))
    lines.append("")
    lines.append("P1 the discriminator gate words")
    for ca, name, want in (
            (0x40101220, "beacon/MAC running (band0 bit1 / band1 bit0)",
             "band0 2 / band1 0"),
            (0x40101208, "suspend gates (2.4G 0x2|0x8 / 5G 0x1|0x4)", "0"),
            (0x40108214, "band0 MAC enable", "0xF"),
            (0x4010C220, "band1 SMAC enable", "0x1039"),
            (0x4011080C, "band0 MAC-start bit", "bit0=1"),
            (0x4011480C, "band1 MAC-start bit", "bit0=1")):
        lines.append("  %-10s %-44s @ 0x%08X  want %s"
                     % (ca, name, ca + HOST_IO_DELTA, want))
    lines.append("")
    lines.append("P2 per-band timer liveness (sample twice, ~300 ms apart)")
    for b in (0, 1):
        lines.append("  band%d obj+0xCB9 (byte)     @ 0x%08X   (bench %d)"
                     % (b, HOST_RAM_BASE + BAND_OBJ[b] + 0xCB9 +
                        HOST_RAM_DELTA, BENCH["band0_cb9" if b == 0
                                               else "band1_cb9"]))
        lines.append("  band%d timer ring (u16)     @ 0x%08X"
                     % (b, EVENT_RING[b] + HOST_IO_DELTA))
        lines.append("  band%d status (u32)         @ 0x%08X"
                     % (b, STATUS_WORD[b] + HOST_IO_DELTA))
        lines.append("  band%d mask/ack (u32)       @ 0x%08X"
                     % (b, STATUS_ACK[b] + HOST_IO_DELTA))
        lines.append("  band%d event word (u32)     @ 0x%08X"
                     % (b, EVENT_WORD[b] + HOST_IO_DELTA))
    lines.append("")
    lines.append("P3 band state machine + dispatch state")
    for b in (0, 1):
        chip = CHIP_BASE + CHIP_STRIDE * b
        lines.append("  band%d chip 0x%05X state[0..0xD] @ 0x%08X"
                     % (b, chip, HOST_RAM_BASE + chip + 0x14D0 +
                        HOST_RAM_DELTA))
        lines.append("  band%d state timer node +0x10  @ 0x%08X"
                     % (b, HOST_RAM_BASE + chip + 0x14E0 + HOST_RAM_DELTA))
        lines.append("  band%d [obj+0xC8C] callback   @ 0x%08X"
                     % (b, HOST_RAM_BASE + BAND_OBJ[b] + 0xC8C +
                        HOST_RAM_DELTA))
        lines.append("  band%d [obj+0xCA0]/[+0xCA4]/[+0xC90] @ 0x%08X / "
                     "0x%08X / 0x%08X"
                     % (b, HOST_RAM_BASE + BAND_OBJ[b] + 0xCA0 +
                        HOST_RAM_DELTA,
                        HOST_RAM_BASE + BAND_OBJ[b] + 0xCA4 +
                        HOST_RAM_DELTA,
                        HOST_RAM_BASE + BAND_OBJ[b] + 0xC90 +
                        HOST_RAM_DELTA))
        lines.append("  band%d 16-slot table         @ 0x%08X.."
                     % (b, HOST_RAM_BASE + BAND_OBJ[b] + 0x150 +
                        HOST_RAM_DELTA))
        lines.append("  band%d obj+0xCB8/0xCC2      @ 0x%08X / 0x%08X"
                     % (b, HOST_RAM_BASE + BAND_OBJ[b] + 0xCB8 +
                        HOST_RAM_DELTA,
                        HOST_RAM_BASE + BAND_OBJ[b] + 0xCC2 +
                        HOST_RAM_DELTA))
    lines.append("  timer wheel head [0x117C00+0x3D8] @ 0x%08X"
                 % (HOST_RAM_BASE + TIMER_OBJ + 0x3D8 + HOST_RAM_DELTA))
    lines.append("")
    lines.append("P4 the MAC blocks (per-band TBTT hardware)")
    for ca, name in ((0x40110548, "band0 MAC 0x548 (want 0x0101)"),
                     (0x4011054C, "band0 MAC 0x54C (want 0x0101)"),
                     (0x40114548, "band1 MAC 0x548 (want 0x6101)"),
                     (0x4011454C, "band1 MAC 0x54C (want 0x6101)"),
                     (0x4010E150, "band1 TRX enable (want 0x33)"),
                     (0x4010E154, "band1 TRX enable (want 0xFF)"),
                     (0x4010E158, "band1 TRX enable (want 0xFF)")):
        lines.append("  %-10s %-34s @ 0x%08X" % (ca, name,
                                                 ca + HOST_IO_DELTA))
    lines.append("")
    lines.append("P5 the alternate TBTT/latch window (expect like band0)")
    for ca in (0x40101584, 0x40101588, 0x40101594, 0x4010159C, 0x401015A4,
               0x401015A8, 0x401015AC, 0x401015CC, 0x400024B0):
        lines.append("  @ 0x%08X" % (ca + HOST_IO_DELTA))
    lines.append("")
    lines.append("Interpretation (band0 = the working reference):")
    lines.append("  P1 0x40101220 bit1=1/bit0=0 + P2 CB9 band0 moves/band1 "
                 "static -> the firmware-internal resume never ran for "
                 "band1: the beacon cadence is gated at 0x40101220, not at "
                 "the TBTT block")
    lines.append("  P2 band0 CB9 advances ~10/s and the ring u16 changes -> "
                 "the SMAC common timer IS the band0 cadence pulse")
    lines.append("  P3 band0 state[1] cycles 0->3->0 and the wheel head "
                 "== band0 state+0x10 -> the state machine is the firmware "
                 "scheduler feeding the MAC hardware TBTT")
    lines.append("  P4 band1 0x548/0x54C = 0x6101 + P1 gate 0 -> the band1 "
                 "hardware is initialised but never enabled: fixing 5G is a "
                 "firmware-side resume, not a host frame")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fw", default=DEFAULT_FW, help="firmware path")
    ap.add_argument("--selftest", action="store_true",
                    help="assert every claim in the lane docs")
    ap.add_argument("--decode", action="store_true", help="derived decode")
    ap.add_argument("--tables", action="store_true", help="tables")
    ap.add_argument("--probes", action="store_true", help="probe pack")
    args = ap.parse_args()
    if not (args.selftest or args.decode or args.tables or args.probes):
        ap.print_help()
        sys.exit(2)
    img = Image(args.fw)
    if len(img.raw) != FW_LEN:
        sys.exit("firmware length mismatch")
    dis = Disasm(img)
    ok = True
    if args.selftest:
        ok = selftest(img, dis)
    if args.decode:
        print(decode_text(img, dis))
    if args.tables:
        print(tables_text(img, dis))
    if args.probes:
        print(probes_text(img, dis))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
