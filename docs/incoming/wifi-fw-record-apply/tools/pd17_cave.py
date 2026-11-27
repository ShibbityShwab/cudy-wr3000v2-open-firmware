#!/usr/bin/env python3
"""pd17_cave.py - assemble/verify the PD17 arm-gated restore cave (host-only).

PD17 = PD4 + (S1) the key-0x0000 set_mac worker's record-apply call site
CA 0x84164 -> bl CA 0x1083A0, and (S2) the cave at CA 0x1083A0.. the PD4 zero
static-data gap.  Armed (arm cell CA 0x1083E0 == 0x5A) the cave calls the
vendor apply CA 0xF4744 and then restores u8[perlink+1] from the host-written
saved byte (CA 0x1083E1) - the byte the record route's host role write leaves
at 1 and the beacon build reads.  Unarmed the cave is behaviour-identical:
call CA 0xF4744 with the same arguments and return to CA 0x84168.
"""
from __future__ import annotations
import hashlib, struct, sys

CAVE_CA = 0x1083A0
SITE_CA = 0x84164
APPLY_CA = 0xF4744
RET_CA = 0x84168
ARM_CA = CAVE_CA + 0x40      # 0x1083E0 (u32-aligned cell)
SAVED_CA = CAVE_CA + 0x44    # 0x1083E4 (u32-aligned cell)
ARM_MAGIC = 0x5A

def thumb_bl(addr, target):
    off = target - ((addr + 4) & ~3)
    if off & 1 or not (-0x1000000 <= off < 0x1000000):
        raise ValueError(off)
    S = (off >> 24) & 1
    I1 = (off >> 23) & 1
    I2 = (off >> 22) & 1
    imm10 = (off >> 12) & 0x3FF
    imm11 = (off >> 1) & 0x7FF
    J1 = 1 ^ (I1 ^ S)
    J2 = 1 ^ (I2 ^ S)
    hw1 = 0xF000 | (S << 10) | imm10
    hw2 = 0xD000 | (J1 << 13) | (J2 << 11) | imm11
    return struct.pack('<HH', hw1, hw2)

def cave_bytes():
    b = b''
    b += struct.pack('<H', 0xB510)              # push {r4, lr}
    b += struct.pack('<H', 0x462C)              # mov r4, r5
    b += thumb_bl(CAVE_CA + 4, APPLY_CA)        # bl 0xF4744
    b += struct.pack('<H', 0x4A04)              # ldr r2, [pc, #0x10]
    b += struct.pack('<H', 0x7812)              # ldrb r2, [r2]
    b += struct.pack('<H', 0x2A5A)              # cmp r2, #0x5a
    b += struct.pack('<H', 0xD104)              # bne +4 -> pop
    b += struct.pack('<HH', 0xF8D4, 0x04B0)     # ldr.w r0, [r4, #0x4b0]
    b += struct.pack('<H', 0x4902)              # ldr r1, [pc, #8]
    b += struct.pack('<H', 0x7809)              # ldrb r1, [r1]
    b += struct.pack('<H', 0x7041)              # strb r1, [r0, #1]
    b += struct.pack('<H', 0xBD10)              # pop {r4, pc}
    b += struct.pack('<I', ARM_CA)              # literal: arm cell CA
    b += struct.pack('<I', SAVED_CA)            # literal: saved-role cell CA
    return b

def sha16(b):
    return hashlib.sha256(b).hexdigest()[:16]

def decode():
    from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
    out = []
    for ins in md.disasm(cave_bytes(), CAVE_CA):
        out.append((ins.address, ins.mnemonic, ins.op_str))
    return out

if __name__ == '__main__':
    cav = cave_bytes()
    print(f"cave CA 0x{CAVE_CA:06x} len {len(cav)} file 0x{CAVE_CA-0x40000:06x}")
    print(f"site CA 0x{SITE_CA:06x} patched bl: {thumb_bl(SITE_CA, CAVE_CA).hex()}")
    print(f"arm cell CA 0x{ARM_CA:06x} = host phys 0x{ARM_CA+0x406B8000:08x}")
    print(f"saved cell CA 0x{SAVED_CA:06x} = host phys 0x{SAVED_CA+0x406B8000:08x}")
    print("cave hex:", cav.hex())
    print("cave sha16:", sha16(cav))
    print("source sha16 (zeros):", sha16(b'\x00'*len(cav)))
    print("decode:")
    for a, m, o in decode():
        print(f"  {a:08x}: {m:<8} {o}")
