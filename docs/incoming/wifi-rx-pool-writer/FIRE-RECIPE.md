# FIRE-RECIPE - the pool-head writer discriminator pass (read-only, Lead fires)

**Lane:** wifi-rx-pool-writer. HOST-ONLY lane: this document is the procedure only; the
Lead fires with a human at the bench, bench link PASS and the recovery door READY
(RUNBOOK). Every item is a load. **No writes anywhere** (the standard H2D ladder posts
are the only exception, as in every prior pass). One coherent boot per tuple.

**Goal:** name the writer of the pool-body list heads with a live datum - the agent
(boot-time CPU task / ROM second core / RX-path CPU code / hardware engine) and the
stage - using the S0-S6 pack. **PASS = the writer identified with a live datum.**

## The deterministic chain being probed (from the lane)

```
body(k)   = BAR0 0x831758 + k*0xB40          (head word0)   [phys 0x40831758+k*0xB40]
prev(k)   = BAR0 0x83175C + k*0xB40          (head word4 - NEVER read live before)
nibble(k) = u8[BAR0 0x83175A + k*0xB40] & 0xF  (the builder's dest nibble source)
node      = head.next;  cell = {u32[node], u32[node+4]}
ring obj  = BAR0 0x4082EF38 (band_obj+0x348): u16 depth@+8, u16 stride@+6,
            u32 base@+0xC; entries at base, armed bit 0x2000000 (E3)
ETE       = send words BAR0 0x3F2C00/04/08/0C; fills 0x3F25CC/0x3F261C/0x3F266C/
            0x3F26BC (DR0-3 +0x3C); doors 0x3F27C0/0x3F27D0
MAC masks = BAR0 0x4C0214 (CA 0x40108214, band0) / BAR0 0x4C4220 (CA 0x4010C220,
            band1)  [device-IO fold: phys = CA + 0x3B8000, BAR0 = phys - 0x40000000]
SMAC ack  = BAR0 0x3FA0E4 / status 0x3FA0E8 (CA 0x400420E4/0x400420E8)
```

## Preconditions

1. tools/bench-link.sh PASS; recovery door armed (tools/recovery-card.sh) - the Lead's job.
2. The RX-pass boot shape: C2 ctx-create type 1 (module 4) + txq_sync72, interface add
   pre-ACTIVE (clean refusal), hostapd AP-ENABLED, beacons on air, no client - so the
   stimulus can be applied on demand.
3. Read helper loaded; refuses unaligned reads and the RC misc window.
4. Freeze the tuple: one boot for the whole pack; note the boot ID / uptime.

## Steps (one pass)

1. **S0 pre-ladder (the stage discriminator - do this FIRST, before any H2D):** read
   the 19 heads **word0 AND word4** (u32 @ 0x831758+k\*0xB40 and 0x83175C+k\*0xB40).
   Expect: the pointer idiom is ALREADY present on bodies 0-3 with zero host stimulus
   -> a boot-time writer (image task or ROM); if all-zero -> the writer is
   ladder/stimulus-driven and S1-S3 will name the step. **Record both words - word4 is
   the lane's missing datum.**
2. **S1 post-C2:** re-read body4 head @ 0x834458 (expect 0x00000000 = the create never
   lands - known) + bodies 0-3 heads.
3. **S2 post-AP-plan:** all 19 heads word0/word4 + the 19 nibble bytes @ 0x83175A+k\*0xB40.
4. **S3 stimulus:** the standard auth burst; immediately re-read bodies 0-3 word0/word4
   AND the S4 engine pointers below (pre-read them in S2 for the delta). Any head delta
   here, correlated against S4, names the trigger class.
5. **S4 engine write pointers (pre in S2, post in S3):** the SMAC ring object @
   0x4082EF38 (depth/stride/base + first 4 entry words - armed bits 0x2000000); the ETE
   send words 0x3F2C00-0x3F2C0C + fills 0x3F25CC/0x3F261C/0x3F266C/0x3F26BC + doors
   0x3F27C0/0x3F27D0; the MAC masks 0x4C0214/0x4C4220; the SMAC ack/status
   0x3FA0E4/0x3FA0E8. Record pre/post.
6. **S5 two-window readback (once, kills the probe-arithmetic artifact):** head u32 @
   0x831758 **and** @ 0x7D1758 (the code window). They MUST disagree (0x7D1758 reads
   ARM code) - destnib C1's trap, re-verified here.
7. **S6 chain walk (names the writer class):** for bodies 0-3: node = head.next; cell =
   {u32[node], u32[node+4]}. If node.prev == head for the first node AND head.prev
   (word4) == the last node of the chain -> sentinel lists = **CPU list code**
   (hardware never writes back-pointers). If the cells look like status words (no
   back-links, engine-shaped values) -> reopen C1-C3.
8. **Stop and report:** one dated mem-entries entry with the per-stage table.

## Decision table

| observation | conclusion | next |
| --- | --- | --- |
| S0 heads already pointer-idiom + S6 sentinel lists, values differ across two boots | **boot-time CPU/ROM writer confirmed** | S1/S2 deltas name the ladder step; ROM-vs-image = re-fire with the ladder omitted entirely (boot + read only) |
| S0 all zero, heads appear after a ladder step / stimulus, S6 sentinel idiom | **ladder/stimulus-driven CPU writer** | the step that flips them is the trigger; hunt that worker (the create/attach/deliver family) |
| S3 heads move AND S4 SMAC ring advanced AND ETE static | the RX-path CPU code wrote them (producer/consumer chain) | decode the consumer-side list ops (0xBBC9C -> 0xBA1C8 splice) |
| S3 heads move AND ETE send words/fills moved | **ETE/host ring implicated (falsifies this lane)** | re-derive the ETE DR staging window vs the pool |
| S5 reads agree at 0x831758 and 0x7D1758 | the bench read window is wrong | stop and re-verify the BAR0 conversion before any verdict |
| S6 cells have no back-links | the {next,prev} model is wrong | re-derive the cell semantics from the raw words; C1-C3 reopen |

## Abort / safety

* Any failed read: record the address, width and returned status, **stop** - do not
  retry another width or address.
* Any counter that moves without a stimulus: re-baseline on a quiet BSS.
* Never write CA 0x400392F0. Never read the RC misc window 0x10160000..0x1016FFFF.
* No vendor binary, firmware byte or secret leaves the machine from this lane.
* Window rules (the traps the prior lanes found): pool bodies read with the
  **+0x60000 fold** (BAR0 0x831758+k\*0xB40); the table/base read identity
  (0x829458 / 0x829504); device IO folds +0x3B8000 (ETE 0x3F2xxx, MAC masks 0x3B8xxx).
  Do not mix the windows - that is exactly the bug class the destnib corrections chased.
