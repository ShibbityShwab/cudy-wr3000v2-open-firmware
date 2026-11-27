# TABLES - the exception bitmap, the RX intake chain, the class-6 pool, the crash dump, the traps

**Lane:** wifi-f1-rx-dispatch (the F1 RX-dispatch lane). CA = file offset + 0x40000. Every row is
asserted by tools/fw_f1_rxdispatch_re.py --selftest (62/62 PASS). Grades: [V]
re-derived here, [V\*] committed earlier lane/bench, [I] inference, [U] needs a device
read. Host conversions: firmware RAM phys = 0x40000000 + 0x6B8000 + CA; device IO
phys = 0x40000000 + 0x3B8000 + CA (CA 0x40000000..0x4011FFFF); PKTRAM phys offset
= 0x1D8000 + (CA - 0x01000000).

## T1 - the exception bitmap (mask word at CA 0x40008) [V]

| bit | value | vector | header word @ | stub | veneer | thunk | lr adjust |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 1 | 0x00000002 | data abort | 0x40060 -> 0x103090 | 0x103090 | 0x103B48 | 0xC6FEA (id1, r1=1) | -4 |
| 2 | 0x00000004 | prefetch abort | 0x4005C -> 0x1030BC | 0x1030BC | 0x103B40 | 0xC6FE0 (id2, r1=2) | -4 |
| 3 | 0x00000008 | svc | 0x40058 -> 0x1030E8 | 0x1030E8 | 0x103B70 | 0xC6FD6 (id3, r1=3) | -4 |
| 4 | 0x00000010 | **undef** | 0x40054 -> 0x103114 | 0x103114 | 0x103B68 | 0xC6FC8 (id4, r1=4) | -8 |
| 0 | - | reset | 0x40050 -> 0x103140 | 0x103140 | - | - | - |
| 26 | 0x04000000 | software marker, upper halfword [0x4000A]: 0x404FE (`\|= 0x400`) or 0xC19E2 (`\|= u16[*r0]`) | - | - | - | - | - |

Common routine 0xC6E14: `[0x40008] (halfword) |= 1<<r1` (0xC6E90-0xC6E96); 17-word
frame copy to 0x4000C..0x4004C (0xC6E9C-0xC6EDE); out[1] = 4 (0xC6F54-0xC6F5A,
0x40039014); PKTRAM dump (T5); park on 0x4000010C == 0xcece (0xC6F74-0xC6F7C).

## T2 - the RX intake chain (band 0) [V + V\*]

| stage | CA | facts | grade |
| --- | ---: | --- | --- |
| INTC event | 0x4016010C | pending word; id = &0x3FF (0xC2F08), bound 0x5F | [V] |
| dispatcher | 0xC2EFC | handler = [0x17D430+4*id] (0x17D398+0x98); cpsie; blx (0xC2F4A); ack 0x40160110 = pending (0xC2F52) | [V] |
| wrapper band0 | 0xB54C8 | band obj = [0x180814+8] -> 0xB53A4 | [V\*] |
| producer body | 0xB53A4 | status gate [ [band+0x2A0]+0xE8 ] bit2 (0xB53B2-0xB53B4); +0xCC0++ (0xB53BE-0xB53C4); 0xBFD4C; 0xB084C(band+0x348,&out,3); 0xB0C88; 0xB2BD8(+0x66C); ack [base+0xE4]=4; alloc; post | [V] |
| completion ring | band+0x348 (0x175338) | u16 stride @+6, u16 idx @+8, ptr base @+0xC; entry >= 0x2000000 = empty (0xB084C) | [V] |
| PKTRAM normalizer | 0xB0C88 | 0x02xxxxxx -> 0x01xxxxxx (`bic 0x100000; sub 0x2000000; cmp 0xE0000; sub 0x1000000`) | [V] |
| **alloc gate** | 0x102822 | size cap 0x674; +0xC; class = r1; -> 0xBEE68(class, size+0xC, 1) | [V] |
| allocator | 0xBEE68 | class 6: bucket = size<=0x40->0, <=0x258->1, <=0x320->2, <=0x680->3; ctx = 0x40858(6) = 0x117C28; lock 0xFDF8E; fail when free==0 / head==0 / u8[head+4]!=0; bucket-3 reserve free<=5 (class 6, flag!=2) | [V] |
| header fill | 0xB545E+ | g=2 (0xB5468), id=3 (0xB5470), dest nibble = u8[band] (0xB5476), hdr[0x14]=band, hdr[0xC]=chain | [V] |
| post / re-arm | 0xB5492 / 0xB5458 | 0x102760; 0xB52F0(band, band+0x320, node) | [V] |
| enqueue | 0x102760 | dest/group resolution -> q1 (local dispatch) | [V\*] |
| consumer | 0xBBC9C | -> 0xBA1C8 per frame | [V\*] |
| per-descriptor | 0xBA1C8 | +0xCC1++ (0xBA240-0xBA248); 0xB2C5C (fail -> +0xCCC @0xBA3FC-0xBA402); g2/id2 report alloc (fail -> +0xCCD @0xBA41E-0xBA426); 0xB9780 | [V] |
| CRX builder | 0xB9780 | G1 [chip+0x1A00]; class nibble {1,2}; G7 dest 0xBC524; G8 len cap (+0xCC5 @0xBA128-0xBA12E) -> g1/id13 -> 0x102760 -> q0 -> ETE -> D2H | [V + V\*] |

## T3 - the producer body 0xB53A4, instruction-pinned (the B1 gate) [V]

| site | instruction | meaning |
| ---: | --- | --- |
| 0xB53B2-0xB53B4 | lsls r3, r3, #0x1d; bmi 0xB53FC | status bit 2 set -> return (no counter) |
| 0xB53BE-0xB53C4 | ldrb/strb +0xcc0 | **entry counter +0xCC0++** |
| 0xB53D0-0xB53D4 | add r0,#0x348; bl 0xB084C | dequeue completion entry |
| 0xB5402-0xB5414 | bl 0xB0C88; sub r7,#8; bl 0xB2BD8 | frame chain + PPDU unlink |
| 0xB5418-0xB5420 | movs r2,#4; str [r3,#0xe4] | SMAC ack = 4 |
| 0xB541E / 0xB5424-0xB5426 | movs r1,#6; movs r0,#0x14; bl 0x102822 | **alloc(size 0x14, class 6)** |
| 0xB542C-0xB5436 | cbnz r0,0xB545E; movw r1,#0x257; bl 0x41F90 | alloc==0 -> log 0x257 |
| 0xB543C-0xB5442 | ldrb/strb +0xcce | **+0xCCE++ (ALLOC-FAIL counter)** |
| 0xB5452-0xB5458 | add r1,#0x320; bl 0xB52F0 | re-arm a fresh PPDU descriptor |
| 0xB5492 | bl 0x102760 | post (post-fail: log 0x275, free, re-arm - **no** +0xCCE) |

CORRECTION to rxdisp2: +0xCCE is NOT "producer post failed"; it counts message-alloc
failures. The bench pair +0xCC0=10 / +0xCCE=10 means **10 entries, 10 alloc failures,
0 posts**.

## T4 - the class-6 message pool [V]

| object | CA | field | probe |
| --- | ---: | --- | --- |
| pool ctx | 0x117C28 | = boot object 0x117C00 + 0x28 (0x40858(6)) | P27 |
| bucket record | ctx + 0x14*b | **u16 free @+0x40; ptr head @+0x4C** | P27 |
| bucket 0 | 0x117C28 | free @0x117C68, head @0x117C74 (sizes <= 0x40; the producer's 0x20) | P27 |
| bucket 1 | 0x117C3C | free @0x117C7C, head @0x117C88 (<= 0x258) | P27 |
| bucket 2 | 0x117C50 | free @0x117C90, head @0x117C9C (<= 0x320) | P27 |
| bucket 3 | 0x117C64 | free @0x117CA4, head @0x117CB0 (<= 0x680; reserve free<=5) | P27 |
| ctx+0x38 | 0x117C60 | u16 total-counter (0xBEFB2) | P27 |
| init guard | 0x117F78 | [0x117C00+0x378]; 0x40874 traps if 0 | P27 |
| sizing helper | 0x403EC | walks the 0xC-stride table at 0x10EE28 (pool-fill sizing) | [V] |

Failure modes (0xBEE68): free == 0; head == NULL; u8[head+4] != 0 (stuck-busy). The
heartbeat (0xC6BB2: 0x102822(size 0xA, class 6)) proves the pool CAN serve class 6
on the same boots.

## T5 - the exception crash dump (PKTRAM 0x010DB800..0x010DFFFF) [V]

| record @0x10F294+0xC*i | src | len | content | P26 offset |
| ---: | --- | ---: | --- | --- |
| 0 | 0x001BD000 | 0x2000 | SVC/IRQ stack (faulting call chain) | +0x0000 |
| 1 | 0x4003A000 | 0x0C28 | host-interface registers | +0x2000 |
| 2 | 0x40039000 | 0x0D5C | mailbox registers | +0x2C28 |
| 3 | 0x01060440 | 0 | skipped | - |

The copy loop is 0xC6F00-0xC6F20 (0xC1E44 = bounds-checked memcpy via ROM 0x1036AC);
the destination base 0x010DB800 and end 0x010DFFFF are asserted.

## T6 - the deliberate-trap inventory [V]

| site | form | context |
| ---: | --- | --- |
| 0xC19D0 / 0xC19D6 / 0xC19DC / 0xC19EC | movs r3,#0; str r3,[r3]; udf #0xff | the four BUG stubs |
| 0xC19E2 | records u16[*r0] into [0x4000A], then the 0xC19EC trap | panic-with-mask |
| 0x404FE | [0x4000A] \|= 0x400; bx lr (no trap) | **the bit-26 marker** (0x40xxx mailbox/service cluster) |
| 0xB2CE2-0xB2CE4 | str r3,[r3]; udf | 0xB2C5C forward-prep list inconsistency |
| 0xC7002-0xC7004 | str r3,[r3]; udf | 0xC6FF4 IRQ-enable bounds |
| 0xC6B92-0xC6B94 | str r3,[r3]; udf | heartbeat core-id guard |
| 0x40882-0x40884 | str r3,[r3]; udf | 0x40874 init-guard ([boot+0x378]==0) |
| 0x47DDC pool | {0xC19DD, 0x18083C, 0xC19E3, 0xC19D7, 0xC19D1} | the ready-pair builder's error-dispatch literals |

## T7 - probe conversions (extends rxdisp2 T5) [V]

| item | CA | phys (BAR0) | width | expected |
| --- | ---: | --- | ---: | --- |
| mask word | 0x40008 | 0x6F8008 | 4 | 0 on a clean page; 0x04000010-style after the fault |
| staged frame | 0x4000C..0x4004C | 0x6F800C..0x6F804C | 17x4 | w15 = LR (PC = w15+4 / +8), w16 = SPSR |
| PKTRAM dump | 0x010DB800..0x010DFFFF | 0x1D8000+0xDB800.. | bytes | stack block = the call chain |
| pool ctx / buckets | 0x117C28 ff. | 0x7CFC28 ff. | 2/4 | T4 |
| IRQ slots | 0x17D430..0x17D5B0 | 0x4082D430..0x4082D5B0 | 4 each | code ptr / BUG stub / garbage |
| reset slot | 0x17D42C | 0x4082D42C | 4 | 0x000C19D1 [V\*] |

## T8 - the bench facts this lane builds on (cross-checked by --ledger) [V\*]

| datum | value | source |
| --- | --- | --- |
| 21:00 P24 ladder (pre AND post) | +0xCC0=10, +0xCC1=0, +0xCC5=0, +0xCCC=0, +0xCCD=0, +0xCCE=10 | mem-entries 2026-11-27 21:00 |
| 21:00 mover | +0xCC2 0xF3 -> 0xE3 (u8 wrap of the +1 event-processor counter) | mem-entries 2026-11-27 21:00 |
| 21:30 producer pass | P4 status 0xC6000002 (bit2 clear), P8 0x0F, P9 0x1039, PPDU list count 0x10 | mem-entries 2026-11-27 21:30 |
| 23:45 EDCA fire | mask @0x40008 = **0x04000010**, vector_capture 0x10, state 0x118B60=1, gate 0xcece, boot_slot 0x17D42C=0xC19D1 | box-state.txt 2026-11-27-edca-fire |

## T9 - provenance and grades

| item | source | grade |
| --- | --- | --- |
| exception bitmap / stager / park / crash dump | this lane | [V] |
| producer body incl. the +0xCCE correction | this lane | [V] |
| class-6 pool decode + probe addresses | this lane | [V] |
| dispatcher + trap inventory | this lane | [V] |
| consumer chain / queue routing | rxdisp2, task-220/221/226 | [V\*] |
| bench counter/mask values | 21:00/21:30/23:45 fires | [V\*] |
| which pool condition / which slot failed at runtime | bench P25-P29 pass | [U] |
