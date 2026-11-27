# FIRE-RECIPE - the rxinfo[6] verification pass (read-only, Lead fires)

**Lane:** wifi-rx-idx-field. HOST-ONLY lane: this document is the procedure only; the
Lead fires with a human at the bench, bench link PASS and the recovery door READY
(RUNBOOK). Every item is a load. **No writes anywhere** (the standard H2D ladder posts
are the only exception, as in every prior pass). One coherent boot per tuple.

**Goal:** close the lane's honest residual in one pass - read the live `u8[rxinfo+6]`
resolution chain deterministically (no race: the fan-out writes `info[6] = u8[record]`
= the module id from the chip list, so the idx values are the chip-list ids) - and
judge the fix: **PASS = the live idx resolves to a nibble-0 slot AND host frames > 0
with page golden / mask 0.**

## The deterministic chain being probed (from the lane)

```
chip = 0x15ca08 + 0x1b68*u8[band+1]            (band0: chip0 = 0x15ca08)
n    = u8[chip+0x12]                           (module count)
ids  = u8[chip+k], k = 0..n-1                  (the fan-out's info[6] values)
body = u16[0x171504] + u32[0x171458 + 4*id]    (0xBC524; fw-window value, 0x119758-class)
nibble(id) = u8[body_ca + 2] & 0xF             (the builder's dest nibble, 0xBA15C)
body_ca = body + 0x60000                       (the pool window fold, destnib C1)
```

## Preconditions

1. tools/bench-link.sh PASS; recovery door armed (tools/recovery-card.sh) - the Lead's job.
2. The RX-pass boot shape: C2 ctx-create **type 1** (module 4) + txq_sync72, interface
   add pre-ACTIVE (clean refusal), hostapd AP-ENABLED, beacons on air, no client.
3. Read helper loaded; refuses unaligned reads and the RC misc window.
4. Freeze the tuple: one boot for the whole pack; note the boot ID / uptime.

## Steps (one pass)

1. **N0 pre-ladder:** read the 19 body heads u32 @ BAR0 0x831758 + k*0xB40 (k=0..4 is
   enough). Expect the boot fill {0,0,0,0} (memset) - the 2026-11-28 pass already showed
   the pointer values 0x179B90/0x17328C/0x14CFB8/0x17B8EC on a live boot, so record
   whatever they are and note the boot ID.
2. **N1 post-C2 (the create-landing check, the PRIMARY discriminator):** read u32 @ BAR0
   0x834458 (body4). **Expect {4,0,0,0}** - the 0x64 create writes body4 = {id=4, G1=0,
   G2=0, 0}. The previous pass read **0x00000000** = the create did NOT land; if it
   reads 0 again, the free-check `u8[body[data[1]]+1] == 0` at 0x44A08-0x44A10 (or a
   dispatch miss) refused it, and the ladder's create slot/order is the fix target.
3. **N2 post-AP-plan:** re-read bodies 0..18 word0 + the 19 nibble bytes u8 @ BAR0
   0x83175A + k*0xB40. Record which bodies show {id, *, 0, *} heads (created) vs
   pointers/zero (not created).
4. **N3 the static resolution chain (the live rxinfo[6], race-free):** read
   u8[chip+0x12] @ phys 0x40814A1A and u8[chip+k] @ phys 0x40814A08+k ([U] window flag:
   identity, per the P21 datum - if the ids look insane, try the pool-window fold
   0x40834A08+k and record both). For each id <= 0x12: entry = u32 @ phys 0x40829458 +
   4*id, base = u16 @ phys 0x40829504, body = entry + base, nibble = u8[phys 0x40000000
   + 0x6B8000 + body + 0x60000 + 2] & 0xF. **This nibble IS the byte the builder copies
   for a frame fanned out to that module** (the idx = the id).
5. **N4 stimulus + counters:** the standard auth burst; P24 dword @ BAR0 0x4082D8B0
   pre/post (+0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE); the host D2H catalogue delta
   (g1 id13 = RX mgmt delivery); mask CA 0x40008 read.
6. **N5 post-stimulus:** re-read the 19 heads + nibbles one last time (names a
   stimulus-triggered writer); optionally the opportunistic queue read (RACY,
   best-effort): node = u32 @ phys 0x40829C94 (q1 list-head item, if still queued),
   poolbase = pool_table(flavor) + {0x44, 0x25C, 0x324, 0x684}[flavor] *
   (slot_idx - count) with flavor = ubfx(u8[node+5],1,3), slot_idx = u8[node+7]<<4 |
   u8[node+6]>>4, tables {0x1048C48, 0x1042DE8, 0x103B048, 0x102ABA8}[flavor] - then
   idx = u8[poolbase + 0x12] (info = poolbase + 0xC). Record it, do not judge on it.
7. **Stop and report:** one dated mem-entries entry with the per-stage table.

## Decision table

| observation | conclusion | next |
| --- | --- | --- |
| N1 body4 = {4,0,0,0}; N3 every chip-list id -> nibble 0; stimulus delivers g1 id13, page golden, mask 0 | **PASS - the rxidx gate is closed** | record and close the F1 |
| N1 body4 = 0x00000000 again | the key-0x64 create never lands in the pool body | fix the ladder's create slot/order (the free-check 0x44A08 refuses when `body[data[1]]+1 != 0`); re-fire |
| N1 landed but some chip-list id's body holds pointers/zero and nibble != 0 | a non-CPU writer overwrote the head (MAC DMA / host window) | the stepwise N0-N5 re-read names the trigger; add the fail-closed host gate (read the 19 nibbles, refuse `BLOCKED-DEST-NIBBLE` on non-zero) |
| N3 ids read 0x90/0x8C/0xB8/0xEC-class (> 0x12) | the records were pointer-headed when the fan-out read their byte0 -> info[6] > 0x12 -> G7 drop (log 0x49F) instead of the nibble drop | the same root cause (uncreated/overwritten records); the fix is unchanged |
| nibbles 0 but no g1 id13, mask 0, counters move | the drop moved to the earlier no-counter gates (Gclass 0xB9864 / 0x914CC callbacks) | the class-nibble decode lane |

## Abort / safety

* Any failed read: record the address, width and returned status, **stop** - do not
  retry another width or address.
* Any counter that moves without a stimulus: re-baseline on a quiet BSS.
* Never write CA 0x400392F0. Never read the RC misc window 0x10160000..0x1016FFFF.
* No vendor binary, firmware byte or secret leaves the machine from this lane.
* Window rules (the traps this lane found): the chip objects (0x15CA08-class) read
  IDENTITY (phys 0x40814A08, per the P21 datum); the pool bodies (0x119758-class) read
  with the **+0x60000 fold** (phys 0x40831758+k*0xB40); the table/base read identity
  (0x40829458 / 0x40829504). Do not mix the two windows - that is exactly the bug class
  the destnib corrections chased.
