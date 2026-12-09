# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round394; module aa3fab70)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **aa3fab70...** (2,257,600 B, 111
params); strip-debug deploy **b7208b1f...** (698,240 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended four times, sha **cd9e761a...**, 58,010 B / 1415 lines / 40 hunks /
8 files, +1030/-48) covers the mode-2 glue and the four fire-driven fixes (round391 auth-time pre-add,
round392 mgmt-TX retry/witness, round393 station lifecycle, round394 TX rate-vector config).
Read first: the A118 report, A55f/A55g/A55h/A55j/A99/A103/A110/A111/A118 reports and the five fire
records (round390-a118-diag .. round394-a118fix4).

## 0. Verdict chain (390 -> 394) and what this amendment fixes

390: SAE auth forwarding worked; the association never reached hostapd (dev-SME subscription + in-driver
assoc notify lost).  Fix: **ap_mlme=2** (wiphy without device AP SME, full mgmt forwarding, assoc-IE
cache, firmware station context provisioned on hostapd's station lifecycle, no cfg80211_new_sta).
391: hostapd's FULL_AP_CLIENT_STATE auth-time pre-add refused (status 17) - fixed by accepting it
host-only and provisioning at the assoc-time update.
392: SAE commit/confirm exchange ran; hostapd's SAE confirm was rejected (status 1) and two mgmt-TX posts
were refused - fixed by the mgmt-TX pre-commit retry + failure-class deciders + host-SME MPDU witness
(and the hostapd -dd syslog capture recipe).
393: SAE completed both sides and the assoc succeeded, but the station lifecycle failed (SET_STATION -16
from a provisioning -EBUSY; NEW_STATION -2 because del had cleared the assoc-IE cache; set_sta_vlan -2
because .change_station returned -ENOENT; handle_assoc_cb aborted at ap_sta_bind_vlan ->
hostapd_new_assoc_sta/wpa_auth_sta_associated never ran -> no EAPOL msg1) - fixed by the host-SME
always-succeed lifecycle (peek cache, host-only del, fast resume, pre-commit retries, degraded
fallbacks, auto-created change entries).
394 (this amendment): lifecycle all green (add_ok=1, change_ok=8, add_fast=1, add_retries=2,
del_hostonly=3), hostapd **sent EAPOL msg1** and the firmware **fetched and completed** it
(data-tx eapol posts=5 tx=5 msg1=5; u1t0_w=5 u1t0_r=5; fw-submit class 0x020109a3 uid=1
peer_bound=1; unprotected) - **but nothing reached the air** (A69 eapol_to_client=0, msg1_131=0;
client never logged EAPOL-Key msg1).  hostapd retried msg1 (ETIMEDOUT 1000 ms, counters 1..4) and then
disconnected reason 15.

**Root cause (found in the round394 dmesg):**
    frame post 'ap_mlme_rate_vector_cfg': commit recheck failed (inflight=0x8 pending=0x0 closed=0) - no publish
    ap_mlme: rate-vector config-key 0x00E3 NOT posted (-16) - association continues (fail-closed)
The host-SME assoc-time provisioning replays the accepted in-driver assoc sequence (user_add g0 id7 ->
0x07D2 asoc states 1/3 -> per-user cfg family [0x07D7/0x07D1/0x07D5/0x07D3/0x07D4 + sta_vap_info 0x0077 +
band-ctx family 0x2BD/0x320/0x321/0x322, gated by ap_mlme_sta_vap_info / ap_mlme_band_ctx] -> rate-vector
cfg 0x00E3 -> ctx-init 0x014D).  Everything posted - **except the 0x00E3 rate-vector config**: one of its
pre-commit waits hit the transient "commit recheck" gate (-EBUSY, an in-flight H2D message), and the
**one-shot gate had already consumed the config**, so it was never retried for the station.  Without
0x00E3 the firmware user keeps user+0x32A bits0/bit2 unset and u16 user+0x328 = 0; FUN_000D6326 then
returns a **zero TX rate word**, desc+0xCC = 0 and the descriptor is submitted "rateless": the MAC
completes the ring entry **without emitting a PPDU** (the A55f "completion-without-PPDU mechanism").
Round394 witnesses: `A55 CFG: rate_vector_cfg=1/1 user_32A=0x02 (expect 0x07) user_328=0x0000
(expect 0x0EFF) -> 0`; `A55 DESC-RAW ... cc:0000`; `A55 CTX-INIT ... u328=0000`; data-tx fw-decide
class 0x0201 uid=1 valid; data-tx completed=5 with no air.  (Round393, whose lifecycle did not reach
EAPOL, had `user_32A=0x07 user_328=0x0EFF -> 1` - confirming the rate config is exactly the radiated/not
difference.)

**Fix (this amendment):**
1. **0x00E3 is retried on a pre-commit -EBUSY/-EAGAIN** (up to 3 attempts, 5 ms apart; a refused post
   performs no device write, so retrying is safe - the A115 "never retry a committed post" rule is kept).
2. **The one-shot is consumed only on success** (mode-1 success path byte-identical: same single frame,
   same place; a failure now stays retryable instead of silently losing the config for the module load).
3. **The 0x00E3 application is per-STATION in host-SME mode**: the station entry records
   `rate_cfg_done`; the full provisioning, the **fast-path re-add** and the **A104 AUTHORIZED republish**
   each call `hap_post_rate_vector_cfg_sta()` for that station, so a user created after the module-load
   one-shot (or a refused initial post) still gets the rate vector before the data burst.
4. The **0x014D ctx-init batch also retries each frame on a pre-commit -EBUSY** (same transient gate).
5. Deciders: host-sme row gains `rate_cfg_ok / rate_cfg_fail / rate_cfg_retries`; the rate-vector family
   counters (assoc_rate_cfg / _refused) are the same.  The A55 CFG (>0 expected) and A55 DESC-RAW
   `cc:` rows are the on-box deciders for user+0x32A/0x328 and desc+0xCC.
Verified statically: the TX class/security path for the unprotected EAPOL is correct (A55 DIRECT-EAPOL:
last_enq_prot=0, enq_unprot=5; fw-decide class 0x020109a3, fw-valid0=1, uid=1, peer_bound=1) - the
failure was the zero rate word, not the security class.  The band-ctx family is NOT missing: the
round394 user_cfg witness shows `cfg_posts=7`, `band_ctx=4/0`, `band_ctx_320=1`, `band_ctx_322=1`
(the A118 host-SME helper calls the same `hap_post_user_cfg()` as the in-driver assoc path, which posts
the 0x0077 sta_vap_info and the 0x2BD/0x320/0x321/0x322 band-ctx family under the same params).

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118, ap_mlme=1 | SAE auth ok, no assoc | dev-SME hostapd never subscribes assoc; in-driver notify lost |
| round391-a118fix | dd4d01d3 | SAE auth answered status 17 | auth-time pre-add refused |
| round392-a118fix2 | 11eccc77 | SAE commit TX/RX ok; hostapd SAE Confirm rejected status 1; 2 mgmt TX refusals | hostapd SAE state; retry/deciders/witness added |
| round393-a118fix3 | b4b448fe | SAE completes both sides, assoc succeeds, but NEW_STATION -2 / set_sta_vlan -2, no EAPOL msg1 | station lifecycle aborted handle_assoc_cb; rate cfg happened to be applied (A55 CFG PASS) |
| round394-a118fix4 | 59b3fb3b | lifecycle green; hostapd EAPOL msg1 posted+fetched+completed; nothing on air; hostapd retries then disconnect 15 | 0x00E3 rate-vector config lost on a transient -EBUSY (one-shot consumed) -> zero TX rate word -> completion without PPDU |
| next round395-a118fix5 | aa3fab70 | acceptance: A55 CFG=1, msg1 on air, client msg2, hostapd msg3, 4-way, AP-STA-CONNECTED, AUTHORIZED, A69 protected mgmt | section 4 |

Mode-2 AP-MLME counters remain structurally zero (never claims); the deciders are the mgmt row
(rx_events/delivered, txerr, host_sme_rx), the host-sme row (lifecycle + rate_cfg counters), the
sta-ops host-sme lifecycle row, the data-tx rows (tx/eapol/a34/fw-decide/fw-submit), the A55 rows
(CFG/DESC-RAW/DIRECT-EAPOL/CTX-INIT) and the hostapd -dd syslog capture.

## 2. Implementation (patch 0088: 8 files, +1030/-48 lines, 40 hunks)

* **hi5622_ap_mlme_logic.h/.c**: HAP_MLME_HOST_SME 2u, HAP_MLME_MAX 2u, pure hap_mlme_host_sme()
  (gate exactly-1 for the WPA2 line unchanged).
* **hi5622_cfg80211.c**: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only and logs "DEVICE AP SME NOT advertised ...".
* **hi5622_ap_mlme.c**:
  - mode-2 deliver hook never claims; legacy mgmt path forwards to cfg80211/hostapd; assoc-IE cache
    (peek semantics, kept across hostapd's remove/re-add);
  - host-SME provisioning helper: fast resume (mask 0x7, no post), pre-commit -EBUSY retries, resume-only
    user_add -> 0x07D2 1/3 -> user_cfg family (incl. 0x0077 + band-ctx family) -> **per-station 0x00E3
    rate-vector cfg (retried)** -> ctx-init batch (**per-frame retried**) -> data_tx_peer_set;
  - `hap_post_rate_vector_cfg()` (mode 1): one-shot consumed only on success, retry loop;
    `hap_post_rate_vector_cfg_sta()` (mode 2): per-station `rate_cfg_done`, retry loop, called from the
    full provisioning, the fast-path re-add and the A104 AUTHORIZED republish;
  - sta_del keeps the cache + firmware user (host-only), flush clears on AP down;
  - ap_up accepts mode 1/2 (start-AP machinery: hap state, 0x02EA filter 0x3c15, early RX, sta_ops dev);
  - status row: `ap-mlme host-sme: ... unassoc_add= assoc_prov= add_fast= add_retries= rate_cfg_ok=
    rate_cfg_fail= rate_cfg_retries=`.
* **hi5622_mgmt.c**: forwarded assoc IEs cache + rx_assoc_fwd; mgmt-TX pre-commit retry, txerr{...}
  deciders, host-SME forwarded-frame witness (commit/confirm/assoc class counters + bounded hexdump).
* **hi5622_rx_parse.c**: mode 2 skips the rx_parse mgmt duplicate delivery.
* **hi5622_sta_ops.c**: host-SME always-succeed station lifecycle (auth pre-add host-only; associated
  add with fast resume/dup update/degraded fallback; change find/auto-create/update for VLAN/flags/AID/
  AUTHORIZED; host-only del) + the `sta-ops host-sme:` decider row.
* No firmware/register writes beyond the existing H2D frame posts; no new module parameter; params 111;
  ap_mlme=0/1 unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; all other values unchanged (fix=1 ctl=1 aid=0 dtg=1 dtr=1 nl=1 dtm=2000 gap=20
keepalive=1000/0 stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1 CLIENT_EARLY=1 D2H_KICK_S=2
PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1 DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1
DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2 AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5
stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1 wedge_recover=1).  Wrapper deltas for round395:
(a) A28 identity gates expect ap_mlme=2; (b) keep printing the host-sme + sta-ops host-sme rows plus the
A55 rows (the round394 pack already carried them); (c) keep the hostapd -dd syslog capture (-s +
logread -f); (d) the in-driver A28 rows auth_rsp_tx/assoc_rsp_tx/probe_posts remain 0 by design in mode 2.

## 4. Expected first-fire reads (round395, in order)

1. Load/startup: "DEVICE AP SME NOT advertised (ap_mlme=2 ...)"; hostapd device_ap_sme=0 + subscription;
   SAE completes as round393/394.
2. Provisioning: dmesg "host-SME station <mac> AID 1 provisioned (...)" or "re-add resumed (...)", plus
   **"rate-vector config-key 0x00E3 applied for <mac> AID 1 (user+0x32A bit0/bit2, u16 user+0x328=0x0EFF
   -> TX rate word 0x0EFF)"**; host-sme row `rate_cfg_ok>=1 rate_cfg_fail=0 rate_cfg_retries=R`
   (retries >0 is fine when rate_cfg_ok==1); the fast-path re-add / AUTHORIZED rescue also lists in the
   dmesg if it was needed.
3. **On-box rate deciders:** `A55 CFG: user_32A=0x07 user_328=0x0EFF -> 1` (round394 was 0x02/0x0000
   -> 0) and `A55 DESC-RAW ... cc:0EFF` (round394 cc:0000).
4. **EAPOL msg1 on air:** `A69 MON ... eapol_to_client>=1 msg1_131>=1` (the 131-B FromDS frame to the
   client at 2437, or the monitor pcap shows it); data-tx eapol posts>=1 msg1>=1.
5. Client: "EAPOL-Key msg 1/4" received and msg2 sent; hostapd log shows the msg2 received and sends
   msg3 (WPA: Send EAPOL-Key msg 3/4); then the 4-way completes: hostapd PTKINITDONE/AP-STA-CONNECTED,
   driver change row authorized=1 authenticated=1 associated=1 mfp=1 (hook change with found=1), client
   CTRL-EVENT-CONNECTED, A69 protected mgmt (hostapd_cli deauth -> protected deauth, P bit + host_len+16
   MMIE, "mgmt TX posted (subtype 0x0c ... robust=1 protected=1 mfp=1)").
6. Failure discrimination: rate cfg still failing -> host-sme row rate_cfg_fail>0 and A55 CFG 0 (the
   retry rate is then the next decode: sustained H2D in-flight pressure); CFG=1 but no air ->
   A55 DESC-RAW cc:0 and the data-tx/fw-decide rows decide the next step; msg1 on air but no client
   msg2 -> client-side/rate/decodability class (A69/A50 rows); EAPOL msg1 never posted by hostapd ->
   lifecycle regression (sta-ops host-sme row + hostapd log).

## 5. Risks (honest list)

1. **Retry vs sustained H2D in-flight pressure**: the -EBUSY here was a "commit recheck: inflight=0x8"
   (another H2D message in flight, e.g. the ctx-init/user-cfg burst).  Three 5 ms retries are expected to
   win, and the fast-path re-add + AUTHORIZED rescue give further chances before msg1; if all fail the
   deciders say so (rate_cfg_fail>0, A55 CFG=0) rather than silently losing the config.
2. **Per-station 0x00E3**: the config key sets the *user-object* rate fields, so it is applied for the
   station being provisioned (flag on the station entry; the in-driver ap_mlme=1 path keeps its
   module-load one-shot semantics on success).
3. **The MAC may still require a user "authorized"/asoc state for THIS class** - the A55 decode says the
   rate word is the completion-without-PPDU mechanism, and msg1 must radiate BEFORE AUTHORIZED, so no
   additional state is posted at assoc (the A104 republish still arms the A112 DP probe at AUTHORIZED).
4. **EAPOL TX class** for the unprotected msg1 is unchanged/proven (A55 DIRECT-EAPOL, fw-decide class
   uid=1); the 4-way itself has never completed on this line - first-fire deciders remain A69/A33.
5. **Data-plane wedge (A115)** orthogonal; **flags mirrored, not enforced**; **A69 HW MMIE append [U]**;
   RX MMIE validation absent (bring-up).
6. **Hostapd debug capture** depends on the -s/syslog recipe (CONFIG_DEBUG_FILE is off in the box
   full/mbedtls build).

## 6. Tests / verification pins (host-only)

* Two clean builds, byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8 (build/audit/a118fix5/build1.log = build2,
  build2.log = build3).
  module   **aa3fab70244f25344aa998535ed2bcf4a7822599bf65db799f43bd813f60b5dd 2257600 B**
  deploy   **b7208b1f91440f417b7d31fe427389cc3cbae842923dd1e1333de87233afeafe  698240 B**
* Built-module checks: new strings ("rate-vector config-key 0x00E3 applied", "rate_cfg_ok=...",
  "one-shot NOT consumed", "re-add resumed ...") present; modinfo parm count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 block now **61/61** (was 60/60) with a new A118-fix5 guard
  (retryable/one-shot-only-on-success/per-station 0x00E3, fast-path + republish rescue, decider row);
  A56 ctx-init KAT unchanged 24/24 (the A56 byte-exact builder guard still matches).
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 58,010 B, 1415 lines, 40 hunks, 8 files, +1030/-48; forward/reverse
  byte-identical via git apply --check/apply/-R (fwd == new tree, rev == base A118 tree; diff excludes
  only build products) - transcript build/audit/a118fix5/fwd-rev-check.txt.

## 7. Scope / untouched

Only the 8 driver files (patch 0088) + lane tooling (A68 KAT source) + report/pins/evidence.  No firmware
write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no firewall/box
change, no commit.  Params 111; ap_mlme=0/1 unchanged.

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base deploy a20df192... 685080 B;
base patch 0087 sha 67c1f37991b8271ec4d77701a381ba5b7c1c4d714f702c7dd447ecb0b9b01f7b
round391 module dd4d01d3... 2246184 B; round392 module 11eccc77... 2248832 B;
round393 module b4b448fe... 2251340 B; round394 module 59b3fb3b... 2255620 B
new module  aa3fab70244f25344aa998535ed2bcf4a7822599bf65db799f43bd813f60b5dd 2257600 B 111 params
new deploy  b7208b1f91440f417b7d31fe427389cc3cbae842923dd1e1333de87233afeafe  698240 B
patch 0088 (amended) cd9e761aa01a418c827dc97602b82e5b5e4e76a64baa926628c26f836593261b 58010 B
                     1415 lines 40 hunks 8 files +1030/-48
new file hashes: hi5622_ap_mlme.c 2e3e6abb...d49ff0b40; hi5622_ap_mlme.h c93d20b7...023d3a4bea;
  hi5622_ap_mlme_logic.c 8ccf6b63...39b5bd; hi5622_ap_mlme_logic.h 36c0ae29...7d7969;
  hi5622_cfg80211.c 9569a3e3...15ea378; hi5622_mgmt.c 11c7a298...61f417;
  hi5622_rx_parse.c 59675009...30730c23; hi5622_sta_ops.c 50b3ffb2...1da0ed2b.
KAT 28/28 blocks PASS (A68 61/61; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A55f/A55g/A55h/A55j/A99/A103/A110/A111 reports; A116a sha b9c2f584;
A116b sha 455e25b4; A79 sha 59d7e191; A27 sha f355a650; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on); hostapd 2026.08.07~831364bf.
