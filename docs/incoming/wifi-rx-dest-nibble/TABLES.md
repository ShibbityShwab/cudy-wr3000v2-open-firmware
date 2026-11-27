# TABLES - the forward/dest table structure, the nibble semantics and the writer census

**Lane:** wifi-rx-dest-nibble. CA = file offset + 0x40000. Every row is asserted by
tools/fw_destnib_re.py --selftest (69/69 PASS) unless marked [cited]. Grades: [V]
re-derived here, [V*] committed earlier lane / bench, [I] inference, [U] needs a device
read.

## T1 - the P22 object: one table, two base literals [V]

| view | base CA | entries | base u16 | resolver |
| --- | ---: | --- | --- | --- |
| chip-manager (0xBC524) | 0x170E08 | +0x650 = 0x171458, 19 x u32 | +0x6FC = 0x171504 | `u16[0x170E08+0x6FC] + u32[0x170E08+0x650+4*idx]`, idx <= 0x12 |
| arena (0xFE578) | 0x170E28 | +0x630 = 0x171458 (SAME) | +0x6DC = 0x171504 (SAME) | `u16[+0x6DC] + u32[+(0x18C+idx)*4]` |

The "chip-manager forward/dest table" and the "module-context table" are **the same
object**; 0xBC524 is the module-context resolver the CRX builder calls with
`idx = u8[rxinfo+6]` (0xBA0FC/0xBA108). The chip-manager object is BSS (CA 0x170E08 =
file 0x130E08, beyond the 0xE2C98 image) - its contents exist only at runtime.

## T2 - the per-dest record = the module context [V]

| k | CA | BAR0 (region 5) | +2 nibble byte |
| ---: | ---: | ---: | --- |
| 0 | 0x119758 | 0x7D1758 | 0x7D175A |
| 1 | 0x11A298 | 0x7D1A98 | 0x7D1A9A |
| 2 | 0x11ADD8 | 0x7D1FD8 | 0x7D1FDA |
| 3 | 0x11B918 | 0x7D2518 | 0x7D251A |
| ... | +0xB40 | - | - |
| 18 | 0x1261D8 | 0x7DE1D8 | 0x7DE1DA |

`dest(idx) = 0x119758 + idx*0xB40`, 19 records (0x13), pool end 0x126D18
(`[0x170E28+0x6FC]`). **Stride is 0xB40, not 0xACC0** (0x11A298-0x119758 = 0xB40; the
bench note's 0xACC0 is a misread). The boot loop 0x49242 fills the table slots
(`str r0,[r8,#4]!` with r8 = 0x171454, first store at 0x171458) and
`memset(body, 0xB40, 0)` zeroes every body in the same iteration.

## T3 - the module-ctx head (create helper 0xFE6BC) [V]

| offset | written with | boot/ladder value |
| ---: | --- | --- |
| +0 | id = data[4] | module id (0x00..0x12) |
| +1 | G[1] = byte[0x170E29] | 0 |
| **+2** | **G[2] = byte[0x170E2A]** | **0 (the nibble source)** |
| +3 | 0 | 0 |
| +4 | type = data[0] | 1/2/3 (create) |
| +8 | u32[G+4] | 0 |

G[2]'s writers, all boot-time, all zero [V]: the 0x485C8 memset(G, 0x620, 0),
the 0x485DC `strb r6,[r5,#2]` with r6 = record idx 0, and the 0x49210
memset(G, 0x700, 0). Result: **every module created at any time gets ctx[2] = 0**.

## T4 - the nibble semantics [V + V*]

`nibble = u8[ctx(idx)+2] & 0xF`, copied by the builder at 0xBA15C-0xBA166 into
`hdr[1] bits 7:4` of the g1 id13, and consumed by `hcc_msg_tx` (0x102782:
`hdr[9] = hdr[1]>>4`; 0x10279A: `dest record = 0x171B6C + 0x448 + 0x18*hdr[9]`).

| nibble | route | outcome |
| ---: | --- | --- |
| **0** | dest record 0x171FB4 (wired: map 0x103FB8, groups, q0/q1/q2) | group 1 → q0 → customer0 "HCC TX Thread" (entry 0xC515F) → ETE deposit → D2H notify id 6 → **THE HOST/CPU DELIVERY PATH** |
| 1..15 | dest record 0x171FB4 + 0x18*n = zeroed BSS (hcc map 0x103FB8: dest start 0, **count 1**) | 0x102744: map NULL → 0; 0x102760 returns **0x8B2D**; builder logs 0x4B3, frees the node, **no counter** (the C6 silent gate) |

The byte's other readers all require 0 on this board [V]: 0x44AE4 (refcount key
0x943CC(ctx[2], id)), 0x44B4C (per-link record index 0xB1D90(ctx[2], rec); 0/1 valid),
0x44B6E (chip-unit argument 0xA4FC8(ctx[2], band); non-zero → log 0x361 → NULL → the
VAP bind stores NULL). Vendor cross-check [V*]: the vendor .ko's builder
`hdr[1] = (hdr[1]&0x0f) | ((ctx[2]&0xf)<<4)` (wifi.ko 0x600cc, wifi-app-ie lane) and the
stock capture census: **"bid byte always 0x01 (dst nibble 0)"** across all 142 g0 id1
records and every other family - the vendor's whole boot runs with the nibble 0.

## T5 - the writer census (who writes the table and the nibbles) [V]

| item | writers | where |
| --- | --- | --- |
| table entries (0x171458+4k) | **boot init chain only** | 0x49242-0x49264 loop (`str r0,[r8,#4]!` = 0x119758 + k*0xB40) |
| table base u16 (0x171504) | **boot init chain only** | 0x4923A `strh.w r6,[r4,#0x6DC]` = 0 |
| module-ctx +2 (the nibble byte) | **create helper only** | 0xFE6DC `ctx[2] = G[2]` = 0 |
| G[2] (the value source) | boot task only | 0x485C8 memset + 0x485DC strb (record idx 0) + 0x49210 memset |

Method: a whole-image 2-byte-step census of every PC-relative load of the ctx/table/G
literals (exactly 47 sites, all reviewed - none outside the boot chain stores into the
table range) + a byte-store census (`strb [reg,#2]`) over every key-table-A/B worker and
every g0/g2 handler + a register-taint walk from every 0xFE578/0x961AE call site. The
four ladder workers (0x449E4 key 0x64, 0x46394 key 0x65, 0x4C524 key 0x242, 0x84DA4 key
0x127) contain **no** `strb [ctx,#2]`. The create helper contains exactly one. **No H2D
message writes the table or a non-zero nibble; the "H2D forward-config message" the
rxdisp2 fix list guessed does not exist on this image.**

## T6 - bench pins [V* cited]

From `build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (mem-entries
2026-11-28 01:00): P22 base 0x40829504 = 0x0000; entries 0x119758/0x11A298/0x11ADD8/
0x11B918; reported nibbles `u8[dest+2]&0xF` = **7/7/4/7**; P21 0x40816408 = 0x00174BF0;
P20b 0x40829D14 = 0x00171E84 (exact); P24 pre 0x00000303 → post 0x00000F0F (+0xCC0 and
+0xCC1 both 3→15); +0xCCE stays 0; mask 0 through the stimulus; no g1 id13. Derived
boot/ladder value for every nibble: **0** (T2/T3). The reconciliation of 7/7/4/7 vs 0
is REPORT Q3.

---

# CORRECTIONS (2026-11-28 live destnib pass)

## T7 - the corrected window map [V + live data]

| object | fw literal | true CA | phys | BAR0 offset |
| --- | ---: | ---: | ---: | ---: |
| ctx(k) head, k=0..18 | 0x119758 + k*0xB40 | **0x179758 + k*0xB40** (+0x60000) | 0x40831758 + k*0xB40 | 0x831758 + k*0xB40 |
| ctx(k) nibble byte (u8[+2]) | +2 | +2 | +2 | **0x83175A + k*0xB40** |
| table entries / base | 0x171458 / 0x171504 | identity | 0x40829458 / 0x40829504 | 0x829458 / 0x829504 |
| pool end | 0x126D18 | 0x186D18 | - | - |

The lane's T2 addresses (0x7D1758 + k*0xB40) read **ARM code** - image bytes at
CA 0x119758+k*0xB40+2 are 0x60/0xD3/0x14/0x4F (nibbles 0/3/4/F). The original bench
7/7/4/7 can only come from the **true** addresses - the bench probe was right, the lane's
conversion was the bug.

## T8 - what the bodies really hold (live) [live data]

| k | head u32 @ phys 0x40831758+k*0xB40 | byte2 | nibble (the builder's read) | deref node {+0, +4} |
| ---: | --- | ---: | ---: | --- |
| 0 | 0x00179B90 | 0x17 | **7** | {0x0017A658, 0x00179758 = the head} |
| 1 | 0x0017328C | 0x17 | **7** | {0x001795A8, 0x0017A298 = the head} |
| 2 | 0x0014CFB8 | 0x14 | **4** | {0x00000000, 0x00000000} (zeroed BSS) |
| 3 | 0x0017B8EC | 0x17 | **7** | {0x0017B914, 0x0017ADFC} (threaded) |
| 4 | 0x00000000 (post-C2) | 0x00 | 0 | - |

Each body's word0 is a linked-list "next" pointer; the cells are 8-byte {next, prev}
nodes (the create helper's own idiom at 0xFE756-0xFE766). The nibble the builder copies
is **byte2 of that pointer** - not a programmed byte field. The lane's T3 ({id,0,0,0}
heads) describes the *create-helper's* record, which lives in a **different arena**
(T9), not these bodies.

## T9 - the two arenas [V]

| view | base | entries | base field | used by |
| --- | ---: | ---: | --- | --- |
| chipmgr (literal 0x170E08) | 0x170E08 | u32[+0x650+4*idx] = 0x171458 | u16[+0x6FC] = 0x171504 | **0xBC524 - the builder's resolver** (the pool bodies) |
| arena (0xFE558(0) returns **0x1ADB80**) | 0x1ADB80 | u32[+0x630+4*idx] = **0x1AE1B0** | u16[+0x6DC] = **0x1AE25C** | **0xFE578 / 0x961AE - the create path** ({id,G1,G2,0} records) |

The lane's "0x170E28+0x630 == 0x171458: THE SAME TABLE" claim is false for the runtime
resolver: 0xFE558(0) loads the constant 0x1ADB80 (literal at 0xFE574). The key-0x64
create (0x449E4 → 0x961AE → 0xFE6BC) and the boot's module-18 create (0x4882C → 0x48862)
write the arena records; **no code writes {id,0,0,0} into the chipmgr pool bodies** - so
body4 = 0x00000000 post-C2 (the lane's N1 expectation 0x00000004 was against the wrong
object).

## T10 - the corrected nibble semantics [V + live]

The nibble the builder actually reads for the client frames on this boot:
`u8[CA 0x179758 + k*0xB40 + 2] & 0xF` = **7/7/4/7** for k = 0..3 (live-pinned byte2
0x17/0x17/0x14/0x17) → non-zero → dest records 7/4 unwired → 0x102744 = 0 →
0x102760 = 0x8B2D → log 0x4B3, node freed, **no counter** - the exact pass observation.
Nibble 0 requires byte2 = 0, which only zeroed bodies have (ctx4 on this boot); zero
deliveries were observed, so no frame resolved through a zeroed body. **The drop is
real; the 7/7/4/7 was a correct reading, not a probe offset error.**
