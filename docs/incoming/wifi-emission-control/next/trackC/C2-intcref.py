import struct
from capstone import *
D=open('/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin','rb').read()
CA=0x40000
md=Cs(CS_ARCH_ARM, CS_MODE_THUMB); md.detail=True
words=[]
for fo in range(0, len(D)-3):
    w=struct.unpack_from('<I',D,fo)[0]
    if 0x40160000<=w<0x40162000:
        words.append((fo,w))
print('total 0x4016xxxx words in image:', len(words))
for fo,w in words:
    ca=fo+CA
    found=None
    # scan back for a Thumb PC-relative literal load whose target == ca
    for back in range(2, 0x1000, 2):
        if fo-back<0: break
        ins=list(md.disasm(D[fo-back:fo-back+4], ca-back, 1))
        if not ins: continue
        i=ins[0]
        # compute manually: operand mem base PC
        for op in i.operands:
            from capstone.arm import ARM_OP_MEM, ARM_REG_PC
            if op.type==ARM_OP_MEM and op.mem.base==ARM_REG_PC:
                pc=((i.address+4)&~3); la=pc+op.mem.disp
                if la==ca:
                    found=(i.address, i.mnemonic, i.op_str); break
        if found: break
    site = '%08x  %s %s' % found if found else 'DATA (no ldr ref)'
    print('%08x %08x   %s' % (fo,w,site))
