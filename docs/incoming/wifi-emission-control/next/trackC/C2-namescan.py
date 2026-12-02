#!/usr/bin/env python3
"""namescan.py - SMAC image (ITCM half file 0xD7BC4..0xE252B) analysis:
   (a) count DTCM-local literals pointing into the 45-name table (local 0x10140..0x10680)
   (b) list them with the referring instruction
   (c) brute-force BL calls to SMAC registrar 0x90 and print callers with nearby slot/handler constants"""
import struct
from capstone import *
FW='/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin'
D=open(FW,'rb').read()
ITCM_LO=0xD7BC4; ITCM_HI=0xE252B
DTCM_LO=0xE252C
def dw(off): return struct.unpack_from('<I',D,off)[0]
# (a)(b) DTCM-local name literals
print('## (a) u32 literals in SMAC ITCM half pointing into DTCM name table [0x10140,0x10680)')
hits=[]
for i in range(ITCM_LO, ITCM_HI-3, 2):
    w=dw(i)
    if 0x10140 <= w < 0x10680:
        hits.append((i,w))
print('count:', len(hits))
# resolve the referring ldr: scan backwards up to 0x800 bytes for a Thumb ldr literal that targets this word
md=Cs(CS_ARCH_ARM, CS_MODE_THUMB)
refs=0
for (i,w) in hits:
    # find nearest instruction whose literal address == i: decode from aligned vicinity
    for back in range(2, 0x800, 2):
        ca = i - back + 0x40000  # treat file offsets as CA base+? -- report in file offsets instead
        ins=list(md.disasm(D[i-back:i-back+4], 0))
        if not ins: continue
        ins=ins[0]
        if ins.mnemonic.startswith('ldr') and '[pc' in ins.op_str:
            # compute literal address
            import re
            m=re.search(r'#(0x[0-9a-f]+)', ins.op_str)
            if m:
                pc=( (i-back+0x40000)+4 ) & ~3
                la=(pc+int(m.group(1),16)) & 0xFFFFFFFF
                if la == (i+0x40000):
                    print('file %06x = 0x%04x  referenced by file %06x (%s %s)' % (i,w,i-back,ins.mnemonic,ins.op_str))
                    refs+=1
                    break
    else:
        print('file %06x = 0x%04x  (no ldr ref found)' % (i,w))
print('resolved refs:', refs, 'of', len(hits))
# (c) SMAC registrar calls: registrar ITCM 0x90 ; find BL to 0x90 in ITCM half
print()
print('## (c) BL/BLX call sites to SMAC registrar ITCM 0x90 and event-handler installs')
callers=[]
for i in range(ITCM_LO, ITCM_HI-3, 2):
    b=D[i:i+4]
    ins=list(md.disasm(b,0))
    if not ins: continue
    ins=ins[0]
    if ins.mnemonic in ('bl','blx') and ins.op_str.startswith('#'):
        t=int(ins.op_str[1:],16)
        if t in (0x90,0x92):
            callers.append(i)
print('calls to 0x90:', [hex(x) for x in callers])
