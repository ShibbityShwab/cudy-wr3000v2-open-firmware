# wifi-rx-payload2 (task-250) - the D2H g1 id13 delivered-frame payload, decoded + parsed

**Lane:** `wifi-rx-payload2`. **HOST-ONLY** (this lane never contacted the
router; static analysis + host builds only). **Status:** decode complete and
asserted; the driver-side parse implemented as a new unit + one call site,
host-built and pinned (never fired); the fire recipe is written for the Lead.

* Decode + offset map: [PAYLOAD-MAP.md](PAYLOAD-MAP.md) - tool
  [tools/rx_payload_decode.py](tools/rx_payload_decode.py) `--selftest`
  **86/86 PASS**, every quoted offset asserted against the committed lane
  evidence.
* Implementation: **new** `hi5622_rx_parse_logic.{c,h}` (portable decode) +
  `hi5622_rx_parse.{c,h}` (kernel glue) + **one** call site in
  `hi5622_hcc_deliver()` + one Kbuild line; module param **`rx_parse`**
  (0 = off default). Patch: [patches/0002-rx-parse.patch](patches/0002-rx-parse.patch).
* Build: [tools/build-rxpayload2.sh](tools/build-rxpayload2.sh) reproduces the
  current base (vapmacfire `e63ebb62…`, byte-exact) and the lane artifact,
  **28/28 gates PASS**, 0 warnings. Artifact pins in
  [evidence/PINS.txt](evidence/PINS.txt): **411,536 B**, sha256
  **`6ad591187fe53c3796352829635e1ebfd13abe6195a24f23f991fdbfb72b7ead`**,
  **76 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8`.
* Device-free gates: portable KAT **68/68**, the sibling vapmacfire gates
  **177/177** and beaconvar2g gates **76/76** on the patched tree.
* Fire: [FIRE-RECIPE.md](FIRE-RECIPE.md) - the F1-closed line + `rx_parse=2`
  (one change), PASS = the `hi5622: rx_parse g1 id13 frame …` dmesg line(s) and
  the `cfg80211_rx_mgmt` delivery line with page golden / mask 0.

## The answer in one paragraph

The delivered 375-byte transport is the firmware's **received-management-frame
event**: `12-byte HCC header + 48-byte RX-info block + 802.11 MPDU`
(375 = 12 + 48 + 315). The firmware builder at **CA 0xB9780** (delivery half
`0xBA0A0-0xBA17A`) writes `hdr[4:5] = frame_len + 60`, `hdr[6] = 13`,
`hdr[1].7:4 = u8[dest_record+2]&0xF` (destination nibble; **0 = host
delivery**), and the host side (vendor `hmac_rx_event_pre_process`) strips
exactly 60 bytes, cross-checks the **u16 at `data+29` (payload+17,
RX-info+0x11)** against `total-60`, and hands `frame_len = total-60` bytes to
`cfg80211_rx_mgmt`. For the F1-closed instance the 48-byte RX info carries
channel at +7, `frame_len` 315 at +17, route word at +0x15 and RSSI at +39, and
the **315-byte 802.11 management frame starts at transport +0x3C**. The driver
now decodes exactly that (validating tag/length/RX-info/channel), logs
FC/len/channel/RSSI/addr1-3, and (behind `rx_parse=2`) delivers management
frames to `cfg80211_rx_mgmt()` and data frames to the existing sta-ops
`netif_rx()` path; at the compiled default `rx_parse=0` it returns before
reading a byte, so the F1-closed module behaviour is unchanged.

## 1. What this lane adds (T1)

* [PAYLOAD-MAP.md](PAYLOAD-MAP.md): the full offset map - the 12-byte HCC
  header (+0: group/src nibble, +1: destination nibble, +2/+3: destination
  module record unit/id, +4: total, +6: id 13, +9: destination nibble again,
  +10: tag 0x5a5a), the 48-byte RX info (channel +7, frame_len +0x11, route
  +0x15, class +0x08, RSSI +0x27, the descriptor-derived length words), and
  the MPDU at +0x3C. It re-derives the map from the pinned firmware **in
  place** (CA = file offset + 0x40000) and grades every field
  [V]/[V\*]/[I]/[U].
* **New derivations:** `hdr[9] = hdr[1]>>4` is pinned to its writer
  (`hcc_msg_tx` 0x102782-0x102788); the `0x5a5a` tag has **no CPU store** in
  the image (only the two compares at CA 0xC62A6 / 0xC699E) - it is applied by
  the deposit/ring path [U]; the crx-gating "frame_len windows" are actually
  gates on `rxinfo[4]` (correction); the driver's `rsrc` label on
  `hdr[1]>>4` is the *destination* nibble (naming correction).
* [tools/rx_payload_decode.py](tools/rx_payload_decode.py): decodes a live
  payload (`--hex`/`--hex-file`), prints the offset map (`--layout`), decodes
  the synthetic 375-byte fixture (`--demo`) and asserts all of it against the
  committed evidence (`--selftest`, 86 checks). It never opens the firmware
  image and never emits a vendor byte.
* The FCS question is stated honestly: the firmware copies the MAC RX length
  verbatim, the vendor passes it to cfg80211 verbatim, so whether the 4-byte
  802.11 FCS is included is a MAC RX-config property **[U]**; the tool reports
  an IE-walk heuristic for a live payload and the driver mirrors vendor
  behaviour (no strip).

## 2. What this lane implements (T2)

| file | change |
| --- | --- |
| `hi5622_rx_parse_logic.h/.c` | **new** portable C99 decode: family filter (g1 id13), envelope gates (tag 0x5a5a, `total == wire_len`, `total >= 84`, payload availability), RX-info cross-check (`info+0x11 == total-60`), frame window (24..1612), channel band plan, then FC/type/subtype/addr1-3/seq extraction; verdicts + stable reason strings |
| `hi5622_rx_parse.h/.c` | **new** kernel glue: `module_param_named(rx_parse, …)` (0644), the dmesg evidence line, the refusal line (reason + raw header/info bytes), management delivery to `cfg80211_rx_mgmt()` for the AP wdev (trylock, no block), data hand-off to `hi5622_sta_ops_rx_deliver()` (the existing 802.11->Ethernet `netif_rx` path, `eapol_rx` gate), counters |
| `hcc.c` | **one call site**: `hi5622_rx_parse_deliver(ctx, hdr, payload, payload_avail, wire_len);` after the legacy mgmt hook, + one include |
| `Kbuild` | one line: `hi5622_rx_parse_logic.o hi5622_rx_parse.o` |

Param semantics (fail-closed):

| `rx_parse` | behaviour |
| ---: | --- |
| **0** (compiled default) | returns at the first statement: no read, no log, no counter, no delivery - the F1-closed behaviour |
| **1** | decode + one dmesg evidence line per delivered frame; no delivery |
| **2** | as 1, plus delivery: `type == 0` (mgmt) -> `cfg80211_rx_mgmt()` on the AP wdev; `type == 2` (data) -> `hi5622_sta_ops_rx_deliver()` -> `netif_rx()`; other types logged, not delivered |

Keep the legacy `mgmt_rx=0` when using `rx_parse=2`: the legacy
`hi5622_mgmt_deliver()` path is untouched and would deliver the same frame a
second time if both were enabled (documented, not a supported combination).

**At the defaults nothing changes**, proved at the object level by the build
gates: the only pre-existing global symbol whose size changes is
`hi5622_hcc_deliver` (140 -> 168 B, the one call), the four new globals are
exactly this lane's parse unit, no base parameter changed or disappeared, and
the only added parameter is `rx_parse` ([evidence/syms-changed.txt](evidence/syms-changed.txt),
[evidence/syms-added.txt](evidence/syms-added.txt),
[evidence/params-added.txt](evidence/params-added.txt)).

### 2.1 A correction to the M1-fire assumption

The M1-fire note says "the M1 handler is NOT in the beaconfix3-based module".
**That is not what the artifact contains**: `e63ebb62…` (the F1-closed module,
rebuilt byte-identically in this lane's gate 1) has `hi5622_mgmt_deliver` in
`.text`, the `hi5622_hcc_deliver()` call to it (disassembled: `bl 270c0`), the
`cfg80211_rx_mgmt_ext` import and the "mgmt RX delivered" string. So the M1
silence was one of: (a) the box ran a different .ko than the pin (a stale
upload - check the sha before the next fire), or (b) the legacy parser refused
the frame **silently**: `himg_parse_rx_mgmt()` increments `rx_malformed` but
never logs which gate failed, and the only log line sits *after* a successful
`cfg80211_rx_mgmt()`. The new parse removes that ambiguity: every refusal logs
the reason **and the raw header/info bytes**, and every decode logs the frame
fields - the next fire is decisive either way.

## 3. Build + gates (T3, host-only)

```
sh opensource/docs/incoming/wifi-rx-payload2/tools/build-rxpayload2.sh
```

The script (a) runs the sibling `wifi-vapmac-fire` reproducible builder with
`BV` overridden into this lane's directory, which reproduces the current base
artifact **407,112 B sha256 `e63ebb62…`** (75 params) byte-exactly, (b) applies
this lane's patch, (c) rebuilds against the OpenWrt 6.18.60 tree + gcc-14.4.0
cross, strips with `strip-kmod.sh` (`NO_RENAME=1`) and (d) pins + gates.
Result: **28/28 gates PASS**, 0 warnings, 0 errors.

| item | value |
| --- | --- |
| base | 407,112 B sha256 `e63ebb6226ed41db153be8e32abb3a315cff5559bce2ad76f074774418844124` (vapmacfire turn-3, 75 params) |
| lane artifact (installed form) | **411,536 B** sha256 **`6ad591187fe53c3796352829635e1ebfd13abe6195a24f23f991fdbfb72b7ead`** (local, `/home/shibbityshwab/rxpayload2/artifacts/`, never committed) |
| unstripped | 1,587,468 B sha256 `c19f2429d6bd36e9a15957d171148896df8fc2655e0c3334364c6c037dd8c6a7` |
| params | **76** = the base 75 + `rx_parse` (all base knobs byte-identical) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8` |
| patch | sha256 `84d0b48bf82fd7e13f924adcb022e3bb464bd014c315d8fcc03d98e50b0a887d` (6 files / 549 lines) |
| gates | build 28/28; portable KAT 68/68; vapmacfire 177/177; beaconvar2g 76/76 |

Evidence: [evidence/PINS.txt](evidence/PINS.txt),
[evidence/lane-build-run.log](evidence/lane-build-run.log),
[evidence/rx-parse-selftest.txt](evidence/rx-parse-selftest.txt),
[evidence/vapmacfire-gates-patched-tree.txt](evidence/vapmacfire-gates-patched-tree.txt),
[evidence/beaconvar2g-gates-patched-tree.txt](evidence/beaconvar2g-gates-patched-tree.txt),
[evidence/decode-selftest.txt](evidence/decode-selftest.txt),
[evidence/decode-layout.txt](evidence/decode-layout.txt),
[evidence/decode-demo.txt](evidence/decode-demo.txt).

## 4. What the fire decides (T3)

[FIRE-RECIPE.md](FIRE-RECIPE.md): the passed F1-closed load line with **one**
change (`rx_parse=2`, `mgmt_rx=0`), one boot, the same ladder + ch6 AP + auth
stimulus. PASS = the D2H DIRECT g1 id13 line(s) **plus** the
`hi5622: rx_parse g1 id13 frame total=… fc=… addr1=…` line(s) and the
`hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt)` line, page golden / mask
0. Any `refused reason=…` line is a complete datum: it names the gate and the
raw bytes, and maps onto a concrete follow-up (see the recipe's decision
table).

## 5. Honest limits

1. **No live payload bytes are available host-side**: the F1-closed fire
   recorded the envelope (`len=375 … tag=OK`) but not the 363 payload bytes.
   The offset map is therefore derived from the firmware builder + the vendor
   host decoder + the RX-info normalisation (three independent committed
   sources), and the fire's `rx_parse` lines are the first live confirmation.
2. **The FCS inclusion is [U]** (see §1); vendor parity = pass `frame_len`
   bytes unchanged.
3. **`hdr[8]` and the tag writer are [U]** - not needed for the parse
   (`hdr[8]` is recorded, the tag is validated).
4. **`mgmt_rx` legacy path**: not modified; with `rx_parse=2` keep
   `mgmt_rx=0` for exactly-once delivery.
5. **Data delivery reuses the sta-ops lane** (`eapol_rx=1` + a station-table
   entry + the AP netdev); g1 id13 is a management-frame family by firmware
   construction, so the data branch is defensive only and is not expected to
   fire.
6. Nothing was fired; the bench is the Lead's.

## 6. Reproduce

```
cd <repo-root>
.provision-venv/bin/python opensource/docs/incoming/wifi-rx-payload2/tools/rx_payload_decode.py --selftest
sh opensource/docs/incoming/wifi-rx-payload2/tools/build-rx-parse-host.sh
sh opensource/docs/incoming/wifi-rx-payload2/tools/build-rxpayload2.sh
```

Build products live under `/home/shibbityshwab/rxpayload2/` (never `/tmp`);
the submodule/lane text carries no vendor bytes.
