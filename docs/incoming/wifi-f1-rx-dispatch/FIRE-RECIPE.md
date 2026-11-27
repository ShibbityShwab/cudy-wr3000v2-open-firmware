# FIRE-RECIPE - the P25-P29 fault-naming pass (read-only; the Lead fires)

**Lane:** wifi-f1-rx-dispatch (the F1 RX-dispatch lane). HOST-ONLY lane: this document is the procedure
only; the Lead fires with a human at the bench, bench link PASS and the recovery door
READY (RUNBOOK). Every item is a load. **No writes anywhere.** One coherent boot per
tuple. The EDCA-fire bench lessons are preconditions, not optional: **C2 ctx-create
TYPE 1** (type 3 faults the firmware with mask 0x12 and kills H2D) and the
**interface-add BEFORE C2** order.

**Goal:** in one pre/post pair around a live laptop auth burst, name the F1's fault
site and missing state: the staged exception frame (P25), the PKTRAM crash dump (P26),
the class-6 message pool (P27), the IRQ slot table (P28), with the rxdisp2 P20/P24
ladder re-run (P29). **PASS = host frames > 0 with the page golden and mask 0 after a
live auth.** The first fire is diagnostic: it converts "mask 0x04000010, frames 0"
into an exact fault PC + pool/slot state; the fix follows the named site.

## Preconditions

1. tools/bench-link.sh PASS; recovery door armed (tools/recovery-card.sh) - the Lead's job.
2. Device on the IMAGE #3 clean-room stack, C2 TYPE 1, interface-before-C2, hostapd
   AP-ENABLED (cudy-ap-test-he), beacons on air, one BSS, no client. Page golden:1,
   mask 0 before the stimulus.
3. Read helper loaded; it refuses unaligned reads and the RC misc window.
4. Freeze the tuple: one boot for the whole pack; note the boot ID / uptime.

## Steps (one pass)

1. **P0 baseline:** host D2H catalogue: record the ready pair, heartbeat, config
   replies; assert no g2 id3 / no g1 id13 in the pre-window.
2. **P27 + P28 pre:** class-6 pool (0x117C68 free u16, 0x117C74 head, buckets 1-3,
   0x117C60 total, 0x117F78 init flag) and the 0x60 IRQ slots (0x17D430..0x17D5B0;
   classify code/BUG/garbage; also the reset slot 0x17D42C = expect 0x000C19D1).
3. **P24 ladder pre:** +0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE (0x4082D8B0 ff.) and
   P4 (SMAC status word). Record exact values.
4. **Burst:** laptop auth attempt at the AP (the standard F1 stimulus).
5. **Immediately post-burst:** read the 32-bit mask @0x40008 (0x6F8008); if non-zero,
   read P25b (the 17-word frame 0x6F800C..0x6F804C) and P26 (the PKTRAM dump
   0x010DB800..0x010DFFFF, at least the 0x2000-B stack block); then re-read P24, P27,
   P0 in the same boot, same order. Compute deltas.
6. **Decode on the bench:** fault PC = w15+4 (mask bits 1-3) / w15+8 (bit 4); SPSR
   mode; resolve the PC against the T6 trap inventory and the P28 slots; walk the P26
   stack block for the call chain.
7. **Stop and report:** write the pre/post deltas and the decision-matrix row into a
   dated mem-entries entry. No second stimulus, no reboot inside the tuple.

## Decision table (delta-based; see PROBES.md for the full matrix)

| observation | conclusion | next |
| --- | --- | --- |
| mask 0, P24a moves, P24b moves, P0 shows g1 id13, page golden | RX path works | **PASS** - close the F1 |
| mask bit4, P25 PC = garbage slot value, P28 has garbage slots, P24a static | **B2** dispatch-into-garbage (the burst's INTC id is unregistered) | firmware-side IRQ registration |
| mask bit4, P25 PC inside 0xB53A4/0xB084C/0xBEE68/0xB2C5C | **B2-trap** in the intake | the exact trap site names the fix |
| no fault, P27 b0 free==0/head==0/stuck-busy, P24a moves + P24f moves | **B1** pool-starved alloc (10/10) | firmware-side pool fill/init |
| no fault, pool healthy, P24a moves, P24f static, no g1 id13 | alloc is not the gate | capture the firmware log channel (0x257/0x275) |
| P24a static, mask 0, P4 bit2 set | the SMAC status gate blocks the body | task-221 P4/P6 rung |
| mask bit4, P25 PC inside 0xBBC9C/0xBA1C8/0xB9780 | C6 returns (+0xCC1 stale) | re-read +0xCC1; C6 matrix |

## Abort / safety

* Any failed read: record the address, width and returned status, **stop** - do not
  retry another width or address.
* Any incremental counter that moves without a stimulus: re-baseline on a quiet BSS.
* If the mask shows bits 1+4 (0x12) with a dead H2D lane: that is the type-3/C2
  failure mode, not the RX datum - abort the tuple and reboot (do not fight it).
* Never write CA 0x400392F0. Never read the RC misc window 0x10160000..0x1016FFFF.
* The cece service loop stays evidence-driven (the driver's mode); do not hand-write
  the gate.
* No vendor binary, firmware byte or secret leaves the machine from this fire.
