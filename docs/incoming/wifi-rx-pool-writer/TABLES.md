# TABLES - the candidate address map, the pair census, the node map, the census blind spots

**Lane:** wifi-rx-pool-writer. CA = file offset + 0x40000; fw window = CA - 0x60000 for
[0x110000, 0x170000); phys = 0x40000000 + 0x6B8000 + CA; BAR0 = 0x6B8000 + CA
(H4). Every row is asserted by tools/wifi_rx_pool_writer_re.py --selftest (32/32 PASS).
Grades: [V] re-derived here, [V*] committed earlier lane/bench, [I] inference,
[U] needs a device read.

## T1 - the pool region and its neighbors [V]

| object | address | note |
| --- | ---: | --- |
| pool body k | fw 0x119758 + k\*0xB40 (CA 0x179758+k\*0xB40, phys 0x40831758+k\*0xB40, BAR0 0x831758+k\*0xB40) | 19 x 0xB40 module-ctx bodies; boot chain 0x49242 fills the table + memsets |
| pool end | fw 0x126D18 (CA 0x186D18) | boot chain 0x49290 |
| grp0 dispatch table | fw 0x119438, 0x32 x 12-B rows -> ends 0x119690 | built at boot; group table CA 0x10CF74 (B1/B2) |
| grp1 / grp2 / grp3 tables | fw 0x1191B8 / 0x118F08 / 0x118DB8 | the same group table |
| grp4 table | CA 0x10CF24 (in-image) | the same group table |
| **ctx1 node's 'next'** | **fw 0x1195A8 - INSIDE the grp0 table** | live bench value (B3) |
| desc-pool channel maps | fw 0x117B48 / 0x117AD4 | populator 0x1017F8 (desc-pool lane) |
| early boot object | fw 0x117C00 | heavily referenced by the 0x40xxx init family |
| SMAC RAM attach block | fw 0x114F18..0x115100 | firmware-filled (smac-start lane; E1) |
| SMAC register blocks | 0x40042000 / 0x40062000 | status +0xE8 / ack +0xE4 (E4) |
| SMAC completion ring object | band_obj+0x348 = CA 0x174F38 | bit-armed ring (E3) |
| ETE DR staging | 0x01060440 / 0x01060330 / 0x01060220 / 0x01060110 | PKTRAM; DR records 0x10F2B8/0x10F60C/0x10F960/0x10FCB4 (D1) |
| ETE channel registers | 0x4003A590/5E0/630/680 (DR), 0x4003A400/450/4A0 (SR) | cfg table 0x104078 / 0x104054 (D2) |
| ETE send words / fills / doors | 0x4003AC00+/0x4003AC18+ / +0x3C / 0x4003A7C0/0x7D0 | hardware-authored (ete-engine lane) |

## T2 - the static {device-register -> RAM-value} pair census [V]

Exactly **51** aligned {dev ∈ [0x40000000, 0x401FFFFF], val ∈ [0x100000, 0x200000)}
pairs exist in the image (C1). **None** of the 51 values lies in the pool
[0x119758, 0x126D18) (C2). The near-pool family - every one BELOW the pool base (C3):

| dev register | RAM value | what it is |
| ---: | ---: | --- |
| 0x4000604C | 0x117E94 | desc/dispatch table below the pool |
| 0x40100110 | 0x117ED8 | ditto |
| 0x40101250 / 0x40105030 | 0x117C00 | the early boot object |
| 0x40161180 | 0x1180E0 | event-controller mirror base |
| 0x40000560 | 0x116104 | early boot structure |
| 0x40000280 | 0x116154 | ditto |
| 0x400005B4 | 0x114EDC | SMAC-block-adjacent RAM |
| 0x4010A0C8 | 0x115216 | SMAC sub-base RAM |

## T3 - the live node map (bench-cited [V*], asserted H1/H2/H3)

| cell | address | contents {next, prev} | location |
| --- | ---: | --- | --- |
| ctx0 head | CA 0x179758 (fw 0x119758) | next = 0x179B90 (this boot: 0x179BA8) | pool body0 +0 |
| ctx0 node | CA 0x179B90 | {0x17A658, 0x179758} | body0 +0x438 |
| ctx1 head | CA 0x17A298 | next = 0x17328C | body1 +0 |
| ctx1 node | CA 0x17328C (fw 0x11328C) | {0x1795A8, 0x17A298} | SR/DR-record neighborhood |
| ctx1 node2 | CA 0x1795A8 (fw 0x1195A8) | - | inside the grp0 dispatch table (B3) |
| ctx2 head | CA 0x17ADD8 | next = 0x14CFB8 | body2 +0 |
| ctx2 node | CA 0x14CFB8 (fw 0x10CFB8) | {0, 0} | a zeroed cell, 0x44 past the group table CA 0x10CF74 |
| ctx3 head | CA 0x17B918 | next = 0x17B8EC | body3 +0 |
| ctx3 chain | CA 0x17B8EC / 0x17B914 / 0x17ADFC | {0x17B914, 0x17ADFC} | ctx2+0xB14 / ctx2+0xB3C / ctx2+0x24 |

Node bytes: heads' byte2 nibbles 7/7/4/7 -> the builder's dest nibbles (0xBA15C,
F4); body4 = 0 post-C2 (the create never lands); ctx0 head drift across boots =
0x179B90 -> 0x179BA8 (delta 0x18, same nibble).

## T4 - the non-CPU candidate matrix [V/V*]

| candidate | address range | trigger | reaches pool? | evidence |
| --- | --- | --- | --- | --- |
| MAC RX DMA / desc hw | 0x4010xxxx-0x4011xxxx + programmed RAM (<= 0x1180E0) | RX traffic | **no** (C1-C3, A2) | pair census |
| ETE / DR engine | 0x4003A000-0x4003AFFF + PKTRAM 0x0106xxxx + host DRAM | status bits 16-19 + 0xC625A (dead on our boot) | **no** (D1-D3) | ete-engine lane [V] + D1/D2 |
| SMAC block | 0x40042000/0x40062000 regs + 0x114F18 data + 0x174F38 ring | PPDU completion | **no** (E1-E4) | smac-start/smac-complete [V] + E1-E4 |
| host viewport (vendor) | BAR0 windows + host DRAM | host posts | **no** (G1-G4) | module scans |
| host viewport (ours) | host-DRAM SR ring + PKTRAM dp_setup + doorbells | host posts | **no** | h2d-send/destnib [V*] |
| ROM / second core (S0/S1) | unconstrained | boot | **unfalsifiable from image; S0/S6 refute live** | ete-engine [V] |
| firmware CPU via computed addresses | pool bodies + 0x10xxxx-0x11xxxx | boot/attach/deliver | **yes - the best fit** | F2/F3/F5/I1/I2 |

## T5 - the firmware's own list idiom [V]

| site | code | meaning |
| ---: | --- | --- |
| 0xFDA0C-0xFDA32 | `[r0]=0`; strd {0,0}@+0x14; self-linked cells @+0x1C/+0x24/+0x2C; strd {0xDEAD4EAD, r0}@+8 | list-head init (create helper calls it at body+0x400) |
| 0xFE756-0xFE766 | 16 x `strd r1,r1,[r1]` at body+0xFC..+0x17C | node free-list cells, self-linked |
| 0xFE6BC | byte stores {id,G1,G2,0,...} + u32@+8 | the create head - never word0/word4 (F1) |
| 0xB084C | ring walk: stride@+6, depth@+8, base@+0xC, armed bit 0x2000000 | the completion ring (hardware-style, band object) |

## T6 - host-side negatives [V]

| scan | result |
| --- | --- |
| exact pool-body addresses (fw/CA/BAR0/phys, k = 0..18) in any file-backed module section | **0 hits** in both modules (G1) |
| exact live pointer values | **0 hits** (G2) |
| BAR0/phys pool-window constants in .data/.rodata/.data.once | only the round window base **0x840000** (plat: 3, wifi: 1) (G3) |
| fw/CA-window constants in .data/.rodata/.data.once | round firmware-RAM bases 0x120000/0x180000 only; no body address (G4) |
| vendor RX path | host-DRAM ring events (`hmac_rx_complete_ring_proc`); SR/DR rings = host DRAM (ete-init [V]) |

## T7 - the rxidx census blind spots (why "no CPU writer" is not established) [V]

| rxidx check | scope | what it misses |
| --- | --- | --- |
| F1/F2 literal census | movw+movt pairs and PC-relative ldr literals | any address built by arithmetic or loaded from a table (the body pointers come from u32[0x171458+4\*idx]) |
| F3 resolver-store census | stores within **30 instructions** after `bl` to {0xBC524, 0xFE578, 0x961AE, 0xBC5D6} with disp 0/4 | stores beyond 30 insns; stores through callbacks ([G+0x33C]/[G+0x340], G = 0x1747C4, F5); stores through chip-object paths; stores from the boot/attach tasks |
| F4 "only full-word write is +8" | the create helper itself | other functions entirely |

The bodies carry runtime pointer fields reached through computed addresses - the
deliver function 0x914CC reads [record+0x4B8] three times (I2) - so the "no CPU
instruction writes the heads" conclusion is census-scoped, and Q1/Q2 re-rank the
candidates accordingly.
