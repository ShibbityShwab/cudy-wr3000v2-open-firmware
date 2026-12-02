#!/usr/bin/env python3
"""V-C1 independent re-derivation KATs for TrackC-1 (adversarial verifier).

Reads the pinned FIRMWARE.bin in place; no device, no writes.
Run from the repo root with the provisioned venv:
  .provision-venv/bin/python opensource/docs/incoming/wifi-emission-control/next/verification/tools/v_c1_verify.py

It re-derives, with capstone only, the instruction sites and byte-count censuses the
V-C1 report cites. PASS/FAIL per check; exit code 0 only if every check passes.
"""
import hashlib, struct, sys
from capstone import *
from capstone.arm import ARM_OP_MEM

FW = '/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin'
SHA = '7fc87e2051e80b5e3935a9481d666aefb8426efe7e7bcb3ec5ede352c3ef311b'
CPU0_END = 0xD7BC4
CA = 0x40000
data = open(FW, 'rb').read()
CPU0 = data[:CPU0_END]
ITCM = data[CPU0_END:0xE252C]

fails = []
def check(name, cond, detail=''):
    print(('PASS ' if cond else 'FAIL ') + name + (('  [' + detail + ']') if detail else ''))
    if not cond: fails.append(name)

md = Cs(CS_ARCH_ARM, CS_MODE_THUMB); md.detail = True

def win(buf, baseaddr, start, n):
    out = []
    for ins in md.disasm(buf[start - baseaddr:start - baseaddr + 4 * n], start):
        out.append((ins.mnemonic, ins.op_str))
        if len(out) == n: break
    return out

def seq(name, buf, baseaddr, start, expected):
    got = win(buf, baseaddr, start, len(expected))
    ok = len(got) == len(expected)
    if ok:
        for (em, eo), (gm, go) in zip(expected, got):
            if not (gm == em and all(s in go for s in eo)):
                ok = False; break
    check(name, ok, '; '.join('%s %s' % x for x in got[:4]))

def word(ca):
    return struct.unpack_from('<I', data, ca - CA)[0]

def words(buf, baseaddr, value):
    pat = struct.pack('<I', value); hits = []; i = 0
    while True:
        j = buf.find(pat, i)
        if j < 0: break
        hits.append(j + baseaddr); i = j + 1
    return hits

def has_mem_disp(ins, target):
    try:
        for op in ins.operands:
            if op.type == ARM_OP_MEM and op.mem.disp == target:
                return True
    except Exception:
        pass
    return False

# ---------- 0. pin ----------
check('pin size 928920 B', len(data) == 928920, str(len(data)))
check('pin sha256', hashlib.sha256(data).hexdigest() == SHA)

# ---------- 1. info[+6] writers and the forward decision ----------
# site A: 0xB9BD6 ldrb r3,[r0]; mov r0,r4; 0xB9BDA strb r3,[r5,#6]
seq('siteA class-default info[+6] store @0xB9BDA', CPU0, CA, 0xB9BD6, [
    ('ldrb', ['r3, [r0]']), ('mov', ['r0, r4']), ('strb', ['r3, [r5, #6]'])])
# site B: 0xB9F86 ldrb r3,[r9]; 0xB9F8C strb r3,[r2,#6]; 0xB9F90 add r2,sp,#0x60; 0xB9F92 bl 0x914cc
seq('siteB per-VAP override info[+6] store+914CC @0xB9F8C/0xB9F92', CPU0, CA, 0xB9F86, [
    ('ldrb.w', ['r3, [sb]']), ('mov', ['r1, sb']), ('strb', ['r3, [r2, #6]']),
    ('mov', ['r0, r8']), ('add', ['r2, sp, #0x60']), ('bl', ['#0x914cc'])])
# info = FUN_40cba(node) = FUN_409ea(node)+0xC
seq('info resolver FUN_40cba = payload+0xC', CPU0, CA, 0x40CBA, [
    ('push', ['{r3, lr}']), ('cbnz', ['r0']), ('movs', ['r0, #0']), ('pop', ['{r3, pc}']),
    ('bl', ['#0x409ea']), ('cmp', ['r0, #0']), ('beq', ['#0x40cbe']), ('adds', ['r0, #0xc'])])
# flag init / clear / set in FUN_914CC
seq('forward flag init=1 @0x914EE', CPU0, CA, 0x914EE, [
    ('movs', ['r3, #1']), ('strb.w', ['r3, [sp, #0x19]'])])
seq('forward flag clear=0 @0x91566', CPU0, CA, 0x91566, [
    ('movs', ['r3, #0']), ('strb.w', ['r3, [sp, #0x19]'])])
seq('forward flag set=1 @0x91802', CPU0, CA, 0x91802, [
    ('movs', ['r3, #1']), ('strb.w', ['r3, [sp, #0x19]'])])
# early drop log 0x7D7 if FUN_961ae(vap)==0 or [vap+0x4B8]==0
seq('914CC early drop: [vap+0x4B8] + 961ae(vap) + log 0x7D7', CPU0, CA, 0x914D4, [
    ('ldrb', ['r0, [r1]']), ('mov', ['fp, r1']), ('str', ['r2, [sp, #0x14]']), ('bl', ['#0x961ae'])])
seq('914CC drop gate @0x91500-0x9151E', CPU0, CA, 0x91500, [
    ('ldr.w', ['sb, [fp, #0x4b8]']), ('mov', ['sl, r0']), ('cmp.w', ['sb, #0']), ('beq', ['#0x9150e'])])
check('914CC drop log id 0x7D7 @0x9151A',
      win(CPU0, CA, 0x9151A, 1)[0] == ('movw', 'r1, #0x7d7'))
# append gated on flag==1 into L2 (sp+0x60)
seq('L2 append gated on sp+0x19 @0x9195E-0x9196A', CPU0, CA, 0x9195E, [
    ('ldrb.w', ['r3, [sp, #0x19]']), ('cmp', ['r3, #1']), ('bne', ['#0x9196e']),
    ('ldr', ['r1, [sp, #0x14]']), ('mov', ['r0, r6']), ('bl', ['#0x102662'])])
# G7: second loop pops the same L2 at sp+0x60; idx=u8[info+6]; dest 0xBC524; 0x49F drop
seq('G7 loop head pops L2 sp+0x60 @0xBA0B6', CPU0, CA, 0xBA0B6, [
    ('ldr', ['r3, [sp, #0x60]']), ('cmp', ['r3, r7']), ('beq.w', ['#0xb987e'])])
seq('G7 idx=u8[info+6] @0xBA0FC', CPU0, CA, 0xBA0F8, [
    ('ldrh.w', ['fp, [r0, #0x11]']), ('ldrb', ['r0, [r0, #6]'])])
seq('G7 dest resolver call + 0x49F drop @0xBA108/0xBA134', CPU0, CA, 0xBA108, [
    ('bl', ['#0xbc524'])])
check('G7 0x49F null-dest drop @0xBA134-0xBA13E',
      win(CPU0, CA, 0xBA134, 1)[0] == ('cbnz', 'r0, #0xba144') and
      win(CPU0, CA, 0xBA138, 1)[0] == ('movw', 'r1, #0x49f'))
# L1 (sp+0xA0) drained before L2 (sp+0x60) is checked; only then 0xBA0A0
seq('builder checks L1(0xA0) then L2(0x60) then G7 @0xB986C-0xB987A', CPU0, CA, 0xB986C, [
    ('ldr', ['r3, [sp, #0xa0]']), ('add', ['r0, sp, #0xa0']),
    ('cmp', ['r3, r0']), ('bne', ['#0xb98b4']),
    ('ldr', ['r3, [sp, #0x60]']), ('add', ['r7, sp, #0x60']),
    ('cmp', ['r3, r7']), ('bne.w', ['#0xba0a0'])])
# class source: u8[info+4] -> FUN_f4b58 -> u8[rec+5] -> FUN_961ae -> first byte
seq('class from u8[info+4] @0xB9A92', CPU0, CA, 0xB9A92, [
    ('ldrb.w', ['r8, [r5, #4]'])])
seq('class remap FUN_f4b58 @0xB9BA2-0xB9BAC', CPU0, CA, 0xB9BA2, [
    ('add.w', ['r3, r6, #0x1a00']), ('ldr', ['r0, [r3]']),
    ('add', ['r2, sp, #0x30']), ('mov', ['r1, r8']), ('bl', ['#0xf4b58'])])
seq('class index = u8[rec+5] @0xB9BD0', CPU0, CA, 0xB9BD0, [
    ('ldrb.w', ['sb, [r3, #5]'])])
seq('FUN_961ae tail-call to FUN_fe578(0,class)', CPU0, CA, 0x961AE, [
    ('mov', ['r1, r0']), ('movs', ['r0, #0']), ('b.w', ['#0xfe578'])])
# per-VAP object lookup = FUN_fe578(0, u8[bank + idx]), bank = FUN_a4fc8(0, band) = 0x15CA08+0x1B68*band
seq('per-VAP loop base object r6 = FUN_a4fc8(dev[0],dev[1]) @0xB97A8', CPU0, CA, 0xB97A8, [
    ('ldrb', ['r1, [r3, #1]']), ('ldrb', ['r0, [r3]']), ('str', ['r3, [sp, #8]']),
    ('bl', ['#0xa4fc8']), ('mov', ['r6, r0'])])
seq('per-VAP lookup FUN_fe578(0, u8[r6+r8]) @0xB9F0E', CPU0, CA, 0xB9F0E, [
    ('ldrb.w', ['r1, [r6, r8]']), ('movs', ['r0, #0']), ('bl', ['#0xfe578']), ('mov', ['sb, r0'])])
seq('FUN_a4fc8 returns bank = 0x15CA08 + 0x1B68*band', CPU0, CA, 0xA4FE2, [
    ('movw', ['r1, #0x1b68']), ('ldr', ['r0, [pc, #0xc]']), ('mla', ['r0, r1, r3, r0'])])
check('FUN_a4fc8 bank literal @0xA4FF4 = 0x0015CA08', word(0xA4FF4) == 0x0015CA08, hex(word(0xA4FF4)))
check('vap-count byte is u8[r6+0x12] @0xB9EC8',
      win(CPU0, CA, 0xB9EC8, 1)[0] == ('ldrb', 'r3, [r6, #0x12]'))

# ---------- 2. SMAC RX-complete ISR path ----------
seq('2G RX-complete ISR @ITCM 0x2A98: ring 0x129A8 / band ctx 0x118B0', ITCM, 0, 0x2A98, [
    ('push', ['{r4, r5, r6, r7, lr}']), ('movw', ['r4, #0x18b0']), ('movw', ['r5, #0x29a8']),
    ('movs', ['r2, #0']), ('movs', ['r1, #0x18']), ('ldr', ['r0, [pc, #0xf8]']),
    ('sub', ['sp, #0xc']), ('bl', ['#0x28a4']), ('movs', ['r0, #8']),
    ('movt', ['r4, #1']), ('movt', ['r5, #1']), ('ldrb.w', ['r2, [r4, #0xed]'])])
check('2G ISR log-name literal @0x2BA0 = 0x10198 (smac_rx_complete_2g_isr)',
      struct.unpack_from('<I', ITCM, 0x2BA0)[0] == 0x10198)
check('2G ISR ring cursor @0x2ABC = u8[ring+0x8F0]',
      win(ITCM, 0, 0x2ABC, 1)[0] == ('ldrb.w', 'r1, [r5, #0x8f0]'))
check('2G ISR publishes slot ptr @0x2B18 = [ring+0xCC4] (DTCM 0x1366C)',
      win(ITCM, 0, 0x2B18, 1)[0] == ('str.w', 'r6, [r5, #0xcc4]'))
check('2G ISR callback load @0x2B2A = [ring+0xCCC+4*idx] (table 0x13674)',
      win(ITCM, 0, 0x2B26, 3)[1] == ('ldr.w', 'r3, [r3, #0xccc]'))
check('2G ISR bandctx arg literal @0x2BA8 = 0x1199C',
      struct.unpack_from('<I', ITCM, 0x2BA8)[0] == 0x1199C)
seq('5G RX-complete ISR @ITCM 0x2980', ITCM, 0, 0x2980, [
    ('push', ['{r4, r5, r6, r7, lr}']), ('movw', ['r4, #0x18b0']), ('movw', ['r5, #0x29a8']),
    ('movs', ['r2, #1']), ('movs', ['r1, #0x18'])])
check('5G ISR slot ptr @0x2A00 = [ring+0xCC8] (DTCM 0x13670)',
      win(ITCM, 0, 0x2A00, 1)[0] == ('str.w', 'r6, [r5, #0xcc8]'))
check('5G ISR bandctx arg literal @0x2A94 = 0x11CF8',
      struct.unpack_from('<I', ITCM, 0x2A94)[0] == 0x11CF8)
# registration list registers slot 0x24/event 6/handler 0x2A98 and slot 0x30/event 5/handler 0x2980
check('SMAC registration 0x9310-0x931C: r2=0x2A99 r1=6 r0=0x24 bl 0x90',
      win(ITCM, 0, 0x9310, 1)[0] == ('movw', 'r2, #0x2a99') and
      win(ITCM, 0, 0x9314, 1)[0] == ('movs', 'r1, #6') and
      win(ITCM, 0, 0x931A, 1)[0] == ('movs', 'r0, #0x24') and
      win(ITCM, 0, 0x931C, 1)[0] == ('bl', '#0x90'))
check('SMAC registration 0x9320-0x932C: r2=0x2981 r1=5 r0=0x30 bl 0x90',
      win(ITCM, 0, 0x9320, 1)[0] == ('movw', 'r2, #0x2981') and
      win(ITCM, 0, 0x9324, 1)[0] == ('movs', 'r1, #5') and
      win(ITCM, 0, 0x932A, 1)[0] == ('movs', 'r0, #0x30') and
      win(ITCM, 0, 0x932C, 1)[0] == ('bl', '#0x90'))
# callback table slot 0 = 0x4DA1 (Thumb FUN_4DA0): movw @0x9D2C, str @0x9DA6; ring base r2=0x129A8 set @0x9B1A
check('callback init movw 0x4DA1 @0x9D2C', win(ITCM, 0, 0x9D2C, 1)[0] == ('movw', 'r0, #0x4da1'))
check('callback slot0 store [ring+0xCCC] @0x9DA6', win(ITCM, 0, 0x9DA6, 1)[0] == ('str.w', 'r0, [r2, #0xccc]'))
check('ring base 0x129A8 built at 0x9B1A-0x9B22', win(ITCM, 0, 0x9B1A, 1)[0] == ('movw', 'r2, #0x29a8') or
      win(ITCM, 0, 0x9B1A, 1)[0] == ('movw', 'r2, #0x6a29'))
# FUN_4DA0 gate
seq('FUN_4DA0 prologue: per-link slot ptr + entry from u32[0x12230+4*band]', ITCM, 0, 0x4DA4, [
    ('movw', ['r8, #0x29a8']), ('ldrb', ['r7, [r0]']), ('movt', ['r8, #1']),
    ('lsls', ['r5, r7, #2']), ('add.w', ['r3, r8, r5']), ('ldr.w', ['ip, [r3, #0xcc4]']),
    ('cmp', ['r1, #0']), ('bne.w', ['#0x4fae'])])
seq('FUN_4DA0 5000-poll spin @0x4E54-0x4E8C', ITCM, 0, 0x4E54, [
    ('movw', ['r2, #0x1387']), ('ldrb', ['r1, [r4]']), ('lsls', ['r1, r1, #2']),
    ('add', ['r8, r1']), ('add.w', ['r3, sb, r1']),
    ('ldr.w', ['r7, [r8, #0xcc4]']), ('ldr.w', ['r3, [r3, #0x980]']),
    ('ldrb.w', ['r5, [r3, #0x115]']), ('adds', ['r6, #1']), ('uxtb', ['r5, r5']),
    ('cmp', ['r6, r2']), ('it', ['ls']), ('cmpls', ['r5, #1']), ('beq', ['#0x4e6a']),
    ('cmp', ['r5, #0']), ('bne.w', ['#0x4fae']), ('movs', ['r2, #1']),
    ('strb.w', ['r2, [r3, #0x114]']), ('ldr', ['r0, [r3, #0x40]']),
    ('str', ['r0, [r4, #0x10]']), ('cmp', ['r0, #0'])])
check('FUN_4DA0 NULL +0x40 bare return @0x4E8C', win(ITCM, 0, 0x4E8C, 1)[0] == ('beq.w', '#0x4fae'))
check('FUN_4DA0 bare-return epilogue @0x4FAE', win(ITCM, 0, 0x4FAE, 1)[0] == ('pop.w', '{r4, r5, r6, r7, r8, sb, sl, pc}'))
# teardown writes +0x114=0
seq('SMAC teardown +0x114=0 @0x3FDE-0x3FF2', ITCM, 0, 0x3FDE, [
    ('movw', ['r3, #0x18b0']), ('movs', ['r2, #0']), ('ldrb', ['r1, [r4]']),
    ('movt', ['r3, #1']), ('add.w', ['r3, r3, r1, lsl #2']),
    ('ldr.w', ['r3, [r3, #0x980]']), ('strb.w', ['r2, [r3, #0x114]'])])

# ---------- 3. exact-value census ----------
expect_counts = {
    0x4129A8: 0, 0x413674: 0, 0x412ECC: 0, 0x41366C: 0, 0x41322C: 0, 0x417800: 0, 0x417C00: 0,
    0x416400: 2, 0x416404: 1, 0x416480: 4, 0x4166B0: 1, 0x416800: 1, 0x410000: 3}
for v, n in expect_counts.items():
    hs = words(CPU0, CA, v)
    check('CPU0 exact word 0x%08X count=%d' % (v, n), len(hs) == n, ','.join(hex(x) for x in hs))
check('CPU0 exact word 0x416404 site @CA 0x47DB8', words(CPU0, CA, 0x416404) == [0x47DB8])
check('CPU0 exact word 0x416480 sites', words(CPU0, CA, 0x416480) == [0x46DE4, 0x5E9B8, 0xA3C44, 0xD3C5C],
      ','.join(hex(x) for x in words(CPU0, CA, 0x416480)))
# only per-link +0x115 store is the boot strh 0x0100 @0xD3BF2; publish of &entry+0x40 @0xD3BFA
seq('per-link init @0xD3BE6-0xD3C0A: +0x114/+0x115=0x0100, publish &+0x40/+0x114/+0x115', CPU0, CA, 0xD3BE6, [
    ('mov.w', ['r3, #0x118']), ('mla', ['r2, r3, r2, sb']), ('mov.w', ['r3, #0x100']),
    ('strh.w', ['r3, [r2, #0x114]']), ('add.w', ['r3, r2, #0x40']),
    ('str.w', ['r3, [r4, #0x688]']), ('add.w', ['r3, r2, #0x114']),
    ('addw', ['r2, r2, #0x115']), ('str.w', ['r3, [r4, #0x694]']),
    ('str.w', ['r2, [r4, #0x698]'])])
check('per-link boot base literal @0xD3C5C = 0x00416480', word(0xD3C5C) == 0x00416480)
# SMAC: no store with displacement 0x115 anywhere; exactly two +0x114 stores (0,1)
disp115_stores = []; disp114_stores = []
for off in range(0, len(ITCM) - 3):
    for ins in md.disasm(ITCM[off:off + 4], off, count=1):
        if ins.mnemonic.startswith(('str', 'vst')):
            for target, acc in ((0x115, disp115_stores), (0x114, disp114_stores)):
                if has_mem_disp(ins, target) and '[sp' not in ins.op_str:
                    acc.append((off + 0, ins.mnemonic, ins.op_str))
        break
check('SMAC ITCM: zero stores to displacement 0x115', len(disp115_stores) == 0,
      '; '.join('%x %s %s' % s for s in disp115_stores))
check('SMAC ITCM: only +0x114 stores @0x3FF2(0) and @0x4E82(1)',
      sorted(a for a, m, o in disp114_stores) == [0x3FF2, 0x4E82],
      '; '.join('%x %s %s' % s for s in disp114_stores))
# CPU0: dev+0x688 has exactly one store and no loads; +0x694 one store, no loads
d688 = []; d694 = []; d698 = []
for off in range(0, len(CPU0) - 4, 2):
    for ins in md.disasm(CPU0[off:off + 4], off, count=1):
        try:
            ops = ins.operands
        except Exception:
            ops = []
        for op in ops:
            if op.type == ARM_OP_MEM:
                if op.mem.disp == 0x688: d688.append((off + CA, ins.mnemonic, ins.op_str))
                if op.mem.disp == 0x694: d694.append((off + CA, ins.mnemonic, ins.op_str))
                if op.mem.disp == 0x698: d698.append((off + CA, ins.mnemonic, ins.op_str))
        break
check('CPU0 +0x688: one store, no loads', [x for x in d688 if x[1].startswith('str')] == [(0xD3BFA, 'str.w', 'r3, [r4, #0x688]')] and
      [x for x in d688 if not x[1].startswith('str')] == [], '; '.join(map(str, d688)))
check('CPU0 +0x694: one store @0xD3C06, no loads', d694 == [(0xD3C06, 'str.w', 'r3, [r4, #0x694]')], '; '.join(map(str, d694)))
check('CPU0 +0x698: store @0xD3C0A; other hits are a mid-instruction false positive and an unrelated u16 ldrh',
      any(x[0] == 0xD3C0A for x in d698) and all(x[0] in (0xD3C0A, 0x98106, 0xC4C0A) for x in d698),
      '; '.join(map(str, d698)))
# FUN_101d56: no store with base r6 (info) in its body
bad = []
off = 0x101D56
while off < 0x101F0A:
    ins = None
    for cand in md.disasm(CPU0[off:off + 4], off, count=1):
        ins = cand; break
    if ins is None:
        off += 2; continue
    if ins.mnemonic.startswith('str'):
        try:
            op1 = ins.operands[1]
            base = ins.reg_name(op1.mem.base)
        except Exception:
            base = None
        if base == 'r6':
            bad.append((off + CA, ins.mnemonic, ins.op_str))
    off += ins.size
check('FUN_101d56 (0x101D56..0x101F0A) has no store through info (r6)', bad == [], str(bad))
# prior-claim corrections: 0x5308A / 0xD478A write byte 1 at *[dev+0x6D8] offset 0 (not +0x115)
seq('0x53050 load / 0x5308A write: through *([r7+0x6D8]) at offset 0', CPU0, CA, 0x53050, [
    ('ldr.w', ['fp, [r7, #0x6d8]'])])
check('0x5308A strb r8,[fp] (offset 0, not +0x115)',
      win(CPU0, CA, 0x5308A, 1)[0] == ('strb.w', 'r8, [fp]'))
check('0xD4782/0xD478A: load [r4+0x6D8], strb r2,[r3] at offset 0',
      win(CPU0, CA, 0xD4782, 1)[0] == ('ldr.w', 'r3, [r4, #0x6d8]') and
      win(CPU0, CA, 0xD478A, 1)[0] == ('strb', 'r2, [r3]'))
# FUN_101d56 does not re-set info[6]; the 0x101F54/5A u16 stores are in the NEXT function (0x101F0C)
check('0x101F54/0x101F5A strh stores are in FUN_101F0C, not FUN_101D56',
      win(CPU0, CA, 0x101F0C, 1)[0] == ('push', '{r3, r4, r5, r6, r7, lr}') and
      win(CPU0, CA, 0x101F54, 1)[0] == ('strh', 'r3, [r6]'))
# 0x186C-0x919? no. verify 0xC1E44 copy helper signature (dst,len,src): r4=r1; mov r1,r2
seq('copy helper 0xC1E44(dst,len,src)', CPU0, CA, 0xC1E44, [
    ('push', ['{r4, lr}']), ('mov', ['r4, r1']), ('cmp', ['r3, r4']), ('mov', ['r1, r2'])])

# ---------- 5. FUN_8f77c auth block and its +0x501 gate ----------
seq('FUN_581c8 -> FUN_943ac(0) -> literal 0x170E28 (chip instance)', CPU0, CA, 0x581C8, [
    ('push', ['{r3, r4, r5, lr}']), ('mov', ['r5, r0']), ('bl', ['#0x943ac']), ('mov', ['r4, r0'])])
seq('FUN_943ac(0) returns 0x170E28 (r0 = literal at 0x943C8)', CPU0, CA, 0x943AC, [
    ('push', ['{r3, lr}']), ('mov', ['r2, r0']), ('cbz', ['r0']), ('movs', ['r1, #0x6d']),
    ('ldr', ['r0, [pc, #0xc]']), ('bl', ['#0x41f90']), ('movs', ['r0, #0']), ('pop', ['{r3, pc}']),
    ('ldr', ['r0, [pc, #8]']), ('b', ['#0x943bc'])])
check('literal @0x943C8 = 0x00170E28', word(0x943C8) == 0x00170E28)
seq('FUN_fddd8 = same 0x170E28 getter (used for chip init r5)', CPU0, CA, 0xFDDD8, [
    ('push', ['{r3, r4, r5, lr}']), ('mov', ['r5, r0']), ('bl', ['#0x943ac']), ('mov', ['r4, r0'])])
check('gate byte = chip+0x501: ldrb @0x8F800 + bit1 test lsls #0x1e @0x8F804 / bpl',
      win(CPU0, CA, 0x8F800, 1)[0] == ('ldrb.w', 'r3, [r3, #0x501]') and
      win(CPU0, CA, 0x8F804, 1)[0] == ('lsls', 'r2, r3, #0x1e') and
      win(CPU0, CA, 0x8F806, 1)[0] == ('bpl', '#0x8f82e'))
seq('auth block FC=0xB0 / len>0x1D @0x8F874-0x8F884', CPU0, CA, 0x8F874, [
    ('ldrb', ['r3, [r7]']), ('and', ['r3, r3, #0xf0']), ('cmp', ['r3, #0xb0']),
    ('bne', ['#0x8f82e']), ('ldrh.w', ['r3, [sl, #0x11]']), ('cmp', ['r3, #0x1d']), ('bls.w', ['#0x8f9b6'])])
seq('dup suppression clears flag @0x8F994', CPU0, CA, 0x8F994, [
    ('ldr', ['r3, [sp, #0xc]']), ('strb', ['r0, [r3]']), ('mov', ['r0, r5']), ('bl', ['#0x1024e6'])])
seq('rate/dup flag clear @0x8FA16', CPU0, CA, 0x8FA14, [
    ('movs', ['r7, #0']), ('ldr', ['r3, [sp, #0xc]']), ('strb', ['r7, [r3]'])])
# boot default bit1=1: 0x48628..0x48646, r5 = FUN_fddd8(0) = 0x170E28
seq('chip init r5 = FUN_fddd8(0) @0x48566-0x4856C', CPU0, CA, 0x48566, [
    ('movs', ['r0, #0']), ('bl', ['#0xfddd8']), ('mov', ['r5, r0'])])
seq('boot writes chip+0x501 bit1=1 @0x48628-0x48646', CPU0, CA, 0x48628, [
    ('ldrb.w', ['r3, [r5, #0x501]']), ('strb.w', ['r4, [r5, #0x51d]']),
    ('bfi', ['r3, r4, #0, #1']), ('uxtb', ['r3, r3']), ('orr', ['r3, r3, #2']),
    ('strh.w', ['r2, [r5, #0x502]']), ('strh.w', ['r4, [r5, #0x504]']),
    ('strh.w', ['r4, [r5, #0x506]']), ('strb.w', ['r3, [r5, #0x501]'])])
# host-settable: H2D g0 id1 config event key 0x02C2 -> worker 0x84A44 sets bit1 = body[0]&1
check('config table entry {handler 0x84A45, key 0x02C2} @CA 0x10C8D8/0x10C8DC',
      word(0x10C8D8) == 0x00084A45 and word(0x10C8DC) == 0x000002C2)
seq('key 0x02C2 worker: chip=0x581C8(0) @0x84A5C-0x84A62',
      CPU0, CA, 0x84A5C, [('movs', ['r0, #0']), ('bl', ['#0x581c8']), ('cbnz', ['r0'])])
seq('key 0x02C2 worker sets bit1 @0x84A76-0x84A84', CPU0, CA, 0x84A76, [
    ('ldrb', ['r2, [r5]']), ('ldrb.w', ['r3, [r0, #0x501]']),
    ('and', ['r2, r2, #1']), ('bfi', ['r3, r2, #1, #1']), ('strb.w', ['r3, [r0, #0x501]'])])
check('config table entry {handler 0x43321, key 0x011F} @CA 0x10C338/0x10C33C',
      word(0x10C338) == 0x00043321 and word(0x10C33C) == 0x0000011F)
seq('key 0x011F worker sets bit0 @0x4335A-0x43364', CPU0, CA, 0x4335A, [
    ('ldrb.w', ['r3, [r0, #0x501]']), ('ldrb', ['r2, [r6]']),
    ('bfi', ['r3, r2, #0, #1']), ('strb.w', ['r3, [r0, #0x501]'])])
check('literal @0xBC564 (G7 dest table base) = 0x00170E08', word(0xBC564) == 0x00170E08)
# dest resolver bound 0x12 and 0x170E08 table arithmetic
seq('dest resolver 0xBC524: idx<=0x12, base 0x170E08, u16[+0x6FC]+u32[+0x650+4*idx]', CPU0, CA, 0xBC524, [
    ('push', ['{r3, r4, r5, lr}']), ('mov', ['r5, r0']), ('movs', ['r0, #0']), ('bl', ['#0xfe558']),
    ('cbnz', ['r0']), ('movs', ['r1, #0x94']), ('mov', ['r2, r0'])])
for name, addr, mn, op in [
    ('dest resolver bound cmp r5,#18 @0xBC53E', 0xBC53E, 'cmp', 'r5, #0x12'),
    ('dest resolver ldrh base+0x6FC @0xBC550', 0xBC550, 'ldrh.w', 'r4, [r3, #0x6fc]'),
    ('dest resolver ldr [base+4*idx+0x650] @0xBC554', 0xBC554, 'ldr.w', 'r0, [r5, #0x650]'),
]:
    check(name, win(CPU0, CA, addr, 1)[0] == (mn, op))

# ---------- 6. CPU0 RX producer 0xB53A4 ----------
seq('producer gate + dev+0xCC0 counter @0xB53A4-0xB53C4', CPU0, CA, 0xB53A4, [
    ('push.w', ['{r0, r1, r2, r3, r4, r5, r6, r7, r8, lr}']),
    ('ldr.w', ['r3, [r0, #0x2a0]']), ('mov', ['r4, r0']), ('ldr.w', ['r3, [r3, #0xe8]']),
    ('lsls', ['r3, r3, #0x1d']), ('bmi', ['#0xb53fc']), ('movs', ['r3, #0']),
    ('add', ['r5, sp, #0x10']), ('str', ['r3, [r5, #-0x4]!']),
    ('ldrb.w', ['r3, [r0, #0xcc0]']), ('adds', ['r3, #1']), ('strb.w', ['r3, [r0, #0xcc0]'])])
check('producer descriptor pull @0xB53D0/0xB53D4 = 0xB084C(dev+0x348,&desc,3)',
      win(CPU0, CA, 0xB53CC, 1)[0] == ('mov', 'r1, r5') and
      win(CPU0, CA, 0xB53CE, 1)[0] == ('movs', 'r2, #3') and
      win(CPU0, CA, 0xB53D0, 1)[0] == ('add.w', 'r0, r4, #0x348') and
      win(CPU0, CA, 0xB53D4, 1)[0] == ('bl', '#0xb084c'))
seq('producer g2/id3 message build + 0x102760 post @0xB545E-0xB5492', CPU0, CA, 0xB545E, [
    ('bl', ['#0x409ea']), ('movs', ['r2, #2']), ('ldrb', ['r3, [r0]']),
    ('strb', ['r5, [r0, #7]']), ('bfi', ['r3, r2, #0, #4']), ('strb', ['r3, [r0]']),
    ('movs', ['r3, #3']), ('strb', ['r3, [r0, #6]']), ('ldrb', ['r2, [r4]']),
    ('ldrb', ['r3, [r0, #1]']), ('bfi', ['r3, r2, #4, #4']), ('strb', ['r3, [r0, #1]']),
    ('ldrb', ['r3, [r4, #2]']), ('strb', ['r5, [r0, #8]']), ('strb', ['r3, [r0, #2]']),
    ('movs', ['r3, #0x12']), ('strb', ['r3, [r0, #3]']), ('movs', ['r3, #1']),
    ('str', ['r4, [r0, #0x14]']), ('strb', ['r3, [r0, #0x13]']), ('str', ['r6, [r0, #0xc]']),
    ('strb', ['r5, [r0, #0x1d]']), ('mov', ['r0, r8']), ('bl', ['#0x102760'])])
seq('per-band stub 0xB54BC: dev=[0x180814+0x1C], tail-branch producer', CPU0, CA, 0xB54BC, [
    ('ldr', ['r3, [pc, #4]']), ('ldr', ['r0, [r3, #0x1c]']), ('b', ['#0xb53a4'])])
seq('per-band stub 0xB54C8: dev=[0x180814+8], tail-branch producer', CPU0, CA, 0xB54C8, [
    ('ldr', ['r3, [pc, #4]']), ('ldr', ['r0, [r3, #8]']), ('b', ['#0xb53a4'])])
check('stub literal @0xB54C4 = @0xB54D0 = 0x00180814', word(0xB54C4) == 0x00180814 and word(0xB54D0) == 0x00180814)
# registration WORDS (C1's [U] resolved): handler words stored in per-band init
check('handler word 0x000B54C9 occurs once, @CA 0xD20B8',
      [x + CA for x in words(data, 0, 0x000B54C9)] == [0xD20B8], ','.join(hex(x + CA) for x in words(data, 0, 0x000B54C9)))
check('handler word 0x000B54BD occurs once, @CA 0xD22FC',
      [x + CA for x in words(data, 0, 0x000B54BD)] == [0xD22FC], ','.join(hex(x + CA) for x in words(data, 0, 0x000B54BD)))

print('')
print('RESULT:', 'ALL PASS' if not fails else ('FAILURES: ' + ', '.join(fails)))
sys.exit(0 if not fails else 1)
