# TABLES - the create-path gates, the create-desc object, the writer census, the fix addresses

**Lane:** wifi-rx-create-landing. CA = file offset + 0x40000. Every row is asserted by
tools/wifi_rx_create_landing_re.py --selftest (39/39 PASS). Grades: [V] re-derived here,
[V*] committed earlier lane / bench, [I] inference, [U] needs a device read.

## T1 - the key-0x64 create path, gate by gate (the C2 frame: hdr[3]=4, key 0x64, data = {3,4,0,0,4,0,...}) [V]

| step | site | gate | bench boot | result |
| --- | --- | --- | --- | --- |
| dispatcher ctx | 0x43D72-0x43D7A | FE578(0, hdr[3]=4) = entry4+base = 0x11C458 != 0 | table boot-filled (live N0c) | PASS |
| key lookup | 0x43D8E-0x43DBE | u16[hdr+0x14]=0x64 -> table A[1] = 0x449E4 | static table | PASS |
| worker gate A | 0x449F2-0x449F8 | FE578(0, data[1]=4) != 0 | = 0x11C458 | PASS |
| **free-check** | **0x44A08-0x44A10** | 0x9438C(body4[1]) != 0, i.e. body4[1] == 0 | body4 = 0x00000000 | **PASS (not the bug)** |
| gate C | 0x44A28-0x44A2C | 0xBC726(data[4]=4) == 0 (per-id refcount) | 4 <= 0x12 | PASS |
| gate D | 0x44A4E-0x44A54 | FE578(0, data[4]=4) != 0 | = 0x11C458 | PASS |
| G load | 0x44A98 | r5 = u32[0x169E90] | **= 0 (cell never initialized)** | r5 = 0 |
| **THE GATE** | **0xFE6C6** | FE6BC `cbz r1` -> log 0x2FD, return 0x64 | r1 = 0 | **REFUSED** |
| head write | 0xFE6DA-0xFE6F8 | body = {id, G1, G2=0, 0}, body[8] = G[4] | never reached | body4 stays 0 |
| refusal tail | 0x44AB0-0x44AE6 | log 0x1F9, 0x943CC(body[2], id), return 0x64 | consumed anyway | body4 = 0 [V*] |

## T2 - the create-desc object 0x169E90 (BSS, beyond the image) [V]

| field | CA | writer | value |
| --- | --- | --- | --- |
| **word0 (the G pointer)** | 0x169E90 | **only** 0x486A8 `str r5,[r7],#8` (boot create) | 0x170E28 when it lands; **0 on the bench boot** |
| +4 | 0x169E94 | none | 0 |
| +8 | 0x169E98 | none | 0 (read by boot create 0x4883A -> body18[0x4B0]) |
| +0x14 ring limit | 0x169EA4 | 0x49282 `str r3,[r0,#0x14]!` | 0x100 |
| +0x18 ring head | 0x169EA8 | 0x49278 | 0x169EAC |
| +0x20 refcount | 0x169EB0 | 0x485C4 (++), 0x95F4A (--), 0x49296 (reset) | 0 |
| +5/+6/+7 | 0x169E95..97 | boot create 0x487BE/0x487CA/0x487D2 (only if it gets there) | 0xFF/0/0 |

Census (E3): the only code sites materializing 0x169E80..0x169ED0 are 0x485BA/0x49268/
0x9439E/0x95F40/0x97EC6/0xB6D04/0xB6D0A/0xB6F4C/0xB6F54 (code) + 0x104FC8 (data: the
static log-args table at 0x10533C). None stores word0 or +4; the B6D/B6F stores are the
RX statistics counters at 0x169E80..0x169E8F, a different object.

## T3 - the boot-order defect (why word0 stays 0 on every boot) [V + V* corroboration]

| fact | site | pin |
| --- | --- | --- |
| the create task's ring pop | 0x48554 `bl 0xfe5c0` with r0 = 0x171448 (= 0x170E28+0x620) | F1 |
| empty ring -> return 0 -> log 0x83, r4 = 0x8B2D | 0xFE5C2/0xFE5E6, 0x4855A-0x48562 | F2/F3 |
| the only ring-item push | 0x4922E `bl 0xfe5ea` (arena-init; the 6 FE5EA sites are enumerated) | F5 |
| the create task (0x48480-0x48F66) sits before the arena-init (0x491C0-0x49300); error tail `b.w 0x492f6` | 0x484B4 | F6 |
| bench corroboration: body18 = 0 [V*] (the boot create never reached its own FE6BC at 0x48862) while the table IS filled [V*] | N9c / N0c reads | F7 |

## T4 - the ctx-head writer census (Q2) [V]

| census | scope | result |
| --- | --- | --- |
| H1 | literal census: 0x119758 sites; literals in [0x119758+0x30, 0x126D18) | one site (0x4922A); none |
| H2 | physical pool literals 0x40831758..0x4083ED18 (MAC DMA programming) | none |
| H3 | str/strd [rec]/[rec+4] through resolver returns (rxidx F3 re-run) | none |
| H4 | stores through registers loaded from the table region (0x630..0x6D0) | none |
| H5 | the list-idiom init 0xFE756-0xFE766: writes body+0xFC..+0x17C + heads at +0x17C/+0x180 | never word0; live heads are outside this range (G1) |
| H6 | 0xFDA0C init at +0x400 (0xDEAD4EAD block) | never word0 |

Live heads (G1, bench-cited): body0 = 0x00179B90 (02:30 boot: 0x00179BA8), body1 =
0x0017328C, body2 = 0x0014CFB8, body3 = 0x0017B8EC, body4 = 0x00000000 -> byte2 nibbles
7/7/4/7/0. Verdict: no CPU instruction can write them -> MAC RX hardware pool-region
writes (leading) or a host window write; the list-init is excluded. The stepwise re-read
(FIRE-RECIPE N0/N1/N2/N5) discriminates. [I]

## T5 - the fix writes and the probe pack (addresses, values only) [V]

| action | BAR0 | phys | value |
| --- | --- | --- | --- |
| W1 open the G gate | 0x821E90 | 0x40821E90 | u32 0x00017028 |
| W2 record heads (k = 0..4) | 0x831758+k*0xB40 | 0x40831758+k*0xB40 | u32 0x0000000k |
| D1 read create-desc word0 | 0x821E90 | 0x40821E90 | expect 0 pre-fix, 0x00017028 post-fix |
| D2 read arena ring | 0x829448 | 0x40829448 | u8 count (=1), u32 buffer |
| D3 read body18 | 0x83E1D8 | 0x4083E1D8 | 0 (boot create never landed) |
| N1 read body4 (post-C2) | 0x834458 | 0x40834458 | **expect 0x00000004** |
| N2 nibble pass (k = 0..18) | 0x83175A+k*0xB40 | 0x4083175A+k*0xB40 | u8 & 0xF == 0 |
| N5 re-read heads + nibbles | as above | as above | unchanged == 0 |

The G arena: CA 0x170E28 (phys 0x40828E28, BAR0 0x828E28); G[2] = byte[0x170E2A] = 0 by
the arena-init memset (D4) - the value that lands in body[2] = the dest nibble source.

## T6 - bench pins [V* cited]

From `build/evidence-bench-gates/2026-11-28-rxidx-pass/box-state.txt` (mem-entries
2026-11-28 02:30): body4 @ phys 0x40834458 = 0x00000000 post-C2 on two boots (expected
{4,0,0,0}); the ctx heads 0x00179BA8/0x0017328C/0x0014CFB8/0x0017B8EC (ctx0 moved
+0x18 from the 01:00 pass's 0x00179B90); the C2 pair ran (phase ACTIVE, ctx_created=1,
consumed); AP frames posted (7 consumed); golden:1/mask 0. From the 01:00 pass: body18
(BAR0 0x83E1D8) = 0x00000000; the table entries 0x119758/0x11A298/0x11ADD8/0x11B918 at
BAR0 0x829458.
