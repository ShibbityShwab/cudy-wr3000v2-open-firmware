# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round392; module b4b448fe)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 2,230,844 B, 111 params, patch 0087 sha 67c1f379).  Current module **b4b448fe...**
(2,251,340 B, 111 params); strip-debug deploy **f6ef2050...** (694,944 B).  NO new module parameter:
the existing ap_mlme parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and
every ap_mlme=0/1 path is unchanged.  Patch 0088 (amended twice, sha **13e7cbec...**, 41,965 B / 1039
lines / 29 hunks / 8 files, +763/-38) covers the mode-2 glue, the round391 auth-time-pre-add fix and the
round392 mgmt-TX retry/decider/witness fix.  Read first: A118 report
(next/trackA/A118-wpa3-sae-pmf-bringup.md) and the two fire records: round390-a118-diag (dev-SME line),
round391-a118fix (mode 2, status-17), round392-a118fix2 (mode 2, SAE confirm reject).

## 0. Verdict (what each fire proved and what remains)

**round390 (A118 dev-SME).**  SAE auth forwarding worked (A118), but the association never reached
hostapd: the driver answered it in-driver and returned early when the g0-id1 0x07D2 asoc-state-1 post
failed (asoc_syn=1 failure counter), before cfg80211_new_sta() (host=0); and the hostapd device-mode
subscription never registers (Re)Association Request.  (cfg80211_rx_mlme_mgmt() is station-mode-only -
net/wireless/mlme.c:163-198 - and cannot carry an AP association.)

**Fix direction:** make hostapd the userspace AP SME via **ap_mlme=2** (load-time selector; the AP-SME
wiphy capability is fixed at wiphy_register and hostapd derives its SME mode from
NL80211_ATTR_DEVICE_AP_SME): no device AP SME in the wiphy (FULL_AP_CLIENT_STATE kept as mac80211
does); the AP MLME never claims a frame; hi5622_mgmt_deliver forwards every g1-id13 frame to
cfg80211/hostapd; the (Re)Assoc Request IEs are cached and the firmware per-station context is
provisioned when hostapd creates the station; no in-driver assoc response and no cfg80211_new_sta().

**round391 (first ap_mlme=2 fire):** mgmt RX worked (rx_events=17 delivered=17), but hostapd rejected
every SAE Authentication with status 17.  Root cause: hostapd's FULL_AP_CLIENT_STATE auth-time station
PRE-ADD (ap_sta_re_add -> NEW_STATION for a not-yet-associated station, "UNASSOC_STA workaround" AID 1,
no ASSOCIATED flag) demanded the assoc-IE cache, which cannot exist at auth time; ap_sta_re_add failed
and hostapd answered status 17 (WLAN_STATUS_AP_UNABLE_TO_HANDLE_NEW_STA).

**Fix (round392 build):** the auth-time pre-add is accepted HOST-ONLY (no cache, no firmware context,
no table entry - which also keeps .mgmt_tx at user 0x0fff for the SAE responses), and the firmware
context is provisioned at the assoc-time .change_station (SET_STATION with ASSOCIATED + hostapd's AID)
from the cache.  round392 CONFIRMED the fix: status row `unassoc_add=2 fw_sta_fail=0`, the client log
has NO status-17 denial, and the client received hostapd's SAE commit response.

**round392 (second ap_mlme=2 fire):** the full SAE exchange actually ran and the remaining wall is
**hostapd's own SAE Confirm step**, not the driver's delivery:
1. client SAE commit (128 B) delivered to hostapd at box-t 71.497;
2. hostapd's SAE commit response (128 B) transmitted by the driver at 71.686 (cookie 8) and **received by
   the client** ("SME: Authentication response ... status_code=0", IEs len 98; client derived the PMK);
3. client SAE confirm (64 B) transmitted by the client and delivered to hostapd at 71.745;
4. hostapd answered with a **30-byte Authentication frame transaction=2 status=1**
   (WLAN_STATUS_UNSPECIFIED_FAILURE) at 71.922 (cookie 10) -> client `CTRL-EVENT-AUTH-REJECT ...
   status_code=1`; later attempts timed out (some hostapd management requests were refused at the
   driver's frame-post gate: posts=15 errors=2 - cookies 9 and 12 are missing from the TX log).
So the mgmt TX/RX path is functional for unassociated SAE responses (the round391/earlier concern), and
the driver now retries pre-commit refusals so those two dropped responses are recovered.  The decisive
next instrument is **hostapd's own -dd log** (capture recipe in section 0c; it was never captured
because the box hostapd build has CONFIG_DEBUG_FILE off and daemonizes).

## 0b. round391 root cause detail (fixed and verified in round392)

Because the mode-2 wiphy advertises NL80211_FEATURE_FULL_AP_CLIENT_STATE, hostapd's handle_auth() calls
ap_sta_re_add() on the first Authentication frame (src/ap/ieee802_11.c), i.e. NL80211_CMD_NEW_STATION for
a station that is not associated yet.  driver_nl80211 makes that message legal through its documented
"UNASSOC_STA workaround": AID 1, no ASSOCIATED flag.  The first revision of this patch refused that
pre-add (it required the (Re)Assoc Request IE cache, impossible at auth time), so hostapd hit

    if (ap_sta_re_add(hapd, sta) < 0) { resp = WLAN_STATUS_AP_UNABLE_TO_HANDLE_NEW_STA; goto fail; }

and answered the SAE Authentication with status 17.  round391 evidence: client `denied authentication
(status 17)`; driver `host-SME station 14:ac:60:46:83:9d AID 1 refused - no cached (Re)Assoc Request
IEs` and `fw context NOT provisioned (-2)`, `fw_sta_fail=3 cache_miss=3`; mgmt TX `subtype 0x0b len
30` (the status-17 reject).  The fix (host-only accept + assoc-time .change_station provisioning,
has_ctx gate, counters unassoc_add/assoc_prov) is in this patch and was verified in round392
(unassoc_add=2, no status-17).

## 0c. round392 evidence, the remaining wall, and the decisive next instrument

Exact timeline (driver dmesg; client supplicant log):
- 71.497 RX auth 128 B  - client SAE commit delivered to cfg80211/hostapd
- 71.686 TX auth 128 B  - hostapd SAE commit response posted by the driver (cookie 8, len 128 = 24 hdr
                          + 6 auth hdr + 98 SAE commit); the client processed it and derived the PMK
- 71.745 RX auth 64 B   - client SAE confirm delivered to hostapd
- 71.922 TX auth 30 B   - hostapd reply to the confirm: transaction=2, **status=1**, no IEs (cookie 10)
- (later attempts: TX auth 128 at 74.972 etc.; two hostapd management requests in the window were
  refused by the driver frame-post gate: posts=15 errors=2, cookies 9 and 12 absent)

Status rows (round392, module 11eccc77):
`mgmt: ... | posts=15 refused=0 errors=2 tx_status_0x1f3=28 | rx_events=17 delivered=17 ... |
 id13_events=17 auth30=0 probe191=11 b24_39=0 b40_79=3 b80_159=3 b160_511=11`
`ap-mlme host-sme: mode=2 ... rx_host_sme=270 rx_assoc_fwd=0 fw_sta_ok=0 fw_sta_fail=0 fw_resume=0
 cache_ok=0 cache_miss=0 cache_evict=0 teardown=1 unassoc_add=2 assoc_prov=0`
(b80_159 = three 128-B client commits; b40_79 = three 64-B client confirms; 11 probe requests.)
posts=15 = 1 broadcast deauth + 11 probe responses + 2 SAE commit responses + 1 SAE status-1 reply;
errors=2 = management TX requests refused before the SR commit (no device write) - the pre-fix code
neither retried nor recorded their class.  `tx_status_0x1f3` counts observed 0x01F3 completion events,
not failures.

Interpretation: a plain SAE Confirm mismatch would be WLAN_STATUS_CHALLENGE_FAIL (15); status 1 is
hostapd's UNSPECIFIED_FAILURE branch (e.g. `!sta->sae` / invalid state / failure raised before the
confirm check).  Deciding between "Confirm mismatch" and "no SAE state for this STA" needs hostapd's own
debug.  Why it was never captured: the box hostapd binary (full/mbedtls sha fef44f3b..., 1,618,388 B) is
built **without CONFIG_DEBUG_FILE** (no wpa_debug_open_file/"Failed to open output file descriptor"
strings; the repo hostapd-full.config has #CONFIG_DEBUG_FILE=y), and **with CONFIG_DEBUG_SYSLOG=y**;
`-f` is accepted but writes nothing, and after -B the stdout debug is discarded.  Capture recipe for the
round393 wrapper (wave files are the lead's; this is the recommended delta):

    # AP start: syslog instead of the dead -f file (box build: CONFIG_DEBUG_SYSLOG=y)
    pkill -x hostapd; rm -f /tmp/hostapd-dd.log
    (logread -f > /tmp/hostapd-dd.log 2>/dev/null &) ; HPID=$!
    /usr/sbin/hostapd -B -s -t -dd -P /var/run/hi5622-hostapd.pid /etc/hi5622/hostapd-wpa2.conf 2>&1
    HAPD=$?; sleep 1; tail -39 /tmp/hostapd-dd.log

    # after the client window (A28 pack): keep the whole hostapd debug in the wave dir
    grep -aE "hostapd|wlan0" /tmp/hostapd-dd.log > "$W/hostapd-dd.log"
    grep -aE "SAE|authentication: STA|AP-STA|Could not add STA|assoc" "$W/hostapd-dd.log" | tail -200
    kill $HPID 2>/dev/null

(-s = log to syslog; the binary contains wpa_debug_syslog/udebug symbols, so this is supported.  If
logread is unavailable, start hostapd in the foreground and capture it: `/usr/sbin/hostapd -t -dd
/etc/hi5622/hostapd-wpa2.conf > /tmp/hostapd-fg.log 2>&1 &` - wpa_debug_setup_stdout() makes stdout
line-buffered, so lines persist; poll for "AP-ENABLED" instead of the exit code.)  The hostapd log then
contains the SAE step lines ("SAE: Peer <mac> state=... auth_trans=...", "SAE: peer-send-confirm N",
"SAE: Confirm mismatch" with received/calculated hexdumps, or "SAE: Unexpected Status Code"/"SAE: confirm
before commit") - which is exactly the missing decider.

## 1. Driver changes in this amendment (A118-fix3; files hi5622_mgmt.c, hi5622_ap_mlme.h)

* **mgmt TX pre-commit retry**: .mgmt_tx now posts through hi5622_frame_post_phase() and retries up to
  3 attempts only while the failure happened BEFORE the SR commit (-EBUSY/-EAGAIN; A115 rule kept: a
  COMMITTED post is never retried).  round392's two dropped hostapd management frames were exactly this
  class; a dropped SAE response costs a full SAE retry.
* **mgmt TX failure-class deciders**: tx_build_errors / tx_post_errors / tx_retries / tx_retry_ok plus
  last failing subtype/len/rc/committed, printed in the mgmt status row as
  `txerr{build=.. post=.. retries=.. retry_ok=.. last_sub=0x.. last_len=.. last_rc=.. committed=..}`
  (the round392 `errors=2` becomes attributable in the next fire).
* **host-SME forwarded-frame witness**: in ap_mlme=2, delivered Authentication/(Re)Association frames are
  classified (commit = 0x0b len >= 100, confirm = 0x0b len 56..79, assoc = 0x00/0x02) and counted in the
  host-sme row (`host_sme_rx{commit= confirm= assoc= other= dumps=}`); with the existing
  `ap_mlme_verbose=1` (wave value, no new parameter) the first 8 such MPDUs are hexdumped (first 64 B)
  as `cfg80211: host-SME mgmt RX witness n/8: subtype ... fc=.. seq=.. <hex>`.  This proves byte-for-byte
  what hostapd was handed, so an SAE "Confirm mismatch" can be localised (driver RX vs hostapd state).
* Nothing else changed; the fix1/fix2 content (mode-2 glue, capability split, never-claim delivery,
  assoc-IE cache, auth-time pre-add host-only, assoc-time provisioning) is unchanged.

## 2. Fire evidence summary

| fire | configuration | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118, ap_mlme=1 (device SME) | SAE auth completed, no assoc | in-driver assoc answered but host notify lost on the failed 0x07D2 post; device-mode never subscribes assoc |
| round391-a118fix | dd4d01d3, ap_mlme=2 | mgmt RX 17/17, but every SAE Authentication answered status 17 | auth-time pre-add refused (cache required too early) |
| round392-a118fix2 | 11eccc77, ap_mlme=2 | SAE commit response transmitted to the client; client confirm delivered; hostapd SAE confirm rejected status 1; 2 mgmt TX refusals | remaining wall is hostapd's SAE confirm step; driver retries+deciders+witness added here |
| next round393-a118fix3 | b4b448fe, ap_mlme=2 | acceptance: hostapd SAE completes, assoc forwarded/provisioned, 4-way, AP-STA-CONNECTED, A69 | section 4 |

Mode-2 AP-MLME counters remain structurally zero (never claims); the authoritative RX deciders are the
mgmt row (rx_events/delivered + host_sme_rx), the host-sme row (rx_host_sme/rx_assoc_fwd/cache/fw/
unassoc_add/assoc_prov) and the driver dmesg TX/RX lines.

## 3. Bench/WPA3 configs and fire line

hostapd/client configs unchanged from A118: hostapd WPA3-SAE (wpa_key_mgmt=SAE, ieee80211w=2,
sae_pwe=0, BIP-CMAC-128 default), wpa_supplicant SAE profile (key_mgmt=SAE, ieee80211w=2, sae_pwe=0,
psk="CHANGEME-lab-only"); hostapd auto-detects device_ap_sme=0 and subscribes the full AP mgmt set.
Fire line = the audited A33 line with ONE delta: **AP_MLME=2** (insmod ap_mlme=2); all other values
unchanged (fix=1 ctl=1 aid=0 dtg=1 dtr=1 nl=1 dtm=2000 gap=20 keepalive=1000/0 stock_parity=1
vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1 CLIENT_EARLY=1 D2H_KICK_S=2 PAIRB=0 AUTHGATE=0
STOCK_SETMAC_ONCE=0 DATA_TX_USER=1 DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1
DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2 AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5
stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1 wedge_recover=1).  Wave-wrapper deltas for round393:
(a) A28 identity gates expect ap_mlme=2; (b) the in-driver A28 rows auth_rsp_tx/assoc_rsp_tx/probe_posts
are structurally 0 in mode 2 (hostapd owns those frames) - do not gate on the A28 AUTH/ASSOC RESULT
lines or the probe-response gate; (c) add the hostapd debug capture of section 0c; (d) print the new
mgmt row `txerr{...}` and host-sme row `host_sme_rx{...}` in the capture pack (the rows are already in
cfg80211_status).

## 4. Expected first-fire reads (round393, in order)

1. Load: dmesg "cfg80211: DEVICE AP SME NOT advertised (ap_mlme=2 host userspace AP-SME mode)".
2. start_ap: hostapd device_ap_sme=0 + full subscription; mgmt row filter_bitmap=0x3c15 errors=0.
3. **Auth-time pre-add**: dmesg "sta_ops: unassociated (auth-time) station add <mac> accepted host-only";
   host-sme row `unassoc_add=1 fw_sta_fail=0` (a repeat of the round391 status-17 would show
   fw_sta_fail/cache_miss instead - it must not).
4. **SAE exchange**: dmesg "host-SME mgmt RX witness n/8: subtype 0x0b len 128 ..." (client commit),
   then the hostapd log has "authentication: STA=<client> auth_alg=3 auth_transaction=1" and the SAE
   state lines; driver TX row "mgmt TX posted (subtype 0x0b len 128 ...)"; client "SME: Authentication
   response ... status_code=0" and "SAE completed - setting PMK for 4-way handshake" (that is the wall
   down); then the client confirm is delivered: host-sme row `host_sme_rx{commit=1 confirm=1 ...}` and
   the witness prints "subtype 0x0b len 64".  The hostapd log must now show the confirm handling:
   `SAE: Peer ... state=Committed auth_trans=2`, `SAE: peer-send-confirm N`, and on success the AP
   confirm response (subtype 0x0b len 64, status 0) is transmitted (client log IEs len 34 status 0, as
   in round390).  If instead it prints "SAE: Confirm mismatch" the two hexdumps in that line plus our RX
   witness identify the differing input; "SAE: Unexpected Status Code"/"confirm before commit" points at
   hostapd's station/SAE state, and the STA add/remove lines around it show the cause.
5. **mgmt TX health**: `txerr{build=0 post=0 retries=R retry_ok=K last_sub=.. last_len=.. last_rc=.. committed=0}`
   - post=0 expected; retries/retry_ok may be >0 (transient pre-commit refusals recovered); any
   post>0 with committed=1 is a hard H2D timeout (power-cycle class), not this bug.
6. **Assoc forwarded/provisioned**: dmesg "mgmt RX delivered (subtype 0x00)" -> host-sme row
   `rx_assoc_fwd>=1 cache_ok>=1`; driver "ap_mlme: host-SME station <mac> AID <aid> provisioned
   (mask=0x7 ...)" + "sta_ops: STA <mac> assoc-time update (AID <aid>): firmware context provisioned";
   row `assoc_prov=1 fw_sta_ok=1 fw_sta_fail=0 fw_resume=0 cache_miss=0`; hostapd sends the assoc
   response via mgmt TX (subtype 0x01).
7. **Hostapd/4-way**: AP-STA-CONNECTED; change AUTHORIZED found=1 (driver change row authorized=1
   authenticated=1 associated=1 mfp=1; A104 republish skips the wire - mask 0x7 - and arms the A112 DP
   probe); EAPOL msg1 posts>0; client CTRL-EVENT-CONNECTED.
8. **A69**: hostapd_cli deauthenticate <client> -> protected deauth (P bit + host_len+16 MMIE) + "mgmt TX
   posted (subtype 0x0c ... robust=1 protected=1 mfp=1)".
9. Failure discrimination: no hostapd SAE lines at all -> check the capture plumbing first (section 0c) and
   the mgmt row rx_events; SAE commit response not transmitted -> mgmt txerr; confirm delivered but no AP
   reply -> hostapd SAE state (log); AP confirm response transmitted but client rejects -> compare the TX
   content (client log) with hostapd's built frame; assoc request never forwarded -> cache/filter.

## 5. Risks (honest list)

1. **The remaining SAE wall may be hostapd-side.**  round392 shows the driver delivered the client's
   commit and confirm and transmitted the AP commit response; hostapd itself emitted a status-1 SAE
   reply.  The hostapd -dd log (section 0c) is the decisive instrument for round393; until it is read,
   the cause (confirm mismatch vs missing SAE state) is [U].  If it is a Confirm mismatch, the next step
   is byte-comparing the client's confirm (supplicant log) with our RX witness and the AP commit the
   client used with hostapd's built frame - the driver currently logs TX lengths only, so a TX hexdump
   witness may be added in a follow-up if needed.
2. **mgmt TX retry adds bounded latency** (<= 2 x 2-5 ms sleeps) only on transient refusals; a COMMITTED
   post is never retried (A115).
3. **Partial client auth-frame RX delivery persists** (round392: 3 commits + 3 confirms reached hostapd
   out of the client's ~8 attempts; firmware/MAC-level, unchanged by this patch).  One complete delivered
   exchange is sufficient for SAE; the driver retry removes the hostapd-response drops on the TX side.
4. **add_station/change_station latency**: the firmware provisioning runs synchronously inside hostapd's
   assoc-time SET_STATION, before the assoc response; a few hundred ms with frame_gap_ms=20.  Client
   assoc timeout should absorb it; mitigation (defer the user-cfg/rate family to immediate work) stays
   available.
5. **Data-plane wedge (A115)** is orthogonal: ping/RX deciders still need a healthy boot.
6. **Flags mirrored, not enforced** (hostapd owns the policy); **A69 HW MMIE append still [U]**, RX MMIE
   validation still absent (bring-up caveat).
7. **Device-SME path defect** (round390, ap_mlme=1) unchanged/out of scope.

## 6. Tests / verification pins (host-only)

* Two clean builds, byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8 (build/audit/a118fix3/build1.log = build2,
  build2.log = build3).
  module   **b4b448fe27de52c8a5c2a3e810fad1d754046d70ed30e4196a451ae65bd47000 2251340 B**
  deploy   **f6ef20505800785b1b04ab9b1e946d5bd1acb39dbad9ed7d2d96aefa79cfea3a 694944 B**
  (strip-debug, .symtab/.strtab kept, no .debug_*)
* Built-module checks: new strings ("A115: never retry a committed post", txerr{...},
  host_sme_rx{...}, "host-SME mgmt RX witness %u/8") and the pre-commit retry path present; modinfo parm
  count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 block now **58/58** (was 56/56) with 2 new A118-fix3 guards
  (mgmt_tx pre-commit retry + failure-class deciders; host-SME forwarded-frame witness incl. classes and
  the verbose witness) on top of the 5 A118-fix and 2 A118-fix2 guards and all earlier A106a..A118 checks.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 41,965 B, 1039 lines, 29 hunks, 8 files, +763/-38; forward/reverse
  byte-identical via git apply --check/apply/-R (fwd == new tree, rev == base A118 tree; diff excludes
  only build products) - transcript build/audit/a118fix3/fwd-rev-check.txt.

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
new module          b4b448fe27de52c8a5c2a3e810fad1d754046d70ed30e4196a451ae65bd47000 2251340 B 111 params
new deploy          f6ef20505800785b1b04ab9b1e946d5bd1acb39dbad9ed7d2d96aefa79cfea3a  694944 B
patch 0088 (amended) 13e7cbecc74b85e3d6278c51ce6a83aeaa4a84940fe559b85413f5b8f6f82dd2 41965 B
                     1039 lines 29 hunks 8 files +763/-38
new file hashes: hi5622_mgmt.c 11c7a298...61f417; hi5622_ap_mlme.h 8fc33667...a3faed8;
  hi5622_ap_mlme.c 3bb92184...6d4935; hi5622_sta_ops.c 0a300287...3124bd;
  hi5622_ap_mlme_logic.c 8ccf6b63...39b5bd; hi5622_ap_mlme_logic.h 36c0ae29...7d7969;
  hi5622_cfg80211.c 9569a3e3...15ea378; hi5622_rx_parse.c 59675009...30730c23.
KAT 28/28 blocks PASS (A68 58/58 incl. 5+2+2 A118 guards); host harness 55/55 PASS.
References pinned: A118 report; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha
f355a650; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off,
CONFIG_DEBUG_SYSLOG on); hostapd 2026.08.07~831364bf sources (driver_nl80211 nl80211_mgmt_subscribe_ap,
wpa_driver_nl80211_sta_add UNASSOC_STA workaround; ieee802_11.c handle_auth/ap_sta_re_add/
handle_auth_sae/add_associated_sta; sae.c sae_check_confirm; wpa_debug.c wpa_debug_open_file/syslog).
