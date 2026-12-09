# A118-fix - WPA3-SAE association forwarding: ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...2,230,844 B, 111 params, patch 0087 sha 67c1f379).  New module dd4d01d3... (2,246,184 B,
111 params); strip-debug deploy 58034138... (692,312 B).  NO new module parameter: the existing ap_mlme parameter gains the value **2** (host userspace AP-SME mode); params
stay 111 and every ap_mlme=0/1 path is unchanged.  Patch 0088 sha fd33ff2d... over 8 driver files.
Read first: the A118 report (next/trackA/A118-wpa3-sae-pmf-bringup.md) and the round390-a118-diag fire
evidence quoted by the lead (hostapd -dd, WPA3 wave).

## 0. Verdict (what the fire proved and what this patch does)

The round390 fire proved A118's SAE half works: the driver forwarded 2 auth frames (fwd=2), hostapd ran
the SAE exchange, the client log shows SAE completed - "SAE authentication transaction 2 status 0" then
"SAE completed - setting PMK for 4-way handshake".  It also proved the association never reached
hostapd: no EAPOL msg1, hostapd never saw the STA.

Root cause (refined from the fire counters): in the A118 configuration hostapd runs in **device AP-SME**
mode (the driver advertises WIPHY_FLAG_HAVE_AP_SME at ap_mlme=1, hi5622_cfg80211.c:806-813), and
hostapd's device-mode subscription registers only action frames + all Authentication frames
(driver_nl80211.c:3316-3342 nl80211_mgmt_subscribe_ap_dev_sme) - it never subscribes to Association
Request frames.  cfg80211 only hands a management frame to userspace when a matching registration exists
(net/wireless/mlme.c cfg80211_rx_mgmt_ext registration walk), so **forwarding the assoc frame to
hostapd through cfg80211 can never work while the wiphy advertises device AP SME**.  The driver's own
in-driver assoc path did answer the assoc in the fire (assoc_rsp_tx=1), but then returned early when the
g0-id1 0x07D2 asoc-state-1 post failed (the wire row's asoc_syn=1 is the FAILURE counter), before
cfg80211_new_sta() (host=0), so hostapd never got NEW_STATION and never started the 4-way.
(The lead-suggested cfg80211_rx_mlme_mgmt() is station-mode-only: it accepts auth/deauth/disassoc and
runs the station SME, net/wireless/mlme.c:163-198; it cannot carry an AP association request.)

Fix direction (per the lead): make hostapd the userspace AP SME - the standard mac80211+hostapd split.
Implemented as a new **ap_mlme=2** mode:

1. the wiphy does **not** advertise device AP SME (it keeps NL80211_FEATURE_FULL_AP_CLIENT_STATE exactly
   as mac80211 does), so hostapd runs its userspace AP SME and subscribes to Authentication,
   (Re)Association Request, Disassociation, Deauthentication, Probe Request and Action frames
   (driver_nl80211.c:3269-3313 nl80211_mgmt_subscribe_ap);
2. the AP MLME never claims a management frame in this mode - the pre-existing hi5622_mgmt_deliver()
   path forwards every g1-id13 frame to cfg80211/hostapd (the rx_parse=2 mgmt-delivery duplicate is
   suppressed so hostapd sees each frame exactly once);
3. hostapd answers the association itself through .mgmt_tx, then creates the station through
   NL80211_CMD_NEW_STATION (.add_station); the driver provisions the firmware per-station context
   (g0 id7 user_add + the two 0x07D2 asoc states + the per-user config/rate family) from the
   (Re)Assoc Request IEs cached when the frame was forwarded - resume-only (A108), no in-driver assoc
   response and no cfg80211_new_sta();
4. hostapd then runs the 4-way (EAPOL msg1 through the normal data path) and authorizes the peer via
   .change_station; the A112 DP probe kick and the A108 resume-only repost logic still run on the
   AUTHORIZED edge (the provisioned mask=0x7 makes the repost a no-op that only arms the probe).

Mode selection is load-time by necessity, not by choice: the AP-SME capability is fixed at
wiphy_register and hostapd derives its SME mode from NL80211_ATTR_DEVICE_AP_SME
(driver_nl80211_capa.c:1424-1432).  A runtime detector of "host userspace SME is active" cannot be
consulted before that decision - which is exactly why ap_mlme (the existing parameter that already
selects the AP-MLME capability) gains value 2 instead of adding a 112th parameter.  The pure predicate
hap_mlme_host_sme() is KAT-tested; hap_mlme_gate() still returns 1 only for exactly 1, so the WPA2
accepted line is untouched.

The second possible fix - making the device-SME in-driver assoc path notify cfg80211 even when a
firmware bookkeeping post fails - is NOT implemented here (out of scope; the host-SME line does not use
the in-driver assoc path).  It is recorded as an additional finding for the device-SME/PMF hybrid line.

## 1. Fire evidence (round390-a118-diag) re-read

| dogtag | value | reading |
| --- | --- | --- |
| auth | rx_auth=2 rx_auth_ing=2 fwd=2, client SAE completed | A118 auth forwarding works |
| assoc response | assoc_rsp_tx=1 | the in-driver AP MLME answered the assoc |
| host notify | host=0 | cfg80211_new_sta() was NOT sent -> hostapd never saw the STA |
| user_add | user_add=0 | this counter counts FAILURES only; 0 is not a failure |
| asoc_syn | asoc_syn=1 | the g0-id1 0x07D2 **asoc-state-1 post failed** -> early return before the notify |
| change hook | hook{change=2 auth=0 found=0} | hostapd never authorized a station (none existed) |
| EAPOL | data-tx eapol posts=0 | hostapd never started the 4-way |

So the driver answered the association and then abandoned the station silently.  Under the host-SME
design this cannot happen: the driver does not answer the assoc and does not own the notify; hostapd
drives both, and the driver only provisions the firmware context on hostapd's explicit add_station.

## 2. Implementation (patch 0088: 8 files, +516/-28 lines, 22 hunks)

* **hi5622_ap_mlme_logic.h / .c**: add `HAP_MLME_HOST_SME 2u`, `HAP_MLME_MAX 2u`, and the pure
  predicate `hap_mlme_host_sme()` (exactly 2).  `hap_mlme_gate()` is unchanged (exactly 1).
* **hi5622_cfg80211.c:814-826**: wiphy capability split - ap_mlme==1 keeps the accepted device-AP-SME
  advertisement; ap_mlme==2 advertises NL80211_FEATURE_FULL_AP_CLIENT_STATE only and logs
  "cfg80211: DEVICE AP SME NOT advertised (ap_mlme=2 host userspace AP-SME mode) ...".
* **hi5622_ap_mlme.c**:
  - deliver hook (:2698): in mode 2 return 0 immediately (never claim; `hap.rx_host_sme++`), so the hcc
    dispatch runs hi5622_mgmt_deliver()/rx_parse;
  - assoc-IE cache (:388, table of 4, own spinlock, bounded 512-B IE copy, oldest evicted; called from
    the HCC service thread - never blocks, never allocates);
  - `.add_station` provisioning (:2353): takes the cached IEs, transforms the RSSI to the vendor
    encoding (dBm+100 clamped), then RESUME-ONLY posts user_add -> 0x07D2 state 1 -> state 3 ->
    (ap_mlme_user_cfg) per-user config family -> rate_vector_cfg -> rate_ctx_init, arms
    hi5622_data_tx_peer_set() and records the hap mirror with fw_keying_mask=0x7;
  - del/flush (:2473/:2495) drop the cached request + mark the mirror unassociated (firmware user record
    deliberately kept, A108);
  - ap_up (:2827-2898) accepts 1 and 2 (mode 2 still gets the start-AP machinery it needs: hap state,
    0x02EA management filter 0x3c15, early RX window, sta_ops AP netdev); mode-aware log;
  - new status row (:3104): `ap-mlme host-sme: mode=%u rx_host_sme=%u rx_assoc_fwd=%u fw_sta_ok=%u
    fw_sta_fail=%u fw_resume=%u cache_ok=%u cache_miss=%u cache_evict=%u teardown=%u`.
* **hi5622_mgmt.c:589-604**: forward path caches the (Re)Assoc Request IEs before cfg80211_rx_mgmt() and
  counts a delivered host-SME assoc in hi5622_ap_mlme_host_sme_fwd (the key decider: cfg80211 returned
  true, i.e. hostapd's registration matched).
* **hi5622_rx_parse.c:202-212**: in mode 2 the mgmt branch of the rx_parse=2 path is skipped - the legacy
  mgmt hook already delivered the frame; a duplicate assoc/auth frame would make hostapd process it twice.
* **hi5622_sta_ops.c**: mode-2 `.add_station` branch (:314-357): calls the AP-MLME provisioning helper
  outside c->lock (lock order hap.lock -> c->lock, same as the AP MLME work item), then adds the host
  station table entry/flags and returns; helper failure => the association is refused (fail closed).
  A static hsop_mirror_flags() now holds the flag mirror; the ap_mlme=1 add path keeps its two firmware
  posts exactly.  `.del_station` calls the cache/mirror cleanup in mode 2.
* No firmware/register writes; no new module parameter; params 111; the accepted A33 WPA2 line
  (ap_mlme=1) is byte-identical in behaviour (only new log/status rows).

## 3. Bench/WPA3 bring-up configs and fire line

Nothing changes in the hostapd/client configs from A118 (section 6 of the A118 report):
hostapd-wpa3-sae.conf (wpa_key_mgmt=SAE, ieee80211w=2, sae_pwe=0, BIP-CMAC-128 default) and the
wpa_supplicant SAE profile (key_mgmt=SAE, ieee80211w=2, sae_pwe=0).  hostapd detects the mode by itself
(device_ap_sme=0) and subscribes the full AP management set.

Fire line = the audited A33 line of round390-a118 (fix=1 ctl=1 aid=0 dtg=1 dtr=1 nl=1 dtm=2000 gap=20
keepalive=1000/0 stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1 CLIENT_EARLY=1 D2H_KICK_S=2
AP_MLME=1 PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1 DATA_TX_CCMP=1 AP_MLME_USER_CFG=1
DATA_TX_KICK=1 DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2 AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5
stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1 wedge_recover=1) with **ONE delta: AP_MLME=2** in the
rung env / insmod line (the module parameter ap_mlme=2).  The module line already carries mgmt_tx=1,
mgmt_rx=1, mgmt_filter=1, wpa_keys=1, sta_ops=1, eapol_rx=1, data_tx=1 - no parameter change.
Wave-wrapper note: the A28 identity gates that assert `ap_mlme=1` must expect 2 in this wave, and the
rung must pass AP_MLME=2 into the box script.  No firmware/box/firewall change; one attended fire.

## 4. Expected first-fire reads (deciders, in order)

1. Load: dmesg `cfg80211: DEVICE AP SME NOT advertised (ap_mlme=2 host userspace AP-SME mode): hostapd
   subscribes auth/assoc/probe frames and answers them itself...`.
2. start_ap: dmesg `ap_mlme: AP VAP ... UP (... mode=host-userspace-sme): FSM 3 -> 1 ...` and the
   existing `ap_mlme: mgmt-subtype filter ... bits 0x3c15` line (start-AP machinery unchanged).
3. hostapd -dd: `nl80211: Setup AP(wlan0) - device_ap_sme=0`; `nl80211: Subscribe to mgmt frames with
   AP handle` (the full subscription); SAE lines; then, for the client, the assoc request processing,
   `... hostapd_drv_sta_add` / NL80211_CMD_NEW_STATION, the assoc response TX, and hostapd
   `AP-STA-CONNECTED` after the 4-way.  hostapd logs `Could not add STA to kernel driver` if the
   driver's add_station fails - that is the fail-closed path, see 4.7.
4. Driver dmesg: `cfg80211: mgmt RX delivered (subtype 0x00 ...)` for the assoc request, then
   `ap_mlme: host-SME station <mac> AID <aid> provisioned (mask=0x7, <n> assoc-IE bytes, rssi <v>): g0
   id7 user_add + 0x07D2 states 1/3; no assoc response and no cfg80211_new_sta - hostapd is the AP SME`,
   and `sta_ops: STA <mac> added via host userspace AP SME ...`.
5. cfg80211_status (one sysfs read): `ap-mlme host-sme: mode=2 rx_host_sme>=N rx_assoc_fwd>=1
   fw_sta_ok=1 fw_sta_fail=0 fw_resume=0 cache_ok=1 cache_miss=0 cache_evict=0 teardown=0` and the
   existing wire row `hook{change>=2 auth>=1 found>=1 ...}` (hostapd authorizes the peer).
6. 4-way: hostapd PTKINITDONE, data-tx EAPOL msg1 posts > 0, client `CTRL-EVENT-CONNECTED` (A33
   PASS-FULL criteria).
7. A69: hostapd_cli deauthenticate <client> -> a protected deauth (FC P bit set, host_len+16 MMIE) on
   air + `cfg80211: mgmt TX posted (subtype 0x0c ... robust=1 protected=1 mfp=1)` (the A118 item-2
   path; still gated by the STA_FLAG_MFP mirror, which hostapd now sets through .change_station after
   the 4-way).
8. Failure discrimination: (a) rx_assoc_fwd=0 -> hostapd did not register assoc (mode not 2, mgmt_rx=0,
   or the wiphy still advertises device AP SME); (b) `cache_miss>0` / `fw_sta_fail>0` -> the assoc
   request did not reach the forward path before hostapd's add_station, or a firmware context post
   failed (the assoc is refused); (c) hostapd `Could not add STA` with fw_ok=1 -> the driver's host
   table/flags; (d) auth works but no assoc in hostapd -dd -> check the mgmt filter row and the
   device_ap_sme=0 line; (e) EAPOL posts=0 but AP-STA-CONNECTED never appears -> 4-way TX/wedge class.

## 5. Risks (honest list)

1. **First end-to-end exercise of the hostapd userspace-AP-SME split on this full-MAC driver.**  In this
   mode probe responses, auth responses (incl. SAE commit/confirm) and the assoc response all go through
   .mgmt_tx, where the earlier A27 lane saw auth-class completion latency; later (A33) rounds showed the
   same carrier completes, so the expectation is positive but this exact combination is new.
2. **hostapd-assigned AID vs the firmware user id.**  The driver now uses hostapd's AID for the g0-id7
   user_add (hostapd owns AID allocation in userspace-SME mode).  The first association is the
   acceptance target; a re-association where hostapd assigns a different AID would hit the A108
   resume-only mask (user_add skipped) - recorded as [U] for a later reconnect check.
3. **Cache fail-closed:** if the assoc frame never reaches the forward path (e.g. mgmt_rx=0, filter not
   delivered), add_station refuses and hostapd sends a failure assoc response - a clean, visible failure
   (cache_miss/fw_sta_fail), not a half-configured station.
4. **add_station latency**: the firmware provisioning runs synchronously inside hostapd's
   NL80211_CMD_NEW_STATION, i.e. BEFORE hostapd sends the (Re)Association Response (hostapd calls
   add_associated_sta before send_assoc_resp).  With frame_gap_ms=20 and ~9 subframes (user_add + 2 asoc
   states + up to 5 user-cfg bodies + rate cfg + ctx-init batch) the response can be delayed by a few
   hundred ms.  The client assoc timeout should absorb it, but watch the response timing / any client
   assoc retries; if it becomes a problem, post only user_add + the two asoc states synchronously and
   defer the user-cfg/rate family to an immediate work (the A104/A105 delayed-work pattern), or reduce
   the family set for this line.
5. **Data-plane wedge** (A115) is orthogonal: ping/RX deciders still need a healthy boot; report the boot
   type separately.
6. **Device-SME path defect found:** on ap_mlme=1 the in-driver assoc path returns early after the
   response when a g0-id1 0x07D2 post fails, before cfg80211_new_sta - the round390 signature.  Not
   fixed here (out of scope; the host-SME line avoids the path).  It remains a candidate follow-up for
   the PMF hybrid line.
7. **Flags are mirrored, not enforced** (as before): hostapd owns the auth/assoc/authorized policy.

## 6. Tests / verification pins (host-only)

* Two clean builds, byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8 (build/audit/a118fix/build1.log = build5,
  build2.log = build6).
  module   dd4d01d3af8721f2ae2f687a10995967a0e4fa353343eea87c917401f32a7a80 2246184 B
  deploy   5803413860804ef74e21474dea6a328802ef50b7829cb8d57d6aafc7ddd99670  692312 B (strip-debug,
  .symtab/.strtab kept, no .debug_*)
  (base A118 module 6de1b06c... preserved at /tmp/a118fix/baseline-art/; the live artifacts dir now
  carries the A118-fix build).
* Built-module checks: hap_mlme_host_sme + hi5622_ap_mlme_host_sme_{cache,sta_add,sta_del,flush} symbols
  present; the new log/decider strings are in the .ko; modinfo parm count 111 (no new parameter); the
  ap_mlme parameter description documents value 2.
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 block is now 54/54 (was 49/49) with 5 new A118-fix checks
  (pure mode gate exactly-2 vs WPA2 exactly-1; wiphy capability split; never-claim deliver + ap_up mode
  acceptance; assoc cache + .add_station provisioning + no-double-mgmt-delivery hooks; ap_mlme=1 path
  unchanged strings).  All earlier A106a..A118 guards intact.  build/audit/a118fix/kat-run.log,
  kat-a68.txt.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088: base = the A118 tree state, forward/reverse byte-identical through git apply
  --check/apply/-R (fwd == new tree, rev == base tree; diff excludes only build products).
  29163 B, 729 lines, 22 hunks, 8 files.  build/audit/a118fix/fwd-rev-check.txt.

## 7. Scope / untouched

Only the 8 driver files above (patch 0088) + lane tooling (A68 KAT source, run-kat.sh A68 link line) +
report/pins/evidence.  No firmware write, no register write, no device/fire contact, no
build/linux-kbuild/waves/ change, no firewall/box change, no commit.  Params 111; ap_mlme=0/1 paths
unchanged; the A118 item-1/item-4 work is untouched.

## 8. Pins

base (A118) module  6de1b06c402bef5416f746fe940e3f7974b69dc6aaa56505edf31d89b16c33c2 2230844 B 111 params
base (A118) deploy  a20df192b6d9e29c2c72deb8bdbbd53ff7e42f3b10fe79158b91e08ecd77bf5b 685080 B
base patch 0087      67c1f37991b8271ec4d77701a381ba5b7c1c4d714f702c7dd447ecb0b9b01f7b (A118)
new module           dd4d01d3af8721f2ae2f687a10995967a0e4fa353343eea87c917401f32a7a80 2246184 B 111 params
new deploy           5803413860804ef74e21474dea6a328802ef50b7829cb8d57d6aafc7ddd99670  692312 B
patch 0088           fd33ff2d9b5a577a00a909b2ba5d11ee5121db1667dc117e76bb14f971728b68 29163 B 729 lines
                     22 hunks 8 files
base file hashes -> new (the 8 touched files): hi5622_ap_mlme.c
  45c0d1dc...6b2b8c -> 5221ad36...9ea72c; hi5622_ap_mlme.h 3ac393fe...d5ee1e -> 1eefc23a...beb6781;
  hi5622_ap_mlme_logic.c 02574068...2d1ab4 -> 8ccf6b63...39b5bd; hi5622_ap_mlme_logic.h
  93af658b...b41ed2 -> 36c0ae29...7d7969; hi5622_cfg80211.c b54798be...55c536 -> 9569a3e3...15ea378;
  hi5622_mgmt.c fff46ef6...fa2d62f -> e2852f12...462aa2; hi5622_rx_parse.c eec47842...d630b828 ->
  59675009...30730c23; hi5622_sta_ops.c 54c0195d...522f71 -> 498e6f03...6cecda.
KAT 28/28 blocks PASS (A68 54/54 incl. 5 A118-fix guards); host harness 55/55 PASS.
References pinned: A118 report; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha
f355a650; firmware F1b sha bac39a19; hostapd 2026.08.07~831364bf full/mbedtls (device_ap_sme path
source: driver_nl80211.c:3269-3313, driver_nl80211_capa.c:1424-1432; userspace-SME assoc completion:
ieee802_11.c handle_assoc/add_associated_sta/handle_assoc_cb, hostapd.c:5779/5898).
