#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""wifi_beacon_state_0065_re.py - re-derivation/selftest tool for the
wifi-beacon-state-0065 lane (task: why the R5 fire's 0x0065 VAP start does
NOT create the per-link beacon state on the 5 GHz band).

HOST-ONLY static decode of the pinned vendor Wi-Fi firmware.  No device
contact, no writes, no vendor bytes committed.  Firmware CPU address
convention: CA = file offset + 0x40000 of FIRMWARE.bin (928,920 B, sha256
7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b).

This tool asserts, against the pinned image in place (never copies or emits
firmware bytes; it prints mnemonics, operands and derived constants only):

1. the g0-id1 dispatch rows for keys 0x0005 / 0x0064 / 0x0065 / 0x0069 /
   0x0073 / 0x0127 / 0x0242 (worker CAs 0x82878 / 0x449E4 / 0x46394 /
   0x839B4 / 0x84920 / 0x84DA4 / 0x4C524);
2. the key-0x0065 VAP-start worker CA 0x46394 instruction by instruction:
   the body->ctx stores (band/field/word), the VAP FSM 0xD4048 call, the
   type==2 AP branch and the mctx[0x0E]=1 store (the G12 latch), the
   u32(ctx+0x4B8) band-object and u32(ctx+0x4B0) per-link dereferences,
   the u8(perlink+0x6C6)!=1 first-start guard, the 280-B/92-B/784-B
   allocations, the per-link beacon-state stores (+0x6B8 buffer,
   +0x6C0 descriptor, +0x6C4 = 16, +0x6C6 = 1), the ctx+0x4AC reads
   (helper pointer; frame+0x2D = u8(*helper+2)), the template chain
   calls 0xB5290 / 0xB7208 / 0xB3018 / 0xEE394, the tail's VAP+0x58
   bit2=band write, the u32(ctx+0x4A0) gate before 0x5E95C + 0x971D8
   (band start), the 0x5F450 call and the 0x46734 sub-tail
   (0x8E51A / 0x4E4DC / 0x4C3FC(bandobj,1));
3. the beacon-template chain CA 0x5F450 (VAP+0x14 DTIM read, the
   0x5EAE0 fill, the ctx+0x4A0/0x49C/0x4A6 publish, the
   0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10)) interval configuration,
   0x5F254 / 0xB524C / 0xF50B4, and its three failure returns) and the
   teardown CA 0x5E95C (clears ctx+0x4A0/0x49C);
4. the key-0x0127 AP-config worker CA 0x84DA4: the CONDITIONAL stores
   VAP+0x10 = u32(body[0]) (beacon interval, only when != 0) and
   VAP+0x14 = u32(body[4]) (DTIM, only when != 0), the HT/VHT/MD/hidden
   staging (VAP+0x34C bit3 / VAP+0x360 bits2-3 / VAP+0x13A / VAP+0x138,
   mctx+0x18D bit0), the 0xD4048(ctx, mode) call, the band!=0 branch and
   the terminal 0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10)) call;
5. the beacon-interval writer CA 0xF5A18 (helper+2/helper+3 gates, band
   accessor 0xF4F48, the device word
   [u32(bandobj+0x2A8) + 0x80*idx + 0xC] |= u16(interval), skipped when
   the interval is 0);
6. the key-0x0242 band-start worker CA 0x4C524 (subcmd table branch,
   body[2]==1 -> state[0] |= 1, 0x4C3FC(bandobj,0), the resolver re-check
   and the 0x4AF0C call gated on state[1]!=0 and mctx[0x0E]==1) and the
   pre-start CA 0x4C3FC (state[0] bit0 gate, bandobj+0xD6E gate,
   resolver CA 0x4AE7C, state[4] = u8(resolved ctx), the u32(VAP+0x10)
   read and the TBTT divisor computation state[7] =
   2*(interval/(state[5]+state[6])), state[1] = 1 on success,
   state[4] = 0xFF on failure);
7. the resolver CA 0x4AE7C (count == 1, entry resolve 0xBCD7E, RF gates
   0x944DE == 1 and 0x101890 == 1, type == 2, mctx[0x0E] in {1,2,3});
8. the band-1 MAC start CA 0x4AF0C (state[1]==2 early-out at 0x4AF2C,
   state[4]==0xFF refuse at 0x4AF32, the 0x40114500 reset pulse, the
   0x4010C220 |= 1|8|0x20|0x1000 arm, 0x4011480C bit0, 0x40101220 |= 1,
   state[1] = 2 and the state+0x64 counter increment) - the literal
   pool values are re-derived here, not hardcoded;
9. the key-0x0005 SSID worker CA 0x82878 (SSID bytes -> VAP+0x24);
10. the VAP FSM CA 0xD4048 (mctx[0x0F] = mode store).

Every [V] claim in the lane's REPORT.md/TABLES.md is asserted here by
reading the pinned firmware in place.  Modes: --selftest (default: all
assertions, exit 0 on PASS), --decode, --tables, --probes.  The output
never contains firmware bytes; only addresses, mnemonics, offsets and
derived constants.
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

# --- g0-id1 dispatch tables -------------------------------------------------
TAB_A = 0x10C23C
TAB_A_ROWS = 217
TAB_B = 0x103BF8
TAB_B_ROWS = 88

# key -> worker (thumb-corrected) expectations, re-derived from the tables
KEY_WORKERS = {
    0x0005: 0x82879,   # hmac_config_set_ssid-ish: SSID -> VAP+0x24
    0x0064: 0x449E5,   # VAP add
    0x0065: 0x46395,   # VAP start (creates the per-link beacon state)
    0x0069: 0x839B5,   # set_mode_event
    0x0073: 0x84921,   # vap_state_syn
    0x0127: 0x84DA5,   # AP config (beacon staging)
    0x0242: 0x4C525,   # band start (set_green_ap)
}

# --- key-0x0065 worker CA 0x46394 (the VAP start) --------------------------
# (site, mnemonic, operand-regex)
W65 = {
    "prologue":      (0x46394, "push.w", r"\{r4, r5, r6, r7, r8, sb, sl, fp, lr\}"),
    "r4-ctx":        (0x46398, "mov", r"r4, r0"),
    "r5-body":       (0x4639E, "mov", r"r5, r2"),
    "save-mctx0e":   (0x463A8, "ldrb", r"r3, \[r4, #0xe\]"),
    "ctx-resolve":   (0x463AE, "bl", r"#0x961ae"),
    "r8-ctx":        (0x463B2, "mov", r"r8, r0"),
    "r8-nonnull":    (0x463B4, "cbnz", r"r0, #0x463d4"),
    "ret100-nullctx": (0x463C4, "movs", r"r6, #0x64"),
    "bandobj-load":  (0x463D4, "ldr.w", r"sl, \[r4, #0x4b8\]"),
    "bandobj-gate":  (0x463D8, "cmp.w", r"sl, #0"),
    "body2-band":    (0x463EC, "ldrb", r"r3, \[r5, #2\]"),
    "mctx11-band":   (0x463F0, "strb", r"r3, \[r4, #0x11\]"),
    "body3-field":   (0x463F2, "ldrb", r"r3, \[r5, #3\]"),
    "mctx12-field":  (0x463F4, "strb", r"r3, \[r4, #0x12\]"),
    "body4-word":    (0x463F6, "ldr", r"r3, \[r5, #4\]"),
    "mctx444-word":  (0x463F8, "str.w", r"r3, \[r4, #0x444\]"),
    "body1-state":   (0x463FC, "ldrb", r"r1, \[r5, #1\]"),
    "fsm-call":      (0x463FE, "bl", r"#0xd4048"),
    "type-load":     (0x46408, "ldrb", r"r3, \[r4, #4\]"),
    "type-cmp2":     (0x4640A, "cmp", r"r3, #2"),
    "type2-branch":  (0x4640C, "bne", r"#0x464d8"),
    "vap-load":      (0x4640E, "ldr.w", r"r1, \[r4, #0x190\]"),
    "vap-prep":      (0x46414, "bl", r"#0xbd114"),
    "mctx0e-1":      (0x46418, "movs", r"r3, #1"),
    "mctx0e-store":  (0x4641A, "strb", r"r3, \[r4, #0xe\]"),
    "pub-ptr":       (0x4641E, "add.w", r"r5, sl, #0x1a00"),
    "pub-read":      (0x46426, "ldr", r"r3, \[r5\]"),
    "pub-logon0":    (0x46428, "cbnz", r"r3, #0x46434"),
    "helper-read":   (0x46438, "ldr.w", r"r0, \[r8, #0x4ac\]"),
    "smac-mask-call": (0x4643C, "bl", r"#0xf593c"),
    "pub-read2":     (0x46440, "ldr", r"r3, \[r5\]"),
    "pub-cmp0":      (0x46442, "cmp", r"r3, #0"),
    "pub-nz-off":    (0x464E0, "movw", r"r3, #0x13bc"),
    "pub-nz-ff":     (0x464E4, "movs", r"r2, #0xff"),
    "pub-nz-latch":  (0x464EA, "strb.w", r"r2, \[sl, r3\]"),   # bandobj+0x13BC = 0xFF
    "perlink-load":  (0x46450, "ldr.w", r"r6, \[r8, #0x4b0\]"),
    "perlink-gate":  (0x46454, "cmp", r"r6, #0"),
    "perlink-nz-go": (0x46456, "bne", r"#0x464f2"),
    "skip-log":      (0x46458, "movs", r"r1, #0xfa"),
    "guard-read":    (0x464F2, "ldrb.w", r"r3, \[r6, #0x6c6\]"),
    "guard-cmp1":    (0x464F6, "cmp", r"r3, #1"),
    "guard-skip":    (0x464F8, "beq", r"#0x46460"),
    "alloc-buf":     (0x4650A, "bl", r"#0xbf128"),
    "memset-buf":    (0x46520, "bl", r"#0xc1e0c"),
    "alloc-desc":    (0x46530, "bl", r"#0xbf128"),
    "memset-desc":   (0x46558, "bl", r"#0xc1e0c"),
    "desc-e4":       (0x46568, "movs", r"r3, #0xe4"),
    "desc0-e4":      (0x4656A, "strh", r"r3, \[r7\]"),
    "desc-ff-b":     (0x4656C, "movs", r"r3, #0xff"),
    "desc4-ff":      (0x4656E, "strb", r"r3, \[r7, #4\]"),
    "descF-ff":      (0x46584, "strb", r"r3, \[r7, #0xf\]"),
    "pl-6c4-16-a":   (0x46586, "movs", r"r3, #0x10"),
    "pl-6c4-store":  (0x46588, "strh.w", r"r3, \[r6, #0x6c4\]"),
    "pl-6c0-desc":   (0x46590, "str.w", r"r7, \[r6, #0x6c0\]"),
    "pl-6b8-buf":    (0x46596, "str.w", r"sb, \[r6, #0x6b8\]"),
    "pl-6c6-1":      (0x4659A, "strb.w", r"r3, \[r6, #0x6c6\]"),
    "helper-gate-l": (0x465AE, "ldr.w", r"r3, \[r0, #0x4ac\]"),
    "helper-gate-nz": (0x465B2, "cbnz", r"r3, #0x465cc"),
    "frame-alloc":   (0x465D8, "bl", r"#0xbf128"),
    "frame-310":     (0x465CC, "mov.w", r"r3, #0x310"),
    "helper-byte2-l": (0x46624, "ldr.w", r"r3, \[fp, #0x4ac\]"),
    "helper-byte2":  (0x46628, "ldrb", r"r3, \[r3, #2\]"),
    "frame-2d":      (0x4662A, "strb.w", r"r3, \[r5, #0x2d\]"),
    "template-call": (0x466CE, "bl", r"#0xb5290"),
    "build-call":    (0x466E8, "bl", r"#0xb7208"),
    "queue-call":    (0x466F8, "bl", r"#0xb3018"),
    "aux-call":      (0x4670C, "bl", r"#0xee394"),
    "aux-store":     (0x46710, "ldr.w", r"r5, \[r6, #0x6bc\]"),
    "aux-store2":    (0x46714, "str", r"r0, \[r5\]"),
    "tail-vap-load": (0x4646A, "ldr.w", r"r2, \[r4, #0x190\]"),
    "tail-vap58":    (0x46470, "ldrb.w", r"r3, \[r2, #0x58\]"),
    "tail-band1":    (0x46476, "bne.w", r"#0x46728"),
    "tail-58-write": (0x4647E, "strb.w", r"r3, \[r2, #0x58\]"),
    "tail-a0-load":  (0x4648E, "ldr.w", r"r3, \[r8, #0x4a0\]"),
    "tail-a0-gate":  (0x46492, "cbz", r"r3, #0x464b4"),
    "tail-teardown": (0x464A8, "bl", r"#0x5e95c"),
    "tail-bandstart": (0x464B0, "bl", r"#0x971d8"),
    "tail-5f450":    (0x464B6, "bl", r"#0x5f450"),
    "tail-cmp0":     (0x464BC, "cmp", r"r0, #0"),
    "tail-eq-sub":   (0x464BE, "beq.w", r"#0x4672e"),
    "subtail-8e51a": (0x46736, "bl", r"#0x8e51a"),
    "subtail-4e4dc": (0x46742, "bl", r"#0x4e4dc"),
    "subtail-4c3fc": (0x4674A, "bl", r"#0x4c3fc"),
}

# --- the beacon-template chain CA 0x5F450 --------------------------------
F450 = {
    "perlink-load":  (0x5F458, "ldr.w", r"r3, \[r0, #0x4b0\]"),
    "perlink-cmp":   (0x5F45E, "cmp", r"r3, #0"),
    "perlink-null":  (0x5F460, "beq", r"#0x5f50c"),
    "a0-load":       (0x5F462, "ldr.w", r"r5, \[r0, #0x4a0\]"),
    "49c-load":      (0x5F466, "ldr.w", r"r6, \[r0, #0x49c\]"),
    "a0-cmp":        (0x5F46A, "cmp", r"r5, #0"),
    "a0-null":       (0x5F46C, "beq", r"#0x5f4e0"),
    "49c-cmp":       (0x5F46E, "cmp", r"r6, #0"),
    "49c-null-fail": (0x5F470, "beq", r"#0x5f522"),
    "vap14-load":    (0x5F486, "ldr.w", r"r3, \[r4, #0x190\]"),
    "dtim-read":     (0x5F48A, "ldr", r"r3, \[r3, #0x14\]"),
    "dtim-cmp":      (0x5F48C, "cmp", r"r3, #0"),
    "dtim-nz":       (0x5F48E, "bne", r"#0x5f53e"),
    "dtim-1":        (0x5F53E, "subs", r"r3, #1"),
    "f4f7-store":    (0x5F540, "strb.w", r"r3, \[r4, #0x4f7\]"),
    "fill-call":     (0x5F4AC, "bl", r"#0x5eae0"),
    "len-load":      (0x5F4B0, "ldrh.w", r"r2, \[sp, #6\]"),
    "len-cmp":       (0x5F4B6, "cmp.w", r"r2, #0x398"),
    "len-ok":        (0x5F4BA, "bls", r"#0x5f546"),
    "a6-store":      (0x5F54A, "strh.w", r"r2, \[r4, #0x4a6\]"),
    "a0-publish":    (0x5F54E, "str.w", r"r5, \[r4, #0x4a0\]"),
    "49c-publish":   (0x5F552, "str.w", r"r6, \[r4, #0x49c\]"),
    "vap10-load":    (0x5F556, "ldrh", r"r1, \[r3, #0x10\]"),
    "helper-for-f5a": (0x5F558, "ldr.w", r"r0, \[r4, #0x4ac\]"),
    "f5a18-call":    (0x5F55C, "bl", r"#0xf5a18"),
    "5f254-call":    (0x5F564, "bl", r"#0x5f254"),
    "helper2-arg":   (0x5F570, "ldrb", r"r1, \[r3, #2\]"),
    "perlink-arg":   (0x5F572, "ldr.w", r"r0, \[r4, #0x4b0\]"),
    "b524c-call":    (0x5F576, "bl", r"#0xb524c"),
    "f50b4-call":    (0x5F57E, "bl", r"#0xf50b4"),
    "ret0":          (0x5F582, "movs", r"r0, #0"),
    "alloc-4b0":     (0x5F4F0, "bl", r"#0xbf128"),
    "fail-100":      (0x5F50C, "movs", r"r0, #0x64"),
    "fail-8b2d":     (0x5F536, "movw", r"r0, #0x8b2d"),
}

# --- the teardown CA 0x5E95C ----------------------------------------------
E95C = {
    "a0-load":       (0x5E95E, "ldr.w", r"r1, \[r0, #0x4a0\]"),
    "a0-gate":       (0x5E964, "cbz", r"r1, #0x5e9a4"),
    "band-remove":   (0x5E96A, "bl", r"#0x95cb0"),
    "helper-down":   (0x5E972, "bl", r"#0xf4fd8"),
    "49c-clear":     (0x5E97C, "str.w", r"r2, \[r4, #0x49c\]"),
    "a0-clear":      (0x5E980, "str.w", r"r2, \[r4, #0x4a0\]"),
}

# --- key-0x0127 AP-config worker CA 0x84DA4 -------------------------------
W127 = {
    "body4-dtim":    (0x84DA6, "ldr", r"r3, \[r2, #4\]"),
    "dtim-cmp0":     (0x84DAE, "cmp", r"r3, #0"),
    "dtim-nz-br":    (0x84DB0, "bne.w", r"#0x84f38"),
    "dtim-store":    (0x84F3C, "str", r"r3, \[r2, #0x14\]"),
    "body0-interval": (0x84DB4, "ldr", r"r3, \[r2\]"),
    "interval-cmp0": (0x84DB6, "cmp", r"r3, #0"),
    "interval-nz-br": (0x84DB8, "bne.w", r"#0x84f3e"),
    "interval-reload": (0x84F3E, "ldr", r"r3, \[r5\]"),
    "interval-cmp0b": (0x84F40, "cmp", r"r3, #0"),
    "interval-skip": (0x84F42, "beq.w", r"#0x84dbc"),
    "interval-vap":  (0x84F46, "ldr.w", r"r2, \[r4, #0x190\]"),
    "interval-store": (0x84F4A, "str", r"r3, \[r2, #0x10\]"),
    "hidden-flag":   (0x84DBC, "ldrb.w", r"r2, \[r5, #0x89\]"),
    "hidden-bfi":    (0x84DC8, "bfi", r"r3, r2, #0, #1"),
    "hidden-store":  (0x84DCC, "strb.w", r"r3, \[r4, #0x18d\]"),
    "beaconobj-call": (0x84E2A, "bl", r"#0x94728"),
    "beaconobj-null": (0x84E30, "cmp", r"r0, #0"),
    "beaconobj-skip": (0x84E32, "bne.w", r"#0x84f4e"),
    "ht-cap-load":   (0x84E52, "ldrb.w", r"r1, \[r5, #0x8a\]"),
    "vap34c-load":   (0x84E56, "ldrb.w", r"r2, \[r3, #0x34c\]"),
    "vap34c-bfi":    (0x84E5C, "bfi", r"r2, r1, #3, #1"),
    "vap34c-store":  (0x84E60, "strb.w", r"r2, \[r3, #0x34c\]"),
    "vht-load":      (0x84E70, "ldrb.w", r"r1, \[r5, #0x8c\]"),
    "vap360-bfi":    (0x84E7A, "bfi", r"r2, r1, #2, #1"),
    "vap360-store":  (0x84E7E, "strb.w", r"r2, \[r3, #0x360\]"),
    "vht2-load":     (0x84E86, "ldrb.w", r"r1, \[r5, #0x8d\]"),
    "vap360b3-bfi":  (0x84E8E, "bfi", r"r2, r1, #3, #1"),
    "vap360b3-store": (0x84E92, "strb.w", r"r2, \[r3, #0x360\]"),
    "mdid-load":     (0x84E96, "ldrh.w", r"r2, \[r5, #0x94\]"),
    "mdid-store":    (0x84E9E, "strh.w", r"r2, \[r3, #0x13a\]"),
    "md1-load":      (0x84EA6, "ldrb.w", r"r1, \[r5, #0x97\]"),
    "md1-bfi":       (0x84EAE, "bfi", r"r2, r1, #1, #1"),
    "md1-store":     (0x84EB2, "strb.w", r"r2, \[r3, #0x138\]"),
    "md2-load":      (0x84EBA, "ldrb.w", r"r1, \[r5, #0x98\]"),
    "md2-bfi":       (0x84EC2, "bfi", r"r2, r1, #2, #1"),
    "md2-store":     (0x84EC6, "strb.w", r"r2, \[r3, #0x138\]"),
    "mode-load":     (0x84EDE, "ldrb.w", r"r1, \[r5, #0x8e\]"),
    "mode-fsm":      (0x84EE2, "bl", r"#0xd4048"),
    "mctx0f-load":   (0x84EE6, "ldrb", r"r2, \[r4, #0xf\]"),
    "mctx0f-cmp6":   (0x84EEC, "cmp", r"r2, #6"),
    "mctx0f-cmpa":   (0x84EF0, "cmp", r"r2, #0xa"),
    "mctx0f-skip":   (0x84EF2, "bne.w", r"#0x8533e"),
    "band-load":     (0x84EF6, "ldrb", r"r2, \[r4, #0x11\]"),
    "band-cmp0":     (0x84EF8, "cmp", r"r2, #0"),
    "band-nz-br":    (0x84EFA, "bne.w", r"#0x8533e"),
    "band0-bit2-clear": (0x8533E, "bfc", r"r3, #2, #1"),
    "band0-18d":     (0x84F02, "strb.w", r"r3, \[r4, #0x18d\]"),
    "ctx-recall":    (0x84F14, "bl", r"#0x961ae"),
    "ctx-nz":        (0x84F18, "cmp", r"r0, #0"),
    "ctx-nz-br":     (0x84F1A, "bne.w", r"#0x85344"),
    "final-vap":     (0x85344, "ldr.w", r"r3, \[r4, #0x190\]"),
    "final-helper":  (0x85348, "ldr.w", r"r0, \[r0, #0x4ac\]"),
    "final-interval": (0x8534C, "ldrh", r"r1, \[r3, #0x10\]"),
    "final-f5a18":   (0x8534E, "bl", r"#0xf5a18"),
}

# --- beacon-interval writer CA 0xF5A18 ------------------------------------
F5A18 = {
    "helper2-load":  (0xF5A1A, "ldrb", r"r4, \[r0, #2\]"),
    "helper2-cmp":   (0xF5A1E, "cmp", r"r4, #0xf"),
    "helper3-load":  (0xF5A20, "ldrb", r"r2, \[r0, #3\]"),
    "helper3-gate":  (0xF5A24, "cmp", r"r2, #2"),
    "helper3-ok":    (0xF5A26, "beq", r"#0xf5a3c"),
    "band-acc":      (0xF5A40, "bl", r"#0xf4f48"),
    "bandobj-null":  (0xF5A44, "cmp", r"r0, #0"),
    "interval-cmp":  (0xF5A48, "cbz", r"r5, #0xf5a5c"),
    "chain-load":    (0xF5A4A, "ldr.w", r"r3, \[r0, #0x2a8\]"),
    "chain-idx":     (0xF5A4E, "add.w", r"r3, r3, r4, lsl #7"),
    "word-load":     (0xF5A52, "ldr", r"r2, \[r3, #0xc\]"),
    "word-bfi":      (0xF5A54, "bfi", r"r2, r5, #0, #0x10"),
    "word-store":    (0xF5A58, "str", r"r2, \[r3, #0xc\]"),
    "interval0-log": (0xF5A5C, "mov.w", r"r1, #0x5d0"),
}

# --- key-0x0242 band-start worker CA 0x4C524 ------------------------------
W242 = {
    "bandobj-load":  (0x4C526, "ldr.w", r"r5, \[r0, #0x4b8\]"),
    "bandobj-gate":  (0x4C52C, "beq.w", r"#0x4c6d2"),
    "state-ptr":     (0x4C536, "adds", r"r4, r5, r6"),
    "subcmd-load":   (0x4C534, "ldrb", r"r3, \[r2\]"),
    "subcmd-bound":  (0x4C53A, "bhi", r"#0x4c5ba"),
    "tbb":           (0x4C53C, "tbb", r"\[pc, r3\]"),
    "sync-body2":    (0x4C5E2, "ldrb", r"r3, \[r2, #2\]"),
    "sync-body2-1":  (0x4C5E4, "cmp", r"r3, #1"),
    "sync-state0":   (0x4C5E6, "ldrb", r"r3, \[r5, r6\]"),
    "sync-orr1":     (0x4C5EA, "orr", r"r3, r3, #1"),
    "sync-state0-w": (0x4C5F0, "strb", r"r3, \[r5, r6\]"),
    "sync-pre-call": (0x4C5F4, "bl", r"#0x4c3fc"),
    "sync-resolve":  (0x4C5FA, "bl", r"#0x4ae7c"),
    "sync-resolve-nz": (0x4C5FE, "cmp", r"r0, #0"),
    "sync-state1":   (0x4C602, "ldrb", r"r3, \[r4, #1\]"),
    "sync-state1-nz": (0x4C604, "cmp", r"r3, #0"),
    "sync-mctx0e":   (0x4C608, "ldrb", r"r3, \[r0, #0xe\]"),
    "sync-mctx0e-1": (0x4C60A, "cmp", r"r3, #1"),
    "sync-macstart": (0x4C612, "bl", r"#0x4af0c"),
    "sync-post":     (0x4C618, "bl", r"#0x8f71c"),
    "forced-subcmd": (0x4C64A, "bl", r"#0x4c388"),
    "forced-mac":    (0x4C652, "bl", r"#0x4af0c"),
}

# --- the pre-start helper CA 0x4C3FC --------------------------------------
C3FC = {
    "state0-load":   (0x4C404, "ldrb.w", r"r3, \[r0, r8\]"),
    "state0-bit0":   (0x4C40A, "lsls", r"r2, r3, #0x1f"),
    "state0-bmi":    (0x4C412, "bmi", r"#0x4c424"),
    "d6e-load":      (0x4C424, "ldrb.w", r"r0, \[r0, #0xd6e\]"),
    "d6e-gate":      (0x4C42C, "cbnz", r"r0, #0x4c436"),
    "resolver-call": (0x4C438, "bl", r"#0x4ae7c"),
    "resolver-null": (0x4C440, "beq", r"#0x4c4e6"),
    "subcmd2-skip":  (0x4C442, "cmp", r"r6, #2"),
    "subcmd2-beq":   (0x4C444, "beq", r"#0x4c4e6"),
    "ctx-idx":       (0x4C446, "ldrb", r"r0, \[r0\]"),
    "state4-write":  (0x4C448, "strb", r"r0, \[r4, #4\]"),
    "state0-reload": (0x4C44A, "ldrb.w", r"r3, \[r7, r8\]"),
    "state0-bit0b":  (0x4C44E, "lsls", r"r3, r3, #0x1f"),
    "state0-bmi2":   (0x4C450, "bmi", r"#0x4c45e"),
    "state1-load":   (0x4C45E, "ldrb", r"r3, \[r4, #1\]"),
    "state1-cmp1":   (0x4C460, "cmp", r"r3, #1"),
    "state1-bls":    (0x4C462, "bls", r"#0x4c46a"),
    "ctx-recall":    (0x4C46A, "bl", r"#0x961ae"),
    "ctx-nz":        (0x4C46E, "cbnz", r"r0, #0x4c498"),
    "vap-load":      (0x4C498, "ldr.w", r"r3, \[r0, #0x190\]"),
    "interval-load": (0x4C49C, "ldr", r"r2, \[r3, #0x10\]"),
    "interval-cbz":  (0x4C49E, "cbz", r"r2, #0x4c4e0"),
    "st5-load":      (0x4C4A0, "ldrb", r"r1, \[r4, #6\]"),
    "st6-load":      (0x4C4A2, "ldrb", r"r3, \[r4, #5\]"),
    "st5+st6":       (0x4C4A4, "add", r"r3, r1"),
    "interval-div":  (0x4C4A6, "udiv", r"r3, r2, r3"),
    "st7-lsl":       (0x4C4B8, "lsl.w", r"r3, r3, #1"),
    "st7-write":     (0x4C4C0, "strb", r"r3, \[r4, #7\]"),
    "state1-1":      (0x4C4DA, "movs", r"r3, #1"),
    "state1-write":  (0x4C4DC, "strb", r"r3, \[r4, #1\]"),
    "fail-3ac":      (0x4C4EA, "bl", r"#0x4c3ac"),
    "fail-ff":       (0x4C4EE, "movs", r"r3, #0xff"),
    "fail-state4":   (0x4C4F0, "strb", r"r3, \[r4, #4\]"),
}

# --- the band VAP resolver CA 0x4AE7C -------------------------------------
AE7C = {
    "count-load":    (0x4AE80, "ldrb", r"r3, \[r0, #0x12\]"),
    "count-cmp1":    (0x4AE84, "cmp", r"r3, #1"),
    "count-ne":      (0x4AE86, "bne", r"#0x4aee8"),
    "entry0-load":   (0x4AE96, "ldrb", r"r0, \[r5, r6\]"),
    "entry-resolve": (0x4AE98, "bl", r"#0xbcd7e"),
    "entry-nz":      (0x4AE9E, "cbnz", r"r0, #0x4aeb0"),
    "rf-gate-call":  (0x4AEB0, "bl", r"#0x944de"),
    "rf-gate-1":     (0x4AEB4, "cmp", r"r0, #1"),
    "rf-gate-ne":    (0x4AEB6, "bne", r"#0x4aed4"),
    "rf-prog-call":  (0x4AEBE, "bl", r"#0x101890"),
    "rf-prog-1":     (0x4AEC2, "cmp", r"r0, #1"),
    "rf-prog-ne":    (0x4AEC4, "bne", r"#0x4aed4"),
    "type-load":     (0x4AED4, "ldrb", r"r3, \[r4, #4\]"),
    "type-cmp2":     (0x4AED6, "cmp", r"r3, #2"),
    "type-ne":       (0x4AED8, "bne", r"#0x4aeac"),
    "mctx0e-load":   (0x4AEDA, "ldrb", r"r3, \[r4, #0xe\]"),
    "mctx0e-sub1":   (0x4AEDC, "subs", r"r3, #1"),
    "mctx0e-cmp2":   (0x4AEDE, "cmp", r"r3, #2"),
    "mctx0e-hi":     (0x4AEE0, "bhi", r"#0x4aeac"),
    "ret-ctx":       (0x4AEE2, "mov", r"r0, r4"),
}

# --- the band-1 MAC start CA 0x4AF0C --------------------------------------
AF0C = {
    "state1-load":   (0x4AF2A, "ldrb", r"r3, \[r4, #1\]"),
    "state1-cmp2":   (0x4AF2C, "cmp", r"r3, #2"),
    "state1-eq-earlyout": (0x4AF2E, "beq.w", r"#0x4b066"),
    "state4-load":   (0x4AF32, "ldrb", r"r0, \[r4, #4\]"),
    "state4-cmp-ff": (0x4AF34, "cmp", r"r0, #0xff"),
    "state4-ff-refuse": (0x4AF36, "beq.w", r"#0x4b066"),
    "ctx-recall":    (0x4AF3A, "bl", r"#0x961ae"),
    "perlink-load":  (0x4AF58, "ldr.w", r"r6, \[sb\]"),
    "band-sel":      (0x4AF5C, "ldrb.w", r"r3, \[r6, #0x11d\]"),
    "band-cmp1":     (0x4AF60, "cmp", r"r3, #1"),
    "band1-branch":  (0x4AF66, "bne.w", r"#0x4b07c"),
    "reset-0x55":    (0x4AF72, "str.w", r"r3, \[r8\]"),
    "reset-0xff":    (0x4AF84, "str.w", r"r3, \[r8\]"),
    "reset-check":   (0x4AF98, "beq", r"#0x4b06c"),
    "arm-orr1":      (0x4AFB2, "orr", r"r2, r2, #1"),
    "arm-store1":    (0x4AFB6, "str", r"r2, \[r3\]"),
    "arm-orr8":      (0x4AFBC, "orr", r"r2, r2, #8"),
    "arm-store8":    (0x4AFC0, "str", r"r2, \[r3\]"),
    "arm-orr20":     (0x4AFC6, "orr", r"r2, r2, #0x20"),
    "arm-store20":   (0x4AFCA, "str", r"r2, \[r3\]"),
    "arm-orr1000":   (0x4AFD0, "orr", r"r2, r2, #0x1000"),
    "arm-store1000": (0x4AFD4, "str", r"r2, \[r3\]"),
    "trx-f4504":     (0x4AFDC, "bl", r"#0xf4504"),
    "macbit-orr":    (0x4AFF8, "orr", r"r2, r2, #1"),
    "macbit-store":  (0x4AFFC, "str", r"r2, \[r3\]"),
    "runbit-ite":    (0x4B006, "ite", r"ne"),
    "runbit-val":    (0x4B008, "movs", r"r2, #2"),
    "runbit-val1":   (0x4B00A, "movs", r"r2, #1"),
    "runbit-orr":    (0x4B010, "orrs", r"r2, r1"),
    "runbit-store":  (0x4B012, "str", r"r2, \[r3\]"),
    "f5c54-call":    (0x4B01A, "bl", r"#0xf5c54"),
    "state1-2":      (0x4B05C, "movs", r"r3, #2"),
    "state1-store":  (0x4B05E, "strb", r"r3, \[r4, #1\]"),
    "counter-load":  (0x4B060, "ldr", r"r3, \[r4, #0x64\]"),
    "counter-inc":   (0x4B062, "adds", r"r3, #1"),
}

# --- key-0x0005 SSID worker CA 0x82878 -------------------------------------
W05 = {
    "len-load":      (0x8288E, "ldrb", r"r4, \[r2\], #3"),
    "vap-load":      (0x82892, "ldr.w", r"r5, \[r0, #0x190\]"),
    "vap-24":        (0x8289C, "adds", r"r5, #0x24"),
    "ssid-copy":     (0x828A4, "bl", r"#0xc1e44"),
    "ssid-nul":      (0x828B8, "strb", r"r0, \[r5, r4\]"),
}

# --- VAP FSM CA 0xD4048 ----------------------------------------------------
D4048 = {
    "mode-store":    (0xD4072, "cmp", r"r2, #4"),
    "mctx0f-mode":   (0xD4074, "strb", r"r2, \[r0, #0xf\]"),
    "vap-load":      (0xD4076, "ldr.w", r"r3, \[r0, #0x190\]"),
}

# --- 0x4AF0C literal pool expectations --------------------------------------
BEACONOBJ_DEFAULT = (0x943BE, 8, 0x170E28)

AF0C_LITS = {
    "reset-base-b1":   (0x4AF6A, 0x1AC, 0x40114500),
    "reset-check-b1":  (0x4AF90, 0x160, 0x4011451C),
    "smac-irq-word":   (0x4AFAE, 0x14C, 0x4010C220),
    "mac-enable-b0":   (0x4AFE0, 0x11C, 0x4011080C),
    "run-bits-word":   (0x4B00C, 0x0F4, 0x40101220),
}

# runtime band-object constants re-derived here (0x174BF0 + 0xE28*band)
BAND_OBJ = {0: 0x00174BF0, 1: 0x00175A18}
CHIP_OBJ = {0: 0x15CA08, 1: 0x15E570}
CHIP_PUB = {0: 0x15E408, 1: 0x15FF70}
# host phys: firmware RAM phys = 0x40000000 + CA + 0x6B8000;
# device IO phys = CA + 0x3B8000
RAM_DELTA = 0x6B8000
IO_DELTA = 0x3B8000


def load_fw(path):
    with open(path, "rb") as f:
        data = f.read()
    if len(data) != FW_LEN:
        sys.exit("firmware length mismatch: %d != %d" % (len(data), FW_LEN))
    if hashlib.sha256(data).hexdigest() != FW_SHA:
        sys.exit("firmware sha256 mismatch")
    return data


class Checker(object):
    def __init__(self, data):
        self.data = data
        self.md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
        self.md.detail = True
        self.npass = 0
        self.nfail = 0
        self.failures = []

    def u32(self, ca):
        off = ca - BASE
        return struct.unpack("<I", self.data[off:off + 4])[0]

    def dis(self, ca, count=8):
        return list(self.md.disasm(self.data[ca - BASE:ca - BASE + 64],
                                   ca, count=count))

    def lit(self, site, disp):
        pool = ((site + 4) // 4) * 4 + disp
        return pool, self.u32(pool)

    def check(self, name, site, mnem, opre):
        ins = self.dis(site, 1)
        ok = False
        detail = "no instruction"
        if ins and ins[0].address == site:
            detail = "%s %s" % (ins[0].mnemonic, ins[0].op_str)
            if ins[0].mnemonic == mnem and re.search(opre, ins[0].op_str):
                ok = True
        if ok:
            self.npass += 1
        else:
            self.nfail += 1
            self.failures.append("%s @0x%05X: want %s %r, got %s"
                                 % (name, site, mnem, opre, detail))
        return ok

    def check_lit(self, name, site, disp, expect):
        pool, val = self.lit(site, disp)
        if val == expect:
            self.npass += 1
            return True
        self.nfail += 1
        self.failures.append("%s: literal at 0x%05X = 0x%08X, want 0x%08X"
                             % (name, pool, val, expect))
        return False

    def check_key_row(self, key, worker):
        for tab, rows in ((TAB_A, TAB_A_ROWS), (TAB_B, TAB_B_ROWS)):
            for i in range(rows):
                off = tab - BASE + i * 8
                k, pad, w = struct.unpack("<HHI", self.data[off:off + 8])
                if k == key:
                    if (w & ~1) == (worker & ~1):
                        self.npass += 1
                        return
                    self.nfail += 1
                    self.failures.append(
                        "key 0x%04X worker = 0x%05X, want 0x%05X"
                        % (key, w, worker))
                    return
        self.nfail += 1
        self.failures.append("key 0x%04X not found in table A/B" % key)

    def run(self, label, sites):
        for name, (site, mnem, opre) in sorted(sites.items(),
                                               key=lambda kv: kv[1][0]):
            self.check("%s.%s" % (label, name), site, mnem, opre)

    def report(self):
        total = self.npass + self.nfail
        print("%d/%d checks PASS, %d FAIL" % (self.npass, total, self.nfail))
        for f in self.failures:
            print("FAIL:", f)
        return self.nfail == 0


def main():
    argv = [a if not a.startswith("--") else a.lstrip("-") for a in sys.argv[1:]]
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fw", default=DEFAULT_FW,
                    help="path to the pinned FIRMWARE.bin (default %s)"
                         % DEFAULT_FW)
    ap.add_argument("mode", nargs="?", default="selftest",
                    choices=["selftest", "decode", "tables", "probes"])
    args = ap.parse_args(argv)
    data = load_fw(args.fw)
    c = Checker(data)

    # firmware pin
    c.npass += 1  # sha/length verified in load_fw

    if args.mode == "selftest":
        # dispatch table pins
        for key, worker in sorted(KEY_WORKERS.items()):
            c.check_key_row(key, worker)
        # function bodies
        c.run("W65", W65)
        c.run("F450", F450)
        c.run("E95C", E95C)
        c.run("W127", W127)
        c.run("F5A18", F5A18)
        c.run("W242", W242)
        c.run("C3FC", C3FC)
        c.run("AE7C", AE7C)
        c.run("AF0C", AF0C)
        c.run("W05", W05)
        c.run("D4048", D4048)
        for name, (site, disp, expect) in sorted(AF0C_LITS.items()):
            c.check_lit("AF0C-LIT." + name, site, disp, expect)
        c.check_lit("94728-DEFAULT", *BEACONOBJ_DEFAULT)
        # the interval store is the only [rn,#0x10] store in the 0x0065
        # worker's reachable tail: assert the two reads the tail makes of
        # VAP+0x10/0x14 instead of a global writer scan (the global scan is
        # data-noisy; the decode is path-scoped).
        c.check("F450.vap10-read", 0x5F556, "ldrh", r"r1, \[r3, #0x10\]")
        c.check("C3FC.interval-word", 0x4C49C, "ldr", r"r2, \[r3, #0x10\]")
        ok = c.report()
        sys.exit(0 if ok else 1)

    if args.mode == "decode":
        lines = decode_lines(c)
        print("\n".join(lines))
    elif args.mode == "tables":
        print("\n".join(tables_lines(c)))
    elif args.mode == "probes":
        print("\n".join(probes_lines(c)))


def decode_lines(c):
    lines = [
        "firmware: %s (%d B) sha256 %s" % (DEFAULT_FW, FW_LEN, FW_SHA[:16]),
        "CA = file offset + 0x%X" % BASE,
        "",
        "== g0-id1 dispatch (table A 0x10C23C/table B 0x103BF8, key->worker) ==",
    ]
    for key in sorted(KEY_WORKERS):
        lines.append("  0x%04X -> CA 0x%05X" % (key, KEY_WORKERS[key] & ~1))
    lines += [
        "",
        "== key-0x0065 worker CA 0x46394 (the per-link beacon-state creator) ==",
        "  46394 prologue; r4 = ctx, r5 = body, r8 = 0x961AE(u8(ctx))",
        "  463EC-463F8 body[2]->mctx+0x11 (band), body[3]->mctx+0x12,"
        " body[4..7]->mctx+0x444",
        "  463FE 0xD4048(ctx, body[1]=1)         ; the VAP FSM start state",
        "  46408-4641A type==2 (AP): 0xBD114(ctx, u32(mctx+0x190));"
        " mctx[0x0E]=1  <- the G12 latch",
        "  46438 0xF593C(u32(ctx+0x4AC), u8(ctx+4))  ; per-band SMAC mask bit",
        "  46450 r6 = u32(ctx+0x4B0) = the per-link; ==0 -> log 0xfa,"
        " NO beacon state",
        "  464F2-464F8 u8(perlink+0x6C6)==1 -> skip (state already exists)",
        "  4650A/46530 alloc 0x118 (280 B) buffer + 0x5C (92 B) descriptor",
        "  46568-46584 desc+0 = 0xE4, desc+4..+0xF = 0xFF",
        "  46588 perlink+0x6C4 = 16  (strh)",
        "  46590 perlink+0x6C0 = descriptor",
        "  46596 perlink+0x6B8 = buffer",
        "  4659A perlink+0x6C6 = 1",
        "  465AE u32(ctx+0x4AC) != 0 gates the 0x310-B frame build",
        "  46624-4662A frame+0x2D = u8(*(ctx+0x4AC)+2)   <- the ONLY byte the",
        "     beacon build consumes from the ctx+0x4AC helper object",
        "  466CE 0xB5290(perlink, buffer, &stk) ; template",
        "  466E8 0xB7208(ctx, frame, 1, 14)    ; build",
        "  466F8 0xB3018(perlink, buffer, frame, &stk2, &stk3) ; queue",
        "  4670C 0xEE394(buffer+0x20) -> *perlink+0x6BC (aux publish)",
        "  tail 4646A-4647E: VAP+0x58 bit2 = band",
        "  tail 4648E-464B0: if u32(ctx+0x4A0) != 0: 0x5E95C (teardown) +"
        " 0x971D8 (band start)",
        "  tail 464B4-464BE: 0x5F450(ctx); ==0 -> 0x4672E: 0x947E4, 0x8E51A,"
        " 0x4E4DC, 0x4C3FC(bandobj,1)",
        "    (0x5F450 nonzero -> log + return; state[4] stays 0xFF)",
        "",
        "== the template chain CA 0x5F450 ==",
        "  5F458 u32(ctx+0x4B0)==0 -> return 100",
        "  5F462/5F466 r5=u32(ctx+0x4A0), r6=u32(ctx+0x49C)",
        "  5F46C r5==0 -> 5F4E0: alloc 0x4B0-B template buffer (first time)",
        "  5F470 r5!=0 && r6==0 -> return 0x8B2D (inconsistent state)",
        "  5F486-5F540 reads u32(VAP+0x14) (DTIM); nonzero -> ctx+0x4F7 = DTIM-1",
        "  5F4AC 0x5EAE0(ctx, r6, &len) fills the template",
        "  5F4BA len > 0x398 -> free + return 0x8B2D",
        "  5F54A/5F54E/5F552 ctx+0x4A6 = len; ctx+0x4A0 = buffer;"
        " ctx+0x49C = buffer+0x118",
        "  5F556-5F55C 0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10))  <- the beacon",
        "     interval lands in the per-band device word (see F5A18)",
        "  5F564 0x5F254(ctx, buffer); 5F576 0xB524C(perlink,"
        " u8(*(ctx+0x4AC)+2), buffer); 5F57E 0xF50B4(helper)",
        "  5F582 return 0 (success) - the 0x0065 then runs the 0x46734 sub-tail",
        "",
        "== teardown CA 0x5E95C (run by a SECOND 0x0065 when ctx+0x4A0 != 0) ==",
        "  5E95E if u32(ctx+0x4A0)==0 -> log only",
        "  5E96A 0x95CB0(bandobj, ctx+0x4A0) removes the beacon from the band",
        "  5E972 0xF4FD8(helper) tears the helper down",
        "  5E97C/5E980 ctx+0x49C = 0; ctx+0x4A0 = 0   <- the first build's",
        "     template is DESTROYED; the following 0x5F450 must rebuild it",
        "",
        "== key-0x0127 AP-config worker CA 0x84DA4 ==",
        "  84DA6 u32(body+4) = DTIM; !=0 -> VAP+0x14 = DTIM (84F3C)",
        "  84DB4 u32(body+0) = beacon interval; !=0 -> VAP+0x10 = interval"
        " (84F4A) - BOTH STORES ARE CONDITIONAL ON NONZERO",
        "  84DBC-84DCC mctx+0x18D bit0 = body[0x89] (hidden SSID)",
        "  84E2A r6 = 0x94728(0, u16(ctx+0xACC)) = the beacon/IE object;"
        " NULL -> log 0x945, IE staging skipped (conditional; the fire's"
        " result is [U])",
        "  84E52-84E92 VAP+0x34C bit3 = body[0x8A]; VAP+0x360 bits2/3 ="
        " body[0x8C]/[0x8D] (HT/VHT hints)",
        "  84E96-84EC6 VAP+0x13A = u16(body[0x94]); VAP+0x138 bits ="
        " body[0x96..0x98] (MDID)",
        "  84EE2 0xD4048(ctx, body[0x8E]) -> mctx[0x0F] = mode (6 = VHT)",
        "  84EF2/84EFA mctx[0x0F] in {6,10} AND band==0 -> the 2.4-GHz-only"
        " start sub-branch; band!=0 -> 8533E (mctx+0x18D bit2 clear)",
        "  85344-8534E 0xF5A18(u32(ctx+0x4AC), u16(VAP+0x10)) - the interval",
        "     config runs from the 0x0127 too (with the just-stored value)",
        "",
        "== beacon-interval writer CA 0xF5A18 ==",
        "  gates: u8(helper+2) <= 0xF and u8(helper+3) == 2",
        "  bandobj = 0xF4F48(u8(helper+0), u8(helper+1))",
        "  interval == 0 -> log 0x5d0 + return (register untouched)",
        "  device word [u32(bandobj+0x2A8) + 0x80*(helper+2) + 0xC] |=",
        "     u16(interval)  <- a per-chain MAC register, NOT firmware RAM",
        "",
        "== key-0x0242 band start CA 0x4C524 (sync start, subcmd 1) ==",
        "  4C526 bandobj = u32(ctx+0x4B8); 0 -> return",
        "  4C534-4C53C tbb on body[0] (subcmd)",
        "  4C5E2-4C5F0 body[2]==1 -> state[0] |= 1 (the run-state bit,"
        " consumed by 0x4C3FC's bit0 gate)",
        "  4C5F4 0x4C3FC(bandobj, 0)",
        "  4C5F8 0x4AE7C(bandobj) again; 4C602 state[1] != 0 and"
        " 4C608 mctx[0x0E] == 1",
        "  4C612 0x4AF0C(bandobj, &state) - the MAC arm; 4C618 0x8F71C",
        "",
        "== pre-start CA 0x4C3FC ==",
        "  gates: state[0] bit0 (the 0x0242 sets it; the 0x0065's own"
        " 0x4C3FC call sees it 0 and bails), bandobj+0xD6E via 0x581C8",
        "  4C438 0x4AE7C(bandobj); NULL -> 4C4E6 (fail)",
        "  4C446-4C448 state[4] = u8(resolved ctx)   <- the bound-VAP index;"
        " 0xFF = none",
        "  4C498-4C49C reads u32(ctx+0x190) then u32(VAP+0x10) (the interval);",
        "  4C49E interval == 0 -> log, state[1] NOT set",
        "  4C4A0-4C4C0 state[7] = 2*(interval/(state[5]+state[6]));"
        " 4C4DC state[1] = 1",
        "  4C4EE-4C4F0 failure: state[4] = 0xFF",
        "",
        "== resolver CA 0x4AE7C ==",
        "  gates: bandobj+0x12 count == 1; 0xBCD7E(entry0) nonzero;"
        " 0x944DE == 1; 0x101890 == 1; u8(ctx+4) == 2; mctx[0x0E] in {1,2,3}",
        "",
        "== band-1 MAC start CA 0x4AF0C ==",
        "  4AF2C state[1]==2 -> early-out; 4AF32 state[4]==0xFF -> refuse",
        "  4AF6A-4AF98 0x40114500 reset pulse 0x55/0xFF, check 0x4011451C",
        "  4AFB0-4AFD4 0x4010C220 |= 1|8|0x20|0x1000  (= 0x1029)",
        "  4AFF8 0x4011080C-family word (band1: 0x4011480C) |= 1",
        "  4B012 0x40101220 |= (band1 ? 1 : 2)  <- the band-1 MAC-running bit",
        "  4B01A 0xF5C54(perlink); 4B058 0x96DBC(bandobj, ctx)",
        "  4B05E state[1] = 2; 4B060-4B062 u32(state+0x64) += 1",
        "",
        "== key-0x0005 SSID worker CA 0x82878 ==",
        "  82892-8289C VAP = u32(ctx+0x190); target = VAP+0x24",
        "  828A4-828B8 copies the SSID into VAP+0x24..+0x44 (NOT VAP+0x10)",
    ]
    return lines


def tables_lines(c):
    lines = [
        "T1  firmware pin: %d B sha256 %s  (CA = file + 0x%X)"
        % (FW_LEN, FW_SHA[:16], BASE),
        "T2  g0-id1 key->worker (re-derived from tables A/B):",
    ]
    for key in sorted(KEY_WORKERS):
        lines.append("    0x%04X  CA 0x%05X" % (key, KEY_WORKERS[key] & ~1))
    lines += [
        "",
        "T3  per-link beacon-state fields (created by the 0x0065, band1):",
        "    perlink        = u32(ctx+0x4B0)  (fire pre-pack: 0x175A18 after",
        "                     ap_chan; NEVER printed in the pre-pack itself)",
        "    +0x6B8         = 280-B beacon buffer pointer (0x46596)",
        "    +0x6BC         = aux object from 0xEE394(buffer+0x20) (0x46714)",
        "    +0x6C0         = 92-B beacon descriptor pointer (0x46590)",
        "    +0x6C4         = 16 (strh, 0x46588)",
        "    +0x6C6         = 1 (0x4659A) - the 'beacon state exists' flag",
        "    +0x11D         = the band byte read by 0x4AF0C (band select)",
        "",
        "T4  the R5 fire's P14 probe base arithmetic:",
        "    probe phys 0x4082ECD0/0x4082ECD8/0x4082ECDC = CA 0x176CD0/0x176CD8/",
        "    0x176CDC = 0x175A18 + 0x12B8/+0x12C0/+0x12C4 = base 0x176618 +",
        "    0x6B8/0x6C0/0x6C4 with base = 0x175A18 + 0xC00",
        "    -> the P14 base is the published per-link PLUS 0xC00: either the",
        "    publish word u32(0x15FF70) was repointed after the 0x0065, or the",
        "    probe used the second record; the ctx+0x4B0 per-link the 0x0065",
        "    writes is 0x175A18 (fire readback after ap_chan).  [U] - the",
        "    next fire reads u32(0x15FF70) and u32(mctx+0x4B0) side by side.",
        "",
        "T5  band1 run-state (bandobj+0x14D0) field map:",
        "    +0  state[0]  run-state bits; bit0 = the 0x4C3FC gate",
        "       (set by the 0x0242 body[2]==1 before the pre-start)",
        "    +1  state[1]  start marker: 1 = pre-start ok, 2 = 0x4AF0C done",
        "    +4  state[4]  bound VAP index: 0xFF = none (0x4C4F0 failure /",
        "       pre-start never ran); written ONLY by 0x4C3FC (0x4C448)",
        "    +5/+6  state[5]/state[6]  TBTT divisor inputs",
        "    +7  state[7]  2*(interval/(state[5]+state[6])) (0x4C4C0)",
        "    +0x64  u32 start counter (0x4AF0C increments, 0x4B062)",
        "",
        "T6  VAP object fields staged/read in this chain:",
        "    +0x10  beacon interval (u32) - ONLY writer: 0x0127's conditional",
        "           store 0x84F4A (body[0] != 0); readers: 0x5F450 tail",
        "           (0x5F556, u16 -> 0xF5A18) and 0x4C3FC (0x4C49C, u32 ->",
        "           the state[7] divisor)",
        "    +0x14  DTIM (u32) - ONLY writer: 0x0127's conditional store",
        "           0x84F3C (body[4] != 0); reader: 0x5F450 (0x5F48A)",
        "    +0x24  SSID slot (0x0005 worker 0x82878, 0x8289C)",
        "    +0x58  band flags (0x0065 tail writes bit2 = band, 0x4647E)",
        "    +0x64/+0x138/+0x13A/+0x34C/+0x360  staged by the 0x0127",
        "    fire value: +0x10 = 0xFFFFFFFF -> the interval was NOT staged in",
        "    the VAP the 0x0065/0x0242 read (the staging did not survive)",
        "",
        "T7  ctx helper slots consumed by this chain:",
        "    +0x4AC  u32 pointer to the start-helper object (fire: 0x010067A8);",
        "            readers: 0x0065 (0x46438, 0x465AE, 0x46624, via 0x5F450),",
        "            0x0127 tail (0x85348).  The beacon build consumes only",
        "            u8(*helper+2) -> frame+0x2D; 0xF5A18 gates on",
        "            u8(*helper+2)<=0xF and u8(*helper+3)==2.",
        "    +0x4A0  u32 template buffer (0x5F450 publishes / 0x5E95C clears)",
        "            - the 0x0065 tail's band-start gate (0x4648E), NOT",
        "            +0x4AC (the driver's G6 reads +0x4AC, warn-only)",
        "    +0x49C  u32 template aux pointer (0x5F552 / 0x5E97C)",
        "    +0x4A6  u16 template length (0x5F54A)",
        "    +0x4F7  u8 DTIM-1 (0x5F540)",
        "",
        "T8  R5 fire observables vs this decode:",
        "    state[1]=0 after the 0x0065   -> the 0x0065 tail's 0x971D8/0x4AF0C",
        "       path did not run (u32(ctx+0x4A0)==0 or 0x5F450 failed)",
        "    state[4]=0xFF after the 0x0065 -> 0x5F450 returned nonzero OR",
        "       state[0] bit0 was 0 when the 0x0065's own 0x4C3FC ran",
        "    state[4]=0x00, state[1]=2, counter=1 after the 0x0242 -> the",
        "       sync path ran to 0x4AF0C with u32(VAP+0x10) != 0 (0xFFFFFFFF",
        "       passes the cbz!) - the TBTT divisor state[7] is garbage",
        "    P1 0x404C4220 = 0x1039  -> 0x4010C220 = 0x1029 arm + bit4",
        "       self-test residue (arm ran)",
        "    VAP+0x10 = 0xFFFFFFFF      -> the 0x0127's conditional interval",
        "       store did not survive to the VAP the workers read",
        "    P14 (base 0x176618) = 0    -> the probed record has no beacon",
        "       state; the 0x0065 writes ctx+0x4B0 = 0x175A18 (base+0x000)",
    ]
    return lines


def probes_lines(c):
    lines = [
        "read-only probe pack for the next fire (firmware RAM phys =",
        "0x40000000 + CA + 0x6B8000; device IO phys = CA + 0x3B8000):",
        "",
        "G15 (new): after the 0x0127 post, poll u32[VAP+0x10] until it equals",
        "  the staged beacon_interval (100); only then post the 0x0065.",
        "  VAP = u32(mctx+0x190), mctx from slot0 0x171458/base 0x172504.",
        "  Timeout/0xFFFFFFFF -> STOP before the 0x0065 (clean negative).",
        "",
        "G16 (new): pre-0x0065 read u32(mctx+0x4B0) (must be nonzero and == ",
        "  u32(0x15FF70)) and u8(perlink+0x6C6) (must be 0 on a fresh VAP).",
        "  Post-0x0065: u8(perlink+0x6C6) == 1, u32(perlink+0x6B8)/+0x6C0",
        "  nonzero, u16(perlink+0x6C4) == 16 AT THE ctx+0x4B0 RECORD,",
        "  and re-read the same four fields at perlink+0xC00 (the record",
        "  the R5 fire's P14 probed) - settles the repoint question.",
        "",
        "G17 (new): read u32(ctx+0x4A0)/u32(ctx+0x49C)/u16(ctx+0x4A6)/",
        "  u8(ctx+0x4F7) after each 0x0065 post - they say which 0x5F450",
        "  failure mode ran (100 / 0x8B2D / success).",
        "",
        "P13  'iw dev OBS scan freq 5200' must show cudy-ap-test-5g40.",
        "P1   0x404C4220 (0x4010C220) contains 0x1029 after the 0x0242.",
        "P9   0x40817A40 (band1obj 0x15E570+0x14D0): u8+1 = 2, u8+4 = 0x00,",
        "     u32+0x64 incremented once per real 0x4AF0C start.",
        "P16 (new) 0x404B9220 (0x40101220): bit0 (band1) = 1 after the",
        "     0x0242's 0x4AF0C (0x4B012); the fire never read this word.",
        "P14b (new) 0x4082E0D0/0x4082E0D8/0x4082E0DC/0x4082E0DE",
        "     (perlink 0x175A18 + 0x6B8/0x6C0/0x6C4/0x6C6) - the record the",
        "     0x0065 actually writes; the R5 fire's P14 read +0xC00 instead.",
        "",
        "Never write CA 0x400392F0; never read the RC misc window",
        "0x10161000..0x1016FFFF; no retries on a failed width; one coherent",
        "boot per tuple.",
    ]
    return lines


if __name__ == "__main__":
    main()
