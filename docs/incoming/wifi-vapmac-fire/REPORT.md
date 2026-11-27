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

## 4. Build and verification (host-only)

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
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | deploy, the clean load line, the ladder + C2 + hostapd, the expected dmesg, PASS (`g1 id13 > 0` + `count=1 entry0=0`), the probe pack, the verdict/abort rules |
| [patches/0000-beaconvar-series-snapshot.patch](patches/0000-beaconvar-series-snapshot.patch) | the committed wifi-beacon-variance series as a lane-local snapshot (22 hunks / 7 files) |
| [patches/0001-vapmacfire.patch](patches/0001-vapmacfire.patch) | this lane's delta (6 files: new builder, plan, step, parameter, status line) |
| [tools/build-vapmacfire.sh](tools/build-vapmacfire.sh) | reproducible host build from the firepack base + the two patches |
| [tools/kat-vapmacfire.sh](tools/kat-vapmacfire.sh) | the artifact KAT (39 checks) |
| [tools/vapmacfire_gates_selftest.c](tools/vapmacfire_gates_selftest.c) | the device-free gate test (81 checks) against the real sources |
| [tools/vapmac-probe.sh](tools/vapmac-probe.sh) | the box-side READ-ONLY P1/P2/P3 probe (busybox sh + `/root/hi5622-bar0read`) |
| evidence/ | pins, KAT/selftest output, the build log, the delta-0 reproduction, the mock probe run |
