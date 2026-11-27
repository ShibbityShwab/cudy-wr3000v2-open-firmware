# PROBES - the dest-nibble read-only pack (N0-N8)

**Lane:** wifi-rx-dest-nibble. Host BAR0 region-5 convention: BAR0 offset = CA +
0x6B8000 (firmware RAM). All reads are loads; the Lead fires. Pack emitted by
`tools/fw_destnib_re.py --probes` (asserted by --selftest 69/69).

## N0 - module-ctx first words (the discriminator)

| probe | address (BAR0) | width | expected | decides |
| --- | ---: | --- | --- | --- |
| ctx0 head | 0x7D1758 | u32 | 0x00000000 pre-ladder; == module id after its create | byte2 nibble source |
| ctx1 head | 0x7D1A98 | u32 | as ctx0 | - |
| ctx2 head | 0x7D1FD8 | u32 | as ctx0 | - |
| ctx3 head | 0x7D2518 | u32 | as ctx0 | - |
| ctx4 head | 0x7D4458 | u32 | **0x00000004** after the C2 ctx-create t1 | the create writes {id,0,0,0} -> nibble 0 |

The u32 head read and the u8 nibble read of the same address must agree on byte 2; a
disagreement proves the P22 nibble arithmetic is wrong (hypothesis A).

## N5 - the 19 nibble bytes

`u8 @ 0x7D175A + k*0xB40`, k = 0..18. Expected **0x00** on every stage of the ladder
(the only ctx[2] writer is 0xFE6DC with G[2] = 0; the vendor stock census agrees:
"bid byte always 0x01").

## N6/N7 - the table itself

| probe | address (BAR0) | width | expected |
| --- | ---: | --- | --- |
| base u16 | 0x829504 | 2 | 0x0000 |
| entries | 0x829458 | 19 x u32 | 0x119758 + k*0xB40 (stride 0xB40) |

## N8 - the counter ladder (unchanged from rxdisp2 P24)

band0 +0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE at BAR0 0x4082D8B0.. (pre/post the
auth stimulus). +0xCC1 moving with +0xCC5/+0xCCE static + no g1 id13 = the builder's
no-counter drop (dest nibble or class-nibble gates).

## Interpretation matrix

| read | meaning | next |
| --- | --- | --- |
| N1 = {4,0,0,0}, N5 all 0, stimulus delivers g1 id13 | nibble gate closed, host path open | PASS; close the F1 |
| N5 non-zero AND N0 u32 confirms non-zero byte2 | unlocated writer (hypothesis B) | step-wise re-read names the ladder step |
| N5 non-zero but N0 u32 says byte2 == 0 | P22 probe arithmetic bug | fix the harness conversion |
| N5 all 0, no g1 id13, counters move, mask 0 | drop is Gclass (0xB9864) / descriptor content | class-nibble decode lane |

Safety: no writes; never write CA 0x400392F0; never read 0x10160000..0x1016FFFF; stop
on any failed read (no retry of another width).

---

# CORRECTIONS (2026-11-28 live destnib pass)

**The N0-N5 addresses above are WRONG (they read ARM code).** The table entries are
firmware-window addresses: the ctx pool needs **+0x60000**. Corrected pack (emitted by
`tools/fw_destnib_re.py --probes`, asserted by --selftest 96/96):

| probe | address (BAR0) | phys | width | corrected expectation |
| --- | ---: | ---: | --- | --- |
| N0c | ctx0 head | 0x831758 | 0x40831758 | u32 | **0x00179B90** (list pointer); byte2&0xF = **7** |
| N1c | ctx1 head | 0x832298 | 0x40832298 | u32 | **0x0017328C**; byte2&0xF = **7** |
| N2c | ctx2 head | 0x832DD8 | 0x40832DD8 | u32 | **0x0014CFB8**; byte2&0xF = **4** |
| N3c | ctx3 head | 0x833918 | 0x40833918 | u32 | **0x0017B8EC**; byte2&0xF = **7** |
| N4c | ctx4 head (post-C2) | 0x834458 | 0x40834458 | u32 | **0x00000000** - the 0x64 create writes the 0x1ADB80-arena record (0x961AE/0xFE578), not this body |
| N4d | ctx0 node | 0x831B90 | - | 8 | {0x0017A658, 0x00179758} - node.next, node.prev = the head |
| N4e | ctx1 node | 0x82B28C | - | 8 | {0x001795A8, 0x0017A298} |
| N4f | ctx2 node | 0x824FB8 | - | 8 | {0, 0} zeroed BSS (fold-corrected 0x86CFB8 also BSS) |
| N4g | ctx3 node | 0x8338EC | - | 8 | {0x0017B914, 0x0017ADFC} |
| N5c | the builder's nibble bytes | 0x83175A + k*0xB40 | - | 19 x u8 | **0x17/0x17/0x14/0x17 for k=0..3 → nibbles 7/7/4/7**; 0x00 for k=4 |
| N6 | table base u16 | 0x829504 | 0x40829504 | 2 | 0x0000 (identity window - unchanged) |
| N7 | table entries | 0x829458 | 0x40829458 | 0x4C | 0x119758 + k*0xB40 (fw-window values) |
| N9c | ctx18 head | 0x83E1D8 | - | u32 | 0x00000000 (no code writes {id,0,0,0} into pool bodies) |
| N10c | create record table (the real ctx target) | 0x84A1B0 | - | 4 | u32[0x84A1C0 + 4*idx] + u16[0x84A25C], [U] - the {id,G1,G2,0} record the 0x64 create writes |

## Corrected interpretation matrix

| read | meaning | next |
| --- | --- | --- |
| N0c-N3c byte2&0xF = 7/7/4/7 | **the builder reads non-zero nibbles from the true records → the 0x8B2D silent drop is REAL** (this boot's datum) | the fix is the forward-index selection (u8[rxinfo+6]) / the pool-body word0 writer - decode targets, not a missing config message |
| N0c-N3c byte2 == 0 | the bodies were zeroed/never populated | the drop moved to an earlier no-counter gate (0x914CC/class nibble 0xB9864) |
| N4c != 0x00000000 | the 0x64 create reached the pool body after all (unexpected) | re-derive the create path's arena table 0x1AE1B0 |
| any 0x7D1758-family read | ARM code words | the OLD window must not be used; use +0x60000 |
