# wifi-mgmt-carrier - the corrected AP management-TX carrier on the current module tree + the association fire

**Lane:** wifi-mgmt-carrier, 2026-11-29. **HOST-ONLY**: this lane never
contacted the router. The Lead fires with [FIRE-RECIPE.md](FIRE-RECIPE.md); a
human is at the bench and owns every step. No vendor binary byte is tracked:
only derived ids, frame geometry, source patches and pinned artifact hashes.

## The one paragraph

The device-facing management-TX carrier is the **raw HCC group 0 / id 6
control message** - a 48-byte device TX-control block followed by the 802.11
frame **inline** - not the WAL cfg-event TLV `0x01F2` (the sibling-gpl
correction, task-151). This lane **verified host-side that the corrected
carrier is already integrated in the current module tree** (the firepack
`beaconfix3` base + the wifi-vapmac-fire deltas): the pre-patch `tree`
rebuilds the F1-closed artifact `e63ebb62...444124` byte-exactly, and the
tree's `hi5622_mgmt_logic.{c,h}` are byte-identical to the correction lane's
builder. So the port itself needed no new code - what was **missing for the AP
to answer an auth/assoc request** was host-side: (a) the `.mgmt_tx` op
**refused a channel-less request** with `-EINVAL`, but hostapd's AP send path
may omit `NL80211_ATTR_WIPHY_FREQ` and cfg80211 does not require it - and the
g0 id6 carrier has **no channel field**, so the auth response could be refused
before any post; (b) the mgmt RX decode was a **hard vendor-code cross-check**
that the M1 fire (2026-11-29) showed can silently black-hole real frames (the
handler *is* in the F1 artifact - this lane proves it on the artifact - yet no
`cfg80211_rx_mgmt` line appeared), so an explicit lenient transport-length
decode + diagnostics + counters now back it; (c) the device completion
(vendor event `0x01F3`) is **not decoded** - its body layout is `[U]` - so the
cfg80211 TX status stays on the **post consumption** (a real local fact), with
a log-only observer + counter for the next lane; (d) the dst/band pair is
built from one value because the H2D validator requires `hdr[9] == hdr[1]>>
4`. The result is the single-lane artifact **409,708 B sha256
`4bbe0adb...cfb5d`, 75 params** (no new knob, defaults unchanged), device-free
gates **147/147**, KAT **29/29** - and, **combined** with the sibling
`wifi-rx-payload2` lane's g1 id13 decode (`rx_parse`, file-disjoint delta), the
fire artifact **414,136 B sha256 `bbe3e091...ebb1c0`, 76 params** (75 +
`rx_parse`), gates **147/147 + 68/68**, combined KAT **33/33**, no patch
conflicts. The two-rung fire uses the combined module with
**`mgmt_tx=1 mgmt_rx=0 rx_parse=2`** (this lane's carrier for the response,
the sibling parse as the only RX delivery path - no double delivery): R1
proves the carrier bidirectionally (AUTH), R2 (with `sta_ops=1`) reaches ASSOC.

## Deliverables

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the answer, the base-provenance proof, the four host-side gaps + fixes, the completion policy, verification, honest limits |
| [TABLES.md](TABLES.md) | the corrected g0 id6 wire map, the TX op decision table, the RX delivery decision table, the completion-event map, the fire-line knob table, the artifact pins |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the F1-closed line + `mgmt_tx=1 mgmt_rx=1` + the W-PD12C slot zero; R0 control / R1 AUTH / R2 ASSOC (+ the optional WPA2 rung); PASS markers, decision table, rollback |
| [patches/0001-mgmt-carrier-association.patch](patches/0001-mgmt-carrier-association.patch) | this lane's only delta vs the F1-closed source: 8 files / 23 hunks (the input `params->chan` fix, the lenient RX decode, the completion observer + status fallback, the mgmt counters in `cfg80211_status`, comment corrections) |
| [tools/build-mgmtcarrier.sh](tools/build-mgmtcarrier.sh) | the reproducible host build: pinned `beaconfix3` base + the two wifi-vapmac-fire deltas (both sha-pinned) + this patch, with every patched file sha-pinned and the baseline identity asserted |
| [tools/kat-mgmtcarrier.sh](tools/kat-mgmtcarrier.sh) | the single-lane artifact KAT: **29/29** pins (size/sha/params/vermagic/symbols/strings/source pins/patch sha + the gates run) |
| [tools/build-combined.sh](tools/build-combined.sh) | the **combined** build: F1-closed base + the two wifi-vapmac-fire deltas + this lane's patch + the sibling `wifi-rx-payload2` rx-parse patch (all sha-pinned; disjoint-file apply checked; no conflicts) |
| [tools/kat-combined.sh](tools/kat-combined.sh) | the **combined** artifact KAT: **33/33** pins + this lane's gates 147/147 + the sibling's 68/68 |
| [patches/COMBINED.md](patches/COMBINED.md) | the combined composition (patch shas, apply order, combined pins, the no-double-delivery knob rule) |
| [patches/0002-combined-vs-f1-closed.patch](patches/0002-combined-vs-f1-closed.patch) | the squashed record of the full delta F1-closed source -> combined tree (14 files; record only - the build applies the two original lane patches) |
| [tools/mgmtcarrier_gates_selftest.c](tools/mgmtcarrier_gates_selftest.c) | the device-free gate test: **147 checks, 0 failures** against the real `hi5622_mgmt_logic.c` + `h2d_frames.c` of the built tree |
| [tools/mgmtfire-check.sh](tools/mgmtfire-check.sh) | the box-side READ-ONLY `pre`/`post` PASS-marker verifier (dmesg + `cfg80211_status` + page/mask; no register writes) |
| [evidence/](evidence/) | build identity (incl. the `e63ebb62` baseline reproduction), gates output, KAT output, provenance |

## Artifact pins

| item | value |
| --- | --- |
| **`hi5622_wifi.combined.ko`** (the FIRE artifact) | **414,136 B** sha256 **`bbe3e0914112f1d63c94af3da0d4281083535e1337a4c52e28837d3d74ebb1c0`**, 76 params (75 + `rx_parse`) |
| `.combined` unstripped | 1,594,904 B sha256 `fbdddd053e9e55dbc79e1a515fd906593668fa01736f15523885c1a0d1882d90` |
| combined gates / KAT | 147/147 (this lane) + 68/68 (sibling) / **33/33** |
| `hi5622_wifi.ko` (single-lane form) | **409,708 B** sha256 **`4bbe0adb531492fa083abd3416263bc9b6f1be131b2b0a5bf4636d2cc17cfb5d`** (local artifact, `/home/shibbityshwab/mgmtcarrier/artifacts/`; never committed) |
| `.ko` unstripped | 1,571,840 B sha256 `feebcba58f7bdd7136033bf563608ed41b5eb9fadcf026554cd52b40d597bcbd` (path-dependent; the stripped form is the identity) |
| params | **75** (the F1-closed 75 + **no new param**; `mgmt_tx`/`mgmt_rx` defaults 0) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors; a clean-tree rebuild reproduces the exact artifact |
| device-free gates | **147/147** (this lane) |
| KAT | **29/29** |
| **baseline provenance** | firepack `beaconfix3` + the two wifi-vapmac-fire deltas (no lane patch) rebuilds the F1-closed artifact **`e63ebb62...444124`, 407,112 B, 75 params** byte-exactly on this host |
| corrected-carrier provenance | the pre-patch `hi5622_mgmt_logic.c/.h` are byte-identical to `../wifi-sibling-gpl/src/` (`bc30bea1...` / `05e7efc9...`) |

## Reproduce (host-only)

    cd opensource/docs/incoming
    sh wifi-mgmt-carrier/tools/build-mgmtcarrier.sh   # single-lane rebuild + re-pin
    sh wifi-mgmt-carrier/tools/kat-mgmtcarrier.sh     # 29/29 + gates 147/147
    sh wifi-mgmt-carrier/tools/build-combined.sh      # combined rebuild + re-pin
    sh wifi-mgmt-carrier/tools/kat-combined.sh        # 33/33 + 147/147 + 68/68

The artifact and every build product live under
`/home/shibbityshwab/mgmtcarrier/` (never `/tmp`).

## Safety

Inherited unchanged (the F1-closed line): host-only from this lane; one load
per fresh power-cycled boot; never `rmmod` after the CPU release; never write
CA `0x400392F0`; never read the RC misc window `0x10161000..0x1016ffff`;
never touch endpoint `0001:00:00.0`; page/state/mask anomaly -> power-cycle,
no retry. The one device write in the fire is the **W-PD12C slot zero**
(`bar0write3/4 0x407D0AEC 0`, verified before the AP plan; RAM only,
reversible by a power cycle) - it is the F1-closed line's own step, not new.
The probe/check script is read-only by construction.
