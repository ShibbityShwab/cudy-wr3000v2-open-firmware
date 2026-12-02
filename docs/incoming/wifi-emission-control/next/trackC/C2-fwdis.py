#!/usr/bin/env python3
"""dis.py - capstone helper over the pinned CPU0 firmware (CA = file + 0x40000).
Usage: dis.py <ca> <count> [thumb|arm] [--lit]
Resolves PC-relative literal loads against the file image."""
import sys, struct
from capstone import *
from capstone.arm import *

FW = '/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin'
CA_BASE = 0x40000
D = open(FW,'rb').read()

def file_of(ca):
    if ca < CA_BASE: raise ValueError('CA below image base: %x' % ca)
    return ca - CA_BASE

def dis(ca, n, mode='thumb', show_lit=True):
    off = file_of(ca)
    md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if mode=='thumb' else CS_MODE_ARM)
    md.detail = True
    out=[]
    for ins in md.disasm(D[off:off+n], ca):
        line = '%08x  %-10s %s %s' % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str)
        # resolve ldr rX, [pc, #imm] literal
        if show_lit:
            for op in ins.operands:
                if op.type == ARM_OP_MEM and op.mem.base == ARM_REG_PC:
                    # capstone gives absolute? no: displacement relative to aligned pc
                    pc = (ins.address + 4) & ~3 if mode=='thumb' else ins.address + 8
                    la = pc + op.mem.disp
                    try:
                        val = struct.unpack_from('<I', D, file_of(la))[0]
                        line += '   ; [%x] = %08x' % (la, val)
                    except Exception:
                        line += '   ; [%x] = <outside>' % la
        out.append(line)
    return '\n'.join(out)

if __name__ == '__main__':
    ca = int(sys.argv[1],0)
    n = int(sys.argv[2],0) if len(sys.argv)>2 else 0x100
    mode = sys.argv[3] if len(sys.argv)>3 else 'thumb'
    print(dis(ca,n,mode))
