# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round403; module 24725d25)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **24725d25...** (2,274,408 B, 111
params); strip-debug deploy **5757c5c9...** (704,792 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended twelve times, sha **50c95af4...**, 100,176 B / 2429 lines / 77 hunks /
14 files, +1672/-110) covers the mode-2 glue and the fire/audit fixes (391..402, audit B1 fix11b, 403
per-frame correlation + unconditional fallback).  Read first: the A118 report, A27-auth-rsp-tx-decode,
A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports and the fire records.

## 0. Verdict chain (390 -> 403) and this amendment

390: SAE forwarding worked, no assoc -> ap_mlme=2.  391: auth pre-add refused -> host-only accept +
assoc-time provisioning.  392: SAE confirm rejected + mgmt-TX refusals -> mgmt-TX retry/deciders/witness.
393: station lifecycle failed -> always-succeed lifecycle.  394: 0x00E3 rate-vector config lost on
-EBUSY -> retry-safe per-station 0x00E3 + 0x014D.  395: cfg family incomplete -> retry all per-user cfg
bodies + 0x0077 + band-ctx + completeness/re-add repair (+audit B1).  397: mirror post refusals -> fix7
mirror retry + TXQ deciders.  Round398 (fix7) **radiated the WPA3 EAPOL msg1** (A69 eapol_to_client=2,
verified pcap).  Round400 lost it -> fix9 bounded priority-window wait.  Round401/402: committed direct
posts did not appear on air -> fix10 global 0x01F3 proxy + retry/fallback; exposed a witness-layout bug.
Fix11: per-frame 0x01F3 decode + cookie match + always-fire bounded fallback + single shared diag struct.
Fix11b (audit B1): decode corrected per A27 + the live bodyprefix (body starts after syn_id + u16 len;
cookie is the HIGH nibble of body[4]; user at body+5).
**Round403 (fix11b): direct-eapol post_ok=3 post_fail=0 post_committed=4 fallback_reposts=1
txframe_cookie=2 txframe_events=1 txframe_match=0 txframe_lastid=00000000 txframe_users=0; deciders
coherent (last_enq_user=0 last_enq_len=153 last_et=0x888e).  A69 monitor valid but saw NO data at all;
client never logged msg1.**  So a real 0x01F3 event was decoded, but it carried frame_id 0 / user 0 / a
non-matching cookie - NOT the stamped direct-post cookie - and the MAC emitted no PPDU for the original
post or the fallback re-post.

**Fix (fix12):**
1. **0x01F3 correlation result: the direct class-5 DATA EAPOL post has NO demonstrated per-frame
   completion event.**  The driver now labels every decoded 0x01F3 event (frame_id/cookie/user,
   rate-limited dmesg), records the newest event's cookie/user/frame_id plus a
   `txframe_nomatch` counter ("posts that decoded events but no cookie match"), and keeps the ring as
   **diagnostic only** - the fallback no longer depends on it.  (The only demonstrated per-frame use of
   the class-5 completion path remains the vendor's mgmt/auth completions.)
2. **The fallback is now UNCONDITIONAL and bounded:** every committed unicast unprotected EAPOL msg1/msg3
   direct mirror post is re-posted exactly once after a bounded 20 ms delay (max `HDTX_MIRROR_FALLBACK_MAX
   =4` per fire), regardless of any 0x01F3 event.  The re-post is a fresh committed-safe post (A115: a
   COMMITTED post is never "retried"; this is a second explicitly bounded transmission, duplicates
   harmless for EAPOL - hostapd retry dedup/replay counter).
3. **Deterministic post argument:** the row now records the last direct post's args -
   `txframe_uid` (user_id: the mirror uses 0 -> 0x0fff for the unprotected msg1, identical in the
   radiating round398 boot) and `txframe_fc` (802.11 FC byte0, data) - so the next fire can prove the
   argument is unchanged between radiating and failing boots.
4. **Second-carrier deciders:** the `data-tx eapol:` row now carries `probe_state` (the A112 DP
   probe state) and `peer_drop` (peer-gate drops of the DP copy).  Round403 comparison: the DP copy
   was also blocked - `dropped(peer)=2` and `peer_gate find_fail=2` with the client MAC in the same
   window (host-SME station-table churn: hostapd's remove/re-add cycles can remove the host entry the
   peer gate looks up), and the A34 kick/scheduler ran less (`notify_sent=1 handler_runs=2` vs
   round398 `notify_sent=4 handler_runs=5`) because only one user-keyed EAPOL DP post existed that boot
   (a consequence of the missing msg1 retries, not proven cause).  The direct-leg fix (1)+(2) is
   independent of the DP gate; the deciders make which carrier is blocked explicit next fire.

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round398-a118fix7 | 19714a4b | **WPA3 EAPOL msg1 ON AIR** (A69 eapol_to_client=2, verified 153-B FromDS pcap); dropped(peer)=0 | the direct mirror carrier works in that boot |
| round400-a118fix8 | 19714a4b (CLIENT_EARLY=0) | msg1 posted+completed, not on air | A107 priority-window early-drop path (fix9) |
| round401-a118fix9 | 2eb6fb1c | committed direct posts, no air | fix10 |
| round402-a118fix10 | 770f01e6 | committed, A69 no data; witness corrupt | global proxy masked fallback + duplicated diag struct (fix11) |
| round403-a118fix11b | a4beee62 | direct post_ok=3 post_committed=4, fallback_reposts=1; 0x01F3 event decoded with frame_id 0/user 0/cookie mismatch; A69 valid, data=0; DP copy dropped(peer)=2 | no per-frame completion for the direct DATA leg; fallback fired but MAC still emitted no PPDU; DP copy also gated (station-table churn) |
| next (round404-a118fix12) | **24725d25** | acceptance: labelled 0x01F3 stream + txframe_nomatch evidence; unconditional fallback_reposts>=1; EAPOL msg1 on air from a verified monitor; client msg1/msg2; hostapd msg3; 4-way/AP-STA-CONNECTED/AUTHORIZED found=1/client CTRL-EVENT-CONNECTED | section 4 |

## 2. Implementation (patch 0088: 14 files, +1672/-110 lines, 77 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u; gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only ("DEVICE AP SME NOT advertised").
* hi5622_ap_mlme.c: host-SME mgmt forwarding + assoc-IE cache (peek, kept across remove/re-add);
  provisioning helper (fast resume, pre-commit retries, user_add -> 0x07D2 1/3 -> per-user cfg family
  with retries for all six bodies + the band-ctx family -> per-station 0x00E3 -> 0x014D); completeness
  flag with fast-path re-add + AUTHORIZED repair; sta_del keeps cache + firmware user; decider rows.
* hi5622_mgmt.c/.h + hi5622_mgmt_logic.c/.h: 0x01F3 direct-leg TX-status - portable exact decode
  (fix11b), last-8 read-only ring, count/snapshot/bad getters, and (fix12) a labelled per-event dmesg
  line (frame_id/cookie/user) for correlation with the stamped posts.
* hi5622_rx_parse.c: mode 2 skips the rx_parse mgmt duplicate delivery.
* hi5622_sta_ops.c: host-SME always-succeed station lifecycle + decider row.
* hi5622_data_tx.c/.h + h2d_send.c (fix7/9/10/11/12): class-5 direct EAPOL mirror - 8-attempt
  pre-commit retry (never committed), bounded 60 ms A107 priority wait (never early drop), rotating
  per-post 4-bit cookie, 0x01F3 correlation diagnostics (newest cookie/user/frame_id, nomatch), uid/fc
  post-argument witness, **unconditional bounded fallback** (max 4/fire), shared `struct
  hdtx_mirror_diag` in hi5622_data_tx.h, `eapol{user,tid,wptr}` TXQ key + `probe_state/peer_drop`
  second-carrier deciders.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111;
  ap_mlme=0/1 unchanged; data path unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; round398's line (CLIENT_EARLY=1) is the radiating template.  Other values unchanged.
Wrapper deltas: (a) A28 identity gates expect ap_mlme=2; (b) print the host-sme + sta-ops host-sme rows,
the A37/user_cfg w row, the A34 eapol{...} decider, the data-tx eapol probe_state/peer_drop deciders and
the direct-eapol post/prio/txdone/txframe/fallback deciders; (c) keep the hostapd -dd syslog capture
(-s + logread -f) AND the new labelled 0x01F3 dmesg stream; (d) **verify the monitor A50 window before
using A69**.

## 4. Expected first-fire reads (round404-a118fix12, in order)

1. SAE completes; provisioning rows complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0; rate cfg ok).
2. **Correlation evidence:** the dmesg stream contains "0x01F3 direct-leg TX-status: frame_id=...
   cookie=0x... user=0x..." lines; the direct-eapol row must show `txframe_cookie` (our stamp),
   `txframe_lastcookie/lastuser/lastid` (newest event), `txframe_events>0`, `txframe_match` (0 if no
   per-frame completion, the expected result so far), `txframe_nomatch>=1`, `txframe_uid=0`,
   `txframe_fc=0x08` (data FromDS) and **`fallback_reposts>=1` for every committed unicast
   unprotected EAPOL post** (unconditional policy; max 4).  Coherent `last_enq_user=0 last_enq_len=153`.
3. **EAPOL msg1 on air (primary, verified monitor):** client logs "EAPOL-Key msg 1/4" and sends msg2;
   A69 `eapol_to_client>=1` with 153-B FromDS EAPOL frames (round398 reference).  If both the original
   direct post and the unconditional re-post are committed and the client still sees nothing, the
   class-5 direct DATA leg is host-side unservable on this firmware and the DP carrier is the only
   remaining lever - the `probe_state/peer_drop` deciders then say whether the A112 probe gate or the
   station-table churn blocked the DP copy.
4. 4-way completes: hostapd receives msg2 and sends **"Send EAPOL-Key msg 3/4"**; hostapd PTKINITDONE /
   **AP-STA-CONNECTED**, change **AUTHORIZED found=1** (A104 repost), client **CTRL-EVENT-CONNECTED**,
   then A69 protected mgmt (protected deauth, P bit + host_len+16 MMIE).
5. Failure discrimination: DP copy blocked + `peer_drop>0` -> station-table churn/peer gate (host-SME
   del/re-add) is real; `probe_state=3` (FAILED) -> A112 DP wedge policy; direct leg committed twice
   with no air and a verified monitor -> firmware/MAC class-5 data-type consumer (next decode), not the
   driver post path.

## 5. Risks (honest list)

1. The 0x01F3 event is NOT proven to be a per-frame completion for the direct DATA leg; it is kept as a
   labelled diagnostic (the row shows the newest event and the nomatch count).  The fallback no longer
   depends on it, by design.
2. The unconditional re-post doubles the committed direct posts for unicast unprotected EAPOL (max 4
   per fire); duplicates are harmless for EAPOL (replay/hostapd retry dedup) but a monitor may see them.
3. The round403 DP-copy peer-gate drops point at the host-SME station-table churn (hostapd's
   remove/re-add vs our host-only del): documented, deciders added, data path unchanged.
4. The class-5 direct DATA leg has only one radiating boot (round398) in the archive; if round404 with
   labelled evidence and the unconditional fallback still shows no air, the next step is a firmware/
   MAC decode of the direct data-type consumer (A27/A59 material), not another driver retry.
5. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent (bring-up); hostapd -s capture required (CONFIG_DEBUG_FILE off in the box build).

## 6. Tests / verification pins (host-only)

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **24725d25633287d531ccd80051dd52b44ff32cb4616304f2454ba693a4dcbc17 2274408 B**
  deploy   **5757c5c9872367737f6242f6a160a74059d98938da23de025499384d187e9757  704792 B**
* Built-module checks: labelled 0x01F3 dmesg, txframe_lastcookie/lastuser/uid/fc/nomatch fields,
  unconditional fallback strings and data-tx eapol probe_state/peer_drop deciders are in the .ko;
  modinfo parm count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 **69/69** (new A118-fix12 guard: labelled event stream,
  diagnostic-only 0x01F3, unconditional bounded fallback, uid/fc witness, DP deciders; fix11 guard
  adjusted), A60 KAT PASS, A56 ctx-init 24/24.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 100,176 B, 2429 lines, 77 hunks, 14 files, +1672/-110; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix12/fwd-rev-check.txt.

## 7. Scope / untouched

Only the driver files in patch 0088 + lane tooling (A68/A60 KAT sources) + report/pins/evidence.  No
firmware write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no
firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged; data path unchanged.

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base patch 0087 67c1f379...
round391 dd4d01d3...; round392 11eccc77...; round393 b4b448fe...; round394 59b3fb3b...;
round395 aa3fab70...; fix6b 03ac22f9... 2261680 B; fix7 19714a4b... 2262904 B; fix9 2eb6fb1c...
2263976 B; fix10 770f01e6... 2266732 B; fix11 16fad579... 2273160 B; fix11b a4beee62... 2273808 B
(patch 0088 f619e2e9...)
new module  24725d25633287d531ccd80051dd52b44ff32cb4616304f2454ba693a4dcbc17 2274408 B 111 params
new deploy  5757c5c9872367737f6242f6a160a74059d98938da23de025499384d187e9757  704792 B
patch 0088  50c95af471b7421e2227043a4ad113278bc73885338ebe9523c8e976f659ce65 100176 B
            2429 lines 77 hunks 14 files +1672/-110
new file hashes: hi5622_data_tx.c 399c9b2d...1d2187b; hi5622_data_tx.h 486d1347...29ad5f6a;
  h2d_send.c 741efc14...216e39d1; hi5622_mgmt.c c30ef0ca...8ecfb09e.
KAT 28/28 blocks PASS (A68 69/69; A60 PASS; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/
A110/A111/A112 reports; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on);
hostapd 2026.08.07~831364bf.
