# REPORT - the CA 0xA6F14 submit's deeper callees: a software-queue drain, not a device hand-off (and the per-AC queue probe it yields)

**Lane:** `wifi-fw-arm-parity`, round 131 (2026-11-30, host-only decode). Companion to
[README.md](README.md) (the arm parity) and [FIRE-RECIPE.md](FIRE-RECIPE.md) (the staged
fire). Grades as in the README: **[V]** re-derived from the pinned image here; **[I]**
inference; **[U]** needs a fire read. CA = file offset + 0x40000; the decompiler is the
prepped Ghidra dump from `TOOLING.md` (pinned `FIRMWARE.bin`, sha256 `7fc87e20…311b`;
PD4 `cfe24bfb…037b1` is byte-identical in every window below).

## 1. The submit chain, instruction by instruction [V]

`CA 0xA6F14` is the sub-3 handler's beacon-state submit. Its complete body:

```
CA 0xA6F14  push {r3,r4,r5,r6,r7,lr} ; r6=r0 (bandobj) r4=r2 (record) r7=r3
CA 0xA6F22  ldr r3,[r4,#0x34] ; cbnz -> CA 0xA6F32      (null-slot guard: log+return)
CA 0xA6F32  ldrb r0,[r4,#0x32] ; bl CA 0x961AE          resolve the slot ctx
CA 0xA6F54  cmp r7,#1 ; ldr r5,[r4,#0x34]
CA 0xA6F5C  (if r7==1) bl CA 0x3D718                    the slot pre-step
CA 0xA6F62  mov r0,r5 ; bl CA 0xB0C50                   <-- callee 1: status/event check
CA 0xA6F66  adds r1,r4,#4 ; mov r0,r6
CA 0xA6F6A  bl CA 0xA3C4C                              <-- callee 2: per-slot update
CA 0xA6F6E  mov r0,r6 ; ldr r1,[r4,#0x38]
CA 0xA6F72  bl CA 0xB9450                              <-- callee 3: the 10-queue flush
CA 0xA6F78  mov r0,r5 ; pop.w {…,lr} ; b.w CA 0xB20EC  tail: internal message id 9
```

**Callee 1 - CA 0xB0C50 (status/event check)** [V]: reads `u32[[bandobj+0x2BC]]`
(the SMAC fire/event window) and masks it with `~u32[[bandobj+0x2A0]+0xE8]`; if bit 0 is
clear it returns (nothing fired). If set: logs the id, bumps `u8[bandobj+0xCC2]` (the
producer counter), resolves a 1-slot bitmap and calls the band's **registered callback
`[bandobj+0xCA0]`** with `(id, slot, record, ...)`, then allocates and posts an internal
16-byte message. It is a **dispatcher**, not a hardware step. (The campaign's live probes
already read `band+0xCC0`-family counters; this is the same producer family.)

**Callee 2 - CA 0xA3C4C (per-slot update)** [V]: `FUN_000a3c4c(bandobj, record+4)`;
iterates `u8[bandobj+0x12]` entries (`i < u8[bandobj+0x12]`, `u8[bandobj+i]`) and calls
`CA 0x7CD7E` per entry; it updates firmware objects only (no device-IO literal in the
function).

**Callee 3 - CA 0xB9450 (the 10-per-AC-queue flush)** [V]: for `i` in 0..9:
`q = bandobj + 0xDF4 + 0x14*i`; if `u8[q+9] != 0` (the per-AC pending count), kick
`CA 0x91BB4(bandobj, u32[q], 1)` in a loop until `CA 0x77324(q)` reports the queue empty,
then clear the count if still non-zero (log id 0x34F). The kick chain is
`CA 0x91BB4 -> CA 0xB8820 -> CA 0xB8528` (the per-band TX scheduler, whose descriptor
fill/enqueue is CA 0xBF128/CA 0xB7208/CA 0xA7234). The flush itself **never writes a
device register** - it only drives the firmware's own software queues.

**Consequence [V + I].** Nothing in the submit chain (validate → dispatch → per-slot
update → queue drain → message id 9) touches the MAC hardware. The frame the sub-3 built
(CA 0xA3A00) reaches the per-band TX scheduler's software queues and is then either (a)
drained into the MAC's TX engine by the scheduler's descriptor path, or (b) left in a queue
whose kick never fires. **A submit-only observation (the `state[0x60]` counter) therefore
cannot distinguish "the frames are handed to the MAC" from "the frames die in the firmware
queue"** - which is exactly what the campaign's 460-531 submit passes never decided.

## 2. The probe this yields: the per-AC queue pending counts [V -> U]

The flush loop's per-AC pending byte is at **`host_phys = 0x40000000 + bandobj +
0x6B8000 + 0xDFD + 0x14*i`**, `i = 0..9`. If the sub-3 build/submit is enqueuing real
frames, at least one of those bytes must go non-zero during the wheel (the flush decrements
them). If they stay all-zero while `state[0x60]` advances, the builder/scheduler is dropping
the frame before any per-AC queue - a different (and deeper) failure than "the MAC will not
transmit", and it would re-rank the remaining decode.

`build/q-sample.sh <bandobj-CA-hex> <seconds>` is the read-only sampler;
`build/armparity-box.sh` derives the live bandobj from `smac_gate`
(`tbtt: … bandobj=0x…`) after the AP start and runs it for 55 s alongside the arm/enable
sampler; `build/bench-armparity-fire.sh` fetches and summarizes it:
`rows with ANY nonzero pending count`, the per-queue maxima, and the first non-zero time.

## 3. The start-burst timing model [I] (why the emission varies per boot)

The round-89 burst was 89 beacons in ~9 s end-to-end, i.e. **~100 TU at ~10 frames/s -
exactly the beacon interval**, and the wheel's sub-3 counter also ticks at ~7-10/s (round
103: +181/30 s; round 128: ~531/60 s). The arm parity (README §1) says the hard MAC can
only transmit while the band MAC is enabled **and** the slot is armed; the sub-2 start
enables/disarms and the sub-3 arms/stops. So the only window with both is the one opened
by the AP-start path (the 0x0242/0x0243 band start + the VAP start staging) **before the
wheel's first sub-3 tick**: the burst lasts until that tick, then stops for the rest of
the boot. The per-boot variance is then the wheel phase at the AP start (a first tick
~100 ms out gives 0 frames, ~9 s out gives the round-89 burst) - consistent with the
observed spread (round 89: 9 s burst; rounds 112-128: 0 frames even on a cold boot) and
with the cold-boot result not being a chip-state effect. PD20-ARMKEEP is the direct test:
it keeps the arm across the sub-2 start, so the enabled window should emit after the
first full cycle rather than only before the first sub-3.

## 4. Honest limits

- The flush loop's `CA 0x77324(q)` empty test is not yet decoded to its exact queue
  representation (a list head/count); the probe reads the per-AC pending byte the flush
  itself writes/decrements, which is unambiguous.
- The per-AC `+0xDF4` block belongs to the **band object**; the sampler derives the live
  bandobj from `smac_gate` after the AP start, so it reads the right instance for that boot.
- PD20-ARMKEEP remains a candidate; the fire's PASS still requires on-air beacons plus an
  armed+enabled overlap sample (FIRE-RECIPE §2), now with the queue rows as the second
  discriminator.

## 5. The fire result (round 132, 2026-11-30, attended) - the arm premise is refuted, and that is the finding [V*]

**Fired:** `build/bench-armparity-fire.sh --attended` with PD20-ARMKEEP (sha verified on the
box; the boot's upload line confirms it was the running image): golden page `0x86807fef`, C2=0,
apstart PASS, dp green, D2/F2r/F2c=0, `bandobj=0015ca08`. Full record:
`build/linux-kbuild/waves/round132-armparity-fire/ROUND.md` (gitignored).

**The arm/enable sampler** (73.1 Hz, 79.0 s, 5777 rows, started before the AP start):

| observation | value |
| --- | --- |
| band0 MAC enable `0x40108214 == 0xF` | 4436 samples (76.8%) |
| slot arm bit5 set | **1 sample (0.017%)** |
| armed **and** enabled in one sample | **0** |
| `state[0x60]` at the end | 653 |

The sub-3's arm store (CA 0x4C2BE) is the only writer of the arm bit now (the patched sub-2
start no longer clears it), yet it was seen set once in 79 s while the counter ran to 653.
**The sub-3 build path (the only path that arms/builds/submits) ran about once; the 653
increments were the busy-skip path** (`u8[dispatch+0x5C0] == 2` -> CA 0xBE294 + counter++,
the exact trap the macair lane warned about). So PD20-ARMKEEP did not (and could not) make
beacons appear: the firmware is not building beacon frames at all on this boot.

**Consequences.**
1. The arm parity is a real invariant but **not the emission gate** - the build state is
   upstream of it. The remaining emission question is now: *why is the sub-3 build state
   busy/stuck?* The busy byte is `u8[R+0x5C0]` of the sub-3 dispatch record R (CA 0x409EA ->
   `FUN_000408f8`: fixed tables + stride, PKTRAM space `BAR0 0x1D8000+(CA-0x0100_0000)`);
   the driver-known `mctx` `0x00119758` is not R (`mctx+0x5C0` reads 0). Next: decode the
   event-0x1F dispatch group, read R+0x5C0/R+0x5C4 live, and find the build-failure reason
   (builder CA 0xA3A00's 600-byte allocation / enqueue CA 0xBFE54; log ids 0x370/0x11c/0x103).
2. The ch6 capture saw 0 frames but had no positive control; the wrapper now refuses to fire
   without `iw dev wlan0 info` = `type monitor`.
3. The per-AC queue sampler was broken (`bar0read3` needs 4-byte alignment; the pending byte
   is at the odd +0xDFD). Fixed: read the aligned word at +0xDFC and use byte1.

## 6. Round 133 (host-only + live reads): the dispatch-record resolver and the stalled event path [V]

**The resolver (CA 0x409EA -> FUN_000408F8).** The sub-3 handler calls CA 0x409EA(the
dispatch message), which validates the message as a node of the dispatcher node pool
(`CA 0x01058_2B8 + index*0x10`) and returns the record `R = base[group,type] +
stride*(index - base_index)`, `group = msg[6]&0xf` (6/7/8), `type = (msg[5]&0xf)>>1`,
`index = (msg[7]<<4) | (msg[6]>>4)`. Only the strides >= 0x5C8 can hold the +0x5C0 build
state: **bVar7=6,type=3 -> base CA 0x0102ABA8 stride 0x684** and **bVar7=7,type=1 -> base
CA 0x01001108 stride 0x654** (PKTRAM window, host phys `0x40000000 + 0x1D8000 +
(CA-0x01000000)`). The handler then uses R itself: `R+0xc` = the event sub-type, `R+0xd/+0xe`
= the band identity, `R+0x5C0` = the build state.

**The live reads (2026-12-01, on the round-132 PD20 boot, read-only).**
- The first 4 records of both qualifying tables read **all zero** (the window mapping is
  valid: the D2H node area reads `0x02048C8C`/`0x00106D2B`).
- **The wheel is still ticking while the sub-3 counter is frozen**: `state[8]` went 2 -> 3 ->
  4 (state7=4, the budget bound), node `0x1eeb1 -> 0x4da7c -> 0x598b3`, but `state[0x60]`
  stayed **653** and the arm bit stayed 0. So after the fire the expiry action posts the
  event-0x1F messages but **the sub-3 handler does not run at all**, and every unhandled tick
  burns the `state[7]` budget until the wheel stops for good. Combined with the fire's 1/5777
  arm samples, the break is now located at the **event-post/dispatch + build-state** layer,
  not the MAC and not the arm parity.

**Next probe (staged for the next attended fire / live read).** (a) the dispatcher node pool
and queue at CA `0x010582B8` / the RAM dispatcher `0x18083C` (a corrupt/stalled node pool
would drop every post); (b) the firmware log (the g4 id0 OAM log / the wrapper's D2H
catalogue) for the post-rejection ids 0x643/0x17f and the build-return ids 0x370/0x11c/0x103;
(c) read `R+0x5C0`/`R+0x5C4` once R's exact table is identified from a live message (the node
index is runtime). The current fire wrapper's queue sampler is fixed (+0xDFC aligned word).

## Session 2026-11-29 (ledger 1,336): the MAC-stay patches are TRACKED; the clean fire line is TRACKED

The process rule from this session: **a validated fix lands in this tracked lane immediately** (as a
re-appliable definition), never only in a gitignored work dir - the round-89 emitting module was lost
that way.

### Validated and now tracked
- `tools/fw_macstay_patch.py` - the tracked definitions of **PD21-MACSTAY** (PD10 + five `nop.w` at
  file 0x7E30C/0x7E316/0x7E320/0x7E32A/0x7E2FC: the CA 0xBE294 band-0 MAC-enable clears and the
  MAC-start bit clear) and **PD26-BASEMACSTAY** (the same five NOPs on the bare vendor PD4 base).
  `--selftest` re-verifies every base sha and site and rebuilds both to their pinned shas
  (PD21 `7b3025c2…`, PD26 `756e697a…`); `--build` writes them to a local (gitignored) dir; the tool
  never commits firmware bytes.
- `tools/clean-box.sh` - the validated **clean fire line**: the standard box line + apstart + samplers
  with **none** of the host register levers (D2/F2r/F2c). The round-182 finding: the firmware's own
  `0x4004C8C4 = 0x4652D013` (exactly the stock's) once F2r is gone; F2r was writing a corrupt TBTT
  word. The `--ack1` variant sets the stock's `+0x115 = 1`.

### The results the patches stand on
- Pair-A stock differential (EV-334): the stock beacons with `0x404C0214 = 0xF`, `0x404C880C = 0x5`,
  timing `0x4652D013`, arm `0x4004C014 = 0x10290D5C`; SMAC entry `ctx[0x29]=0`, `+0x115=1`, `+0x116=0`.
- PD21 fired attended (EV-336): the band-0 MAC stays enabled at rest, 98.4% of sampler samples (was
  75-82%), readbacks `enable 0xF / start 0x5` - the stock resting state. No emission yet.
- PD22/PD23/PD25 were fired and retired (negative, EV-337/338/341); PD26 (vendor wheel code + MAC-stay)
  also did not emit (EV-344) - the remaining differential is the AP-start driver/firmware state or the
  vendor beacon path, not the register/lever values.
