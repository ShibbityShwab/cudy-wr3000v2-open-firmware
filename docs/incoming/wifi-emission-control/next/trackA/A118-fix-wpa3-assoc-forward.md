# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round404; module eb1d3de5)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **eb1d3de5...** (2,275,324 B, 111
params); strip-debug deploy **d79061c4...** (705,040 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended thirteen times, sha **4431d781...**, 102,420 B / 2480 lines / 78 hunks /
14 files, +1714/-111) covers the mode-2 glue and the fire/audit-driven fixes 391..404.  Read first: the
A118 report, A27-auth-rsp-tx-decode, A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports
and the fire records.

## 0. Verdict chain (390 -> 404) and this amendment

390..402: SAE forwarding -> ap_mlme=2 host userspace AP SME; auth-time pre-add; mgmt-TX retry/witness;
always-succeed station lifecycle; rate-vector config; per-user cfg completeness (+audit B1); direct-EAPOL
mirror retry/TXQ deciders; mirror priority-window wait; global-then-per-frame 0x01F3 TX-status
(fix11/11b, exact decode per A27 + live bodyprefix); round398 is the ONE boot that radiated the WPA3
EAPOL msg1 (A69 eapol_to_client=2, verified 153-B FromDS pcap).

**Round404 (fix12): both carriers count success but no EAPOL PPDU appears.**  direct-eapol
post_ok=7 post_committed=11 fallback_reposts=4 (unconditional fallback maxed out), txframe_uid=0
txframe_fc=0x08, last frame 153-B FromDS EAPOL to the client, deciders coherent; A69 monitor valid; A33
PASS-STEP; client never logged msg1.

**Finding (this amendment) - the "radiating protected multicast" baseline is a foreign BSS. [V]**  The
lead's pcap decode of the 8 protected FromDS frames was re-verified frame by frame here: ALL EIGHT are
from a **foreign BSS** - a2/a3 = 9e:fa:96:1e:82:b4 / 9c:fa:96:2e:82:b0 (7 x 1548-B to ff:ff:ff:ff:ff:ff)
and 9e:fa:96:9e:82:b4 / 64:20:e3:8e:7f:aa (1 x 80-B to 01:00:5e:00:00:01) - none carries our AP BSSID
02:00:68:69:35:01, and the client MAC 14:ac:60:46:83:9d is not an address of any of them.  So round404
provides NO evidence that our MAC transmits FromDS data at all in that boot: our AP emitted only beacons
(mgmt) in the capture, and the A69 fromds/prot_data counters count foreign-BSS traffic by design.  The
requested class/descriptor comparison against radiating frames therefore cannot be made from round404;
the radiating reference remains round398 (verified our-BSS 153-B FromDS EAPOL).

**Fix (fix13, bounded experiment + deciders; Protected bit untouched - a protected EAPOL mirror is
useless before the PTK):**
1. **Alternate-class experiment:** in host-SME mode only, the **unconditional bounded fallback re-post**
   of a unicast unprotected EAPOL mirror now carries the vendor g0-id6 TX-control class fill (A27
   `ctl[4]=0x01`, `ctl[5]=(frame[0]>>4)&0x0f` = data class 0), while the **initial** post keeps the
   accepted-style (no fill).  One fire therefore tests BOTH class paths for the same frame; counter
   `ctlfill_posts` and a rate-limited dmesg line (`ctlfill=%u`) record which re-post used it.  The
   module parameter `mgmt_ctl_parity` stays 0 (accepted line unchanged); the fill is applied to the
   copied wire of this one experiment frame only.
2. **DP-path kick decider:** each DP-path EAPOL post that arms the A38 TX-schedule kick now increments
   `d->eapol_kick_posts`, exposed in the a34 row as `eapol{... kick=%u}` - this answers whether the
   per-user EAPOL posts drive the kick handler (round403 `notify_sent=1 handler_runs=2` vs round398
   `notify_sent=4 handler_runs=5`).
3. The 0x01F3 per-frame decode stays **diagnostic only** (no demonstrated per-frame completion for the
   direct DATA leg; round404 `txframe_events=0 txframe_match=0 txframe_lastid=2 txframe_lastuser=0xff00`).
4. Bounded/committed-safe retained: 8-attempt pre-commit retry (3-8 ms, committed never retried, A115),
   60 ms A107 priority wait, unconditional fallback max 4/fire, duplicate EAPOL harmless (hostapd retry
   dedup/replay).  Data path unchanged; ap_mlme=0/1 + WPA2 unchanged; params 111.

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round398-a118fix7 | 19714a4b | **WPA3 EAPOL msg1 ON AIR** (A69 eapol_to_client=2, verified 153-B FromDS pcap, our BSSID) | the direct mirror carrier works in that boot |
| round400-a118fix8 | 19714a4b (CLIENT_EARLY=0) | msg1 posted+completed, not on air | A107 priority-window early-drop (fix9) |
| round401/402 | 2eb6fb1c / 770f01e6 | committed direct posts, no air; witness fixes | fix10/fix11 |
| round403-a118fix11b | a4beee62 | post_ok=3 post_committed=4 fallback_reposts=1; 0x01F3 event frame_id 0/user 0 (no per-frame completion); DP copy dropped(peer)=2 | fix12: diagnostic-only 0x01F3 + unconditional fallback |
| round404-a118fix12 | 24725d25 | post_ok=7 post_committed=11 fallback_reposts=4 (max); no EAPOL on air; **all 8 captured FromDS data frames are FOREIGN-BSS** (no baseline) | fix13: alternate-class experiment + kick decider; pcap correction recorded |
| next (round405-a118fix13) | **eb1d3de5** | acceptance: ctlfill_posts>0 with the alternate-class re-post, kick decider visible; EAPOL msg1 on air from a verified our-BSSID monitor window; client msg1/msg2; hostapd msg3; 4-way/AP-STA-CONNECTED/AUTHORIZED found=1/client CTRL-EVENT-CONNECTED | section 4 |

## 2. Implementation (patch 0088: 14 files, +1714/-111 lines, 78 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u; gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only.
* hi5622_ap_mlme.c: host-SME mgmt forwarding + assoc-IE cache; provisioning helper (fast resume,
  pre-commit retries, user_add -> 0x07D2 1/3 -> per-user cfg family with retries for all six bodies +
  the band-ctx family -> per-station 0x00E3 -> 0x014D); completeness flag with fast-path/AUTHORIZED
  repair; sta_del keeps cache + firmware user; decider rows.
* hi5622_mgmt.c/.h + hi5622_mgmt_logic.c/.h: 0x01F3 decode (exact fix11b), last-8 read-only ring,
  labelled per-event dmesg (fix12) - diagnostic only.
* hi5622_rx_parse.c: mode 2 skips the rx_parse mgmt duplicate delivery.
* hi5622_sta_ops.c: host-SME always-succeed station lifecycle + decider row.
* hi5622_data_tx.c/.h + h2d_send.c: class-5 direct EAPOL mirror - 8-attempt pre-commit retry,
  60 ms A107 wait, rotating cookie, 0x01F3 correlation diagnostics, **unconditional bounded fallback
  with the vendor ctl class fill on the re-post (fix13)**, uid/fc/kick deciders, shared
  `struct hdtx_mirror_diag` in hi5622_data_tx.h, A34 eapol{... kick} and probe_state/peer_drop rows.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111;
  ap_mlme=0/1 unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; round398's line (CLIENT_EARLY=1) is the radiating template.  Wrapper deltas: (a) A28
identity gates expect ap_mlme=2; (b) **A69 must filter to our BSSID/client for the data census** - the
round404 pcap proved foreign-BSS FromDS frames inflate fromds/prot_data and can be mistaken for our
MAC's transmissions (keep the reported counters but decode the pcap addresses); (c) print the
direct-eapol post/prio/txdone/txframe/fallback/ctlfill deciders, the a34 eapol{... kick} decider and
data-tx eapol probe_state/peer_drop; (d) keep the labelled 0x01F3 dmesg stream and the hostapd -s
capture.

## 4. Expected first-fire reads (round405-a118fix13, in order)

1. SAE completes; provisioning rows complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0; rate cfg ok).
2. **Alternate-class experiment:** direct-eapol row must show `fallback_reposts>=1` and
   **`ctlfill_posts>=1`** (the fallback re-posts carry ctl[4]=1/ctl[5]=0x0), with the dmesg lines
   `direct EAPOL mirror re-posted ... ctlfill=1 ...`; the initial post stays unfilled.  Comparison
   across the two class paths is then direct: if the filled re-post appears on air while the unfilled
   does not (or vice versa), the class path is identified; if neither appears with a verified our-BSSID
   capture, the direct data-type carrier is host-side unservable and the DP carrier is the only lever.
3. **DP kick decider:** a34 row `eapol{user=1 tid=0 wptr=N kick=K}` - K>0 proves the DP-path EAPOL
   posts armed the A38 kick; combine with the h2d row's notify_sent/handler_runs to judge whether the
   firmware TX-schedule handler ran for the per-user EAPOL.
4. **EAPOL msg1 on air (primary):** client logs "EAPOL-Key msg 1/4" and sends msg2; from a monitor
   window restricted to our BSSID, a 153-B FromDS EAPOL to 14:ac:60:46:83:9d (round398 reference).
   Then hostapd receives msg2 and sends **msg 3/4**; 4-way completes: hostapd PTKINITDONE /
   **AP-STA-CONNECTED**, change **AUTHORIZED found=1** (A104 repost), client **CTRL-EVENT-CONNECTED**,
   then A69 protected mgmt.
5. Failure discrimination: `ctlfill_posts=0` -> the experiment did not run (check host-SME mode gate);
   filled and unfilled both committed and no our-BSSID PPDU -> firmware/MAC class-5 data-type consumer
   is the wall (next decode, not a driver retry); DP deciders `peer_drop>0` -> station-table churn on
   the DP carrier; `probe_state=3` -> A112 DP wedge policy.

## 5. Risks (honest list)

1. The alternate-class fill is applied only to the copied wire of the fallback re-post in host-SME mode;
   the module parameter and the accepted line are untouched.  Whether the firmware queue manager
   overwrites ctl[4]/ctl[5] at enqueue (the A27 caveat) is exactly what the experiment tests.
2. The Protected bit is deliberately NOT set (a protected EAPOL mirror is useless before the PTK).
3. The 0x01F3 stream remains diagnostic; no per-frame completion is claimed for the direct DATA leg.
4. Round404's "protected multicast" evidence is foreign-BSS - the report records this correction so the
   next analysis does not build on a false baseline.
5. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent (bring-up); hostapd -s capture required (CONFIG_DEBUG_FILE off in the box build).

## 6. Tests / verification pins (host-only)

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **eb1d3de5547b25559aee2999a981921315099ad6cd1317214eec32f7080c098c 2275324 B**
  deploy   **d79061c4d397826132270ca1bcbc752782473bfac6e1a2a208b7e8e400e79b23  705040 B**
* Built-module checks: alternate-class fill strings, ctlfill_posts row field, eapol kick decider and the
  host-SME gate are in the .ko; modinfo parm count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 **70/70** (new A118-fix13 guard: host-SME gated ctl fill on
  the fallback re-post, ctlfill counter/row, EAPOL kick decider; fix7 guard adjusted for the extended
  a34 row), A60 KAT PASS, A56 ctx-init 24/24.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 102,420 B, 2480 lines, 78 hunks, 14 files, +1714/-111; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix13/fwd-rev-check.txt.

## 7. Scope / untouched

Only the driver files in patch 0088 + lane tooling (A68/A60 KAT sources) + report/pins/evidence.  No
firmware write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no
firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged; data path unchanged.

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base patch 0087 67c1f379...
round391 dd4d01d3...; round392 11eccc77...; round393 b4b448fe...; round394 59b3fb3b...;
round395 aa3fab70...; fix6b 03ac22f9... 2261680 B; fix7 19714a4b... 2262904 B; fix9 2eb6fb1c...
2263976 B; fix10 770f01e6... 2266732 B; fix11 16fad579... 2273160 B; fix11b a4beee62... 2273808 B;
fix12 24725d25... 2274408 B (patch 0088 50c95af4...)
new module  eb1d3de5547b25559aee2999a981921315099ad6cd1317214eec32f7080c098c 2275324 B 111 params
new deploy  d79061c4d397826132270ca1bcbc752782473bfac6e1a2a208b7e8e400e79b23  705040 B
patch 0088  4431d7815336bf441f3a6bd40d1e9ff0eb5bc716b3ed997c321fa25a0ecd0651 102420 B
            2480 lines 78 hunks 14 files +1714/-111
new file hashes: hi5622_data_tx.c 53da6b11...11da26; hi5622_data_tx.h 0a79f495...e8229b3;
  h2d_send.c 458596bc...25ae47a.
KAT 28/28 blocks PASS (A68 70/70; A60 PASS; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/
A110/A111/A112 reports; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on);
hostapd 2026.08.07~831364bf.
