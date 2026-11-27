# FIRE-RECIPE - the class-byte verification pass + the W3 class-config write (Lead fires)

**Lane:** wifi-rx-class-gate. HOST-ONLY lane: this document is the procedure only; the
Lead fires with a human at the bench, bench link PASS and the recovery door READY
(RUNBOOK). The probe pass is **read-only** (the standard H2D ladder posts are the only
exception, as in every prior pass). The W3 write is **approval-gated, write-only, never
read back**, and only after the probe proves the class byte is missing.

**Goal:** (1) prove which of the three candidates - the class byte, the dest0 record
content, or the queue/notifier - is the F1's last drop; (2) if it is the class byte,
fire the named W3 fix and verify delivery. **PASS = host frames (g1 id13) > 0 with page
golden / mask 0.**

## The deterministic chain being probed (from the lane)

```
class byte (frame node)  = u8[slotbase + 0x1f] >> 4        (the builder's 0xB9864 read)
slotbase = pool_table(flavor) + stride*(slot_idx - count)   (0x409EA/0x408F8)
flavor = ubfx(u8[node+5],1,3); slot_idx = u8[node+7]<<4 | u8[node+6]>>4
stride = {0x44, 0x25c, 0x324, 0x684}[flavor]
tables = {0x1048c48, 0x1042de8, 0x103b048, 0x102aba8}[flavor]  (read live, identity window)
template byte = u8[fw 0x16fbb8 + 0x1f]  (init-packed from u32[0x400002c4] bits 12-15)
dest0 record  = 0x171fb4: {0, 0x103fb8, 0x171b70, 0x171e1c, 0x171f54, 0}
```

## Preconditions

1. tools/bench-link.sh PASS; recovery door armed (tools/recovery-card.sh) - the Lead's job.
2. The RX-pass boot shape: C2 ctx-create **type 1** (module 4) + txq_sync72, interface
   add pre-ACTIVE (clean refusal), createland D1 open + W2 heads {0,1,2,3,4},
   hostapd AP-ENABLED, **beacons on air**, no client.
3. Read helper loaded; refuses unaligned reads and the RC misc window.
4. Freeze the tuple: one boot for the whole pack; note the boot ID / uptime.

## Steps - the read-only probe pass (one pass)

1. **P0 baseline:** the host D2H catalogue: ready pair + heartbeat, assert no g1 id13 in
   the pre-window.
2. **P-class-A (the deterministic class read):** u8 @ phys **0x40887BD7** (BAR0
   0x887BD7). The byte IS the packed nibble (the init packer wrote
   `ubfx(u32[0x400002c4],12,4)` there). **0 or 3 = the class config is missing**
   (reset default); 1/2 = the class is fine and the drop is elsewhere.
3. **P-class-B (the live frame class, racy, best-effort):** read u32 @ phys 0x4082CFD8
   (band0+0x3E8 list head; also 0x4082CF38 band0+0x348). If != the head address itself:
   node = the value (0x11xxxx-class folds +0x60000 -> phys); compute slotbase with the
   formula above; read u8[slotbase+0x1F] and take its **high nibble** (>> 4) = the class
   the builder reads, and u8[slotbase+0x1D] (fwd-flag byte).
   Record, do not judge on it alone (the lists race with the builder).
4. **P-dest0:** the 6-word head @ phys 0x40829FB4. Expect
   `0x00000000 0x00103FB8 0x00171B70 0x00171E1C 0x00171F54 0x00000000`.
5. **P-q0 / P-g1:** q0 @ phys 0x40829B70 (+8 state, +0x48 count, +0xC0 notifier @
   0x40829C30 expect 0x00171E1C); g1 rec @ phys 0x40829F60 (40 / 0x001191B8 / 0);
   **item[13].stats @ phys 0x40831290** - record the pre value.
6. **P-chip:** u8 @ phys 0x40814A66 = u8[chip0+0x5E] (the G5 window discriminator).
7. **P24 ladder pre:** band0 +0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE @ phys
   0x4082D8B0..
8. **Burst:** the laptop auth burst at the AP (the standard F1 stimulus).
9. **Post-reads:** repeat P0 + P-class-A + P-g1 stats + P24. Compute deltas.

## Decision table

| P-class-A | P-g1 stats delta | P24 deltas | conclusion | next |
| --- | --- | --- | --- | --- |
| nibble 0/3 | 0 | +0xCC0/+0xCC1 move, +0xCC5 0 | **the class byte is the missing field** (S1/S2) | the W3 fix below |
| nibble 1/2 | 0 | move, +0xCC5 0 | the class is fine; the drop is S3-S6 | read info[4]/chip+0x5E live (P-chip + the descriptor head) |
| nibble 1/2 | moves | move, +0xCC5 0 | the builder POSTS; the drop is downstream (S7/S8/TX thread) | re-check P-dest0/P-q0; D2H channel check |
| any | any | +0xCC5 moves | G8 length cap | frame length programming |
| - | - | P0 shows g1 id13 | path works | record and close the F1 |
| P-dest0 != expected or P-q0 notifier != 0x171E1C | - | - | init anomaly (the H2D would be broken too) | init logs; no host fix |

## Steps - the W3 fix (approval-gated; ONLY if the table's first row holds)

1. **Lead approval required.** W3 writes the RC config block word 0x400002C4 - a new
   register class for the bench, with other bit fields unknown. The recovery door stays
   armed; the box is watched for the whole boot.
2. **W3:** one write, write-only, **never read back**: `u32 0x00001000 -> phys
   0x403B82C4` (BAR0 0x3B82C4), issued **before the AP plan** (so the init packer - or
   the MAC - consumes class 1), or, on the already-up boot, right before the stimulus.
3. **Verify only through the visible side:** re-read P-class-A (the packed template
   byte should now hold 1), re-run the burst, and read the D2H catalogue + P-g1 stats +
   P24. **PASS = host g1 id13 > 0, page golden:1, mask 0.**
4. If P-class-A still reads 0 after W3: the packer consumed the reset default at boot
   time - the write must precede the firmware's SMAC RX init (a fresh boot, W3 earliest
   in the ladder), or the lever is the message route (re-run the SMAC RX init family
   0x46C00-0x474A0). Do not loop writes.
5. If P-class-A reads 1 but frames still fail: the class is not the only missing piece -
   stop and report (do not fire further writes).

## Abort / safety

* Any failed read: record the address, width and returned status, **stop** - do not
  retry another width or address.
* Any counter that moves without a stimulus: re-baseline on a quiet BSS.
* Never write CA 0x400392F0. **Never read the RC misc window** (host 0x10160000-class /
  firmware 0x4016xxxx). The W3 write itself is never read back - only the firmware-RAM
  template (0x40887BD7) and the D2H catalogue verify it.
* Window rules (the traps the prior lanes found): the pool bodies (0x119758-class) and
  the template (0x16FBB8) read with the **+0x60000 fold**; the chip objects
  (0x15CA08-class), the map/table (0x103FB8/0x171458-class) and the q/dest records
  (0x171B70-class) read identity. Do not mix the two windows.
* No vendor binary, firmware byte or secret leaves the machine from this lane.

---

## CORRECTIONS (2026-11-28 12:40, classgate3 - the classgate-pass live data + the
chip-type-3 re-derivation; replaces the W3 section above; the Lead fires)

The classgate pass read the WRONG word for the class byte. Live: u32 @ 0x403B82C4 =
**0x7298** (bits 12-15 = 7 = the pool {class,flavor} byte, NOT the class nibble),
u8 @ 0x40887BD7 = 0xff (the +0x60000 fold is a window MISS - the template byte is at
the IDENTITY address 0x40827BD7), dest0 = {0, 0x103FB8, 0x171B70, 0x171E1C, 0x171F54,
0x171FA8} (CONFIRMED, word5 = the group-array end). On our chip (efuse_chip_id 0x186 ->
type 3) the packer variant stamps the class byte from **u32[0x400002CC] bits 9-12**
(0x47586-0x4758C) and the fwd-flag byte from bits 1-4 (0x475C4-0x475CA); the
0x400002C4-bits-12-15 class model is chip-type-1 only. The live class nibble is
**unread** - the corrected pass reads it before any write.

### Corrected probe steps (the read-only pass, one boot)

1. **P0 baseline** - unchanged (ready pair + heartbeat, no g1 id13 pre-window).
2. **P-class-A2 (NEW, decisive):** read **u32 @ phys 0x403B82CC** (BAR0 0x3B82CC) =
   u32[0x400002CC]. Class nibble = **(v>>9)&0xF**; fwd source = (v>>1)&0xF. This is the
   RC CONFIG block (safe, live-pinned - the classgate pass already read 0x403B82C4 from
   the same block); never the banned RC misc window (0x4016xxxx / host 0x10160000-class).
3. **P-class-A (informational):** re-read u32 @ phys 0x403B82C4; expect 0x7298 stable.
   Do NOT write it (see the not-authorized list).
4. **P-class-A3 (best-effort cross-check):** read **u8 @ phys 0x40827BD7** (BAR0
   0x827BD7, the IDENTITY address - 0x16FBB8 sits between the live-pinned identity reads
   0x15E408 [P21] and 0x171D14 [P20b]). The byte's LOW half should equal the nibble from
   step 2 (the builder reads the HIGH half of the SLOT byte after the MAC's stamping).
   Record it; never judge the fix on it.
5. **P-dest0 / P-q0 / P-g1 / P-chip / P24 pre** - unchanged; P-dest0 expectation is now
   {0, 0x103FB8, 0x171B70, 0x171E1C, 0x171F54, **0x171FA8**}.
6. **Burst + post-reads** - unchanged.

### Corrected decision table

| P-class-A2 nibble (bits 9-12 of 0x400002CC) | P-g1 stats delta | conclusion | next |
| --- | --- | --- | --- |
| != 1 (0, 2, 3, 4..15) | 0 | **the class byte is the missing field** (Gclass drops 0/3; Gmgmt drops != 1) | the corrected W3 below |
| 1 | 0 | the class passes; the drop is S3-S6 or the fwd flag | read info[2]/info[4]/chip+0x5E live + the fwd-source nibble from the same read |
| 1 | moves | the builder POSTS; the drop is downstream (S7/S8/TX thread) | re-check P-dest0/P-q0; D2H channel check |
| any | any | P0 shows g1 id13 | path works - record and close the F1 |
| P-dest0 != {0, 0x103FB8, 0x171B70, 0x171E1C, 0x171F54, 0x171FA8} or P-q0 notifier != 0x171E1C | - | init anomaly | init logs; no host fix |

### The corrected W3 (approval-gated; ONLY if the table's first row holds)

1. **Lead approval required.** The write targets RC config word 0x400002CC - a new
   register for the bench. Recovery door armed; the box watched for the whole boot.
2. **W3:** ONE write, write-only, **never read back**: **u32 (v & ~0x1E00) | 0x0200 ->
   phys 0x403B82CC**, where v is the P-class-A2 read (bits 9-12 -> 1; bits 1-4 and all
   other fields preserved). Issue it before the stimulus (or before the AP plan on a
   fresh boot so the init packer consumes it).
3. **Verify only through the visible side:** re-read P-class-A2 is NOT part of the
   verify (never read the written register back) - re-run the burst and read the D2H
   catalogue + P-g1 stats + P24. **PASS = host g1 id13 > 0, page golden:1, mask 0.**
4. If no delivery change with a moved P-g1 stats: the template was consumed at init -
   fresh boot, W3 earliest in the ladder, or the message route (re-run the SMAC RX init
   family 0x46C00-0x474A0). Do not loop writes.
5. If P-class-A2 read a nibble 1 and frames still fail: the class is not the missing
   piece - stop and report (do not fire any write).

### NOT AUTHORIZED (never fire, from the refuted model)

* **u32 0x00001000 -> 0x403B82C4** (the original W3): clears bits 3/4/7/9/13/14
  (template+1/+2/+0x15) and does not touch the class byte on chip-type 3.
* **u32 0x00001298 -> 0x403B82C4** (the mission's RMW): bits 12-15 of 0x400002C4 are
  the pool {class,flavor} field on ALL chips - 0x1298 would flip flavor 3->0 (pool
  0x102ABA8/0x684 -> 0x1048C48/0x44) and break the slot resolver (0x409EA/0x408F8)
  while leaving the class byte untouched.

### Abort / safety (unchanged rules + the corrected windows)

* Any failed read: record address/width/status, stop; no retries with another width.
* Never write CA 0x400392F0. **Never read the RC misc window** (host 0x10160000-class /
  firmware 0x4016xxxx). The RC CONFIG block reads (0x40000280-0x40000300 incl. 0x403B82C4
  and 0x403B82CC) are safe (live-pinned). The W3 write is never read back.
* Window rules: pool bodies (0x119758-class, runtime +0x60000) read identity on the
  runtime address (0x179758-class); chip objects (0x15CA08-class), the map/table
  (0x103FB8/0x171458-class), the q/dest records (0x171B70-class) and **the template
  (0x16FBB8) read IDENTITY** - the template's +0x60000 fold is falsified (0xff live).
* No vendor binary, firmware byte or secret leaves the machine from this lane.
