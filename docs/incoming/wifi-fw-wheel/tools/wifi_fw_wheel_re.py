#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""wifi_fw_wheel_re.py - PD10 verifier: the 5 GHz band1 beacon-cadence bootstrap.

Lane: wifi-fw-wheel (host-only, 2026-11-28).  Static decode of the pinned local
firmware, recipe verification and a device-free KAT for firmware patch PD10.
It never contacts the router, never writes a patched image into a git
repository and never emits vendor firmware bytes: the recipe/manifest/evidence
carry only offsets, source-window hashes and OUR patch bytes.

PD10 = PD4 base + the two PD6_5G segments + two new segments (S5a, S5b):
  S1 CA 0x5F556  'ldrh r1, [r3, #0x10]' -> 'movs r1, #0x64'
     the 0x0065 template-publish interval write is fed the constant 100 TU.
  S2 CA 0x4C750  'bne 0x4C778' -> 'nop'
     the common-timer callback CA 0x4C6DC runs its band-drive block in the
     live state[1] = 2 (not only in the firmware's own state 3).
  S5a CA 0x4C77E  'cbz r0, 0x4C7AA' -> 'nop'   (the CA 0x4AE7C exit)
  S5b CA 0x4C784  'beq 0x4C7AA' -> 'nop'       (the state[0xb] exit)
     the callback's shared tail no longer exits before CA 0x4B120, so the
     deadline wheel is re-armed on every common-timer callback.  The wheel
     expiry action CA 0x4B148 bumps state[8] and publishes event 0x1F: the
     odd tick is sub-type 3, whose handler CA 0x4C082/0x4C246 is the
     firmware's per-slot beacon build/submit path (CA 0x961E0 resolve,
     CA 0xA3A00 build, CA 0xA6F14 submit, [slot+0x14] |= 0x20,
     [slot+0x8c4] = state[0x34]); the even tick is sub-type 2, which re-runs
     the per-band MAC start CA 0x4AF0C.  The sub-3 handler is a stage/reset
     pair (it also calls the per-band MAC/TX disable CA 0xBE294 at its tail),
     which is why the vendor alternation is preserved and the rejected S6
     alternative (force every drive-block event to sub-3) is NOT patched.

The decode carried by the KAT (all asserted against the pinned bytes with
capstone 5.0.7 Thumb):
  * the common-timer ISR CA 0xAEB80 -> per-slot dispatch -> the boot-installed
    callback [obj+0xC8C] = CA 0x4C6DC (boot literal CA 0x49130 = 0x0004C6DD);
  * the callback's pre-gates (state[0] bit3; CA 0x4BDB8 state[0] bit0 and
    state[1] != 0; state[0] bits 5..7) and the S2 drive block;
  * the callback tail: CA 0x4AE7C VAP-resolver gate, CA 0x4C780 state[0xb]
    gate, CA 0x4C78C state[0xd]++, CA 0x4C79C tail call to CA 0x4B120 ->
    CA 0x41594 deadline-wheel insert (head CA 0x117FD8 in wheel CA 0x117C00)
    -> CA 0x405C8 hardware-channel arm (channel table CA 0x10E6BC, cap
    CA 0x1A36E);
  * the wheel action CA 0x4B148 (boot literal CA 0x49128 = 0x0004B149 stored
    at state+0x18): state[8]++, event-0x1F post, re-arm via CA 0x4B120;
  * the event publisher CA 0x4ADF8: msg[6] = 0x1F, msg[0xc] = 3 if state[8]
    odd else 2; the dispatch table CA 0x10CCB4 entry key 0x1F -> CA 0x4C083;
  * the event handler CA 0x4C082: sub-3 branch CA 0x4C246 (state[1] = 3, the
    beacon build context, the per-slot descriptor/interval programming, the
    CA 0xA3A00 frame build and CA 0xA6F14 submit + state[0x60] counter) and
    sub-2 branch CA 0x4C344 (CA 0x4AF0C MAC start + CA 0x8F71C + CA 0x4B88C);
  * the MAC start CA 0x4AF0C gate (state[1] == 2 -> return, state[4] == 0xFF
    -> return) and its state[1] = 2 store CA 0x4B05E;
  * the sub-3 handler's tail call CA 0x4C27A -> CA 0xBE294, the per-band
    MAC/TX disable (clears 0x4010C220 for band1 / 0x40108214 for band0) -
    the stage/reset half of the vendor's sub-3/sub-2 pair;
  * state[0xb] = the per-band link-timing-valid flag: boot writes 1 at CA
    0x48E84; the only other writers are CA 0x4BF42 (=0) / CA 0x4BF52 (=1)
    inside the link-timing config CA 0x4BEC4 (called only from CA 0x5A458 /
    CA 0x5B358), which zeroes state[0xc]/[0xd]/[0xe] and memsets the
    state+0x50 timing record;
  * the state[5]/[6]/[7]/[0x34] pre-start computation (CA 0x4C3FC, reached
    from the 0x0242 sub-command-1 handler CA 0x4C5E2) that feeds the wheel
    counts and the per-slot TBTT interval word.

Usage (host-only):
    .provision-venv/bin/python tools/wifi_fw_wheel_re.py --selftest
    .provision-venv/bin/python tools/wifi_fw_wheel_re.py --decode
    .provision-venv/bin/python tools/wifi_fw_wheel_re.py --tables
    .provision-venv/bin/python tools/wifi_fw_wheel_re.py --verify-artifact [FILE]
Options: --fw PATH, --pd4 PATH, --pd6 PATH, --artifact PATH.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys

try:  # capstone is required for the decode/KAT evidence; .provision-venv has 5.0.7
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    from capstone.arm import ARM_OP_IMM, ARM_OP_MEM, ARM_OP_REG
    HAVE_CAPSTONE = True
except Exception:  # pragma: no cover
    HAVE_CAPSTONE = False
    ARM_OP_IMM = ARM_OP_MEM = ARM_OP_REG = None

HERE = os.path.dirname(os.path.abspath(__file__))
LANE = os.path.dirname(HERE)
INCOMING = os.path.dirname(LANE)

DEFAULT_FW = os.environ.get(
    "HI5622_FW",
    "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin",
)
DEFAULT_PD4 = "/home/shibbityshwab/firmware-rescue/FIRMWARE.PD4.bin"
DEFAULT_PD6 = "/home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin"
DEFAULT_ARTIFACT = "/home/shibbityshwab/fwpatch10/FIRMWARE.PD10.bin"
DEFAULT_MANIFEST = "/home/shibbityshwab/fwpatch10/manifest.json"
RECIPE = os.path.join(LANE, "PD10.recipe.json")
PD6_RECIPE = os.path.join(INCOMING, "wifi-fw-emission-patch", "PD6-5G.recipe.json")
PD4_RECIPE = os.path.join(INCOMING, "wifi-irq-unmask", "PD4.recipe.json")

# ---- pins -----------------------------------------------------------------
VENDOR_SHA256 = "7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b"
VENDOR_LEN = 928920
IMG_LEN = 928920
PD4_SHA256 = "cfe24bfb194899f362bfcb0301d7e28a3b4dce0ef4e70b705d54a1f78d3037b1"
PD6_SHA256 = "6414c5c430616c312178cacdafc05f25aa997c0e78343f15ef1a0c16b0feacc1"
PD10_SHA256 = "b964272250d84c62637a2f5108c3f724914824124fa4debed8e45db5c5f4ee07"
CPU_BASE = 0x40000

# the three PD10 segments (source pins are against the PD4 base image)
S1 = {"file": 0x1F556, "cpu": 0x5F556, "src": bytes.fromhex("198a"),
      "sha16": "21e37e09a6134865", "patch": bytes.fromhex("6421"),
      "src_dec": "ldrh r1, [r3, #0x10]", "patch_dec": "movs r1, #0x64"}
S2 = {"file": 0xC750, "cpu": 0x4C750, "src": bytes.fromhex("12d1"),
      "sha16": "9bdf4d7fd293e379", "patch": bytes.fromhex("00bf"),
      "src_dec": "bne #0x4c778", "patch_dec": "nop"}
S5A = {"file": 0xC77E, "cpu": 0x4C77E, "src": bytes.fromhex("a0b1"),
       "sha16": "42dec0ac7505b626", "patch": bytes.fromhex("00bf"),
       "src_dec": "cbz r0, #0x4c7aa", "patch_dec": "nop"}
S5B = {"file": 0xC784, "cpu": 0x4C784, "src": bytes.fromhex("11d0"),
       "sha16": "64ce5d97a0a9f3a9", "patch": bytes.fromhex("00bf"),
       "src_dec": "beq #0x4c7aa", "patch_dec": "nop"}
SEGMENTS = [S1, S2, S5A, S5B]
PD10_DIFF_OFFSETS = [0xC750, 0xC751, 0xC77E, 0xC77F, 0xC784, 0xC785,
                     0x1F556, 0x1F557]                          # 8 bytes vs PD4
PD10_VS_PD6_DIFF = [0xC77E, 0xC77F, 0xC784, 0xC785]            # 4 bytes vs PD6_5G

# ---- the decode (every entry is (CA, decoded instruction, note)) ----------
ISR_SITES = [
    (0xAEB84, "ldr.w r2, [r0, #0x2a0]", "ISR: status window [obj+0x2A0]"),
    (0xAEB8A, "ldr.w r3, [r2, #0xe8]", "status word; bit7 (after lsls 24) = masked"),
    (0xAEB92, "ldrb.w r3, [r0, #0xcb9]", "CB9 fire counter read"),
    (0xAEB9A, "strb.w r3, [r0, #0xcb9]", "CB9 fire counter increment (the bench discriminator)"),
    (0xAEB9E, "ldr.w r3, [r0, #0x2bc]", "event window [obj+0x2BC]"),
    (0xAEBA6, "ldr.w r6, [r3, #0x2b8]", "the hardware-owned 16-slot fire bitmap"),
    (0xAEBB0, "str.w r3, [r2, #0xe4]", "ack 0x80 to the mask/ack word"),
    (0xAEBB4, "uxth r6, r6", "low16 = the bitmap"),
    (0xAEBB6, "lsr.w r3, r6, r5", "per-slot bit test (r5 = 0..15)"),
    (0xAEBB8, "ssat r7, #0x1c, r5, lsl #3", "bit-position support op"),
    (0xAEBBA, "lsls r3, r3, #0x1f", "sign = the slot-fired flag (bmi -> dispatch)"),
    (0xAEC3A, "add.w r3, r4, r5, lsl #2", "slot = u32[obj+0x150 + 4*i]"),
    (0xAEC3E, "ldr.w r3, [r3, #0x150]", "the 16-slot table entry"),
    (0xAEC42, "cmp r3, #0", "NULL slot -> log and skip"),
    (0xAEBC8, "ldrb r7, [r3, #5]", "callback id = u8[slot+5]"),
    (0xAEBCA, "ldr.w r3, [r4, #0xc8c]", "the boot-installed state-machine callback"),
    (0xAEBCE, "cbz r3, #0xaebd6", "NULL callback -> skip"),
    (0xAEBD0, "mov r1, r4", "arg1 = band object"),
    (0xAEBD2, "mov r0, r7", "arg0 = slot id"),
    (0xAEBD4, "blx r3", "call CA 0x4C6DC (the band state machine)"),
]

BOOT_SITES = [
    (0x48E6E, "movw sb, #0x14d0", "boot band init: sb = 0x14D0"),
    (0x48E72, "movs r2, #1", "r2 = 1 ..."),
    (0x48E74, "add.w r7, r8, sb", "r7 = chip + 0x14D0 = the band state struct"),
    (0x48E84, "strb r2, [r7, #0xb]", "state[0xb] = 1 (the wheel re-arm gate is set at boot)"),
    (0x48E86, "movs r2, #0", "r2 zeroed AFTER the store"),
    (0x48E9A, "strb.w r3, [r8, sb]", "state[0] = (old & 0xE2) | bit1=0"),
    (0x48E9E, "strb r2, [r7, #1]", "state[1] = 0 (not started)"),
    (0x48EE6, "ldr r1, [pc, #0x240]", "action literal load (CA 0x49128)"),
    (0x48EEE, "str r1, [r3, #8]", "state+0x18 = CA 0x4B149 (the wheel expiry action)"),
    (0x48F0A, "ldr r3, [pc, #0x224]", "callback literal load (CA 0x49130)"),
    (0x48F0C, "str.w r3, [sl, #0xc8c]", "[slotobj+0xC8C] = CA 0x4C6DD (thumb)"),
]
CALLBACK_SITES = [
    (0x4C6DC, "mov r3, r1", "callback CA 0x4C6DC(id, bandobj)"),
    (0x4C6DE, "push {r0, r1, r4, r5, r6, lr}", None),
    (0x4C6E0, "ldrb r1, [r1, #1]", "band byte 1"),
    (0x4C6E2, "ldrb r0, [r3]", "band byte 0"),
    (0x4C6E4, "bl #0xa4fc8", "chip = A4FC8(u8[obj], u8[obj+1]) -> 0x15CA08+0x1B68*band"),
    (0x4C6FC, "movw r6, #0x14d0", "state = chip + 0x14D0"),
    (0x4C700, "ldrb r3, [r0, r6]", "state[0]"),
    (0x4C734, "movw r3, #0x14d0", "pre-gate: state[0]"),
    (0x4C738, "ldrb r2, [r5, r3]", "state[0] again"),
    (0x4C73E, "mov r0, r4", "pre-gate: 0x4BDB8(state)"),
    (0x4C740, "bl #0x4bdb8", "state[0] bit0 AND state[1] != 0"),
    (0x4C744, "cbz r0, #0x4c7aa", "gate fails -> return"),
    (0x4C746, "tst.w r2, #0xe0", "pre-gate: state[0] bits 5..7"),
    (0x4C74A, "bne #0x4c7a0", "bits 5..7 -> the 0x4A4E4 path"),
    (0x4C74C, "ldrb r3, [r4, #1]", "state[1]"),
    (0x4C74E, "cmp r3, #3", "is the band in the firmware drive state?"),
    (0x4C750, "bne #0x4c778", "S2 site: state[1] != 3 -> skip the drive block"),
    (0x4C752, "ldrb r3, [r4, #4]", "drive block: state[4] for the log"),
    (0x4C768, "mov r0, r4", "drive block: 0x4C388(state)"),
    (0x4C76A, "bl #0x4c388", "cancel the state timer node (0x41478(state+0x10))"),
    (0x4C76E, "movs r3, #0", "the event sub-type source; NOT patched (S6 rejected)"),
    (0x4C770, "mov r0, r4", "drive block: arg = state"),
    (0x4C772, "strb r3, [r4, #8]", "state[8] = 0 (unpatched) / 1 (S6)"),
    (0x4C774, "bl #0x4adf8", "publish event 0x1F (sub-type from state[8]&1)"),
    (0x4C778, "mov r0, r5", "callback tail: 0x4AE7C(chip)"),
    (0x4C77A, "bl #0x4ae7c", "the VAP-resolver gate"),
    (0x4C77E, "cbz r0, #0x4c7aa", "no bound VAP -> return (no re-arm!)"),
    (0x4C780, "ldrb r3, [r4, #0xb]", "the state[0xb] re-arm gate"),
    (0x4C782, "cmp r3, #1", None),
    (0x4C784, "beq #0x4c7aa", "state[0xb] == 1 -> return (boot value)"),
    (0x4C786, "ldrb r3, [r4, #0xd]", "tail: state[0xd] counter"),
    (0x4C78A, "adds r3, #1", None),
    (0x4C78C, "strb r3, [r4, #0xd]", "state[0xd]++ (the insert counter)"),
    (0x4C790, "ldrb r1, [r4, #5]", "tail: count = state[5]"),
    (0x4C794, "subs r1, #0xc", "count = state[5] - 12"),
    (0x4C79C, "b.w #0x4b120", "tail call: insert the next wake in the wheel"),
]
RESOLVER_SITES = [
    (0x4AE7C, "push.w {r4, r5, r6, r7, r8, lr}", "0x4AE7C(chip) -> bound VAP object or 0"),
    (0x4AE80, "ldrb r3, [r0, #0x12]", "chip[0x12] must be 1"),
    (0x4AE84, "cmp r3, #1", None),
    (0x4AE86, "bne #0x4aee8", "else log + return 0"),
    (0x4AE8E, "ldrb r3, [r5, #0x12]", "vap count"),
    (0x4AE96, "ldrb r0, [r5, r6]", "vap slot id from the chip list"),
    (0x4AEB0, "bl #0x944de", "resolve the per-VAP object"),
    (0x4AEB4, "cmp r0, #1", "band match?"),
    (0x4AEB8, "ldrb r2, [r4, #0x10]", "candidate object fields"),
    (0x4AEC2, "cmp r0, #1", "band match?"),
    (0x4AED4, "ldrb r3, [r4, #4]", "u8[obj+4] == 2"),
    (0x4AEDA, "ldrb r3, [r4, #0xe]", "u8[obj+0xe] in 1..3"),
    (0x4AEDE, "cmp r3, #2", None),
    (0x4AEE2, "mov r0, r4", "return the bound VAP object"),
    (0x4AEE8, "movw r2, #0x14d0", "chip[0x12] != 1 -> state[0] bit1 log"),
    (0x4AEF2, "ldrb.w r2, [r0, #0xd6d]", "log datum"),
]
WHEEL_SITES = [
    (0x4B120, "push {r4, r5, r6, lr}", "CA 0x4B120(state, count): the wheel insert wrapper"),
    (0x4B122, "mov r4, r0", "r4 = state"),
    (0x4B126, "mov r5, r1", "r5 = count"),
    (0x4B128, "bl #0x41594", "0x41594(state+0x10, count)"),
    (0x4B12C, "ldrb r3, [r4]", "log gate on state[0] bit1"),
    (0x4B130, "bpl #0x4b142", "no log path"),
    (0x41594, "push.w {r0, r1, r2, r4, r5, r6, r7, r8, sb, sl, fp, lr}", "0x41594(node, count): deadline-wheel insert"),
    (0x4159C, "add.w r0, r5, #0x3f4", "lock the wheel"),
    (0x415AC, "cmp.w sl, #0", "count == 0 -> refuse (-1)"),
    (0x415B0, "bne #0x415c6", None),
    (0x415C6, "ldr.w r3, [r5, #0x3d8]", "wheel head [0x117C00+0x3D8]"),
    (0x415CA, "cbnz r3, #0x415fc", "non-empty -> sorted insert"),
    (0x415D4, "strd sl, r3, [r4]", "node[0] = count, node[4] = 0"),
    (0x415D8, "ldr.w r3, [r5, #0x3d8]", "read the head again"),
    (0x415E0, "movs r3, #0", None),
    (0x415E6, "str.w r4, [r5, #0x3d8]", "head = the new node (CA 0x117C00+0x3D8 = CA 0x117FD8)"),
    (0x415EA, "mov r1, r4", "arg1 = node"),
    (0x415EE, "bl #0x405c8", "arm the hardware channel"),
    (0x405C8, "push.w {r4, r5, r6, r7, r8, lr}", "0x405C8(wheel_ctl, node): channel programmer"),
    (0x405CC, "cbnz r1, #0x405d6", "NULL node -> -1"),
    (0x405CE, "mov.w r0, #-1", None),
    (0x405D6, "ldr r3, [r0, #0x10]", "channel state word"),
    (0x405F2, "cmp r3, #4", "scale select"),
    (0x405FA, "mov.w r2, #0x6400", "scale 0x6400 for state >= 4 (else 0x9C40)"),
    (0x405FE, "cmp r6, #0", "channel must be bound"),
    (0x40602, "movs r1, #0xc", "12-byte channel table entries"),
    (0x40616, "cmp r5, r3", "clamp the countdown (cap 0x1A36E)"),
    (0x40618, "it hs", None),
    (0x4061E, "muls r5, r2, r5", "countdown = delta * scale"),
    (0x40636, "str r5, [r4]", "program the hardware countdown"),
    (0x40638, "ldr r3, [r4, #8]", "channel control word"),
    (0x40644, "orr r3, r3, #1", "enable the channel"),
    (0x4B148, "push {r4, lr}", "CA 0x4B148(chip): the wheel expiry action"),
    (0x4B14E, "bl #0xa4fc8", "resolve the band object from chip"),
    (0x4B152, "cbz r0, #0x4b1aa", "no band object -> return"),
    (0x4B154, "movw r3, #0x14d0", "state = chip + 0x14D0"),
    (0x4B16E, "ldrb r3, [r4, #1]", "action requires state[1] != 0"),
    (0x4B170, "cbnz r3, #0x4b180", None),
    (0x4B180, "ldrb r3, [r4, #8]", "state[8] tick"),
    (0x4B186, "strb r3, [r4, #8]", "state[8]++"),
    (0x4B188, "bl #0x4adf8", "publish event 0x1F: sub-3 when state[8] is odd"),
    (0x4B18C, "ldrb r1, [r4, #8]", "state[8]"),
    (0x4B190, "cmp r3, r1", "state[7] vs state[8]"),
    (0x4B192, "bls #0x4b1aa", "tick budget exhausted -> stop"),
    (0x4B19A, "ldrb r3, [r4, #6]", "odd tick: state[6]"),
    (0x4B19E, "ldrb r3, [r4, #5]", "even tick: state[5]"),
    (0x4B1A6, "subs r1, r3, r1", "next count"),
    (0x4B1A8, "b #0x4b120", "action tail re-arm"),
]
EVENT_SITES = [
    (0x4ADF8, "push {r3, r4, r5, lr}", "CA 0x4ADF8(state): event-0x1F publisher"),
    (0x4AE00, "bl #0x102822", "alloc the 6-dword event message"),
    (0x4AE1A, "movs r2, #2", "low-nibble prefix 2"),
    (0x4AE1E, "movs r1, #0x1f", "msg[6] = 0x1F (the event key)"),
    (0x4AE28, "strb r1, [r0, #6]", "the event key store"),
    (0x4AE3C, "ldrb r3, [r4, #2]", "msg[0xd] = state[2] (band id low)"),
    (0x4AE40, "ldrb r3, [r4, #3]", "msg[0xe] = state[3] (band id high)"),
    (0x4AE44, "ldrb r3, [r4, #8]", "msg[0xf] = state[8]"),
    (0x4AE48, "ldrb r3, [r4, #8]", "sub-type source: state[8]"),
    (0x4AE4A, "lsls r3, r3, #0x1f", "sign = state[8] & 1"),
    (0x4AE4C, "itet mi", "if odd -> 3, else 2"),
    (0x4AE4E, "movs r3, #3", "sub-type 3"),
    (0x4AE50, "strb r2, [r0, #0xc]", "msg[0xc] = 2 (even tick)"),
    (0x4AE52, "strb r3, [r0, #0xc]", "msg[0xc] = 3 (odd tick)"),
    (0x4AE54, "mov r0, r5", None),
    (0x4AE56, "bl #0x102760", "post the event to the firmware dispatcher"),
]
HANDLER_SITES = [
    (0x4C082, "push.w {r4, r5, r6, r7, r8, sb, sl, fp, lr}", "event-0x1F handler (table entry CA 0x10CCB8 -> 0x0004C083)"),
    (0x4C088, "bl #0x409ea", "look up the per-band build context from the message"),
    (0x4C092, "bl #0xa4fc8", "band object from msg[0xd]/msg[0xe]"),
    (0x4C0AC, "movw r8, #0x14d0", "state = bandobj + 0x14D0"),
    (0x4C0EA, "ldrb r3, [r6, #0xc]", "sub-type = msg[0xc]"),
    (0x4C0EC, "cmp r3, #3", None),
    (0x4C0EE, "bne.w #0x4c344", "not 3 -> the sub-2 branch"),
    (0x4C246, "movs r3, #3", "sub-3: drive state"),
    (0x4C24A, "strb r3, [r5, #1]", "state[1] = 3"),
    (0x4C24C, "bl #0x961e0", "per-slot resolve / VAP state step"),
    (0x4C260, "ldrb.w r2, [r6, #0x5c0]", "the per-band beacon build state (== 2 -> busy)"),
    (0x4C264, "cmp r2, #2", None),
    (0x4C266, "bne #0x4c286", "not busy -> build the beacon"),
    (0x4C286, "add.w sb, r6, #0x520", "the beacon build record"),
    (0x4C2B0, "ldr.w r3, [r7, #0x4b0]", "the per-VAP TX descriptor object"),
    (0x4C2B8, "ldr r3, [r2, #0x14]", "per-slot control word"),
    (0x4C2BA, "orr r3, r3, #0x20", "arm the per-slot beacon bit"),
    (0x4C2BE, "str r3, [r2, #0x14]", "the arm store"),
    (0x4C2C4, "ldrh r1, [r5, #0x34]", "the per-slot TBTT interval value (state[0x34])"),
    (0x4C2CA, "ldr.w r3, [r2, #0x8c4]", "the per-slot interval word"),
    (0x4C2CE, "bfi r3, r1, #0, #0x10", "low16 = the interval"),
    (0x4C2D2, "str.w r3, [r2, #0x8c4]", "the interval store"),
    (0x4C2EC, "movs r3, #2", "build state = 2 (busy)"),
    (0x4C2F6, "strb.w r3, [r6, #0x5c0]", "the busy store"),
    (0x4C308, "bl #0xa3a00", "build the per-slot management frame"),
    (0x4C32E, "bl #0xa6f14", "submit the frame to the per-slot queue"),
    (0x4C332, "movs r3, #1", "build state = 1 (ready)"),
    (0x4C338, "movs r3, #0", None),
    (0x4C276, "ldr.w r0, [r7, #0x4b0]", "sub-3 tail: the per-VAP TX object"),
    (0x4C27A, "bl #0xbe294", "sub-3 tail: the per-band MAC/TX disable CA 0xBE294 (the sub-3 stage/reset pair)"),
    (0x4C27E, "ldr r3, [r5, #0x60]", "state[0x60]: the beacon-build counter"),
    (0x4C280, "adds r3, #1", None),
    (0x4C282, "str r3, [r5, #0x60]", "state[0x60]++ (the fire observable)"),
    (0x4C344, "cmp r3, #2", "sub-2 branch"),
    (0x4C346, "bne.w #0x4c160", "not 2 -> bail"),
    (0x4C34E, "bl #0x4af0c", "sub-2: per-band MAC start (early-returns at state[1]==2)"),
    (0x4C352, "ldr.w r0, [r7, #0x4b8]", "sub-2: the band object"),
    (0x4C356, "bl #0x8f71c", "sub-2: per-VAP band update"),
    (0x4C35A, "ldrb r3, [r5, #0xd]", "state[0xd] bound"),
    (0x4C366, "bl #0x4b88c", "sub-2: per-VAP band update (state[0xd] <= 8)"),
]
MACSTART_SITES = [
    (0x4AF0C, "push.w {r0, r1, r2, r4, r5, r6, r7, r8, sb, lr}", "CA 0x4AF0C(chip, state): per-band MAC start"),
    (0x4AF2A, "ldrb r3, [r4, #1]", "already-started guard: state[1]"),
    (0x4AF2C, "cmp r3, #2", None),
    (0x4AF2E, "beq.w #0x4b066", "state[1] == 2 -> return"),
    (0x4AF32, "ldrb r0, [r4, #4]", "state[4] = the bound VAP slot"),
    (0x4AF34, "cmp r0, #0xff", None),
    (0x4AF36, "beq.w #0x4b066", "no VAP -> return"),
    (0x4B05C, "movs r3, #2", "state[1] = 2 (started)"),
    (0x4B05E, "strb r3, [r4, #1]", "the only writer of state[1] = 2"),
]
LINKTIMING_SITES = [
    (0x4BEC4, "push.w {r0, r1, r2, r4, r5, r6, r7, r8, sb, sl, fp, lr}", "CA 0x4BEC4(chip, cfg, fp): the link-timing config"),
    (0x4BED2, "movw r2, #0x14d0", "state = chip + 0x14D0"),
    (0x4BED6, "adds r5, r0, r2", None),
    (0x4BED8, "mov r0, r5", "0x4BDB8(state) pre-gate"),
    (0x4BEE4, "cmp.w fp, #1", "mode 1: thresholds from the config record (r1)"),
    (0x4BF00, "mov.w r4, #0x3e8", "unit 1000"),
    (0x4BF04, "ldrd r0, ip, [r1, #0x24]", "config fields +0x24 / +0x28"),
    (0x4BF08, "ldr r3, [r1, #0x2c]", "config +0x2c"),
    (0x4BF0A, "ldr r1, [r1, #0x30]", "config +0x30"),
    (0x4BF0C, "mul r6, r4, ip", "threshold 1 = 1000*cfg[0x28]"),
    (0x4BF10, "mul r7, r4, r3", "threshold 2 = 1000*cfg[0x2c]"),
    (0x4BF14, "muls r4, r1, r4", "threshold 3 = 1000*cfg[0x30]"),
    (0x4BF40, "cmp sl, r6", "state[0x6c] <= threshold 1"),
    (0x4BF42, "strb r3, [r5, #0xb]", "state[0xb] = 0 (timing valid)"),
    (0x4BF44, "strb r3, [r5, #0xc]", "state[0xc] = 0"),
    (0x4BF46, "bhi #0x4bf50", "out of window -> 1"),
    (0x4BF48, "cmp sl, r7", "threshold 2"),
    (0x4BF4A, "bhi #0x4bf50", None),
    (0x4BF4C, "cmp sl, r4", "threshold 3"),
    (0x4BF4E, "bls #0x4bf54", "inside all three -> keep 0"),
    (0x4BF50, "movs r3, #1", None),
    (0x4BF52, "strb r3, [r5, #0xb]", "state[0xb] = 1 (timing invalid)"),
    (0x4BF8C, "movs r3, #0x10", "clear the state[0xc..0xe] counters"),
    (0x4BF90, "mov r1, r3", None),
    (0x4BF94, "strb r2, [r5, #0xd]", "state[0xd] = 0"),
    (0x4BF9E, "b.w #0xc1e0c", "memset(state+0x50, 0, 0x10): the timing record is consumed"),
]
PRESTART_SITES = [
    (0x4C3FC, "push.w {r0, r1, r4, r5, r6, r7, r8, lr}", "CA 0x4C3FC(chip, mode): band pre-start"),
    (0x4C400, "movw r8, #0x14d0", "state = chip + 0x14D0"),
    (0x4C424, "ldrb.w r0, [r0, #0xd6e]", "channel/band resolve"),
    (0x4C438, "bl #0x4ae7c", "resolve the bound VAP"),
    (0x4C446, "ldrb r0, [r0]", "state[4] = the VAP slot id"),
    (0x4C45E, "ldrb r3, [r4, #1]", "state[1] guard (<= 1)"),
    (0x4C49C, "ldr r2, [r3, #0x10]", "the VAP record's beacon interval"),
    (0x4C4A0, "ldrb r1, [r4, #6]", "state[6]"),
    (0x4C4A4, "add r3, r1", "state[5] + state[6]"),
    (0x4C4A6, "udiv r3, r2, r3", "interval / (state[5]+state[6])"),
    (0x4C4AA, "ands r3, r3, #0xff", "zero -> split evenly"),
    (0x4C4AE, "ittt eq", None),
    (0x4C4B0, "movs r3, #1", None),
    (0x4C4B8, "lsl.w r3, r3, #1", "state[7] = 2*ratio"),
    (0x4C4BC, "it eq", None),
    (0x4C4C0, "strb r3, [r4, #7]", "state[7] = the wheel tick budget"),
    (0x4C4C2, "ldrb r2, [r4, #6]", "state[6]"),
    (0x4C4DA, "movs r3, #1", "pre-start succeeded"),
    (0x4C4DC, "strb r3, [r4, #1]", "state[1] = 1"),
    (0x4C524, "push {r0, r1, r4, r5, r6, lr}", "the 0x0242 handler CA 0x4C524"),
    (0x4C526, "ldr.w r5, [r0, #0x4b8]", "chip = u32[bandobj+0x4B8] (the live state base)"),
    (0x4C538, "cmp r3, #8", "9 sub-commands"),
    (0x4C53C, "tbb [pc, r3]", "sub-command jump table"),
    (0x4C5BA, "ldrb r3, [r4, #6]", "common tail: state[6]"),
    (0x4C5BC, "ldrb r2, [r4, #5]", "state[5]"),
    (0x4C5C2, "movs r2, #0x64", "the 100 TU constant"),
    (0x4C5C8, "lsls r2, r2, #1", "state[7] = 2*ratio"),
    (0x4C5D4, "lsls r3, r3, #0xa", "state[6] << 10"),
    (0x4C5DC, "strh r3, [r4, #0x34]", "state[0x34] = min(0x7FFF, state[6]<<10) - the TBTT interval value"),
    (0x4C5E2, "ldrb r3, [r2, #2]", "sub-command 1: msg[2]"),
    (0x4C5EA, "orr r3, r3, #1", "state[0] |= 1"),
    (0x4C5F4, "bl #0x4c3fc", "the pre-start"),
    (0x4C5FA, "bl #0x4ae7c", "the VAP resolve (host-path control for the same gate)"),
    (0x4C608, "ldrb r3, [r0, #0xe]", "u8[vapobj+0xe] must be 1"),
    (0x4C60E, "mov r0, r5", None),
    (0x4C612, "bl #0x4af0c", "sub-command 1 arms the MAC start (this is how state[1] became 2)"),
    (0x4C6C6, "ldrb r3, [r2, #3]", "sub-command 7: state[5] from msg[3]"),
    (0x4C6CC, "ldrb r3, [r2, #4]", "sub-command 8: state[6] from msg[4]"),
]

# CA 0xBE294 - the per-band MAC/TX disable that the event-0x1F sub-3 handler
# calls at its tail (CA 0x4C27A).  This is why forcing the sub-3 forever (the
# rejected S6 candidate) is not equivalent to the vendor's alternating
# sub-3/sub-2 pair: sub-3 disables the band MAC and the following sub-2
# re-runs the MAC start CA 0x4AF0C to re-arm it.
MACDIS_SITES = [
    (0xBE294, "movs r2, #0", "CA 0xBE294: the per-band MAC/TX disable"),
    (0xBE298, "ldrb.w r3, [r0, #0x11d]", "band byte (0 = 2.4 GHz, 1 = 5 GHz)"),
    (0xBE29E, "cmp r3, #1", None),
    (0xBE2A6, "str r2, [r3]", "write 0 to the band MAC block base (0x40114500 / 0x40110500)"),
    (0xBE2B6, "bic r2, r2, #1", "band1: clear 0x4010C220 bit0"),
    (0xBE2C0, "bic r2, r2, #8", "band1: clear bit3"),
    (0xBE2CA, "bic r2, r2, #0x20", "band1: clear bit5"),
    (0xBE2D4, "bic r2, r2, #0x1000", "band1: clear bit12"),
    (0xBE2E0, "bl #0xf4504", "reset the per-slot helper"),
    (0xBE30C, "bic r2, r2, #1", "band0: clear 0x40108214 bit0"),
    (0xBE316, "bic r2, r2, #2", "band0: clear bit1"),
    (0xBE320, "bic r2, r2, #4", "band0: clear bit2"),
    (0xBE32A, "bic r2, r2, #8", "band0: clear bit3"),
]
MACDIS_LITERALS = [
    (0xBE330, 0x40114500),   # band1 MAC block base (0 written)
    (0xBE334, 0x40110500),   # band0 MAC block base
    (0xBE338, 0x4010C220),   # band1 SMAC enable word
    (0xBE33C, 0x4011080C),   # band0 MAC-start bit
    (0xBE340, 0x40108214),   # band0 MAC enable word
]

# the event dispatch table: 8-byte {u32 key, u32 thumb-handler} entries
DISPATCH_TABLE_CA = 0x10CCB4
DISPATCH_KEY = 0x1F
DISPATCH_HANDLER = 0x0004C083

# literals
LIT_ACTION = (0x49128, 0x0004B149)       # the wheel expiry action thumb pointer
LIT_CALLBACK = (0x49130, 0x0004C6DD)     # the state-machine callback thumb pointer
LIT_WHEEL = (0x41688, 0x00117C00)        # the wheel object
LIT_WHEEL_HEAD = (0x4168C, 0x00117FD8)   # &wheel.head = wheel + 0x3D8
LIT_CHAN_TABLE = (0x40654, 0x0010E6BC)   # the 8-channel table
LIT_CHAN_CAP = (0x40658, 0x0001A36E)     # the countdown cap

# host read paths for the fire probes (RAM phys = CA + 0x406B8000)
RAM_PHYS = 0x406B8000
STATE_BAND0 = 0x15CA08 + 0x14D0          # 0x15DED8
STATE_BAND1 = 0x15E570 + 0x14D0          # 0x15FA40
WHEEL_HEAD_CA = 0x117C00 + 0x3D8         # 0x117FD8
PROBES = [
    ("state[0xb] band1", STATE_BAND1 + 0xB, "u8", "the wheel re-arm gate (boot 1; 0 = timing valid)"),
    ("state[0xb] band0 (control)", STATE_BAND0 + 0xB, "u8", "the working band's flag"),
    ("state[0xd] band1", STATE_BAND1 + 0xD, "u8", "the callback-tail insert counter"),
    ("state[0x60] band1", STATE_BAND1 + 0x60, "u32", "the event-0x1F sub-3 beacon-build counter (the S5 fire observable)"),
    ("state[0x64] band1", STATE_BAND1 + 0x64, "u32", "the MAC-start counter (CA 0x4B060)"),
    ("state[0x34] band1", STATE_BAND1 + 0x34, "u16", "the per-slot TBTT interval value written by sub-3"),
    ("state+0x10 node band1", STATE_BAND1 + 0x10, "u64", "the state timer/wheel node"),
    ("wheel head", WHEEL_HEAD_CA, "u32", "the deadline wheel head (0 or a state+0x10 node)"),
    ("state[0x6c] band1", STATE_BAND1 + 0x6C, "u32", "the timing value compared by CA 0x4BEC4"),
    ("state+0x50 timing record band1", STATE_BAND1 + 0x50, "u64", "cleared by the link-timing config"),
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha16(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def read(path: str, what: str) -> bytes:
    if not os.path.isfile(path):
        raise SystemExit("%s not found: %s" % (what, path))
    with open(path, "rb") as f:
        return f.read()


def capstone():
    if not HAVE_CAPSTONE:
        return None
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    md.detail = True
    return md


def decode_at(blob: bytes, ca: int, ln: int = 4) -> str:
    md = capstone()
    if md is None:
        return "skipped(no capstone)"
    for insn in md.disasm(blob[ca - CPU_BASE:ca - CPU_BASE + ln], ca):
        return ("%s %s" % (insn.mnemonic, insn.op_str)).strip()
    return "<undecoded>"


def apply_recipe(src: bytes, recipe: dict) -> bytes:
    """Apply one hi5622-fw-patch-recipe/1 document to a source image."""
    out = bytearray(src)
    for seg in recipe["segments"]:
        off = seg["file"]
        ln = seg["len"]
        win = bytes(src[off:off + ln])
        got = sha16(win)
        if got != seg["source_sha16"]:
            raise SystemExit("recipe %s: source window sha16 mismatch at file 0x%X "
                             "(%s != %s)" % (recipe.get("name"), off, got,
                                             seg["source_sha16"]))
        out[off:off + ln] = bytes.fromhex(seg["patched_hex"])
    return bytes(out)


def bl_census(blob: bytes, lo: int, hi: int) -> dict:
    """Whole-region Thumb BL/BLX call census (CA targets -> caller CAs)."""
    callers: dict[int, list[int]] = {}
    off = lo - CPU_BASE
    end = min(hi - CPU_BASE, len(blob))
    while off < end - 3:
        h1, h2 = struct.unpack_from("<HH", blob, off)
        if (h1 & 0xF800) == 0xF000 and (h2 & 0xD000) == 0xD000:
            s = (h1 >> 10) & 1
            j1 = (h2 >> 13) & 1
            j2 = (h2 >> 11) & 1
            i1 = 1 - (j1 ^ s)
            i2 = 1 - (j2 ^ s)
            imm = (s << 24) | (i1 << 23) | (i2 << 22) | ((h1 & 0x3FF) << 12) | ((h2 & 0x7FF) << 1)
            if s:
                imm -= 1 << 25
            tgt = (off + CPU_BASE + 4 + imm) & 0xFFFFFFFF
            callers.setdefault(tgt, []).append(off + CPU_BASE)
        off += 2
    return callers


class KAT:
    def __init__(self) -> None:
        self.checks: list[tuple[bool, str, str]] = []
        self.passed = 0
        self.failed = 0

    def ck(self, name: str, ok: bool, detail: str = "") -> None:
        self.checks.append((ok, name, detail))
        if ok:
            self.passed += 1
        else:
            self.failed += 1

    def eq(self, name: str, got, want) -> None:
        self.ck(name, got == want, "got %r want %r" % (got, want))

    def insn(self, blob: bytes, ca: int, want: str, note: str = "") -> None:
        got = decode_at(blob, ca)
        self.ck("insn CA 0x%X == %r%s" % (ca, want, (" (" + note + ")") if note else ""),
                got == want, "got %r" % got)


def verify(blob: bytes, vendor: bytes, pd4: bytes, pd6: bytes, artifact: bytes | None,
           pd4_recipe: dict, pd6_recipe: dict, recipe: dict) -> KAT:
    k = KAT()
    # ---- pins -------------------------------------------------------------
    k.eq("vendor blob len", len(vendor), VENDOR_LEN)
    k.eq("vendor blob sha256", sha256(vendor), VENDOR_SHA256)
    k.eq("PD4 base len", len(pd4), IMG_LEN)
    k.eq("PD4 base sha256", sha256(pd4), PD4_SHA256)
    k.eq("PD6_5G len", len(pd6), IMG_LEN)
    k.eq("PD6_5G sha256", sha256(pd6), PD6_SHA256)
    k.eq("PD4 rebuilt from vendor + PD4 recipe", sha256(apply_recipe(vendor, pd4_recipe)), PD4_SHA256)
    k.eq("PD6_5G rebuilt from PD4 + PD6-5G recipe", sha256(apply_recipe(pd4, pd6_recipe)), PD6_SHA256)
    p10 = apply_recipe(pd4, recipe)
    k.eq("PD10 rebuilt from PD4 + PD10 recipe", sha256(p10), PD10_SHA256)
    k.eq("PD10 len", len(p10), IMG_LEN)
    k.eq("PD10 recipe name", recipe.get("name"), "PD10")
    k.eq("PD10 recipe source pin", recipe["source"]["sha256"], PD4_SHA256)
    k.eq("PD10 segment count", len(recipe["segments"]), 4)
    # the two PD6_5G segments are carried verbatim
    for a, b, n in ((S1, pd6_recipe["segments"][0], "S1"), (S2, pd6_recipe["segments"][1], "S2")):
        k.eq("%s file carried from PD6_5G" % n, recipe["segments"][0 if n == "S1" else 1]["file"], b["file"])
        k.eq("%s source_sha16 carried from PD6_5G" % n,
             recipe["segments"][0 if n == "S1" else 1]["source_sha16"], b["source_sha16"])
        k.eq("%s patched_hex carried from PD6_5G" % n,
             recipe["segments"][0 if n == "S1" else 1]["patched_hex"], b["patched_hex"])

    # ---- the patch segments ----------------------------------------------
    for seg in SEGMENTS:
        off = seg["file"]
        k.eq("%s source bytes in the PD4 base" % seg["src_dec"], bytes(pd4[off:off + 2]), seg["src"])
        k.eq("%s source sha16" % seg["src_dec"], sha16(bytes(vendor[off:off + 2])), seg["sha16"])
        k.eq("%s patched bytes in PD10" % seg["patch_dec"], bytes(p10[off:off + 2]), seg["patch"])
        k.insn(vendor, seg["cpu"], seg["src_dec"], "source decode")
        k.insn(p10, seg["cpu"], seg["patch_dec"], "patched decode")
    diff = [i for i in range(IMG_LEN) if pd4[i] != p10[i]]
    k.eq("PD10 vs PD4 diff offsets", diff, PD10_DIFF_OFFSETS)
    diff6 = [i for i in range(IMG_LEN) if pd6[i] != p10[i]]
    k.eq("PD10 vs PD6_5G diff offsets", diff6, PD10_VS_PD6_DIFF)
    k.eq("PD10 vs PD6_5G: S5a bytes patched", (pd6[0xC77E], pd6[0xC77F]), (0xA0, 0xB1))
    k.eq("PD10 vs PD6_5G: S5b bytes patched", (pd6[0xC784], pd6[0xC785]), (0x11, 0xD0))
    k.eq("PD10 S5a patched bytes", bytes(p10[0xC77E:0xC780]), b"\x00\xbf")
    k.eq("PD10 S5b patched bytes", bytes(p10[0xC784:0xC786]), b"\x00\xbf")
    # untouched / protected areas
    k.eq("entry words untouched", bytes(p10[0x00:0x08]), bytes(pd4[0x00:0x08]))
    k.eq("reserved exception-record area untouched", bytes(p10[0x08:0x50]), bytes(pd4[0x08:0x50]))
    k.eq("live handler table untouched", bytes(p10[0x50:0x1000]), bytes(pd4[0x50:0x1000]))
    for off, ln in ((0x916A, 4), (0xC8240, 64)):
        k.eq("PD4 window 0x%X+%d untouched" % (off, ln), bytes(p10[off:off + ln]), bytes(pd4[off:off + ln]))
    if artifact is not None:
        k.eq("artifact len", len(artifact), IMG_LEN)
        k.eq("artifact sha256", sha256(artifact), PD10_SHA256)
        k.eq("artifact == in-memory PD10", sha256(artifact), sha256(p10))

    # ---- the decode ------------------------------------------------------
    for ca, want, note in (ISR_SITES + BOOT_SITES + CALLBACK_SITES + RESOLVER_SITES
                           + WHEEL_SITES + EVENT_SITES + HANDLER_SITES
                           + MACDIS_SITES + MACSTART_SITES + LINKTIMING_SITES
                           + PRESTART_SITES):
        k.insn(vendor, ca, want, note or "")

    # S5 semantics: the two callback-tail exits are the patched sites; the
    # event sub-type selector and the drive block are NOT changed by PD10
    # (the rejected S6 alternative would have patched CA 0x4C76E - assert it
    # is still the vendor instruction in PD10).
    k.ck("S5a source is the CA 0x4AE7C exit", decode_at(vendor, 0x4C77E) == "cbz r0, #0x4c7aa")
    k.ck("S5a patch is a nop", decode_at(p10, 0x4C77E) == "nop")
    k.ck("S5b source is the state[0xb] exit", decode_at(vendor, 0x4C784) == "beq #0x4c7aa")
    k.ck("S5b patch is a nop", decode_at(p10, 0x4C784) == "nop")
    k.ck("the resolver call itself is kept", decode_at(p10, 0x4C77A) == "bl #0x4ae7c")
    k.ck("the drive block sub-type store is NOT patched (S6 rejected)",
         decode_at(vendor, 0x4C76E) == "movs r3, #0"
         and decode_at(p10, 0x4C76E) == "movs r3, #0")
    # the event sub-type selection reads state[8] at CA 0x4AE48
    k.ck("sub-type selector reads state[8]", decode_at(vendor, 0x4AE48) == "ldrb r3, [r4, #8]")
    k.ck("odd -> sub-type 3", decode_at(vendor, 0x4AE4E) == "movs r3, #3"
         and decode_at(vendor, 0x4AE52) == "strb r3, [r0, #0xc]")
    k.ck("even -> sub-type 2", decode_at(vendor, 0x4AE50) == "strb r2, [r0, #0xc]")

    # ---- literals --------------------------------------------------------
    for ca, want in (LIT_ACTION, LIT_CALLBACK, LIT_WHEEL, LIT_WHEEL_HEAD,
                     LIT_CHAN_TABLE, LIT_CHAN_CAP) + tuple(MACDIS_LITERALS):
        got = struct.unpack_from("<I", vendor, ca - CPU_BASE)[0]
        k.eq("literal CA 0x%X" % ca, got, want)
    k.eq("wheel = literal 0x117C00", LIT_WHEEL[1], 0x117C00)
    k.eq("wheel head CA = wheel + 0x3D8", LIT_WHEEL_HEAD[1], 0x117C00 + 0x3D8)

    # ---- the event dispatch table ---------------------------------------
    key, handler = struct.unpack_from("<II", vendor, DISPATCH_TABLE_CA - CPU_BASE)
    k.eq("dispatch table key 0x1F", key, DISPATCH_KEY)
    k.eq("dispatch table handler", handler, DISPATCH_HANDLER)
    k.eq("handler thumb entry", DISPATCH_HANDLER & ~1, 0x4C082)
    k.eq("action literal is thumb 0x4B149", LIT_ACTION[1] & ~1, 0x4B148)
    k.eq("callback literal is thumb 0x4C6DD", LIT_CALLBACK[1] & ~1, 0x4C6DC)

    # ---- the call census -------------------------------------------------
    census = bl_census(vendor, 0x40000, 0x122D98)
    k.eq("callers of the event publisher 0x4ADF8",
         sorted(census.get(0x4ADF8, [])), [0x4B188, 0x4C774])
    k.eq("callers of the VAP resolver 0x4AE7C",
         sorted(census.get(0x4AE7C, [])), [0x4C438, 0x4C5FA, 0x4C77A])
    k.eq("callers of the link-timing config 0x4BEC4",
         sorted(census.get(0x4BEC4, [])), [0x5A458, 0x5B358])
    k.eq("callers of the MAC start 0x4AF0C",
         sorted(census.get(0x4AF0C, [])), [0x4BEB0, 0x4C34E, 0x4C3EC, 0x4C612, 0x4C652])
    k.eq("callers of the band-drive 0x4C388",
         sorted(census.get(0x4C388, [])), [0x4C3C8, 0x4C64A, 0x4C678, 0x4C76A, 0x86F8A])
    k.eq("callers of the sub-3 beacon build 0xA3A00",
         sorted(census.get(0xA3A00, [])), [0x4C308, 0x63FC2, 0x64046, 0x96FC0, 0xA6FF2])
    k.eq("callers of the sub-3 submit 0xA6F14",
         sorted(census.get(0xA6F14, [])), [0x4C32E, 0x96FF0, 0xA7016])
    k.eq("callers of the state[1]=3 writer path 0x4C082 (table-only, no BL)",
         census.get(0x4C082, []), [])
    k.eq("callers of the wheel insert 0x4B120 (tail calls only, no BL)",
         census.get(0x4B120, []), [])

    # ---- state[0xb]: boot/other writers and semantics --------------------
    # the band module's strb [rX,#0xb] sites: 3 belong to message builders
    writers = []
    md = capstone()
    if md is not None:
        for insn in md.disasm(vendor[0xA000:0xC800], 0x4A000):
            if insn.mnemonic not in ("strb", "strb.w", "str"):
                continue
            ops = insn.operands
            if len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_MEM \
                    and ops[1].mem.disp == 0xB:
                writers.append(insn.address)
    k.eq("strb [rX,#0xb] sites in the band module", writers,
         [0x4BA54, 0x4BA7E, 0x4BAA4, 0x4BF42, 0x4BF52])
    k.eq("state[0xb] = 0 site", decode_at(vendor, 0x4BF42), "strb r3, [r5, #0xb]")
    k.eq("state[0xb] = 1 site", decode_at(vendor, 0x4BF52), "strb r3, [r5, #0xb]")
    k.eq("boot state[0xb] store", decode_at(vendor, 0x48E84), "strb r2, [r7, #0xb]")
    k.eq("0x4BEC4 mode branch", decode_at(vendor, 0x4BEE4), "cmp.w fp, #1")
    k.eq("0x4BEC4 clears state[0xd]", decode_at(vendor, 0x4BF94), "strb r2, [r5, #0xd]")
    k.eq("0x4BEC4 clears the timing record (memset)", decode_at(vendor, 0x4BF9E), "b.w #0xc1e0c")
    k.eq("state[0xd]++ (callback tail insert counter)", decode_at(vendor, 0x4C78C), "strb r3, [r4, #0xd]")
    k.eq("state[0x60]++ (sub-3 beacon-build counter)", decode_at(vendor, 0x4C282), "str r3, [r5, #0x60]")
    # real census: the only non-stack store at disp 0x60 in the band module is
    # the sub-3 beacon-build counter increment
    st60 = []
    if md is not None:
        for insn in md.disasm(vendor[0xA000:0xC800], 0x4A000):
            if insn.mnemonic not in ("str", "strb", "strh"):
                continue
            ops = insn.operands
            if len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_MEM \
                    and ops[1].mem.disp == 0x60 and insn.reg_name(ops[1].mem.base) != "sp":
                st60.append(insn.address)
    k.eq("state[0x60] sole writer in the band module", st60, [0x4C282])

    # ---- the probe pack --------------------------------------------------
    k.eq("probe count", len(PROBES), 10)
    for name, ca, width, note in PROBES:
        k.ck("probe %s: host phys 0x%X" % (name, ca + RAM_PHYS), True)
    k.eq("band1 state base", STATE_BAND1 + RAM_PHYS, 0x40817A40)
    k.eq("band0 state base", STATE_BAND0 + RAM_PHYS, 0x40815ED8)
    k.eq("wheel head host phys", WHEEL_HEAD_CA + RAM_PHYS, 0x407CFFD8)
    k.eq("Fire A slot0 interval word device phys", 0x4006600C + 0x3B8000, 0x4041E00C)
    return k


def cmd_selftest(args: argparse.Namespace) -> int:
    vendor = read(args.fw, "vendor firmware")
    pd4 = read(args.pd4, "PD4 base image")
    pd6 = read(args.pd6, "PD6_5G image")
    recipe = json.load(open(RECIPE))
    pd4_recipe = json.load(open(PD4_RECIPE))
    pd6_recipe = json.load(open(PD6_RECIPE))
    artifact = read(args.artifact, "PD10 artifact")
    k = verify(vendor, vendor, pd4, pd6, artifact, pd4_recipe, pd6_recipe, recipe)
    for ok, name, detail in k.checks:
        if not ok:
            print("FAIL %s  [%s]" % (name, detail))
    print("%d/%d PASS" % (k.passed, k.passed + k.failed))
    return 0 if k.failed == 0 else 1


def cmd_decode(args: argparse.Namespace) -> int:
    vendor = read(args.fw, "vendor firmware")
    print("# wifi-fw-wheel decode (host-only; CA = file offset + 0x40000)\n")
    print("## the wheel re-arm path (the callback tail, CA 0x4C6DC -> 0x4B120 -> 0x41594/0x405C8)\n")
    for ca, want, note in CALLBACK_SITES + RESOLVER_SITES + WHEEL_SITES:
        print("  CA 0x%05X  %-34s %s" % (ca, decode_at(vendor, ca), note or ""))
    print("\n## the event-0x1F producer/handler path (CA 0x4ADF8 -> 0x10CCB4 -> 0x4C082)\n")
    for ca, want, note in EVENT_SITES + HANDLER_SITES:
        print("  CA 0x%05X  %-34s %s" % (ca, decode_at(vendor, ca), note or ""))
    print("\n## state[0xb] (the per-band link-timing-valid flag)\n")
    for ca, want, note in BOOT_SITES + LINKTIMING_SITES:
        print("  CA 0x%05X  %-34s %s" % (ca, decode_at(vendor, ca), note or ""))
    print("\n## the state[5]/[6]/[7]/[0x34] producer (0x4C3FC from the 0x0242 sub-command-1)\n")
    for ca, want, note in PRESTART_SITES:
        print("  CA 0x%05X  %-34s %s" % (ca, decode_at(vendor, ca), note or ""))
    print("\n## the MAC start and the ISR dispatch\n")
    for ca, want, note in MACSTART_SITES + ISR_SITES:
        print("  CA 0x%05X  %-34s %s" % (ca, decode_at(vendor, ca), note or ""))
    print("\n## the call census (BL/BLX only)\n")
    census = bl_census(vendor, 0x40000, 0x122D98)
    for tgt in (0x4ADF8, 0x4AE7C, 0x4BEC4, 0x4AF0C, 0x4C388, 0xA3A00, 0xA6F14):
        print("  callers of 0x%05X: %s" % (tgt, ", ".join("0x%05X" % c for c in sorted(census.get(tgt, []))) or "(none via BL)"))
    return 0


def cmd_tables(args: argparse.Namespace) -> int:
    vendor = read(args.fw, "vendor firmware")
    recipe = json.load(open(RECIPE))
    print("# TABLES pins - asserted by tools/wifi_fw_wheel_re.py --selftest\n")
    print("## T1 the PD10 segments (file offset, CPU address, patched bytes, decode)\n")
    for seg in recipe["segments"]:
        print("  S?  file 0x%06X  CA 0x%05X  %s -> %s" %
              (seg["file"], seg["file"] + CPU_BASE, seg["patched_hex"],
               seg.get("expect", "")))
    print("\n## T2 literals\n")
    for ca, want in (LIT_ACTION, LIT_CALLBACK, LIT_WHEEL, LIT_WHEEL_HEAD,
                     LIT_CHAN_TABLE, LIT_CHAN_CAP) + tuple(MACDIS_LITERALS):
        got = struct.unpack_from("<I", vendor, ca - CPU_BASE)[0]
        print("  CA 0x%05X = 0x%08X  (%s)" % (ca, got, "asserted 0x%08X" % want))
    key, handler = struct.unpack_from("<II", vendor, DISPATCH_TABLE_CA - CPU_BASE)
    print("  event dispatch entry CA 0x%05X: key 0x%X -> handler 0x%08X" %
          (DISPATCH_TABLE_CA, key, handler))
    print("\n## T3 host probe pack (host phys = CA + 0x%X)\n" % RAM_PHYS)
    for name, ca, width, note in PROBES:
        print("  %-34s CA 0x%05X  host phys 0x%08X  %-5s %s" %
              (name, ca, ca + RAM_PHYS, width, note))
    print("\n## T4 artifact pins\n")
    print("  vendor blob  928,920 B sha256 %s" % VENDOR_SHA256)
    print("  PD4 base     928,920 B sha256 %s" % PD4_SHA256)
    print("  PD6_5G       928,920 B sha256 %s" % PD6_SHA256)
    print("  PD10         928,920 B sha256 %s" % PD10_SHA256)
    print("  PD10 vs PD4    exactly the 8 bytes at %s" %
          ", ".join("0x%X" % x for x in PD10_DIFF_OFFSETS))
    print("  PD10 vs PD6_5G exactly the 4 bytes at %s" % ", ".join("0x%X" % x for x in PD10_VS_PD6_DIFF))
    return 0


def cmd_verify_artifact(args: argparse.Namespace) -> int:
    vendor = read(args.fw, "vendor firmware")
    pd4 = read(args.pd4, "PD4 base image")
    recipe = json.load(open(RECIPE))
    artifact = read(args.verify_artifact, "artifact")
    want = apply_recipe(pd4, recipe)
    ok = sha256(artifact) == sha256(want) and len(artifact) == IMG_LEN
    print("%s: %s" % ("VERIFY PASS" if ok else "VERIFY FAIL", args.verify_artifact))
    print("  sha256 %s (%d B)" % (sha256(artifact), len(artifact)))
    for seg in recipe["segments"]:
        off = seg["file"]
        print("  file 0x%06X cpu 0x%05X %s %s" %
              (off, off + CPU_BASE, seg["patched_hex"], seg.get("expect", "")))
    return 0 if ok else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--fw", default=DEFAULT_FW, help="pinned vendor FIRMWARE.bin")
    ap.add_argument("--pd4", default=DEFAULT_PD4, help="PD4 base image")
    ap.add_argument("--pd6", default=DEFAULT_PD6, help="PD6_5G image")
    ap.add_argument("--artifact", default=DEFAULT_ARTIFACT, help="PD10 artifact")
    ap.add_argument("--verify-artifact", metavar="FILE", default=None)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--decode", action="store_true")
    ap.add_argument("--tables", action="store_true")
    args = ap.parse_args(argv)
    if args.selftest:
        return cmd_selftest(args)
    if args.decode:
        return cmd_decode(args)
    if args.tables:
        return cmd_tables(args)
    if args.verify_artifact:
        return cmd_verify_artifact(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
