# A118-fix - WPA3-SAE association bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round391; module 11eccc77)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 2,230,844 B, 111 params, patch 0087 sha 67c1f379).  Current module **11eccc77...**
(2,248,832 B, 111 params); strip-debug deploy **81a71247...** (693,944 B).  NO new module parameter:
the existing ap_mlme parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and
every ap_mlme=0/1 path is unchanged.  Patch 0088 (amended, sha **9fda841b...**, 34,620 B / 858 lines /
23 hunks / 8 files) covers both the original mode-2 glue and the round391 auth-time-pre-add fix.
Read first: the A118 report (next/trackA/A118-wpa3-sae-pmf-bringup.md) and the two fire records:
round390-a118-diag (dev-SME line) and round391-a118fix (this mode).

## 0. Verdict (what the fires proved and what this patch does)

**round390 (A118 dev-SME).**  A118's SAE half worked (driver forwarded 2 auth frames, fwd=2; hostapd ran
SAE; client "SAE completed - setting PMK for 4-way handshake") but the association never reached
hostapd: the driver answered it in-driver (assoc_rsp_tx=1) and then returned early when the g0-id1
0x07D2 asoc-state-1 post failed (the wire row's asoc_syn=1 is the FAILURE counter) before
cfg80211_new_sta() (host=0), so hostapd never got NEW_STATION and never started the 4-way.
Separately, in this configuration hostapd runs in **device AP-SME** mode (the A118 wiphy advertises
WIPHY_FLAG_HAVE_AP_SME at ap_mlme=1) and its device-mode subscription registers only action frames +
all Authentication frames (driver_nl80211.c nl80211_mgmt_subscribe_ap_dev_sme), so it never subscribes
to Association Request and a forwarded assoc could not be delivered through cfg80211 anyway.  (A
runtime detector cannot fix that: the AP-SME capability is fixed at wiphy_register and hostapd derives
its SME mode from NL80211_ATTR_DEVICE_AP_SME; the suggested cfg80211_rx_mlme_mgmt() is station-mode-only
- net/wireless/mlme.c:163-198 - and cannot carry an AP association.)

**Fix direction (per the lead):** make hostapd the userspace AP SME - the standard mac80211+hostapd
split - selected by **ap_mlme=2** (load-time, because the wiphy capability must be decided at
register time; using the existing parameter keeps params at 111):
1. the wiphy does NOT advertise device AP SME and keeps NL80211_FEATURE_FULL_AP_CLIENT_STATE exactly as
   mac80211 does; hostapd then subscribes Authentication, (Re)Association Request, Disassociation,
   Deauthentication, Probe Request and Action frames (driver_nl80211.c nl80211_mgmt_subscribe_ap);
2. the AP MLME never claims a management frame; the pre-existing hi5622_mgmt_deliver() forwards every
   g1-id13 frame to cfg80211/hostapd (the rx_parse=2 mgmt duplicate is suppressed);
3. the driver provisions the firmware per-station context (g0 id7 user_add + the two 0x07D2 asoc states
   + the per-user config/rate family) from the (Re)Assoc Request IEs cached when that frame was
   forwarded - single-source resume-only (A108) - and never sends an assoc response or cfg80211_new_sta;
4. hostapd answers auth/assoc itself, runs the 4-way (EAPOL msg1 on the normal data path) and
   authorizes the peer via .change_station; the A112 DP probe kick + A108 repost guard still run on the
   AUTHORIZED edge (mask 0x7 makes the repost a no-op that only arms the probe).

**round391 (first ap_mlme=2 fire):** the mgmt RX path itself was NOT the problem.  The fire's own
deciders show it worked: cfg80211_status mgmt row `filter_posts=7 filter_errors=0 filter_bitmap=0x3c15 |
rx_events=17 delivered=17 malformed=0`, dmesg "cfg80211: mgmt RX delivered (subtype 0x04 ...)" and
"(subtype 0x0b ...)" for the client's probe/auth frames, and the AP-MLME row's zeros are **by design**
(mode 2 never claims a frame, so its rx_auth/rx_auth_ing/fwd/deliver-gates counters stay 0 - that is not
an RX failure).  The real blocker was downstream, at hostapd's FULL_AP_CLIENT_STATE **auth-time station
pre-add** (see section 0b) - fixed in this amendment.

## 0b. round391 root cause: hostapd's auth-time station PRE-ADD was refused -> status 17

Because the mode-2 wiphy advertises NL80211_FEATURE_FULL_AP_CLIENT_STATE, hostapd's handle_auth() calls
ap_sta_re_add() on the first Authentication frame (src/ap/ieee802_11.c), i.e. it issues
NL80211_CMD_NEW_STATION for a station that is NOT associated yet.  driver_nl80211 makes that message
legal through the documented "UNASSOC_STA workaround" (AID 1, no ASSOCIATED flag, comment in
driver_nl80211.c: wpa_driver_nl80211_sta_add "cfg80211 validates that AID is non-zero, so we have to
make this a non-zero value ... for a station that is still not associated").  The first revision of
this patch refused that pre-add: the mode-2 .add_station branch required the (Re)Assoc Request IE cache,
which by definition does not exist yet at Authentication time.  hostapd then:

    if (ap_sta_re_add(hapd, sta) < 0) {
            resp = WLAN_STATUS_AP_UNABLE_TO_HANDLE_NEW_STA;   /* 17 */
            goto fail;
    }

so it answered the SAE Authentication with a 30-byte Authentication frame carrying status 17 - and the
client never got past authentication (no SAE, no assoc, no 4-way).  The round391 artifacts say it in
three independent places:

* client kernel log: `wlan0: 02:00:68:69:35:01 denied authentication (status 17)` (status 17 =
  WLAN_STATUS_AP_UNABLE_TO_HANDLE_NEW_STA, include/linux/ieee80211.h:1487);
* driver dmesg: `ap_mlme: host-SME station 14:ac:60:46:83:9d AID 1 refused - no cached (Re)Assoc
  Request IEs` and `sta_ops: .add_station 14:ac:60:46:83:9d AID 1: host-SME firmware context NOT
  provisioned (-2)` (twice);
* cfg80211_status: `ap-mlme host-sme: mode=2 rx_host_sme=270 rx_assoc_fwd=0 fw_sta_ok=0 fw_sta_fail=3
  cache_ok=0 cache_miss=3 teardown=1` and the driver's mgmt TX log `subtype 0x0b len 30` (the status-17
  auth reject; SAE responses are not 30 bytes).

The fix (this amendment):

1. **auth-time pre-add accepted host-only** (hi5622_sta_ops_add): in mode 2, a NEW_STATION whose flags
   lack NL80211_STA_FLAG_ASSOCIATED is accepted as the hostapd pre-add - return 0, no host-table entry,
   no firmware posts, no cache requirement, counter `unassoc_add`.  Keeping no table entry also keeps
   .mgmt_tx's user id at 0x0fff for hostapd's SAE Authentication responses (the proven A118 auth
   carrier); a table hit with an AID whose firmware user does not exist yet would divert them.
2. **assoc-time provisioning in .change_station** (hi5622_sta_ops_change): hostapd's FULL_AP_CLIENT_STATE
   flow uses SET_STATION for the associated station (add_associated_sta() with set=1, carrying
   NL80211_STA_FLAG_ASSOCIATED and the hostapd AID; driver_nl80211 sends the AID attr in that case).
   When the flag is set and the context is missing, the mode-2 change path calls the AP-MLME
   provisioning helper (cache -> g0 id7 user_add + 0x07D2 states 1/3 + per-user config/rate family),
   creates/updates the host station entry with hostapd's AID and arms c->sta_ops_ap_dev; failure
   refuses the association (fail closed, hostapd answers the assoc with a failure status).  A new
   `hi5622_ap_mlme_host_sme_has_ctx()` query (hap.lock, called outside c->lock) keeps repeated
   SET_STATION calls from re-posting; counter `assoc_prov`.
3. Everything else from the first revision is unchanged (wiphy capability split, never-claim delivery,
   assoc-IE cache, rx_parse duplicate suppression, status row, A104/A108/A112 interactions).

## 1. Fire evidence summary

| fire | configuration | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118 module, ap_mlme=1 (device SME) | SAE auth completed, no assoc | in-driver assoc answered but host notify lost on the failed 0x07D2 post (asoc_syn=1 failure counter, host=0); hostapd device-mode never subscribes assoc |
| round391-a118fix | module dd4d01d3, ap_mlme=2 | mgmt RX delivered 17/17 (filter ok 0x3c15, probe/auth forwarded), but hostapd rejected every SAE Authentication with status 17 | hostapd FULL_AP_CLIENT_STATE auth-time pre-add refused (no cached assoc IEs at auth time) -> the fix above |
| next (round392-a118fix2) | module 11eccc77, ap_mlme=2 | acceptance: client SAE completes, assoc forwarded (rx_assoc_fwd>=1), assoc-time provision (assoc_prov>=1/fw_sta_ok>=1), 4-way, AP-STA-CONNECTED, A69 | see section 4 deciders |

Mode-2 AP-MLME counters are structurally zero (never claims); the authoritative RX deciders are the
mgmt row (rx_events/delivered), the host-sme row (rx_host_sme/rx_assoc_fwd/cache/unassoc_add/assoc_prov),
the dmesg "mgmt RX delivered"/"mgmt TX posted" lines, and hostapd/client logs.

## 2. Implementation (patch 0088: 8 files, +638/-28 lines, 23 hunks)

* **hi5622_ap_mlme_logic.h / .c**: `HAP_MLME_HOST_SME 2u`, `HAP_MLME_MAX 2u`, pure predicate
  `hap_mlme_host_sme()` (exactly 2).  `hap_mlme_gate()` unchanged (exactly 1).
* **hi5622_cfg80211.c**: wiphy split - ap_mlme==1 keeps the accepted device-AP-SME advertisement;
  ap_mlme==2 advertises FULL_AP_CLIENT_STATE only and logs "DEVICE AP SME NOT advertised ...".
* **hi5622_ap_mlme.c**:
  - mode-2 deliver hook: never claim (rx_host_sme++), return 0 so the legacy mgmt/rx_parse hooks run;
  - assoc-IE cache (4 entries, own spinlock, bounded 512-B IEs, evict-oldest; filled on the HCC thread);
  - `hi5622_ap_mlme_host_sme_sta_add()`: single-source provisioning from the cache (RSSI vendor encoding,
    resume-only mask 0x1/0x2/0x4, user_cfg family behind the existing ap_mlme_user_cfg parameter, rate
    cfg + ctx-init, data_tx_peer_set, hap mirror associated/host_notified, mask=0x7);
  - `hi5622_ap_mlme_host_sme_has_ctx()` (A118-fix2): context-provisioned query for .change_station;
  - sta_del/flush cleanup (cache + mirror; firmware user kept, A108);
  - ap_up accepts mode 1/2 (mode 2 keeps the start-AP machinery: hap state, 0x02EA filter 0x3c15, early
    RX window, sta_ops AP netdev), mode-aware log;
  - status row: `ap-mlme host-sme: mode=%u rx_host_sme=%u rx_assoc_fwd=%u fw_sta_ok=%u fw_sta_fail=%u
    fw_resume=%u cache_ok=%u cache_miss=%u cache_evict=%u teardown=%u unassoc_add=%u assoc_prov=%u`.
* **hi5622_mgmt.c**: caches (Re)Assoc Request IEs before cfg80211_rx_mgmt and counts delivered associ in
  hi5622_ap_mlme_host_sme_fwd (rx_assoc_fwd).
* **hi5622_rx_parse.c**: in mode 2 the rx_parse=2 mgmt branch is skipped (the legacy mgmt hook already
  delivered the frame; no duplicate assoc/auth frame to hostapd).
* **hi5622_sta_ops.c**:
  - .add_station mode 2: auth-time pre-add (no ASSOCIATED flag) accepted host-only (unassoc_add);
    an ASSOCIATED NEW_STATION still provisions from the cache (fail closed);
  - .change_station mode 2: assoc-time provisioning when the ASSOCIATED flag arrives and the context is
    missing (has_ctx gate, host table entry created/updated with hostapd's AID, assoc_prov), then the
    normal flag mirror; AUTHORIZED edge still triggers the A104 one-shot republish;
  - .del_station mode 2: cache/mirror cleanup (firmware user kept);
  - static hsop_mirror_flags() holds the flag mirror; the ap_mlme=1 add path is code-identical in
    behaviour (two firmware posts, unchanged).
* **hi5622_ap_mlme.h**: host-SME API/deciders.
* No firmware/register writes; no new module parameter; params 111; ap_mlme=0/1 unchanged.

## 3. Bench/WPA3 configs and fire line

hostapd/client configs unchanged from A118: hostapd WPA3-SAE (wpa_key_mgmt=SAE, ieee80211w=2, sae_pwe=0,
BIP-CMAC-128), wpa_supplicant SAE profile (key_mgmt=SAE, ieee80211w=2, sae_pwe=0); hostapd detects
device_ap_sme=0 by itself and subscribes the full AP mgmt set.  Fire line = the audited A33 line with a
single delta: **AP_MLME=2** (insmod ap_mlme=2); all other values unchanged (fix=1 ctl=1 aid=0 dtg=1
dtr=1 nl=1 dtm=2000 gap=20 keepalive=1000/0 stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b
CLIENT=1 CLIENT_EARLY=1 D2H_KICK_S=2 PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1
DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1 DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2
AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5 stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1
wedge_recover=1).  The module line already has mgmt_tx=1 mgmt_rx=1 mgmt_filter=1 wpa_keys=1 sta_ops=1
eapol_rx=1 data_tx=1.  Wave-wrapper notes: (a) A28 identity gates that assert ap_mlme=1 must expect 2;
(b) the in-driver gate rows that count auth_rsp_tx/assoc_rsp_tx/probe_posts are structurally INVALID in
mode 2 (hostapd owns those frames - the driver rows are 0 by design); acceptance for this wave must be
the client/hostapd/mgmt-TX deciders in section 4, not the A28 AUTH/ASSOC RESULT lines or the
"no probe-response posts" gate.

## 4. Expected first-fire reads (deciders, in order)

1. Load: dmesg "cfg80211: DEVICE AP SME NOT advertised (ap_mlme=2 host userspace AP-SME mode)".
2. start_ap: dmesg "ap_mlme: AP VAP ... UP (... mode=host-userspace-sme)"; hostapd -dd "nl80211:
   Setup AP(wlan0) - device_ap_sme=0" and "nl80211: Subscribe to mgmt frames with AP handle"; mgmt row
   filter_posts>0 filter_errors=0 filter_bitmap=0x3c15.
3. client auth attempt: driver dmesg "cfg80211: mgmt RX delivered (subtype 0x0b ...)"; status row
   rx_events/delivered increase; hostapd logs the Authentication processing (no status-17 denial).
4. hostapd's FULL_AP_CLIENT_STATE pre-add: dmesg "sta_ops: unassociated (auth-time) station add <mac>
   accepted host-only ..."; status `unassoc_add=1` (first revision showed 3 refused attempts and
   fw_sta_fail=3 - that must be gone; fw_sta_fail stays 0 here).
5. SAE completes: client "SAE authentication ... transaction 2 status 0" / "SAE completed - setting PMK
   for 4-way handshake"; hostapd sends its Authentication frames via .mgmt_tx (driver dmesg "cfg80211:
   mgmt TX posted (subtype 0x0b len <SAE payload> ...)" - not a 30-byte status-17 reject).
6. assoc forwarded: driver dmesg "cfg80211: mgmt RX delivered (subtype 0x00 ...)", status
   `rx_assoc_fwd>=1 cache_ok>=1`.
7. assoc-time provision: dmesg "ap_mlme: host-SME station <mac> AID <aid> provisioned (mask=0x7, ...)"
   and "sta_ops: STA <mac> assoc-time update (AID <aid>): firmware context provisioned ..."; status
   `assoc_prov=1 fw_sta_ok=1 fw_sta_fail=0 fw_resume=0 cache_miss=0`; host table "stations=1".
8. hostapd sends the assoc response through .mgmt_tx (driver "mgmt TX posted (subtype 0x01 ...)"), ACKs
   it (cfg80211_mgmt_tx_status ack=true), starts the 4-way; AP-STA-CONNECTED after the 4-way.
9. 4-way: hostapd PTKINITDONE, data-tx EAPOL msg1 posts>0; client CTRL-EVENT-CONNECTED (A33 PASS-FULL
   criteria).
10. hostapd authorizes: .change_station SET_STATION with AUTHORIZED (and ASSOCIATED) - driver change row
    "authorized=1 authenticated=1 associated=1 mfp=1"; the A104 republish runs once and skips the wire
    (mask already 0x7) while arming the A112 DP probe; cfg80211 hook found=1, hook auth/found>=1.
11. A69: hostapd_cli deauthenticate <client> -> protected deauth (FC P bit set, host_len+16 MMIE) +
    "mgmt TX posted (subtype 0x0c ... robust=1 protected=1 mfp=1)".
12. Failure discrimination: no "host-SME station ... refused" lines expected; if they reappear, the pre-add
    detector or the ASSOCIATED flag changed (check hostapd version/flow).  cache_miss>0 with
    assoc_prov=0 -> the assoc request did not reach the forward path before hostapd's SET_STATION (or
    mgmt_rx/filter failed: check the mgmt row).  status 17 in the client log = hostapd still failing the
    station add; check the driver's add/change return values and dmesg lines.

## 5. Risks (honest list)

1. **First end-to-end hostapd userspace-AP-SME run on this driver** (round392).  Probe/auth/assoc
   responses all go through .mgmt_tx now; the A27 auth-wall history says watch mgmt TX completion rows.
2. **Generic station API gap in mode 2:** the auth-time pre-add is accepted with no host-table entry
   (deliberate: keeps .mgmt_tx at user 0x0fff for SAE).  Between Authentication and Association,
   .get_station/.dump_station for that MAC return -ENOENT.  hostapd's userspace-SME flow does not query
   the station in that window (it creates it at handle_auth and only SET_STATIONs on assoc/authorize),
   but any external nl80211 GET_STATION in that window will not see it - documented, not gated.
3. **add_station/change_station latency:** the firmware provisioning runs synchronously inside hostapd's
   SET_STATION, i.e. BEFORE hostapd sends the assoc response (hostapd calls add_associated_sta before
   send_assoc_resp).  ~9 subframes with frame_gap_ms=20 delay the assoc response by a few hundred ms;
   the client assoc timeout should absorb it, but watch for client assoc retries.  Mitigation if needed:
   post user_add + the two asoc states synchronously and defer the user-cfg/rate family to an immediate
   work (A104/A105 pattern).
4. **Data-plane wedge** (A115) is orthogonal: ping/RX deciders still need a healthy boot; report the boot
   type separately.
5. **Device-SME path defect** (round390): on ap_mlme=1 the in-driver assoc path returns early after the
   response when a g0-id1 0x07D2 post fails, before cfg80211_new_sta.  Unchanged/out of scope.
6. **Flags are mirrored, not enforced** (as before): hostapd owns auth/assoc/authorized policy.
7. **A69 HW MMIE append is still [U] on air** (RX MMIE validation absent) - unchanged bring-up caveat.

## 6. Tests / verification pins (host-only)

* Two clean builds, byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8 (build/audit/a118fix2/build1.log = build2,
  build2.log = build3).
  module   **11eccc778d38fbe0802e991e849125517807bd23329de294ce78281167ea6146 2248832 B**
  deploy   **81a71247a409a941c88d86c21fd35efa2bb2faa404927be786fbeb0a21a32e83  693944 B**
  (strip-debug, .symtab/.strtab kept, no .debug_*)
* Built-module checks: new symbols hap_mlme_host_sme, hi5622_ap_mlme_host_sme_{cache,sta_add,has_ctx,
  sta_del,flush} and the counters; new strings ("unassociated (auth-time) station add ...",
  "assoc-time host-SME firmware context NOT provisioned", "unassoc_add=%u assoc_prov=%u"); modinfo parm
  count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 block now **56/56** (was 54/54) with 2 new A118-fix2 guards
  (auth-time pre-add accepted host-only; assoc-time .change_station provisioning + has_ctx + counters)
  on top of the 5 A118-fix guards and all earlier A106a..A118 checks.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 34,620 B, 858 lines, 23 hunks, 8 files, +638/-28; forward/reverse
  byte-identical via git apply --check/apply/-R (fwd == new tree, rev == base A118 tree; diff excludes
  only build products) - transcript build/audit/a118fix2/fwd-rev-check.txt.

## 7. Scope / untouched

Only the 8 driver files (patch 0088) + lane tooling (A68 KAT source, run-kat.sh A68 link line) + report/
pins/evidence.  No firmware write, no register write, no device/fire contact, no
build/linux-kbuild/waves/ change, no firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged.

## 8. Pins

base (A118) module 6de1b06c402bef5416f746fe940e3f7974b69dc6aaa56505edf31d89b16c33c2 2230844 B 111 params
base (A118) deploy a20df192b6d9e29c2c72deb8bdbbd53ff7e42f3b10fe79158b91e08ecd77bf5b 685080 B
base patch 0087     67c1f37991b8271ec4d77701a381ba5b7c1c4d714f702c7dd447ecb0b9b01f7b
first-rev module    dd4d01d3af8721f2ae2f687a10995967a0e4fa353343eea87c917401f32a7a80 2246184 B
  (round391 fire pins; superseded by this amendment)
new module          11eccc778d38fbe0802e991e849125517807bd23329de294ce78281167ea6146 2248832 B 111 params
new deploy          81a71247a409a941c88d86c21fd35efa2bb2faa404927be786fbeb0a21a32e83  693944 B
patch 0088 (amended) 9fda841b89ee0b650cd5821dbed43fa6d8a8ae69eab642b1b7f7ac0e29d0ff2e 34620 B 858 lines
                     23 hunks 8 files +638/-28
new file hashes: hi5622_ap_mlme.c 3bb92184...6d4935; hi5622_ap_mlme.h 02a5ad73...e244fe1;
  hi5622_ap_mlme_logic.c 8ccf6b63...39b5bd; hi5622_ap_mlme_logic.h 36c0ae29...7d7969;
  hi5622_cfg80211.c 9569a3e3...15ea378; hi5622_mgmt.c e2852f12...462aa2;
  hi5622_rx_parse.c 59675009...30730c23; hi5622_sta_ops.c 0a300287...3124bd.
  (base hashes in the pins file / patch transcript.)
KAT 28/28 blocks PASS (A68 56/56 incl. 5 A118-fix + 2 A118-fix2 guards); host harness 55/55 PASS.
References pinned: A118 report; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha
f355a650; firmware F1b sha bac39a19; hostapd 2026.08.07~831364bf full/mbedtls (userspace-SME/pre-add
source: driver_nl80211.c nl80211_mgmt_subscribe_ap / wpa_driver_nl80211_sta_add UNASSOC_STA workaround;
ieee802_11.c handle_auth/ap_sta_re_add/add_associated_sta/handle_assoc_cb; sta_info.c ap_sta_re_add;
hostapd.c:5779/5898 wpa_auth_sta_associated; status 17 = include/linux/ieee80211.h:1487).
