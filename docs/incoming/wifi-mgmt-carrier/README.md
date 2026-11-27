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
4`. The result is the single-lane artifact **411,568 B sha256
`cba8b73cb9e92c5d58b05a7e07743e55e551cbe76e3b7026587ff47893096dbf`, 76 params**
(the F1-closed 75 + the new `mgmt_filter` knob, default 0 = no device write),
device-free gates **174/174**, KAT **34/34** - and, **combined** with the
sibling `wifi-rx-payload2` lane's g1 id13 decode (`rx_parse`, file-disjoint
delta), the fire artifact **415,996 B sha256
`2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3`, 77 params**
(75 + `mgmt_filter` + `rx_parse`), gates **174/174 + 68/68**, combined KAT
**36/36**, no patch conflicts.

**Turn-2 (bench): the unicast pre-association gate.** The corrected carrier's
bench rung proved the probe exchange at scale (4x g1 id13 probe requests ->
hostapd -> 4x probe responses transmitted) but the client's **auth frames were
never delivered**: broadcast probes pass, unicast auth to the AP MAC is
filtered. The decode of the missing host step: the vendor's cfg80211
management-frame registration reaches the device as a **group-0 / id-1 config
event, key `0x02EA`, body = a u16 management-subtype pass bitmap** (vendor
`hmac_config_set_mgmt_frame_filters` @`0x57B8C` -> `hmac_config_send_event` ->
`hcc_msg_tx`; the firmware worker CA `0x49E54` ORs it into the VAP object
`+0x188`; the host-list enqueue CA `0x918EC` tests `(filter >> subtype) & 1`).
Our driver never sent it (the firmware filter was 0), and the vendor's own
`.mgmt_frame_register` op is a log-only stub - the filter was programmed
through a private ioctl. This lane implements
`.update_mgmt_frame_registrations` (the 6.18 callback) and translates the
cfg80211 bitmap into that vendor frame behind **`mgmt_filter=1`** (default 0 =
the module stays H2D-inert).

The fire uses the combined module with
**`mgmt_tx=1 mgmt_rx=0 rx_parse=2 mgmt_filter=1`**: this lane's carrier for
the response, the sibling parse as the only RX delivery path (no double
delivery), and the filter programming. R1 = the client completes **AUTH**
(auth frames delivered + auth response transmitted + hostapd
`IEEE 802.11: authenticated`), R2 (with `sta_ops=1`) reaches **ASSOC**.

**Turn-3 (bench): the filter lands but is not the unicast gate.** The 0x02EA
filter posted with the auth bit (`0x1c15 -> 0x3c15`) and the client's auth still
timed out (probes only, subtype 0x04). The follow-up decode (REPORT sec 3c,
`evidence/AUTH-RX-DECODE.txt`) closes the obvious suspects: `mac_res_set_mac_bitmap`
is a **host-side MAC-resource allocator bitmap with no device-message path**
(negative); the AP MAC **is** in the firmware's address list (identity
`[vap+0x190]` + SMAC chain-A entry `0x68693501`, live-verified; the key-0x0000
message we send programs it); the host-delivery enqueue resolves only the VAP
(no per-user lookup); and the `+0x188` block holds only the subtype filter. The
door is therefore **upstream of the host enqueue**: the MAC hardware's RX
classification/route (broadcast -> ordinary host route; unicast-to-VAP -> the
vendor split-8 local-management route, or no hand-off at all). The next action is
a **read-only decisive probe** (`tools/authrx-probe.sh`, FIRE-RECIPE H9): if the
band0 RX counters move during the auth attempt the fix is **PD11** (already
built, `FIRMWARE.PD11.bin` `7d04e789...`, KAT 181/181); if they do not, the door
is a firmware RX-class patch (candidate sites named). No new driver artifact is
needed for this step.

**Turn-4 (bench): Case C - the admission record.** The H9 probe verdict was
Case C: the client did send the auth, the box's band0 RX counters stayed
`+0xCC0=15`/`+0xCC1=15`, the PD11 witnesses were 0 and the chain-A words were
intact -> the MAC never handed the frame to the firmware. The follow-up decode
(REPORT sec 3d, TABLES T10) localized the unicast admission gate: it is a
**firmware-maintained 12-byte MAC address-table record** (CA `0x01067260` = host
phys `0x4023F260`) that the `set_mac` worker (CA `0x840B4`) applies via CA
`0xF4744` **only when `[vap+0x4B0] != 0`**; the record is supplied by the
**create + set_mac host messages** (`[vap+0x4B0]` comes from the create worker
CA `0x449E4`'s band-record lookup). Broadcast probes need no entry - the exact
Case C asymmetry. So this is **not a hardware ceiling yet**: the next bench
access runs the Case C probe block in `tools/authrx-probe.sh` (C1 the address
table entry for our MAC, C2 `[vap+0x4B0]`, C3 the VAP record fields, C4 the chain
controls `0x403FA0E8`/`0xFC`, C5 the class word `0x403B82CC`, C6 the fw log id
`0x25E`); entry absent + `[vap+0x4B0]==0` means a host-message fix in the create
body, and only a correct entry that still drops raises the ceiling statement.

**Turn-5 (probe): the create-worker gate.** The Case-C probe confirmed
`[vap+0x4B0] == 0` (the admission table all zero). The follow-up decode (REPORT
sec 3e, TABLES T11) pinned the reason: the key-0x0064 create worker (CA
`0x449E4`) stores `[vap+0x4B0]` only after four gates, the last being the band
object's **published word** `u32[bandobj+0x1A00] != 0`; our C2 binds band 1
(`ctx_create_band=1`) while the plan's AP `vap_add` (band 0) is the **first**
2.4 GHz create, so the published word is still 0 and the store is skipped - the
set_mac worker then skips the admission record (Case C). The vendor's boot
brings both bands up first, which is the parity gap. `tools/authrx-probe.sh`
now carries the CASE C-2 block (published words `0x40816408`/`0x40817F70`, list
count `0x40814A1A`, the gate inputs, fw log `0x2CC`); FIRE-RECIPE **H10** holds
the read-only probe and the **F2 re-order test** (restart hostapd re-runs
`.start_ap`: the second `vap_add` sees the published band and the following
`set_mac` writes the record) - testable with the current artifact, no byte edit
before the probe.

**Turn-6 (merged build): beaconvar2g + admission + mgmt/TX in ONE module.**
The merged artifact is **418,488 B sha256
`0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`, 79 params**
(77 combined + `vap_add_body6` + `vap_wait_valid`), byte-identical to the
wifi-fw-admit lane's D1 artifact, built from five pinned inputs: the firepack
beaconfix3 base + the two wifi-vapmac-fire deltas (which **already carry the
beaconvar2g 2.4 GHz determinism series** - 4 of its 7 files byte-identical, the
other 3 strict supersets with all five functional markers) + this lane's mgmt
delta + the sibling rx-parse delta + the D1 delta. **No conflicts.** The fire
line is the F1-closed R1 line + `vap_add_body6=2 vap_wait_valid=1`, with
`ctx_create_band=1` unchanged (the beaconvar2g series adds no new knob), and the
PD14 firmware (the role fix). PASS = the beacon on air + the admission rows
(`+4..5 = 0x0200000B`, MAC `00 02 01 35 69 68`) + the client's auth subtype
`0x0b` + hostapd authenticated. Full pins and line: `evidence/MERGED-BUILD.txt`,
FIRE-RECIPE **H11**.

## Deliverables

| file | content |
| --- | --- |
| [REPORT.md](REPORT.md) | the answer, the base-provenance proof, the four host-side gaps + fixes, the completion policy, verification, honest limits |
| [TABLES.md](TABLES.md) | the corrected g0 id6 wire map, the TX op decision table, the RX delivery decision table, the completion-event map, the fire-line knob table, the artifact pins |
| [FIRE-RECIPE.md](FIRE-RECIPE.md) | the F1-closed line + `mgmt_tx=1 mgmt_rx=1` + the W-PD12C slot zero; R0 control / R1 AUTH / R2 ASSOC (+ the optional WPA2 rung); PASS markers, decision table, rollback |
| [patches/0001-mgmt-carrier-association.patch](patches/0001-mgmt-carrier-association.patch) | this lane's only delta vs the F1-closed source: 9 files / 26 hunks (the input `params->chan` fix, the lenient RX decode, the completion observer + status fallback, the mgmt counters in `cfg80211_status`, comment corrections) |
| [tools/build-mgmtcarrier.sh](tools/build-mgmtcarrier.sh) | the reproducible host build: pinned `beaconfix3` base + the two wifi-vapmac-fire deltas (both sha-pinned) + this patch, with every patched file sha-pinned and the baseline identity asserted |
| [tools/kat-mgmtcarrier.sh](tools/kat-mgmtcarrier.sh) | the single-lane artifact KAT: **34/34** pins (size/sha/params/vermagic/symbols/strings/source pins/patch sha + the gates run) |
| [tools/build-combined.sh](tools/build-combined.sh) | the **combined** build: F1-closed base + the two wifi-vapmac-fire deltas + this lane's patch + the sibling `wifi-rx-payload2` rx-parse patch (all sha-pinned; disjoint-file apply checked; no conflicts) |
| [tools/kat-combined.sh](tools/kat-combined.sh) | the **combined** artifact KAT: **36/36** pins + this lane's gates 174/174 + the sibling's 68/68 |
| [patches/COMBINED.md](patches/COMBINED.md) | the combined composition (patch shas, apply order, combined pins, the no-double-delivery knob rule) |
| [patches/0002-combined-vs-f1-closed.patch](patches/0002-combined-vs-f1-closed.patch) | the squashed record of the full delta F1-closed source -> combined tree (14 files; record only - the build applies the two original lane patches) |
| [tools/mgmtcarrier_gates_selftest.c](tools/mgmtcarrier_gates_selftest.c) | the device-free gate test: **147 checks, 0 failures** against the real `hi5622_mgmt_logic.c` + `h2d_frames.c` of the built tree |
| [tools/mgmtfire-check.sh](tools/mgmtfire-check.sh) | the box-side READ-ONLY `pre`/`post` PASS-marker verifier (dmesg + `cfg80211_status` + page/mask; no register writes) |
| [tools/build-combined-admit.sh](tools/build-combined-admit.sh) | reproducible build of the MERGED module (five pinned inputs; reproduces 418,488 B / `0cbc9e57...` / 79 params) |
| [tools/kat-combined-admit.sh](tools/kat-combined-admit.sh) | the merged module's KAT: **34/34** pins/params/knobs/symbols/tree/deltas/gates |
| [patches/0003-d1-vapwait-delta.patch](patches/0003-d1-vapwait-delta.patch) | the wifi-fw-admit lane's D1 delta recorded (vap_add_body6 + vap_wait_valid; sha `3096452e...`) |
| [tools/authrx-probe.sh](tools/authrx-probe.sh) | the turn-3 READ-ONLY unicast-auth probe: band0 RX arrival/drop counters + the SMAC chain-A address entry + the PD11 witnesses, before/after the client auth attempt |
| [evidence/AUTH-RX-DECODE.txt](evidence/AUTH-RX-DECODE.txt) | the turn-3 decode: the host allocator negative, the address-entry proof, the enqueue path, and the verdict tree |
| [evidence/](evidence/) | build identity (incl. the `e63ebb62` baseline reproduction), gates output, KAT output, provenance |

## Artifact pins

| item | value |
| --- | --- |
| **`hi5622_wifi.combined-admit.ko`** (the MERGED FIRE artifact: beaconvar2g + admission + mgmt/TX) | **418,488 B** sha256 **`0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**, 79 params |
| **`hi5622_wifi.combined.ko`** (the turn-2 fire artifact) | **415,996 B** sha256 **`2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3`**, 77 params (75 + `mgmt_filter` + `rx_parse`) |
| `.combined` unstripped | 1,599,152 B sha256 `a9392ad68631c6eb8fd6ee8e59f20a572ac6e9a0a4e6e79cbe0221714dbe1527` |
| combined gates / KAT | 174/174 (this lane) + 68/68 (sibling) / **36/36** |
| `hi5622_wifi.ko` (single-lane form) | **411,568 B** sha256 **`cba8b73cb9e92c5d58b05a7e07743e55e551cbe76e3b7026587ff47893096dbf`** (local artifact, `/home/shibbityshwab/mgmtcarrier/artifacts/`; never committed) |
| `.ko` unstripped | 1,576,084 B sha256 `e5ee1f5dc336195775901332390347ddefa342522bc5b30c28262df5e539421f` (path-dependent; the stripped form is the identity) |
| params | **76** (the F1-closed 75 + `mgmt_filter`; `mgmt_tx`/`mgmt_rx`/`mgmt_filter` defaults 0) |
| vermagic | `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| build | 0 warnings, 0 errors; a clean-tree rebuild reproduces the exact artifact |
| device-free gates | **174/174** (this lane) |
| KAT | **34/34** |
| **baseline provenance** | firepack `beaconfix3` + the two wifi-vapmac-fire deltas (no lane patch) rebuilds the F1-closed artifact **`e63ebb62...444124`, 407,112 B, 77 params** byte-exactly on this host |
| corrected-carrier provenance | the pre-patch `hi5622_mgmt_logic.c/.h` are byte-identical to `../wifi-sibling-gpl/src/` (`bc30bea1...` / `05e7efc9...`) |

## Reproduce (host-only)

    cd opensource/docs/incoming
    sh wifi-mgmt-carrier/tools/build-mgmtcarrier.sh   # single-lane rebuild + re-pin
    sh wifi-mgmt-carrier/tools/kat-mgmtcarrier.sh     # 34/34 + gates 174/174
    sh wifi-mgmt-carrier/tools/build-combined.sh      # combined rebuild + re-pin
    sh wifi-mgmt-carrier/tools/kat-combined.sh        # 36/36 + 174/174 + 68/68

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
