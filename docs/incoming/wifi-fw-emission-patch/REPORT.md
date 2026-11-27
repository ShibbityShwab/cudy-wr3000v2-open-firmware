# REPORT - PD6_5G: the 5 GHz band1 beacon-emission firmware patch (the decode, the placement, the risk)

**Lane:** wifi-fw-emission-patch, 2026-11-28. **HOST-ONLY**: static decode, local
build, device-free KAT. No device contact, no fire. The Lead fires with
[FIRE-RECIPE.md](FIRE-RECIPE.md). Companions: [README.md](README.md),
[TABLES.md](TABLES.md), [PD6-5G.recipe.json](PD6-5G.recipe.json),
[tools/fw_emission_patch_re.py](tools/fw_emission_patch_re.py), [evidence/](evidence/).

Grades: **[V]** re-derived here from the pinned firmware by the committed tool
(116/116 `--selftest` PASS); **[V\*]** bench-measured by a committed lane (fire 3,
2026-11-28 10:30); **[I]** inference; **[U]** needs a device read.
Firmware CPU address convention: **CA = file offset + 0x40000** of the pinned
`FIRMWARE.bin` (928,920 B, sha256 `7fc87e20…311b`). Base image: PD4
(sha256 `cfe24bfb…037b1`).

## 0. TL;DR - the answer to the mission

The fire-3 residual is **two independent firmware gates**, both decoded to
instruction level, and **PD6_5G closes both with two 2-byte segments**:

1. **The 5 GHz interval write is fed garbage [V decode + V\* fire datum].**
   The firmware's beacon-interval writer `0xF5A18` has exactly three callers
   (CA `0x5F55C`, `0x8534E`, `0x855E0`) and writes the 16-bit interval into the
   per-band SMAC per-slot word `[u32(bandobj+0x2A8) + 0x80*idx + 0xC]`. In the
   fire-3 ladder the 0x0127 tail and the **0x0065 template-publish chain** both
   read `u16(VAP+0x10)`, which on the live band1 VAP record reads `0xFFFFFFFF`
   (the fire-3 G15c evidence datum) -> both feed `0xFFFF`. The 0x0006 re-stage
   feeds the correct 100 first, then the 0x0065 chain **overwrites it with
   `0xFFFF`** as the last write of the ladder. **S1** (CA `0x5F556`,
   `ldrh r1,[r3,#0x10]` -> `movs r1,#0x64`) keys that last write to 100 TU.
2. **The band state-machine drive never bootstraps [V decode].** The
   common-timer callback CA `0x4C6DC` runs its band-drive block (`0x4C388`
   timer-node cancel + `0x4ADF8` event-0x1F publish) only when
   `state[1] == 3` (CA `0x4C74E/0x4C750`). The live band1 state after the
   completed ladder is `state[1] = 2` **[V\*]**. The whole-image census of the
   band state byte shows `state[1] = 3` **is** written - but only by the
   firmware's own event-0x1F **sub-3** handler (CA `0x4C24A` inside CA
   `0x4C082`), whose dispatch-table entry is CA `0x10CCB4/0x10CCB8`
   (`key 0x1F -> 0x0004C083`). The event-0x1F producer `0x4ADF8` is reached only
   from that same drive block or from the deadline-wheel action CA `0x4B148`
   (installed at `state+0x18` by boot), and the wheel node is inserted only by
   the callback tail CA `0x4C79C` or the action tail CA `0x4B1A8` - the callback
   tail is gated on `state[0xb] != 1`, and boot leaves `state[0xb] = 1`
   (CA `0x48E84`) and nothing on the 5 GHz AP path clears it. **The cadence is
   circular and never starts.** **S2** (CA `0x4C750`, `bne 0x4C778` -> `nop`)
   neutralises the `state[1] != 3` branch so the drive block also runs in the
   live state 2. It is additive: state 3 keeps behaving exactly as before, and
   the pre-block gates (`state[0]` bit0, `state[1] != 0` via `0x4BDB8`, the VAP
   resolver) are untouched.

The two changes are independent (interval data / cadence bootstrap), 2 bytes
each, at file `0x1F556` and `0xC750`, both clear of the PD4 base windows and of
all protected image areas. Built image **`FIRMWARE.PD6-5G.bin` sha256
`6414c5c4…eacc1`**, 928,920 B; **KAT 116/116 PASS**.

## 1. Inputs and method

| item | value |
| --- | --- |
| firmware | `/home/shibbityshwab/recovery-extract/lib/firmware/hi_wifi/FIRMWARE.bin`, 928,920 B, sha256 `7fc87e20…311b` |
| base | `/home/shibbityshwab/fwpatch5g/FIRMWARE.PD4.bin`, sha256 `cfe24bfb…037b1` (rebuilt from the vendor blob + the committed `../wifi-irq-unmask/PD4.recipe.json` by the KAT) |
| patched | `/home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin` (deploy alias) / `FIRMWARE.PD6_5G.bin` (builder name), sha256 `6414c5c4…eacc1` |
| builder | `../wifi-bench-tooling/tools/fw_patch_builder.py --fw <PD4> --allow-other-source --recipe-file PD6-5G.recipe.json --build PD6_5G` |
| disassembler | capstone 5.0.7 (Thumb) via `.provision-venv/bin/python` |
| bench inputs | fire 3, 2026-11-28 10:30 (host side CLOSED: G15c band+0xDB8=100, single 0x0065, G16 per-link 16/1, G17 template published, band started state[1]=2 state[4]=0x00, P16 0x40101220=0x0b, CB9 0x6e->0x77, no 5200 MHz beacon) |
| sibling lanes cited | `../wifi-beacon-driver-id`, `../wifi-beacon-state-0065`, `../wifi-beacon-fix-0065`, `../wifi-band1-start-send-5`, `../wifi-0127-interval-store`, `../wifi-fire-prep` |

The lane rebuilt the entire chain from the pinned bytes (not from the earlier
reports): every instruction in T2-T7 of [TABLES.md](TABLES.md) is asserted by
the tool's selftest with capstone against the vendor image, and the patched
images are rebuilt in memory from the pinned blob + the committed PD4 recipe.

## 2. What fire 3 left open, re-read against the bytes

Fire 3 proved the host-side chain complete: the interval mirror `band+0xDB8 = 100`
(G15c), the single 0x0065 built the per-link beacon state `+0x6C4 = 16 / +0x6C6 = 1`
(G16), the template was published (G17), the band started (`state[1]=2`,
`state[4]=0x00`), the resume word `0x40101220 = 0x0b` (bit0 band1), and the
band1 SMAC common timer fired ~10/s (CB9). No beacon on air. The lane's mission
named three residual hypotheses in the emission chain (state-machine drive
state, fire-bitmap slot, wheel/IRQ path). The decode below settles the first two
and re-ranks the wheel path:

* the **fire bitmap** `u16[[obj+0x2BC]+0x2B8]` is SMAC-hardware-owned (the image
  has no writer; `../wifi-beacon-driver-id` negative) - not patchable and not the
  decoded asymmetry;
* the **state-machine drive** is not a dead branch (the census finds its writer),
  but it is **never reached on the completed ladder** because its bootstrap event
  chain is circular at `state[0xb]`;
* a **new, independent gate** surfaced at the interval data path: the last
  `0xF5A18` write of the ladder is fed `u16(VAP+0x10) = 0xFFFF`.

## 3. The interval data path (S1) [V + V\*]

`0xF5A18(helper, interval)` validates the helper (`u8[helper+2] <= 0xF`,
`u8[helper+3] == 2`), resolves the band object, and **inserts the 16-bit interval
into `[u32(bandobj+0x2A8) + 0x80*idx + 0xC]`** - a per-band, per-VAP-slot SMAC
word (CA `0xF5A54` `bfi`, `0xF5A58` `str`). The three callers and their values:

| # | caller | CA | value |
| --- | --- | ---: | --- |
| 1 | 0x0127 ap_cfg, `band != 0` tail (CA `0x84F1A` gate) | `0x8534E` | `u16(VAP+0x10)` = `0xFFFF` |
| 2 | 0x0006 interval re-stage | `0x855E0` | `uxtb(body[0])` = 100 |
| 3 | **0x0065 template-publish chain CA 0x5F450** | `0x5F55C` | `u16(VAP+0x10)` = `0xFFFF` |

The ladder order is `ap_cfg -> 0x0006 -> 0x0065 -> 0x0242`, so **caller 3 is the
last write**: without the patch the slot interval word ends at `0xFFFF`. The
`VAP+0x10 = 0xFFFFFFFF` is a fire-3 live datum (G15c evidence-only line, printed
after the 0x0127 and after the 0x0006); the record-identity cause is decoded in
`../wifi-0127-interval-store` and `../wifi-beacon-state-0065` (the 0x0127 store
lands on a superseded/finalizing VAP record). It cannot be fixed from the host
(the host already re-stages the band mirror via the vendor 0x0006 message and
G15c passes), so PD6_5G fixes the firmware's own consumption of the garbage.

**S1:** at CA `0x5F556` replace `ldrh r1, [r3, #0x10]` (bytes `19 8a`) with
`movs r1, #0x64` (bytes `64 21`). The call at CA `0x5F55C` then writes 100 into
the slot interval word. The 0x0065 chain's other stores (the G17 publishes at
CA `0x5F54A/0x5F54E/0x5F552`) and the helper load (CA `0x5F558`) are untouched.
For band0 the behaviour is unchanged in the bench (its `VAP+0x10` is already
100); the only semantic difference is that the value is the constant 100 rather
than the VAP field - the fire recipe pins `beacon_int=100`, so they agree.

## 4. The band state machine and the cadence bootstrap (S2) [V + V\*]

The complete chain decoded this lane:

```
SMAC common timer IRQ 51/57 -> ISR CA 0xAEB80
  -> obj+0xCB9 counter, u16 fire bitmap [[obj+0x2BC]+0x2B8], ack 0x80
  -> slot dispatch -> [obj+0xC8C] = CA 0x4C6DC(id, obj)     (boot-installed)
     state = chip+0x14D0 (chip = A4FC8(u8[obj], u8[obj+1]))
     gates: state[0] bit3, state[0] bit0 AND state[1] != 0 (CA 0x4BDB8)
     if state[1] == 3:
        0x4C388(state): remove the state timer node (0x41478)
        state[8] = 0
        0x4ADF8(state): post event 0x1F, sub-type 2/3 by state[8]&1
     (fall through) 0x4AE7C(band): resolve the bound VAP ctx
        if state[0xb] == 1: RETURN (no re-arm)
        state[0xd]++; state[8] = 0
        0x4B120(state, u8[state+5]-0xC): insert the next wake in the wheel
wheel expiry -> ROM service -> node action [state+0x18] = CA 0x4B148 (boot-installed,
  literal 0x0004B149 at CA 0x49128, stored at CA 0x48EEE)
  -> state[8]++; 0x4ADF8(event); re-arm 0x4B120
event 0x1F -> dispatch table CA 0x10CCB4/0x10CCB8 (key 0x1F -> 0x4C082)
  -> handler CA 0x4C082:
       sub 2 -> 0x4AF0C (MAC start; early-return when state[1] == 2)
                + 0x8F71C + 0x4B88C (per-VAP band update, state[0xd] <= 8)
       sub 3 -> CA 0x4C246/0x4C24A: state[1] = 3   (the drive state)
```

The census of `state[1]` writers (band module CA `0x4A000..0x4C800`, every
`strb [state+1]` with its resolved immediate) is exactly:
boot `0` (CA `0x48E9E`; the `r2=1` at CA `0x48E72` is zeroed at CA `0x48E86`),
`0x4AF0C` -> `2`, `0x4C3FC` -> `1`, `0x4C3AC` -> `0`, 0x0242 stop -> `0`, and
**the event sub-3 handler -> `3` (CA `0x4C24A`)**. So the mission's hypothesis is
half right: the drive **does** require `state[1] == 3`, and `3` **is** the
firmware's own drive state - but its producer is circular:

* `state[1] = 3` needs event 0x1F/**sub-3**;
* event 0x1F is posted by `0x4ADF8`, called only from the `state[1]==3` drive
  block and from the wheel action `0x4B148`;
* the wheel action needs a node in the wheel; the node is inserted only by the
  callback tail (CA `0x4C79C`, gated on `state[0xb] != 1`) or by the action tail
  (CA `0x4B1A8`, only after the action itself ran);
* boot sets `state[0xb] = 1` (CA `0x48E84`) and the 5 GHz AP path never clears it
  (the only other writer is the link-timing config CA `0x4BEC4`, called from the
  link/STA path CA `0x5A458/0x5B358`).

Result: band1 stays at `state[1] = 2` **[V\*]** and the drive never runs.

**S2:** at CA `0x4C750` replace `bne 0x4C778` (bytes `12 d1`) with Thumb `nop`
(bytes `00 bf`). The drive block then runs for every non-zero pre-start state.
The change is additive by construction: the branch is removed, so the path for
`state[1] == 3` is exactly the old fall-through; the pre-block gates and the
post-block resolver/`state[0xb]` gate are untouched. Two second-order effects are
disclosed in §6.

## 5. The build, the manifest, and the KAT

Built with the bench builder from the **PD4 base image** (the mission's stated
base). The builder's `--allow-other-source` is its documented explicit override
for a non-vendor base; every segment's `source_sha16` is verified against the
real source window. `--verify` and `--verify-manifest` both PASS; the manifest
records the PD6_5G build with `verified: true` and the two segments
([evidence/build.txt](evidence/build.txt)).

The lane KAT ([tools/fw_emission_patch_re.py](tools/fw_emission_patch_re.py),
**116/116 PASS**) is device-free and asserts:

* **pins** - vendor blob sha256/len; PD4 base rebuilt from the vendor blob + the
  committed PD4 recipe = the pinned PD4 sha256; PD6_5G sha256/len;
* **patched bytes** - both segments' source bytes/sha16/decoded source and the
  patched bytes/decoded semantics (`movs r1, #0x64`, `nop`);
* **unchanged length** - 928,920 B, and the diff vs PD4 is exactly the four
  intended byte offsets;
* **untouched areas** - the live entry words (file `0x00..0x07`), the reserved
  exception-record area (`0x08..0x4F`), the live handler table (`0x50..0xFFF`),
  and both PD4 base windows (`0x916A+4`, `0xC8240+64`);
* **the decode** - every instruction of the interval chain, the callback gates
  and drive block, the state[1] census, and the event-0x1F table entry/handler
  path (T2-T7);
* **full-image verify** of the built artifact byte-for-byte against the
  in-memory expected image, plus the manifest pin.

## 6. Risk assessment

| change | blast radius | risk | mitigation |
| --- | --- | --- | --- |
| **S1** CA `0x5F556` | the 0x0065 template-publish chain, every AP VAP start (both bands). The value written becomes the constant 100 instead of `u16(VAP+0x10)`. | **low** - for the bench (`beacon_int=100`) identical to the intended value; for band0 the live `VAP+0x10` is already 100, so band0 is unchanged. A future non-100 interval would mismatch until the recipe is regenerated. | the fire pins `beacon_int=100`; P15 reads the slot word and must show `0x64` |
| **S2** CA `0x4C750` | the common-timer callback, both bands. The drive block (`0x4C388` + `0x4ADF8`) runs for non-zero pre-start states instead of only state 3. No MMIO is written by the block; it removes a (usually unlinked) wheel node, clears `state[8]`, and posts the firmware-internal event 0x1F. | **medium-low** - disclosed second-order effects: (a) for band0, if its live `state[1]` is 2, the same drive now runs there too (the vendor path for state 3 is byte-identical); (b) each drive posts one event 0x1F per fire, and the sub-2 handler runs `0x4AF0C` (which early-returns while `state[1]==2`) + `0x8F71C` + `0x4B88C` while `state[0xd] <= 8`; the pre-existing ISR already posts a g2/id9 message per fire, so the added traffic is the same order (bounded by the `state[0xd]` counter); (c) the callback tail still returns at `state[0xb]==1`, so S2 does **not** insert the wheel node and cannot start the re-arm/wheel-expiry churn path - the wheel action stays dormant. | the fire probes `state[0xb]`, `state[1]`, `state[0xd]/[8]` and the page/mask; abort on any page/state/mask anomaly |
| **both** | 4 bytes in an otherwise byte-identical PD4 image | **low** - no protected area, no base-window overlap, no length change; the verify/KAT rebuild is deterministic. | full-image verify + manifest pin; rollback = restore `FIRMWARE.PD4.bin` |

**Rejected alternatives (decoded, not shipped):**

1. **Force `state[1] = 3` at the MAC start** (CA `0x4B05C` `movs r3,#2` -> `#3`).
   Rejected: `0x4AF0C`'s "already started" guard is `cmp #2` (CA `0x4AF2C`), so a
   state of 3 lets every later `0x4AF0C` call (including the sub-2 event handler)
   re-run the whole SMAC arm and write 2 again - a re-arm/bounce loop at the
   beacon rate. S2 avoids this by leaving the state at 2.
2. **Clear the `state[0xb]` re-arm gate** (CA `0x4C780-0x4C784`, e.g.
   `cmp #1` -> `cmp #0xff`) so the callback inserts the wheel node. Rejected:
   it enables the wheel-expiry cadence whose count is `u8[state+5]-0xC` with
   `state[5] = 1` at boot (`state[5]/[6]` are only primed by 0x0242 subcmds 7/8,
   which the accepted 9-step ladder does not send), i.e. an underflowing count
   and a possible expiry spin; not one-instruction safe.
3. **Patch the fire bitmap slot** - hardware-owned (`../wifi-beacon-driver-id`
   negative); no firmware writer exists to patch.
4. **Patch the `0x40101220/0x40101208` resume consumer** - the words are consumed
   by hardware; the only image writers are the four resume/suspend processors;
   `0x40101220` bit0 is already set by the MAC start (`0x4AF0C`), and the suspend
   word `0x40101208` is unread live **[U]** (the fire probes it; if it turns out
   suspended, a follow-up lane patches the suspend writer, not the resume).

## 7. Honest unknowns (the fire probes settle them)

* **[U] whether the per-slot SMAC interval word is the MAC hardware TBTT
  interval.** The decode proves the write site/value and the fire-3 datum proves
  the source garbage; the *consumer* is hardware. P15 reads the 16 slot words
  (`0x4041E00C + 0x80*i`) before/after the AP start: PASS-expected `0x64` at the
  active slot (unpatched would be `0xFFFF`).
* **[U] band1's live `state[0xb]`** - boot value 1 per decode; P15 reads
  `state[0xb]` from the band1 state struct (`0x40817A40+0xB`). If it reads 0,
  early bird: the wheel node may already be inserted on this boot and the
  unpatched drive still never runs (state 2).
* **[U] whether band0's live `state[1]` is 2 or 3** - it determines S2's effect on
  the working band. Either way the state-3 path is byte-identical; the fire
  captures the P13 2.4 GHz control beacon to detect any regression.
* **[I] the real interval value the vendor intends**: 100 TU is the hostapd
  `beacon_int`; the 0x0006 worker feeds the same value, so the constant is
  consistent with the firmware's own path.
* **[I] the contract of `0x102760`** (the event post): the lane proves the
  dispatch-table binding (key 0x1F -> 0x4C082) and the handler's actions; the
  ROM dispatcher itself is not in the image.

## 8. Reproduction

```
PY=.provision-venv/bin/python
T=opensource/docs/incoming/wifi-fw-emission-patch/tools/fw_emission_patch_re.py
$PY $T --selftest     # 116/116 PASS, exit 0 (device-free KAT)
$PY $T --decode       # = evidence/decode.txt
$PY $T --tables       # = evidence/tables.txt
$PY $T --verify-artifact /home/shibbityshwab/fwpatch5g/FIRMWARE.PD6-5G.bin
```

The pinned firmware is local and uncommitted (`--fw` overrides the path). The
tool never writes a patched image into a git repository and never emits vendor
firmware bytes; the recipe carries only offsets, window hashes and OUR patch
bytes.

---

# PART II - CORRECTIONS AND RE-RANK after the PD6_5G fire (2026-11-28 15:30)

**Lane:** wifi-fw-emission-patch (host-only, additive re-rank). The PD6_5G image
was fired and the firmware applied cleanly (golden:1/mask 0, the R5 5G ladder,
AP-ENABLED, 11 frames consumed) - but **P13: no 5200 MHz beacon**, and the two
own-instrument probes came back off-model:

| probe | fire value | PD6_5G expectation |
| --- | --- | --- |
| P15a state[0xb] | 0 | boot value 1 (CA 0x48E84) per the decode |
| P15b slot 2 (0x4041E10C) | `0x00200001` | whole word `0x00000064` |

Grades: **[V]** re-derived here from the pinned bytes by the committed tool
(now **186/186 `--selftest` PASS**); **[V\*]** bench-measured (the PD6 fire or an
earlier committed fire); **[I]** inference; **[U]** still needs a device read.
CA = file offset + 0x40000; RAM host phys = CA + 0x406B8000; device host phys =
CA + 0x3B8000.

## 9. Question 1 - the P15b address chain, re-derived [V]

The chain in the Part-I TABLES (T8) started from the **wrong object**. The
0xF5A18 interval writer resolves its object with CA `0xF4F48(u8(helper+0),
u8(helper+1))`, and that resolver is:

```
F4F4E  movw r0, #0xe28          ; stride
F4F52  ldr  r3, [pc, #0xc]      ; literal CA 0xF4F60 = 0x00174BF0
F4F54  mla  r0, r0, r1, r3      ; r0 = 0x174BF0 + 0xE28*r1   (r1 in {0,1})
```

so the base object is **CA `0x174BF0 + 0xE28*band`** - band 1 = **`0x175A18`**,
which is exactly the value the driver prints as `perlink` in its G16 line. It is
**not** the band config object `0x15CA08 + 0x1B68*band = 0x15E570` (the object
`0xA4FC8` returns and that `ctx+0x4B8` binds). The Part-I label
"`u32(bandobj+0x2A8)`" with `bandobj = 0x15E570` is therefore a mislabel: the
`+0x2A8` word lives in `0x175A18`.

`u32(0x175A18+0x2A8)` is boot-written by the **chain-A window writer** at CA
`0xD2046..0xD208E` (`r4 = SMACobj+0x40`, ten stores at `+0x260..+0x284`, moving
`+0x2000` with the documented `-0xA000/+0xC000/+0x6000/-0x2000/+0x4000`
jumps), selecting the base from two literals:

| item | CA | value |
| --- | ---: | ---: |
| band-0 base literal | 0xD20F4 | `0x40042000` |
| band-1 base literal | 0xD20F8 | `0x40062000` |
| chain[2] = `SMACobj+0x2A8`, band 0 | - | `0x40046000` |
| chain[2] = `SMACobj+0x2A8`, band 1 | - | `0x40066000` |

The writer walks the ten words from the two base literals; the band-1 run is the
one that fills the band-1 object's `+0x2A0..+0x2C4` (the init function loops the
bands with `r8 = 0xE28*band`, CA 0xD1D70/0xD1D86). This is the **static boot
expectation [V]**; the *live* value is what the corrected fire's A1 probe reads
(host phys `0x4082DCC0`), and the decision table uses that live word.

**Consequence for P15b.** The fire read host phys `0x4041E00C + 0x80*i` =
device `0x40066000 + 0x80*i + 0xC`. That is *exactly*
`u32(SMACobj+0x2A8) + 0x80*i + 0xC` **given** `u32(SMACobj+0x2A8) =
0x40066000`. So:

* **the address formula was not wrong** - the P15b phys matches the writer's
  target for the boot-initialised base word;
* **what was never derived is the slot index**. The writer's target is
  `+0x80*u8(helper+2)`; the fire read "slot 2" on the lane's assumption, not
  from the live helper. `helper = u32(ctx+0x4AC)`, ctx0 = CA `0x119758`
  (host phys `0x407D1C04`), and the R5 fire printed `b4ac = 0x010067A8`
  (host phys `0x41667A8`, addressable through the same BAR0 window), so the
  helper and its byte 2 are **live-readable** - the next fire must read them
  instead of assuming a slot;
* the base word itself must also be re-read live: host phys **`0x4082DCC0`**
  (= CA `0x175CC0`) must read `0x40066000`; if it does not, the corrected base
  is that live word (+0x3B8000 for the device view).

The corrected P15b is therefore *not* "a corrected phys" in the sense of a
different formula; it is the same formula with the **live slot index and the
live base word**, which the PD6 fire omitted. What the `0x00200001` datum shows
is that slot 2 was not where the interval path wrote (or wrote at all) - see §10.

## 10. Question 2 - the S1 "last write" re-check and the live word [V + I]

**The call census is confirmed [V].** The whole-image BL census of CA `0xF5A18`
is exactly three callers, and the 0x0242 band-start has none:

| # | caller | CA | fed |
| --- | --- | ---: | --- |
| 1 | 0x0127 ap_cfg, `band != 0` tail | `0x8534E` | `u16(VAP+0x10)` |
| 2 | 0x0006 interval re-stage | `0x855E0` | `uxtb(body[0])` = 100 |
| 3 | **0x0065 template-publish chain** | `0x5F55C` | S1 -> constant 100 |

The ladder order is 0x0127 -> 0x0006 -> 0x0065 -> 0x0242, so **CA 0x5F55C is
the last interval writer on the live path [V]** - Part I's S1 placement stands.

**But "last write" was never the same claim as "the write executed".** The
0xF5A18 body has two invariant gates plus one data gate:

| CA | instruction | gate |
| ---: | --- | --- |
| `0xF5A1E` | `cmp r4, #0xf` | `u8(helper+2)` (slot) <= 0xF |
| `0xF5A24/0xF5A26` | `cmp r2, #2; beq 0xF5A3C` | **`u8(helper+3)` (mode) == 2** |
| `0xF5A48` | `cbz r5, ...` | interval != 0 |

The PD6 fire never read the helper, so "S1 wrote 100 into the live slot" was an
assumption. The word itself is a **two-field read-modify-write word [V]**:

```
F5A52  ldr  r2, [r3, #0xc]      ; read the whole word
F5A54  bfi  r2, r5, #0, #0x10   ; low16  = interval
F5A58  str  r2, [r3, #0xc]
```

and the **high half has a different writer**, CA `0xF59B4`
(`F59FE bfi r2, r5, #0x10, #0x10`), which the **0x0064 VAP-add** calls for the
same word at CA `0x45238` (`ldrh.w r1, [r4, #0x742]` -> `u16(ctx+0x742)`;
`ldr.w r0, [r4, #0x4ac]`). Its gate checks **only** `u8(helper+2) <= 0xF`
(CA `0xF59CA/0xF59CC/0xF59CE`) - **no helper[3] check**.

**Which writer produced the live `0x00200001`?** [V none of the ladder writers]
+ [I]:
* high 16 bits `0x0020` = a value of the **VAP-add half** (u16(ctx+0x742) = 32
  on that boot) - so the VAP-add's helper[2]-gated write landed;
* low 16 bits `0x0001` = neither `0xFFFF` (unpatched 0x0065 chain / 0x0127
  tail) nor `0x64` (0x0006, or S1-patched 0x0065) - **no interval writer
  touched that slot**;
* the most consistent reading: the live helper's `u8(helper+3) != 2`, so all
  three interval writers skipped (their common mode gate), while the VAP-add's
  high-half write landed. The alternative - the active slot is not slot 2 -
  is equally covered by the corrected probe.

**Correction to the PD6_5G PASS rule.** The Part-I recipe demanded the whole
word `0x00000064`. That is wrong: the S1 write is a read-modify-write that
**preserves the high half**, so a correct S1 landing would read
`0x00200064`-shaped (high16 whatever the VAP-add wrote, low16 100). **The PASS
observable is `(word & 0xFFFF) == 0x64`.** The fire's `== 0x64` rule could never
pass on an active slot even if S1 did land - an own-goal criterion.

## 11. Question 3 - the re-rank beyond the two patched gates

| rank | candidate | verdict | why |
| ---: | --- | --- | --- |
| **1** | **the interval-store precondition (helper mode/slot) - i.e. S1 may never have executed** | **most likely** | the live `+0xC` word's low half is untouched by all three interval writers; a MAC TBTT with no interval word cannot emit; the probe never read the helper or the live base word |
| 2 | the 0x0065 template-publish / per-link state on the PD6 boot (G16/G17) | **needs capture** | fire 3 (same module) had `b6c4=16 b6c6=1` and the G17 trio published; the PD6 fire evidence records neither. 0x5F450's failure returns are 100/0x8B2D, and a failed rebuild leaves no template to transmit |
| 3 | the `state[0xb]=0` anomaly (wheel re-arm gate) | **probe** | decode says boot writes 1 (CA 0x48E84); live reads 0. With S2 the callback tail's insert is no longer blocked, so S2's disclosed second-order effect (b) is live on that boot. It cannot itself emit (the drive block only posts event 0x1F; the sub-2 handler early-returns at `state[1]==2` via CA 0x4AF2C) - it is a cadence/health datum, not the emission gate |
| 4 | MAC hardware TBTT "0x6101 initialised but never enabled" | **REFUTED** | the band-1 MAC init table (CA 0x105770) final `+0x548/+0x54C = 0x6101`; the **working band-0** table (CA 0x105714) final `0x0101`. The `0x6000` bit is the fixed band-1 marker (10 pairwise table diffs), not an arm. The real per-band enables are live-set: 0x4010C220 = 0x1029 arm + bit4 residue (P1 = 0x1039), 0x40101220 bit0 set (P16 = 0x0b) |
| 5 | the band-1 TBTT window 0x40101584..AC (live 0x40) | **REFUTED / deprioritised** | the block is the alternate link-join timing path (writer CA 0xF3B22 out of CA 0x9C76C) and is **all-zero on the working band-0**; live 0x40 is *more* programmed than the band that beacons |
| 6 | the wheel expiry | **low** | the wheel action CA 0x4B148 only re-posts event 0x1F and re-arms; the emission is the MAC hardware TBTT over the staged per-link beacon, which the drive/wheel path never touches |

**Most likely next move:** a **corrected read-only probe** on the *unchanged
PD6_5G image* (no new patch yet), then - only if the probe shows
`u8(helper+2) <= 0xF` and `u8(helper+3) != 2` - the **conditional PD6B image**
(S1 + S2 + S3, §12).

## 12. Question 4 - the corrected fire and the conditional PD6B patch

**S3 (PD6B, conditional).** CA `0xF5A26` in the 0xF5A18 mode gate:
`beq 0xF5A3C` (bytes `09 d0`) -> `b 0xF5A3C` (bytes `09 e0`). It makes the
interval store run for **any** helper mode byte; the `u8(helper+2) <= 0xF` gate
(CA 0xF5A1E) and the `interval != 0` gate (CA 0xF5A48) stay intact, and the RMW
preserves the word's high half. Site and bytes are asserted by the KAT; PD6B is
built **only** if the corrected probe fails on the mode byte.

| item | value |
| --- | --- |
| PD6B recipe | [PD6B.recipe.json](PD6B.recipe.json) (PD4 base + S1 + S2 + S3) |
| PD6B image (built locally, held outside the repo) | 928,920 B sha256 `0aab53ae9b970c87609fc3f625c1e8f7b7efa38e2b8b0061c5dde374a1da41b4` |
| PD6B vs PD4 | exactly 5 bytes (S1 2 + S2 2 + S3 1 - the two halfwords share the low byte `0x09`) |
| PD6B vs PD6_5G | exactly 1 byte (file `0xB5A27`) |
| builder | `fw_patch_builder.py --fw <PD4> --allow-other-source --recipe-file PD6B.recipe.json --build PD6B` |

**The corrected probe fire (FIRE-RECIPE-PD6B.md) is one attended boot on the
PD6_5G image** and reads, in this order:

1. the live base word `u32(SMACobj+0x2A8)` @ `0x4082DCC0` (expect `0x40066000`);
2. the live helper pointer `u32(ctx0+0x4AC)` @ `0x407D1C04`, then the helper
   word @ `0x406B8000+helper` (bytes `{helper[0], helper[1], helper[2],
   helper[3]}`); `helper[1]` must be 1 (band), `helper[2]` the slot,
   `helper[3]` the mode;
3. all 16 band-1 slot words `0x4041E00C + 0x80*i` - **PASS observable
   `(word & 0xFFFF) == 0x64` at `i == helper[2]`**;
4. all 16 band-0 control slot words `0x403FE00C + 0x80*i` (the working band,
   whose VAP+0x10 is 100): the read-path/object-model control;
5. the state words `0x40817A40/48/4C` (state[0..3], state[8..0xb],
   state[0xc..0xf]) and the CB9 double sample `0x4082E6D0`;
6. the MAC marker words `0x404CC548/54C` (band1) and `0x404C8548/54C` (band0);
7. the driver G15c/G16/G17 dmesg lines verbatim (host side of the same boot);

then the 5200 MHz observer scan (P13). The decision table is in the recipe:
band0 control 0x64 + band1 helper-slot 0x64 -> S1 is fine, the residual is
firmware-internal (candidate row 3/6)/the next lane; band1 helper slot not
0x64 with `helper[3] != 2` -> fire PD6B; helper[2] > 0xF or helper[1] != 1 ->
the helper object is wrong, no firmware patch helps (host-side helper path).
