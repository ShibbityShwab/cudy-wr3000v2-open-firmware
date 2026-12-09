# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round402 + audit B1; module a4beee62)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params, patch 0087 sha 67c1f379).  Current module **a4beee62...** (2,273,808 B, 111
params); strip-debug deploy **b7dc62cb...** (704,272 B).  NO new module parameter: the existing ap_mlme
parameter gains the value **2** (host userspace AP-SME mode); params stay 111 and every ap_mlme=0/1 path
is unchanged.  Patch 0088 (amended eleven times, sha **f619e2e9...**, 97,308 B / 2389 lines / 76 hunks /
14 files, +1642/-108) covers the mode-2 glue and the fire/audit fixes (391 auth pre-add, 392 mgmt-TX
retry/witness, 393 station lifecycle, 394 rate-vector config, 395 cfg-family completeness + audit B1, 397
direct-EAPOL mirror retry + TXQ deciders, 400 mirror priority-window loss, 401 direct-leg TX-status
witness + gating/fallback, 402 per-frame 0x01F3 decode + witness-layout bug, 402 audit B1: exact 0x01F3
body decode per A27 + live capture).  Read first: the A118 report, A27-auth-rsp-tx-decode, A55f/A55g/
A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports and the fire records.

## 0. Verdict chain (390 -> 402) and this amendment

390: SAE forwarding worked, no assoc -> ap_mlme=2.  391: auth pre-add refused -> host-only accept +
assoc-time provisioning.  392: SAE confirm rejected + mgmt-TX refusals -> mgmt-TX retry/deciders/witness.
393: station lifecycle failed -> always-succeed lifecycle.  394: 0x00E3 rate-vector config lost on
-EBUSY -> retry-safe per-station 0x00E3 + 0x014D.  395: cfg family incomplete -> retry all per-user cfg
bodies + 0x0077 + band-ctx + completeness/re-add repair (+audit B1).  397: mirror post refusals -> fix7
mirror retry + TXQ deciders.  Round398 (fix7) **radiated the WPA3 EAPOL msg1** (A69 eapol_to_client=2,
verified pcap).  Round400 lost it -> fix9 bounded priority-window wait.  Round401/402: committed direct
posts did not appear on air while other mirrored protected data frames did -> fix10 added the global
0x01F3 TX-status proxy + longer retry + bounded fallback, but round402 also exposed a **witness-layout
bug** and the need for a **per-frame** status.  Fix11 decoded the 0x01F3 body, added a per-frame cookie
match + always-fire 2b fallback, and removed the duplicated diag struct.  **Fix11b (this amendment, audit
B1):** the fix11 decode was wrong in three ways - cookie was read from the LOW nibble of a byte whose
HIGH nibble is the stamped 4-bit cookie, user was read at body+6 instead of body+5, and the body was read
from the syn_id+2 offset (the length field) instead of after syn_id + u16 len.  With the bug the
completion cookie could never match the stamped cookie, so txframe_match stayed 0 and the fallback fired
as if no completion had arrived.  Corrected exactly per A27 and the captured live bodyprefix.

**The decisive live capture (round398/402 dmesg):** `mgmt TX completion event observed (D2H g1 id3
syn_id 0x01f3, bodyprefix 00 00 00 00 00 00 00 00 f3 01 08 00 02 00 00 00)` - payload =
[u32 0][u32 0][u16 syn=0x01f3][u16 len=8][8-byte body], body[0..3] = frame_id 2, so the body starts at
payload+12 (after the syn_id AND its u16 length field).  The A27 vendor decoder (completion builder CA
0x91CD6-0x91D0A: `ldrb cookie,[cb+8]; ldrh user,[cb+9]`) gives the body layout
{u32 frame_id; u8 cookie (HIGH nibble = 4-bit cookie, low nibble unused); u16 user at body+5}.

**Fix11b (surgical):**
1. the 0x01F3 body decode moved into a **portable, host-KATed** `himg_decode_tx_status()` in
   hi5622_mgmt_logic.c/.h: frame_id = get32(body+0), cookie = body[4] >> 4, user = get16(body+5);
   the D2H parser now uses body offset `payload + HIMG_SYN_OFF + 4u` (syn_id u16 + len u16) and
   `HIMG_TX_STATUS_BODY_LEN=8`; short bodies are counted bad;
2. **KAT vector** added in the A68 KAT: the exact 8-byte bodies (`{02 00 00 00 50 ff 0f 00}` ->
   frame_id 2 / cookie 5 / user 0x0fff; `{44 33 22 11 e7 01 00 00}` -> frame_id 0x11223344 / cookie
   0x0e with a junk low nibble / user 1), a short-body rejection, and a match of the decoded HIGH-nibble
   cookie against a stamped 4-bit cookie;
3. everything else from fix11 is unchanged: one shared `struct hdtx_mirror_diag` in
   hi5622_data_tx.h, per-cookie 20 ms wait + always-fire bounded fallback (max 4/fire), 8-attempt
   (3-8 ms) committed-safe retry, 60 ms A107 priority wait, data path unchanged.

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round398-a118fix7 | 19714a4b | **WPA3 EAPOL msg1 ON AIR** (A69 eapol_to_client=2, verified 153-B FromDS pcap) | the direct mirror carrier works |
| round400-a118fix8 | 19714a4b (CLIENT_EARLY=0) | msg1 posted+completed, not on air | A107 priority-window early-drop path (fix9) |
| round401-a118fix9 | 2eb6fb1c | committed direct posts, no air; 6 protected FromDS mirror frames captured; no direct-leg status witness existed | fix10 |
| round402-a118fix10 | 770f01e6 | post_ok=6 post_committed=8 txdone_after=0 fallback_reposts=0; A69 no data (valid monitor); corrupt witness (last_enq_user=20/14828, last_enq_len=0) | global proxy masked fallback + duplicated diag struct corrupted deciders (fix11) |
| next (round403-a118fix11b) | **a4beee62** | acceptance: txframe_match>=1 / coherent deciders; fallback_reposts if no match; EAPOL msg1 on air from a verified monitor; client msg1/msg2; hostapd msg3; 4-way/AP-STA-CONNECTED/AUTHORIZED found=1/client CTRL-EVENT-CONNECTED | section 4 |

## 2. Implementation (patch 0088: 14 files, +1642/-108 lines, 76 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u; gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 advertises
  FULL_AP_CLIENT_STATE only ("DEVICE AP SME NOT advertised").
* hi5622_ap_mlme.c: host-SME mgmt forwarding + assoc-IE cache (peek, kept across remove/re-add);
  provisioning helper (fast resume, pre-commit retries, user_add -> 0x07D2 1/3 -> per-user cfg family
  with retries for all six bodies + the band-ctx family -> per-station 0x00E3 -> 0x014D); completeness
  flag with fast-path re-add + AUTHORIZED repair; sta_del keeps cache + firmware user; decider rows.
* hi5622_mgmt.c/.h + hi5622_mgmt_logic.c/.h (fix10/11/11b): 0x01F3 direct-leg TX-status - **portable
  exact 8-byte body decode** (frame_id, high-nibble cookie, user at +5, body offset after syn+len),
  last-8 read-only ring, count/snapshot/bad getters.
* hi5622_rx_parse.c: mode 2 skips the rx_parse mgmt duplicate delivery.
* hi5622_sta_ops.c: host-SME always-succeed station lifecycle + decider row.
* hi5622_data_tx.c/.h + h2d_send.c (fix7/9/10/11): class-5 direct EAPOL mirror - 8-attempt pre-commit
  retry (never committed), bounded 60 ms A107 priority wait (never early drop), rotating per-post
  4-bit cookie, per-frame 0x01F3 match (txframe_* deciders), always-fire bounded fallback (2b), shared
  `struct hdtx_mirror_diag` in hi5622_data_tx.h, `eapol{user,tid,wptr}` TXQ key in the a34 row.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111;
  ap_mlme=0/1 unchanged.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; round398's line (CLIENT_EARLY=1) is the radiating template.  Other values unchanged.
Wrapper deltas: (a) A28 identity gates expect ap_mlme=2; (b) print the host-sme + sta-ops host-sme rows,
the A37/user_cfg w row, the A34 eapol{...} decider and the direct-eapol post/prio/txdone/txframe/
fallback deciders; (c) keep the hostapd -dd syslog capture (-s + logread -f); (d) **verify the monitor
A50 window before using A69**.

## 4. Expected first-fire reads (round403-a118fix11b, in order)

1. SAE completes; provisioning rows complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0; rate cfg ok).
2. **Per-frame witness** in `tx-witness direct-eapol`: `post_ok>=1 post_committed>=1 txframe_cookie=C
   txframe_events=E **txframe_match=M** txframe_lastid=... txframe_users=... txframe_ms=...
   **fallback_reposts=F**`.  `M>=1` = the firmware reported the 0x01F3 completion for OUR high-nibble
   cookie (MAC transmitted the direct class-5 frame; if the client still misses it, the next decode is
   the class-5 descriptor/rate, not the carrier).  `M=0 && F>=1` = no per-frame status and the bounded
   2b fallback re-posted.  Deciders must be coherent (`last_enq_user=0`, `last_enq_len=153` for an
   EAPOL mirror).
3. **EAPOL msg1 on air (primary, verified monitor):** client logs "EAPOL-Key msg 1/4" and sends msg2;
   A69 `eapol_to_client>=1` with 153-B FromDS EAPOL frames (round398 reference).  Then hostapd receives
   msg2 and sends **"Send EAPOL-Key msg 3/4"**; 4-way completes: hostapd PTKINITDONE /
   **AP-STA-CONNECTED**, change **AUTHORIZED found=1** (A104 repost), client **CTRL-EVENT-CONNECTED**,
   then A69 protected mgmt (protected deauth, P bit + host_len+16 MMIE).
4. Failure discrimination: `M=0 && F=0` -> fallback budget/denominator problem; `M>=1` + verified
   air-negative -> class-5 descriptor/rate/firmware data-type handling; no hostapd msg1 at all ->
   lifecycle regression; `prio_skips>0` -> A107 window beyond 60 ms.

## 5. Risks (honest list)

1. The body offset/positions are now pinned by BOTH the A27 vendor decode and the captured live
   bodyprefix; a future firmware change would show up as `txframe_events>0 && txframe_match=0` with
   coherent deciders (the fire logs the bodyprefix).
2. The 4-bit cookie wraps every 16 posts; matching additionally requires jiffies >= post time and the
   ring holds only the last 8 events, so stale events cannot falsely match.
3. The fallback re-posts a committed direct frame once (max 4/fire) when no per-frame status arrives;
   duplicates are harmless for EAPOL (replay counter/hostapd retry dedup) but a monitor may see them.
4. The round401/402 failure class is now measurable per frame; fix11b does not change the data path or
   the A107 window semantics.
5. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent (bring-up); hostapd -s capture required (CONFIG_DEBUG_FILE off in the box build).

## 6. Tests / verification pins (host-only)

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **a4beee62bd7c954fc11dfd0ce77f3cf6bf2802280acde26379da8a4cf94464e9 2273808 B**
  deploy   **b7dc62cb6cc4243843ba59eec996dd9d549607e137d2bf589e0a03423ec29f4c  704272 B**
* Built-module checks: the portable decode/ring strings and the direct-eapol txframe row format are in
  the .ko; modinfo parm count 111 (no new parameter).
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 **68/68** (new A118-fix11b vector: exact 8-byte body
  decode with high-nibble cookie, user at +5, frame_id, junk-low-nibble masking, short-body rejection,
  stamped-cookie match; fix11 guard adjusted for the portable decoder), A60 KAT PASS, A56 ctx-init 24/24.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 97,308 B, 2389 lines, 76 hunks, 14 files, +1642/-108; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix11b/fwd-rev-check.txt.

## 7. Scope / untouched

Only the driver files in patch 0088 + lane tooling (A68/A60 KAT sources) + report/pins/evidence.  No
firmware write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no
firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged; data path and A107 window semantics
untouched (mirror-only behavior + read-only witness changes).

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; base patch 0087 67c1f379...
round391 dd4d01d3...; round392 11eccc77...; round393 b4b448fe...; round394 59b3fb3b...;
round395 aa3fab70...; fix6b 03ac22f9... 2261680 B; fix7 19714a4b... 2262904 B; fix9 2eb6fb1c...
2263976 B; fix10 770f01e6... 2266732 B; fix11 16fad579... 2273160 B (patch 0088 d5bba7f6...)
new module  a4beee62bd7c954fc11dfd0ce77f3cf6bf2802280acde26379da8a4cf94464e9 2273808 B 111 params
new deploy  b7dc62cb6cc4243843ba59eec996dd9d549607e137d2bf589e0a03423ec29f4c  704272 B
patch 0088  f619e2e9f6b0ec4d1703085974f1f8972a1bdfb67d191750cbd052f01db32b3a 97308 B
            2389 lines 76 hunks 14 files +1642/-108
new file hashes: hi5622_mgmt.c e7cc95e0...4fa2be8; hi5622_mgmt_logic.c 081986c6...8dfe2c1b;
  hi5622_mgmt_logic.h 69824a4f...0c3b1ae7; (plus fix11 hashes for data_tx/h2d_send/mgmt.h).
KAT 28/28 blocks PASS (A68 68/68; A60 PASS; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A27-auth-rsp-tx-decode (0x01F3 decode + live bodyprefix); A55f/A55g/
A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports; A116a sha b9c2f584; A116b sha 455e25b4;
A79 sha 59d7e191; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE
off, CONFIG_DEBUG_SYSLOG on); hostapd 2026.08.07~831364bf.
