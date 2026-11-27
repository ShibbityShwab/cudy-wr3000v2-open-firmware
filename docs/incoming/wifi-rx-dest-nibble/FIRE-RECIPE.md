# FIRE-RECIPE - the dest-nibble verification pass (read-only, Lead fires)

**Lane:** wifi-rx-dest-nibble. HOST-ONLY lane: this document is the procedure only; the
Lead fires with a human at the bench, bench link PASS and the recovery door READY
(RUNBOOK). Every item is a load. **No writes anywhere** (the standard H2D ladder posts
are the only exception, as in every prior pass). One coherent boot per tuple.

**Goal:** settle Q3 in one pass - does the box really hold 7/7/4/7 in the module-ctx
nibble bytes, or are they 0 as every located writer produces? - and then judge the
builder's drop: **PASS = the host dest nibble 0 AND host frames > 0 with page golden /
mask 0** (the lane's acceptance criterion).

The discriminating trick: read the **same bytes two ways** - the full u32 first word of
each module context (`{id, ctx[1], ctx[2], ctx[3]}`) AND the nibble byte
`u8[ctx+2]&0xF`. If the two reads disagree about byte2, the P22 nibble arithmetic is
the bug; if they agree and byte2 is non-zero, an unlocated writer exists and the
step-wise re-read names it.

## Preconditions

1. tools/bench-link.sh PASS; recovery door armed (tools/recovery-card.sh) - the Lead's job.
2. The RX-pass boot shape: C2 ctx-create **type 1** (module 4) + txq_sync72, interface
   add pre-ACTIVE (clean refusal), hostapd AP-ENABLED, beacons on air, no client.
3. Read helper loaded; refuses unaligned reads and the RC misc window.
4. Freeze the tuple: one boot for the whole pack; note the boot ID / uptime.

## Steps (one pass)

1. **N0 pre-ladder:** read u32 @ BAR0 0x7D1758 (ctx0), 0x7D1A98 (ctx1), 0x7D1FD8
   (ctx2), 0x7D2518 (ctx3). Expect 0x00000000 each (bodies zeroed by the boot loop
   0x49242). Also read the 19 nibble bytes 0x7D175A + k*0xB40 (u8 each) - expect 0x00.
2. **N1 post-C2:** read u32 @ 0x7D4458 (ctx4 head). Expect **0x00000004** (id=4,
   ctx[1]=ctx[2]=ctx[3]=0) - the direct proof that the key-0x64 create writes nibble 0.
3. **N2 post-AP-plan:** re-read the 19 nibble bytes + u32 heads of ctx0..3. Re-read
   after **each** plan step (vap_add, desc_table, dfs_mode, ap_chan, ap_ssid, ap_cfg,
   band_start, ap_vap_start) if budget allows - one extra read set per step, no writes.
4. **N3 stimulus:** the standard auth burst; record the P24 counter dword
   (0x4082D8B0) pre/post and the host D2H catalogue delta.
5. **N4 post-stimulus:** re-read the nibble bytes + u32 heads one last time (the
   exception path hypothesis: the boot recorded mask 0x04000010 - note the mask CA
   0x40008 at every stage too).
6. **Stop and report:** one dated mem-entries entry with the per-stage table.

## Decision table

| observation | conclusion | next |
| --- | --- | --- |
| N1 ctx4 head = 0x00000004, N2/N4 nibbles all 0x00 | the nibble is 0 by construction (lane confirmed); the 7/7/4/7 was the P22 probe's arithmetic | the drop moves to the builder's other no-counter gates: **class nibble {1,2} gate 0xB9864** (RX descriptor content decode) |
| u32 head shows byte2 != 0 but the u8 nibble read at the same address says 0 (or vice versa) | the two read paths disagree at the same address | the harness conversion is wrong; fix the probe, re-read |
| u32 head AND u8 nibble both show a non-zero byte2 | an unlocated writer exists (hypothesis B) | the step-wise N2 re-read names the ladder step; then hunt that worker |
| nibbles all 0, stimulus delivers g1 id13 (host frames > 0), page golden, mask 0 | **PASS - the dest-nibble gate is closed** | record and close the F1 |
| nibbles all 0, no g1 id13, mask 0, counters move | the drop is Gclass/G7 or the descriptor content | decode the RX descriptor class/forward bytes (the woc-class/desc-table family) |

## Abort / safety

* Any failed read: record the address, width and returned status, **stop** - do not
  retry another width or address.
* Any counter that moves without a stimulus: re-baseline on a quiet BSS.
* Never write CA 0x400392F0. Never read the RC misc window 0x10160000..0x1016FFFF.
* No vendor binary, firmware byte or secret leaves the machine from this lane.
* The nibble probe addresses: ctx(k)+2 BAR0 = 0x7D175A + k*0xB40 (k = 0..18); the table
  stays at 0x829458 (19 u32) / 0x829504 (u16) - do not mix the two windows (this is the
  suspected bug being tested).

---

# CORRECTIONS (2026-11-28 live destnib pass) - the recipe's addresses and expectations are superseded

**The 0x7D1758-family window is WRONG (it reads ARM code).** The table entries are
firmware-window addresses; the ctx pool maps with **+0x60000**: ctx(k) = CA
0x179758 + k*0xB40 = phys 0x40831758 + k*0xB40 = BAR0 0x831758 + k*0xB40. The live pass
already read the corrected addresses; the corrected recipe below re-reads them to lock
the verdict in one pass.

## Corrected steps (one pass, read-only, Lead fires)

1. **N0c pre-ladder:** read u32 @ BAR0 0x831758 / 0x832298 / 0x832DD8 / 0x833918
   (ctx0-3 heads). Expect the list pointers **0x00179B90 / 0x0017328C / 0x0014CFB8 /
   0x0017B8EC** - NOT 0x00000000 (bodies are populated at boot; the flat-ctx model is
   dead). Read the nibble bytes u8 @ 0x83175A + k*0xB40 - expect **0x17/0x17/0x14/0x17
   for k=0..3 (nibbles 7/7/4/7)**.
2. **N4c post-C2:** read u32 @ 0x834458 (ctx4). Expect **0x00000000** - the 0x64 create
   writes the 0x1ADB80-arena record via 0x961AE/0xFE578, never this pool body.
3. **N4d-g chain:** read the deref nodes 0x831B90 / 0x82B28C / 0x824FB8 / 0x8338EC (+4
   each) - expect {0x0017A658, 0x00179758} / {0x001795A8, 0x0017A298} / {0, 0} /
   {0x0017B914, 0x0017ADFC}.
4. **N10c arena table:** read u32 @ 0x84A1B0 (the 0x1ADB80-arena entries 0x1AE1B0..) and
   u16 @ 0x84A25C (base) - the create record the ladder really programs ([U] first read).
5. **Stimulus + P24 + host catalogue:** unchanged from the old steps 3-6 (counters
   pre/post, mask, D2H delta).
6. **Stop and report:** one dated mem-entries entry with the per-stage table.

## Corrected decision table

| observation | conclusion | next |
| --- | --- | --- |
| N0c-N3c byte2&0xF = 7/7/4/7, no g1 id13, counters only +0xCC0/+0xCC1 | **the builder reads non-zero nibbles from the true records; the 0x8B2D no-counter drop is REAL** (this boot's datum confirmed) | hunt the pool-body word0 writer and the forward-index (u8[rxinfo+6]) selection - decode targets, not a missing config message |
| N0c-N3c byte2 == 0 (all zero) | the bodies were never populated on that boot | the drop moved to an earlier gate (0x914CC / class nibble 0xB9864); re-run the rxdisp2 C6 ladder |
| N4c != 0 | the create unexpectedly reached the pool body | re-derive the 0x1AE1B0 arena table fill |
| N5c nibble byte and N0c head byte2 disagree | read error at one of the two addresses | record both, stop (no retry) |

The PASS criterion changes: **PASS = the corrected heads' byte2&0xF read 7/7/4/7
(i.e. the lane's "nibble 0 by construction" is refuted and the C6 dest-nibble drop is
confirmed on this boot)**; the "nibble all 0 + stimulus delivers g1 id13" row of the old
table can no longer happen while the bodies hold pointers.
