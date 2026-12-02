#!/usr/bin/env python3
"""fw_entry.py - read the pinned firmware's static config table A (CA 0x10C23C) and
disassemble the key-0x0127 worker to see which body offsets it reads.
CA = file offset + 0x40000. Only derived addresses/offsets/ids are printed.
"""
import sys, struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB, CS_MODE_LITTLE_ENDIAN

FW = "/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin"
CA = 0x40000
TAB_A_CA = 0x10C23C
N_A = 217

fw = open(FW, "rb").read()
print("firmware bytes:", len(fw))
def rd32(ca): return struct.unpack_from("<I", fw, ca - CA)[0]
def rd16(ca): return struct.unpack_from("<H", fw, ca - CA)[0]
def entry(i): 
    ca = TAB_A_CA + i * 8
    return rd16(ca), rd16(ca+2), rd32(ca+4)

# sanity: entry layout {u16 key; u16 pad; u32 worker}
want = int(sys.argv[1], 16) if len(sys.argv) > 1 else 0x0127
for i in range(N_A):
    k, pad, w = entry(i)
    if k == want:
        print("table A entry %d: key=0x%04x pad=0x%04x worker=CA 0x%06x (thumb 0x%06x)" % (i, k, pad, w & ~1, w))
        worker = w & ~1
# disassemble the worker
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB | CS_MODE_LITTLE_ENDIAN)
start = worker
code = fw[start - CA: start - CA + 0x700]
print("\n== disassembly of worker CA 0x%06x (first 0x700 bytes) ==" % start)
for ins in md.disasm(code, start):
    line = "%06x: %-8s %s" % (ins.address, ins.mnemonic, ins.op_str)
    if "0x93" in ins.op_str or "0x89" in ins.op_str or "0x8e" in ins.op_str or "0x94" in ins.op_str or ins.mnemonic.startswith("bl"):
        print(line)
