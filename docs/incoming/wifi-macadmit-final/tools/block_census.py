#!/usr/bin/env python3
"""Census: every site that loads u32[ctx+0x2A0] (the per-band device block base,
0x40042000 band0 / 0x40062000 band1), then report the stores made through it.

Read-only static analysis of the pinned FIRMWARE.bin (CA = file offset + 0x40000).
Prints addresses/mnemonics only; stores no vendor byte.
"""
import sys
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
CA_BASE = 0x40000
data = open(FW, "rb").read()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
md.detail = True

insns = []
for off in range(0, len(data) - 4, 2):
    for i in md.disasm(data[off:off+4], off + CA_BASE, count=1):
        insns.append((i.address, i.mnemonic, i.op_str, i.size, i))

def reg_name(op):
    return op.reg if op.type == 1 else None

def scan(start_idx, n=80):
    """forward scan from a load site; report stores through the loaded base."""
    a0, m0, o0, s0, i0 = insns[start_idx]
    base = None
    for op in i0.operands:
        if op.type == 1:
            base = op.reg
    if base is None:
        return []
    out = []
    # track the base register through mov/add copies
    alias = {base}
    for a, m, o, s, i in insns[start_idx:start_idx+n]:
        if m in ("mov", "add.w", "add") and len(i.operands) == 2:
            src = i.operands[1]
            dst = i.operands[0]
            if dst.type == 1 and src.type == 1 and src.reg in alias:
                alias.add(dst.reg)
        # store with [reg, #imm]
        if m.startswith("str") and len(i.operands) >= 2:
            mem = i.operands[1]
            if mem.type == 3 and mem.mem.base in alias and mem.mem.disp is not None:
                out.append((a, m, o, mem.mem.disp))
    return out

hits = []
for k, (a, m, o, s, i) in enumerate(insns):
    if m == "ldr.w" and len(i.operands) == 2:
        mem = i.operands[1]
        if mem.type == 3 and mem.mem.disp == 0x2A0:
            hits.append((k, a, o))

print(f"# u32[ctx+0x2A0] load sites: {len(hits)}")
for k, a, o in hits:
    print(f"\n== CA 0x{a:08X}  {o}")
    for sa, sm, so, disp in scan(k):
        print(f"   store CA 0x{sa:08X}  {sm} {so}   -> base+0x{disp:x}")
