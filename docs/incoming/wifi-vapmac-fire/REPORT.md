# wifi-vapmac-fire - the combined module that posts the missing vendor `g0 id1 key 0x0000 set_mac_addr` right after the VAP create

**Lane:** wifi-vapmac-fire. **Written:** 2026-11-28 (repo clock; the host clock
is behind - the newest dated `mem-entries.md` entry wins). **HOST-ONLY**: no
device was contacted, no frame was fired, no vendor byte is tracked. The Lead
fires with [FIRE-RECIPE.md](FIRE-RECIPE.md); the human at the bench owns every
step of it.

Inputs (read in place, never copied into the repo): the committed decodes
[../wifi-vendor-cmds/TABLES.md](../wifi-vendor-cmds/TABLES.md) T4/T5/T7 (the
VAP-MAC writer/consumers and the exact 36-B geometry),
[../wifi-vendor-cmds/REPORT.md](../wifi-vendor-cmds/REPORT.md) sec. 3/4 (the
missing-message argument, graded [I] for the causal link),
[../wifi-5g-smac-keys/TABLES.md](../wifi-5g-smac-keys/TABLES.md) T2/T4 (the
SMAC chain-A branch), the wifi-beacon-variance lane (the 2.4 GHz extension and
its `ctx_create_band` C2 fix that this build carries), and the local pinned
artifacts: the firepack `beaconfix3-build` base tree, the lab 6.18.60 kernel
tree and the gcc-14.4.0 musl-eabi cross toolchain.

---

## 0. THE ANSWER (one paragraph)

The missing vendor message is now part of a real, pinned module: **393,344 B
sha256 `7dbb7e29...08090f42`, 70 parameters, vermagic
`6.18.60 SMP mod_unload ARMv7 p2v8`**, built here from the firepack beaconfix3
base + the committed wifi-beacon-variance series (22 hunks / 7 files,
including its `ctx_create_band` C2 band fix) + one new step of this lane. The
step is a fail-closed `vap_set_mac` parameter: with `vap_set_mac=1` the driver
posts **one 36-byte `g0 id1` config-event frame, key `0x0000`, body = the AP
netdev MAC (`dev->dev_addr`) + `00 00`, hdr[3] = the VAP/module selector,
total `0x0024`, tail `ffffffff`** in the AP start plan **immediately after the
`0x0064` VAP-create** and before every later frame - exactly the vendor's
`hmac_config_add_vap_sync_all -> hmac_config_add_vap_mac_addr ->
hmac_config_set_mac_addr` order - so the firmware worker CA `0x840B4` writes
the VAP identity `[mctx+0x190]+0..5` that the beacon builder (CA `0xA3A9C`)
and the key-0x0065 VAP-start worker (CA `0xBD114` -> `mctx+0x494`) consume.
The step is gated so it cannot fault the firmware: a bounded wait for
`u32[mctx+0x190] != 0` (the worker's unbounded dereference) and a
unicast/non-zero MAC check; a refusal aborts the AP start **before** any AP
frame, and with `vap_set_mac=0` the module's wire bytes are exactly the
sibling beaconvar module's. Three data-free gates back the artifact: the base
series snapshot rebuilds the sibling's own artifact **byte-exactly**
(`1bcf0758...`, 387,980 B - so the combined module is that binary + this
step), this lane's 81-check device-free test and the sibling's 76-check
regression both pass against the combined sources, and the lane KAT is
**39/39**. It also adds a read-only post-read in dmesg (the firmware VAP MAC,
`mctx+0x494`, the `0x3E9` branch gate and the two SMAC chain-A words) plus a
box-side probe script, so the fire's PASS (`g1 id13 > 0`, page golden / mask 0,
`count=1 entry0=0` in the `vap_start_g0 pre` line) comes with the identity
evidence that says *why* it moved or did not. Nothing was fired; the causal
link from the identity write to the RX class remains **[I]** until that fire.

---

## 1. What the decode said, and the one thing our ladder did not do

The vendor's VAP-add path is one function with two H2D messages [V]:

```
hmac_config_add_vap_sync_all @0x15be44
  -> hmac_config_send_event(desc, key 0x0064, len dyn, mac_vap)   @0x15becc
  -> hmac_config_add_vap_mac_addr @0x15b710
     -> hmac_config_set_mac_addr @0x735ac
        -> hmac_config_send_event(desc, key 0x0000, len 8, MAC)   @0x735e4
  -> hmac_vap_sync_add @0x15bf38             (host-side state, no H2D)
```

The key-0x0000 worker CA `0x840B4` stores the 6 body bytes at
`[ctx+0x190]+0..5` - the VAP identity - which the firmware beacon builder
reads for the beacon BSSID/SA (CA `0xA3A9C`) and the VAP-start worker copies
into the SMAC VAP record (CA `0xBD114` -> `ctx+0x494`); with
`u8[ctx+0x3E9] == 2` it also writes the SMAC device-chain-A per-chain MAC
registers. The stock sends the key once per VAP (104 s census, n=2) [V\*].
Our beacon_static ladder posts the `0x0064` create and **never** the
`0x0000` - the 10-step plan, the C2 create, the W1/W2 window writes and the
provider source carry no such message [V]. Consequence (the vendor-cmds model,
[I] until a fire): the firmware's VAP identity is unwritten, received client
frames cannot resolve to the VAP, and they die upstream of the split at the
no-counter `Gclass` gate - the F1 signature.

This lane closes that exact gap, in the AP start plan, at the vendor's
position.

## 2. The combined module (why it is not the bare beaconvar base)

The Lead's coordination note is the governing requirement: the fire needs
**both** the wifi-beacon-variance lane's C2 `ctx_create_band` fix (without it
the C2 key-0x0064 frame binds the created module to the 2.4 GHz band VAP list,
the AP start's VAP add becomes entry 2, `count=2` fails the firmware resolver
CA `0x4AE7C` and the driver G2 gate) **and** this lane's set_mac_addr post.
So the build chain is:

```
firepack beaconfix3-build (pinned, 102 files)
  + patches/0000-beaconvar-series-snapshot.patch   [the committed sibling
                                                   series: 2.4 GHz extension +
                                                   C2 ctx_create_band fix,
                                                   22 hunks / 7 files]
  + patches/0001-vapmacfire.patch                  [this lane's step]
  -> build -> strip (OpenWrt strip-kmod.sh, NO_RENAME=1)
  -> artifacts/hi5622_wifi.ko
```

**Concurrency note (important for the Lead).** The sibling lane was actively
revising its patch/apply script while this lane ran: at 17:10 (host clock) its
`patches/0001-beaconvar-2g.patch`, `tools/apply-beaconvar2g.py`, build script,
README/FIRE-RECIPE and its `beaconvar/build/tree` were rewritten (the earlier
`beaconvar2g` 387,472 B / 68-param artifact `88efb005...` was superseded by
the `ctx_create_band` 387,980 B / 69-param `1bcf0758...`). This lane therefore
does not depend on the sibling's mutable working tree at build time: it
carries a **snapshot** of the committed series (`patches/0000-...`, its source
pin set is the sibling build script's own pin set) and builds from the
firepack base. The snapshot is verified by reproduction:

> firepack base + `patches/0000-beaconvar-series-snapshot.patch`, in this
> lane's build env, produces **387,980 B sha256 `1bcf0758...6f7f59`** - the
> sibling lane's own artifact pin, byte for byte (`evidence/pins.txt`). The
> combined module below is therefore *that exact binary* + this lane's step,
> not a re-derivation.

If the sibling lane later changes its series again, the Lead should refresh
this snapshot deliberately (and the KAT pins will fail loudly until then).

## 3. What the driver does (the step in detail)

New files `hi5622_vap_set_mac.{c,h}` (pure C99, host-testable) plus a small
integration in the beacon_static AP start:

* **the parameter** `vap_set_mac` (0444): 0 = off (default; the wire bytes stay
  exactly the sibling module's), 1 = post the frame once per AP start, >1 =
  refused before any frame. One meaning per module load.
* **the plan slot** `HI5622_BEACON_STEP_VAP_SET_MAC`: after `vap_add` and
  before `desc_table`; with the step on, the printed plan is
  `vap_add vap_set_mac desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval
  vap_start_g0 band_start ap_vap_start`.
* **the post site** is inside the `!base_was_posted && !restart_plain` block of
  `hi5622_scan_op_start_ap`, after the `0x0064` post and its readback, before
  the deferred user_add and every later frame. A host-side-stop restart does
  not re-post the create and therefore does not re-post the MAC.
* **the gates** (all before the wire, fail-closed): the plan parameter rules;
  a bounded 100 ms read-only wait for `u32[mctx+0x190] != 0` (the worker
  dereferences it with no NULL test - `-EFAULT` and no frame if still zero);
  the address check (reject zero, reject multicast/broadcast, allow the
  locally-administered bit the driver's AP address derivation uses); the
  builder's own refusals. Any refusal aborts the AP start before any AP frame.
* **the evidence**: `frame post 'vap_set_mac': ... total 36 B ...` from the one
  wire path, then this lane's bench line
  `cfg80211: vap_set_mac: posted g0 id1 key 0x0000 body <mac> (36 B, field B=0,
  ...)`, then the evidence-only post-read
  `cfg80211: vap_set_mac post: vap=0x... fw_mac=<mac> ctx494=0x... gate3e9=...
  smac band0 idx0=0x.../0x... band1=0x.../0x... (<match|mismatch|unreadable>)`,
  and the `cfg80211_status` line `vap_set_mac: param=1 (post) ... posted=1`.

### 3.1 A read-path correction this lane had to make [V]

The sibling lanes read the VAP record through `hi5622_fw_ram_read()`, whose
mapping is `BAR0 = 0x6B8000 + CPU` and whose stale range check accepts CPU
offsets up to ~16 MB while the real region-5 window is 2.1 MB - so
`0x01010F28` (the VAP record + 0x10) lands in the dead zone and the device
returns all-ones (the `../wifi-0127-interval-store` REPORT C2 artifact,
`vap+0x10=0xFFFFFFFF` in every fire). The VAP record at CA `0x01010F18` is a
**PKTRAM_NOACP (region 2) address**, and the driver has the correct
translation for it: `hi5622_reg_read_ca()` resolves CA -> BAR0 through the six
inbound regions (`region 2: BAR0 0x01d8000 + (CA-0x01000000)`). This lane's
post-read uses `hi5622_reg_read_ca()` for the VAP identity and
`hi5622_fw_ram_read()` only for `mctx+0x494` (which is inside region 5), so
the `(match|mismatch|unreadable)` verdict is meaningful for the first time.
The box-side probe (`tools/vapmac-probe.sh`) reproduces the same reads
through `bar0read` at `0x401E8F18/0x401E8F1C`.

### 3.2 An address correction for the SMAC chain-A probe [V]

`../wifi-5g-smac-keys/TABLES.md` T6 P6 (repeated in vendor-cmds N3) lists the
band0 chain-A words at `0x403DA0EC/0x403DA0F4` and band1 at
`0x403FA0EC/0x403FA0F4`. The translation that table's own verified P5 uses
(`0x4010C220 -> 0x404C4220` = `0x403B8000 + (CA-0x40000000)`) gives band0
`0x403FA0EC/0x403FA0F4` and band1 `0x4041A0EC/0x4041A0F4` - the P6 pair is
off. This lane's probe and dmesg use the derived addresses; the discrepancy is
recorded in [TABLES.md](TABLES.md) T4.

## 4. Build and verification (host-only, turn 1 - the artifact pins below were SUPERSEDED by the turn-2 Rung 2/3 build in section 7)

| check | result |
| --- | --- |
| base tree pins (7 files) | PASS (KAT K1) |
| the two patches round-trip on the base tree | PASS, every patched-file pin reproduced (KAT K2a-K2n) |
| artifact: size 393,344 / sha256 `7dbb7e29...` / 70 params / vermagic / depends cfg80211 | PASS (KAT K3) |
| parameter set = the beaconfix3 68 + `ctx_create_band` + `vap_set_mac`, nothing else changed | PASS (KAT K4) |
| witness strings in the `.ko` (bench line, post-read, refusal, plan step name, the sibling's C2/2.4 lines) | PASS (KAT K5) |
| device-free selftest: this lane | **81 checks, 0 failures** (frame byte-equal to the T5 table, plan ordering, gates, address rules, post-read verdicts) |
| device-free selftest: the sibling 2.4 extension + ctx_create_band regression, compiled against the combined sources | **76 checks, 0 failures** |
| lane KAT | **39/39** |
| build | 0 warnings, 0 errors; a clean-tree rebuild reproduces the exact artifact |
| delta-0 provenance | the series snapshot rebuilds the sibling artifact `1bcf0758...` byte-exactly |

Reproduction (host-only):

```
sh opensource/docs/incoming/wifi-vapmac-fire/tools/build-vapmacfire.sh   # rebuild + re-pin
sh opensource/docs/incoming/wifi-vapmac-fire/tools/kat-vapmacfire.sh     # 39/39
```

All build products live under `/home/shibbityshwab/vapmacfire/` (never `/tmp`).

## 5. Honest limits (what this lane did NOT prove)

* No device contact, no fire: the artifact is verified on the host only. The
  frame is byte-equal to the committed decode and the gates are host-tested;
  the firmware behaviour is the Lead's fire to measure.
* The causal chain `0x0000 -> VAP identity -> RX classification -> delivery`
  is **[I]**. The fire's `g1 id13 > 0` (or a negative) is the discriminator.
* The new post-read path (region-2 VAP record) has never run on the box. If it
  reads `unreadable`, the box probe is the independent check; the post-read is
  evidence-only and never gates the start.
* The SMAC chain-A write is conditional on `u8[mctx+0x3E9] == 2`; a zero P3
  with `gate3e9 != 2` is the decoded conditional, not a defect (the next
  decode, if needed, is the 0x3E9 writer).
* The two build-env paths in the lab (`openwrt-lab-*`) are shared with other
  lanes and were observed to disappear/reappear while concurrent OpenWrt
  builds ran; the build script picks the first root that has both the kernel
  autoconf.h and the cross gcc, and pins the artifact for the env it used
  (upstream-target).
* Nothing here changes the vendor/stock firewall (the model remains [I]) - the
  fire's PASS is still defined against `g1 id13`/PD9/page golden, not against
  a host-side claim.

## 6. Files

| path | content |
| --- | --- |
| [README.md](README.md) | the lane overview, deliverables, reproduction, safety |
| [TABLES.md](TABLES.md) | the 36-B frame geometry, the firmware consumers, the driver step, the probe pack with address derivations, the pins, the dmesg contract, the unknowns |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | deploy, the load line (`vap_state_syn=1`), the ladder + C2 + hostapd, the expected dmesg, PASS (the 2.4 AP beacons, then `g1 id13 > 0`), the Rung 2/3 decision table, the probe pack, the verdict/abort rules |
| [patches/0000-beaconvar-series-snapshot.patch](patches/0000-beaconvar-series-snapshot.patch) | the committed wifi-beacon-variance series as a lane-local snapshot (22 hunks / 7 files) |
| [patches/0001-vapmacfire.patch](patches/0001-vapmacfire.patch) | this lane's delta (6 files: new builder, plan, step, parameter, status line) |
| [tools/build-vapmacfire.sh](tools/build-vapmacfire.sh) | reproducible host build from the firepack base + the two patches |
| [tools/kat-vapmacfire.sh](tools/kat-vapmacfire.sh) | the artifact KAT (39 checks) |
| [tools/vapmacfire_gates_selftest.c](tools/vapmacfire_gates_selftest.c) | the device-free gate test (81 checks) against the real sources |
| [tools/vapmac-probe.sh](tools/vapmac-probe.sh) | the box-side READ-ONLY P1/P2/P3 probe (busybox sh + `/root/hi5622-bar0read`) |
| evidence/ | pins, KAT/selftest output, the build log, the delta-0 reproduction, the mock probe run |

---

## 7. Turn 2 - the fix fire's CLASS C boot and the Rung 2/3 extension

### 7.1 The fix fire result [V\*]

The Lead fired the turn-1 artifact (`7dbb7e29...`, `ctx_create_band=1
vap_set_mac=1`). **The RX markers all passed**: `count=1 entry0=0` in the
`vap_start_g0 pre` line, the `vap_set_mac` line posted, G15c/G16/G17 pass, the
band-0 MAC arm `0x40108214 = 0xF`. **The VAP identity fix works.** The 2.4 GHz
AP did not beacon on that boot (host scan = 0), so the client could not
authenticate and the delivery measurement (`g1 id13`) was blocked. The boot is
**CLASS C** of the wifi-beacon-variance classifier: the per-link beacon state
exists, the MAC is armed, every host-side step completed, nothing is emitted.

### 7.2 What the next decode found

The vendor sends two more per-VAP config events our plan never did (committed
counts: `0x0069` n=7, `0x0073` n=4). This lane re-read both firmware workers
from the pinned image + the vendor emitters from the local module (addresses
only; no vendor byte is reproduced):

* **`0x0069 set_mode_event`** (worker CA `0x839B4`, body 4 B `{mode, band,
  cfg, pad}`): `body[0]` -> `mctx+0x0F` and the VAP-FSM argument of CA
  `0xD4048`; `body[1]` -> `mctx+0x11` and `bandobj+0x19B1`; `body[2]` ->
  `mctx+0x12`/`mctx+0x1D`; `body[3]` is never read. Mode > 4 (5 = HT, 6 = VHT,
  10 = HE - the SAME wireless-mode enum the key-0x0127 AP-config body carries
  at `[0x8E]`, which the ap_cfg worker itself feeds to the FSM at CA `0x84EE2`)
  runs the large VAP-start path (25 calls including the RF programme CA
  `0x40684`); modes 6/10 + band 0 also set `mctx+0x18D` bit 2.
* **`0x0073 vap_state_syn`** (worker CA `0x84920`, body 1 B `{state}`): stores
  `mctx+0x0E`; for a create type 2 (AP) **state 1 is the dedicated AP-up path**
  (`0x84A04`: optional `0x61E14` + the per-chip message CA `0xB1E60` with arg
  1); the type-1 (STA) branches state 4 -> band start CA `0x971D8` / state 7 ->
  `0x97008` are **not reachable from an AP context** - so the useful AP rung is
  **state 1**, with 4/7 kept as the stock's other observed states.
* **THE CLOBBER**: the key-0x0065 emitter sends `vap+0x0F` as `body[1]` (vendor
  CA `0x15AF88`) and the key-0x0069 emitter sends the same field as `body[0]`
  (vendor CA `0x15B040`); both workers pass it to the same FSM CA `0xD4048`,
  which stores it at `mctx+0x0F`. Our key-0x0065 has always sent `body[1] = 1`,
  so a mode posted before the VAP start is **overwritten by our own VAP start**
  - a `set_mode_event` rung alone would be inert. Hence the third knob:
  `vap_start_fsm_mode` (default 0 = the historic byte, byte-identical;
  1/5/6/10 = carry the wireless mode in the 0x0065 `body[1]`), which is what
  the stock does.

### 7.3 What the turn-2 artifact adds

| knob | values | posts |
| --- | --- | --- |
| `vap_state_syn` | 0 (default) / 1..7 | the 29-B key-0x0073 frame right after the identity step (`1` = the AP-up branch) |
| `set_mode_event` | 0 (default) / 1 (derive) / 5/6/10 (explicit) | the 32-B key-0x0069 frame with the wireless mode (derived from the beacon IEs: 255->10, 191->6, 45->5; no derivation -> refuse -ENOENT, never guess) |
| `vap_start_fsm_mode` | 0 (default) / 1 (derive) / 5/6/10 | the key-0x0065 `body[1]` FSM argument = the wireless mode (survives the VAP start) |

The plan with all on is 13 steps: `vap_add vap_set_mac vap_set_mode
vap_state_syn desc_table dfs_mode ap_chan ap_ssid ap_cfg bcn_interval
vap_start_g0 band_start ap_vap_start`. All three are fail-closed: an invalid
value or a missing prerequisite (beacon_static, or `vap_start_g0=1` for the
0x0065 knob) refuses the AP start **before any frame**; with the knobs at 0
the wire bytes are exactly the turn-1 build's. Both new post-reads
(`mctx+0x0E`/`0x0F`/`0x11`/`0x12`) are evidence-only.

The new frames are byte-compared against the committed decode in the lane
selftest (32 B / 29 B tables), and the new parameters are the only ones the
parameter-set check adds (KAT K4: the 68 base + `ctx_create_band` +
`vap_set_mac` + the three new knobs = 73).

### 7.4 Turn-2 pins (superseded by section 8.4's turn-3 pins)

| item | value |
| --- | --- |
| installed module | **402,872 B sha256 `6d39436f483154ebd08c16252b14cb4b24964df53d2715fca409086e6a395828`** |
| params | **73** |
| patches | `0001-vapmacfire.patch` 1754 lines sha256 `50a28b5c463fdf84196a9f5b591ccc70cd210d9f58856872b96cf268d540086f` (10 files); delta 0 unchanged (`f1fbf86f...`) |
| KAT | 46/46 (K2 17 patch round-trips, K3 artifact pins, K4 exactly five new parameters, K5 eleven witness strings, K6 both selftests) |
| device-free selftests | this lane **148/148** (was 81); the sibling regression **76/76** |
| build | 0 warnings / 0 errors; a clean-tree rebuild reproduces the artifact |

The Rung 2/3 fire ladder is in [FIRE-RECIPE.md](FIRE-RECIPE.md) H3 (one
variable per fresh boot; the Lead's next fire is `vap_state_syn=1`; the PASS is
the 2.4 AP beacons on the host scan, then the same boot's auth stimulus and
`g1 id13`).

### 7.5 Honest limits (turn 2)

* No device contact: the two new frames and the 0x0065 byte are host-verified
  only. The fire decides.
* The mode value the stock sends in `0x0069` is the wireless-mode enum at
  `vap+0x0F`; the bench's open-ax 2.4 config should derive 10 (HE). The rung
  ladder covers the alternatives (5/6/10, and the derive-vs-explicit split).
* The clobber analysis is instruction-level [V] from the pinned image and the
  vendor emitters; its consequence (a pre-0x0065 mode being overwritten) is
  [I] until a `vap_set_mode post: mode landed` line and a `vap_start_g0`
  post-read are seen in one boot.
* The state-4/7 rungs are expected to be weaker for an AP (the type-1 branches
  are not reachable); they are kept because the stock sends them and the
  in-boot per-chip message still fires.

---

## 8. Turn 3 - the TX-side vendor diffs: the per-channel calibration sync and the channel-FIRST order

### 8.1 Why these two

The fix fire's RX markers all pass (section 7.1) and the arm is `0x402... 0xF`,
yet the 2.4 AP does not beacon - CLASS C. The emission is the only remaining
gate. Two `../wifi-vendor-cmds` differences sit on the TX side:

1. **`g0 id1 key 0x07E8 chan_tx_cali_sync`** (worker CA `0x429B0`, 1-byte body =
   the band; the stock sends it **per channel**, n=17 in the 104 s capture,
   from `hmac_chan_start_bss` / channel switch / DFS). Our plan never sent it.
   Re-read from the pinned worker for this lane: CA `0x429B0` resolves the band
   object via CA `0xBCDC4(ctx[0])` (a NULL only logs and returns 100 - no
   fault), then stores `body[0]` at **`bandobj+0x1D`** (the TX-calibration band
   selector). Posting it once after the channel step is the missing per-boot
   calibration sync.
2. **The ORDER diff**: the stock's `start_ap` posts `0x0124` (channel) FIRST,
   before SSID/auth/AP config/start_vap; our plan posted `ap_chan` after
   `desc_table`/`dfs_mode`. The stock order may be what the calibration and
   the emission path expect.

### 8.2 What the turn-3 artifact adds

| knob | values | posts |
| --- | --- | --- |
| `chan_tx_cali` | 0 (default) / 1 | the 29-B key-0x07E8 frame (body = the AP band) once, immediately after the key-0x0124 channel step |
| `plan_chan_first` | 0 (default) / 1 | hoists the channel step (with its cali companion) to directly after the VAP create/identity steps - the stock's FIRST `start_ap` message |

Both are fail-closed (invalid value, or `plan_chan_first`/`chan_tx_cali`
without `beacon_static=1`, refuses the AP start **before any frame**), and with
both at 0 the wire bytes are exactly the turn-2 artifact's. The channel step
was extracted into one helper so the hoisted and default positions cannot
double-post. The plan with `chan_tx_cali=1` is 12 steps: `vap_add vap_set_mac
desc_table dfs_mode ap_chan chan_tx_cali ap_ssid ap_cfg bcn_interval
vap_start_g0 band_start ap_vap_start`; with `plan_chan_first=1` the channel and
its cali step move to positions 3-4 (after `vap_set_mac`).

### 8.3 What was verified

* the 0x07E8 frame is byte-equal to the decode (29-B table in the lane
  selftest) and its plan/parameter rules are fail-closed;
* the plan order checks cover both orders (hoisted and default) and the
  interaction with the Rung 2/3 steps;
* KAT **50/50** (the two new parameters are the only parameter-set additions:
  the 68 base + 7 lane knobs = 75); this lane's gate test **177/177**; the
  sibling 2.4 + ctx_create_band regression **76/76**;
* the clean-tree build reproduces the pinned artifact exactly.

### 8.4 Turn-3 pins (supersede section 7.4's)

| item | value |
| --- | --- |
| installed module | **407,112 B sha256 `e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124`** |
| params | **75** |
| patches | `0001-vapmacfire.patch` 2441 lines sha256 `983434ede550ba937b5b2821128920a016489b2bd0a1450d1248ef06504e6f57` (12 files); delta 0 unchanged |
| KAT / gates | 50/50; 177/177 + 76/76 |
| build | 0 warnings / 0 errors; a clean-tree rebuild reproduces the artifact |

The fire ladder is in [FIRE-RECIPE.md](FIRE-RECIPE.md) H3: ladder A is
single-variable (`chan_tx_cali=1`, then `plan_chan_first=1`, then
`vap_start_fsm_mode=1`, ...), ladder B the combinations. PASS per rung = the
host observer scan sees `cudy-ap-test-he`; then the auth stimulus and
`g1 id13`.

### 8.5 Honest limits (turn 3)

* No device contact: the 0x07E8 frame and the hoisted order are host-verified
  only. The fire decides.
* `plan_chan_first=1` deliberately reverses the desc_table/dfs_mode-before-
  channel rationale (those two are 5G-only extras); for a 2.4 start they are
  inert, but the minimal variant (`desc_table=0 dfs_mode=0`) is the fallback if
  the hoisted boot produces a channel-activation or G8 refusal.
* Whether the per-boot calibration sync is what the emission path needs is [I]
  until a `chan_tx_cali post: ... bandobj[0x1D]=<band> (landed)` line and a
  beacon are seen in one boot.
