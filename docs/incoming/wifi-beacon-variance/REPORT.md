# REPORT - the 2.4 GHz beacon boot-variance: evidence, mechanism, and the deterministic gated start

**Lane:** wifi-beacon-variance, 2026-11-28. **HOST-ONLY**: static decode of
the committed lanes + the pinned firmware + host-side builds/tests; no device
contact, no fire. **The Lead fires.** Companions:
[README.md](README.md), [TABLES.md](TABLES.md), [PROBE-PACK.md](PROBE-PACK.md),
[FIRE-RECIPE.md](FIRE-RECIPE.md), [patches/](patches/), [tools/](tools/),
[evidence/](evidence/).

Grades: **[V]** re-derived here / committed decode; **[V\*]** bench-measured
by a committed fire/ledger entry; **[I]** inference; **[U]** needs a device
read. CA = firmware CPU address (file offset + 0x40000); firmware-RAM host
phys = `0x406B8000 + CA`; device-IO host phys = `0x403B8000 + CA`.

## 0. TL;DR

1. **The variance is real and it is in the emission chain, not the control
   plane.** The AP-ENABLED line (hostapd start_ap completion) is present on
   every boot; the on-air BSS is present on some. On the one non-beaconing
   boot with probes (the createland pass) the band0 common timer *fires*
   (`+0xCB9` 0x7A->0x83 ~9/s), the band0 resume word reads `0x40101220 =
   0x0b` (bit1 set), the page is golden and mask 0 - so the interval, the
   module ctx and the cadence all ran; the loss is at the **per-band MAC
   emission** (the 5 GHz work's B1-B4 class: the staged per-link beacon state,
   the green_ap MAC arm, the band TRX enable, or the SMAC beacon-update).
2. **The static reason the boot can vary at all is the ungated 2.4 ladder.**
   The beaconfix lineage gates the VAP start (G15c/G16/G17 + the single 0x0065)
   and the green_ap MAC arm for **band 1 only**; for band 0 it is an explicit
   clean no-post (`hi5622_vap_start_g0_plan`: "band 0 is a clean no-post";
   `hi5622_band_start_plan`: "the band-0 branch has its own start path"). So a
   2.4 start (a) posts the single 0x0065 through the ungated carrier path
   (`ap_vap_start`), (b) **never posts the vendor green_ap (0x0242 -> CA
   0x4AF0C)**, (c) never stages/verifies the band+0xDB8 interval mirror, and
   (d) never verifies the per-link beacon state or the template. Everything
   the host could make deterministic about the beacon state is left to the
   firmware's boot state machine - the one boot-timing-dependent input.
3. **The known 5 GHz analogues do not transfer as causes.** The interval store
   is not lost (intervalstore C1/C2: the VAP record is stable and the 0x0127
   store executes; the 0xFFFFFFFF was a host PCIe read artifact); the 2.4 plan
   posts a single 0x0065 (no double-post teardown); the wheel/cadence runs.
   The green_ap arm omission is the one static host-side gap that remains, and
   the firmware emission gates remain the residual if the state is present.
4. **The fix: `beaconvar2g`** - the beaconfix gates made band-generic + the
   vendor 0x0242 green_ap posted for band 0 + the band-arm classifier line:
   387,980 B, sha256 `1bcf0758...`, 69 params (the beaconfix3 68 + the
   fail-closed `ctx_create_band`), 0 warnings, device-free gates 76/76, KAT
   31/31. Fire: [FIRE-RECIPE.md](FIRE-RECIPE.md);
   PASS = the 2.4 AP beacons on **3 consecutive boots**.
5. **The one-boot answer for the current image: the classifier**
   [PROBE-PACK.md](PROBE-PACK.md)/[tools/beaconvar-2g-probe.sh](tools/beaconvar-2g-probe.sh)
   - read-only, runs on any current module, returns class **B** (the per-link
   beacon state is absent: the 0x0065 build was skipped/failed), class **A**
   (state present, MAC not armed: the green_ap arm never ran) or class **C**
   (state + arm + interval mirror present, no beacon: the residual is the
   firmware emission gate). The Lead can classify one boot and pick the next
   rung without another decode.

## 1. The per-boot evidence (today's ~15 boots)

The 2.4 GHz AP start is identical host-side in every row (same load line, same
boot ladder, same ch6/HE hostapd). "scan" = the host observer scan sees
`cudy-ap-test-he`.

| # | boot (ledger) | firmware/module | page/mask | AP-ENABLED | scan | notes |
| ---: | --- | --- | --- | --- | ---: | --- |
| 1 | 11-27 04:00 AX-1 | HE module 475975d3 (PD4) | golden / 0 | yes | 1 | -33 dBm, HE IEs |
| 2 | 11-27 09:00 AX re-verify | HE module | golden / 0 | yes | 1 | 27 HE element matches |
| 3 | 11-27 23:45 EDCA baseline | fc674e57 (image-3 64p) | golden / 0 | yes | 1 | 5-step plan; readback: chan 0x05000006, perlink 0x00174bf0, bandobj 0x0015ca08 |
| 4 | 11-28 11:50 F1 nibble-clean | image-3 + W2/N1 | golden / 0 | yes | 1 | the 2.4 AP beacons |
| 5 | 11-28 12:10/12:40 classgate/W3 | image-3 + W2/N1 | golden / 0 | yes | 1 | "the AP beaconing" |
| 6 | 11-28 15:00 PD5-CLASS | PD5 fw + 68p | golden / 0 | yes | 1 | - |
| 7 | 11-28 15:45 PD5B-MGMT | PD5B fw + 68p | golden / 0 | yes | 1 | - |
| 8 | 11-28 18:00 PD9 verdict | PD9 fw + 68p | golden / 0 | yes | 1 | the stimulus boot |
| 9 | 11-28 19:40 PD11 attempt 2 | PD11 fw + 68p | golden / 0 | yes | 1 | the stimulus boot |
| 10 | 11-28 11:30 createland pass | image-3 fw + W2/N1 | golden / 0 | yes | **0** | **CB9 0x7A->0x83 ~9/s; 0x40101220 = 0x0b** |
| 11 | 11-28 17:40 PD9 attempt 1 | PD9 fw + 68p | golden / 0 | yes | **0** | no probe pack |
| 12 | 11-28 19:10 PD11 attempt 1 | PD11 fw + 68p | golden / 0 | yes | **0** | no probe pack |
| 13 | 11-28 20:10 PD5C attempt 1 | PD5C fw + 68p | golden / 0 | yes | **0** | the unarmed boot: page golden, arm 0x5A set |

Excluded (a different failure class - the degraded boot, mask/pages lost):
PD8 attempt 1 (page 0x1/0x0/0x1B9000/0x3, mask 0x04000018), PD8 attempt 2 and
PD8B attempt 2 (page lost after the AP: mask 0x04000010, AP failed), PD8B
attempt 1 (the same degraded boot). These are the *firmware boot-state
variance* the mission asks about, but they are **not** the beacon variance:
they never reach a healthy AP-ENABLED.

The two classes are **within the same firmware and the same module**: PD9
attempt 1 vs PD9 verdict (both PD9.bin), PD11 attempt 1 vs attempt 2 (both
PD11.bin). So the variable is not the image, not the module and not the plan -
it is the firmware/hardware state at the 2.4 AP start, i.e. the boot state.

## 2. What the non-beaconing boot proves

From the createland pass (the only non-beaconing boot with live probes):

* `+0xCB9` (band0 common-timer fire counter) 0x7A -> 0x83 ~9/s = **the band0
  SMAC common timer fires at the beacon cadence** (9-10/s for
  beacon_interval=100 TU). The cadence machinery a priori works.
* `0x40101220 = 0x0b` = bits 0, 1, 3 set: **the band0 run/resume bit (bit1)
  is set** on a non-beaconing boot - so the firmware-internal resume gate
  that closed 5 GHz is **not** the 2.4 discriminator (this is the single most
  important negative result in this lane).
* page golden `0x86807FEF`, mask 0, `h2d_status` clean, AP-ENABLED: the
  control plane and the H2D path are healthy.
* host observer scan: no BSS.

So the discriminator lies between "the common timer fires / the band0 resume
is open" and "the MAC's TBTT puts a beacon on the air". That is exactly the
per-link state + MAC arm + TRX + SMAC beacon-update band of the
[../wifi-fw-macair](../wifi-fw-macair/REPORT.md) model, transported to band0.

## 3. Mechanism ranking

All are **[I]** until the classifier captures a non-beaconing boot; the static
facts are [V].

1. **M1 - the green_ap (0x0242) MAC arm is never posted for band 0.** [V
   static gap] The stock AP-start sequence is `channel -> AP config ->
   start_vap (0x0065) -> green_ap (0x0242)`; the 0x0242 worker CA 0x4C524 calls
   the band MAC start CA 0x4AF0C, which for band 0 writes the band-0 arm set
   (`0x40110500` pulse, `0x40108214 |= 0xF`, `0x4011080C |= 1`, `0x40101220
   |= 2`) and sets state[1]=2 + counter=1. Every 5 GHz fire got this because
   the R5 plan posts band_start; the 2.4 path no-posts it by construction, so
   the band-0 MAC arm is supplied only by the firmware's boot state machine
   (the 0x4C3AC entry when state[1]==3) - a boot-timing-dependent path. This
   is the only host-side step the stock posts that our 2.4 ladder omits.
2. **M2 - the per-link beacon-state bind/build race.** The 0x0065 worker
   skips the whole beacon state when `u32(ctx+0x4B0)==0` (the 0x0064 bind did
   not run: the band publish word `u32(bandobj+0x1A00)` was zero at the bind
   moment) or when `u8(perlink+0x6C6)==1` (stale state), and its template
   chain 0x5F450 can fail with 0x8B2D. On a non-beaconing boot this is what
   would make the state absent - no committed boot captured it, so **[U]**.
   The G16 pre/post gates are the classifier.
3. **M3 - the firmware emission gate.** Even with the state and the arm
   present, the band0 emission can be lost: the SMAC beacon-update command
   (the sub-3 builder CA 0xA6F14 -> CA 0xF5E74 mailbox), the band TRX
   (`0x4010820C`, the CA 0x9F628 PHY config) or the SMAC hard-MAC descriptor
   fetch. This is the 5 GHz B1-B4 band; for band0 the equivalent state has
   never been read by any committed fire. [U].
4. **M4 - the interval staging (refuted as the cause).** The 0x0127 store is
   the only VAP+0x10 writer in the chain, it executes on every boot, and the
   intervalstore lane's C1/C2 supersede the old "store lost" reading (the
   `0xFFFFFFFF` was a host read artifact of a VAP record outside the host
   window). The 2.4 path additionally never stages the band+0xDB8 mirror (only
   the vendor 0x0006 worker writes it) - a missing verification, not the
   boot-varying cause.
5. **M5 - the double-0x0065 teardown / ordering (not applicable).** The 2.4
   plan has one 0x0065 (the trailing carrier); no scan runs before hostapd in
   the bench ladder, so the scan-path base post does not fire; no reorder is
   required. The plan-ordering gap that does exist under the R5 line: the
   desc_table/dfs_mode steps are gated only by their parameters, so a **2.4**
   start posts the two 5G-only configuration frames (0x00F7/0x01F7) in the
   middle of the 2.4 plan. Constant across the observed boots, so not the
   variance, but it makes the 2.4 ladder carry 5G side effects; the fire
   recipe keeps the accepted line for comparability and flags the clean
   variant (`desc_table=0 dfs_mode=0`) as a follow-up.

## 4. The fix - the gated band-0 start (`beaconvar2g`)

One committed patch (7 files, 22 hunks, sha256 `a4f8f9eea0f00f53033e2483c3aefbba413592bf23dd90998a5ee3f8acfb3258`)
on the firepack beaconfix3 base tree:

1. **`hi5622_vap_start_g0_plan` / `hi5622_band_start_plan`**: post the gated
   0x0065 and the 0x0242 green_ap for **both** bands (the 0x0065 worker and
   CA 0x4AF0C are band-symmetric by construction; the band-1-only restriction
   is removed).
2. **`hi5622_vap_start_g0_plan` carries the band** and
   `hi5622_vap_start_g0_build` writes `body[2] = plan->band` (it was a fixed
   band 1 - on a 2.4 start that would have clobbered `mctx[0x11]`; caught in
   this lane before the build).
3. **`hi5622_vap_start_g0_precheck` is band-aware**: G8 accepts band 0/1 and
   requires consistency; the band-1 RF prerequisites G9 (mctx[0x440] RF
   enable) and G11 (bandobj+0xEC8 band up) and the fresh-band gate G13 stay
   hard for band 1 but are **evidence-only for band 0** (the 2.4 RF is
   boot-programmed and the band state is normally already running). The
   beacon-state identity gates (G2/G3/G4/G5/G7/G10/G16) stay hard for both.
4. **`hi5622_scan.c` G16 pre uses the band-generic publish word**
   `u32(bandobj+0x1A00)` (the probe already read it; the hardcoded
   `u32(0x15FF70)` was only the band-1 instance) - so the gate now works for
   band 0 (0x15E408) and band 1 (0x15FF70).
5. **A new read-only band-arm evidence line** after the 0x0242 step prints
   the band-0 arm words no committed fire has read (`0x40108214`,
   `0x4011080C`, `0x4010820C`, `0x40108228`, `0x4011051C/20`) plus the
   band-1 controls and the run/suspend words - the same classifier as the
   probe pack, in the boot's own dmesg.
6. **The C2 ctx-create band fix** (`ctx_create_band`, default 0): the boot
   ladder's `h2d_ctx_create` is itself a key-0x0064 frame whose hardcoded
   `data[0x12]=0` binds/appends the created module (entry 4) to the **2.4 GHz**
   band VAP list. The first fire block proved it (`count=2 entry0=4`, G2
   refused on 3/3 boots). The new parameter selects the band object the C2
   binds (1 = 5 GHz), so the 2.4 GHz list stays empty for the AP start's single
   gated VAP add -> count=1, entry0=0, which is also the firmware resolver
   CA 0x4AE7C's hard requirement (count == 1). Default 0 keeps every existing
   recipe/5 GHz path byte-identical.
7. Everything else is inherited unchanged: the G15c interval gate on the
   host-readable mirror, the one bounded 0x0006 re-stage, the G16/G17 post
   checks, the G12 gate, the single-post rule (the trailing `ap_vap_start` is
   skipped when the plan posted the 0x0065), and the fail-closed parameter
   gates. No new module parameter (68, byte-identical set).

The 2.4 effective order becomes the **vendor order with the gates**:
`vap_add -> ap_chan -> ap_ssid -> ap_cfg -> [G18 -> G15c -> one 0x0006] ->
single gated 0x0065 -> G16/G17 -> green_ap 0x0242 -> [arm evidence]`, with
`ap_vap_start` SKIPPED. That is the deterministic fix: the start_ap can no
longer silently complete with no beacon state; a missing state refuses -EIO
before the arm, and a missing arm shows on the classifier line.

## 4b. The first fire block (2026-11-28) and the C2 double-bind

The first `beaconvar2g` block fired 3 boots (the recipe line, the clean 2.4
line, `vap_start_first=0`). All three were **blocked at G2**:
`vap_start_g0 pre: ... count=2 entry0=4 ...`; hostapd then failed with
"Unable to setup interface". The G15c gate **passed** (`band+0xdb8 = 0x64`),
so the band-0 interval staging works; the mode - the bandwidth/width - is in
the band VAP list.

**The mechanism [V].** The boot ladder's C2 `h2d_ctx_create` is itself a
**key-0x0064** g0-id1 frame: `h2d_build_ctx_create()` builds
`data[0]=ctx_type(1), data[1]=vap 4, data[4]=user 4`, and the canned
`h2d_ctx_data` leaves **`data[0x12] = 0`** - the byte that the 0x0064 worker
CA 0x449E4 reads at CA 0x44B6C as the **band selector** for CA 0xA4FC8
(0x15CA08 + 0x1B68*band, band <= 1), and after the bind appends the created
module to that band object's VAP list (`bandobj[0x12] = count+1` at
CA 0x44C24, `bandobj[count] = body[4]` at CA 0x44C28). So the C2 - posted on
every boot by the ladder - pre-populates the **2.4 GHz** list with entry 4;
the AP start's VAP add appends entry 0 -> `count=2, entry0=4` (the exact
datum), and the firmware band-VAP resolver CA 0x4AE7C refuses any list whose
count != 1. The 5 GHz path was unaffected because the C2 binds band 0; the
legacy 2.4 path never read the list, and our G2 gate was the first thing to
look. **The G2/G3 read was byte-correct** (count at +0x12, entry at +0, the
committed `wifi-band-start-prestart` layout); the double bind was in the boot
ladder frame, not in the plan and not in the gate.

**The fix.** A new fail-closed parameter **`ctx_create_band`** (0 = historic
C2 band 2.4 GHz, 1 = 5 GHz; values > 1 refused before any frame) is threaded
into the C2 frame's `data[0x12]` via `h2d_ctx_set_band()`. A 2.4 GHz fire
loads with `ctx_create_band=1`: the C2 still creates its module context and
its VAP record (the TXQ-sync precondition is unchanged) but binds them to the
5 GHz band object, leaving the 2.4 GHz list empty; the AP start's single VAP
add then makes `count=1, entry0=0` -> G2/G3 pass and the firmware resolver's
count==1 precondition holds for the green_ap.

## 5. What the fire must show (the PASS)

The full recipe is [FIRE-RECIPE.md](FIRE-RECIPE.md). PASS = **the 2.4 AP
beacons on 3 consecutive boots** (fresh power-cycle each), with:
page `0x86807FEF` / state 1 / mask 0 throughout; exactly one
`frame post 'vap_start_g0'` and exactly one `frame post 'bcn_interval'`; the
G15c pass line (direct or repaired); `vap_start_g0 post: mctx[0x0e]=1 ...`
(G12); `G16 post: ... b6c4=16 b6c6=1`; `G17: ... template is published`; the
`band_start post: ... state[1]=2 state[4]=0x00 counter=1` line; the trailing
`ap_vap_start SKIPPED` line; and the host observer scan sees the BSS. A
refusal (any gate) is a clean negative - power-cycle and capture; do not
relax a gate in that boot.

## 6. Honest unknowns

* Which of M1/M2/M3 splits the boot classes: the classifier answers it in one
  boot ([PROBE-PACK.md](PROBE-PACK.md)); no committed boot captured the
  band0 per-link state or the band0 MAC words. The createland pass proves the
  cadence+resume are not the discriminator, which is the strongest available
  narrowing.
* The green_ap arm effect on band 0 is [I] until fired: the 0x0242 resolver
  CA 0x4AE7C's gates (0x944DE/0x101890, which the 5 GHz lane reads as RF
  gates) may fail closed for band 0 - the `band_start post` line's
  `state[1]/state[4]/counter` will say so on the first boot.
* The band-0 TRX word `0x4010820C` and the SMAC beacon-update delivery are
  unread by any fire; the module's arm-evidence line and the probe pack read
  the former; the latter needs a UART log-id capture (the
  [../wifi-fw-macair](../wifi-fw-macair/FIRE-RECIPE.md) log ids).
* The 2.4 plan's 5G-only desc_table/dfs_mode posts under the accepted R5 line
  are unexamined for side effects on band 0 (constant across boots; the clean
  variant is a follow-up fire).

## 7. Reproduction

    sh tools/build-beaconvar2g.sh     # rebuild + re-pin the module
    sh tools/kat-beaconvar2g.sh       # 31/31 (base pins, patch, artifact, gates)
    sh tools/beaconvar-2g-probe.sh    # ON THE BOX: the A-F classifier pack
    # host-side probe-script test: BV2G_READER=evidence/mock-reader.sh \
    #   sh tools/beaconvar-2g-probe.sh   (mock-validated, no device)

The pinned firmware/`bar0read` artifacts are local and uncommitted. No vendor
byte, calibration value, MAC or secret is reproduced in this lane.
