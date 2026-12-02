#!/usr/bin/env python3
"""V-A1 independent FIRMWARE.bin decoder (v2).
- tables A (CA 0x10C23C, 217x{u16 key;u16 pad;u32 worker}) / B (CA 0x103BF8, 88)
  read directly from the pinned image (CA = file offset + 0x40000)
- worker disassembly in Thumb-2 (capstone); --raw prints every instruction,
  default prints only memory-access instructions plus any 0x93 immediate.
"""
import sys, struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN
from capstone.arm import ARM_OP_MEM, ARM_OP_IMM

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
CA = 0x40000
TAB_A = 0x10C23C
TAB_B = 0x103BF8
N_A, N_B = 217, 88
fw = open(FW, "rb").read()
assert len(fw) == 928920, len(fw)
def rd32(ca): return struct.unpack_from("<I", fw, ca - CA)[0]
def rd16(ca): return struct.unpack_from("<H", fw, ca - CA)[0]
def table(base, n):
    return [(i, rd16(base+i*8), rd16(base+i*8+2), rd32(base+i*8+4)) for i in range(n)]
A, B = table(TAB_A, N_A), table(TAB_B, N_B)
ka = {k: (i, w) for i, k, pad, w in A}
kb = {k: (i, w) for i, k, pad, w in B}

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
md.detail = True
md.skipdata = True

def read(off): return fw[off:off+4].hex()

def dump_worker(w, nbytes=0x1000, raw=False):
    start = w & ~1
    code = fw[start - CA: start - CA + nbytes]
    n = 0
    for ins in md.disasm(code, start):
        n += 1
        show = raw
        note = ""
        if ins.operands:
            for op in ins.operands:
                if op.type == ARM_OP_MEM and op.mem.base != 0:
                    note += " [mem %s+0x%x]" % (ins.reg_name(op.mem.base), op.mem.disp)
                    if not raw: show = True
                if op.type == ARM_OP_IMM and op.imm == 0x93:
                    note += " <== 0x93"
                    show = True
        if ins.mnemonic.startswith("bl") or ins.mnemonic.startswith("b.") and False:
            show = True
        if ins.mnemonic == "bl":
            show = True
        if show:
            print("  %06x: %-9s %-42s%s" % (ins.address, ins.mnemonic, ins.op_str, note))
        if ins.mnemonic == "bx" and ins.op_str.strip() == "lr":
            break
    print("  (%d instructions decoded from CA 0x%x)" % (n, start))

args = sys.argv[1:]
raw = False
if "--raw" in args: args.remove("--raw"); raw = True
for arg in args:
    key = int(arg, 16)
    ent = ka.get(key) or kb.get(key)
    if not ent:
        print("key 0x%04x NOT in A or B" % key); continue
    tbl = "A" if key in ka else "B"
    i, w = ent
    print("\n===== key 0x%04x table%s[%d] worker=0x%06x =====" % (key, tbl, i, w))
    dump_worker(w, raw=raw)
