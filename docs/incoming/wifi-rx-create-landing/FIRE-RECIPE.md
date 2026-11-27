# FIRE-RECIPE - the create-landing pass (read-only + the two precondition writes; Lead fires)

**Lane:** wifi-rx-create-landing. HOST-ONLY lane: this document is the procedure only;
the Lead fires with a human at the bench, bench link PASS and the recovery door READY
(RUNBOOK). Every read is a load. **The only writes are the two named precondition writes**
(W1/W2, the provider's window-write path, the same mechanism the mac-enable-mask lane
used); everything else is read-only. One coherent boot per tuple.

**Goal:** prove the gate model and fix the drop in one pass - open the create's G gate
(W1), plant the record heads the builder's nibbles read (W2), land the C2 in body4 (N1 =
{4,0,0,0}), and deliver host frames with page golden / mask 0.

## The model being verified (from the lane)

```
worker 0x449e4: r8 = 0x9438c(body4[1])           ; body4[1]==0 -> r8 = 0x169e90 (free-check, PASSES)
                r5 = u32[0x169e90]               ; 0x44a98 - THE GATE INPUT (0 = refuse)
fe6bc(r0=body4, r1=r5, r2=4, data):
                cbz r1 -> log 0x2fd, return 0x64 ; 0xfe6c6 - THE GATE (fails on the bench boot)
                body[2] = u8[0x170e2a] = 0       ; 0xfe6dc - the dest nibble source
                body[0] = 4                      ; 0xfe6e8
builder 0xba15c: nibble = u8[body+2] & 0xf       ; 0 = the host path
```

## Preconditions

1. tools/bench-link.sh PASS; recovery door armed (tools/recovery-card.sh) - the Lead's job.
2. The RX-pass boot shape: interface add pre-ACTIVE (clean refusal), hostapd AP-ENABLED,
   beacons on air, no client.
3. Read helper loaded; refuses unaligned reads and the RC misc window. The provider's
   window-write attribute available for W1/W2 (verify before the boot).
4. Freeze the tuple: one boot for the whole pack; note the boot ID / uptime.

## Steps (one pass)

1. **P0 ready-pair:** page golden read + the mask CA 0x40008 read. Both clean -> proceed.
2. **D0 pre-ladder discriminator pack (read-only):**
   - D1: `u32 @ BAR0 0x821E90` (create-desc word0). Expect **0x00000000** (the gate is
     shut - the lane model). If it reads 0x00017028, the model is wrong: STOP and record.
     If 0x821E90 reads garbage, try the [U] fold variant 0x881E90 and record both.
   - D2: `u8 @ BAR0 0x829448` + `u32 @ BAR0 0x82944C` (the arena ring count + buffer).
     Expect count = 1 (the arena-init pushed the item; the create task died before it).
   - D3: `u32 @ BAR0 0x83E1D8` (body18). Expect **0x00000000** (the boot create never
     landed its own FE6BC).
   - N0: the 19 body heads `u32 @ BAR0 0x831758+k*0xB40` + the 19 nibble bytes
     `u8 @ BAR0 0x83175A+k*0xB40`. Record the pointer heads (0x179B90-class) - this
     names the pre-ladder writer's output before any host message.
3. **W1 (the precondition write, the fix):** write `u32 @ BAR0 0x821E90 = 0x00017028`.
   Re-read D1 -> **0x00017028** (verify the write stuck; no silent drop).
4. **W2 (the record heads):** write `u32 @ BAR0 0x831758+k*0xB40 = 0x0000000k` for
   k = 0..4. Re-read the five heads + nibble bytes -> {k,0,0,0} words, byte2 = 0.
5. **The ladder, unchanged:** interface add (clean refusal) -> **C2 ctx-create type 1**
   (the byte-exact 48 B frame: key 0x0064, len 0x14, data {3,4,0,0,4,0,...}) ->
   txq_sync72 -> the AP plan (vap_add, desc_table, dfs_mode, ap_chan, ap_ssid, ap_cfg,
   band_start, ap_vap_start) as in the rxidx pass. No payload change, no reordering.
6. **N1 post-C2 (THE discriminator):** read `u32 @ BAR0 0x834458`. **EXPECT 0x00000004**
   = {4,0,0,0} - the create landed, byte2 = 0. If 0x00000000 again: read D1 (the gate
   should read 0x00017028 now); if D1 is right and body4 is still 0, STOP (the model's
   gate step is wrong - re-derive; do not retry).
7. **N2 post-AP-plan nibble pass:** read the 19 nibble bytes `u8 @ BAR0 0x83175A+k*0xB40`
   + the five heads. **All 19 nibbles must be 0.** Any non-zero = the head writer re-fired
   during the AP plan -> re-apply W2 and re-read; if it re-fires again, record which
   ladder step preceded the change (this names the writer's trigger) and stop with
   BLOCKED-DEST-NIBBLE.
8. **N4 stimulus + counters:** the standard auth burst; P24 dword @ BAR0 0x4082D8B0
   pre/post (+0xCC0/+0xCC1/+0xCCC/+0xCCD/+0xCC5/+0xCCE); the host D2H catalogue delta
   (g1 id13 = RX mgmt delivery); the mask CA 0x40008 read.
9. **N5 post-stimulus re-read:** the 19 heads + nibbles one last time (names a
   stimulus-triggered writer); the page golden read.
10. **Stop and report:** one dated mem-entries entry with the per-stage table.

## Decision table

| observation | conclusion | next |
| --- | --- | --- |
| D1 = 0 pre-fix, W1 -> D1 = 0x00017028, N1 = {4,0,0,0}, N2 all nibbles 0, stimulus delivers g1 id13, golden:1/mask 0 | **PASS - the create-landing gate is closed and the drop is fixed** | record and close the F1 |
| D1 reads non-zero pre-fix | the G gate is open on this boot (the boot create completed) - the refusal was elsewhere | re-derive the worker's r8; record D2/D3 and stop |
| N1 = 0 with D1 = 0x00017028 | the gate model is incomplete (the refusal moved) | read the log ring for 0x2fd/0x1f9/0xa3f; stop |
| N2 nibble != 0 after the AP plan | the head writer re-fired during the plan | record the preceding step; re-apply W2; if persistent, BLOCKED-DEST-NIBBLE and hunt the trigger |
| N5 heads changed post-stimulus | the writer is stimulus-triggered (MAC RX hardware writes per frame) | the fail-closed gate stays mandatory; record the delta (+0x18-class advances) |

## Abort / safety

* Any failed read: record the address, width and returned status, **stop** - do not retry
  another width or address.
* Any counter that moves without a stimulus: re-baseline on a quiet BSS.
* Never write CA 0x400392F0. Never read the RC misc window 0x10160000..0x1016FFFF.
* No vendor binary, firmware byte or secret leaves the machine from this lane.
* Window rules (the traps the prior lanes found): the create-desc cell and the arena/chip
  objects (0x169E90/0x170E28-class) read IDENTITY (phys 0x406B8000+CA); the pool bodies
  (0x119758-class table entries) read with the **+0x60000 fold** (BAR0 0x831758+k*0xB40).
  Do not mix the two windows.
