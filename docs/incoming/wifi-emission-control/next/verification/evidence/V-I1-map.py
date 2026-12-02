#!/usr/bin/env python3
"""V-I1 independent re-derivation of the rx_attrib read-set CA -> host-phys mapping.
Read-set transcribed from the V-ADDR-fixed tree/hi5622_cfg80211.c (rx_attrib_show).
Regions are the committed six inbound regions (tree/transport.c:45-60)."""
regions = [ (0x0000000,0x001bffff,0x00000000,'ROM0'), (0x01c0000,0x01d7fff,0x00400000,'TCM1'),
 (0x01d8000,0x03b7fff,0x01000000,'PKT2'), (0x03b8000,0x04d7fff,0x40000000,'IO3'),
 (0x04d8000,0x06b7fff,0x02000000,'ACP4'), (0x06b8000,0x08cffff,0x01200000,'FWRAM5') ]
def ca_to_bar0(ca):
    for bb,bl,ct,name in regions:
        size = bl-bb+1
        if ct <= ca < ct+size: return bb + (ca-ct), name
    return None, None
bandobjs={0:0x15ca08,1:0x15e570}
rxctx={0:0x174bf0,1:0x175a18}
problems=[]; rows=[]
def add(kind, ca):
    if kind=='cpu':
        mapped = ca <= 0x217fff
        p = 0x40000000+0x6b8000+ca
        reg = 'FWRAM5' if mapped else 'OUT-OF-WINDOW'
    else:
        off,reg = ca_to_bar0(ca); mapped = off is not None
        p = (0x40000000+off) if off is not None else None
    rows.append((kind,hex(ca),hex(p) if p is not None else 'UNMAPPED',reg,mapped))
    if not mapped: problems.append((hex(ca),'unmapped'))
    if kind=='dev' and ca == 0x400392f0: problems.append((hex(ca),'FORBIDDEN WRITE CA (read set must not target it)'))
    if p is not None and 0x10160000 <= p <= 0x1016ffff: problems.append((hex(ca),'RC misc window'))
    if p is not None and 0x40160000 <= p <= 0x4016ffff: problems.append((hex(ca),'intc window'))
for bnd in (0,1):
    bo=bandobjs[bnd]; r=rxctx[bnd]
    add('cpu',bo)
    for off in (0x1a00,0x1ac4,0x1ac8,0x1acc,0x1ad0): add('cpu',bo+off)
    for off in (0x2a0,0x2a4,0x2cc,0xcc0,0xcc4,0xccc): add('cpu',r+off)
for ca in (0x171328,0x17d398,0x17d4f4,0x17d50c): add('cpu',ca)
for chain in (0x40042000,0x40062000):
    for off in (0x50,0x54): add('dev',chain+off)
    for i in range(16):
        for off in (0xec,0xf0,0xf4,0xf8): add('dev',chain+i*0x80+off)
for tab in (0x40044000,0x40064000):
    for i in range(16): add('dev',tab+0x54+i*0x40)
for ca in (0x40080800,0x400b0800,0x400420f4,0x400620f4,0x400420f8,0x400620f8,
           0x400420ec,0x400420f0,0x400620ec,0x400620f0): add('dev',ca)
print('entries audited:', len(rows))
print('unmapped:', [r for r in rows if not r[4]] or 'NONE')
print('problems:', problems or 'NONE')
print('unaligned base CAs:', [r for r in rows if int(r[1],16) % 4 != 0] or 'NONE')
print('key mappings:')
for want in (0x15ca08,0x15e408,0x15e4cc,0x15e4d4,0x174e90,0x174e94,0x174ebc,0x1758b0,0x1758bc,
             0x171328,0x17d398,0x40042000,0x400420ec,0x400420f4,0x40080800,0x40062000,0x400b0800):
    for r in rows:
        if int(r[1],16)==want: print(' ',r)
