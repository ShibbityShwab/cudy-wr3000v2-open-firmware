# TABLES - wifi-beacon-driver-id (tables + evidence pins)

All values asserted by `tools/wifi_beacon_driver_id_re.py --selftest`
(319/319 PASS). Pins are tool file:line. CA = file offset + 0x40000 of the
pinned FIRMWARE.bin (928,920 B, sha256 7fc87e20...311b).

## T1 - the per-band device windows (boot SMAC init CA 0xD1B68) [pin L115-140]

| field | band0 | band1 | role |
| --- | ---: | ---: | --- |
| obj+0x2A0 | 0x40042000 | 0x40062000 | chain A base = ISR status window (the R7 "object+672", boot-initialised by design) |
| +0xE4 | 0x400420E4 | 0x400620E4 | mask/ack word (timer ISR acks 0x80; event proc acks 1) |
| +0xE8 | 0x400420E8 | 0x400620E8 | status word (boot writes 0xC6000002 = the bench P4) |
| obj+0x2A4..0x2B8 | 0x40044000/0x40046000/0x40048000/0x4004A000/0x40040000/0x4004C000 | +0x20000 each | chain A words 2..7 |
| obj+0x2BC | 0x40052000 | 0x40072000 | **event window** |
| +0x2B8 | 0x400522B8 | 0x400722B8 | **timer fire bitmap u16** (hardware-written; read by ISR 0xAEB80) |
| +0x2C0 | 0x400522C0 | 0x400722C0 | event word (read by 0xC0550) |
| obj+0x2C0 | 0x40050000 | 0x40070000 | bank window (the wifi-beacon-static "live bank") |
| obj+0x2C4 | 0x40054000 | 0x40074000 | chain A word 10 |
| obj+0x2C8..0x304 | 0x40080000 +0x800 steps, +0xC800/+0xE800 jumps, +0x400 tail | +0x30000 | chain B |

## T2 - host read paths [pin L98-105]

| mapping | formula |
| --- | --- |
| firmware RAM phys | 0x40000000 + CA + 0x6B8000 |
| device IO phys | CA + 0x3B8000 |
| band0 obj 0x174BF0 / band1 0x175A18 | phys 0x4082CBF0 / 0x4082DA18 |
| band0 obj+0xCB9 / +0xC8C | phys 0x4082D8A9 / 0x4082D87C |
| beacon gate 0x40101220 / suspend 0x40101208 | phys 0x404B9220 / 0x404B9208 |
| band0 ring 0x400522B8 / band1 0x400722B8 | phys 0x4040A2B8 / 0x4042A2B8 |

## T3 - the per-band IRQ machinery [pin L144-172]

| band0 IRQ | band1 IRQ | handler | role |
| ---: | ---: | ---: | --- |
| 47 | 53 | 0xAEC94 / 0xAEC88 -> 0xAEC74 | SMAC event posted (deferred -> 0xC0550) |
| 49 | 55 | 0xB54C8 / 0xB54BC -> 0xB53A4 | RX-complete (ring dequeue) |
| 50 | 56 | 0xB0D50 / 0xB0D44 -> 0xB0CE0 | IRQ-disable dispatch |
| **51** | **57** | **0xAEC68 / 0xAEC5C -> 0xAEB80** | **COMMON TIMER (the beacon cadence)** |
| 52 | 58 | 0xAEB74 / 0xAEB68 -> 0xAEA9C | bit8 status counter |
| 82 | 84 | 0xAE48C / 0xAE480 -> 0xAE45C | mask-ack |
| 83 | 85 | 0xB0D50 / 0xB0D44 | IRQ-disable dispatch |
| 59 | 60 | 0xB0C44 / 0xB0C38 -> 0xB0AB8 | error bits |

## T4 - the firmware deadline timer wheel [pin L263-292]

| item | value |
| --- | --- |
| list object / device ctrl | 0x117C00 (static image object; head at +0x3D8, lock at +0x3F4) / 0x117FD8 |
| insert / remove / arm / time | 0x41594 / 0x41478 / 0x405C8 / 0x4055C |
| hardware channels (CA 0x10E6BC) | ch0-3 0x40106000/14/28/3C IRQ 64; ch4-7 0x40119000/14/28/3C IRQ 66; ch8 0x40107000 IRQ 64 |
| countdown cap / scale | 0x1A36E (107,374) / 0x9C40 or 0x6400 by channel state |
| channel ISR | 0x46938 -> clears source, bx [0x117C00+0xEEC] |
| band-state node | chip+0x14D0+0x10 (chip = 0x15CA08 + 0x1B68*band); scheduled by 0x4B120, cancelled by 0x4C388 |

## T5 - the per-band object fields [pin L227-240, L310-321]

| field | meaning |
| --- | --- |
| +0x150..0x18C | 16-slot timer fire table (u32 each; u8[slot+5] = event id, dispatched by 0xAEB80) |
| +0x2A0..0x2C4 / +0x2C8..0x304 | chains A / B (T1) |
| +0x640 | attached RAM block 0x114F18 (R7: present on BOTH bands) |
| +0xC8C | timer-fire callback = CA 0x4C6DC (boot-installed at 0x48F0A/0x48F0C) |
| +0xC90 | type-8 event callback (0xC0550) |
| +0xCA0 / +0xCA4 | event callbacks (0xC0550) |
| +0xCB8 | bit8 ISR counter |
| +0xCB9 | **common-timer ISR fire counter (bench 9 vs 0 - the discriminator)** |
| +0xCC2 | event-processor run counter (the F1 mover) |

## T6 - the per-band enable/gate words [pin L377-405]

| register | band0 | band1 | writers |
| --- | --- | --- | --- |
| 0x40108214 (MAC0) | 0xF healthy | - | self-test 0xD973C (4/5/7/0xF) + start 0x4AF0C |
| 0x4010C220 (SMAC) | - | 0x1039 healthy | self-test 0xD9604 (0x10..0x1039) + start 0x4AF0C (0x1029) |
| 0x40101220 | bit1 = 2 | bit0 = 1 | **only** the firmware resume/suspend procs 0xE6A26/0xE6A70/0xE6AB4/0xE6B00 (halfword ops); + start 0x4AF0C ORs 2/1 |
| 0x40101208 | suspend 0x2\|0x8 | suspend 0x1\|0x4 | the same four procs |
| 0x4011080C / 0x4011480C | bit0 | bit0 | start 0x4AF0C (0x4AFF8) |
| 0x401015CC / 0x400024B0 | 0 / 0x64 | 0 / 0x64 | start/stop helpers 0x897D6/0x8980C + per-link inits (latch pair; NOT the beacon timer) |

## T7 - the beacon emission chain [pin L310-321, L335]

| step | CA |
| --- | --- |
| VAP start (key 0x0065) | 0x46394: guard +0x6C6, alloc +0x6B8/+0x6C0, +0x6C4=16 (strh @0x46588), +0x6C6=1 |
| frame template / build / queue / aux | 0xB5290 / 0xB7208 / 0xB3018 / 0xEE394 |
| band start | 0x971D8 (G+0x370 NULL, G+0x374 = 0x57639) |
| tbtt ISRs (leaf stubs) | table 0x10B058 idx14/15 -> 0xE69CA / 0xE69A2 |
| MAC hardware TBTT | per-band MAC block 0x40110000/0x40114000 (init tables 0x105714/0x105770; 0x548 = 0x0101 / 0x6101) |
| firmware TBTT block (alternate path) | 0x40101584..AC written only by 0xF3B22 from state machine 0x9C76C |
