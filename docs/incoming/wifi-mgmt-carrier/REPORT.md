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
rebuilds the F1-closed artifact **`e63ebb62...444124` (407,112 B, 75 params)**
byte-exactly on this host, and the tree's `hi5622_mgmt_logic.{c,h}` are
byte-identical to the correction lane's builder (`bc30bea1...` /
`05e7efc9...`). The port therefore needed no new carrier code. What was still
missing for the AP to **answer a client's auth/assoc request** was host-side,
and this lane fixes it in 8 files / 23 hunks:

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

Result: single-lane artifact **409,708 B sha256 `4bbe0adb...cfb5d`**, **75
params** (no new knob, defaults 0), 0 build warnings, **gates 147/147**, **KAT
29/29**. **Combined with the sibling `wifi-rx-payload2` lane's g1 id13 parse**
(its patch is file-disjoint from this lane's and applies cleanly), the fire
artifact is **414,136 B sha256 `bbe3e091...ebb1c0`, 76 params** (75 +
`rx_parse`), build 0 warnings / **no patch conflicts**, gates **147/147 +
68/68**, combined KAT **33/33**. The two-rung fire in
[FIRE-RECIPE.md](FIRE-RECIPE.md) uses the combined module with
**`mgmt_tx=1 mgmt_rx=0 rx_parse=2`** (this lane's carrier for the response;
the sibling parse as the only RX delivery path, so no double delivery):
R1 = the client's frame decoded and delivered to `cfg80211_rx_mgmt` **and**
our auth response posted through the corrected carrier (hostapd
`IEEE 802.11: authenticated`), R2 = R1 + `sta_ops=1` (hostapd
`AP-STA-CONNECTED`, client completes association).

---

## 1. The starting point (verified, not assumed)

### 1.1 What the current tree is

The current module source base is the `wifi-vapmac-fire` build tree
(`/home/shibbityshwab/vapmacfire/`, artifact `e63ebb62`, 75 params, the
F1-closed line). It is reproducible from the shared firepack mirror:

```
firepack/_basetrees/beaconfix3-build
  + opensource/docs/incoming/wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch
  + opensource/docs/incoming/wifi-vapmac-fire/patches/0001-vapmacfire.patch
  == /home/shibbityshwab/vapmacfire/build/tree   (byte-identical, source-only)
  -> builds the stripped artifact e63ebb62...444124 / 407,112 B / 75 params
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

## 2. The lane's delta (8 files, 23 hunks)

Patch: [patches/0001-mgmt-carrier-association.patch](patches/0001-mgmt-carrier-association.patch)
(sha256 `d68756e530ab...e888c9cd`). Nothing else in the tree changes; the
artifact keeps 75 params.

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

## 4. Verification performed (host-only, device-free)

| check | result |
| --- | --- |
| baseline identity: base + deltas 0/1 rebuilds `e63ebb62` / 407,112 B / 75 params | **PASS** (stripped sha exact) |
| patched-tree build (`tools/build-mgmtcarrier.sh`) | **0 warnings, 0 errors**, artifact 409,708 B / `4bbe0adb...` |
| device-free gates (`tools/mgmtcarrier_gates_selftest.c`, real `hi5622_mgmt_logic.c` + `h2d_frames.c`) | **147/147** |
| KAT (`tools/kat-mgmtcarrier.sh`: pins, symbols, strings, source pins, patch sha, gates) | **29/29** |
| artifact defines/imporks the M1 symbols | `hi5622_mgmt_deliver`, `himg_parse_rx_mgmt{,_relaxed}`, `hi5622_mgmt_op_tx`, `himg_build_hcc_mgmt_tx`; imports `cfg80211_rx_mgmt_ext`, `cfg80211_mgmt_tx_status_ext` |
| provenance: pre-patch `hi5622_mgmt_logic.{c,h}` == sibling-gpl src | **PASS** (sha equality in the KAT) |
| patch dry-run against the pinned pre-patch tree | **PASS** (8 files, 23 hunks) |
| **combined build** (`tools/build-combined.sh`): F1-closed base + this patch + `wifi-rx-payload2/patches/0002-rx-parse.patch` | **no conflicts** (the two lane deltas are file-disjoint); 0 warnings/0 errors; artifact **414,136 B / `bbe3e091...` / 76 params** |
| combined-tree provenance: 14 file pins + the 4 rx-parse files == `wifi-rx-payload2/src` | **PASS** |
| combined KAT (`tools/kat-combined.sh`) | **33/33**; this lane's gates **147/147**; the sibling's gates **68/68**; exactly one parameter added vs the single-lane artifact (`rx_parse`), no base parameter changed/removed |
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
| this lane (`d68756e5...`, 8 files) | `h2d_frames.h`, `hi5622_cfg80211.c`, `hi5622_frames_api.h`, `hi5622_mgmt.c/.h`, `hi5622_mgmt_logic.c/.h`, `hi5622_vapscan_provider.c` |
| sibling (`84d0b48b...`, 6 files) | `hcc.c`, `Kbuild`, `hi5622_rx_parse.c/.h`, `hi5622_rx_parse_logic.c/.h` |

`tools/build-combined.sh` stages the F1-closed base + the two wifi-vapmac-fire
deltas, applies this lane's patch, then the sibling's (sha-pinned, clean
apply), asserts the **14-file** combined-tree source pins (including the
sibling's own patched `hcc.c`/`Kbuild` pins) and that the 4 integrated
rx-parse files are byte-identical to `wifi-rx-payload2/src`, then builds and
strips: **414,136 B sha256 `bbe3e091...ebb1c0`, 76 params** (75 + `rx_parse`),
0 warnings/0 errors, clean-tree rerun reproduces the pin. `tools/kat-combined.sh`
runs **33/33** pins + this lane's gates **147/147** + the sibling's **68/68**,
checks exactly one added parameter vs the single-lane artifact (no base
parameter changed/removed), and source-checks the no-double-delivery rule
(`mgmt_rx` and `rx_parse` are independently gated). The full delta is also
recorded squashed as `patches/0002-combined-vs-f1-closed.patch` (14 files,
applies `-p1` to the F1-closed tree). `patches/COMBINED.md` is the
composition record.

The single-lane artifact (`hi5622_wifi.ko`, 409,708 B, 75 params) remains
pinned for the fallback rung (its RX path is `mgmt_rx=1`); the fire uses the
combined artifact with **`mgmt_tx=1 mgmt_rx=0 rx_parse=2`**.

Evidence: `evidence/build-identity.txt`, `evidence/gates-selftest.txt`,
`evidence/kat.txt`, `evidence/provenance.txt`, `evidence/COMBINED-BUILD.txt`.

---

## 5. The fire (design only - the Lead fires)

Full procedure in [FIRE-RECIPE.md](FIRE-RECIPE.md). Shape:

| rung | load-line delta vs the F1-closed line | PASS |
| --- | --- | --- |
| **R0** control | none (`mgmt_tx=0 mgmt_rx=0`, same artifact) | the F1-closed behavior exactly: AP beacons, no mgmt TX/RX lines, page/mask golden - proves the delta is inert at the default |
| **R1** carrier | `mgmt_tx=1 mgmt_rx=1` | dmesg: `cfg80211: mgmt RX delivered (subtype 0x0b ...)` for the client's auth request **and** `frame post 'mgmt_tx'` + `cfg80211: mgmt TX posted` for our response; hostapd log: `STA ... IEEE 802.11: authenticated`; page/mask golden, no exception |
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
9. **Combined artifact (INTEGRATED):** the sibling `wifi-rx-payload2` lane's
   g1 id13 parse (`rx_parse`, new `hi5622_rx_parse*` files + one `hcc.c` call
   + one `Kbuild` line) is file-disjoint from this lane's 8 files and was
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
sh wifi-mgmt-carrier/tools/kat-mgmtcarrier.sh      # 29/29 + gates 147/147
# device-free gates alone (against any built tree):
TREE=/home/shibbityshwab/mgmtcarrier/build/tree
cc -std=c99 -Wall -Wextra -O2 -I"$TREE" -o /tmp/g \
   wifi-mgmt-carrier/tools/mgmtcarrier_gates_selftest.c \
   "$TREE/hi5622_mgmt_logic.c" "$TREE/h2d_frames.c" && /tmp/g
```

The artifact and every build product live under
`/home/shibbityshwab/mgmtcarrier/` (never `/tmp`). Nothing here is committed.
