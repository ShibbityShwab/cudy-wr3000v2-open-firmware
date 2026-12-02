#!/usr/bin/env python3
"""callscan.py - brute-force Thumb BL/BLX call-site scan by decoding every halfword pair."""
import sys, struct
from capstone import *
FW='/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin'
D=open(FW,'rb').read(); CA=0x40000
md=Cs(CS_ARCH_ARM, CS_MODE_THUMB)
def scan(lo,hi,targets):
    res=[]
    for ca in range(lo, hi, 2):
        off=ca-CA
        if off+4>len(D): break
        b=D[off:off+4]
        # quick filter: hw1 high nibble F, hw2 top bits D/E
        h1=struct.unpack_from('<H',b,0)[0]; h2=struct.unpack_from('<H',b,2)[0]
        if (h1 & 0xF800)!=0xF000: continue
        if (h2 & 0xD000) not in (0xD000,0x9000,0xC000,0x8000): pass
        ins=list(md.disasm(b, ca, 1))
        if not ins: continue
        ins=ins[0]
        if ins.mnemonic in ('bl','blx') and ins.op_str.startswith('#'):
            t=int(ins.op_str[1:],16)
            if t in targets:
                res.append((ca,t))
    return res
if __name__=='__main__':
    lo=int(sys.argv[1],0); hi=int(sys.argv[2],0)
    tg={int(x,0):0 for x in sys.argv[3:]}
    for ca,t in scan(lo,hi,tg):
        print('%08x -> %08x' % (ca,t))
