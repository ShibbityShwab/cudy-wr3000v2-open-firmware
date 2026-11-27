# TABLES - the one table, the record head, the rxinfo field map and the writer census

**Lane:** wifi-rx-idx-field. CA = file offset + 0x40000. Every row is asserted by
tools/wifi_rx_idx_field_re.py --selftest (38/38 PASS). Grades: [V] re-derived here,
[V*] committed earlier lane / bench, [I] inference, [U] needs a device read.

## T1 - ONE table, two views [V]

| view | base literal | entries | base u16 | resolves |
| --- | ---: | ---: | ---: | --- |
| chip-manager (0xBC524) | 0x170E08 (@0xBC564) | `u32[+0x650 + 4*idx]` = **0x171458** | `u16[+0x6FC]` = **0x171504** | the CRX builder's per-frame dest |
| arena (0xFE578) | 0x943AC(0) = **0x170E28** (@0x943C8) | `u32[(0x18C+idx)*4]` = **0x171458** | `u16[+0x6DC]` = **0x171504** | the create path's record |

`0x170E08 + 0x650 == 0x170E28 + 0x630 == 0x171458` and
`0x170E08 + 0x6FC == 0x170E28 + 0x6DC == 0x171504` (asserted A7). **0xFE578 does NOT
read a "0x1ADB80 arena"**: at 0xFE578 the entry load (0xFE5AC/0xFE5B0) uses `r0 = the
0x943AC return` (0x170E28), not the 0xFE558 return - the instruction order at
0xFE582-0xFE5B4 is the proof (asserted A6). `0xFE558(0)` returns the constant 0x1ADB80
(@0xFE574) purely as a non-zero readiness sentinel (asserted A3). **The destnib lane's
CORRECTION C3 ("the create writes a second arena's record, that's why body4 = 0") is
REFUTED: the create writes the very pool body the builder reads.**

## T2 - the pool bodies are the module ctx records [V]

| k | fw literal | CA | BAR0 | head written by |
| ---: | ---: | ---: | ---: | --- |
| k | 0x119758 + k*0xB40 | 0x179758 + k*0xB40 | 0x831758 + k*0xB40 | boot memset -> create helper 0xFE6BC |

Record head (0xFE6BC, asserted C2):

| offset | value | meaning |
| ---: | --- | --- |
| +0 | id (data[4]) | module id; the builder copies it to `hdr[3]` |
| +1 | G[1] = byte[0x170E29] = 0 | unit |
| **+2** | **G[2] = byte[0x170E2A] = 0** | **the dest nibble source - MUST be 0 for host delivery** |
| +3 | 0 | pad |
| +4..+7 | data[0], data[0x11], 0, data[0x12] | type/class bytes |
| +8 | G[4] | u32 (the ONLY full-word write in the head region) |
| +0xFC..+0x17C | 16 self-linked 8-byte cells | internal free lists (0xFE756-0xFE766) |
| +0x17C/+0x180 | list heads = last cell | internal lists |
| +0x400 | 0xFDA0C(list-head init) | internal list |

Boot chain (0x49204, asserted B1-B3): memset(0x170E28, 0x700, 0); ring at +0x620
(0xFE5EA push 1, head at +0x628); `[0x171504] = 0`; loop k = 0..18 (19 iterations,
0xD5C0 = 19*0xB40): `table[0x171458+4k] = payload + 0x119758 + k*0xB40`,
`memset(body, 0xB40, 0)`, `byte[0x170E28+0x6C8+k] = 0`; pool end `[0x170E28+0x6FC] =
0x126D18`; id-bitmap `[+0x6F8] = 0x118C6C`, limits `[+0x6F0] = 0x92`, `[+0x6F4] = 5`,
`[+0x6EC] = 0x388`. The boot task itself then creates **module 18 (id 0x12)** through
0x961AE/0xFE6BC (0x4882C-0x48862, asserted C5) - so body18 = {0x12, 0, 0, 0} on every
boot, stock or bench.

## T3 - the rxinfo 48-byte block and the +6 byte [V]

rxinfo = `0x40CBA(node)` = `0x409EA(node) + 0xC` (the node's **pool-slot record**;
0x409EA resolves the slot base from the node's {class, flavor, slot} bytes via 0x408F8 -
pool tables 0x1048C48/0x1042DE8/0x103B048/0x102ABA8, strides 0x44/0x25C/0x324/0x684, slot table
0x10582B8; asserted D1). The builder normalizes it at 0xB98F8-0xB9A56:
memset(sp+0x30, 0x30, 0) then the field map below, then memcpy back into the slot record
(asserted D2-D4). The descriptor source fields sit at `0x40CCE(node) - 0x20 .. -0x1` =
poolbase+0x1C..+0x3B (asserted D1).

| rxinfo off | sp off | source (descriptor-relative) | field |
| ---: | ---: | --- | --- |
| 0..1 | +0x30 | computed | payload length (frame_len - hdr_len) |
| 2 | +0x32 | u16[-0x12] bits | header length (or 0x10) |
| 4 | +0x34 | u8[-0xE] | class/type byte (the G5/G6 windows) |
| 7 | - | u8[chip+0xD72] (0xB9A7E) | chip field |
| 8 | +0x38 | u8[-0x1D]>>4 (hi), u8[-0x1F] bit4 (lo) | class nibble (Gclass reads 1..2 at 0xB9864) |
| 9 | +0x39 | u8[-0x1F] bits 6,7 + u8[-0x5]&0xF | forward flag bit (Gsel) + ... |
| 10 | +0x3A | u8[-0x1E] | - |
| 11 | +0x3B | u8[-0xD]&0xF | - |
| 12 | +0x3C | u8[-0x5] bit7 | - |
| 13 | +0x3D | u8[-0x6] | - |
| 14 | +0x3E | u8[-0x1C]&7, u8[-0x19]>>7 | - |
| 15 | +0x3F | u8[-0xD]>>4 | - |
| 17:16 | +0x41 | ubfx(u16[-0xA],0,12) | **frame_len (the per-frame loop's 0xBA0F8 read)** |
| 19:18 | +0x43 | ubfx(u16[-0x10],0,12) | - |
| 21:20 | +0x45 | u16[-0x12] | - |
| 23:22 | +0x47 | ubfx(u16[-0xC],4,12) | - |
| 25:24 | +0x49 | ubfx(u16[-0x20],0,12) | - |
| 27:26 | +0x4B | ubfx(u16[-0x8],0,12) | - |
| 29:28 | +0x4D | ubfx(u16[-0x1C],4,12) | - |
| 31:30 | +0x4F | ubfx(u16[-0x1A],0,12) | - |
| **5, 6, 7** | +0x35..0x37 | **NOT written by the normalization** | stay 0 (asserted D3) |

**info[6]'s operative writers (the builder, not the producer):**

| site | writes | value |
| ---: | --- | --- |
| 0x101D56 (routing, called at 0xB9A80) | frame routing decision (dst MAC -> module) | [I] exact store not isolated |
| 0xB9BD6 (class path r8 > 0x1B) | `info[6] = u8[0x961AE(0x12)]` | **0x12** = the chip-manager record's id byte (asserted D7) |
| 0xB9F8C (the 0x12 fan-out, last module) | `info[6] = u8[ctx_record]` | the module id (asserted D8) |
| 0xB9F84-0xB9F8C copies | per-module node copies get the same | the module id |

The producer's original info[6] is **discarded**: the normalization memset + memcpy
overwrite it before any reader (asserted D2/D4). The 0x12 fan-out (0xB9F0E-0xB9F96) walks
`u8[chip+0x12]` module ids (`u8[chip+k]`, k = 0..count-1, resolved via 0xFE578(0, id))
and 0x914CC delivers each copy; the per-frame loop then pops each and runs
idx = info[6] -> 0xBC524 -> nibble.

## T4 - the per-frame loop: raw idx, resolver, nibble [V]

| site | fact |
| ---: | --- |
| 0xBA0F8 | frame_len = u16[info+0x11] |
| **0xBA0FC** | **`ldrb r0, [r0, #6]` - the RAW byte, no ubfx/and/shift** (asserted E1) |
| 0xBA108 | dest = 0xBC524(idx); bounds idx <= 0x12 inside 0xBC524 (0xBC53E-0xBC548) |
| 0xBA110-0xBA12E | G8: frame_len+0x3C+0xC > 0x680 -> log 0x497, **band+0xCC5++** |
| 0xBA134-0xBA142 | G7: dest == 0 -> log 0x49F, free, **no counter** |
| 0xBA15C-0xBA172 | hdr[1] bits7:4 = **u8[dest+2]&0xF** (bfi r3,r2,#4,#4); hdr[2] = u8[dest+1]; hdr[3] = u8[dest] (asserted E3) |
| 0xBA17A | post 0x102760; non-zero -> log 0x4B3, free, **no counter** (asserted E4) |
| 0x1027A0-0x1027AA | 0x102760 indexes dest record = 0x171B6C + 0x448 + 0x18*hdr[9] (asserted G2) |

So `idx` is a **raw module index**, transformed nowhere; the only transform is the
`<= 0x12` bound inside 0xBC524. Nibble 0 = the only wired destination (map 0x103FB8:
dest start 0, count 1 - asserted F5) = host delivery; nibbles 1..15 = unwired dest
records = the 0x8B2D silent drop.

## T5 - the writer census (who can write the pool bodies) [V]

| writer | what it writes | verdict |
| --- | --- | --- |
| boot chain 0x49242 | memset(body, 0xB40, 0) | bodies are zero at boot |
| create helper 0xFE6BC | bytes {id, G1, G2, 0, type, d11, 0, d12} + u32 G[4] at +8 | the ONLY head writer |
| 0xFE6BC list idiom | 16 self-linked cells at +0xFC..+0x17C | never touches word0 |
| **any other code** | - | **none**: literal census F1/F2 (0x119758 at exactly one code site) + resolver-store census F3 (no full-word store at [rec]/[rec+4] through any of 0xBC524/0xFE578/0x961AE/0xBC5D6) |

Live (bench-cited, asserted G1): bodies 0-3 word0 = 0x00179B90 / 0x0017328C /
0x0014CFB8 / 0x0017B8EC (8-byte {next, prev} cells with prev = the head), body4 =
0x00000000. Byte2 nibbles = 7/7/4/7/0. Since no CPU instruction can produce them, the
pointer values are written by a **non-CPU writer** (the MAC RX hardware DMA'ing
completion state into the pool region, or a host window write) or by a block copy whose
addresses are computed without literals (none found in the memcpy-site census). The
FIRE-RECIPE's stepwise re-read names the writer's trigger.

## T6 - bench pins [V* cited]

From `build/evidence-bench-gates/2026-11-28-rxpass/box-state.txt` (mem-entries 2026-11-28
01:00) + the destnib N0c-N10c corrected reads: table entries at BAR0 0x829458 =
0x119758/0x11A298/0x11ADD8/0x11B918 (the boot fill - the lane's C1 window correction
confirmed, and now explained: the entries are the boot chain's own output, the same
memory 0xBC524 reads); bodies' byte2 at BAR0 0x83175A+k*0xB40 = 0x17/0x17/0x14/0x17 ->
nibbles 7/7/4/7; body4 @0x834458 = 0x00000000 post-C2 (**the create never landed in the
pool body**); P24 pre 0x00000303 -> post 0x00000F0F (+0xCC0 and +0xCC1 both 3->15);
+0xCCE = 0; mask 0; no g1 id13 delivered.
