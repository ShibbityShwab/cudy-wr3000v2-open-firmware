# PROBES - the P25-P29 read-only pack that names the fault site and the missing state

**Lane:** wifi-f1-rx-dispatch (the F1 RX-dispatch lane). **READ-ONLY** document: every item is a load,
no write, no retry, no address outside the host-readable windows. The Lead fires; this
lane touches no device. Use the resident read helper (bar0read; physical addresses;
O_RDONLY + PROT_READ; it refuses unaligned addresses and the RC misc window).
Firmware-RAM conversion: **phys = 0x40000000 + 0x6B8000 + CA** (region 5). PKTRAM:
**phys offset = 0x1D8000 + (CA - 0x01000000)**. Conversions for all windows:
TABLES.md T5/T7.

**Why this pack:** rxdisp2's P20-P24 ladder localised the F1 to "no descriptor ever
reaches 0xBA1C8" (+0xCC1 = 0) and left C6-vs-C8 open. This lane pinned +0xCCE as the
producer's **alloc-fail** counter (correction), measured +0xCC0 = +0xCCE = 10 (10
entries, 10 alloc failures, 0 posts) and classified the live-auth fault mask
0x04000010 (bit4 = undef, bit26 = software marker). P25-P29 read the four structures
that decide between the two named sub-breaks B1 (pool/alloc) and B2 (dispatch fault):
the staged exception frame, the PKTRAM crash dump, the class-6 pool, and the IRQ slot
table - plus the re-run of the P20/P24 ladder in the same boot.

## Prior pack (recap; rxdisp2 PROBES.md, unchanged) [V\*]

P0 (host D2H catalogue), P20/P20b/P20c (customer1/q1 notifier, expect 0x171E84),
P21 (chip0+0x1A00 = 0x174BF0), P22 (forward/dest table), P24a-f (the six-counter
ladder +0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE at phys 0x4082D8B0 ff.).

## New pack P25-P29 (this lane) [V decode + U read]

| # | item | CA | phys | width | expected / meaning |
| ---: | --- | ---: | ---: | ---: | --- |
| P25a | mask word (32-bit) | 0x40008 | 0x6F8008 | 4 | 0 on a clean page; after the fault: bit4=undef, bit26=marker |
| P25b | staged exception frame | 0x4000C..0x4004C | 0x6F800C..0x6F804C | 17x4 | w0..w12 = r0..r12; w13 = SVC SP; w14 = SVC LR; **w15 = LR -> fault PC = w15+4 (ids 1-3) / w15+8 (id 4)**; w16 = SPSR (0x13 SVC / 0x12 IRQ / other) |
| P25c | vector_capture (driver, 16-bit) | - | - | - | the same mask low-halfword at the fault tick |
| P26 | PKTRAM crash dump | 0x010DB800..0x010DFFFF | 0x1D8000+0xDB800.. | bytes | stack block (+0x0000, 0x2000 B from 0x1BD000) = the faulting call chain; +0x2000 = 0x4003A000 block; +0x2C28 = 0x40039000 block |
| P27 | class-6 pool | 0x117C68 (b0 free u16), 0x117C74 (b0 head), 0x117C7C/0x117C88 (b1), 0x117C90/0x117C9C (b2), 0x117CA4/0x117CB0 (b3), 0x117C60 (total), 0x117F78 (init flag) | 0x7CFC68 ff. | 2/4 each | **healthy: b0 free > 0 and head != 0**; free==0 / head==0 / u8[head+4]!=0 = the alloc fails (B1) |
| P28 | IRQ handler slot table | 0x17D430..0x17D5B0 | 0x4082D430..0x4082D5B0 | 4 x 0x60 | each slot: in-image Thumb code ptr (registered) / BUG stub (0xC19D1/0xC19D7/0xC19DD/0xC19ED/0xC19E3) / **garbage** (= dispatch-into-garbage fault, B2). Also 0x17D42C (reset slot, expect 0x000C19D1) |
| P29 | P20/P24 ladder + P4 + P0 re-run | rxdisp2 addresses | - | - | one coherent boot, same burst: pre/post deltas + the mask |

All P25-P28 addresses are static image/runtime constants asserted by the tool; P27's
values are [U] (runtime pool). If a read returns 0xFFFFFFFF or faults, record and stop -
do not retry another width/address.

## Decision matrix (one pre/post pair around the laptop auth burst, one coherent boot)

| mask bit4 | P25b fault PC | P28 slots | P27 b0 | P24a/P24f deltas | conclusion | next |
| --- | --- | --- | --- | --- | --- | --- |
| 0 | - | - | free>0 | P24a moves, P24f no move, P0 shows g1 id13 | RX works | **PASS (close the F1)** |
| 1 | in a garbage slot's value/neighborhood | >=1 garbage slot | any | P24a no move | **B2**: the burst's INTC id has no registered handler; the dispatcher blxed into garbage -> undef | firmware-side IRQ registration for the RX event id |
| 1 | inside 0xB53A4 / 0xB084C / 0xBEE68 / 0xB2C5C region | valid | any | P24a no move or moves | **B2-trap**: a deliberate trap inside the intake (the 0xB2CE2/0xC7004/0xC19xx family) | the exact trap site names the fix |
| 1 | inside 0xBBC9C/0xBA1C8/0xB9780 | valid | any | P24a moves, P24b moves | C6 returns (the +0xCC1=0 datum was stale) | re-read +0xCC1; C6 gate matrix |
| 0 | - | valid | **free==0 or head==0 or head-busy** | P24a moves, P24f moves | **B1**: the pool starves every producer alloc; 0 posts, +0xCC1=0, frames=0 | firmware-side pool fill/init (the 0x403EC/0x40xxx cluster) |
| 0 | - | valid | healthy | P24a moves, P24f no move, no g1 id13 | alloc is not the gate; re-derive from the 0x257/0x275 logs | capture the firmware log channel |
| 0 | - | valid | any | P24a no move, P4 bit2 set | the SMAC status gate (0xB53B2) blocks the body | P4/P6 rung (task-221) |

P26 extra rule: always read the stack block after a fault and resolve w13 (SVC SP) /
w14 (SVC LR) against it - the call chain tells whether the fault was IRQ-context
(dipatch/ISR) or task-context (consumer).

## Safety

Read-only loads only; no writes anywhere; never write CA 0x400392F0; never read the RC
misc window 0x10160000..0x1016FFFF; no retries of a failed width; one coherent boot per
tuple; re-probe after any reboot; P0 before the counter pass so a dead delivery channel
is not misread as an RX fault.
