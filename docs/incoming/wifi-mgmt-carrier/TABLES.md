# TABLES - wifi-mgmt-carrier wire maps, decisions, pins

Evidence markers: **[V]** decoded from committed project sources / the vendor
module (never committed itself), **[V\*]** bench-fire truth, **[I]**
inference, **[U]** unknown. No vendor byte, firmware value or secret is
reproduced; the only byte dump below is the output of **our own builder** for
a documentation frame.

---

## T1 - the corrected management-TX carrier: raw HCC g0 / id 6 message [V]

Source of the decode: `../wifi-sibling-gpl/MGMT-CARRIER-CORRECTION.md` T1
(vendor `hmac_wpas_mgmt_tx` -> helper `0x3fe68` -> `hcc_msg_alloc` /
`hcc_msg_tx`). Implemented by `himg_build_hcc_mgmt_tx()` in
`hi5622_mgmt_logic.c`; every byte below is asserted by
`tools/mgmtcarrier_gates_selftest.c`.

### T1.1 12-byte HCC header (wire +0..+11)

| off | width | value | note |
| ---: | --- | --- | --- |
| +0x00 | u8 | `0x00` | group 0 = chip/HMAC group [V] |
| +0x01 | u8 | `0x01 \| (dst << 4)` | alloc nibble 1; **high nibble = dst/chip** [V] |
| +0x02 | u8 | VAP object byte 1 (0) | hdr2 |
| +0x03 | u8 | VAP id (0 = single AP VAP) | fb |
| +0x04 | u16 | total = 12 + 48 + frame_len | LE [V] |
| +0x06 | u16 | `6` | message id 6 (MGMT) [V] |
| +0x08 | u8 | `0` | fc/flags [V] |
| +0x09 | u8 | `hdr[1] >> 4` | hcc_msg_tx derives dst from hdr[1] [V] |
| +0x0A | u16 | `0x5a5a` | transport tag [V] |

### T1.2 48-byte device TX-control block (wire +0x0C..+0x3B)

| ctl off | width | value | note |
| ---: | --- | --- | --- |
| +0x00 | u16 | `frame_len - 24` | MPDU length excluding the 802.11 header [V] |
| +0x02 | u8 | `24` | header length the vendor assumes [V] |
| +0x06 | u8 | `3` | vendor flags (response/retry style) [V] |
| +0x08 | u8 | `(cookie & 0xf) << 4` | tx cookie nibble [V] |
| +0x09 | u16 | assoc/user id, or `0x0fff` when no station | [V] |
| +0x0B..0x2F | | zero | zeroed host cb prefix [V] |
| +0x30 (wire +0x3C) | | 802.11 frame, `frame_len` bytes | inline [V] |

Bounds the builder enforces (vendor host bounds): `26 <= frame_len <= 588`
(> 588 refused, <= 25 refused), frame control protocol 0 + type management.
The 1612-byte `HIMG_MAX_FRAME_TX` is only the provider send-buffer bound.

### T1.3 Canonical wire dump (our builder, documentation frame)

Auth response (30 B: FC `b0 00`, AP `02:00:68:69:35:01`, client
`02:11:52:aa:bb:cc`, status 0, one IE), `dst=0 band=0 cookie=3 user=0x0fff`:

```
00 01 00 00 5a 00 06 00 00 00 5a 5a   <- HCC header (total 0x005a = 90)
06 00 18 00 00 00 03 00 30 ff 0f ...  <- control: mpdu_len 6, hdr 24, flags 3, cookie 0x30, no-user 0x0fff
... zero to wire+0x3B
b0 00 3a 01 02 00 68 69 35 01 02 11 52 aa bb cc 02 00 68 69 35 01 10 00 00 00 01 00 00 00  <- frame at wire+0x3C
```

`h2d_frame_decode(H2D_VF_TRANSPORT|FIRMWARE|HANDLER)` accepts it as g0 id6 with
payload 48+30 = 78 B and a real firmware handler (`0x000601fd`, catalogue
Appendix A) - this is the exact validator `hi5622_frame_post()` runs
(gate test C). A mixed `dst`/`band` pair is refused (`H2D_EDST`), hence the
op sets `p.band = p.dst` from one value.

---

## T2 - the `.mgmt_tx` op decision table (hi5622_mgmt.c)

| # | condition | result |
| ---: | --- | --- |
| 1 | `!wiphy \|\| !wdev \|\| !params \|\| !cookie` or empty frame | `-EINVAL` |
| 2 | `mgmt_tx=0` (compiled default) | `-EOPNOTSUPP` **before any buffer/frame work** (unchanged; hostapd's registration gate still satisfied) |
| 3 | `mgmt_tx>1` | `-EOPNOTSUPP` |
| 4 | `wdev->iftype != AP` | `-EOPNOTSUPP` (the vendor STA offchannel branch is out of scope) |
| 5 | frame sanity (`himg_mgmt_frame_ok`) | `-EINVAL` |
| 6 | channel: `params->chan`, else the AP `wdev->links[].ap.chandef.chan`, else 0 | **NOT a refusal** - the g0 id6 carrier has no channel field; cfg80211 does not require one (this lane's fix) |
| 7 | provider cap `HI5622_FRAME_CAP_MGMT_TX` + builder present | `-EOPNOTSUPP`, `tx_refused++` |
| 8 | builder refusal (bounds/FC) | `tx_errors++`, builder errno |
| 9 | frame post gate: `allow_frames` budget, gap, armed/ACTIVE/released, H2D validator | post errno, `tx_errors++` |
| 10 | post consumed | `tx_posts++`, cookie = local sequence, `dev_info` line, **`cfg80211_mgmt_tx_status(ack=true)`** |

Cookies: the cfg80211 cookie is the local 32-bit post sequence; the 4-bit
vendor cookie (control block +8) is `seq & 0xf`; the station assoc/user id is
`hsop_sta_find(addr1)->aid` when the peer is in our table, else `0x0fff`.

---

## T3 - the RX delivery decision table (hi5622_mgmt_deliver, both receive paths)

| # | condition | action / counter |
| ---: | --- | --- |
| 1 | `mgmt_tx=1` and the frame is D2H g1 id3 with `syn_id` at payload+8 == `0x01F3` | count `tx_status_0x1f3`, ratelimited log **only** - never a cfg80211 status |
| 2 | strict `himg_parse_rx_mgmt()` succeeds | `rx_events++` |
| 3 | strict fails, not an id-13 frame (`-ENODATA`) | silent return |
| 4 | strict fails, `mgmt_rx=0` (default) | `rx_malformed++`, silent return - **legacy count-only path unchanged** |
| 5 | strict fails, `mgmt_rx=1`, lenient `himg_parse_rx_mgmt_relaxed()` succeeds | `rx_relaxed++`, `rx_events++`, ratelimited log with the info length as seen |
| 6 | lenient also fails | `rx_malformed++`, `rx_diag++`, one ratelimited raw-dump line (HCC header + RX-info prefix) |
| 7 | `mgmt_rx=0` after a decode | count only, return |
| 8 | cfg80211 not registered | return |
| 9 | `c->lock` busy (trylock) | `rx_busy++`, drop (never retry) |
| 10 | no AP wdev | `rx_no_wdev++` |
| 11 | freq unknown (lenient path) | use the AP operating channel, `rx_freq_fallback++` |
| 12 | deliver | `cfg80211_rx_mgmt(wdev, freq, rssi, frame, len)`; `rx_delivered++` |

The lenient decode keeps every transport check (tag, declared total == node
length, total > 60, frame bounds, management FC, full frame inside `avail`)
and drops only the two vendor-code-derived cross-checks: the RX-info u16
length equality and the channel band-plan check. Rationale: the M1 fire
(2026-11-29) delivered g1 id13 frames to the transport but produced **no**
`cfg80211_rx_mgmt` line while the handler is demonstrably in the artifact -
a hard cross-check on an unobserved vendor offset is a silent black hole.

---

## T4 - the completion event: vendor `0x01F3` [V / U]

| item | value | evidence |
| --- | --- | --- |
| vendor handler-table id | `0x01F3` (499) -> `hmac_mgmt_tx_event_status` | [V] sibling-gpl T1.4 |
| device->host family on this transport | D2H HCC **group 1 / id 3** generic config-syn; `syn_id` u16 at payload+0x08 | [V] committed `wifi-cfg80211` row "D2H config_syn (g1 id3)" |
| body layout after the syn_id | vendor handler logs a u32 / u8 / u16, but the body/envelope split is not pinned | **[U]** |
| status the driver reports | the **frame-post consumption** (coalesced H2D announce consumed) - a real local fact | this lane, per the correction's design |
| what the driver does with 0x01F3 | observer only: counter `tx_status_0x1f3` + ratelimited log of the raw prefix | this lane |

A later lane that pins the 0x01F3 body can switch `.mgmt_tx` to a real
per-frame status: the frame id would have to be carried in the request (the
vendor uses its own frame/cookie id, our carrier only echoes the 4-bit cookie
nibble), so the decode must land before the status wiring is useful.

---

## T5 - the `cfg80211_status` mgmt line (the fire readout)

```
mgmt: tx=%u rx=%u posts=%u refused=%u errors=%u tx_status_0x1f3=%u | rx_events=%u delivered=%u malformed=%u relaxed=%u busy=%u no_wdev=%u freq_fallback=%u diag_dumps=%u
```

* `tx/rx` = the `mgmt_tx`/`mgmt_rx` knobs; `posts` = frames posted through
  the corrected carrier; `delivered` = frames handed to `cfg80211_rx_mgmt`;
* `relaxed` > 0 means the strict vendor RX-info cross-check disagreed with the
  live layout (the lenient decode saved the delivery - record it);
* `malformed` > 0 with `relaxed` == 0 means both decoders refused: the
  `dev_warn_ratelimited` raw dump names the bytes;
* `tx_status_0x1f3` > 0 means the device *did* report TX completion events
  (the next lane's decode input).

---

## T6 - the fire-line knob table (see FIRE-RECIPE)

| knob | R0 control | R1 (AUTH) | R2 (ASSOC) |
| --- | --- | --- | --- |
| `mgmt_tx` | 0 | **1** | **1** |
| `mgmt_rx` | 0 | **0** (this lane's RX path off - the sibling `rx_parse` is the only delivery path) | **0** |
| `rx_parse` (combined artifact only) | 0 | **2** | **2** |
| `mgmt_filter` (this lane) | 0 | **1** | **1** |
| `sta_ops` | 0 | 0 | **1** |
| `eapol_rx` / `data_tx` | 0 / 0 | 0 / 0 | 0 / 0 (open AP; the WPA2 4-way is the optional R3) |
| everything else | the F1-closed turn-4 line verbatim (75 knobs live, 14-step plan, `ctx_create_band=1 vap_set_mac=1 chan_tx_cali=1 set_mode_event=1 vap_start_fsm_mode=1 vap_state_syn=1`, ch6 open AP) | same | same |

The single-lane artifact (no `rx_parse`) uses `mgmt_tx=1 mgmt_rx=1` instead;
the two RX delivery paths must never be enabled together (double
`cfg80211_rx_mgmt`). The combined artifact has 77 params (75 + `rx_parse`);
the single-lane has 75. Defaults are 0 on every knob.

---

## T8 - the management-frame RX filter: g0 id1 key 0x02EA [V]

| item | value |
| --- | --- |
| vendor host sender | `hmac_config_set_mgmt_frame_filters` @`0x57B8C`: stores `vap+0x180 |= bits`, then `hmac_config_send_event(vap, 0x02EA, 4, body)` -> `hcc_msg_tx` (device H2D) |
| WAL/ioctl entry | `wal_cfg80211_set_mgmt_frame_filter` @`0x128040` (cmd 0x02EA, 4 B via `wal_cfg80211_start_req`), reached from `wal_ioctl_set_mgmt_frame_filters` @`0x108624`; the cfg80211 `.mgmt_frame_register` (`wal_cfg80211_mgmt_frame_register` @`0x104634`) is a log-only stub |
| device message | HCC **g0 / id 1** config event, key `0x02EA`, 4-byte body; 32-byte wire (below) |
| firmware worker | Table A (CA `0x10C23C`) key `0x02EA` -> CA `0x49E54` (committed `wifi-datapath/tables/firmware-config-keys.md` row 60): `ldr r3,[body]; ldrh r2,[vap+0x188]; orrs; strh` |
| firmware consumer | CA `0x918EC` in the host-list enqueue routine (CA `0x914CC`, called from the RX delivery entry `0xBA092`): management frames only (`tst fc0,#0xc` == 0), `bit = (u16[vap+0x188] >> (fc0>>4)) & 1`, set -> mark `rxinfo[5]` bit5 |
| bitmap convention | **bit N = 802.11 management subtype N; set = the host wants it** - the same convention cfg80211 builds for `update_mgmt_frame_registrations` (`BIT(frame_type >> 4)` in `cfg80211_mgmt_registrations_update`) |
| hostapd AP union (example) | assoc 0x0, reassoc 0x2, probe-req 0x4, disassoc 0xa, auth 0xb, deauth 0xc, action 0xd -> **0x3C15** |

32-byte wire (asserted in the gates; our builder, key 0x02EA, bitmap 0x3C15):

```
00 01 00 00 20 00 01 00 00 00 5a 5a   <- HCC header: g0, alloc 1, total 32, id 1, tag
00 00 00 00 00 00 00 00               <- 8-byte token (zero: generic vendor builder)
ea 02 04 00                           <- key 0x02EA at wire+20, length 4 at wire+22
15 3c 00 00                           <- body: u16 bitmap LE at wire+24 + pad
00 00 00 00                           <- tail (hcc_msg_alloc-zeroed; not consumed)
```

The firmware dispatch (CA `0x43D58`) reads the key at wire+20, the length at
wire+22 and the body at wire+24; the frame passes the same
`h2d_frame_decode(H2D_VF_TRANSPORT|FIRMWARE|HANDLER)` validator as every other
provider frame (g0 id1 has a firmware handler).

---

## T9 - the turn-3 unicast-auth door: suspects answered + the decisive probe map

| # | suspect | verdict |
| ---: | --- | --- |
| (a) | `mac_res_set_mac_bitmap` @`0x30070` as a device-message path | **NEGATIVE** - host-side 64-bit MAC-resource allocator bitmap (`.LANCHOR0`); indirect-only references (ops-table pointers at file offsets `0x25AE90`, `0x26AE88`, `0x2ACA68`); no `hcc_msg_alloc`/`hmac_config_send_event`/`hcc_msg_tx` |
| (b) | pre-association per-user lookup | **not on this path** - the RX delivery entry `0xBA07E` resolves only the VAP (`0xFE578(0, hdr[3])`), then the enqueue `0x914CC`; mgmt branch consults only `[vap+0x188]` |
| (c) | address-filter bitmap near `+0x188` | **absent** - `+0x188` = subtype filter (u16), `+0x190` = the 6-byte MAC identity pointer, `+0x3E9` = SMAC chain-A enable, `+0x414/+0x494/+0x4AC/+0x4B0/+0x4B8` = VAP-start/enqueue records |
| (d) | AP MAC in the firmware's expected-address list | **YES, already** - key-0x0000 worker `0x840B4` writes `[vap+0x190]` (live P1) and, with `[vap+0x3E9]==2`, calls the chain-A encoder `0xBD038` -> SMAC chain-A words (live P3b `0x403FA0F0` = `0x68693501`); no second address message exists (key-0x0065 body has no MAC, sender @`0x15AFDC`) |

Conclusion: the door is **upstream of the host enqueue** - the MAC hardware's
RX classification/route (raw descriptor `+0x2A` bits 2-3: broadcast -> the
ordinary host route; unicast-to-VAP -> the vendor split-8 local-management
route, or no hand-off).

| probe (host phys) | meaning |
| --- | --- |
| `0x4082D8B0` dword | +0xCC0 entries (LE byte0), +0xCC1 descriptor stage (byte1 = the arrival datum) |
| `0x4082D8B4` dword | +0xCC5 cap drop (byte1) |
| `0x4082D8BC` dword | +0xCCC fwd-prep fail (byte0), +0xCCD rpt alloc (byte1), +0xCCE msg alloc/post (byte2) |
| `0x403FA0EC` / `0x403FA0F0` / `0x403FA0F4` | the SMAC chain-A address entry (sanity: `0x68693501` for the bench AP MAC) |
| `0x407C0380` / `0x407C0384` dwords | the PD11 witness counters (C0 split-8, C1 D2==0x40, C2 D2!=0x40, C3 client-mgmt-req, C4 forced, C5 arm) - only with the PD11 image |

Fix selection: counters move -> **PD11** (firmware redirect, built: `FIRMWARE.PD11.bin` sha `7d04e789...`, KAT 181/181); counters do not move -> a firmware RX-class patch (candidate probe sites `0x403B82CC` class word, `0x403FA0E8`/`0x403FA0FC` chain-record controls). No host message exists for this door.

---

## T10 - the Case C admission record: the firmware MAC address table [V]

| item | value |
| --- | --- |
| table | fw **CA `0x01067260`** = host phys **`0x4023F260`**, 12-byte entries, up to 128 slots (allocated by CA `0xB073A` over a 16-byte bitmap) |
| writer | `g0 id1 key 0x0000` (set_mac) worker **CA `0x840B4`** -> **CA `0xF4744`** (apply) |
| skip condition | `[vap+0x4B0] == 0` -> the worker logs fw error id **`0x25E`** and returns **without** writing the record (CA `0x8414A-0x84158`) |
| record builder | `{MAC[6] @ sp0; u16[vap+0x522] @ sp6; 1 @ sp8; [[vap+0x4B0]+1] @ sp9}` (0x16-byte stack record) |
| entry layout | `+0..3` = 0; `+4..5` u16 = `{bits1-2 role = [[vap+0x4B0]+1]; bit3 = 1 (VAP marker); bits4-15 = u16[vap+0x522] & 0xFFF}`; `+6..7` = MAC[0..1] BE; `+8..11` = MAC[2..5] rev16-pair (for `02:00:68:69:35:01`: bytes `00 02 01 35 69 68` at +6..+11) |
| record suppliers | key-0x0064 create worker **CA `0x449E4`**: `[vap+0x4B0] = u32[[0xA4FC8(...) + 0x1A00]]`, `[vap+0x4B4]`, `[vap+0x4B8] = band object` (CA `0x44BBC-0x44BC6`); lookup chain `0xFE578(0,msg[1]) -> 0x9438C(vap[1]) -> 0xBC726(msg[4]) -> 0xA4FC8(...)` |
| meaning | broadcast probes need no entry (they pass); **unicast to the VAP MAC is admitted only via this entry** - the Case C asymmetry; the record is host-message-supplied, so Case C is **not** a hardware ceiling unless the probe shows a correct entry and a drop |

| Case C probe (host phys) | expectation |
| --- | --- |
| `0x4023F260 + 12*n`, n=0..15 | an entry with `+6..11 = 00 02 01 35 69 68` |
| `[vap+0x4B0]` (fwram = `0x40000000+0x6B8000+VAP_CA`) | non-zero = lookup OK; **0 = skip condition** |
| `[vap+0x3E9]` | 2 (the branch precondition - live-verified) |
| `0x403FA0E8` / `0x403FA0FC` | chain-record control words |
| `0x403B82CC` | RC class word (live `0x4F2E`) |

---

## T11 - the create worker's admission-record gate (the Case-C root cause) [V]

The key-0x0064 create worker **CA `0x449E4`**, AP branch ([vap+4]==2), stores
`[vap+0x4B0]/[vap+0x4B4]/[vap+0x4B8]` (CA `0x44BBC-0x44BC6`) only after four gates:

| gate | CA | condition |
| ---: | ---: | --- |
| G-a | 0x44B10-0x44B3C | `[vap+4] == 2` (the create type; our AP body[0]=2) |
| G-b | 0x44B54-0x44B56 | the create helper's ctx/bank record `[sp+0x10] != 0` (stored to `[vap+0x4B4]`; beacon-variance A6 live `0x00119C0C`) |
| G-c | 0x44B6C-0x44B74 | `A4FC8([vap+2], body[0x12]) != 0` - `[vap+2]` must be 0; `body[0x12]` = band (`0 = 2.4 GHz`, `1 = 5 GHz`); returns `bandobj = table + 0x1B68*band` (2.4 GHz = `0x0015CA08`) |
| G-d | 0x44B7A-0x44B7C | `u32[bandobj+0x1A00] != 0` - **the band object's published word** |

On success: `[vap+0x4B0] = u32[bandobj+0x1A00]`, `[vap+0x4B8] = bandobj`,
`[vap+0x4B4] = [sp+0x10]`. The set_mac worker (CA `0x840B4`) then needs
`[vap+0x4B0] != 0` to write the admission record (CA `0xF4744`).

**Hypothesis (vendor parity):** the published word is set by the worker's own
band-list append (CA `0x44BF8-0x44C32`, after the store) or by the boot band
init - i.e. a band object is "published" only after a create/boot step binds it.
Our C2 binds **band 1** (`ctx_create_band=1`, the beacon-variance fix), the
plan's AP `vap_add` binds **band 0** and is the first 2.4 GHz create -> G-d
fails -> `[vap+0x4B0]=0` -> no admission record -> Case C.

| probe (host phys) | meaning |
| --- | --- |
| `0x40816408` = `u32[0x0015CA08+0x1A00]` | 2.4 GHz published word; 0 = G-d failed |
| `0x40817F70` = `u32[0x00165B70+0x1A00]` | 5 GHz published word (contrast) |
| `0x40814A1A` = `u8[0x0015CA08+0x12]` | 2.4 GHz band-VAP list count (must be 1) |
| `[vap+4]`, `[vap+2]`, `[vap+4B4]`, `[vap+4FC/500]` | G-a, G-c arg, G-b bank record |
| fw log `0x2CC` | the worker's band-object-resolve failure log |

Fix options: F1 driver sequence (publish 2.4 before the AP VAP create - blocked
by the band-list count==1 gate), F2 re-order (re-post vap_add + set_mac after
the AP start / after the publish; testable with the current artifact by
restarting hostapd, which re-runs .start_ap), F3 a 4-byte firmware patch at
CA `0x44B7C` (make the store fall back to the band object when the published
word is 0), F4 the ceiling statement only if the probe shows the published word
nonzero and `[vap+0x4B0]` still 0.

---

## T12 - the merged module (beaconvar2g + admission + mgmt/TX)

| item | value |
| --- | --- |
| artifact | `/home/shibbityshwab/mgmtcarrier/artifacts/hi5622_wifi.combined-admit.ko` **418,488 B** sha256 **`0cbc9e5702fc2c703f7073aba4a410a54ea3673507720142f1fb3ebbfead52d3`**, **79 params**, vermagic `6.18.60 SMP mod_unload ARMv7 p2v8` |
| unstripped | 1,608,904 B sha256 `1d20e8a888fdfbae6b6e782b528121e92486889a02c4d39c4ef4b9664891dd22` |
| build | `tools/build-combined-admit.sh` (five pinned inputs; 0 warnings/0 errors; clean-tree rerun reproduces) |
| KAT | `tools/kat-combined-admit.sh` **34/34** + gates 174/174 + sibling 68/68 |
| composition | base + deltas 0/1 (`f1fbf86f...`, `983434ed...`) + this lane (`1a7d4a4d...`) + rx-parse (`84d0b48b...`) + D1 (`3096452e...`); **no conflicts** |
| beaconvar2g | already inside the base via delta 0: 4/7 files byte-identical to the beaconvar patched tree, 3 supersets carrying all five functional markers |
| firmware (the role fix) | `/home/shibbityshwab/admitpatch/FIRMWARE.PD14.bin` 928,920 B sha256 `47809ab7565ae4240be6cb62a6f9aadd228bc2b25346162e59be82d99a69d264` (rollback PD4 `cfe24bfb...`) |
| knobs | 79 = 77 + `vap_add_body6` (2 = the create body byte the firmware copies to `u8[mctx+0x3E9]`) + `vap_wait_valid` (1 = the bounded create-continuation wait + admission probes) |
| fire | F1-closed R1 line + `vap_add_body6=2 vap_wait_valid=1`; PASS = beacon on air + admission rows + auth `0x0b` + hostapd authenticated (FIRE-RECIPE H11) |

---

## T7 - artifact pins and provenance

| item | value |
| --- | --- |
| **`hi5622_wifi.combined.ko`** (the FIRE artifact; + `wifi-rx-payload2` rx-parse delta) | **415,996 B** sha256 **`2d7287df256c1d2bae93aeab7c1ef572b8fa003a2a135e562a880fc1894a2fd3`** |
| `.combined` unstripped | 1,599,152 B sha256 `a9392ad68631c6eb8fd6ee8e59f20a572ac6e9a0a4e6e79cbe0221714dbe1527` (path-dependent) |
| combined params / vermagic | **77** (75 + `mgmt_filter` + `rx_parse`; no base parameter changed) / `6.18.60 SMP mod_unload ARMv7 p2v8` |
| combined parsed-file pins | this lane's 9 + the sibling's 6 (hcc.c `3df68b47...`, Kbuild `6f3c36b4...`, `hi5622_rx_parse*.{c,h}` = `wifi-rx-payload2/src`) |
| combined gates / KAT | 174/174 (this lane) + 68/68 (sibling) / **36/36** (`tools/kat-combined.sh`) |
| combined composition | `patches/COMBINED.md`; squashed record `patches/0002-combined-vs-f1-closed.patch` sha256 `3b1076423c5e969bacaec599b18cf118930f87e1145b66f1d8bf8d31b5f93716` (14 files) |
| `hi5622_wifi.ko` (single-lane) | 411,568 B sha256 `cba8b73cb9e92c5d58b05a7e07743e55e551cbe76e3b7026587ff47893096dbf` |
| `.ko` unstripped | 1,576,084 B sha256 `e5ee1f5dc336195775901332390347ddefa342522bc5b30c28262df5e539421f` (path-dependent) |
| params / vermagic | 76 (75 + `mgmt_filter`) / `6.18.60 SMP mod_unload ARMv7 p2v8`, depends cfg80211 |
| imported cfg80211 symbols | 8 total, includes `cfg80211_rx_mgmt_ext`, `cfg80211_mgmt_tx_status_ext` |
| defined (unstripped) | `hi5622_mgmt_op_tx`, `hi5622_mgmt_op_update_regs`, `hi5622_mgmt_deliver`, `hi5622_mgmt_status`, `himg_build_hcc_mgmt_tx`, `himg_build_mgmt_filter`, `himg_parse_rx_mgmt`, `himg_parse_rx_mgmt_relaxed` |
| lane patch | `patches/0001-mgmt-carrier-association.patch` sha256 `1a7d4a4d15bc408c1346f770dbc4ec5cbb04493b422559a3a8f0152b8b7011cb`, 9 files, 26 hunks |
| base tree | `/home/shibbityshwab/firepack/_basetrees/beaconfix3-build` |
| deltas 0/1 | `../wifi-vapmac-fire/patches/0000-beaconvar-series-snapshot.patch` (`f1fbf86f...`), `0001-vapmacfire.patch` (`983434ed...`) |
| **baseline identity** | base + deltas 0/1 (no lane patch) => F1-closed `e63ebb62...444124`, 407,112 B, 75 params (rebuilt on this host) |
| **carrier provenance** | pre-patch `hi5622_mgmt_logic.c` = `bc30bea1...` = `../wifi-sibling-gpl/src/hi5622_mgmt_logic.c`; `.h` = `05e7efc9...` = the sibling's |
| device-free gates | 174 checks / 0 failures (real `hi5622_mgmt_logic.c` + `h2d_frames.c`) |
| KAT | single-lane 34/34; combined 36/36 |
