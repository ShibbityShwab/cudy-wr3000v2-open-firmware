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

---

## 9. Turn 4 - the post-beacon decode: did the key-0x0000 MAC land, and why does RX fault?

**The bench datum [V\*]:** with the turn-3 module + `chan_tx_cali=1` the 2.4 AP
beacons (host scan sees `cudy-ap-test-he`) and **48 client frames arrive**
(P24 `0x30303030` vs 11 before). The firmware then faults while processing the
frames: mask `0x04000010`, `g1 id13 = 0`. The Lead's `vap_set_mac post:` line
reported `fw_mac=06:05:04:03:02:01`, `ctx494=0x00000000`, `gate3e9=0`,
`smac band0 idx0=0x00000200/0x00000000`, `band1=0x00000605/0x00000000`.

### 9.1 The key-0x0000 message DID land - the readback line is misleading

Re-derived from the pinned firmware for this turn:

* the key-0x0069/0x0000 worker **CA 0x840B4** is exactly as decoded: it
  copies `body[0..5]` into `[ctx+0x190]+0..5` (`0x840C2-0x840DC`), then either
  the `[ctx+0x3E9]==2` per-chip path (`0x840E6-0x84168`) or the chain-A path
  **CA 0xBD038(helper=[ctx+0x4AC], body)** (`0x8416A-0x8416E`) plus, for a
  create type 2, **CA 0xBC830(helper, body)** (`0x84172-0x8417C`).
* the chain-A writer **CA 0xBD038** encodes the body MAC as:
  `[chain + idx*0x80 + 0xEC] = rev16(u16(body[0..1]))` and
  `[chain + idx*0x80 + 0xF0] = rev16(u16(body[2..3]))<<16 | body[4]<<8 | body[5]`.
  For the posted body `02:00:68:69:35:01` that is `+0xEC = 0x00000200` and
  `+0xF0 = 0x68693501`.
* **the Lead's line shows band0 `+0xEC = 0x00000200`** - exactly the firmware's
  encoding of our posted MAC. The worker therefore ran and consumed our body;
  the frame geometry, routing and dispatch are correct.
* `ctx494 = 0` and `gate3e9 = 0` are **expected** at the set_mac post-read:
  `ctx+0x494` is only written later by the key-0x0065 VAP start (CA 0xBD114,
  worker 0x4640E), and `gate3e9 == 2` is the *conditional* SMAC per-chip branch,
  not a success flag.
* the two chain words our probe used to read were `+0xEC` and `+0xF4`; the
  second word is at **`+0xF0`** (`+0xF4` belongs to the *other* writer CA
  0xBC830, which the type-2 second call only writes when its helper guard
  passes - so a 0 at `+0xF4` is not evidence of anything). The probe now reads
  `+0xEC/+0xF0/+0xF4` for both bands (P3b), so the landing can be re-checked.

**Vendor-vs-ours comparison (no difference in the message).** The vendor's own
`hmac_config_send_event` builds the config-event header as: group 0, id 1,
`hdr[1] = (vap[2]<<4)|1` (dst nibble = the vap's byte 2), `hdr[2] = vap[1]`,
**`hdr[3] = vap[0]`** (the VAP/module selector), then the 8-byte token, key at
payload+8 (= wire +20), length at +10 (= wire +22), body at +12 (= wire +24) -
**byte-for-byte the layout we post** (vendor CA 0x57090/0x5717C; the
`hmac_config_set_mac_addr` caller CA 0x735AC passes key 0, len 8, data and
additionally requires the host-side `vap+0x18C != 0` state byte, a host struct
flag, not a wire field). So the lead's candidate (a) (different group/hdr[3])
is **refuted**: there is no vendor routing difference to fix.

**Where the factory MAC `06:05:04:03:02:01` comes from [V].** The VAP-create
worker CA 0x449E4 binds the band object, then at CA **0x44BCA** copies the new
VAP's MAC from **`bandobj+0x1E..0x23`** into `[ctx+0x190]+0..5`, adding the
created module index to byte 5 at CA 0x44BF0-0x44BF6. The band object's MAC
field is the *identity source of truth*; the key-0x0000 worker does **not**
update it. `06:05:04:03:02:01` is the same address the stock AP advertised in
earlier lanes (`../wifi-assoc-e2e`: "AP BSSID 06:05:04:03:02:01") - the unit's
factory/stock MAC, i.e. the band-object value.

**Why the record *readback* can still show the factory MAC.** The worker's
program order stores the record MAC (0x840C2) **before** the chain-A write
(0x8416A), so a coherent read at that point must show our MAC. The chain-A
registers are device MMIO (always fresh); the VAP record lives in **PKTRAM
(device CA 0x0101xxxx)**, which the firmware caches - and the firmware's own
crash path explicitly **flushes caches over CA 0x01000000..0x01060000 before
publishing values to the host** (`../wifi-rom-flow` sec 2.3, CA 0xC2EE4). A
host readback of a just-written PKTRAM field can therefore be stale until the
firmware evicts/flushes. Two further facts fit: `ctx494` (a firmware-RAM field,
written by the *later* 0x0065) is 0, and the record read was taken ~10 ms
after the post.

**Decisive checks for the Lead (no rebuild needed):** (1) the **beacon BSSID**
from the host scan - the firmware built the beacon from its own (possibly
cached) record; if the BSSID is `02:00:68:69:35:01`, the write landed and the
readback was stale; if it is `06:05:04:03:02:01`, the record really reverted;
(2) re-read the record with the box probe **after** the AP start (P1) - a
settled read; (3) read the full chain pair with the updated probe (P3b): a
band0 `+0xF0 = 0x68693501` is the second half of our MAC.

### 9.2 The RX failure: an UNDEF, and the crash frame is the decisive datum

Mask `0x04000010` decomposes per the firmware's own vector bitmap
(`../wifi-rom-flow` sec 2.3: the crash path ORs `1<<vector`; vector 1 data
abort, 2 prefetch, 3 svc, 4 undef): **bit 4 = undef** plus the marker bit 26.
An undef means the firmware executed an invalid address - the classic
NULL/bad function-pointer or corrupted-return signature, not a plain bad data
access. The firmware's crash path stages a host-visible record (read-only):

| object | CA | host phys (region 0 alias) | meaning |
| --- | --- | --- | --- |
| vector mask | 0x400008 | 0x40040008 | `0x04000010` = undef + marker |
| context frame | 0x40000C..0x40004C (17 words) | 0x4004000C..0x4004004C | r0..r12, sp, lr, **lr_exc** (word 15), spsr (word 16) |

The fault PC is `lr_exc - 8` (the undef thunk subtracts 8, per
`../wifi-fw-ready-gate` sec 10). The lane's box probe now prints all 17 words
and the candidate PC (P8). **That single read identifies the faulting site** -
without it the fault is a guess.

What can already be said about the RX path [V]: the frame-processing code in
the 0xB8000-0xBA800 region does NULL-check its indirect calls
(`cbz r3` before every `blx r3` at CA 0xB81EC/0xB820C/0xB8256), so a plain
unchecked call in that region is unlikely; an undef there would more likely be
a corrupted pointer/return (queue or buffer state) or a call through a
*structure field* that our host-side bring-up left zero. The bench image has
faulted in this class on arriving frames since the F1 line began ("the receive
path faults the device on arriving frames, mask 0x04000010 class" -
`../wifi-re-report` TABLES T46.2) - so this is the pre-existing RX ceiling, now
unmasked because the beacon finally solicits client traffic.

### 9.3 The one-boot fire (existing artifact `e63ebb62...`, no rebuild)

The per-VAP **mode/state phase** is already built into the fired artifact
(`set_mode_event`, `vap_start_fsm_mode`, `vap_state_syn`) but has never been
fired. Hypothesis: the RX path's per-VAP lookup/state depends on the FSM
mode/state that our plan leaves at the key-0x0065's legacy byte 1 (or unset),
so its structure/table entry is not the one the vendor's flow prepares. The
fire adds the whole vendor mode+state phase as ONE rung (it is one vendor
semantic step, all knobs are fail-closed and wire-identical when 0):

```
<turn-3 line> + set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1
```

and captures, in the same boot: the host scan **BSSID**, the box probe (P1/P3b/
P7/P8), and the dmesg. PASS for this rung = no `0x04000010` fault after the
auth stimulus and `g1 id13 > 0`; a fault with the crash frame captured is
still a full datum (the PC names the site).

If the fault persists with the mode/state phase, the next decode is driven by
the crash PC, not by more H2D guesses.

### 9.4 Honest limits (turn 4)

* No device contact: all of 9.1/9.2 is static decode plus the Lead's single
  fire line. The beacon-BSSID check and the crash frame are the two datum the
  bench must add; both are read-only.
* The readback-staleness explanation is [I] (it fits every value: fresh MMIO
  vs cached PKTRAM); it is refuted if the beacon BSSID / a late P1 read show
  the factory MAC.
* The undef root cause is [U] until `lr_exc-8` is read; the mode/state rung is
  a reasoned candidate (the vendor sends both messages in its VAP-add path;
  our ladder never did), not a proven fix.
