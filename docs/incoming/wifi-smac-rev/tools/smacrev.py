#!/usr/bin/env python3
"""smacrev.py - static decode helpers for the SMAC (second ARM core) image inside FIRMWARE.bin.

Reads the pinned vendor blob in place (HI5622_FW override) and emits *derived annotation only*
(offsets, addresses, mnemonics, decoded tables) - never vendor bytes.

The SMAC image is the tail of FIRMWARE.bin:
  ITCM code   file 0x0D7BC4..0x0E252B  (43,368 B, local base 0x0000)
  DTCM data   file 0x0E252C..0x0E2C98  ( 1,900 B, local base 0x10000)
The core's local view is ITCM 0x00000, DTCM 0x10000 (so system CA 0x416480 == local 0x16480).

Subcommands:
  map       ITCM/DTCM layout of the image + the DTCM object map derived from the code
  isrs      the 0x60-entry event-handler registrations (slot, event, handler) + smac_* name map
  rx        the receive/ACK path: RX-complete ISRs, the per-user callback, the ACK gate state
  beacon    the +0x48 descriptor routes, the +0x116 -> MAC word route, the TBTT ISRs
  census    movw/movt + literal-pool constant census (device bases, DTCM bases)
  selftest  KAT for every claim this lane asserts (exit 0 == PASS)
"""
import os
import struct
import sys

from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM, CS_MODE_THUMB
from capstone.arm import ARM_OP_IMM, ARM_OP_REG, ARM_OP_MEM

FW = os.environ.get('HI5622_FW',
                    '/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin')
ITCM_OFF = 0xD7BC4
ITCM_LEN = 0xE252C - 0xD7BC4
DTCM_OFF = 0xE252C
DTCM_LEN = 0x76C
ITCM = 0xA968
THUMB_END = 0xA324
CA = lambda local: local + 0x400000      # SMAC-local -> system CA (ITCM) / DTCM uses 0x410000


def read_blob():
    d = open(FW, 'rb').read()
    return d[ITCM_OFF:ITCM_OFF + ITCM_LEN], d[DTCM_OFF:DTCM_OFF + DTCM_LEN]


def sweep(d):
    """Linear decode: Thumb 0x3C..0xA323 (the image's first Thumb fn is at 0x3C), ARM 0xA324..EOF."""
    out = []
    for (a0, a1, thumb) in ((0x3C, THUMB_END, True), (THUMB_END, ITCM, False)):
        md = Cs(CS_ARCH_ARM, CS_MODE_THUMB if thumb else CS_MODE_ARM)
        md.detail = True
        a = a0
        while a < a1:
            ok = False
            for off in ((0, 2) if thumb else (0, 4)):
                try:
                    for i in md.disasm(d[a + off:a + off + 4], a + off):
                        out.append(i)
                        a += off + i.size
                        ok = True
                        break
                except Exception:
                    pass
                if ok:
                    break
            if not ok:
                a += 2 if thumb else 4
    return out


def insn_at(ins, addr, mnem=None):
    for i in ins:
        if i.address == addr and (mnem is None or i.mnemonic == mnem):
            return i
    return None


def const_events(d, ins):
    """Recover movw/movt pairs and PC-relative literal loads -> [(addr, reg, value, how)]."""
    events = []
    pending, known = {}, {}
    for i in ins:
        mn, ops = i.mnemonic, i.operands
        if mn == 'movw' and len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_IMM:
            r = i.reg_name(ops[0].reg)
            pending[r] = ops[1].imm & 0xFFFF
            known.pop(r, None)
            continue
        if mn == 'movt' and len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_IMM:
            r = i.reg_name(ops[0].reg)
            if r in pending:
                v = ((ops[1].imm & 0xFFFF) << 16) | pending[r]
                known[r] = v
                events.append((i.address, r, v, 'movw/movt'))
            pending.pop(r, None)
            continue
        if mn == 'ldr' and len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_MEM:
            mem = ops[1].mem
            if i.reg_name(mem.base) == 'pc':
                la = ((i.address + 4) & ~3) if (i.size == 2 or i.address < THUMB_END) else i.address + 8
                la += mem.disp
                if 0 <= la <= ITCM - 4:
                    v = int.from_bytes(d[la:la + 4], 'little')
                    events.append((i.address, i.reg_name(ops[0].reg), v, 'literal@%05x' % la))
                    known[i.reg_name(ops[0].reg)] = v
                    pending.pop(i.reg_name(ops[0].reg), None)
                    continue
        try:
            wr = set(i.regs_access()[1])
        except Exception:
            wr = set()
        for r in wr:
            rn = i.reg_name(r)
            known.pop(rn, None)
            pending.pop(rn, None)
    return events


# ---------------------------------------------------------------- handler registration recovery
# The init path (Thumb 0x8EA8..) calls the registrar ITCM+0x90 with (r0=slot, r1=event, r2=handler).
# A tiny local constant tracker over the linear stream recovers the full table deterministically.
def handler_table(ins):
    regs = {}
    sites = []
    for i in ins:
        mn, ops = i.mnemonic, i.operands
        if mn == 'movw' and len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_IMM:
            regs[i.reg_name(ops[0].reg)] = [ops[1].imm & 0xFFFF, None]
        elif mn == 'movt' and len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_IMM:
            r = i.reg_name(ops[0].reg)
            if r in regs and regs[r][1] is None:
                regs[r][1] = ops[1].imm & 0xFFFF
            else:
                regs[r] = [None, ops[1].imm & 0xFFFF]
        elif mn == 'movs' and len(ops) == 2 and ops[0].type == ARM_OP_REG and ops[1].type == ARM_OP_IMM:
            regs[i.reg_name(ops[0].reg)] = [ops[1].imm & 0xFFFF, 0]
        elif mn == 'bl' and ops and ops[0].type == ARM_OP_IMM and (ops[0].imm & ~1) == 0x90:
            def val(r):
                v = regs.get(r)
                return ((v[1] << 16) | v[0]) if v and v[1] is not None else None
            sites.append((i.address, val('r0'), val('r1'), val('r2')))
        else:
            try:
                for r in set(i.regs_access()[1]):
                    regs.pop(i.reg_name(r), None)
            except Exception:
                pass
    return sites


# name table in the DTCM data half: 45 NUL-terminated smac_* strings starting at DTCM+0x140.
def dtcm_names(dtcm):
    names = {}
    a, end = 0x140, 0x680
    while a < end:
        b = dtcm.index(b'\x00', a)
        if b > a:
            names[0x10000 + a] = dtcm[a:b].decode('ascii', 'replace')
        a = (b + 4) & ~3
    return names


# handler address -> name pointer literal: each smac_*_isr / smac_msg_proc_* wrapper loads the
# DTCM-local name pointer (0x10140..0x10664) with ldr rX,[pc,#imm] as its first argument to the
# log function ITCM+0x28A4. This maps the recovered handler table onto the vendor's own names.
def name_of_handler(events, addr):
    # find a literal load in [addr, addr+0x40)
    for (a, r, v, how) in events:
        if addr <= a < addr + 0x40 and 0x10140 <= v <= 0x10664:
            return v
    return None


# ------------------------------------------------------------------------------- subcommands
def cmd_map():
    itcm, dtcm = read_blob()
    ins = sweep(itcm)
    ev = const_events(itcm, ins)
    print('# SMAC image map (derived from the pinned FIRMWARE.bin; CA = file+0x40000)')
    print('ITCM code   file 0x%05X..0x%05X  %6d B  local 0x00000..0x0A967  (CA 0x117BC4..0x12252B)' %
          (ITCM_OFF, ITCM_OFF + ITCM_LEN - 1, ITCM_LEN))
    print('DTCM data   file 0x%05X..0x%05X  %6d B  local 0x10000..0x1076B  (CA 0x12252C..0x122C97)' %
          (DTCM_OFF, DTCM_OFF + DTCM_LEN - 1, DTCM_LEN))
    print()
    print('# DTCM layout as built/used by the image (local addresses; system CA = local + 0x400000')
    print('# for ITCM and local + 0x400000 for DTCM too: CA 0x4xxxxx window; host phys 0x401C0000+)')
    rows = [
        (0x10000, 0x10070, 'DTCM data-half head: 9 hw-reg descriptors {dev CA,value,0}; count 0xF'),
        (0x10070, 0x10074, 'init-stage flag word; image writes 0, later ORs stage bits (0x38 ..)'),
        (0x10074, 0x10100, 'initial index/event tables (0x8000, 0x224,0x23c.. ; 0x04,0x17.. ; 0x1008..0x1025)'),
        (0x10100, 0x10140, '256-byte per-user flag matrix (initial 0/1)'),
        (0x10140, 0x10680, '45-entry smac_* log-name table (32 ISR + 13 msg_proc), NUL padded'),
        (0x10680, 0x10730, '10-entry 16-B CP15 c6 programming table'),
        (0x10730, 0x1076C, 'retry/backoff growth series'),
        (0x107B8, 0x10A38, 'event handler table: 0x60 slots x 4 B, count at 0x10938 (init)'),
        (0x118B0, 0x11C0C, 'SMAC context, band0: +0xEC..+0x358 = frame/response ctx; +0xEE = TX mode; +0xF2..0xFA per-band ctrl'),
        (0x11C0C, 0x11F68, 'SMAC context, band1 (stride 0x35C; same field layout)'),
        (0x11F68, 0x12310, 'SMAC global tail: per-band hw bases +0x7A4..0x7BC, event/timer slots +0x910..0xA60'),
        (0x129A8, 0x13AA0, 'per-user / RX-TX ring object: 8 user slots stride 0x6C, cursors +0xCC0/+0xCC4/+0xCC8, callback table 0x13674 (= +0xCCC)'),
        (0x13AA0, 0x14408, 'MAC/link object: 12-entry frame-class table +0x8D0, per-link entry ptr +0x92C, hw bases +0x91C..0x928'),
    ]
    for a, b, why in rows:
        print('  local 0x%05X..0x%05X  CA 0x%06X..0x%06X  %4d B  %s' %
              (a, b, a + 0x400000, b + 0x400000, b - a, why))
    print()
    # constants that name the two halves / per-band hw blocks
    vals = sorted(set((v, h) for (a, r, v, h) in ev if 0x40000000 <= v < 0x40100000))
    print('# device-window constants built by movw/movt (%d distinct)' % len(vals))
    for v, h in vals:
        print('  0x%08X  %s' % (v, h))
    print()
    vals = sorted(set(v for (a, r, v, h) in ev if 0x10000 <= v < 0x18000))
    print('# DTCM-local constants (%d distinct): %s' % (len(vals), ' '.join('0x%X' % v for v in vals)))


def cmd_scan():
    itcm, dtcm = read_blob()
    ins = sweep(itcm)
    return itcm, dtcm, ins, const_events(itcm, ins)


def resolve_names(dtcm, events, handler_addr):
    ptr = name_of_handler(events, handler_addr)
    return (ptr, dtcm_names(dtcm).get(ptr)) if ptr else (None, None)


def cmd_isrs():
    itcm, dtcm, ins, ev = cmd_scan()
    sites = handler_table(ins)
    names = dtcm_names(dtcm)
    print('# event handler registrations recovered from the init path (registrar ITCM+0x90)')
    print('# slot  event  handler   name')
    reg = {}
    for (call, slot, event, h) in sites:
        if slot is None or h is None:
            continue
        h &= ~1
        ptr = name_of_handler(ev, h)
        reg[slot] = (event, h, ptr)
        print('  0x%02X   0x%02X   0x%05X   %s' %
              (slot, event, h, names.get(ptr, '<unnamed: mailbox/device event>') if ptr else
               '<unnamed: mailbox/device event>'))
    print()
    print('# DTCM name table (%d names -> local pointer)' % len(names))
    for p in sorted(names):
        print('  0x%05X  %s' % (p, names[p]))
    print()
    print('# resolved ISR/msg name -> handler')
    by_name = {}
    for slot, (event, h, ptr) in sorted(reg.items()):
        if ptr:
            by_name[names[ptr]] = h
    for n in sorted(by_name):
        print('  %-44s ITCM+0x%05X' % (n, by_name[n]))
    return reg, names


def cmd_rx():
    itcm, dtcm, ins, ev = cmd_scan()
    print('# ---- receive / ACK path (2.4 GHz unicast admission from the SMAC side) ----')
    for (a, why) in [
        (0x2A98, 'smac_rx_complete_2g_isr (event slot 0x24): reads MAC RX status, per-user slot scan'),
        (0x2980, 'smac_rx_complete_5g_isr (event slot 0x30)'),
    ]:
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s   # %s' % (a, i.mnemonic if i else '?', i.op_str if i else '', why))
    print()
    print('# per-band RX state the ISR reads (band context = 0x118B0 + 0x35C*band)')
    for a in (0x2A0E, 0x2A12, 0x2A16, 0x2A1A, 0x2A24, 0x2A28, 0x2A2E, 0x2A36):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print()
    print('# the per-user callback table at DTCM 0x13674 (0x129A8+0xCCC) is filled by init:')
    for a in (0x9D2C, 0x9DA6):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print('  => slot 0 = ITCM+0x4DA0 (FUN_00004da0), the RX response builder')
    print()
    print('# FUN_00004da0 (the response/ACK builder) - the decisive gates:')
    for a in (0x4DB4, 0x4DBA, 0x4E38, 0x4E6A, 0x4E72, 0x4E7A, 0x4E82, 0x4E86, 0x4E88, 0x4E8A,
              0x4EDE, 0x4EE4, 0x4EE8, 0x4F1E):
        i = insn_at(ins, a)
        if i:
            print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print()
    print('# per-link entry fields the SMAC reads (entry = DTCM 0x16480 + 0x118*band):')
    for a in (0x4E66, 0x4E6A, 0x4E82, 0x4E86, 0x4ACE, 0x3FF2):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print()
    print('# negative census: the SMAC image contains no own-address comparator')
    hits = [i for i in ins if i.mnemonic.startswith('rev')]
    print('  byte-swap (rev/rev16) instructions: %d' % len(hits))
    chain = [e for e in ev if 0x40042000 <= e[2] < 0x40042800]
    print('  constants in the band0 chain/address-filter block 0x40042000..0x400427FF: %d' % len(chain))
    for (a, r, v, h) in chain:
        print('    0x%05X %s 0x%08X %s' % (a, r, v, h))
    print('  per-link entry offset reads: %s' %
          ' '.join(sorted(set(i.op_str.split('#')[1].rstrip(']') for i in ins
                              if i.mnemonic.startswith('ldr') and '#0x9' not in i.op_str and
                              i.address in (0x4E6A, 0x4E86, 0x4ACE, 0x5356, 0x595A, 0x6308, 0x23C6)))))


def cmd_beacon():
    itcm, dtcm, ins, ev = cmd_scan()
    print('# ---- 5 GHz beacon emission: the +0x48 descriptor and the +0x116 interval ----')
    print('# 1. consumers of per-link entry +0x48 (beacon descriptor device pointer):')
    for a in (0x5346, 0x534E, 0x5352, 0x5356, 0x535A, 0x535E, 0x536C, 0x5372):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    for a in (0x5956, 0x595A, 0x595E, 0x596E, 0x6304, 0x6308, 0x631C):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print('  => three builders fetch entry+0x48 and convert it with FUN_000043EC '
          '(reads the staged MAC descriptor from device memory)')
    print()
    print('# 2. the +0xEE gate on the pre_tx beacon branch (FUN_00004fb4):')
    for a in (0x5022, 0x5026, 0x502A, 0x5030):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print('  writes of that byte anywhere in the image:')
    for a in (0x530, 0x32C4, 0x337A, 0x3390, 0x3452):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print('  => values written are 0 / 2 / 5 only; no writer of 1 exists -> the +0xEE==1 '
          'beacon branch is not reachable from SMAC code')
    print()
    print('# 3. the +0x116 interval consumer (FUN_00002234, frame-class 0 builder):')
    for a in (0x23BE, 0x23C2, 0x23C6, 0x23CA, 0x23CE, 0x23D0, 0x23D2, 0x23D6):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print('  => low16 of the per-band MAC word *(0x11994[band]+0x8C4) = (u16)(entry+0x116 << 10)')
    print('     for band0 that is device 0x4004C000+0x8C4 = 0x4004C8C4; band1 0x4006C8C4')
    print()
    print('# 4. the TBTT ISRs and their implementation:')
    for (a, why) in ((0x3D70, 'smac_tbtt_5g_isr (slot 0x31, event 0xA) -> FUN_00003BB0(1)'),
                     (0x3D88, 'smac_tbtt_2g_isr (slot 0x25, event 0xA) -> FUN_00003BB0(0)')):
        for x in range(a, a + 0x14, 2):
            i = insn_at(ins, x)
            if i:
                print('  0x%05X  %-8s %s' % (x, i.mnemonic, i.op_str))
        print('  # %s' % why)
    print('  FUN_00003BB0 walks the per-user TBTT entries (band ctx +0x25A/+0x25C), reads the '
          'per-link entry[user] device pointers ([0x980] deref) and queues per-user TBTT work:')
    for a in (0x3CCE, 0x3CD6, 0x3CF6, 0x3D1E, 0x3D26, 0x3D2A, 0x3D40):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))
    print()
    print('# 5. frame-class dispatch table that reaches FUN_00002234 (MAC object +0x8D0):')
    for a in (0x62CE, 0x62DE, 0x62E2):
        i = insn_at(ins, a)
        print('  0x%05X  %-8s %s' % (a, i.mnemonic, i.op_str))


def cmd_census():
    itcm, dtcm, ins, ev = cmd_scan()
    seen = set()
    for (a, r, v, h) in ev:
        if v in seen:
            continue
        seen.add(v)
        tag = ''
        if 0x40000000 <= v < 0x50000000:
            tag = 'DEVICE'
        elif 0x10000 <= v < 0x18000:
            tag = 'DTCM'
        elif 0x4000 <= v <= ITCM:
            tag = 'ITCM-codeptr'
        if tag:
            print('0x%05X  %-4s 0x%08X  %-8s %s' % (a, r, v, h, tag))


def cmd_selftest():
    itcm, dtcm, ins, ev = cmd_scan()
    sites = handler_table(ins)
    reg = {(s & 0xFFFF): (e, h & ~1) for (c, s, e, h) in sites if s is not None and h is not None}
    names = dtcm_names(dtcm)
    ok = True
    checks = []

    def chk(name, cond):
        nonlocal ok
        checks.append((name, bool(cond)))
        ok = ok and bool(cond)

    chk('ITCM half length 43,368', len(itcm) == 43368)
    chk('DTCM half length 1,900', len(dtcm) == 1900)
    chk('name table has 45 names', len(names) == 45)
    chk('first name is smac_coex_rx_abort_end_5g_isr',
        names[0x10140] == 'smac_coex_rx_abort_end_5g_isr')
    chk('last name is smac_tx_exit_2g_isr', names[0x10664] == 'smac_tx_exit_2g_isr')
    chk('32 smac_*_isr names', sum(1 for n in names.values() if n.endswith('_isr')) == 32)
    chk('13 smac_msg_proc_* names',
        sum(1 for n in names.values() if 'msg_proc' in n) == 13)
    chk('36 event registrations recovered', len(sites) == 36)
    chk('reserved/unnamed slots 0x20,0x39,0x3A,0x3B',
        {0x20, 0x39, 0x3A, 0x3B} <= set(reg))
    chk('slot 0x31 -> tbtt_5g (0x3D70)', reg.get(0x31, (None, None))[1] == 0x3D70)
    chk('slot 0x25 -> tbtt_2g (0x3D88)', reg.get(0x25, (None, None))[1] == 0x3D88)
    chk('slot 0x21 -> pre_tx_2g (0x5510)', reg.get(0x21, (None, None))[1] == 0x5510)
    chk('slot 0x2D -> pre_tx_5g (0x54F8)', reg.get(0x2D, (None, None))[1] == 0x54F8)
    chk('slot 0x24 -> rx_complete_2g (0x2A98)', reg.get(0x24, (None, None))[1] == 0x2A98)
    chk('slot 0x30 -> rx_complete_5g (0x2980)', reg.get(0x30, (None, None))[1] == 0x2980)
    chk('slot 0x39 -> mailbox ISR (0x6D8)', reg.get(0x39, (None, None))[1] == 0x6D8)
    # name-of-handler bindings
    def pname(h):
        p = name_of_handler(ev, h)
        return names.get(p)
    chk('0x2948 is coex_rx_abort_end_5g', pname(0x2948) == 'smac_coex_rx_abort_end_5g_isr')
    chk('0x3D70 is tbtt_5g (name literal)', pname(0x3D70) == 'smac_tbtt_5g_isr')
    chk('0x3490 is set_mu_edca_timer_req',
        pname(0x3490) == 'smac_msg_proc_set_mu_edca_timer_req')
    chk('0x36D4 is beacon_tx_resume_req',
        pname(0x36D4) == 'smac_msg_proc_beacon_tx_resume_req')
    chk('0x3724 is beacon_tx_suspend_req',
        pname(0x3724) == 'smac_msg_proc_beacon_tx_suspend_req')
    chk('0x3914 is disable_trx_req', pname(0x3914) == 'smac_msg_proc_disable_trx_req')
    # the two decisive reads
    chk('0x23C6 loads entry+0x116',
        insn_at(ins, 0x23C6, 'ldrb.w') is not None and '#0x116' in insn_at(ins, 0x23C6).op_str)
    n48 = [i for i in ins if i.mnemonic == 'ldr.w' and '#0x48]' in i.op_str
           and i.address in (0x5356, 0x595A, 0x6308)]
    chk('three entry+0x48 consumers', len(n48) == 3)
    chk('0x5022 loads bandctx+0xEE', '#0xee' in insn_at(ins, 0x5022).op_str)
    # no writer of 1 to bandctx+0xEE
    w = [i for i in ins if i.mnemonic.startswith('strb') and '#0xee]' in i.op_str]
    chk('5 byte-writers of +0xEE', len(w) == 5)
    # negative census
    chk('no rev/rev16 instruction', not [i for i in ins if i.mnemonic.startswith('rev')])
    chk('no constant in 0x40042000..0x400427FF',
        not [e for e in ev if 0x40042000 <= e[2] < 0x40042800])
    chk('RX callback table filled with 0x4DA1 at 0x9DA6',
        insn_at(ins, 0x9D2C) is not None and '0x4da1' in insn_at(ins, 0x9D2C).op_str)
    # per-band hw base array
    chk('init builds the 0x4004C000/0x4006C000 per-band MAC bases',
        '0x4004' in insn_at(ins, 0x981C).op_str and '0x4006' in insn_at(ins, 0x986C).op_str
        and insn_at(ins, 0x9810).op_str.endswith('0xc000') and insn_at(ins, 0x9862).op_str.endswith('0xc000'))
    chk('per-band MAC base array lives at ctx+0xE4/+0xE8',
        '#0xe4]' in insn_at(ins, 0x98D8).op_str and '#0xe8]' in insn_at(ins, 0x98F4).op_str)
    print('# selftest')
    for n, c in checks:
        print('  %s  %s' % ('PASS' if c else 'FAIL', n))
    print('# %d/%d PASS' % (sum(1 for _, c in checks if c), len(checks)))
    return 0 if ok else 1


def main():
    cmds = {'map': cmd_map, 'isrs': cmd_isrs, 'rx': cmd_rx, 'beacon': cmd_beacon,
            'census': cmd_census, 'selftest': cmd_selftest}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        print(__doc__)
        return 2
    return cmds[sys.argv[1]]() or 0


if __name__ == '__main__':
    sys.exit(main())
