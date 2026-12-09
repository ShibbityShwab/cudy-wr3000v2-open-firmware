# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round393; module 59b3fb3b)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **59b3fb3b...** (2,255,620 B, 111
params); strip-debug deploy **1f4f0e0c...** (697,192 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended three times, sha **a91e8d3d...**, 50,383 B / 1211 lines / 32 hunks /
8 files, +914/-38) covers the mode-2 glue, the round391 auth-time pre-add fix, the round392 mgmt-TX
retry/witness fix and the round393 station-lifecycle fix.  Read first: the A118 report and the four fire
records (round390-a118-diag, round391-a118fix, round392-a118fix2, round393-a118fix3).

## 0. Verdict chain (390 -> 393) and what this amendment fixes

**round390 (A118 dev-SME):** SAE auth forwarding worked but the association never reached hostapd
(in-driver assoc answered, cfg80211_new_sta lost on the failed 0x07D2 post; the device-mode hostapd
never subscribes assoc).

**Fix:** hostapd becomes the userspace AP SME via **ap_mlme=2** (load-time selector; the AP-SME wiphy
capability is fixed at wiphy_register; the mode also keeps params at 111).  Wiphy without device AP SME;
AP MLME never claims a frame; hi5622_mgmt_deliver forwards every g1-id13 frame to cfg80211/hostapd;
(Re)Assoc Request IEs are cached; firmware per-station context is provisioned when hostapd creates the
station; no in-driver assoc response, no cfg80211_new_sta().

**round391:** hostapd rejected every SAE Authentication with status 17 because its FULL_AP_CLIENT_STATE
auth-time pre-add (ap_sta_re_add -> NEW_STATION without ASSOCIATED, AID 1 workaround) required the
assoc-IE cache.  **Fixed** by accepting the pre-add host-only and provisioning at the assoc-time
station update.

**round392:** the SAE exchange ran and the client received hostapd's SAE commit response, but hostapd's
SAE Confirm was rejected (status 1) and two hostapd management requests were refused at the driver's
frame-post gate.  **Fixed** by the mgmt-TX pre-commit retry + failure-class deciders + forwarded-frame
witness (and the hostapd -dd syslog capture recipe, which round393 then used successfully).

**round393 (this amendment):** SAE now completes on BOTH sides
(`SAE: State Nothing -> Committed (Sent Commit)`, `authentication reply ... auth_transaction=1 resp=0`,
`SAE: peer-send-confirm 1`, `State Committed -> Confirmed (Sent Confirm)`, `State Confirmed -> Accepted
(Accept Confirm)`, `RSN: Cache PMK from SAE`) and the association succeeds, but hostapd's station
lifecycle failed and the 4-way never started:
- assoc #1: `Add associated STA ... (added_unassoc=1)` -> `NL80211_CMD_SET_STATION ... aid=1 flags
  set=0xbc mask=0xbc` -> **result -16 (EBUSY)** -> `Could not set STA to kernel driver`.  Cause: our
  mode-2 change called the provisioning helper, one of whose frame posts hit a transient gate refusal
  (-EBUSY); no retry existed there.
- assoc #2 (added_unassoc=0 after the failure): `sta_remove ... --> -2`, then `NEW_STATION aid=1 flags
  set=0xbc mask=0xbc` -> our add ran the helper and **succeeded after ~2 s** (full firmware posts).
- assoc #3 (client retransmission): `sta_remove ... --> 0` (our del: found the entry) then
  `NEW_STATION` -> **result -2 (ENOENT)**: our del had **cleared the cached assoc IEs**, and the
  helper also re-provisioned instead of resuming, so the cache lookup missed.
- hostapd still ACKed an assoc response and marked the STA associated (aid 1), but the driver had no
  station entry at that point.  `handle_assoc_cb` then ran `ap_sta_bind_vlan()` ->
  `NL80211_ATTR_STA_VLAN ... failed: -2` (our .change_station returned -ENOENT for the unknown station)
  -> `goto handle_ml` -> **hostapd_new_assoc_sta() never ran -> wpa_auth_sta_associated() never ran ->
  no "Send EAPOL-Key msg 1/4" -> A33 eapol_posts=0**, the 4-way never started.  (The round393 driver
  rows corroborate: `fw_sta_ok=1 fw_sta_fail=2 fw_resume=1 cache_ok=2 cache_miss=1`,
  `stations=0 added=1 deleted=1 refused=3`, `hook{change=2}`.)

**Fix (this amendment) - ap_mlme=2 station lifecycle:**
1. the assoc-IE cache is a **PEEK, never consumed**, and `.del_station` **keeps** the cached request and
   the firmware user record (hostapd's remove/re-add churn must not lose them);
2. `hi5622_ap_mlme_host_sme_sta_add()` has a **fast path**: mask 0x7 already complete -> mark the mirror
   associated and return 0 with **no firmware post** (the re-add is bookkeeping, not provisioning), and
   retries the post sequence up to 3 times on a pre-commit -EBUSY (resume-only mask => no double post);
3. `.add_station` ALWAYS returns 0 for a valid STA: duplicate entry = update; firmware-context failure =
   degraded host-only entry (deciders add_degraded/fw_sta_fail) - never -ENOENT/-EEXIST/-EBUSY;
4. `.change_station` NEVER fails in mode 2: it provisions when the ASSOCIATED update arrives and the
   context is missing, otherwise it finds, auto-creates or updates the host-side entry (AID update
   included) so hostapd's VLAN SET_STATION, flag updates (AUTHENTICATED/ASSOCIATED/MFP/AUTHORIZED) and
   GET_STATION all succeed; the 0->1 AUTHORIZED edge still triggers the A104 repost (mask 0x7 -> no wire
   posts, arms the A112 DP probe);
5. `.del_station` in mode 2 is host-only: entry removed, mirror unassociated, **no user_del/kick wire
   frame** (a wire teardown during the re-add cycle would tear down the context hostapd is re-adding);
6. deciders: host-sme row gains `add_fast / add_retries`; a new `sta-ops host-sme:` row reports
   `add_ok/add_dup/add_degraded/last_add_rc/change_ok/change_autocreate/change_degraded/last_change_rc/
   del_hostonly`.

**EAPOL msg1 path verified statically:** hostapd sends EAPOL via the l2_packet path on wlan0 (no control
port offload advertised), so it reaches our ndo_start_xmit; `hdtx_decide_tx()` lets EAPOL through the
unauthorized gate (`!peer_authorized && !is_eapol`) but NOT through the unknown-peer gate, which is why
the consistent station entry + provisioned peer bind is required (now guaranteed); the provisioning calls
`hi5622_data_tx_peer_set(aid)` and the A34 path queues the frame on the station's firmware user.  The
A112 DP probe gate allows the frame while not armed (in_flight 0).

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118, ap_mlme=1 | SAE auth ok, no assoc | dev-SME hostapd never subscribes assoc; in-driver notify lost |
| round391-a118fix | dd4d01d3, mode 2 | SAE auth answered status 17 | auth-time pre-add refused |
| round392-a118fix2 | 11eccc77, mode 2 | SAE commit response TX+RX ok; hostapd SAE Confirm rejected status 1; 2 mgmt TX refusals | hostapd SAE state; retry/deciders/witness added |
| round393-a118fix3 | b4b448fe, mode 2 | **SAE completes both sides, assoc succeeds**, but NEW_STATION -2 / set_sta_vlan -2, no EAPOL msg1 | station lifecycle: cache cleared by del, no fast resume, change -ENOENT; handle_assoc_cb aborts at vlan bind |
| next round394-a118fix4 | 59b3fb3b, mode 2 | acceptance: station add/change always succeed, vlan OK, EAPOL msg1 TX, 4-way, AP-STA-CONNECTED, A69 | section 4 |

Mode-2 AP-MLME counters remain structurally zero (never claims); the authoritative deciders are the mgmt
row (rx_events/delivered, txerr, host_sme_rx), the host-sme row (unassoc_add/assoc_prov/add_fast/
add_retries/fw/cache), the sta-ops rows (stations + new host-sme lifecycle row), the driver dmesg TX/RX
lines and the hostapd -dd syslog capture.

## 2. Implementation (patch 0088: 8 files, +914/-38 lines, 32 hunks)

* **hi5622_ap_mlme_logic.h/.c**: HAP_MLME_HOST_SME 2u, HAP_MLME_MAX 2u, pure hap_mlme_host_sme()
  (gate stays exactly-1 for the WPA2 line).
* **hi5622_cfg80211.c**: wiphy split - ap_mlme==1 keeps device AP SM; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only and logs "DEVICE AP SME NOT advertised ...".
* **hi5622_ap_mlme.c**:
  - mode-2 deliver hook never claims (rx_host_sme++), legacy mgmt path forwards to cfg80211/hostapd;
  - (Re)Assoc Request IE cache: 4 entries, own spinlock, bounded IEs, evict-oldest; **peek semantics**
    (A118-fix4) so hostapd's remove/re-add cycles keep using the same request;
  - `hi5622_ap_mlme_host_sme_sta_add()`: fast resume path (mask 0x7 -> no post), pre-commit -EBUSY
    retry (x3), resume-only provisioning (user_add -> 0x07D2 1/3 -> user_cfg family -> rate cfg/ctx-init,
    data_tx_peer_set), hap mirror;
  - `has_ctx()` query; `sta_del()` keeps the cache + firmware user (host-only), `flush()` clears on AP
    down;
  - ap_up accepts mode 1/2 (mode 2 keeps the start-AP machinery: hap state, 0x02EA filter 0x3c15, early
    RX window, sta_ops AP netdev), mode-aware log;
  - status row: `ap-mlme host-sme: mode= rx_host_sme= rx_assoc_fwd= fw_sta_ok= fw_sta_fail= fw_resume=
    cache_ok= cache_miss= cache_evict= teardown= unassoc_add= assoc_prov= add_fast= add_retries=`.
* **hi5622_mgmt.c**: forwarded assoc IEs cache + rx_assoc_fwd; A118-fix3 management-TX pre-commit retry,
  txerr{...} failure-class deciders and the host-SME forwarded-frame witness (commit/confirm/assoc class
  counters + bounded verbose MPDU hexdump).
* **hi5622_rx_parse.c**: mode 2 skips the rx_parse mgmt duplicate delivery.
* **hi5622_sta_ops.c** (this amendment):
  - .add_station mode 2: auth-time pre-add host-only; associated add always succeeds (fast resume,
    duplicate update, degraded fallback);
  - .change_station mode 2: always succeeds - assoc-time provisioning when needed, find/auto-create/
    update the host entry for VLAN/flags/AID, flag mirror (AUTHORIZED/MFP), A104 repost edge;
  - .del_station mode 2: host-only remove; firmware user + cached IEs kept;
  - .get_station/.dump_station see the entry once hostapd created it;
  - new `sta-ops host-sme:` status row with the add/change/del lifecycle deciders.
* No firmware/register writes; no new module parameter; params 111; ap_mlme=0/1 unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; all other values unchanged (fix=1 ctl=1 aid=0 dtg=1 dtr=1 nl=1 dtm=2000 gap=20
keepalive=1000/0 stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1 CLIENT_EARLY=1 D2H_KICK_S=2
PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1 DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1
DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2 AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5
stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1 wedge_recover=1).  Wrapper deltas for round394:
(a) A28 identity gates expect ap_mlme=2; (b) print the **host-sme** row and the new **sta-ops host-sme**
row in the A28 capture pack (the current pack greps only the first three `ap-mlme` rows, so the host-sme
deciders were absent from box-out in round393 - they were only in a28/cfg80211_status.txt); (c) keep the
hostapd -dd syslog capture (`-s` + `logread -f`, working since round393) and keep the SAE/STA/assoc
grep; (d) the in-driver A28 rows auth_rsp_tx/assoc_rsp_tx/probe_posts remain structurally 0 in mode 2 -
do not gate on the A28 AUTH/ASSOC RESULT lines or the probe-response gate.

## 4. Expected first-fire reads (round394, in order)

1. Load: dmesg "cfg80211: DEVICE AP SME NOT advertised (ap_mlme=2 host userspace AP-SME mode)".
2. hostapd -dd (syslog): `device_ap_sme=0`, full mgmt subscription; SAE completes exactly as round393
   (`State Nothing -> Committed`, `peer-send-confirm 1`, `State Committed -> Confirmed`,
   `State Confirmed -> Accepted`, `RSN: Cache PMK from SAE`).
3. Auth-time pre-add: dmesg "sta_ops: unassociated (auth-time) station add <mac> accepted host-only";
   host-sme row `unassoc_add=1 fw_sta_fail=0`.
4. **Station lifecycle (the fix target):** for the assoc-time update the hostapd log must show
   `NL80211_CMD_SET_STATION` or `NEW_STATION` **without a negative result line** (no "-16", no "-2"), and
   driver dmesg either "host-SME station <mac> AID <aid> provisioned (mask=0x7, ...)" or "re-add resumed
   (context already complete, mask=0x7): no firmware post"; the new row
   `sta-ops host-sme: add_ok>=1 add_dup=.. add_degraded=0 last_add_rc=0 | change_ok>=1
   change_autocreate=.. change_degraded=0 last_change_rc=0 | del_hostonly=..`; host-sme row
   `assoc_prov>=1 add_fast>=1` expected on the retransmission churn; `fw_sta_fail=0 cache_miss=0`.
5. **VLAN binding:** hostapd log `set_sta_vlan(..., vlan_id=0)` followed by **no "failed: -2"** line, and
   the next lines are `hostapd_set_sta_flags` / the 4-way kickoff (not `goto handle_ml`).
6. **4-way kickoff:** hostapd log "Send EAPOL-Key msg 1/4" (or EAPOL-Key msg 1/4 hexdump) and
   `data-tx eapol: posts>0` in the A33 row; the netdev TX path sees the station (A34 peer/user bind), the
   EAPOL bypasses the unauthorized gate.
7. 4-way completes: hostapd PTKINITDONE / AP-STA-CONNECTED; change AUTHORIZED found=1 (driver change row
   authorized=1 authenticated=1 associated=1 mfp=1; A104 repost arms the A112 DP probe);
   client CTRL-EVENT-CONNECTED; A69 protected mgmt (hostapd_cli deauth -> protected deauth, P bit +
   host_len+16 MMIE, "mgmt TX posted (subtype 0x0c ... robust=1 protected=1 mfp=1)").
8. Failure discrimination: hostapd lifecycle negative line -> the new sta-ops host-sme row gives the
   rc; "Send EAPOL-Key msg 1/4" present but A33 eapol_posts=0 -> netdev TX drop (check data-tx peer-gate
   row / peer_bound / ap_ready); no "Send EAPOL-Key" at all -> handle_assoc_cb still aborted (look for the
   preceding hostapd error line and the lifecycle row); degraded=1 -> firmware provisioning failed (the
   firmware user/EAPOL path is then unproven).

## 5. Risks (honest list)

1. **EAPOL msg1 has never been exercised on this line with a hostapd-owned station**: the netdev TX path
   gates are verified statically (EAPOL bypasses authorization, requires a known peer + provisioned
   peer bind; now guaranteed) but the first fire proves it.  If hostapd sends msg1 and A33 eapol_posts
   stays 0, the drop is in ndo_start_xmit (data-tx peer gate/dropped counters identify it).
2. **Degraded fallback**: a firmware-provisioning failure no longer fails the config80211 add (hostapd's
   lifecycle must continue); the station then has no firmware user/peer bind and the 4-way cannot start -
   visible as add_degraded / fw_sta_fail, not silently hidden.
3. **Firmware user kept across hostapd's remove**: real client deauths now do not post user_del/kick in
   mode 2 (A108 resume design; AP-down flush clears).  Reconnect of the same MAC re-uses the firmware user
   and cached IEs; a changed AID is updated in the host table (firmware user_add is not re-posted -
   documented [U] risk on re-association with a new AID).
4. **mgmt TX retry latency** bounded (<=2 x 5 ms) and only pre-commit; a committed post is never retried.
5. **Data-plane wedge (A115)** orthogonal; **flags mirrored, not enforced**; **A69 HW MMIE append [U]**;
   RX MMIE validation absent (bring-up).
6. **Hostapd debug capture** depends on the -s/syslog recipe (CONFIG_DEBUG_FILE is off in the box
   full/mbedtls build) - keep it in the wrapper.

## 6. Tests / verification pins (host-only)

* Two clean builds, byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8 (build/audit/a118fix4/build1.log = build2,
  build2.log = build3).
  module   **59b3fb3bfd4fc781916b855fd15b2b99f7562d4a5912c833b4865d99299f464e 2255620 B**
  deploy   **1f4f0e0c4e98a3efa49edc170d019e9cad5631c4a6ca0ef5b818d814bc517e52  697192 B**
* Built-module checks: new strings (add_fast/add_retries, "sta-ops host-sme: add_ok=...", "re-add
  resumed ...", "host-only remove ...") present; modinfo parm count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 block now **60/60** (was 58/58) with 2 new A118-fix4 guards
  (lifecycle always succeeds incl. fast resume/degraded fallbacks/autocreate; remove/re-add churn keeps
  cache+user) on top of the 9 earlier A118 guards and all A106a..A118 checks.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 50,383 B, 1211 lines, 32 hunks, 8 files, +914/-38; forward/reverse
  byte-identical via git apply --check/apply/-R (fwd == new tree, rev == base A118 tree; diff excludes
  only build products) - transcript build/audit/a118fix4/fwd-rev-check.txt.

## 7. Scope / untouched

Only the 8 driver files (patch 0088) + lane tooling (A68 KAT source) + report/pins/evidence.  No firmware
write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no firewall/box
change, no commit.  Params 111; ap_mlme=0/1 unchanged.

## 8. Pins

base (A118) module 6de1b06c402bef5416f746fe940e3f7974b69dc6aaa56505edf31d89b16c33c2 2230844 B 111 params
base (A118) deploy a20df192b6d9e29c2c72deb8bdbbd53ff7e42f3b10fe79158b91e08ecd77bf5b 685080 B
base patch 0087     67c1f37991b8271ec4d77701a381ba5b7c1c4d714f702c7dd447ecb0b9b01f7b
round391 module     dd4d01d3af8721f2ae2f687a10995967a0e4fa353343eea87c917401f32a7a80 2246184 B
round392 module     11eccc778d38fbe0802e991e849125517807bd23329de294ce78281167ea6146 2248832 B
round393 module     b4b448fe27de52c8a5c2a3e810fad1d754046d70ed30e4196a451ae65bd47000 2251340 B
new module          59b3fb3bfd4fc781916b855fd15b2b99f7562d4a5912c833b4865d99299f464e 2255620 B 111 params
new deploy          1f4f0e0c4e98a3efa49edc170d019e9cad5631c4a6ca0ef5b818d814bc517e52  697192 B
patch 0088 (amended) a91e8d3d97930cde63812d821d07f78741846aa73229dd481cf4a1222856aca7 50383 B
                     1211 lines 32 hunks 8 files +914/-38
new file hashes: hi5622_ap_mlme.c 1d96a519...d78b072d3; hi5622_ap_mlme.h c93d20b7...023d3a4bea;
  hi5622_ap_mlme_logic.c 8ccf6b63...39b5bd; hi5622_ap_mlme_logic.h 36c0ae29...7d7969;
  hi5622_cfg80211.c 9569a3e3...15ea378; hi5622_mgmt.c 11c7a298...61f417;
  hi5622_rx_parse.c 59675009...30730c23; hi5622_sta_ops.c 50b3ffb2...1da0ed2b.
KAT 28/28 blocks PASS (A68 60/60 incl. 5+2+2+2 A118 guards); host harness 55/55 PASS.
References pinned: A118 report; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha
f355a650; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off,
CONFIG_DEBUG_SYSLOG on); hostapd 2026.08.07~831364bf sources (driver_nl80211 nl80211_mgmt_subscribe_ap,
wpa_driver_nl80211_sta_add UNASSOC_STA workaround, wpa_driver_nl80211_set_sta_vlan; ieee802_11.c
handle_auth/ap_sta_re_add/handle_auth_sae/handle_assoc_cb/ap_sta_bind_vlan; sta_info.c ap_sta_re_add;
hostapd.c hostapd_new_assoc_sta; wpa_auth.c wpa_auth_sta_associated; wpa_auth_glue.c
hostapd_wpa_auth_send_eapol).
