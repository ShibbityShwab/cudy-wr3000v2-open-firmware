from capstone import *
from capstone.arm import ARM_OP_IMM, ARM_OP_REG
D=open('/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin','rb').read()
ITCM=0xD7BC4
md=Cs(CS_ARCH_ARM, CS_MODE_THUMB); md.detail=True
regs={}
rows=[]
for ins in md.disasm(D[ITCM+0x91a0:ITCM+0x9490], 0x91a0):
    m=ins.mnemonic
    if m in ('movw','movt','movs','mov') and len(ins.operands)==2:
        a,b=ins.operands
        if a.type==ARM_OP_REG and b.type==ARM_OP_IMM:
            rn=ins.reg_name(a.reg); val=b.imm & 0xffffffff
            if m=='movw': regs[rn]=val&0xffff
            elif m=='movt': regs[rn]=((regs.get(rn,0))&0xffff)|((val&0xffff)<<16)
            else: regs[rn]=val
    elif m in ('bl','blx') and ins.operands and ins.operands[0].type==ARM_OP_IMM:
        t=ins.operands[0].imm
        if t==0x90:
            rows.append(('%06x'%ins.address, regs.get('r0'), regs.get('r1'), regs.get('r2')))
print('slot  event  handler  @site')
for a,r0,r1,r2 in rows:
    print('0x%02x   0x%02x   0x%05x    @%s' % (r0 or 0,r1 or 0,r2 or 0,a))
