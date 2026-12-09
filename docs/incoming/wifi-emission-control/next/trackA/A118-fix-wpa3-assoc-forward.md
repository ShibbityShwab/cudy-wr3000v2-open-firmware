# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round397; module 19714a4b)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **19714a4b...** (2,262,904 B, 111
params); strip-debug deploy **a881ea8e...** (701,024 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended seven times, sha **89c210a0...**, 75,948 B / 1841 lines / 63 hunks /
10 files, +1252/-71) covers the mode-2 glue and the fire/audit-driven fixes (391 auth-time pre-add, 392
mgmt-TX retry/witness, 393 station lifecycle, 394 TX rate-vector config, 395 per-user config family
completeness + audit B1, 397 direct-EAPOL mirror retry + EAPOL TXQ deciders).  Read first: the A118
report, the A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A110/A111/A112 reports and the fire records.

## 0. Verdict chain (390 -> 397) and this amendment

390: SAE forwarding worked, no assoc -> ap_mlme=2 (host userspace AP SME, wiphy without device AP SME,
full mgmt forwarding, assoc-IE cache, firmware station context on hostapd's lifecycle, no cfg80211_new_sta).
391: auth-time pre-add refused (17) -> host-only accept + assoc-time provisioning.
392: SAE confirm rejected (1), mgmt-TX refusals -> mgmt-TX pre-commit retry + deciders + witness.
393: station lifecycle failed (SetSTA -16, NewSTA -2, vlan -2) -> always-succeed lifecycle.
394: msg1 posted+completed, no air -> 0x00E3 rate-vector config lost on a pre-commit -EBUSY (one-shot
consumed) -> retry-safe per-station 0x00E3 + 0x014D retries.
395: msg1 still no air -> per-user config family incomplete (A37 cfg_posts=5 cfg_refused=2) -> retry every
per-user cfg body + 0x0077 + band-ctx family; completeness flag; re-add repair (audit B1 fixed the
band-ctx silent-success so an exhausted band-ctx retry also fails the family).
397 (this amendment): the family is COMPLETE (`cfg_posts=6 cfg_refused=0 cfg_retries=0 incomplete=0
band_ctx=4/0`), the rate word is set (A55 CFG user_32A=0x07 u328=0x0eff; desc-raw cc:0eff), the
lifecycle is clean - **and msg1 still is not received by the client** (hostapd sends msg1 x4 then
disconnects; data-tx eapol posts=5 tx=5 msg1=5; u1t0_w=r=5; fw-push D2 cons=prod=0x8000 drained=1 dfd=1
head==tail; fw-node n33 nibble 7; D3 rptr==wptr).  Two findings explain the round397 fire:

**(a) The H2D announce lane is congested exactly in the msg1 window in mode 2, and the class-5 direct
EAPOL mirror has NO retry.**  Evidence: A55 DIRECT-EAPOL `post_ok=5 ... post_fail=2 fail_rc=-16
fail_stage=post` (two mirror posts refused, incl. a msg1 retry); dmesg `frame post 'data_eapol_direct':
commit recheck failed (inflight=0x8 ...) - no publish`, `frame post 'mgmt_tx': commit recheck failed`,
and `H2D tx_kick_notify_vend: refused by the gate 'announce_inflight' ... no retry` in the 81.5-82.5 s
window.  The mode-1 accepted line's H2D counters show `refused=0`; the SAE/assoc management traffic of
the WPA3 host-SME flow adds the congestion.  The class-5 direct mirror is the ONE carrier that is proven
to reach a client on this line (A59b: client RX msg1 + msg2; A60 mirrors real hostapd EAPOL through it).

**(b) The round397 A69 "air" counters are NOT valid for this fire.**  The monitor pcap contains only two
foreign-BSS frames (`0c:91:60:...` / `68:9e:29:...`) and NO frame from our AP/client; A50MON
`data=2 fromds=1 prot_data=1` matches exactly those foreign frames, and `A50 RESULT: INVALID - the
client never associated` (the A50 client-assoc gate was false).  The trustworthy air evidence is the
client side (no EAPOL-Key msg1 in the supplicant) and hostapd's msg1 retries/timeout.  The wrapper must
verify the monitor window before A69 is used as the air decider.

**Investigated and refuted this round (so the next fire does not chase it):** the hypothesis that the
host-SME path skips a driver-side per-user TX-service step.  The host-SME provisioning calls the same
driver sequence as the in-driver assoc path: `hi5622_data_tx_peer_set()` -> `hi5622_dp_tx_data_user_bind()`
(per-(user,tid) PKTRAM MSDU cells + second ring) + A38 TX-schedule kick, then per-post TXQ publish +
g0 id22 notify.  On the box: `A34 peer_bound=1 peer_binds=1 kick switch=1 notifies=5 u1t0 cell
{ring,5,5}`, D3 `rptr==wptr`, fw-push `drained=1 dfd=1 head==tail`, fw-node `n33=0x71/nib=7` - the
firmware fetched and consumed every EAPOL MSDU and the class-ring consumer advanced.  What the box does
NOT show is a transmitted PPDU for the DP-ring EAPOL; that path has never been proven to radiate an
unprotected EAPOL on this line (A96/A97: the DP-TXQ leg is the wall for plaintext frames), while the
class-5 direct carrier has (A59b/A60).  Hence fix7 hardens the class-5 carrier.

**Fix (fix7):**
1. the class-5 direct EAPOL mirror post now **retries on a pre-commit -EBUSY/-EAGAIN** (3 attempts,
   2-5 ms; `hi5622_frame_post_phase` + committed flag) and **never retries a committed post** (A115);
   counters `post_retries / post_committed` in the `tx-witness direct-eapol` row;
2. **new decider** for the EAPOL TXQ key the MAC must serve: the `data-tx a34` row now carries
   `eapol{user=%u tid=%u wptr=%u}` (the station firmware user ring, TID and published MSDU-ring index of
   the last EAPOL post);
3. everything else from the previous fixes is unchanged.

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round390-a118-diag | A118, ap_mlme=1 | SAE ok, no assoc | dev-SME hostapd never subscribes assoc |
| round391-a118fix | dd4d01d3 | SAE auth status 17 | auth-time pre-add refused |
| round392-a118fix2 | 11eccc77 | SAE confirm rejected (1), mgmt-TX refusals | retry/deciders/witness |
| round393-a118fix3 | b4b448fe | lifecycle failed (SetSTA -16, NewSTA -2, vlan -2) | always-succeed lifecycle |
| round394-a118fix4 | 59b3fb3b | msg1 posted, no air | 0x00E3 lost on -EBUSY (one-shot consumed) |
| round395-a118fix5 | aa3fab70 | rate word set, no air | A37 cfg_posts=5 cfg_refused=2 (family incomplete) |
| round396 (fix6b, pre-freeze audit) | 03ac22f9 | not fired (audit B1 fix applied before the freeze) | band-ctx failures now fail the family |
| round397-a118fix6b | 03ac22f9 | family COMPLETE, rate word set, **msg1 not received**; A55 direct-eapol post_fail=2 fail_rc=-16; H2D announce refusals in the msg1 window; A69 monitor window invalid | class-5 direct EAPOL carrier loses its post exactly when msg1 must go out; DP-ring leg has never radiated unprotected EAPOL |
| next (round398-a118fix7) | **19714a4b** | acceptance: mirror post_retries>0 -> post_ok, client RX EAPOL-Key msg 1/4 + msg2, hostapd msg3, 4-way, AP-STA-CONNECTED, AUTHORIZED, A69 protected mgmt | section 4 |

## 2. Implementation (patch 0088: 10 files, +1252/-71 lines, 63 hunks)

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
* **hi5622_data_tx.c / h2d_send.c (fix7)**: class-5 direct EAPOL mirror post retry (never committed) +
  post_retries/post_committed deciders; `eapol{user,tid,wptr}` TXQ-key decider in the a34 row.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111;
  ap_mlme=0/1 unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; other values unchanged (fix=1 ctl=0 aid=0 dtg=1 dtr=1 nl=1 dtm=2000 gap=20 keepalive=1000/0
stock_parity=1 vap_two_cycle=0 set_mac_twice=0 F1b CLIENT=1 CLIENT_EARLY=1 D2H_KICK_S=2 PAIRB=0
AUTHGATE=0 STOCK_SETMAC_ONCE=0 DATA_TX_USER=1 DATA_TX_CCMP=1 AP_MLME_USER_CFG=1 DATA_TX_KICK=1
DATA_TX_NOTIFY_MODE=1 AP_MLME_STA_VAP_INFO=2 AP_MLME_BAND_CTX=1 AP_MLME_USER_RATE_IE=5
stock_bw20_zero=1 rate_probe=2 rate_vector_cfg=1 wedge_recover=1).  Wrapper deltas: (a) A28 identity
gates expect ap_mlme=2; (b) print the host-sme + sta-ops host-sme rows, the A37/user_cfg w row and the
A34 eapol{...} decider; (c) keep the hostapd -dd syslog capture (-s + logread -f); (d) **verify the
monitor A50 window before using A69** (round397's pcap contained only foreign-BSS frames and A50
RESULT was INVALID; the client-side supplicant/msg2 evidence is the primary air witness).

## 4. Expected first-fire reads (round398-a118fix7, in order)

1. SAE completes as before; provisioning rows complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0;
   rate cfg ok).
2. **New evidence:** `tx-witness direct-eapol: ... post_ok>=1 post_retries=R post_committed=C` with
   `post_fail=0` (or much lower than 2) - the mirror no longer loses its post to the announce window;
   `data-tx a34: ... eapol{user=1 tid=0 wptr=N}` shows the class the MAC must serve.
3. **EAPOL msg1 on air (primary):** client wpa_supplicant logs "EAPOL-Key msg 1/4" and sends msg2;
   hostapd receives msg2 and sends **"Send EAPOL-Key msg 3/4"**.  From a VERIFIED monitor window:
   A69 `eapol_to_client>=1 / msg1_131>=1` (153-B WPA3 msg1 MPDU: eapol_to_client counts the LLC 888e
   FromDS frame; msg1_131 specifically counts the WPA2-shaped 131-B frame, so prefer the pcap/LLC count).
4. 4-way completes: hostapd PTKINITDONE / **AP-STA-CONNECTED**, driver change row authorized=1 (A104
   repost found=1), client **CTRL-EVENT-CONNECTED**, then A69 protected mgmt (protected deauth, P bit +
   host_len+16 MMIE, "mgmt TX posted (subtype 0x0c ... robust=1 protected=1 mfp=1)").
5. Failure discrimination: if post_retries>0 but the client still logs no msg1 and the monitor window is
   verified clean, the class-5 data-type direct leg itself is the wall (A59b PASS evidence came from a
   synthetic msg1 in an ap_mlme=1 fire) - next decode: the firmware g0-id6 data-type handler path
   (CTL class vs frame class, A27 ctl[4]/ctl[5]) and the DP-ring leg's plaintext transmission
   (A96/A97 class); the new `post_committed` decider separates "post refused" from "post accepted but
   not transmitted".

## 5. Risks (honest list)

1. The fix hardens the carrier but does not prove the class-5 data-type direct leg transmits real hostapd
   WPA3 msg1 frames; if the post-retry brings post_fail to 0 and the client still sees nothing, the next
   lever is the firmware g0-id6 data-vs-mgmt class handling (A27 parity/ctl fill), not the station
   lifecycle - the deciders now separate these.
2. The round397 monitor capture was invalid; do not gate PASS/FAIL on A69 unless the pcap is verified to
   contain our AP's frames.
3. The pre-commit retry only retries refusals (no device write); committed posts are never replayed
   (A115).  A mirror post that timed out after commit is not retried.
4. The transient -EBUSY class is H2D-announce congestion from the SAE/assoc mgmt traffic; the retry
   budget (3 x 2-5 ms) is deliberate; sustained refusal stays visible (post_retries, post_fail).
5. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent (bring-up); hostapd -s capture required (CONFIG_DEBUG_FILE off in the box build).

## 6. Tests / verification pins (host-only)

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **19714a4b878d8ddaf31456711cb5a1107c62e7361095035e34abe3f1c99355e9 2262904 B**
  deploy   **a881ea8e59b394434b702169d8e5eb3917f7b925e5d5a2971a7d7fc2e12523ab  701024 B**
* Built-module checks: the mirror-retry strings (post_retries/post_committed, "A118-fix7: the class-5
  direct mirror ...") and the `eapol{user=%u tid=%u wptr=%u}` decider are in the .ko; modinfo parm count
  111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 **64/64** (+1 A118-fix7 guard: mirror retry/no-commit-retry
  + EAPOL TXQ decider), A60 KAT PASS with the retried-post source guard, A56 ctx-init 24/24.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 75,948 B, 1841 lines, 63 hunks, 10 files, +1252/-71; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix7/fwd-rev-check.txt.

## 7. Scope / untouched

Only the driver files in patch 0088 + lane tooling (A68/A60 KAT sources) + report/pins/evidence.  No
firmware write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no
firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged.

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base patch 0087 67c1f379...
round391 dd4d01d3... 2246184 B; round392 11eccc77... 2248832 B; round393 b4b448fe... 2251340 B;
round394 59b3fb3b... 2255620 B; round395 aa3fab70... 2257600 B; fix6b 03ac22f9... 2261680 B
new module  19714a4b878d8ddaf31456711cb5a1107c62e7361095035e34abe3f1c99355e9 2262904 B 111 params
new deploy  a881ea8e59b394434b702169d8e5eb3917f7b925e5d5a2971a7d7fc2e12523ab  701024 B
patch 0088  89c210a0686ff1e15886d52f4c81e141ae9157da56d08616c7091a5ff2d62e5c 75948 B
            1841 lines 63 hunks 10 files +1252/-71
new file hashes: hi5622_ap_mlme.c b5b18001...3856c3de; hi5622_ap_mlme.h 1ad76209...26ceebecb;
  hi5622_data_tx.c 200c4aed...4a77a234; hi5622_data_tx.h fdd8bf34...2e68b443;
  hi5622_mgmt.c 11c7a298...61f417; h2d_send.c 2ffa2142...66cd52d3;
  hi5622_sta_ops.c 50b3ffb2...1da0ed2b.
KAT 28/28 blocks PASS (A68 64/64; A60 PASS; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A110/A111/A112 reports; A116a
sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; A27 sha f355a650; firmware F1b sha bac39a19; box
hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on); hostapd
2026.08.07~831364bf.
