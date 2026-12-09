# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round401; module 770f01e6)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **770f01e6...** (2,266,732 B, 111
params); strip-debug deploy **7af6d7c9...** (702,672 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended nine times, sha **696a1b93...**, 85,800 B / 2092 lines / 69 hunks /
11 files, +1440/-78) covers the mode-2 glue and the fire/audit fixes (391 auth pre-add, 392 mgmt-TX
retry/witness, 393 station lifecycle, 394 rate-vector config, 395 cfg-family completeness + audit B1, 397
direct-EAPOL mirror retry + TXQ deciders, 400 mirror priority-window loss, 401 direct-leg TX-status
witness + deterministic gating/fallback).  Read first: the A118 report, A55f/A55g/A55h/A55j/A59/A60/A96/
A99/A103/A107/A110/A111/A112 reports and the fire records.

## 0. Verdict chain (390 -> 401) and this amendment

390: SAE forwarding worked, no assoc -> ap_mlme=2 (host userspace AP SME, wiphy without device AP SME,
full mgmt forwarding, assoc-IE cache, firmware station context on hostapd's lifecycle, no
cfg80211_new_sta).  391: auth pre-add refused -> host-only accept + assoc-time provisioning.  392: SAE
confirm rejected + mgmt-TX refusals -> mgmt-TX retry/deciders/witness.  393: station lifecycle failed ->
always-succeed lifecycle.  394: msg1 posted, no air -> 0x00E3 rate-vector config lost on -EBUSY ->
retry-safe per-station 0x00E3 + 0x014D.  395: cfg family incomplete -> retry every per-user cfg body +
0x0077 + band-ctx family + completeness/re-add repair (+audit B1).  397: mirror post refusals under H2D
congestion -> fix7 mirror pre-commit retry + TXQ deciders.  Round398 (fix7) **radiated the WPA3 EAPOL
msg1** (A69 eapol_to_client=2, verified pcap, 153-B FromDS EAPOL).  Round400 lost it -> fix9 bounded
priority-window wait (never early drop) + 5-attempt budget.  **Round401 (fix9): the committed direct
EAPOL posts did NOT appear on air while other mirrored protected data frames did** - direct-eapol
`post_ok=7 post_fail=0 prio_waits=0 prio_skips=0 post_committed=7 last_et=0x888e`, A69
`data=6 fromds=6 prot_data=6 eapol_to_client=0`, client never logged msg1.  So the class-5 direct EAPOL
leg is boot-dependent and the driver had **no witness for whether the MAC actually transmitted the direct
post** (only H2D committed).

**Fix (fix10):**
1. **read-only direct-leg TX-status witness**: the firmware reports vendor mgmt-TX completion as the D2H
   config-syn event **0x01F3** (vendor `hmac_mgmt_tx_event_status`; body layout [U] - see
   hi5622_mgmt_logic.h; already counted by hi5622_mgmt.c as `tx_status_0x1f3`).  No per-frame id exists,
   so fix10 exposes the best available proxy in the direct-eapol row: a new read-only getter
   `hi5622_mgmt_tx_status_count()`, a counter snapshot at every committed direct post
   (`txdone_base`), and the row fields **`txdone_posts txdone_total txdone_base txdone_after
   txdone_seen txdone_ms`** - separating "H2D committed but no direct-leg status" from "status observed".
2. **deterministic gating**: the pre-commit budget is raised to **8 attempts (3-8 ms apart)**; the mirror
   waits up to **60 ms** for the A107 priority window to clear (fix9); the post path itself already waits
   bounded (200 ms, A106a) for wire-ready/announce inflight/gap - so a refusal is a genuine transient and
   the post never runs inside a known window.
3. **bounded completion fallback**: after a committed **unicast unprotected EAPOL** mirror post, if no
   0x01F3 direct-leg status event arrives within **20 ms**, the same direct frame is **re-posted once**
   (bounded per fire: `HDTX_MIRROR_FALLBACK_MAX=4`, counter `fallback_reposts`; duplicate EAPOL frames
   are harmless - hostapd retry dedup/replay counter).  The DP/class-path copy from `hdtx_send` remains
   the second carrier, unchanged.
4. The data path and the A107 window semantics themselves are untouched; everything is in the mirror
   workfn (process context, bounded sleeps).

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118, ap_mlme=1 | SAE ok, no assoc | dev-SME hostapd never subscribes assoc |
| round391-a118fix | dd4d01d3 | SAE auth status 17 | auth-time pre-add refused |
| round392-a118fix2 | 11eccc77 | SAE confirm rejected (1), mgmt-TX refusals | retry/deciders/witness |
| round393-a118fix3 | b4b448fe | lifecycle failed (SetSTA -16, NewSTA -2, vlan -2) | always-succeed lifecycle |
| round394-a118fix4 | 59b3fb3b | msg1 posted, no air | 0x00E3 lost on -EBUSY |
| round395-a118fix5 | aa3fab70 | rate word set, no air | cfg family incomplete (cfg_refused=2) |
| round397-a118fix6b | 03ac22f9 | family complete, msg1 not received | mirror post refusals/H2D congestion |
| round398-a118fix7 | 19714a4b | **WPA3 EAPOL msg1 ON AIR** (A69 eapol_to_client=2, verified 153-B FromDS pcap) | the direct mirror carrier works |
| round400-a118fix8 | 19714a4b (CLIENT_EARLY=0) | msg1 posted+completed, not on air | A107 priority-window early-drop path (fix9) |
| round401-a118fix9 | 2eb6fb1c | direct posts committed (post_ok=7 post_fail=0 prio_waits=0 prio_skips=0) but A69 eapol_to_client=0; 6 protected FromDS mirror frames captured; client never logged msg1 | class-5 direct EAPOL leg boot-dependent; no direct-leg TX-status witness existed (fix10) |
| next (round402-a118fix10) | **770f01e6** | acceptance: txdone witness meaningful, msg1 on air from a verified monitor, client msg1/msg2, hostapd msg3, 4-way, AP-STA-CONNECTED, AUTHORIZED found=1, client CTRL-EVENT-CONNECTED | section 4 |

## 2. Implementation (patch 0088: 11 files, +1440/-78 lines, 69 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u; gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only ("DEVICE AP SME NOT advertised").
* hi5622_ap_mlme.c: host-SME mgmt forwarding + assoc-IE cache (peek, kept across remove/re-add);
  provisioning helper (fast resume, pre-commit retries, user_add -> 0x07D2 1/3 -> per-user cfg family
  with retries for all six bodies + the band-ctx family -> per-station 0x00E3 -> 0x014D); completeness
  flag with fast-path re-add + AUTHORIZED repair; sta_del keeps cache + firmware user; ap_up accepts
  mode 1/2; decider rows (user_cfg w / host-sme).
* **hi5622_mgmt.c/.h (fix10)**: read-only `hi5622_mgmt_tx_status_count()` for the D2H 0x01F3 direct-leg
  TX-status event counter.
* hi5622_rx_parse.c: mode 2 skips the rx_parse mgmt duplicate delivery.
* hi5622_sta_ops.c: host-SME always-succeed station lifecycle + decider row.
* **hi5622_data_tx.c / h2d_send.c (fix7/9/10)**: class-5 direct EAPOL mirror - 8-attempt pre-commit
  retry (never committed, A115), bounded 60 ms A107 priority-window wait (never early drop), 0x01F3
  TX-status witness (base/delta/seen/ms) and the bounded once-per-frame re-post when no direct-leg
  status follows; deciders in the direct-eapol row (post/prio/txdone/fallback) and the `eapol{user,tid,
  wptr}` TXQ key in the a34 row.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111;
  ap_mlme=0/1 unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; the round398 line (CLIENT_EARLY=1) is the radiating template.  Other values unchanged
(fix=1 ctl=0 aid=0 dtg=1 dtr=1 nl=1 dtm=2000 gap=20 keepalive=1000/0 stock_parity=1 vap_two_cycle=0
set_mac_twice=0 F1b CLIENT=1 D2H_KICK_S=2 PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1
DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1 DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2
AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5 stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1
wedge_recover=1).  Wrapper deltas: (a) A28 identity gates expect ap_mlme=2; (b) print the host-sme +
sta-ops host-sme rows, the A37/user_cfg w row, the A34 eapol{...} decider and the direct-eapol
post/prio/txdone/fallback deciders; (c) keep the hostapd -dd syslog capture (-s + logread -f);
(d) **verify the monitor A50 window before using A69** (round397 invalid; round398 verified reference).

## 4. Expected first-fire reads (round402-a118fix10, in order)

1. SAE completes; provisioning rows complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0; rate cfg ok).
2. **New TX-status witness** in `tx-witness direct-eapol`: `post_ok>=1 post_fail=0 post_committed>=1
   txdone_posts>=1 txdone_total>0 txdone_base<=txdone_total txdone_after=0|>0 txdone_seen=0|>=1
   txdone_ms=... fallback_reposts=0|>=1`, plus `prio_waits=W prio_wait_ms=M prio_skips=0`.
   Meaning: `txdone_after>0 / txdone_seen>=1` = the firmware reported direct-leg TX status after our
   committed post (MAC transmitted class-5 direct frames); `txdone_after=0 txdone_seen=0 fallback_reposts>=1`
   = H2D committed but no direct-leg status - the MAC/leg path is the wall (next decode: firmware
   g0-id6 data-type handler / class-5 consumer), independent of the monitor.
3. **EAPOL msg1 on air (primary, verified monitor):** client wpa_supplicant logs "EAPOL-Key msg 1/4" and
   sends msg2; from a VERIFIED monitor window A69 `eapol_to_client>=1` with 153-B FromDS EAPOL frames
   (round398 reference).  Then hostapd receives msg2 and sends **"Send EAPOL-Key msg 3/4"**; 4-way
   completes: hostapd PTKINITDONE / **AP-STA-CONNECTED**, change **AUTHORIZED found=1** (A104 repost),
   client **CTRL-EVENT-CONNECTED**, then A69 protected mgmt (protected deauth, P bit + MMIE).
4. Failure discrimination: `prio_waits>0 && prio_skips>0` -> priority window held beyond 60 ms;
   `post_fail>0` after 8 attempts -> sustained H2D announce/wire congestion; `txdone_after=0` with a
   verified air-negative -> firmware/MAC direct-class path (non-host); `txdone_after>0` but no air with
   a verified monitor -> decodability/rate of the direct class (next decode the class-5 descriptor).

## 5. Risks (honest list)

1. The 0x01F3 event has no per-frame id ([U] body layout): the witness is a proxy - events are also
   generated by hostapd's own direct mgmt frames.  In the msg1 window the delta is still the best
   available discriminator; the row exposes base/total/after/seen/ms so a fire can interpret it.
2. The completion fallback re-posts a committed direct frame once when no status arrives (bounded per
   fire); duplicate EAPOL msg1/msg3 frames are harmless (replay counter + hostapd retry), but a monitor
   may see duplicates.
3. The fallback only applies to unicast unprotected EAPOL (msg1/msg3); protected/mcast mirrors keep the
   fix9 behavior.
4. The round401 failure class is not yet root-caused - fix10 makes it observable and adds deterministic
   gating/fallback; it does not change the data path or the A107 window.
5. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent (bring-up); hostapd -s capture required (CONFIG_DEBUG_FILE off in the box build).

## 6. Tests / verification pins (host-only)

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **770f01e60098346eabfb0ca975c5960248a8cf0b93611edac4ecbc74e40e7e34 2266732 B**
  deploy   **7af6d7c95828deceb7306f41fc2facadfd9fd012ba1c5b2f573c5e5028531c0e  702672 B**
* Built-module checks: the TX-status getter/row strings (txdone_posts/total/base/after/seen/ms,
  fallback_reposts, 0x01F3 diagnostic), the 8-attempt helper and the bounded prio-wait strings are in the
  .ko; modinfo parm count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 **66/66** (A118-fix9 guard adjusted for the superseded
  5-attempt budget + new A118-fix10 guard: TX-status witness / 8-attempt committed-safe retry / 0x01F3
  fallback), A60 KAT PASS, A56 ctx-init 24/24.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 85,800 B, 2092 lines, 69 hunks, 11 files, +1440/-78; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix10/fwd-rev-check.txt.

## 7. Scope / untouched

Only the driver files in patch 0088 + lane tooling (A68/A60 KAT sources) + report/pins/evidence.  No
firmware write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no
firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged; data path and A107 window semantics
untouched (mirror-only behavior + read-only witness changes).

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base patch 0087 67c1f379...
round391 dd4d01d3... 2246184 B; round392 11eccc77... 2248832 B; round393 b4b448fe... 2251340 B;
round394 59b3fb3b... 2255620 B; round395 aa3fab70... 2257600 B; fix6b 03ac22f9... 2261680 B;
fix7 (round398 on-air / round400 loss) 19714a4b... 2262904 B; fix9 2eb6fb1c... 2263976 B
new module  770f01e60098346eabfb0ca975c5960248a8cf0b93611edac4ecbc74e40e7e34 2266732 B 111 params
new deploy  7af6d7c95828deceb7306f41fc2facadfd9fd012ba1c5b2f573c5e5028531c0e  702672 B
patch 0088  696a1b93445ac9bed4addb6bd72d69358b04d33dba2bbb8a4439a4ceec3095af 85800 B
            2092 lines 69 hunks 11 files +1440/-78
new file hashes: hi5622_data_tx.c d33b9cd1...5471d67f; h2d_send.c 2b91fa83...f549f4c6;
  hi5622_mgmt.c d537283b...e5a469; hi5622_mgmt.h 0f7eb952...9a428e; (other patch-0088 files as before).
KAT 28/28 blocks PASS (A68 66/66; A60 PASS; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports;
A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha f355a650; firmware F1b sha bac39a19;
box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on); hostapd
2026.08.07~831364bf.
