# A3 — the "old-era auth delivery" regression: FALSIFIED (the 86-B post is a 26-byte deauth, not an auth response)

**Agent:** a3-regression (Track A-3, shared task task-7). **Date:** 2026-12-02.
**Mode:** HOST-ONLY artifact forensics. No device contact, no git, no writes outside
`opensource/docs/incoming/wifi-emission-control/next/trackA/`.
**Writes:** this file + `A3-claims.json` (the shared `claims.json` in this directory already belongs to
A1 and was NOT touched; the Lead should merge `A3-claims.json` into it).
**Question:** REPORT §63-69 / EV-413 claim that the earlier era delivered the client's UNICAST auth to the
host (the 86-B `g0 id6` post at fire 4), i.e. that the current stockparity lineage regressed. Substantiate
or falsify, and name the RX-relevant difference.

Grades: **[V]** re-derived this operation from a named local artifact (regen in §11); **[V\*]** a committed
lane/bench datum (ledger/REPORT/bench file, cited); **[I]** inference; **[U]** unknown / needs a device read.

---

## THE ANSWER (one paragraph)

**Falsified. There is no old→new regression in unicast-auth delivery: the unicast auth was never delivered
in any recorded era.** The "86-B auth-response post" is a **26-byte deauthentication frame**, not a 30-byte
authentication response: the carrier is 12-B HCC header + 48-B TX control + inline frame, so 86 B = a 26-B
frame (deauth/disassoc) and an auth response would be a **90-B** post. The decisive artifact is
`build/evidence-bench-gates/2026-11-29-r1-mgmt.txt`: on the R1 fire the only delivered management frame was
the client's **probe request (subtype 0x04)**, and hostapd's two replies are logged with their subtypes - the
86-B post is **0x0c len 26 (deauth)** and the 252-B post is **0x05 len 192 (probe response)**. The companion
R1b artifact (`2026-11-29-r1b-auth-filter.txt`) measured the client's auth attempt directly: three auth TXs
from the client, **no subtype 0x0b** delivery, the `g1 id13` count frozen at the 4 probes. Every subsequent
era shows the same asymmetry: on 2026-11-30 the old-numbering fires (modules 8d277f28 class) delivered **no
mgmt frame at all** to cfg80211 (zero `mgmt RX delivered`/rx_parse lines in all 40+ Nov-30 UART captures),
and on 2026-12-02 the stockparity fires deliver the probes (subtype 0x04) but never the auth
(`ap-mlme wire: rx queued=0`; round247 `rx_delivered=6` = probes only). What changed between the eras is
(a) **probe** delivery (old-era association fires delivered nothing to cfg80211; current delivers probes) and
(b) the **answering path** (hostapd AP SME then, in-driver `ap_mlme=1` now) - neither is an auth-delivery
regression. The residual is a **never-worked firmware/MAC RX forwarding path** for the client's unicast auth.
The `86-B auth response` text is a misreading that propagated from REPORT §44.2 into §69.1, EV-390, EV-395
and EV-413; it must be corrected, and EV-413's "the earlier association era had the auth reaching the host"
must be retracted before it drives another fire.

---

## 1. The misread, with exact lines

### 1.1 The origin (2026-11-29, before the old-numbering rounds)

`build/evidence-bench-gates/2026-11-29-r1-mgmt.txt` (verbatim, 1220 B):

```
  cfg80211: mgmt RX delivered (subtype 0x04 ch 6 2437 MHz rssi -84 len 42) to the AP wdev   <- the client's PROBE REQUEST reached hostapd
  frame post 'mgmt_tx': g0 id6 total 86 B ... producer 0x0f->0x10                               <- hostapd TX 1
  cfg80211: mgmt TX posted (subtype 0x0c len 26 ch 6 cookie 1, corrected g0 id6 carrier)
  frame post 'mgmt_tx': g0 id6 total 252 B ... producer 0x10->0x11                              <- hostapd TX 2
  cfg80211: mgmt TX posted (subtype 0x05 len 192 ch 6 cookie 2, corrected g0 id6 carrier)       <- the PROBE RESPONSE (192 B)
=> THE RX->HOSTAPD->TX CHAIN WORKS (the first genuine AP<->client management exchange)
the hostapd_cli control socket was empty (the ctrl_interface path) and the client stayed "connecting"
```

**The 86-B post is explicitly decoded there: subtype 0x0c, len 26 - a deauthentication.** The 252-B post is the
probe response (subtype 0x05 len 192; 12+48+192 = 252). No authentication response (subtype 0x0b, 30 B, 90-B
post) exists in the record.

### 1.2 The misreading in the lane

* REPORT §44.2 (line 1725): "**`frame post 'mgmt_tx': g0 id6 total 86 B ... posted`** - hostapd generated
  the auth response and the driver transmitted it through the corrected carrier."  - misread.
* REPORT §69.1 (line 2390): "t=56.326 the client's auth -> `frame post 'mgmt_tx': g0 id6 total 86 B ...
  posted`" - misread (the frame is not an auth response; the client's auth was never delivered).
* EVIDENCE-INDEX EV-390 (line 268): "POSTS the 86-B **auth response**" - misread.
* EVIDENCE-INDEX EV-395 (line 273): "the client's mgmt_tx at t=56.326" - misread frame identity.
* EVIDENCE-INDEX **EV-413** (line 308): "The earlier association era had the auth reaching the host (§44),
  so the stockparity lineage regressed or differs; the next discriminator is ap_mlme=0" - **the regression
  premise of this task; now falsified.**
* The current fire wrapper carries the same premise as a code comment
  (`build/assoc-final-fire-lineA.sh:51-53`, ROUND 228: "0 = hostapd handles auth/assoc - the earlier
  association-era path that delivered the client's auth") - should be corrected.

### 1.3 The correct old-era reading (the auth gate was already known on 2026-11-29)

* `build/evidence-bench-gates/2026-11-29-r1b-auth-filter.txt`: "the client's auth (THE GATE): the host
  driver log: 'wlan0: send auth to 02:00:68:69:35:01 (try 1..3/3)' then 'authentication timed out' ... THE
  BOX: the g1 id13 count stayed 4 (the probes only); NO subtype 0x0b received/delivered => THE UNICAST AUTH
  FRAMES ARE FILTERED at the firmware/MAC RX (the broadcast probes pass)."
* Ledger 2026-11-29 05:50 (mem-entries.md:28820) records the same R1b conclusion; 06:50 (28822) the auth-filter
  fire (0x1c15 -> 0x3c15 incl. the auth bit) still failed; **07:20 (28824) H9 CASE C: the box's P-F4
  (0x00BF0F0F) did NOT move across the client's auth; the PD11 witnesses stayed 0 => the MAC hardware drops
  the auth before the RX counters.**
* So the "hostapd received the auth" claim was never supported. It was created by re-reading the 86-B post
  (already decoded as a deauth in R1) as an auth response one day later.

---

## 2. The wire-math proof (why 86 B cannot be an auth response)

| fact | value | source / grade |
| --- | --- | --- |
| mgmt-TX carrier | 12-B HCC header + 48-B device TX control + inline 802.11 frame | `hi5622_mgmt_logic.h` HIMG_HCC_HDR_LEN=12, HIMG_MGMT_TX_CTL_LEN=48, HIMG_MGMT_TX_FRAME_OFF=60; MGMT-CARRIER-CORRECTION.md §T1.2/T1.3 [V] |
| 802.11 auth frame | 24-B header + 6-B body (algo 2 + seq 2 + status 2) = **30 B** -> post **90 B** | IEEE 802.11 fixed field layout [V] |
| 802.11 deauth / disassoc | 24-B header + 2-B reason = **26 B** -> post **86 B** | 802.11 [V] + the r1-mgmt decode (0x0c len 26) [V\*] |
| running cross-check | probe response len 192 -> post **252 B** (12+48+192); current-era probe response len 178 -> post **238 B** | r1-mgmt line [V\*]; `build/uart-logs/20261202T092157Z-uart-fire-lineA.log:986` "total 238 B" [V] |
| fire-4 post | "g0 id6 **total 86 B** ... posted" -> frame length **26 B** | `build/uart-logs/20261130T030648Z-uart-fire-ctl.log:269` (and `:1178`), `20261130T015049Z-...:837` [V] |

Conclusion: the fire-4 86-B post carries a 26-B management frame - a deauth-class frame - and **cannot be an
authentication response**. The only fully decoded instance of the 86-B post (R1, same carrier, same 12+48
layout) is exactly `subtype 0x0c len 26` [V].

Open detail [U]: what hostapd's deauth was answering in the fire-4 boot (the R1 fire shows it following a
delivered probe request; the fire-4 morning rung's probe-delivery log line is absent because the old tree's
cfg80211 delivery path did not log/deliver on that build - see §4.3). It does not affect the verdict: a
26-B deauth is not auth RX evidence.

---

## 3. Old-era artifacts: what survives, what is lost

| artifact | status | path / value | grade |
| --- | --- | --- | --- |
| fire-4 evidence the REPORT cites | **LOST** | `/tmp/assoc-vaf4.out` (ledger 2026-11-30 10:00, mem-entries.md:29368); `/tmp` was reused by the 2026-12-02 session | [V] (`ls /tmp`) |
| old-era fire logs (fire 2/3/4 host side) | **OVERWRITTEN** | wave dir `build/linux-kbuild/waves/round249-assoc-vaparray-fire/` - content mtime 2026-11-30 22:14 (a later fire), the morning fire.log/box-out.log/client.log/supplicant.log replaced | [V] (ls -la) |
| **device console (UART) captures from the old fires** | **SURVIVE** | `build/uart-logs/20261130T015049Z-uart-powercycle-watch2.log` (fire 2: mgmt_tx 86 B at line 837 t=57.231; `vap_array_fix` at 860 t=61.429; g1 id13 at 896-900 t=70.55); `build/uart-logs/20261130T030648Z-uart-fire-ctl.log` (fire-4 class: boot A `start_ap vap-array fix` line 255 t=49.936, mgmt_tx 86 B line 269 t=50.126, g1 id13 lines 285-291/305-317; boot B lines 1165/1178); also 20261130T032002Z/032931Z/033923Z/035339Z/040743Z/042150Z/043146Z/052518Z... all show the same 86-B post | [V] |
| old-era module (fire 4) | **LOST** | ledger 2026-11-30 09:50 (mem-entries.md:29366): module sha `8d277f28...`, 1,448,396 B, 65 params. A full search for that size/sha finds nothing (the same artifact-loss as the round-89 module, ledger 2026-11-29 15:45). | [V]/[V\*] |
| later rebuild of the old tree (persisted) | survives | `build/assoc-build-tree/hi5622_wifi.ko` = `build/assoc-build-artifacts/hi5622_wifi.mgmttx-vapfix.ko`: **1,549,472 B sha256 `4ae8844fbe47eb1b9bd0285bc6476d561400baf0d35c6f3584c25f7aae32b90b`, 74 params, mtime Nov 30 18:29** - a LATER revision (has keepalive/relay code from rounds 62-82) | [V] |
| old-era box rung | survives as a later revision | `build/final-assoc-box.sh` (mtime Nov 30 17:08) and `build/assoc-final-fire.sh` (Nov 30 19:32); the fire-4-era revisions are not preserved | [V] |
| the r1-mgmt / r1b benchmark evidence | survives | `build/evidence-bench-gates/2026-11-29-r1-mgmt.txt`, `...-r1b-attempt1.txt`, `...-r1b-auth-filter.txt` (1220/820/1024 B) | [V] |

**Consequence for evidence rules:** the REPORT §69.1 timestamp t=56.326 is not in any surviving capture (the
nearest surviving fire-4-class boot has the fix at t=49.936 / mgmt_tx at 50.126, or 41.026/41.207 on the second
boot); the claim can only be judged by the frame/post identity, which is decided above.

---

## 4. Old-era configuration (reconstruction)

### 4.1 Module lineage

* Base tree: `/home/shibbityshwab/firepack/_basetrees/wifi-image-3-module` - the emission-era base that
  already carries `himg_build_hcc_mgmt_tx` (g0 id6 carrier) [V].
* Corrections: the sibling-gpl mgmt-carrier patch
  (`opensource/docs/incoming/wifi-sibling-gpl/patches/0001-mgmt-tx-hcc-g0id6-carrier.patch`) and the
  association patches (REPORT §44.2: the final association tree rebuilt against the luofu 6.18.60 KDIR)
  [V\*].
* Fire-4 module: sha `8d277f28...`, 1,448,396 B, **65 params** (ledger 2026-11-30 09:50) [V\*]; artifact
  lost [V].
* Params present in the persisted old tree (later revision): `mgmt_tx`, `mgmt_rx`, `rx_poll_ms`,
  `keepalive_ms`, `vap_fix_auto`; **absent: `ap_mlme`, `rx_parse`, `mgmt_filter`, `stock_parity`**
  (grep of `build/assoc-build-tree/*.c`) [V]. Fire 4 has `vap_fix_auto=1` (auto-fix inside start_ap,
  REPORT §68.2) [V\*].
* Firmware: **FIRMWARE.PD4.bin**, uploaded by the module at load
  (`build/uart-logs/20261130T030648Z-...:94`: "upload hi_wifi/FIRMWARE.PD4.bin: 928920 bytes"), same image
  as the current default fire [V].

### 4.2 Rung (class reconstructed from the persisted later revision; the exact fire-4 line is lost)

`build/final-assoc-box.sh` line 9-16 (the insmod class): `fw_path=hi_wifi/$FW wifi_block_path=...`
`allow_frames=256 frame_gap_ms=100 h2d_send_budget=10 vap_start_first=1 vap_start_mode=1 beacon_vap_start=1`
`vap_start_module=0 scan_dwell_ms=60 hcc_poll_ms=5 mgmt_diag=0 rx_enable=1 beacon_static=1 wpa_keys=1`
`sta_join=0 ht_mode=0 vht_cap=0 band_vendor=0 scan_band_cfg=0 txq_publish=1 cfg80211_auto=1`
`base_mac=06:05:04:03:02:00 keepalive_ms=15000 rx_poll_ms=20 vap_two_cycle=3 mgmt_tx=1 mgmt_rx=1 sta_ops=1`
`data_tx=1 eapol_rx=1` (+ `vap_fix_auto` in the fire-4 build; the persisted script has the auto-fix
commented as driver-internal, lines 37-40). Order (persisted script): insmod -> explicit boot ladder
(prepare/upload/verify/seed/hcc_arm/hcc_loop/release 0x5A5A) -> wiphy wait -> `interface add type __ap`
**before** C2 -> `h2d_ctx_create` TYPE 1 -> `h2d_txq_sync72` -> cali_send -> `ip link set up` -> DP
rings (dp_probe/dp_setup/dp_mac_tail_init/dp_txq_sync/dp_rx_arm) -> hostapd WPA2 the auto-fix (inside
start_ap for fire 4) -> client phase. AP MLME: **hostapd AP SME** (no `ap_mlme` param in the tree; the
driver advertises `mgmt_stypes AP rx=0x3c15`, UART lines 64/84) [V].
* Client phase: host USB `wlan0` wpa_supplicant, WPA2-PSK SSID `cudy-ap-test`, started **before** the AP
  and retried; the wrapper polled `iw link` and grep'ed hostapd "authenticated" (the host-side logs are the
  lost /tmp ones) [V\*].

### 4.3 What the old-era console actually shows about RX

* No `mgmt RX delivered` and no `rx_parse` line exists in **any** of the 40+ `build/uart-logs/20261130*.log`
  captures (grep) [V]: the 2026-11-30 association-tree module did not hand management frames to cfg80211 on
  those boots (the tree's RX parser is strict: `info_len == frame_len` at payload+17 and a full RX-info
  block are required - `hi5622_mgmt_logic.c himg_parse_rx_mgmt`; the "lenient mgmt RX" delta of the
  2026-11-29 module 4bbe0adb is what made probe delivery work there) [V]/[I for the strict-parser link].
* `g1 id13` D2H events do appear: **90 B total = 30-B frame** (12+48 RX info+frame: 90-60=30). In the fire-4
  class boot: 4 events t=52.37-52.49, 7 events t=55.53-55.73; fire 2: 3 events t=70.55. The era's driver
  logged them as "unknown payload[78]" and the later (round-62) decoder mislabelled them as a
  "mgmt-TX relay" - the commit record itself flags that conflation as an error (wifi-re-report §6.21: do
  not conflate the device TX completion 0x01F3 with the host-internal WAL relay g2 id13 or with the RX event
  g1 id13). The subtype/addresses were never decoded in those logs [V]+[U].
* The current-era logging *does* print the frame (and the total), so the same check is available today
  (§8 T2): in the current fires only `total=0xfb` (251 B = 191-B probe) g1 id13 events appear [V].

---

## 5. Current firing configuration (stockparity lineage, 2026-12-02)

* Module: `/home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko` -
  **521,360 B sha256 `c6536119826fe7fb513962cc804b25fed21e2d2bb3f2af255a59bd1a0514e243`, 92 params**
  (unstripped `hi5622_wifi.stockparity.ko` 1,834,676 B sha `d6fca473...`, same 92); build:
  `bash /home/shibbityshwab/stockparity/tools/build.sh` [V].
* Wrapper: `build/assoc-final-fire-lineA.sh`; defaults `AP_MLME=1` (line 53), `KEEPALIVE_MS=5000`
  (line 37; keepalive shape 0 = a canned 30-B auth frame), `MGMT_FILTER=1`, `SET_MAC_TWICE=1`,
  `VAP_TWO_CYCLE=1`, `STOCK_PARITY=0`, `VAP_FIX_AUTO=1`, `FW_ARG` unset -> `FIRMWARE.PD4.bin` (line 208);
  rung `build/lineA-box.sh` (insmod line 54: `mgmt_tx=1 mgmt_rx=1 rx_parse=2 mgmt_filter=$MGMT_FILTER
  ap_mlme=$AP_MLME vap_fix_auto=$VAP_FIX_AUTO set_mac_twice=$SET_MAC_TWICE ...`), deployed module verified
  by the wrapper [V].
* RX dispatch (current tree): `hcc.c hi5622_hcc_deliver()` calls `hi5622_ap_mlme_deliver()` first; when
  `ap_mlme=1` and the MLME is up it claims g1/id13 management MPDUs and skips the legacy hooks; otherwise
  `hi5622_mgmt_deliver()` (mgmt_rx) and `hi5622_rx_parse_deliver()` (rx_parse) run [V].
* Current failure evidence (last round, identical): `build/linux-kbuild/waves/round247-setmaconce/box-out.log`
  line 272 "**mgmt path: rx_delivered=6 tx_posted=12 probe_resp=12**" and line 274 "**ap-mlme wire:
  auth_rsp_tx=0 ... rx queued=0 parsed=0 ... deliver-gates: gate=0 group=33 id=22 up=6 type=0**" [V]. The
  six legacy deliveries are the probes; the six `up=6` rejections are those same frames arriving before
  `ap_mlme` was up, i.e. **no g1 id13 frame arrived at all after the MLME came up**. round242-stockparity
  ROUND.md: the AP radiates, P8 producer 0x00310303 -> 0x00561111 (+14, the MAC counts the client's
  frames), the client sends 4 auths and gets 4 `SME: Authentication timed out` -> the auth is lost
  **after** the MAC RX intake and before the host [V].

---

## 6. RX-relevant diffs, ranked (only what could matter for unicast-auth delivery)

| # | dimension | old era (Nov-30 association tree) | current (stockparity) | could it gate g1/id13 forwarding? | grade |
| --- | --- | --- | --- | --- | --- |
| D1 | AP SME / answer path | hostapd AP SME (no ap_mlme) | in-driver `ap_mlme=1` (device AP SME advertised) | **Answering**, not delivery: at `ap_mlme=1` hostapd does not handle auth; `ap_mlme` has its own RX gate. A delivered auth would be answered only by `ap_mlme` (rx queued=0 today) or by hostapd at `AP_MLME=0`. Test: T1. | [V] |
| D2 | mgmt RX delivery to cfg80211 | **none delivered** in every surviving Nov-30 fire (no `mgmt RX delivered` line at all; strict parser; driver logged id13 as unknown) | probes delivered (round247 `rx_delivered=6` subtype 0x04; round242 P8 +14) | No: this is an improvement, not a regression; it shows old-era logs cannot support "hostapd received the auth". | [V] |
| D3 | mgmt RX filter (0x02EA) | tested 2026-11-29: bitmap 0x1c15 -> 0x3c15 incl. auth bit, auth still timed out | `mgmt_filter=1` by default; round246 `MGMT_FILTER=0` control: no change | No (exonerated twice, old and new). | [V\*] |
| D4 | RX ring arm/drain order | DP rings + shell drain around the AP start window | `dp_rx_arm` + bounded `dp_rx_drain` after the AP start (lineA-box.sh ROUND 233/235), `d2h_kick` off by default | No: the 11-29 Case C probe shows the auth is dropped before any RX counter (P-F4 unmoved), so ring arming cannot recover it. | [V\*] |
| D5 | D2H delivery decode | `mgmt_rx` only, strict RX-info cross-check; g1 id13 90-B frames unparsed | `mgmt_rx=1` + `rx_parse=2`; both paths log; g1 id13 251-B probes parsed | Could mask an arriving auth (parse-refusal is silent for malformed frames) - a readout problem, not a cause of the absence. Test: T2/T3. | [V]/[I] |
| D6 | keepalive TX | none in the fire-4 build (`keepalive_ms` came later) | default 5000 ms in the wrapper (posts a canned 30-B AUTH frame every 5 s!) | No RX effect; it *does* inject 90-B mgmt_tx posts and can confuse a grep-based auth readout -> set `KEEPALIVE_MS=0` in the A/B (T1). | [V] |
| D7 | firmware | PD4 | PD4 (default) | identical; not a differentiator. | [V] |

**Verdict on the diff hunt:** no RX-relevant configuration difference can explain a lost auth, because
**no era ever showed a delivered auth**; the differences are all in probe delivery and in the answering path.
The one genuinely new old-era datum is the 30-B-class g1 id13 frames (§4.3), which are *consistent with* auth
frames arriving at the D2H boundary on those boots but were never decoded - that is a **readout gap**, not a
regression, and T2 settles it with zero code change.

---

## 7. Ranked residual hypotheses (all consistent with "never worked")

1. **H1 - CPU0 firmware RX forwarding / frame-record path [I, primary].** The MAC counts the client's frames
   (round242 P8 +14) but the firmware never emits a g1 id13 for the unicast auth (current counters; the
   never-worked record). Candidate layers: the per-frame forward flag (Track C, `info[+6]` writer), the CPU0
   RX intake dev+0x348 / producer 0xB53A4 counter ladder (c1). Test: c1's counter ladder + T2.
2. **H2 - MAC hardware RX classification / admission [V\*, secondary].** 11-29 Case C: P-F4 did not move
   across the auth; the admission record/role state was the suspected cause (H10 in the wifi-mgmt-carrier
   fire recipe; PD13/PD14 attempts). Later 2026-11-30 reads show both chain pairs present, and round242's P8
   moves - so it is weakened but not closed (P8 may count probes only). Owner b1/b2; their pair-A/B and
   class-word tests are the decisive ones.
3. **H3 - host dispatch/answer path [V]**. At `ap_mlme=1` the six probe deliveries fell through because the
   MLME was not yet up (`up=6`); any g1 id13 after that would be claimed by `ap_mlme` and answered in-driver
   (auth_rsp_tx) or forwarded. If T2 ever shows a 90-B id13, this path is where the frame is lost/answered.
   Test: T1 (AP_MLME=0) + T3 (raw audit).
4. **H4 - D2H stall / missed window [V\*]**. The round-224/228 fires showed the mgmt-RX D2H stream can stop
   at 64 nodes (~t=52.7 s); EV-413 already established the 228 fire's auth attempts were before it, so it is
   not the current cause; keep `CLIENT_EARLY=1 D2H_KICK_S=2` in any fire so it cannot confound.
5. **H5 - RX-info/parse refusal [I]**. A delivered 30-B frame with an unexpected RX-info field would be
   silently dropped by the strict parser (or by `ap_mlme`'s type gate if `avail` is short). T3's raw audit
   rules this out without changing behaviour.

---

## 8. Proposed tests (host-only recipes; no device contact from this agent)

### T1 - the param-only AP-SME A/B (the discriminator EV-413 already named, re-scoped)

Purpose: with the **current** module and the **current** RX decode, does the hostapd-SME path (AP_MLME=0)
receive/answer an auth, or does the auth absence reproduce exactly? KEEPALIVE_MS=0 removes the driver's
canned auth-frame posts (D6). Everything else stays at the round-242 stock-parity baseline (which provably
radiates and whose P8 shows the client's frames reach the MAC).

```bash
# HOST side; attended fire: recovery armed (the wrapper --arm), human at the bench, one fresh cold boot.
cd /home/shibbityshwab/Documents/GitHub/cudy-wr3000v2
W=build/linux-kbuild/waves/round260-a3-apmlme0 \
CLIENT=1 CLIENT_EARLY=1 AP_MLME=0 KEEPALIVE_MS=0 D2H_KICK_S=2 \
MGMT_FILTER=1 STOCK_PARITY=1 VAP_TWO_CYCLE=0 SET_MAC_TWICE=1 \
nohup bash build/assoc-final-fire-lineA.sh > /tmp/a3-apmlme0.out 2>&1 &
# control arm = the SAME line with AP_MLME=1 (the round242/247 line; already evidence-banked)
```

Readouts / PASS / FAIL (one rung per fresh boot; no retry in a boot):

* **PASS (delivery exists; the old claim is a config/answer-path artifact):** any of
  `cfg80211: mgmt RX delivered (subtype 0x0b ...)`, `hi5622: rx_parse mgmt delivered (cfg80211_rx_mgmt)
  subtype 0x0b`, or box hostapd "wlan0: STA <mac> IEEE 802.11: authenticated"; the host client's
  `$W/supplicant.log` shows an auth/assoc response and `$W/client.log` an association; UART shows a
  g1 id13 with `total=0x5a` (90 B) in the client window.
* **FAIL (never-worked confirmed; no regression):** only `subtype 0x04` deliveries; `dmesg | grep -ac
  'subtype 0x0b'` = 0; `ap-mlme wire ... rx queued=0`; UART `g1 id=13` totals are only 0xfb/other
  non-0x5a; the client times out. Then the era-regression question is closed and the hand-off is H1/H2.
* **INVALID:** no AP_START=OK, no fresh boot, no client auth attempts (the wrapper prints the verdicts).

### T2 - zero-code-change D2H size census (run inside T1's capture; also valid on any client fire)

```bash
grep -aE 'hdr g=1 id=13' build/uart-logs/<capture>.log | grep -oE 'total=0x[0-9a-f]+' | sort | uniq -c
# today: only 0xfb (251 B: 191-B probes). A '0x5a' (90 B = 30-B auth-class frame) during the client
# window is the first-ever evidence that the firmware delivered the unicast auth to the host driver.
```

### T3 - logging-only driver change (fail-closed; only if T2 shows a 90-B id13 and no 0x0b delivery)

In `/home/shibbityshwab/stockparity/tree` add a read-only audit at the top of the g1/id13 handling (e.g. in
`hi5622_mgmt.c hi5622_mgmt_deliver()`, before the parser gates) gated by a new param `rx_audit` (default 0):
log hdr group/id, wire_len, `payload+HIMG2_RX_INFO_CHANNEL`, `payload+HIMG2_RX_INFO_FRAME_LEN` (u16),
`payload+HIMG2_RX_INFO_RSSI`, the MPDU FC byte/subtype at `payload+HIMG2_RX_INFO_LEN` and addr1/addr2/addr3 -
and the parser return code. **No return value, buffer, or device write changes.** Rebuild with
`bash /home/shibbityshwab/stockparity/tools/build.sh`; the wrapper's VAP-FIX preflight protects against a
stale artifact. Fire recipe = T1 with `AP_MLME=1 rx_audit=1`. PASS (of the audit) = a 30-B frame line with
subtype 0x0b -> the fix is host delivery/dispatch (H3/H5); FAIL = no such line -> the residual is H1/H2.

---

## 9. What this changes for the bench / corrections the Lead should make

1. **Retract EV-413's regression premise** ("the earlier association era had the auth reaching the host").
   Replace with: the auth was never delivered in the recorded record; the next discriminator is not
   "restore old RX" but "prove/disprove a 30-B g1 id13 during a client auth window" (T2, zero cost).
2. Correct **EV-390 / EV-395** and **REPORT §44.2 / §69.1**: the 86-B g0 id6 post is the R1-decoded
   **deauth (subtype 0x0c len 26)**, not the auth response; the auth response would be 90 B.
3. Correct the wrapper comment `build/assoc-final-fire-lineA.sh:51-53` (ROUND 228) that asserts the
   association-era path "delivered the client's auth".
4. Keep the R1 evidence files in the EVIDENCE-INDEX as the authoritative record of what the old-era
   RX->hostapd->TX chain actually carried (probe request in, deauth + probe response out).
5. The **only** genuinely open old-era datum is the unparsed 30-B g1 id13 frames in the Nov-30 console logs
   (§4.3); T2 settles it in one attended fire with no new artifact.

---

## 10. Limits / what remains [U]

* [U] The subtype/addresses of the Nov-30 90-B g1 id13 frames (30-B class) - not decodable from the surviving
  logs; T2 is the intended readout.
* [U] Why hostapd posted the 86-B deauth in the fire-4 boot without a surviving probe-delivery log line (the
  old build's delivery path was silent/non-delivering; the host-side fire-4 log is lost). Verdict-independent.
* [U] The exact fire-4 insmod line and module `8d277f28` (lost); the reconstruction in §4 is the persisted
  later revision of the same tree, pinned as such.
* [U] The firmware/MAC RX forwarding condition itself (H1/H2) - owned by b1/b2/c1; this report only ranks it
  and supplies the delivery-vs-forwarding separation (T2/T3).
* No device contact, no fire was performed for this report; all experiments are host-only recipes.

---

## 11. Regeneration (every [V] in this file)

```bash
# 1. the decisive old-era artifact
sed -n '1,40p' build/evidence-bench-gates/2026-11-29-r1-mgmt.txt
sed -n '1,40p' build/evidence-bench-gates/2026-11-29-r1b-auth-filter.txt
sed -n '1,40p' build/evidence-bench-gates/2026-11-29-r1b-attempt1.txt
grep -n 'the auth reaching the host\|86-B auth response\|86 B ... posted' EVIDENCE-INDEX.md
sed -n '1718,1736p;2380,2404p' opensource/docs/incoming/wifi-emission-control/REPORT.md

# 2. the old-era console record (86-B post = 26-B frame; id13 sizes; fire-2/4 class)
grep -n "total 86 B\|start_ap vap-array fix\|id=13" build/uart-logs/20261130T015049Z-uart-powercycle-watch2.log
grep -n "total 86 B\|start_ap vap-array fix\|id=13" build/uart-logs/20261130T030648Z-uart-fire-ctl.log
grep -c 'mgmt RX delivered' build/uart-logs/20261130*.log          # 0 in every capture
grep -aE 'hdr g=1 id=13' build/uart-logs/20261202T092157Z-uart-fire-lineA.log | grep -oE 'total=0x[0-9a-f]+' | sort | uniq -c

# 3. the wire math
grep -n 'HIMG_HCC_HDR_LEN\|HIMG_MGMT_TX_CTL_LEN\|HIMG_MGMT_TX_FRAME_OFF' \
  build/assoc-build-tree/hi5622_mgmt_logic.h /home/shibbityshwab/stockparity/tree/hi5622_mgmt_logic.h
grep -n 'subtype 0x0c len 26\|subtype 0x05 len 192' build/evidence-bench-gates/2026-11-29-r1-mgmt.txt

# 4. old-era config/loss
sha256sum build/assoc-build-artifacts/hi5622_wifi.mgmttx-vapfix.ko; stat -c '%s' build/assoc-build-artifacts/hi5622_wifi.mgmttx-vapfix.ko
find /home/shibbityshwab -name '*.ko' -size 1448396c 2>/dev/null   # empty: the 8d277f28 artifact is gone
grep -n 'module parameter\|insmod\|hostapd\|mgmt_tx=1 mgmt_rx=1' build/final-assoc-box.sh
sed -n '29366,29368p' mem-entries.md

# 5. current config/evidence
sha256sum /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko
modinfo /home/shibbityshwab/stockparity/artifacts/hi5622_wifi.stockparity.strip-debug.ko | grep -c '^parm:'
grep -n 'AP_MLME=\|KEEPALIVE_MS=\|MGMT_FILTER=\|VAP_FIX_AUTO=\|FW_ARG' build/assoc-final-fire-lineA.sh
grep -n 'ap_mlme=\$AP_MLME\|mgmt_rx=1\|rx_parse=2' build/lineA-box.sh
sed -n '270,276p' build/linux-kbuild/waves/round247-setmaconce/box-out.log
sed -n '1,40p' build/linux-kbuild/waves/round242-stockparity/ROUND.md
grep -n 'hap_mlme_deliver\|hi5622_mgmt_deliver\|hi5622_rx_parse_deliver' /home/shibbityshwab/stockparity/tree/hcc.c
grep -n -A6 'ap-mlme deliver-gates' /home/shibbityshwab/stockparity/tree/hi5622_ap_mlme.c
```
