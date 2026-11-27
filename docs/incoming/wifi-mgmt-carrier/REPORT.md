# REPORT - the corrected AP management-TX carrier on the current module tree, and what it takes for hostapd's auth/assoc to complete

**Lane:** wifi-mgmt-carrier, 2026-11-29. **HOST-ONLY**:
this lane did not contact the router. It builds, pins, tests and writes the
fire recipe; the Lead fires with a human at the bench.

---

## 0. The answer

The device-facing management-TX message is the **raw HCC group 0 / id 6
control message** (12-byte HCC header + a 48-byte device TX-control block +
the 802.11 frame **inline**), and the completion is the vendor DMAC->HMAC
config-syn event `0x01F3` - not the WAL cfg-event TLV `0x01F2` (which is the
host-internal WAL->HMAC request). This lane **verified host-side that the
corrected carrier is already integrated in the current module tree**: the
pinned base (`firepack beaconfix3` + the two `wifi-vapmac-fire` deltas)
rebuilds the F1-closed artifact **`e63ebb62...444124` (407,112 B, 77 params)**
byte-exactly on this host, and the tree's `hi5622_mgmt_logic.{c,h}` are
byte-identical to the correction lane's builder (`bc30bea1...` /
`05e7efc9...`). The port therefore needed no new carrier code. What was still
missing for the AP to **answer a client's auth/assoc request** was host-side,
and this lane fixes it in 9 files / 26 hunks:

1. **the `.mgmt_tx` op refused a channel-less request** (`-EINVAL`) though
   cfg80211 passes the channel as NULL when absent and expects the driver to
   use the current one (`net/wireless/nl80211.c` `nl80211_tx_mgmt`, 6.18.60:
   *"otherwise pass NULL to the driver. The latter will use the current
   one"*), and the g0 id6 carrier has **no channel field** at all - an auth
   response could be refused before any post;
2. the mgmt RX decode was a **hard vendor-code cross-check**: the M1 fire
   (2026-11-29) showed g1 id13 frames arriving on the transport with **no**
   `cfg80211_rx_mgmt` delivery, while the handler is demonstrably present in
   the F1 artifact (this lane proves that on the artifact) - a lenient
   **transport-length decode** now backs the strict one, with counters and a
   raw diagnostic dump;
3. the dst/band pair is now built from **one value** because the H2D
   validator requires `hdr[9] == hdr[1] >> 4` - setting "band" independently
   would have been refused by our own post gate (`H2D_EDST`);
4. the completion policy is explicit: the cfg80211 TX status is the **post
   consumption** (a real local fact), the `0x01F3` event is **observed and
   counted only** (its body layout is `[U]`), and `cfg80211_status` now
   prints all mgmt counters for the fire readout.

Result: single-lane artifact **411,568 B sha256 `cba8b73c...96dbf`**, **76
params** (the F1-closed 75 + the new `mgmt_filter` knob, default 0), 0 build warnings, **gates 174/174**, **KAT
34/34**. **Combined with the sibling `wifi-rx-payload2` lane's g1 id13 parse**
(its patch is file-disjoint from this lane's and applies cleanly), the fire
artifact is **415,996 B sha256 `2d7287df...a2fd3`, 77 params** (75 +
`mgmt_filter` + `rx_parse`), build 0 warnings / **no patch conflicts**, gates **174/174 +
68/68**, combined KAT **36/36**. The two-rung fire in
[FIRE-RECIPE.md](FIRE-RECIPE.md) uses the combined module with
**`mgmt_tx=1 mgmt_rx=0 rx_parse=2`** (this lane's carrier for the response;
the sibling parse as the only RX delivery path, so no double delivery):
R1 = the client's frame decoded and delivered to `cfg80211_rx_mgmt` **and**
our auth response posted through the corrected carrier (hostapd
`IEEE 802.11: authenticated`), R2 = R1 + `sta_ops=1` (hostapd
`AP-STA-CONNECTED`, client completes association).

**Turn-2 (bench, after the probe-scale PASS):** the corrected carrier's rung
proved the probe exchange at scale (4x D2H g1 id13 probe requests -> hostapd ->
4x probe responses transmitted, zero faults) but the client's **auth frames
were never delivered** - broadcast probes pass, unicast auth to the AP MAC is
filtered. This lane decoded the missing host step and implements it: the
vendor's cfg80211 management-frame registration lands in the device as a
**group-0 / id-1 config event, key `0x02EA`, 4-byte body = a u16
management-subtype pass bitmap** (`hmac_config_set_mgmt_frame_filters`
@`0x57B8C` -> `hmac_config_send_event` -> `hcc_msg_tx`; firmware worker CA
`0x49E54` ORs it into the VAP object `+0x188`; the host-list enqueue CA
`0x918EC` tests `(filter >> subtype) & 1`). Our driver never sent it, and the
vendor's own `.mgmt_frame_register` op is a log-only stub (the filter was set
by a private ioctl), which is why the sibling-gpl T2 scan did not see a
"SET_RX_FILTER" message. New in this revision: `.update_mgmt_frame_registrations`
(the 6.18 callback) translates the cfg80211 bitmap into that frame behind the
new **`mgmt_filter`** knob (default 0 = H2D-inert). Artifact now
**411,568 B / `cba8b73c...` / 76 params** (single-lane) and **415,996 B /
`2d7287df...` / 77 params** (combined).

---

## 1. The starting point (verified, not assumed)

### 1.1 What the current tree is

The current module source base is the `wifi-vapmac-fire` build tree
(`/home/shibbityshwab/vapmacfire/`, artifact `e63ebb62`, 77 params, the
F1-closed line). It is reproducible from the shared firepack mirror:

```
firepack/_basetrees/beaconfix3-build
  + opensource/docs/incoming/wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch
  + opensource/docs/incoming/wifi-vapmac-fire/patches/0001-vapmacfire.patch
  == /home/shibbityshwab/vapmacfire/build/tree   (byte-identical, source-only)
  -> builds the stripped artifact e63ebb62...444124 / 407,112 B / 77 params
```

This lane rebuilds that baseline in `/home/shibbityshwab/mgmtcarrier/` and
hits the pin exactly (`evidence/build-identity.txt`, `evidence/baseline.ko`).
The rebuild is also the base gate of `tools/build-mgmtcarrier.sh`.

### 1.2 The corrected carrier is already in that base

* `hi5622_mgmt_logic.c` contains `himg_build_hcc_mgmt_tx()` - the g0 id6
  builder - and `hi5622_mgmt_logic.h` section 1b documents the byte map; both
  files are **byte-identical** to `../wifi-sibling-gpl/src/` (the correction's
  portable builder, host-tested 41/41 there).
* `hi5622_mgmt.c` builds the corrected `himg_tx_params` (inline `frame`,
  `frame_len`, `cookie`, `user_id`, `vap_id`, `hdr2`) and posts through
  `hi5622_frame_post()`; `hi5622_vapscan_provider.c`'s `vapscan_mgmt_tx()`
  calls `himg_build_hcc_mgmt_tx()`.
* `hcc.c`'s `hi5622_hcc_deliver()` calls `hi5622_mgmt_deliver()` for every
  D2H frame on **both** receive paths (the HCC service path and the direct
  DR reader `d2h.c`), so the RX hook exists where the F1 fire's frames
  arrived.
* The artifact `e63ebb62` itself defines `hi5622_mgmt_deliver` /
  `himg_parse_rx_mgmt` and imports `cfg80211_rx_mgmt_ext` (KAT checks on the
  baseline copy `evidence/baseline.ko`).

**Clock note:** the host file-system clock is skewed (mtimes show year 2569);
only the **repo-ledger dates** are meaningful, and the newest dated evidence
is the F1 closure (`2026-11-29 02:20`) plus the M1 fire of the same day. This
lane is dated 2026-11-29 per that clock.

### 1.3 The M1 fire and what it actually proves

`build/evidence-bench-gates/2026-11-29-m1-fire.txt` (host evidence, gitignored):
the F1-closed line + `mgmt_rx=1` + the slot zero, AP-ENABLED and beaconing,
**17 frames arrived**, zero faults, page golden - **but no
`cfg80211_rx_mgmt` line**. Its written hypothesis was that the M1 handler is
not in the beaconfix3-based module. That hypothesis is **refuted host-side**:
`e63ebb62` defines the handler and imports `cfg80211_rx_mgmt_ext` (section
1.2). The observation therefore has to be a **decode refusal** (the strict
decoder drops the frame silently, counting `rx_malformed` only), which is
exactly the failure mode this lane designs against: a structurally valid
id-13 frame that no line explains.

---

## 2. The lane's delta (9 files, 26 hunks)

Patch: [patches/0001-mgmt-carrier-association.patch](patches/0001-mgmt-carrier-association.patch)
(sha256 `1a7d4a4d15bc...b7011cb`). Nothing else in the tree changes; the
artifact keeps 77 params.

### 2.1 `hi5622_mgmt.c` - the `.mgmt_tx` op

* **Channel is optional** (the association blocker): the previous code did
  `if (!params->chan) return -EINVAL;`. The 6.18 cfg80211 handler explicitly
  allows a missing `NL80211_ATTR_WIPHY_FREQ` and expects the driver to use the
  current channel; hostapd's AP-mode send path can therefore arrive with
  `params->chan == NULL`. The g0 id6 carrier contains **no channel field**, so
  a missing channel is not a reason to refuse. The op now uses
  `params->chan`, else the AP channel from
  `wdev->links[].ap.chandef` (Linux 6.18 per-link layout), else 0 (logged).
* **dst/band from one value**: `hdr[1]`'s high nibble *is* the HCC dst nibble
  (`hcc_msg_tx` derives `hdr[9] = hdr[1] >> 4`), and our own post validator
  refuses a mismatch (`H2D_EDST`). The op now sets `p.band = p.dst`.
* **post-success line**: `cfg80211: mgmt TX posted (subtype ..., len, ch,
  cookie, user ..., corrected g0 id6 carrier)` - the fire's TX marker, plus
  the existing `frame post 'mgmt_tx': g0 id6 ...` line from the gate.
* **lenient RX delivery**: strict decode first; on a plausible id-13 frame
  that the strict decode refuses, `himg_parse_rx_mgmt_relaxed()` decodes from
  the transport length, `rx_relaxed++` and one ratelimited line report it; if
  both refuse, `rx_malformed++` and a ratelimited raw dump (HCC header +
  RX-info prefix) makes the next fire diagnosable. **At the compiled default
  (`mgmt_rx=0`) the legacy count-only, silent path is unchanged.**
* **frequency fallback**: when the RX-info channel byte is unknown (lenient
  path), the AP operating channel from the wdev is used; the cfg80211 freq is
  informational for an AP.
* **completion observer**: when `mgmt_tx=1` and a D2H g1 id3 config-syn event
  carries `syn_id == 0x01F3` at payload+8, counter `tx_status_0x1f3++` and a
  ratelimited log of the raw body prefix. **Never** used for the cfg80211
  status.

### 2.2 `hi5622_mgmt_logic.{c,h}` - the lenient RX decode

New portable function `himg_parse_rx_mgmt_relaxed()`:
same transport checks as the strict decoder (tag `0x5a5a`, declared total ==
node length, total > 60, frame length bounds 24..1612, management FC, full
frame inside the staged bytes), but the frame length comes from the HCC total
(wire total - 60) and an out-of-band channel byte yields channel/freq 0
instead of a refusal. It reports the RX-info length field as seen so the log
can pin the real offsets. The strict decoder is **untouched** (its 41/41
sibling test contract stays valid); the lenient one is the documented
`mgmt_rx=1` hedge.

### 2.3 `hi5622_mgmt.h`, `hi5622_frames_api.h`, `hi5622_vapscan_provider.c`,
`h2d_frames.h`, `hi5622_cfg80211.c`

* the contract docs now state the corrected carrier (g0 id6, inline frame),
  the completion policy and the lenient RX rule;
* `hi5622_mgmt_status()` is added and printed from `cfg80211_status`
  (one sysfs read for the fire readout, section T5 of TABLES);
* `H2D_WAL_CMD_MGMT_TX` (0x01F2) stays in the WAL allowlist **unchanged** but
  is marked deprecated (no builder posts it; removing an allowlist row would
  change a gate for no benefit).

### 2.4 Default inertness (the mission constraint)

* `mgmt_tx=0` (compiled default): `.mgmt_tx` still returns `-EOPNOTSUPP`
  before any buffer/frame work; **no new H2D frame exists in any plan**;
* `mgmt_rx=0` (compiled default): the legacy count-only path is preserved
  exactly (strict decode only, silent, same counter);
* no new module parameter (75, unchanged), no gate reordering, no WAL/allowlist
  change;
* the only default-visible difference is one extra `mgmt:` line in
  `cfg80211_status` (zeros) - telemetry, not a gate.

---

## 3. The completion policy (why the status is the post, not 0x01F3)

The vendor pairs the DMAC->HMAC config-syn id `0x01F3` with
`hmac_mgmt_tx_event_status`, whose handler logs `u32` / `u8` / `u16` from the
body and re-posts the host-internal g2 id13 relay. On this transport the
config-syn family is D2H HCC **g1 id3** with a `u16 syn_id` at payload+0x08;
the **body layout after the syn_id is not pinned** (the body/envelope split
is `[U]`), and a guessed status offset would be worse than none: it could
tell hostapd a frame failed when it went out (or vice versa). The correction
explicitly leaves the completion undecoded and notes hostapd does not need the
device status to continue. This lane therefore:

* reports `cfg80211_mgmt_tx_status(ack = post consumed)` - the coalesced H2D
  announce was consumed by the device, a real local fact recorded by the
  fail-closed gate;
* observes `0x01F3` (counter + raw log) so the next lane has the bytes;
* the **data-path TX completion is not a candidate**: management frames are
  not placed on the data TXQ by this carrier (the frame travels inside the
  g0 id6 control message and the post has no descriptor in the MAC completion
  ring - the same reason mgmt RX arrives as g1 id13 events, not as ring
  completions; `wifi-sibling-gpl/REPORT.md` sec 6 H1);
* documents what a real per-frame status would need: the device frame/cookie
  id is not currently carried back (our carrier echoes only the 4-bit cookie
  nibble), so the decode must land before the wiring is useful.

---

## 3b. The management-frame registration filter (the turn-2 bench gate)

### 3b.1 The bench signature

The carrier rung (probe exchange) PASSED: 4x D2H g1 id13 probe requests were
delivered (`mgmt RX delivered subtype 0x04 len 315`), hostapd answered with 4x
probe responses (`mgmt TX posted subtype 0x05 len 192`) and 1x `0x0c`, zero
faults. But the hostapd log then showed `send auth to 02:00:68:69:35:01
(try 1/3..3/3)` / `authentication timed out`, and the box's g1 id13 count
stayed at 4 (probes only, no `subtype 0x0b`): the **unicast pre-association
management frames are filtered at the firmware/MAC RX** while the broadcast
probes pass. hostapd's registration of auth/assoc was in place on the host
side, but the driver never translated it into a device filter.

### 3b.2 The decode (vendor host -> device -> firmware consumer) [V]

| step | evidence |
| --- | --- |
| vendor host registration sender | `hmac_config_set_mgmt_frame_filters` @`0x57B8C`: ORs the requested bitmap into the VAP object `+0x180`, then `hmac_config_send_event(vap, key=0x02EA, len=4, body)` -> `hcc_msg_tx` (a real device H2D frame) |
| WAL/ioctl path | `wal_cfg80211_set_mgmt_frame_filter` @`0x128040` sends WAL request cmd `0x02EA`/4 B; reached from the private `wal_ioctl_set_mgmt_frame_filters` @`0x108624`. The vendor's cfg80211 `.mgmt_frame_register` (`wal_cfg80211_mgmt_frame_register` @`0x104634`) is a **log-only stub** - this is why the filter is not visible on the standard cfg80211 path and why the earlier sibling-gpl T2 "no SET_RX_FILTER message" scan missed it |
| device message | **HCC g0 / id 1 config event, key `0x02EA`, 4-byte body** (the established g0 id1 shape: 12-byte HCC header + 8-byte token + key u16 + len u16 + body + 4-byte tail = 32 B) |
| firmware worker | key `0x02EA` Table A (CA `0x10C23C`, committed `wifi-datapath/tables/firmware-config-keys.md` row 60) -> CA `0x49E54`: `ldr r3,[body]; ldrh r2,[vap+0x188]; orrs; strh` - ORs the body u32 into the VAP object `+0x188` |
| firmware consumer | CA `0x918EC` inside the host-list enqueue routine (CA `0x914CC`, called from the RX delivery entry `0xBA092`, PD11 T2): for management frames it computes `subtype = fc0 >> 4`, `bit = (u16[vap+0x188] >> subtype) & 1` and marks `rxinfo[5]` bit5 when set |

The bitmap convention is therefore **bit N = 802.11 management subtype N,
set = the host wants that subtype** - which is exactly cfg80211's own
convention: `cfg80211_mgmt_registrations_update()` (net/wireless/mlme.c) builds
`mask = BIT(frame_type >> 4)` per registration and hands the union to the
driver as `upd.global_stypes` / `upd.interface_stypes`.

### 3b.3 What this lane implements

* `cfg80211_ops.update_mgmt_frame_registrations` (Linux 6.18 callback;
  `hi5622_mgmt_op_update_regs`) - computes `(u16)(global_stypes |
  interface_stypes)`, dedupes against the last accepted bitmap (one post per
  actual change, never a wasted frame budget unit) and posts the 32-byte
  g0 id1 key `0x02EA` frame through the same fail-closed `hi5622_frame_post()`
  gate as every other provider frame;
* the portable builder `himg_build_mgmt_filter()` (wire asserted byte-for-byte
  in the gates) and the new **`mgmt_filter`** param (0 = compiled default, no
  device write; 1 = enabled). A refused post leaves the cache unset so the
  next registration change retries;
* counters + a `cfg80211: mgmt RX filter programmed (g0 id1 key 0x02EA bitmap
  0x%04x ...)` marker in dmesg and in `cfg80211_status` (`filter=`,
  `filter_posts=`, `filter_errors=`, `filter_bitmap=`).

### 3b.4 Honest residuals

* **Additive filter:** the firmware worker ORs the bitmap and never clears it;
  an un-registration cannot be un-done (documented limit, harmless for AP use).
* **The probe paradox:** probes were delivered on the bench with filter 0, so
  the filter bit is either not the only host-delivery gate for those frames or
  another default path exists. The fire decides whether programming the bitmap
  unblocks unicast auth. If it does not, the next suspects are (i) the MAC RX
  address filter (the vendor's `mac_res_*` MAC-resource bitmap manager,
  `mac_res_set_mac_bitmap` @`0x30070`; no decoded device-message caller yet)
  and (ii) the per-user lookup for pre-association unicast frames.
* **No firmware patch is needed for this mechanism** - it is a host message
  the firmware already implements (contra the alternative outcome the Lead
  asked about).

---

## 3c. The unicast-auth drop: the decode of the remaining door (turn-3)

The turn-2 filter fire proved the 0x02EA programming lands and includes the auth
bit (`0x1c15 -> 0x3c15`) - and the client's auth still times out with no D2H
`subtype 0x0b`, only the 48-byte probe requests (subtype 0x04). So the subtype
filter is not the unicast gate (consistent: its firmware consumer CA `0x918EC`
sits inside the host-delivery enqueue only). This turn decoded the remaining
candidates the Lead named (full evidence: `evidence/AUTH-RX-DECODE.txt`):

* **(a) `mac_res_set_mac_bitmap` @`0x30070` is host-side bookkeeping - a
  negative.** The function sets/clears one bit of a 64-bit MAC-resource
  allocation table (`.LANCHOR0`), surrounded by `mac_res_alloc_hmac_dev` /
  `mac_res_free_dev` / `mac_res_set_hw_addr` (6-byte copy into a global).
  There is **no direct BL caller** in the module's executable sections (only
  indirect ops-table pointers at file offsets `0x25AE90`, `0x26AE88`,
  `0x2ACA68`) and no `hcc_msg_alloc`/`hmac_config_send_event`/`hcc_msg_tx`
  anywhere in it: it is not a device-message path.
* **(d) the AP MAC IS in the firmware's expected-address list - already.**
  The key-0x0000 worker CA `0x840B4` writes the 6-byte MAC to `[vap+0x190]`
  (live P1 match) and, when `[vap+0x3E9] == 2` (the SMAC chain-A branch
  enable - live A2 read = 2), builds the chain record and calls the chain-A
  encoder CA `0xBD038` -> the SMAC chain-A words (live P3b: band0
  `0x403FA0F0` = the `02:00:68:69:35:01` encoding `0x68693501`). The
  key-0x0065 VAP-start body carries no MAC (vendor sender @`0x15AFDC`: 12-byte
  body `{arg, vap[15], vap[17], vap[18], u32[vap+0x414], 0}`), so there is no
  second address message to add. **The missing-message-chain hypothesis for
  the address is closed.**
* **(b) the pre-association per-user lookup is not on this path.** The RX
  delivery entry CA `0xBA07E` resolves only the VAP object (`0xFE578(0,
  hdr[3])`), then the host-list enqueue CA `0x914CC` (`0xBA092`); for
  management frames it consults only `[vap+0x188]`. No station lookup occurs
  in that mgmt host-delivery path.
* **(c) the `+0x188` neighbourhood** is not an address-filter block: `+0x188`
  is the subtype filter, `+0x190` the MAC identity pointer, `+0x3E9` the
  chain-A enable, `+0x414/+0x494/+0x4AC/+0x4B0/+0x4B8` VAP-start/enqueue
  records.

**Conclusion:** with the address entry correct and the host enqueue
filter-only, the unicast auth diverges **upstream** - the MAC hardware's RX
classification/route. The raw descriptor route word (slotbase+0x2A bits 2-3)
is MAC-stamped: broadcast probes take the ordinary host route; unicast mgmt to
the VAP either arrives on the **vendor local-management split route (route 8,
the PD9/PD11 territory)** or is never handed to the firmware. The decisive
read-only probe (`tools/authrx-probe.sh`, FIRE-RECIPE H9) separates the three
cases:
*(A)* the band0 RX counters (`0x4082D8B0`/`0x4082D8B1`) move during the auth
attempt -> **fire PD11** (already built: `/home/shibbityshwab/fwpatch11/
FIRMWARE.PD11.bin` sha `7d04e789...`, KAT 181/181, witness stage then arm);
*(B)* they move but the frame dies in the delivery chain -> read
`+0xCC5/+0xCCC/+0xCCD` and the log-ring ids;
*(C)* they do not move -> the MAC hardware drops it (firmware-internal RX
class/route; candidate sites: the RC class word `0x403B82CC` and the SMAC
chain-record control words `0x403FA0E8`/`0x403FA0FC`) - a firmware RX-class
patch, not a host message.

This lane changes **no code** for §3c: the artifacts stay the turn-2 pairs
(single 411,568 B / `cba8b73c...` / 76 params; combined 415,996 B /
`2d7287df...` / 77 params). The deliverable is the decode + the decisive probe
+ the fix selection.

---

## 3d. Case C decode: the unicast admission record (the firmware MAC address table)

**The Case C verdict (Lead, bench 32856):** the client sent the auth (`32856-32863`
try 1..3/3), the band0 RX counters stayed **+0xCC0=15 / +0xCC1=15** across it,
the PD11 witnesses were 0, and the chain-A words were intact
(`0x68693501`/`0x00000200`): the MAC never handed the frame to the firmware.
This turn decoded what the MAC is actually admitting unicast against - and it is
**not a hardware-only classifier**: the pre-association unicast admission is a
**firmware-maintained 12-byte MAC address-table record**, written from the host
messages we already send:

| step | evidence (fw CA; file-relative) |
| --- | --- |
| record builder | the `g0 id1 key 0x0000` set_mac worker **CA `0x840B4`**: when `[vap+0x3E9] == 2` (live-verified = 2) it builds a 0x16-byte record `{MAC[6]@sp0, u16[vap+0x522]@sp6, 1@sp8, [[vap+0x4B0]+1]@sp9}` and calls **CA `0xF4744`** |
| **skip condition** | before the apply: `ldr r0,[r5,#0x4B0]; cbnz r0, apply` - **if `[vap+0x4B0] == 0` the worker logs fw error id `0x25E` and returns WITHOUT writing the admission record** (CA `0x8414A-0x84158`) |
| the address table | **CA `0xF4744`** allocates a slot with CA `0xB073A` (a 16-byte allocation bitmap, up to 128 slots) in the table at **CA `0x01067260` = host phys `0x4023F260`**, 12-byte entries, and writes: **`+6..7` = MAC[0..1] BE**, **`+8..11` = MAC[2..5] in the rev16-pair encoding** (`0x68693501` for `02:00:68:69:35:01`), **`+4..5` = `{bits 1-2 = role (from [[vap+0x4B0]+1]), bit 3 = 1 (VAP-address marker), bits 4-15 = u16[vap+0x522] & 0xFFF}`**; `+0..3` stay 0 on this path |
| the record suppliers | the VAP/context create worker (**key `0x0064`, CA `0x449E4`**) sets `[vap+0x4B0] = u32[[0xA4FC8(...) + 0x1A00]]`, `[vap+0x4B4]`, `[vap+0x4B8] = the band object` (CA `0x44BBC-0x44BC6`), from the create body: `0xFE578(0, msg[1])` -> the VAP, then `0x9438C(vap[1])`, `0xBC726(msg[4])`, `0xA4FC8(...)` |
| meaning | broadcast probe requests need no admission entry (that is why they pass); **unicast frames to the VAP MAC are admitted only if this address-table entry exists and has the right role** - the exact Case C asymmetry |

**Conclusion: this is not the hardware ceiling yet.** The unicast admission
record is a firmware table supplied by the **create + set_mac host messages**, so
Case C is the signature of that record being **absent** (skip condition) or
wrong (role bits), not of an unfixable MAC filter. The vendor stock stack sends
the same two messages, which makes a **create-body field** the prime suspect: the
worker's lookup chain (`0xFE578(0, msg[1])` -> `0x9438C(vap[1])` ->
`0xBC726(msg[4])` -> `0xA4FC8(...)`) consumes the create body's VAP index and
band/module field - if ours resolves differently, `[vap+0x4B0]` stays 0 and the
address record is skipped (fw log `0x25E`).

**The decisive probe (next bench access, read-only; `tools/authrx-probe.sh`
now includes the whole Case C block):**

| # | read (host phys) | verdict |
| ---: | --- | --- |
| C1 | address table `0x4023F260 + 12*n`, n=0..15 (192 B) | **an entry with `+6..11` = `00 02 01 35 69 68`** (the `02:00:68:69:35:01` encoding)? - absent = the admission record was never applied |
| C2 | `[vap+0x4B0]` (fwram phys = `0x40000000 + 0x6B8000 + VAP_CA`, VAP CA from the driver's dmesg) | **0 = the worker's skip condition** (fw log `0x25E`); non-0 = the lookup succeeded |
| C3 | `[vap+0x4AC]`, `[vap+0x4B4]`, `[vap+0x4B8]`, `[vap+0x4]`, `[vap+0x522]`, `[vap+0x3E9]` | the record/band/type fields the admission depends on |
| C4 | `0x403FA0E8`, `0x403FA0FC` | the chain-record control words (Lead's candidates) |
| C5 | `0x403B82CC` (RC class word; known live `0x4F2E`) | the class comparator input |
| C6 | fw log ring id **`0x25E`** around the set_mac time | the skip path's own log line |

**Fix tree:**

* **entry absent + `[vap+0x4B0]==0`** -> the create body fails the band-record
  lookup: a **host-message fix** (correct the create/vap-add body field the
  worker's lookup consumes). Next host-only step: trace CA `0x449E4` body
  offsets to the `[vap+0x4B0]` source and diff with the vendor's create body.
* **entry absent + `[vap+0x4B0]!=0`** -> the lookup `0xA4FC8`/`0x9438C` failed or
  the record was overwritten: same host-body path, with C3/C6 deciding.
* **entry present, MAC correct, role bits wrong** -> the role comes from
  `[[vap+0x4B0]+1]`, which the create worker derives from the host body: a
  host-message fix again.
* **entry present with the correct MAC/role and the MAC still drops** -> THEN
  the remaining gate is the MAC's own RX class/route admission, and the ceiling
  statement follows (with C4/C5 as its evidence).

---

## 3e. The Case-C root cause: the create worker's four-gate admission-record store

**The Lead's Case-C probe (live, read-only):** the 12-byte admission table at
`0x4023F260` is **all zero**; `[vap+0x4B0] = 0` (vap = `0x01010F18`); the chain
controls `0x403FA0E8 = 0xC6000002`, `0x403FA0FC = 0`; the class word
`0x403B82CC = 0x00004F2E`; the vap_add dmesg shows the band object exists. This
turn decoded **why** `[vap+0x4B0]` is zero: the store is behind a four-input gate
in the key-0x0064 create worker **CA `0x449E4`**, AP branch:

| gate | site | condition |
| ---: | --- | --- |
| G-a | CA `0x44B10-0x44B3C` | `[vap+4] == 2` (the AP-mode branch; `[vap+4]` = the create type, our body[0] = 2) |
| G-b | CA `0x44B54-0x44B56` | the create helper's ctx/bank record `[sp+0x10] != 0` (it is stored to `[vap+0x4B4]` at CA `0x44BC6`; the beacon-variance A6 live value was `0x00119C0C`) |
| G-c | CA `0x44B6C-0x44B74` | `A4FC8([vap+2], body[0x12]) != 0` - `[vap+2]` must be **0**; `body[0x12]` is the band selector (`0 = 2.4 GHz`, `1 = 5 GHz`, the same byte the C2's `ctx_create_band` drives); returns `bandobj = table + 0x1B68*band` (the 2.4 GHz object = `0x0015CA08`, the Lead's dmesg value) |
| G-d | CA `0x44B7A-0x44B7C` | `u32[bandobj+0x1A00] != 0` - **the band object's "published word"** |

Only when all four hold does the worker execute CA `0x44BBC-0x44BC6`:
`[vap+0x4B0] = u32[bandobj+0x1A00]`, `[vap+0x4B8] = bandobj`, `[vap+0x4B4] =
[sp+0x10]`. The set_mac worker then requires `[vap+0x4B0] != 0` to write the
admission record (the Lead's datum). **The chain is now fully pinned: the
admission record depends on the band object being "published" before the AP
VAP's create runs.**

**The vendor-vs-ours root cause (hypothesis, with the deciding probes):** the
published word is written by the create worker's own band-list append
(CA `0x44BF8-0x44C32`, after the store) - i.e. **a band object becomes
published only after a create that binds it**. Our fire's C2 (`h2d_ctx_create`,
the only other key-0x0064 message) binds **band 1 (5 GHz)** because the
beacon-variance fix set `ctx_create_band=1` to keep the 2.4 GHz band-VAP list at
`count=1`. Consequence: **the 2.4 GHz band object is never published**, and the
plan's AP `vap_add` (band selector `body[0x12] = p->band = 0`) is the **first**
2.4 GHz create -> G-d fails -> `[vap+0x4B0]` stays 0 -> set_mac skips the
admission record -> the MAC has no unicast address entry -> the auth is dropped
before any RX counter (Case C). The vendor stock boot brings both bands up
(boot-task VAP creates) before hostapd's AP VAP, so its G-d passes - exactly the
parity gap the Lead asked for. The beacon fix and the admission fix are in
tension through this single published word.

**The deciding probe (next access; `tools/authrx-probe.sh` CASE C-2 block):**

| read (host phys) | meaning |
| --- | --- |
| `0x40816408` = `u32[0x0015CA08+0x1A00]` | the **2.4 GHz published word** - 0 = G-d failed (the hypothesis) |
| `0x40817F70` = `u32[0x00165B70+0x1A00]` | the 5 GHz published word (0x1B68 above the 2.4 one) - contrast |
| `0x40814A1A` = `u8[0x0015CA08+0x12]` | the 2.4 GHz band-VAP list count (must be 1) |
| `[vap+0x4]`, `[vap+0x2]`, `[vap+0x4B4]`, `[vap+0x4FC/0x500]` | G-a / G-c arg / G-b bank record |
| fw log id `0x2CC` | the worker's own "band-object resolve failed" log if G-c/G-d failed |

**Fix options (decided by the published-word read):**

* **(F1) driver sequence - publish 2.4 GHz before the AP VAP create:** post a
  key-0x0064 create bound to **band 0 before** the plan's `vap_add`, with a
  module that the beacon-band-list gate tolerates. The C2 already appends its
  module (4) to the list; if the pre-create uses module 4 and band 0 the list
  becomes `count=2` (the beacon-variance failure). The clean variant: post the
  **C2 twice** (band 1 for the beacon list, then band 0) and accept that the
  2.4 GHz list holds entry 4 + entry 0 -> G2/resolver refuse -> **not viable**
  without a firmware list-reset.
* **(F2) driver re-order:** post the plan's `vap_add` **again** after the first
  one published the 2.4 GHz band, and re-post `vap_set_mac` - the second create
  passes G-d (published now) and stores `[vap+0x4B0]`; the set_mac then writes
  the admission record. Cost: the band-VAP list count becomes 2 (the create
  appends again) - the green_ap resolver gate (count==1) refuses **if consulted
  after**; post the re-add + re-set_mac **after** the beacon/AP-ENABLED (post
  start), so the resolver's pre-start gate is already past. This is a
  host-message ordering fix, testable with the current artifact **without a code
  change** (two manual posts via the existing debugfs `h2d_send` grammar).
* **(F3) firmware patch (PD-series):** make the create worker's store
  unconditional for the AP create and fall back to the band object when the
  published word is zero: at CA `0x44B7C` replace `cbnz r3, 0x44BBC` with a
  store of `r0` (the band object) instead of `r3` - a 4-byte patch that gives
  `[vap+0x4B0] = bandobj` on the first create (the set_mac worker then uses
  `[bandobj+1]` as the role byte). Requires a fire of a patched FIRMWARE image
  (the PD12C twin is the durable carrier); the patch is 4 bytes and
  fail-closed (only the AP-create path).
* **(F4) the ceiling statement** - only if the probe shows the 2.4 GHz published
  word **nonzero** and `[vap+0x4B0]` still 0 (then G-a/G-b/G-c failed and the
  fault is not the published word).

The artifact stays the same for F2 (a pure host-sequence fire); F1/F3 need the
decided probe first. The single-byte driver edit that the Lead asked for is
**not yet justified**: flipping `body[0x12]` or the create type would either
bind the AP VAP to the wrong band (breaking the beacon) or not change G-d;
the published word is the gate, and it is set by the create order, not by a
byte value.

---

## 3f. The merged module (beaconvar2g + admission + mgmt/TX)

The Lead's turn-6 build combines the beacon determinism, the admission fix and
the management carrier into ONE module. The artifact is
**`/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined-admit.ko`
418,488 B sha256 `0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`,
79 params** (77 combined + `vap_add_body6` + `vap_wait_valid`), byte-identical to
the wifi-fw-admit lane's D1 artifact, built by
`tools/build-combined-admit.sh` from five sha-pinned inputs:

| # | input | sha256 |
| ---: | --- | --- |
| base | firepack `_basetrees/beaconfix3-build` | tree pins asserted |
| 0 | `../wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch` | `f1fbf86f...` |
| 1 | `../wifi-vapmac-fire/patches/0001-vapmacfire.patch` | `983434ed...` |
| 2 | this lane's `patches/0001-mgmt-carrier-association.patch` | `1a7d4a4d...` |
| 3 | `../wifi-rx-payload2/patches/0002-rx-parse.patch` | `84d0b48b...` |
| 4 | `patches/0003-d1-vapwait-delta.patch` (wifi-fw-admit D1) | `3096452e...` |

**The beaconvar2g series is already inside the base** (via the firepack
snapshot): the wifi-beacon-variance `0001-beaconvar-2g.patch` (22 hunks, 7
files) - 4 of its files are byte-identical to the beaconvar-patched tree
(`h2d_send.c`, `h2d_send_logic.c/.h`, `hi5622_band_start.c`), and the other
three (`hi5622_scan.c`, `hi5622_vap_start_g0.c/.h`) carry all five functional
markers (band-symmetric 0x0065 build, `body[2] = plan->band`, `out->band`, the
band-0 RF exemptions, the BAND-1-ONLY wording) plus the later F1 collateral as a
superset. The reverse-apply fails only on those supersets, so the determinism
fix is present and the 2026-11-29 no-beacon boot was **not** caused by a missing
series. The merged KAT (`tools/kat-combined-admit.sh`) pins all of this:
**34/34**, plus the gates (174/174 + the sibling 68/68). The fire line and PASS:
`evidence/MERGED-BUILD.txt` and FIRE-RECIPE **H11**.

---

## 4. Verification performed (host-only, device-free)

| check | result |
| --- | --- |
| baseline identity: base + deltas 0/1 rebuilds `e63ebb62` / 407,112 B / 77 params | **PASS** (stripped sha exact) |
| patched-tree build (`tools/build-mgmtcarrier.sh`) | **0 warnings, 0 errors**, artifact 411,568 B / `cba8b73c...` |
| device-free gates (`tools/mgmtcarrier_gates_selftest.c`, real `hi5622_mgmt_logic.c` + `h2d_frames.c`) | **174/174** |
| KAT (`tools/kat-mgmtcarrier.sh`: pins, symbols, strings, source pins, patch sha, gates) | **34/34** |
| artifact defines/imporks the M1 symbols | `hi5622_mgmt_deliver`, `himg_parse_rx_mgmt{,_relaxed}`, `hi5622_mgmt_op_tx`, `himg_build_hcc_mgmt_tx`; imports `cfg80211_rx_mgmt_ext`, `cfg80211_mgmt_tx_status_ext` |
| provenance: pre-patch `hi5622_mgmt_logic.{c,h}` == sibling-gpl src | **PASS** (sha equality in the KAT) |
| patch dry-run against the pinned pre-patch tree | **PASS** (9 files, 26 hunks) |
| **combined build** (`tools/build-combined.sh`): F1-closed base + this patch + `wifi-rx-payload2/patches/0002-rx-parse.patch` | **no conflicts** (the two lane deltas are file-disjoint); 0 warnings/0 errors; artifact **415,996 B / `2d7287df...` / 77 params** |
| combined-tree provenance: 14 file pins + the 4 rx-parse files == `wifi-rx-payload2/src` | **PASS** |
| combined KAT (`tools/kat-combined.sh`) | **36/36**; this lane's gates **174/174**; the sibling's gates **68/68**; the combined adds exactly `rx_parse` over the single-lane artifact; no base parameter changed/removed |
| the registration filter frame (g0 id1 key 0x02EA) | gates assert the 32-byte wire field-for-field (header, key at wire+20, len 4, bitmap LE at wire+24) and that it PASSES the exact frame-post validator; the bitmap 0x3C15 union is asserted |
| no-double-delivery rule | `mgmt_rx` and `rx_parse` are independently gated (source-checked); the fire uses `mgmt_rx=0` + `rx_parse=2` |

The gates cover: the carrier wire field-for-field (header, control block
offsets, inline frame), the vendor length bounds (26 / 588), frame sanity
refusals, **the exact `h2d_frame_decode()` validator call
`hi5622_frame_post()` uses** (the built g0 id6 frame must pass, a mixed
dst/band pair must fail, the id-5 trap stays flagged), the strict RX decode
contract, the lenient decode (fallback succeeds where strict refuses; every
transport refusal stays fail-closed), and a realistic 400-byte probe response.

### 4b. The COMBINED build (this lane + the sibling `wifi-rx-payload2`)

The Lead asked for one module carrying both lanes so the fire can test the
corrected TX carrier **and** the delivered-frame parse in one boot. The two
deltas are **file-disjoint**, so the combined build has **no conflicts**:

| | files |
| --- | --- |
| this lane (`1a7d4a4d...`, 9 files) | `h2d_frames.h`, `hi5622_cfg80211.c`, **`hi5622_cfg80211_ops.c`**, `hi5622_frames_api.h`, `hi5622_mgmt.c/.h`, `hi5622_mgmt_logic.c/.h`, `hi5622_vapscan_provider.c` |
| sibling (`84d0b48b...`, 6 files) | `hcc.c`, `Kbuild`, `hi5622_rx_parse.c/.h`, `hi5622_rx_parse_logic.c/.h` |

`tools/build-combined.sh` stages the F1-closed base + the two wifi-vapmac-fire
deltas, applies this lane's patch, then the sibling's (sha-pinned, clean
apply), asserts the **14-file** combined-tree source pins (including the
sibling's own patched `hcc.c`/`Kbuild` pins) and that the 4 integrated
rx-parse files are byte-identical to `wifi-rx-payload2/src`, then builds and
strips: **415,996 B sha256 `2d7287df...a2fd3`, 77 params** (75 + `mgmt_filter` + `rx_parse`),
0 warnings/0 errors, clean-tree rerun reproduces the pin. `tools/kat-combined.sh`
runs **36/36** pins + this lane's gates **174/174** + the sibling's **68/68**,
checks exactly one added parameter vs the single-lane artifact (no base
parameter changed/removed), and source-checks the no-double-delivery rule
(`mgmt_rx` and `rx_parse` are independently gated). The full delta is also
recorded squashed as `patches/0002-combined-vs-f1-closed.patch` (14 files,
applies `-p1` to the F1-closed tree). `patches/COMBINED.md` is the
composition record.

The single-lane artifact (`hi5622_wifi.ko`, 411,568 B, 76 params) remains
pinned for the fallback rung (its RX path is `mgmt_rx=1`); the fire uses the
combined artifact with **`mgmt_tx=1 mgmt_rx=0 rx_parse=2`**.

Evidence: `evidence/build-identity.txt`, `evidence/gates-selftest.txt`,
`evidence/kat.txt`, `evidence/provenance.txt`, `evidence/COMBINED-BUILD.txt`.

---

## 5. The fire (design only - the Lead fires)

Full procedure in [FIRE-RECIPE.md](FIRE-RECIPE.md). Shape:

| rung | load-line delta vs the F1-closed line | PASS |
| --- | --- | --- |
| **R0** control | none (`mgmt_tx=0 mgmt_rx=0 rx_parse=0 mgmt_filter=0`, same artifact) | the F1-closed behavior exactly: AP beacons, no mgmt TX/RX lines, no filter post, page/mask golden - proves the delta is inert at the default |
| **R1** carrier | `mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1` | dmesg: `cfg80211: mgmt RX filter programmed (g0 id1 key 0x02EA bitmap 0x.... auth ...)`; `rx_parse mgmt delivered (cfg80211_rx_mgmt) subtype 0x0b` for the client's auth request **and** `frame post 'mgmt_tx'` + `cfg80211: mgmt TX posted (subtype 0x0b ...)` for our response; hostapd log: `STA ... IEEE 802.11: authenticated`; page/mask golden, no exception |
| **R2** association | R1 + `sta_ops=1` | hostapd: `STA ... IEEE 802.11: associated` / `AP-STA-CONNECTED`, client connected; dmesg: `sta_ops: STA ... added (AID ...)` with the two firmware posts |
| **R3** optional 4-way | R2 + `eapol_rx=1 data_tx=1` | WPA2 fixture; the 4-way handshake - **not needed** for the open-AP PASS and outside this lane's proof |

The W-PD12C slot zero (`bar0write3/4 0x407D0AEC 0`, verified) is the
F1-closed line's own step and is in every rung (fresh boot each time).

---

## 6. Honest limits

1. **Not fired.** Every live claim is for the Lead's fire. The lane's proof is
   host-side: source pins, wire bytes, the post validator, the decode tables.
2. **The lenient RX decode is a hedge, not a decode.** If R1 shows
   `relaxed > 0`, the strict vendor offsets are wrong on this firmware and
   the raw dump in the log is the correction input; if R1 shows
   `delivered=0, malformed=0` the id-13 frames may not reach the mgmt hook at
   all (then the next step is the `hcc.c`/`d2h.c` call-site check on the box,
   not another decode guess).
3. **The completion is not decoded** (`0x01F3` body `[U]`); the status is the
   post consumption. A later lane can wire it with the counter's captured
   bytes.
4. **The carrier fields are single-VAP/2.4-GHz defaults** (`dst=0`, `vap_id=0`,
   `hdr2=0`, band nibble = dst). That is correct for the bench's one AP VAP
   on band 0; multi-VAP/5 GHz mgmt TX would need the real VAP object bytes.
5. **The station user id** in the control block is our station table's AID
   (the same value the `g0 id7 user_add` body carries); the vendor reads its
   user object's assoc id. The two should agree for a hostapd-created station,
   but this is `[I]` until a fire shows it.
6. **The 588-byte host bound** is the vendor's; a probe response larger than
   that is refused `-EINVAL` by design (hostapd logs the failure, association
   is unaffected). `HIMG_MAX_FRAME_TX` (1612) is only the provider buffer.
7. **R2 depends on `sta_ops`**, which this lane does not modify or prove: with
   `sta_ops=0` hostapd's `.add_station` fails closed and the association
   cannot complete (hostapd sends a failure response or none). R1 is then the
   carrier proof (AUTH) and R2 the association proof.
8. **`changes: cfg80211` ABI** - the artifact is built against the same
   6.18.60 KDIR/vermagic as the F1-closed one; no kernel-side changes.
9. **The registration filter is the turn-2 hypothesis** (section 3b): the
   vendor message and its firmware consumer are decoded and the bitmap
   convention is proven, but the earlier bench delivered probe requests with
   filter 0, so the fire must show whether programming the bitmap is
   sufficient for unicast auth. If it is not, the documented next suspects are
   the MAC RX address filter and the pre-association user lookup; no firmware
   patch is needed for the 0x02EA mechanism itself.
10. **A refused filter post is silent to hostapd** (the registration succeeds
   host-side; the driver logs `mgmt RX filter ... NOT programmed` and retries
   on the next registration change). The fire must read that marker.
11. **Combined artifact (INTEGRATED):** the sibling `wifi-rx-payload2` lane's
   g1 id13 parse (`rx_parse`, new `hi5622_rx_parse*` files + one `hcc.c` call
   + one `Kbuild` line) is file-disjoint from this lane's 9 files and was
   **built into one combined module** (section 4). The two RX delivery paths
   stay independently gated (`mgmt_rx` here, `rx_parse` there): the fire uses
   **`mgmt_rx=0`+`rx_parse=2`** or single-lane `mgmt_rx=1`, never both.
   `patches/COMBINED.md` records the composition; the squashed record is
   `patches/0002-combined-vs-f1-closed.patch`.

---

## 7. Reproduction

```sh
cd opensource/docs/incoming
sh wifi-mgmt-carrier/tools/build-mgmtcarrier.sh    # base+deltas pins -> artifact pins
sh wifi-mgmt-carrier/tools/kat-mgmtcarrier.sh      # 34/34 + gates 174/174
# device-free gates alone (against any built tree):
TREE=/home/shibbityshwab/mgmtcarrier/build/tree
cc -std=c99 -Wall -Wextra -O2 -I"$TREE" -o /tmp/g \
   wifi-mgmt-carrier/tools/mgmtcarrier_gates_selftest.c \
   "$TREE/hi5622_mgmt_logic.c" "$TREE/h2d_frames.c" && /tmp/g
```

The artifact and every build product live under
`/home/shibbityshwab/mgmtcarrier/` (never `/tmp`). Nothing here is committed.
