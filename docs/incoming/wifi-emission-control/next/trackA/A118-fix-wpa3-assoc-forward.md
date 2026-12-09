# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round400; module 2eb6fb1c)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **2eb6fb1c...** (2,263,976 B, 111
params); strip-debug deploy **1f460f82...** (701,588 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended eight times, sha **fdd1d771...**, 79,130 B / 1914 lines / 65 hunks /
10 files, +1303/-78) covers the mode-2 glue and the fire/audit-driven fixes (391 auth pre-add, 392
mgmt-TX retry/witness, 393 station lifecycle, 394 rate-vector config, 395 cfg-family completeness +
audit B1, 397 direct-EAPOL mirror retry + TXQ deciders, 400 mirror priority-window loss).  Read first:
the A118 report, the A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports and the fire
records.

## 0. Verdict chain (390 -> 400) and this amendment

390: SAE forwarding worked, no assoc -> ap_mlme=2 (host userspace AP SME, wiphy without device AP SME,
full mgmt forwarding, assoc-IE cache, firmware station context on hostapd's lifecycle, no cfg80211_new_sta).
391: auth-time pre-add refused (17) -> host-only accept + assoc-time provisioning.
392: SAE confirm rejected (1), mgmt-TX refusals -> mgmt-TX pre-commit retry + deciders + witness.
393: station lifecycle failed -> always-succeed lifecycle.
394: msg1 posted+completed, no air -> 0x00E3 rate-vector config lost on a pre-commit -EBUSY -> retry-safe
per-station 0x00E3 + 0x014D retries.
395: msg1 still no air -> per-user config family incomplete (A37 cfg_posts=5 cfg_refused=2) -> retry every
per-user cfg body + 0x0077 + band-ctx family; completeness flag; re-add repair; audit B1 fixed the
band-ctx silent success.
397: family complete, rate word set, msg1 still not received -> class-5 direct mirror has no retry and the
H2D announce lane is congested in the WPA3 msg1 window (A55 direct-eapol post_fail=2 fail_rc=-16; H2D
announce_inflight refusals) -> A118-fix7 mirror post pre-commit retry (3x) + `eapol{user,tid,wptr}` TXQ
decider.  Round398 then RADIATED the WPA3 EAPOL msg1 for the first time (below).
**400 (this amendment): the mirror can be lost to the A107 H2D priority window.**  Round398 (module
19714a4b) radiated: A69 `eapol_to_client=2`, verified monitor pcap, byte-correct 153-B FromDS EAPOL
frames to the client; client_eapol_rx=1.  Round400 (same module, CLIENT_EARLY=0) did NOT: hostapd posted
msg1=3 and the driver completed tx=3, but A69 `eapol_to_client=0` and the client never logged
EAPOL-Key msg1.  In round398 the mirror row shows the loss class this fix targets:
`post_fail=1 fail_rc=-16 fail_stage=post post_retries=3 post_committed=5` (one mirror post still lost
after the 3-attempt budget) - and the old A107 hook dropped the pending mirror copy **immediately** when
`hi5622_h2d_priority_active()` was true (the AUTHORIZED re-post holds the window during exactly the
WPA3 SAE/assoc congestion window).  NOTE honestly: round400's direct-eapol row shows
`post_ok=7 post_fail=0 post_retries=0 prio_skip_mirror=0`, i.e. the host counters do not themselves
prove which mirror was lost that boot; the fix removes the early-drop path entirely and makes the next
fire self-diagnosing (prio_waits/prio_wait_ms/prio_skips).

**Fix (fix9):**
1. in `hdtx_mirror_post_one()` the immediate A107-window skip is replaced by a **bounded wait**
   (`HDTX_MIRROR_PRIO_WAIT_MS` 40 ms in 20 x 2 ms `msleep` steps; the function runs in the mirror
   workfn, process context) and the post then proceeds normally - the mirror frame is NEVER dropped
   early.  Only a window still active after the bound falls back to the counted skip
   (`prio_skipped_mirror` + `hdtx_mirror.prio_skips`, reason 6) and a rate-limited diagnostic with the
   waited time;
2. new deciders in the `tx-witness direct-eapol` row: `prio_waits=%u prio_wait_ms=%u prio_skips=%u`
   (plus the existing `prio_skip_mirror` in the data-tx tx row and post_retries/post_committed);
3. the mirror pre-commit retry budget is raised from 3 to 5 attempts (2-5 ms apart), still never
   retrying a COMMITTED post (A115);
4. the data path and the A107 window semantics themselves are untouched.

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118, ap_mlme=1 | SAE ok, no assoc | dev-SME hostapd never subscribes assoc |
| round391-a118fix | dd4d01d3 | SAE auth status 17 | auth-time pre-add refused |
| round392-a118fix2 | 11eccc77 | SAE confirm rejected (1), mgmt-TX refusals | retry/deciders/witness |
| round393-a118fix3 | b4b448fe | lifecycle failed (SetSTA -16, NewSTA -2, vlan -2) | always-succeed lifecycle |
| round394-a118fix4 | 59b3fb3b | msg1 posted, no air | 0x00E3 lost on -EBUSY (one-shot consumed) |
| round395-a118fix5 | aa3fab70 | rate word set, no air | cfg family incomplete (cfg_refused=2) |
| round397-a118fix6b | 03ac22f9 | family complete, msg1 not received | mirror post refusals; H2D announce congestion |
| round398-a118fix7 | 19714a4b | **WPA3 EAPOL msg1 ON AIR** (A69 eapol_to_client=2, verified 153-B FromDS pcap); post_fail=1/fail_rc=-16, retries=3 | the direct mirror carrier works; one mirror post still lost to the pre-commit/prio class |
| round400-a118fix8 | 19714a4b (CLIENT_EARLY=0) | msg1 posted+completed but NOT on air | A107 priority-window early-drop path + congestion class; host counters inconclusive |
| next (round401-a118fix9) | **2eb6fb1c** | acceptance: `prio_waits>0 prio_wait_ms<40 prio_skips=0`, msg1 on air from a verified monitor window, client EAPOL-Key msg 1/4 + msg2, hostapd msg3, 4-way, AP-STA-CONNECTED, AUTHORIZED found=1, client CTRL-EVENT-CONNECTED | section 4 |

## 2. Implementation (patch 0088: 10 files, +1303/-78 lines, 65 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u; gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only ("DEVICE AP SME NOT advertised").
* hi5622_ap_mlme.c: host-SME mgmt forwarding + assoc-IE cache (peek, kept across remove/re-add);
  provisioning helper (fast resume, pre-commit retries, user_add -> 0x07D2 1/3 -> per-user cfg family
  with retries for all six bodies + the band-ctx family -> per-station 0x00E3 -> 0x014D); completeness
  flag with fast-path re-add + AUTHORIZED repair; sta_del keeps cache + firmware user; ap_up accepts
  mode 1/2; decider rows (user_cfg w: cfg_posts/refused/retries/incomplete/band_ctx; host-sme:
  add_fast/add_retries/rate_cfg/cfg_retries/cfg_rescue).
* hi5622_mgmt.c: mgmt-TX pre-commit retry, txerr failure classes, host-SME forwarded-frame witness.
* hi5622_rx_parse.c: mode 2 skips the rx_parse mgmt duplicate delivery.
* hi5622_sta_ops.c: host-SME always-succeed station lifecycle + sta-ops host-sme decider row.
* hi5622_data_tx.c / h2d_send.c: the class-5 direct EAPOL mirror - pre-commit retry 5x (never committed)
  + **bounded A107 priority-window wait (40 ms, never early drop)** + the post_retries/post_committed/
  prio_waits/prio_wait_ms/prio_skips deciders; `eapol{user,tid,wptr}` TXQ-key decider in the a34 row.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111;
  ap_mlme=0/1 unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; the round398 line radiated msg1 and should be the template (keep CLIENT_EARLY=1 as in
round398; round400 used CLIENT_EARLY=0).  Other values unchanged (fix=1 ctl=0 aid=0 dtg=1 dtr=1 nl=1
dtm=2000 gap=20 keepalive=1000/0 stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1
D2H_KICK_S=2 PAIRB=0 AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1 DATA_TX_CCMP=1 AP_MLME_USER_CFG=1
DATA_TX_KICK=1 DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2 AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5
stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1 wedge_recover=1).  Wrapper deltas: (a) A28 identity
gates expect ap_mlme=2; (b) print the host-sme + sta-ops host-sme rows, the A37/user_cfg w row, the A34
eapol{...} decider and the direct-eapol prio deciders; (c) keep the hostapd -dd syslog capture (-s +
logread -f); (d) **verify the monitor A50 window before using A69** (round397's was invalid; round398's
was verified and is the reference).

## 4. Expected first-fire reads (round401-a118fix9, in order)

1. SAE completes; provisioning rows complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0; rate cfg ok).
2. **New:** `tx-witness direct-eapol: ... post_ok>=1 post_retries=R post_committed=C prio_waits=W
   prio_wait_ms=M prio_skips=0` with `post_fail=0` - the mirror waited (W>=1, M<40) instead of dropping
   an entry; `data-tx tx: ... prio_skip_mirror=0`; `data-tx a34: ... eapol{user=1 tid=0 wptr=N}`.
3. **EAPOL msg1 on air (primary):** client wpa_supplicant logs "EAPOL-Key msg 1/4" and sends msg2;
   from a VERIFIED monitor window A69 `eapol_to_client>=1` with byte-correct 153-B FromDS EAPOL frames
   (round398 reference: `to_client=2 fromds_client=2 min=max=153 eapol_to_client=2`; note
   `msg1_131` counts only the WPA2-shaped 131-B frame and stays 0 for the 153-B WPA3 msg1).
4. hostapd receives msg2 and sends **"Send EAPOL-Key msg 3/4"**; 4-way completes:
   hostapd PTKINITDONE / **AP-STA-CONNECTED**, change AUTHORIZED found=1 (A104 repost), client
   **CTRL-EVENT-CONNECTED**, then A69 protected mgmt (protected deauth, P bit + host_len+16 MMIE,
   "mgmt TX posted (subtype 0x0c ... robust=1 protected=1 mfp=1)").
5. Failure discrimination: `prio_waits>0 && prio_skips>0` (window held >40 ms) -> the A107 window holder
   is too long in that boot (rate-limited dmesg carries the waited ms); `post_retries>0 post_fail=0` ->
   retry budget won; `post_fail>0` after 5 attempts -> H2D announce congestion is sustained (next lever:
   pace/budget); all green but no air with a verified monitor -> the firmware g0-id6 data-type direct leg
   (A27 ctl[4]/ctl[5] class handling) is the next decode.

## 5. Risks (honest list)

1. The round400 loss is not proven by host counters alone; fix9 removes the early-drop path and makes the
   next fire self-diagnosing (prio_waits/prio_wait_ms/prio_skips) - if the counters stay 0 and msg1 is
   still lost, the loss is elsewhere (announce/firmware direct leg) and the retry/prio deciders separate it.
2. The bounded wait adds up to 40 ms latency to the mirror workfn only (never the data path); it runs in
   process context and sleeps.
3. A mirror post that timed out after commit is still not replayed (A115); committed posts are never
   retried by design.
4. The round398 line (CLIENT_EARLY=1) is the radiating template; do not change it for round401 without a
   reason (round400 differed in CLIENT_EARLY=0).
5. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent (bring-up); hostapd -s capture required (CONFIG_DEBUG_FILE off in the box build).

## 6. Tests / verification pins (host-only)

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **2eb6fb1c5dcd73cda6cfbe97a089977c8679ff0a5c406c96552e483da5185fe0 2263976 B**
  deploy   **1f460f82d5fff9340b97f16c7cfeda8389368e0b0b2a1b587e88e95f9a25c3ee  701588 B**
* Built-module checks: bounded-wait strings (`HDTX_MIRROR_PRIO_WAIT_MS`, prio_waits/prio_wait_ms/
  prio_skips, the rate-limited diagnostic), 5-attempt retry comment and the direct-eapol prio row format
  are in the .ko; modinfo parm count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 **65/65** (new A118-fix9 guard: bounded prio wait, never
  early drop, prio deciders, 5-attempt committed-safe retry), A60 KAT PASS, A56 ctx-init 24/24.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 79,130 B, 1914 lines, 65 hunks, 10 files, +1303/-78; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix9/fwd-rev-check.txt.

## 7. Scope / untouched

Only the driver files in patch 0088 + lane tooling (A68/A60 KAT sources) + report/pins/evidence.  No
firmware write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no
firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged; data path and A107 window semantics
untouched (only the mirror behavior changed).

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base patch 0087 67c1f379...
round391 dd4d01d3... 2246184 B; round392 11eccc77... 2248832 B; round393 b4b448fe... 2251340 B;
round394 59b3fb3b... 2255620 B; round395 aa3fab70... 2257600 B; fix6b 03ac22f9... 2261680 B;
fix7 (round398/400) 19714a4b... 2262904 B
new module  2eb6fb1c5dcd73cda6cfbe97a089977c8679ff0a5c406c96552e483da5185fe0 2263976 B 111 params
new deploy  1f460f82d5fff9340b97f16c7cfeda8389368e0b0b2a1b587e88e95f9a25c3ee  701588 B
patch 0088  fdd1d771829c81febff0543cb3a9f01b60c6a3813889f116bf30fa397d4d8262 79130 B
            1914 lines 65 hunks 10 files +1303/-78
new file hashes: hi5622_data_tx.c 094056bb...4131abc6; hi5622_data_tx.h fdd8bf34...2e68b443;
  h2d_send.c 0edefa3f...abf7e9e5; (plus the other patch-0088 files as pinned before).
KAT 28/28 blocks PASS (A68 65/65; A60 PASS; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports;
A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha f355a650; firmware F1b sha bac39a19;
box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on); hostapd
2026.08.07~831364bf.
