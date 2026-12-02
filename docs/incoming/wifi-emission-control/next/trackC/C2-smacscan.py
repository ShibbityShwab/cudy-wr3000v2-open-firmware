#!/usr/bin/env python3
import struct, sys
from capstone import *
FW='/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin'
D=open(FW,'rb').read()
ITCM_LO=0xD7BC4; ITCM_HI=0xE252B
LOCAL=0
def loc(fo): return fo-ITCM_LO
def dis(lo_file, n, base=None):
    lo=loc(lo_file) if base is None else base
    md=Cs(CS_ARCH_ARM, CS_MODE_THUMB); md.detail=True
    for ins in md.disasm(D[lo_file:lo_file+n], lo):
        line='%06x  %-10s %s %s' % (ins.address, ins.bytes.hex(), ins.mnemonic, ins.op_str)
        for op in ins.operands:
            from capstone.arm import ARM_OP_MEM, ARM_REG_PC
            if op.type==ARM_OP_MEM and op.mem.base==ARM_REG_PC:
                pc=(ins.address+4)&~3
                la=pc+op.mem.disp
                fo=la+ITCM_LO
                try: line+='   ; local %x = %08x' % (la, struct.unpack_from('<I',D,fo)[0])
                except: pass
        print(line)
if __name__=='__main__':
    fo=int(sys.argv[1],0); n=int(sys.argv[2],0)
    dis(fo,n)
