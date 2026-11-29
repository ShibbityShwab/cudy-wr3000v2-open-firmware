# wifi-fw-arm-parity - the sub-3/sub-2 arm parity: the wheel's start half disarms what its stage half armed

**Lane:** `wifi-fw-arm-parity`, 2026-11-30 (round 130). **HOST-ONLY**: static decode
of the pinned local firmware + the PD4 base, a device-free KAT, a candidate patch and
a read-only live snapshot. No device writes, no fire. **The Lead fires** with
[FIRE-RECIPE.md](FIRE-RECIPE.md).

**[REPORT.md](REPORT.md) - round 131: the CA 0xA6F14 submit chain's three deeper callees decoded
(CA 0xB0C50 status/event dispatch, CA 0xA3C4C per-slot update, CA 0xB9450 the 10-per-AC-queue
flush: a software-queue drain, no device write), the per-AC queue probe it yields, and the
start-burst timing model.** **Companions:** `../wifi-fw-wheel` (the sub-3/sub-2 handler decode, this lane adds the
missing parity), `../wifi-fw-macair` (the TX scheduler chain), `../wifi-fw-beacon-tx`
(the per-link beacon state), `../wifi-fw-emission-patch` (the PD4 patch-builder pattern).

Grades: **[V]** re-derived here from the pinned bytes by the committed tool (46/46
`--selftest` PASS); **[V\*]** live/bench reading (quoted, with the command); **[I]**
inference; **[U]** needs a fire read. Firmware convention: **CA = file offset +
0x40000**; the Ghidra decompile is `FUN_0004af0c` in the pinned image.

## 0. TL;DR

1. **The parity [V].** The event-0x1F sub-3 handler **arms** the per-slot beacon and
   then **stops the band MAC**: `[slot+0x14] |= 0x20`, `[slot+0x8c4] low16 =
   state[0x34]`, then `bl 0xBE294` (the per-band MAC/TX disable). The sub-2 handler's
   `bl 0x4AF0C` (the per-band MAC start) **re-enables that MAC but clears exactly
   those two words**: `bfc r3,#5,#1; str r3,[r2,#0x14]` (arm bit) and `bfc
   r3,#0,#0x10; str.w r3,[r2,#0x8c4]` (TBTT word). So on the base firmware a full
   wheel cycle leaves the slot either **armed + MAC stopped** (after sub-3) or
   **disarmed + MAC enabled** (after sub-2). **The hard MAC never sees armed+enabled
   at a TBTT.** That is a concrete mechanical candidate for the campaign's
   "staged frames do not radiate" asymmetry.
2. **The candidate patch [V].** `PD20-ARMKEEP` = PD4 (cfe24bfb) + **6 bytes**: NOP
   the two MAC-start stores only (file 0x0B02C `53 61` -> `00 BF`;
   0x0B03E `C2 F8 C4 38` -> `AF F3 00 80`). The start still enables the band MAC and
   still resets `state[1]=2`; it just no longer disarms the staged beacon. Built and
   KAT-verified: sha256 `6e9c544c…536b53` (local:
   `/home/shibbityshwab/fwpatch20/FIRMWARE.PD20-ARMKEEP.bin`, also copied to
   `tftp/`). **This is a candidate, not a proven fix** - the fire decides.
3. **The live probe gap [V\*].** The current fire's `smac_gate` samples the **band-1**
   MAC enable (`0x404C4220 = 0x1039`) but the AP is **band 0**. Read read-only on the
   live post-fire boot (2026-11-30 21:44 +07, module loaded, AP up, wheel stopped),
   `bar0read3` gives: band-0 MAC enable `0x404C0214 = 0x00000000` (**stopped**),
   band-0 MAC-start/status `0x404C880C = 0x00000004` (bit0 clear), slot arm word
   `0x4004C014 = 0x10290D5C` (bit5 clear), band-1 control `0x404C4220 = 0x00001039`.
   The wheel is stopped at `state1=3, state7=4, state8=2`, `state[0x60]=0x27C` (the
   round-128 fire's final counter). So the last completed half was a **stage** (which
   stops the MAC and arms the slot's next iteration) and its parity half is what the
   base firmware keeps disarming.
4. **The fire.** [FIRE-RECIPE.md](FIRE-RECIPE.md): attended, capture-first ch6, PD20
   as `fw_path`, plus an **arm/enable sampler** (`build/arm-sample.sh`, ~50-100 Hz:
   band-0 enable, band-0 start, slot arm, TBTT word, `state[0x60]`, band-1 control)
   running before the AP start. PASS = beacons beyond the start burst **and** one
   sample with `arm bit5 set` + `band0_enable & 0xF == 0xF`; a clean FAIL still
   decides (the submit path, not the arm parity, is then the gate).

## 1. The invariant, instruction by instruction [V]

sub-3 handler CA `0x4C246` (event 0x1F, subtype 3; dispatched from CA `0x4C0EA/EE`):

```
CA 0x4C2B8  ldr  r3,[r2,#0x14]        r2 = [perlink+0x2b8] = the slot
CA 0x4C2BA  orr  r3,r3,#0x20          ARM bit 5
CA 0x4C2BE  str  r3,[r2,#0x14]        <- the arm store
CA 0x4C2C4  ldrh r1,[r5,#0x34]        the TBTT interval (state[0x34])
CA 0x4C2CE  bfi  r3,r1,#0,#0x10
CA 0x4C2D2  str.w r3,[r2,#0x8c4]      <- the TBTT word store
CA 0x4C308  bl   0xA3A00              build the beacon frame
CA 0x4C32E  bl   0xA6F14              submit it to the TX scheduler
CA 0x4C27A  bl   0xBE294              <- the per-band MAC/TX DISABLE
CA 0x4C282  state[0x60]++             the host-visible build counter
```

sub-2 handler CA `0x4C344` (event 0x1F, subtype 2), at CA `0x4C34E`: `bl 0x4AF0C`
(the per-band MAC start). The start's complete footprint is in the Ghidra decompile
`FUN_0004af0c`; the two parity instructions are:

```
CA 0x4B026  ldr  r3,[r2,#0x14]
CA 0x4B028  bfc  r3,#5,#1             clear bit 5
CA 0x4B02C  str  r3,[r2,#0x14]        <- CLEARS the arm
CA 0x4B036  ldr.w r3,[r2,#0x8c4]
CA 0x4B03A  bfc  r3,#0,#0x10          clear the low16
CA 0x4B03E  str.w r3,[r2,#0x8c4]      <- CLEARS the TBTT word
CA 0x4B05C  movs r3,#2 ; 0x4B05E strb r3,[r4,#1]   state[1] = 2
```

Reading the decompile literally: `iVar9 = *(int *)(*(int *)(iVar4 + 0x4b0) + 0x2b8);
*(uint *)(iVar9 + 0x14) &= ~0x20; ... *(uint *)(iVar9 + 0x8c4) &= 0xffff0000;` -
the same slot object the sub-3 arms. Both windows are asserted in the KAT over the
pinned image and the PD4 base (at the six sites, PD4 is byte-identical to the pinned
vendor image; PD4's total 59-byte difference from the pinned image spans file
0x0916A..0xC827D and misses every decode window).

## 2. The candidate patch PD20-ARMKEEP [V]

| site | file offset | CA | before | after | meaning |
| --- | ---: | ---: | --- | --- | --- |
| S1 | `0x0B02C` | `0x4B02C` | `53 61` (`str r3,[r2,#0x14]`) | `00 BF` (`nop`) | keep the slot arm bit |
| S2 | `0x0B03E` | `0x4B03E` | `C2 F8 C4 38` (`str.w r3,[r2,#0x8c4]`) | `AF F3 00 80` (`nop.w`) | keep the TBTT word |

Base PD4 `cfe24bfb…3037b1` (the fire base: PD13R is byte-identical to PD4 [V]); built
image `6e9c544c…536b53`; manifest next to the artifact. Only those 6 bytes differ
[V]. Not touched: the sub-3 arm/interval stores, the sub-3 disable call, the sub-2
start call, `state[1]=2`.

**Why this is the smallest test of the hypothesis:** the sub-2 start still re-enables
the band MAC (0x40108214 |= 0xF, 0x4011080C bit0) and still flips `state[1]` back to
2, so the wheel cadence/feedback is unchanged; the only difference is that the arm
bit and TBTT word set by the previous sub-3 survive into the MAC-enabled window.

**Honest risk / unknowns.** [U] the hard MAC's actual consumption of `[slot+0x14]`
bit5 is **[I]** (the wheel/macair lanes infer it from the staging symmetry; the live
stock read of `0x4004C014` was 0, which is also consistent with a transient arm
sampled between halves). If the submit path (CA `0xA3A00` -> `0xBFE54` -> the TX
scheduler `0xB8528`) is the real gate, this patch will fire clean and **change
nothing** - and that negative is itself decisive for the next decode. A stuck armed
slot cannot busy-loop the wheel (the arm bit is read by the hardware, not by the
firmware's state machine). Attended fire only; never flash this image (it is a
firmware RAM upload, not a flash artifact).

## 3. The live read-only snapshot (the probe gap) [V\*]

Taken 2026-11-30 21:44 +07 on the box left by the round-128 fire (`root@192.168.1.1`,
one module load already in place, no writes; `bar0read3`/`smac_gate` only):

| word | address (device) | value | reading |
| --- | ---: | --- | --- |
| band-0 MAC enable (`0x40108214`) | `0x404C0214` | `0x00000000` | **stopped** (the start's 0xF not present) |
| band-0 MAC-start/status (`0x4011080C`) | `0x404C880C` | `0x00000004` | bit0 (the start bit) clear |
| band-0 PHY cfg (`0x4010820C`) | `0x404C020C` | `0x00000040` | as before |
| slot arm word | `0x4004C014` | `0x10290D5C` | bit5 clear -> disarmed |
| slot TBTT word | `0x4004C8C4` | `0x46526400` | F2r's low16 0x6400 retained |
| band-1 MAC enable (`0x4010C220`) | `0x404C4220` | `0x00001039` | the word the fires always sampled |
| resume/suspend gates | `0x404B9220` / `0x404B9208` | `0x0B` / `0x0` | unchanged |
| wheel | `0x40815F38` etc. | `s60=0x27C`, `state1=3 state7=4 state8=2` | stopped after the fire window |
| admission entry0 | `smac_gate` | `+0x48=0x0201D1A8` (+0x40=0, +0x115=1) | beacon descriptor staged |

**The probe gap:** every current-era fire reports the band-1 enable `0x404C4220 =
0x1039` as "the MAC enable is healthy"; the AP (`vap_add post: band=0`) runs on
**band 0**, whose enable word was never sampled in the current era. The sampler adds
it, with the slot arm word, so the parity window is directly observable.

## 4. Reproduce (host-only; the images are local and uncommitted)

```sh
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-fw-arm-parity/tools/fw_arm_parity.py
$PY $T --selftest          # 46/46 PASS (device-free; asserts both images)
$PY $T --decode            # the annotated six sites
$PY $T --build /home/shibbityshwab/fwpatch20/FIRMWARE.PD20-ARMKEEP.bin
$PY $T --verify-artifact /home/shibbityshwab/fwpatch20/FIRMWARE.PD20-ARMKEEP.bin
```

Evidence: [evidence/selftest.txt](evidence/selftest.txt),
[evidence/decode.txt](evidence/decode.txt), [evidence/build.txt](evidence/build.txt).
No vendor bytes, MACs or secrets are stored in this lane.

## Tools
- `tools/fw_arm_parity.py` - the sub-3/sub-2 arm-parity decode + the PD20-ARMKEEP candidate builder.
- `tools/fw_macstay_patch.py` - the **tracked PD21-MACSTAY / PD26-BASEMACSTAY patch definitions**
  (re-appliable, sha-verified; `--selftest/--build/--verify-artifact`).
- `tools/clean-box.sh` - the validated clean fire line (no D2/F2r/F2c host register levers; `--ack1`
  sets the stock's `+0x115 = 1`).
