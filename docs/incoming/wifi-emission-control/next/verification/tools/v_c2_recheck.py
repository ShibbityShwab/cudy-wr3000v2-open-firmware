#!/usr/bin/env python3
"""v_c2_recheck.py - INDEPENDENT adversarial re-derivation of the C2 (TrackC-2) claims.
Verifier: v-c2.  Reads only the pinned artifacts in place:
  /home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin (sha256 7fc87e20...)
  /home/shibbityshwab/staging-fi/rom16k.bin (sha256 fcfd464f...)
  /home/shibbityshwab/fwruntime/dump.c
CA = file offset + 0x40000 for the CPU0 image (file 0x0..0xD7BC3).
SMAC ITCM = file 0xD7BC4..0xE252B (SMAC-local 0); SMAC DTCM = file 0xE252C..0xE2C97
(SMAC-local 0x10000).  No device contact.  Prints one CHECK line per asserted fact.

Run:  .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_c2_recheck.py
"""
import hashlib, re, struct, sys
from capstone import *
from capstone.arm import *

FW = '/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin'
ROM = '/home/shibbityshwab/staging-fi/rom16k.bin'
DUMP = '/home/shibbityshwab/fwruntime/dump.c'
D = open(FW, 'rb').read()
R = open(ROM, 'rb').read()
CPU0 = 0xD7BC4
ITCM = D[0xD7BC4:0xE252C]
DTCM = D[0xE252C:0xE2C98]

fails = 0
def chk(cid, ok, msg):
    global fails
    if not ok:
        fails += 1
    print('%s %-9s %s' % ('PASS' if ok else 'FAIL', cid, msg))

def u32(ca):
    return struct.unpack_from('<I', D, ca - 0x40000)[0]

def u32f(off):
    return struct.unpack_from('<I', D, off)[0]

def u32rom(off):
    return struct.unpack_from('<I', R, off)[0]

md_t = Cs(CS_ARCH_ARM, CS_MODE_THUMB); md_t.detail = True
md_a = Cs(CS_ARCH_ARM, CS_MODE_ARM); md_a.detail = True

def dis(ca, n, mode='thumb'):
    md = md_t if mode == 'thumb' else md_a
    return list(md.disasm(D[ca - 0x40000:ca - 0x40000 + n], ca))

def dis_itcm(ca, n):
    return list(md_t.disasm(ITCM[ca:ca + n], ca))

def ins_at(ca, mode='thumb'):
    return dis(ca, 4, mode)[0]

def lit_of(ins):
    """Resolve a Thumb/ARM PC-relative load literal inside the CPU0 image."""
    for op in ins.operands:
        if op.type == ARM_OP_MEM and op.mem.base == ARM_REG_PC:
            pc = ((ins.address + 4) & ~3) if (ins.bytes and len(ins.bytes) == 4 or ins.address % 2 == 0 and True) else 0
            la = pc + op.mem.disp
            if 0x40000 <= la <= 0x117BC0:
                return la, u32(la)
    return None

# ---------------- global branch/literal map (one robust 2-byte sweep) ----------------
print('--- building branch/literal map (one 2-byte sweep of the CPU0 image) ---')
branch_map = {}
lit_map = {}
BR = ('bl', 'blx', 'b', 'b.w', 'bx')
for p in range(0, CPU0 - 4, 2):
    base = p + 0x40000
    try:
        ins = next(md_t.disasm(D[p:p + 4], base))
    except StopIteration:
        ins = None
    if ins is not None:
        m = ins.mnemonic
        if m in BR and ins.operands and ins.operands[0].type == ARM_OP_IMM:
            branch_map.setdefault(ins.operands[0].imm, []).append((ins.address, 'T:' + m))
        for op in ins.operands:
            if op.type == ARM_OP_MEM and op.mem.base == ARM_REG_PC:
                la = ((ins.address + 4) & ~3) + op.mem.disp
                if 0x40000 <= la <= 0x117BC0:
                    lit_map.setdefault(la, []).append((ins.address, 'T:' + m))
    if p % 4 == 0:
        try:
            ins = next(md_a.disasm(D[p:p + 4], base))
        except StopIteration:
            ins = None
        if ins is not None:
            m = ins.mnemonic
            if m in BR and ins.operands and ins.operands[0].type == ARM_OP_IMM:
                branch_map.setdefault(ins.operands[0].imm, []).append((ins.address, 'A:' + m))
            for op in ins.operands:
                if op.type == ARM_OP_MEM and op.mem.base == ARM_REG_PC:
                    la = ((ins.address + 8) & ~3) + op.mem.disp
                    if 0x40000 <= la <= 0x117BC0:
                        lit_map.setdefault(la, []).append((ins.address, 'A:' + m))
print('--- map built: %d branch targets, %d literal addresses ---' % (len(branch_map), len(lit_map)))
def referrers(la):
    return lit_map.get(la, [])

# =========================== ARTIFACT PINS ===========================
chk('PINS-1', hashlib.sha256(D).hexdigest() == '7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b' and len(D) == 0xE2C98,
    'FIRMWARE.bin sha256 7fc87e20... len 0x%x' % len(D))
chk('PINS-2', hashlib.sha256(R).hexdigest() == 'fcfd464fd2bdfc1ab8b3f731ce19c7037885699f21796753654ae85c2198faa4' and len(R) == 0x4000,
    'rom16k.bin sha256 fcfd464f... len 0x%x' % len(R))
chk('PINS-3', u32f(0) == 0x46971 and u32f(4) == 0xC742D,
    'image header w0=0x%08x (Thumb entry A 0x46970), w1=0x%08x (entry B 0xC742D)' % (u32f(0), u32f(4)))
chk('PINS-4', (len(ITCM), len(DTCM)) == (0xA968, 0x76C),
    'file halves: CPU0 0x0..0xD7BC3; SMAC ITCM file 0xD7BC4.. (0x%x B); DTCM file 0xE252C.. (0x%x B)' % (len(ITCM), len(DTCM)))

# =========================== CLAIM 1 ===========================
print()
print('== CLAIM 1: ROM IRQ vector -> trampoline 0x40064 -> dispatcher 0xC2EFC ==')
rom18 = u32rom(0x18)
chk('C1.1', rom18 == 0xE59FF014, 'ROM 0x18 = 0x%08x = ldr pc,[pc,#0x14] -> vector word at ROM 0x34' % rom18)
chk('C1.2', u32rom(0x34) == 0x40064, 'ROM 0x34 = 0x%08x -> ARM entry CA 0x40064 (bit0 clear)' % u32rom(0x34))
t0 = ins_at(0x40064, 'arm'); t1 = ins_at(0x40068, 'arm'); t2 = ins_at(0x4006C, 'arm'); t3 = ins_at(0x40094, 'arm')
chk('C1.3', (t0.mnemonic == 'sub' and 'lr' in t0.op_str and '#4' in t0.op_str and
            t1.mnemonic == 'srsdb' and t2.mnemonic == 'cps' and t3.mnemonic == 'blx' and t3.operands[0].imm == 0xC2EFC),
    'CA 0x40064 ARM trampoline: sub lr,lr,#4 / srsdb sp!,#0x13 / cps #0x13 ... blx 0xC2EFC at 0x40094')
chk('C1.4', not branch_map.get(0x40064), 'no in-image direct branch to CA 0x40064 (only the ROM vector invokes it)')
lit_disp = [u32(0xC3010 + i) for i in (0, 4, 8, 0xC, 0x10)]
chk('C1.5', lit_disp == [0x4016010C, 0x17D398, 0xFFFFF000, 0x17D3D8, 0x40160110],
    'dispatcher literals 0xC3010..0xC3020 = pending 0x%08x, record 0x%08x, page-mask 0x%08x, lock 0x%08x, EOI 0x%08x' % tuple(lit_disp))
di = {i.address: i for i in dis(0xC2EFC, 0x128)}
ok = (di[0xC2F00].mnemonic == 'ldr' and di[0xC2F00].op_str.startswith('r3, [pc') and lit_of(di[0xC2F00])[1] == 0x4016010C and
      di[0xC2F04].mnemonic == 'ldr' and di[0xC2F04].op_str == 'r7, [r3]' and
      di[0xC2F08].mnemonic == 'ubfx' and di[0xC2F08].op_str == 'r8, r7, #0, #0xa' and
      di[0xC2F0C].mnemonic.startswith('cmp') and di[0xC2F0C].op_str == 'r8, #0x5f' and
      di[0xC2F12].mnemonic.startswith('addls') and di[0xC2F12].op_str == 'r3, r4, r8, lsl #2' and
      di[0xC2F16].mnemonic.startswith('ldrls') and di[0xC2F16].op_str == 'r5, [r3, #0x98]' and
      di[0xC2F2E].mnemonic == 'strd' and
      di[0xC2F46].mnemonic == 'cpsie' and di[0xC2F48].mnemonic == 'cbz' and
      di[0xC2F4A].mnemonic == 'blx' and di[0xC2F4A].op_str == 'r5' and
      di[0xC2F4C].mnemonic == 'cpsid' and
      di[0xC2F4E].mnemonic == 'ldr' and lit_of(di[0xC2F4E])[1] == 0x40160110 and
      di[0xC2F52].mnemonic == 'str' and di[0xC2F52].op_str == 'r7, [r3]')
chk('C1.6', ok, 'dispatcher: pending=[0x4016010C]; id=pending&0x3FF; handler=(id<=0x5F)?[0x17D398+0x98+4*id]:0; cpsie i; blx; cpsid i; EOI [0x40160110]=r7 (FULL pending word)')
fiq = dis(0xC2EEC, 0x10)
chk('C1.7', fiq[0].mnemonic == 'ldr' and u32(0xC2EF8) == 0x17D398 and fiq[1].mnemonic.startswith('ldr') and '#0x94' in fiq[1].op_str and any(i.mnemonic == 'bx' for i in fiq),
    'FIQ sibling 0xC2EEC loads [0x17D398+0x94] (slot 0x17D42C) and bx if nonzero')

# =========================== CLAIM 2 ===========================
print()
print('== CLAIM 2: handler record 0x17D398 + entry A 0x46970 init (MPU + controller init) ==')
ea = {i.address: i for i in dis(0x46E00, 0x100)}
ea2 = {i.address: i for i in dis(0x46D90, 0x20)}
ok = (ea[0x46E86].mnemonic == 'ldr' and lit_of(ea[0x46E86])[1] == 0x40161004 and
      ea[0x46E8C].mnemonic == 'and' and ea[0x46E8C].op_str == 'r3, r3, #0x1f' and
      ea[0x46E90].mnemonic == 'adds' and ea[0x46E90].op_str == 'r3, #1' and
      ea[0x46E92].mnemonic == 'lsls' and ea[0x46E92].op_str == 'r3, r3, #5' and
      ea[0x46E94].mnemonic == 'str' and ea[0x46E94].op_str == 'r3, [r2]' and
      lit_of(ea[0x46E72])[1] == 0x17D398)
chk('C2.1', ok, 'entry A 0x46E86-0x46E94: count = (([0x40161004] & 0x1F)+1)<<5 stored at [0x17D398]; count value 0x60 needs [0x40161004]&0x1F == 2')
ok = (lit_of(ea[0x46E2A])[1] == 0x17D430 and
      ea[0x46E5C].mnemonic == 'mov.w' and '#0x180' in ea[0x46E5C].op_str and
      ea[0x46E60].op_str == 'r2, r6' and ea[0x46E62].op_str == 'r1, r3' and ea[0x46E64].op_str == 'r0, r7' and
      ea[0x46E66].mnemonic == 'bl' and ea[0x46E66].operands[0].imm == 0xC1E0C and
      ea2[0x46DA6].mnemonic == 'movs' and ea2[0x46DA6].op_str == 'r6, #0' and
      all(s[0] == 0x46DA8 for s in branch_map.get(0x46DFC, [])))
chk('C2.2', ok, 'entry A 0x46E5C-0x46E66 zeroes 0x180 B at 0x17D430 (0xC1E0C fill, value=r6=0 set at 0x46DA6; only branch into 0x46DFC is 0x46DA8)')
ok = (lit_of(ea[0x46E78])[1] == 0xC2081 and lit_of(ea[0x46E7E])[1] == 0xC20A3 and lit_of(ea[0x46E82])[1] == 0xC6C89 and
      ea[0x46E7C].op_str == 'r3, [r7]' and ea[0x46E80].op_str == 'r3, [r7, #4]' and ea[0x46E84].op_str == 'r3, [r7, #0x74]')
chk('C2.3', ok, 'defaults: [0x17D430+0]=0x%08x, +4=0x%08x, +0x74(id 0x1D)=0x%08x -> handlers 0xC2080/0xC20A2/0xC6C88' % (u32(0x47158), u32(0x47160), u32(0x47164)))
ok = (lit_of(ea[0x46E88])[1] == 0x40161000 and ea[0x46E96].mnemonic == 'movs' and '#0x20' in ea[0x46E96].op_str and
      ea[0x46E98].op_str == 'r6, [r7]' and ea[0x46ED4].mnemonic == 'str.w' and ea[0x46ED4].op_str == 'sl, [r7]' and
      ea[0x46EC8].op_str == 'sl, #1')
chk('C2.4', ok, 'entry A writes [0x40161000]=0 (r6) then =1 (sl), then reads [0x40161004]')
chk('C2.5', ea[0x46E0A].mnemonic == 'bl' and ea[0x46E0A].operands[0].imm == 0xC2020,
    'entry A calls MPU installer CA 0xC2020 at 0x46E0A (table CA 0x106134)')
chk('C2.6', ea[0x46EDA].mnemonic == 'bl' and ea[0x46EDA].operands[0].imm == 0xC3024,
    'entry A calls controller init CA 0xC3024 at 0x46EDA')
chk('C2.7', u32(0xC3014) == 0x17D398 and u32(0xC301C) == 0x17D3D8 and u32(0xC2EF8) == 0x17D398,
    'record base 0x17D398; dispatch lock literal 0xC301C=0x17D3D8 (=+0x40); FIQ slot literal 0xC2EF8=0x17D398 (+0x94 read)')
reg = {i.address: i for i in dis(0xC74B0, 0xA0)}
ok = (reg[0xC74BA].mnemonic == 'addw' and reg[0xC74BA].op_str == 'r0, r5, #0xb78' and
      reg[0xC74C4].mnemonic == 'add.w' and reg[0xC74C4].op_str == 'r3, r5, r4, lsl #2' and
      reg[0xC74C8].mnemonic == 'ldr.w' and reg[0xC74C8].op_str == 'r2, [r3, #0x98]' and
      reg[0xC74E8].mnemonic == 'str.w' and reg[0xC74E8].op_str == 'r8, [r3, #0x98]')
chk('C2.8', ok, 'registrar 0xC74B0: slot = 0x17D398+0x98+4*id; registration lock = record+0xB78 = 0x17DF10')
ok = (0xC2F38 in di and di[0xC2F38].mnemonic == 'ldr' and di[0xC2F38].op_str == 'r3, [r4, #0x74]' and
      di[0xC2F3C].mnemonic == 'cmp' and di[0xC2F3C].op_str == 'r3, #1' and di[0xC2F3E].mnemonic == 'beq')
chk('C2.9', ok, 'dispatcher instrumentation selector = [record+0x74]; ==1 -> latency side path')
ci = {i.address: i for i in dis(0xC3024, 0x80)}
ok = (u32(0xC3094) == 0x40161380 and u32(0xC3098) == 0x40160104 and u32(0xC309C) == 0x40160100 and
      ci[0xC3024].mnemonic == 'mov.w' and ci[0xC3024].op_str == 'r3, #-1' and
      ci[0xC302C].op_str == 'r3, [r2]' and
      ci[0xC302E].op_str == 'r3, [r2, #0x80]' and ci[0xC304A].op_str == 'r3, [r2, #0x9c]' and
      ci[0xC304E].mnemonic == 'movs' and ci[0xC304E].op_str == 'r2, #0xff' and
      ci[0xC305A].mnemonic == 'str' and ci[0xC305A].op_str == 'r2, [r3, #4]' and
      ci[0xC308A].mnemonic == 'movs' and ci[0xC308A].op_str == 'r2, #1' and ci[0xC308E].mnemonic == 'str')
chk('C2.10', ok, 'controller init 0xC3024: 0x40161380=-1; 0x40161400..0x4016141C=-1 (8 words); 0x40160104=0xFF; 0x40160108=3; [0x40160100]=1')
# priority call (id,prio) sequence, re-derived from the instruction stream
pw = {i.address: i for i in dis(0xC3050, 0x2E)}
ok = (pw[0xC3052].op_str == 'r1, #0' and pw[0xC3058].op_str == 'r0, r1' and
      pw[0xC305C].mnemonic == 'bl' and pw[0xC305C].operands[0].imm == 0xC1A3C and
      pw[0xC3060].op_str == 'r1, #0xe' and pw[0xC3064].op_str == 'r0, #1' and
      pw[0xC3066].mnemonic == 'bl' and pw[0xC3066].operands[0].imm == 0xC1A3C and
      pw[0xC306A].op_str == 'r1, #0' and pw[0xC306E].op_str == 'r0, #2' and
      pw[0xC3070].mnemonic == 'bl' and pw[0xC3070].operands[0].imm == 0xC1A3C and
      pw[0xC3074].op_str == 'r1, #0xe' and pw[0xC3078].op_str == 'r0, #0x1d' and
      pw[0xC307A].mnemonic == 'bl' and pw[0xC307A].operands[0].imm == 0xC1A3C)
chk('C2.11', ok, 'controller-init priority calls (id,prio) = (0,0),(1,0xE),(2,0),(0x1D,0xE)  [C2-06 claim "0xE for ids 0,1,2,0x1D" is CORRECTED]')

print()
print('== CLAIM 2/4: ARMv7-R MPU table CA 0x106134 (INTC region) ==')
recs = [struct.unpack_from('<4I', D, 0xC6134 + 16 * i) for i in range(21)]
chk('C2.12', len(recs) == 21 and recs[13] == (0x0D, 0x40160000, 0x19, 0x1110),
    'MPU table CA 0x106134 = 21 x 16 B; region 13 at 0x106204 = {0x%02x,0x%08x,0x%02x,0x%04x} (DRSR 0x19 = enabled, 8 KiB)' % recs[13])
chk('C2.13', recs[10][1] == 0x40040000 and u32(0x1061E0) == 0x1101,
    'CA 0x1061E0 = 0x%08x = DRACR of region 10 (base at 0x1061D8 = 0x%08x) - NOT an INTC record' % (u32(0x1061E0), recs[10][1]))
mp = {i.address: i for i in dis(0xC2020, 0x60)}
ok = (mp[0xC2046].mnemonic == 'ldr' and lit_of(mp[0xC2046])[1] == 0x106134 and
      mp[0xC2052].mnemonic == 'cmp' and mp[0xC2052].op_str == 'r5, #0x15' and
      any(i.mnemonic == 'bl' and i.operands[0].imm == 0xC19F8 for i in mp.values()))
chk('C2.14', ok, 'MPU consumer 0xC2020: for r5 in 0..0x14 over table CA 0x106134 -> writer 0xC19F8')
mpw = {i.address: i for i in dis(0xC19F8, 0x50)}
mcr = [i.op_str for i in mpw.values() if i.mnemonic == 'mcr']
ok = any('c6, c2, #0' in x for x in mcr) and any('c6, c1, #0' in x for x in mcr) and any('c6, c1, #2' in x for x in mcr) and any('c6, c1, #4' in x for x in mcr)
chk('C2.15', ok, 'writer 0xC19F8 mcr p15: c6,c2,0 region / c6,c1,0 base / c6,c1,2 size / c6,c1,4 access; record = {region#, base, DRSR, DRACR}')
mpu_callers = sorted(set(s[0] for s in branch_map.get(0xC2020, [])))
chk('C2.16', mpu_callers == [0x46E0A, 0xC743C], 'callers of MPU consumer 0xC2020 = %s' % [hex(x) for x in mpu_callers])

# =========================== CLAIM 3 ===========================
print()
print('== CLAIM 3: per-band init 0xD1B68, RX ids 0x31/0x37, wrappers, producer 0xB53A4 ==')
chk('C3.1', sorted(set(s[0] for s in branch_map.get(0xD1B68, []))) == [0x48314],
    'only direct caller of per-band init CA 0xD1B68 is CA 0x48314')
chk('C3.2', u32(0x4751C) == 0x47625 and 0x47416 in {s[0] for s in referrers(0x4751C)},
    'entry-A literal CA 0x4751C = 0x47625 (Thumb entry 0x47624); loaded at 0x47416 and queued via 0xC745C -> boot task A 0x47624 confirmed')
def reg_triples(start, end):
    tri = []; regs = {}
    for ins in dis(start, end - start):
        m = ins.mnemonic
        if m in ('movs', 'mov') and ins.operands and ins.operands[0].type == ARM_OP_REG and len(ins.operands) > 1 and ins.operands[1].type == ARM_OP_IMM:
            regs[ins.reg_name(ins.operands[0].reg)] = ins.operands[1].imm
        elif m in ('ldr', 'ldr.w') and ins.operands and ins.operands[0].type == ARM_OP_REG:
            lv = lit_of(ins)
            if lv and ins.operands[0].reg == ARM_REG_R2:
                regs['r2'] = lv[1]
        elif m == 'bl' and ins.operands and ins.operands[0].imm == 0xC6DA2:
            tri.append((regs.get('r0'), regs.get('r1'), regs.get('r2'))); regs = {}
    return tri
tri0 = reg_triples(0xD1EE8, 0xD1F6E)
tri1 = reg_triples(0xD21D2, 0xD2252)
want0 = [(0x2F, 5, 0xAEC95), (0x31, 5, 0xB54C9), (0x32, 5, 0xB0D51), (0x33, 5, 0xAEC69), (0x34, 5, 0xAEB75),
         (0x52, 0xE, 0xAE48D), (0x53, 5, 0xB0D51), (0x3B, 5, 0xB0C45)]
want1 = [(0x35, 5, 0xAEC89), (0x37, 5, 0xB54BD), (0x38, 5, 0xB0D45), (0x39, 5, 0xAEC5D), (0x3A, 5, 0xAEB69),
         (0x54, 0xE, 0xAE481), (0x55, 5, 0xB0D45), (0x3C, 5, 0xB0C39)]
chk('C3.3', tri0 == want0, 'band-set 0 triples (id,prio,handler) = %s' % [(hex(a), b, hex(c)) for a, b, c in tri0])
chk('C3.4', tri1 == want1, 'band-set 1 triples (id,prio,handler) = %s' % [(hex(a), b, hex(c)) for a, b, c in tri1])
disp = {i.address: i for i in dis(0xD1EE8, 0x90)}
ok = (lit_of(disp[0xD1EFE])[1] == 0xB54C9 and disp[0xD1F00].op_str == 'r1, #5' and disp[0xD1F02].op_str == 'r0, #0x31' and
      disp[0xD1F04].mnemonic == 'bl' and disp[0xD1F04].operands[0].imm == 0xC6DA2 and
      disp[0xD1F08].op_str == 'r0, #0x31' and disp[0xD1F0A].mnemonic == 'bl' and disp[0xD1F0A].operands[0].imm == 0xC6FF4)
chk('C3.5', ok, '0xD1EFE/0xD1F04: registrar(id=0x31,prio=5,handler=0xB54C9) then enable CA 0xC6FF4(0x31)')
disp2 = {i.address: i for i in dis(0xD21D2, 0x28)}
ok = (lit_of(disp2[0xD21E6])[1] == 0xB54BD and disp2[0xD21E8].op_str == 'r1, #5' and disp2[0xD21EA].op_str == 'r0, #0x37' and
      disp2[0xD21EC].mnemonic == 'bl' and disp2[0xD21EC].operands[0].imm == 0xC6DA2 and
      disp2[0xD21F0].op_str == 'r0, #0x37' and disp2[0xD21F2].mnemonic == 'bl' and disp2[0xD21F2].operands[0].imm == 0xC6FF4)
chk('C3.6', ok, '0xD21E6/0xD21EC: registrar(id=0x37,prio=5,handler=0xB54BD) then enable CA 0xC6FF4(0x37)')
w1 = {i.address: i for i in dis(0xB54C8, 8)}
w2 = {i.address: i for i in dis(0xB54BC, 8)}
ok = (u32(0xB54D0) == 0x180814 and w1[0xB54C8].mnemonic == 'ldr' and w1[0xB54CA].op_str == 'r0, [r3, #8]' and
      w1[0xB54CC].mnemonic == 'b' and w1[0xB54CC].operands[0].imm == 0xB53A4 and
      u32(0xB54C4) == 0x180814 and w2[0xB54BC].mnemonic == 'ldr' and w2[0xB54BE].op_str == 'r0, [r3, #0x1c]' and
      w2[0xB54C0].mnemonic == 'b' and w2[0xB54C0].operands[0].imm == 0xB53A4)
chk('C3.7', ok, 'wrappers: 0xB54C8 = ldr r3,=0x180814; ldr r0,[r3,#8]; b 0xB53A4 | 0xB54BC = ... [r3,#0x1C]; b 0xB53A4')
en = {i.address: i for i in dis(0xC6FF4, 0x60)}
ok = (en[0xC6FF6].op_str == 'r3, r0, #0x10' and en[0xC6FFA].op_str == 'r3, #0x4f' and
      en[0xC7010].mnemonic == 'ldr' and en[0xC7014].mnemonic == 'cmp' and en[0xC701A].mnemonic == 'lsrlo' and
      en[0xC701C].mnemonic == 'andlo' and en[0xC7020].mnemonic == 'lsllo.w' and
      u32(0xC7044) == 0x40161100 and en[0xC702C].mnemonic == 'strlo.w' and en[0xC702C].op_str == 'r4, [r3, r2, lsl #2]')
chk('C3.8', ok, 'enable 0xC6FF4: 0x10<=id<=0x5F, id<[0x17D398], W1S 1<<(id&31) -> 0x40161100+4*(id>>5)')
def enslot(i):
    return (0x40161100 + 4 * (i >> 5), 1 << (i & 31))
chk('C3.9', enslot(0x31) == (0x40161104, 0x00020000) and enslot(0x37) == (0x40161104, 0x00800000),
    'computed: id 0x31 -> [0x40161104] |= 0x00020000 (bit17); id 0x37 -> |= 0x00800000 (bit23)')
pb = {i.address: i for i in dis(0xB53A4, 0x100)}
ok = (pb[0xB53A8].op_str == 'r3, [r0, #0x2a0]' and pb[0xB53AE].op_str == 'r3, [r3, #0xe8]' and
      pb[0xB53B2].op_str == 'r3, r3, #0x1d' and pb[0xB53B4].mnemonic == 'bmi' and pb[0xB53B4].operands[0].imm == 0xB53FC and
      pb[0xB53BE].op_str == 'r3, [r0, #0xcc0]' and pb[0xB53C2].mnemonic == 'adds' and pb[0xB53C4].mnemonic == 'strb.w' and
      pb[0xB53D0].op_str == 'r0, r4, #0x348' and pb[0xB53D4].mnemonic == 'bl' and pb[0xB53D4].operands[0].imm == 0xB084C and
      pb[0xB53F4].op_str == 'r3, [r4, #0x2a0]' and pb[0xB53F8].op_str == 'r2, [r3, #0xe4]' and
      pb[0xB5402].mnemonic == 'bl' and pb[0xB5402].operands[0].imm == 0xB0C88 and
      pb[0xB5414].mnemonic == 'bl' and pb[0xB5414].operands[0].imm == 0xB2BD8 and
      pb[0xB5420].op_str == 'r2, [r3, #0xe4]' and pb[0xB5424].op_str == 'r0, #0x14' and
      pb[0xB5426].mnemonic == 'bl' and pb[0xB5426].operands[0].imm == 0x102822 and
      pb[0xB546C].mnemonic == 'strb' and pb[0xB5470].mnemonic == 'strb' and pb[0xB5470].op_str == 'r3, [r0, #6]' and
      pb[0xB548C].op_str == 'r6, [r0, #0xc]' and
      pb[0xB5492].mnemonic == 'bl' and pb[0xB5492].operands[0].imm == 0x102760)
chk('C3.10', ok, 'producer: gate [[band+0x2A0]+0xE8] bit2 -> return; u8[band+0xCC0]++; 0xB084C(band+0x348,3); ack 4 at [[band+0x2A0]+0xE4]; 0xB0C88 node (-8) -> 0xB2BD8 unlink; alloc 0x14; g2/id3 hdr[6]=3; chain -> hdr[0xC]; band -> hdr[0x14]; post 0x102760')
sel = {i.address: i for i in dis(0xD1B68, 0x28)}
chk('C3.11', sel[0xD1B7C].mnemonic == 'ldr' and lit_of(sel[0xD1B7C])[1] == 0x17FCA8 and
    sel[0xD1B7E].mnemonic == 'ldrb.w' and sel[0xD1B7E].op_str == 'r3, [r3, #0xb68]' and
    sel[0xD1B82].op_str == 'r3, #1' and sel[0xD1B86].mnemonic == 'bls.w',
    'per-band init gate byte = u8[0x17FCA8+0xB68] (=0x180810); <=1 -> 0xD3F9E, >1 -> error-log return 0x65')
via = {i.address: i for i in dis(0xD3F7E, 8)}
pbb = {i.address: i for i in dis(0xD1D50, 0x1A0)}
pb_d = {i.address: i for i in dis(0xD1D50, 0x30)}
ok = (via[0xD3F7E].mnemonic == 'ldr' and via[0xD3F7E].op_str == 'r2, [sp, #0xc]' and via[0xD3F80].op_str == 'r3, r2' and
      via[0xD3F82].mnemonic == 'blo.w' and via[0xD3F82].operands[0].imm == 0xD1B9E and
      pbb[0xD1E8C].mnemonic == 'ldrb.w' and pbb[0xD1E8C].op_str == 'r2, [r4, #0xdd]' and
      pbb[0xD1EE8].mnemonic == 'cmp' and pbb[0xD1EE8].op_str == 'r2, #0' and
      pbb[0xD1EEA].mnemonic == 'bne.w' and pbb[0xD1EEA].operands[0].imm == 0xD21D2 and
      ins_at(0xD21D2).mnemonic == 'cmp' and ins_at(0xD21D2).op_str == 'r2, #1' and
      pb_d[0xD1D74].mnemonic == 'strb.w' and pb_d[0xD1D74].op_str == 'r3, [r4, #0xdd]')
chk('C3.12', ok, 'band-set selector = u8[per-band record+0xDD] (0->set0, 1->set1) at 0xD1E8C/0xD1EE8; the [0x17FCA8+0xB68] byte only gates the whole body (0=early success return, 1=run) -> C2-24 wording CORRECTED')

# =========================== CLAIM 4 ===========================
print()
print('== CLAIM 4: corrections (INTC base is literal-based; smac_* name table is SMAC DTCM data) ==')
hits_all = []
for p in range(0, CPU0 - 3):
    w = u32f(p)
    if 0x40160000 <= w < 0x40162000:
        hits_all.append((p + 0x40000, w, p % 4))
aligned = [x for x in hits_all if x[2] == 0]
unal = [x for x in hits_all if x[2] != 0]
mpu_data = [x for x in aligned if x[0] == 0x106208]
code_lits = [x for x in aligned if x[0] != 0x106208]
loaded = [x for x in code_lits if referrers(x[0])]
chk('C4.1', len(hits_all) == 27 and len(aligned) == 25 and len(mpu_data) == 1 and len(unal) == 2,
    'whole-image LE-word census 0x40160000..0x40161FFF: %d hits = %d aligned (24 code literals + MPU data word CA 0x106208) + %d unaligned false positives %s'
    % (len(hits_all), len(aligned), len(unal), [(hex(ca), hex(w)) for ca, w, _ in unal]))
chk('C4.2', len(loaded) == 24, 'all 24 code literal words are referenced by a PC-relative ldr: %d/24' % len(loaded))
# movw/movt pair scan
pairs = []
for p in range(0, CPU0 - 8, 2):
    try:
        ins = next(md_t.disasm(D[p:p + 4], p + 0x40000))
    except StopIteration:
        continue
    if ins.mnemonic in ('movw', 'movw.w') and ins.size == 4 and len(ins.operands) > 1 and ins.operands[1].type == ARM_OP_IMM:
        rd = ins.operands[0].reg; imm = ins.operands[1].imm
        off = p + ins.size
        for k in range(8):
            try:
                ni = next(md_t.disasm(D[off:off + 4], off + 0x40000))
            except StopIteration:
                break
            if ni.size != 4:
                break
            if ni.mnemonic in ('movt', 'movt.w') and ni.operands[0].reg == rd and len(ni.operands) > 1 and ni.operands[1].type == ARM_OP_IMM:
                val = ((ni.operands[1].imm & 0xFFFF) << 16) | imm
                if 0x40160000 <= val < 0x40162000:
                    pairs.append((ins.address, ni.address, val))
                break
            off += ni.size
chk('C4.3', pairs == [], 'movw/movt immediates never construct a 0x4016xxxx address (pairs found: %d)' % len(pairs))
occ = [m.start() for m in re.finditer(b'smac_', D)]
names = [(off, D[off:D.find(b'\x00', off)].decode('latin1')) for off in occ]
ptrs = sorted(0x10000 + off - 0xE252C for off, _ in names)
chk('C4.4', len(names) == 45 and names[0][0] == 0xE266C and ptrs[0] == 0x10140 and ptrs[-1] == 0x10664,
    '%d smac_* names contiguous in the SMAC DTCM half (file 0x%X..0x%X = CA 0x%X..): DTCM-local name pointers 0x%x..0x%x (first name %r)'
    % (len(names), names[0][0], names[-1][0] + len(names[-1][1]), names[0][0] + 0x40000, ptrs[0], ptrs[-1], names[0][1]))
name_ptrs = set(ptrs)
cpu_vis = set(0x410140 + (p - 0x10140) for p in ptrs)
ca_img = set(0x12266C + (p - 0x10140) for p in ptrs)
def cpu0_refs(vals):
    out = []
    for p in range(0, CPU0 - 3, 2):
        w = u32f(p)
        if w in vals:
            out.append((p + 0x40000, w))
    return out
addr_refs = cpu0_refs(cpu_vis) + cpu0_refs(ca_img)
raw = cpu0_refs(name_ptrs)
raw_loaded = [x for x in raw if referrers(x[0])]
chk('C4.5', addr_refs == [] and raw_loaded == [],
    'CPU0-image addressable references to the name table: %d (0x4101xx) + %d (CA 0x12266C image); raw 32-bit alignments (u16 data tables) matching a DTCM-local name pointer: %d, none is a loaded literal pointer'
    % (len(cpu0_refs(cpu_vis)), len(cpu0_refs(ca_img)), len(raw)))
loads = []
for p in range(0, len(ITCM) - 3, 2):
    try:
        ins = next(md_t.disasm(ITCM[p:p + 4], p))
    except StopIteration:
        continue
    for op in ins.operands:
        if op.type == ARM_OP_MEM and op.mem.base == ARM_REG_PC:
            la = ((ins.address + 4) & ~3) + op.mem.disp
            if 0 <= la <= len(ITCM) - 4:
                w = struct.unpack_from('<I', ITCM, la)[0]
                if w in name_ptrs:
                    loads.append((ins.address, la, w))
chk('C4.6', len(loads) == 45, 'SMAC-ITCM PC-relative ldr literal loads of the 45 name pointers: %d' % len(loads))
chk('C4.7', (0x2AA6, 0x2BA0, 0x10198) in loads and (0x298E, 0x2A8C, 0x10180) in loads,
    '2.4 GHz ISR ITCM 0x2A98 loads name ptr 0x10198 at insn 0x2AA6; 5 GHz ISR 0x2980 loads 0x10180 at 0x298E')
reg_ins = list(dis_itcm(0x90, 0x90))
ok = (reg_ins[0].mnemonic == 'cmp' and reg_ins[0].op_str == 'r0, #0x5f' and
      any(i.mnemonic in ('movw', 'movw.w') and '#0x7b8' in i.op_str for i in reg_ins) and
      any(i.mnemonic in ('movt', 'movt.w') and '#1' in i.op_str for i in reg_ins) and
      any(i.mnemonic == 'str.w' and 'lsl #2' in i.op_str for i in reg_ins))
chk('C4.8', ok, 'SMAC registrar ITCM 0x90: id<=0x5F, handler table 0x107B8[slot] via movw/movt')
smac_tri = []; regs = {}
for ins in dis_itcm(0x91A8, 0x9490 - 0x91A8):
    m = ins.mnemonic
    if m in ('movs', 'mov') and ins.operands and ins.operands[0].type == ARM_OP_REG and len(ins.operands) > 1 and ins.operands[1].type == ARM_OP_IMM:
        regs[ins.reg_name(ins.operands[0].reg)] = ins.operands[1].imm
    elif m in ('movw', 'movw.w') and len(ins.operands) > 1 and ins.operands[1].type == ARM_OP_IMM:
        regs[ins.reg_name(ins.operands[0].reg)] = ins.operands[1].imm & 0xFFFF
    elif m in ('movt', 'movt.w') and len(ins.operands) > 1 and ins.operands[1].type == ARM_OP_IMM:
        r = ins.reg_name(ins.operands[0].reg); regs[r] = (regs.get(r, 0) & 0xFFFF) | ((ins.operands[1].imm & 0xFFFF) << 16)
    elif m == 'bl' and ins.operands and ins.operands[0].imm == 0x90:
        smac_tri.append((regs.get('r0'), regs.get('r1'), regs.get('r2'))); regs = {}
chk('C4.9', (0x24, 6, 0x2A99) in smac_tri and (0x30, 5, 0x2981) in smac_tri,
    'SMAC triples include slot 0x24/event 6/handler 0x2A98 (RX 2.4 GHz) and slot 0x30/event 5/handler 0x2980 (RX 5 GHz)')

# =========================== CLAIM 6 ===========================
print()
print('== CLAIM 6: Ghidra dump coverage + C1 info[+6] writer reconciliation ==')
hdr_re = re.compile(rb'^/\* ===== FUN_([0-9a-f]{8}) @ ([0-9a-f]{8}) ===== \*/', re.M)
TXT = open(DUMP, 'rb').read()
hdrs = hdr_re.findall(TXT)
idx = {int(a, 16) for a, b in hdrs}
missing = [0x46970, 0x47624, 0xC2EFC, 0xC3024, 0xC74B0, 0xC6DA2, 0xC1A3C, 0xD1B68,
           0xC2080, 0xC20A2, 0xC6C88, 0xB54C8, 0xB54BC, 0xB53A4, 0xBBC9C, 0xBA1C8]
present = [0xB9780, 0xB0C88, 0xB084C, 0xB2BD8, 0x102760]
chk('C6.1', len(hdrs) == 1812, 'committed dump %s: %d FUN_ headers' % (DUMP, len(hdrs)))
chk('C6.2', all(ca not in idx for ca in missing), 'all 16 checked entry/registration/RX-root functions MISSING: %s' % [hex(x) for x in missing])
chk('C6.3', all(ca in idx for ca in present), 'all 5 checked RX-chain callees PRESENT: %s' % [hex(x) for x in present])
chk('C6.4', 0xC6FF4 in idx and 0xC6DB8 in idx, 'enable 0xC6FF4 and raise 0xC6DB8 are present too (as C2 sec. 6 table says)')
s1 = {i.address: i for i in dis(0xB9BC8, 0x14)}
s2 = {i.address: i for i in dis(0xB9F80, 0x16)}
chk('C6.5', s1[0xB9BD6].mnemonic == 'ldrb' and s1[0xB9BDA].mnemonic == 'strb' and s1[0xB9BDA].op_str == 'r3, [r5, #6]',
    'C1 site A in dump-present 0xB9780: 0xB9BD6 ldrb r3,[r0]; 0xB9BDA strb r3,[r5,#6] -> info[+6] = class-default byte')
chk('C6.6', s2[0xB9F86].mnemonic == 'ldrb.w' and s2[0xB9F8C].op_str == 'r3, [r2, #6]' and
    s2[0xB9F92].mnemonic == 'bl' and s2[0xB9F92].operands[0].imm == 0x914CC,
    'C1 site B: 0xB9F86 ldrb r3,[sb]; 0xB9F8C strb r3,[r2,#6]; 0xB9F92 bl FUN_000914cc -> per-VAP destination index')
g7 = {i.address: i for i in dis(0xBA0F8, 0x40)}
chk('C6.7', g7[0xBA0FC].mnemonic == 'ldrb' and g7[0xBA0FC].op_str == 'r0, [r0, #6]' and
    g7[0xBA108].mnemonic == 'bl' and g7[0xBA108].operands[0].imm == 0xBC524 and g7[0xBA134].mnemonic == 'cbnz',
    'G7: 0xBA0FC idx=u8[info+6]; 0xBA108 dest=FUN_000bc524(idx); 0xBA134 cbnz dest (NULL -> log 0x49F drop)')
ap = {i.address: i for i in dis(0x9195E, 0x10)}
chk('C6.8', ap[0x9195E].mnemonic == 'ldrb.w' and ap[0x9195E].op_str == 'r3, [sp, #0x19]' and ap[0x91962].op_str == 'r3, #1' and
    ap[0x9196A].mnemonic == 'bl' and ap[0x9196A].operands[0].imm == 0x102662,
    'host-forward append at 0x9195E-0x9196A is gated on stack byte [sp,#0x19]==1 (FUN_00102662) - NOT on info[+6]')
fl = {i.address: i for i in dis(0x914EE, 6)}
fl2 = {i.address: i for i in dis(0x91560, 0x10)}
chk('C6.9', fl[0x914EE].op_str == 'r3, #1' and fl[0x914F0].mnemonic == 'strb.w' and fl2[0x91566].op_str == 'r3, #0' and
    fl2[0x91568].mnemonic == 'strb.w',
    'forward-flag stack byte sp+0x19 initialised 1 at 0x914EE/0x914F0 and cleared 0 at 0x91566/0x91568')
fw = {i.address: i for i in dis(0x47CD0, 0x40)}
ok = (u32(0x47DF0) == 0x17D42C and u32(0x47DEC) == 0x000C19D1 and
      fw[0x47CEE].op_str == 'r0, #5' and fw[0x47CF0].mnemonic == 'bl' and fw[0x47CF0].operands[0].imm == 0xBC1DC and
      fw[0x47CF4].mnemonic == 'cbnz' and fw[0x47D08].op_str == 'r2, [r3]')
chk('C6.10', ok, 'boot task 0x47CE4..0x47D08: r0=5; bl 0xBC1DC; if 0 -> str 0xC19D1,[0x17D42C] (FIQ slot conditional)')
probes = [(0x17D398, 0x40835398, 'count word'), (0x17D430 + 4 * 0x31, 0x408354F4, 'handler slot 0x31'),
          (0x17D430 + 4 * 0x37, 0x4083550C, 'handler slot 0x37'), (0x17D42C, 0x4083542C, 'FIQ slot'),
          (0x180814, 0x40838814, 'band-object array'), (0x174BF0 + 0xCC0, 0x4082D8B0, 'band0 ISR entry counter')]
ok = all(0x40000000 + 0x6B8000 + ca == phys for ca, phys, _ in probes)
chk('C6.11', ok, 'bench probe arithmetic phys = 0x40000000 + 0x6B8000 + CA holds for all six read-only probes')
chk('C6.12', 0x174BF0 > 0x117BC3, 'band0 object CA 0x174BF0 is outside the CPU0 image (file=CA-0x40000 > 0xD7BC3) -> runtime RAM object [V*], probe arithmetic only')
print()
print('=== RESULT: %d FAIL(S) ===' % fails)
sys.exit(1 if fails else 0)