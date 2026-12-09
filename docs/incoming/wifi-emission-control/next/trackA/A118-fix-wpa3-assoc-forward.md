# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round405 + audit B1; module 619c91a7)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c..., 111 params).  Current module **619c91a7...** (2,278,200 B, 111 params); strip-debug deploy
**d7e588c8...** (705,820 B).  NO new module parameter: the existing ap_mlme parameter value **2** selects
host userspace AP-SME mode; params stay 111 and every ap_mlme=0/1 path is unchanged.  Patch 0088 (sha
**65e6f972...**, 106,681 B / 2568 lines / 78 hunks / 14 files, +1802/-111) covers the mode-2 glue and the
fire/audit-driven fixes 391..405 + audit B1 (fix14b).  Read first: the A118 report,
A27-auth-rsp-tx-decode, A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/A111/A112 reports and the
fire records.

## 0. Verdict chain (390 -> 405) and this amendment

390..402: SAE forwarding -> ap_mlme=2 host userspace AP SME; auth-time pre-add; mgmt-TX retry/witness;
always-succeed station lifecycle; rate-vector config; per-user cfg completeness (+audit B1); direct-EAPOL
mirror retry/TXQ deciders; mirror priority-window wait; 0x01F3 TX-status (diagnostic, exact decode).
Round398 is the ONE earlier boot that radiated the WPA3 EAPOL msg1.  Fix13 found the foreign-BSS pcap
issue and - crucially - the **A27 g0-id6 vendor class fill** (ctl[4]=0x01, ctl[5]=(frame[0]>>4)&0x0f) on
the FALLBACK re-post; **round405 attempt2 made the EAPOL msg1 RADIATE** (A69 eapol_to_client=1,
fromds_client=1, min=max=153, ctlfill_posts=4, monitor valid).  Client still did not process it
(PMKSA-cache/desync; lead's wrapper client-restart loop in parallel).

**Fix14:** apply the same fill to the **INITIAL** direct EAPOL mirror post in host-SME mode so the FIRST
msg1 radiates deterministically; deciders ctlfill_posts/ctlfill_initial/ctlfill_fallback/ctlfill_body_bad
plus a fill-vs-frame sanity check; bounded fallback retained (max 4/fire) as the second transmission; DP
kick decider kept; retry/prio/committed-safe unchanged.

**Fix14b (this amendment, audit B1):** the fix14 fill/body sanity check read the WRONG frame offset - it
looked for the LLC 0xaaaa at frame offset +6/+7, but an 802.11 EAPOL mirror MPDU has the 24-byte data
header first, so the LLC/SNAP 0xaaaa is at frame offset **24/25** (+6/+7 are addr1 bytes).  Every normal
EAPOL frame would therefore false-positive fill_body_mismatch.  The check is now a portable, host-KATed
guard `himg_tx_ctl_fill_body_ok()` that compares the WHOLE frame prefix against the host MPDU snapshot
and additionally requires the snapshot's LLC 0xaaaa at offset 24; the A68 KAT has a real 24-byte-header
vector (positive), a corrupted-wire-byte negative and a corrupted-LLC negative.

## 1. Fire evidence summary

| fire | module | result | reading |
| --- | --- | --- | --- |
| round398-a118fix7 | 19714a4b | WPA3 EAPOL msg1 ON AIR (our BSSID, 153-B FromDS) | direct mirror carrier works |
| round404-a118fix12 | 24725d25 | fallback maxed, no air; "protected multicast" frames were FOREIGN-BSS | fix13 experiment + pcap correction |
| round405-a118fix13 | eb1d3de5 | class fill on FALLBACK -> msg1 RADIATED (eapol_to_client=1, 153-B); client did not process (PMKSA desync) | fix14: fill the INITIAL post |
| next round406 | **619c91a7** | initial post filled + body sanity true; msg1 on air from the INITIAL post; client msg1/msg2 (wrapper restart loop); hostapd msg3; 4-way/AP-STA-CONNECTED/AUTHORIZED found=1/client CTRL-EVENT-CONNECTED | section 4 |

## 2. Implementation (patch 0088: 14 files, +1802/-111 lines, 78 hunks)

* hi5622_ap_mlme_logic.h/.c: HAP_MLME_HOST_SME 2u; gate exactly-1 for the WPA2 line unchanged.
* hi5622_cfg80211.c: wiphy split - ap_mlme==1 keeps device AP SME; ap_mlme==2 FULL_AP_CLIENT_STATE only.
* hi5622_ap_mlme.c: host-SME mgmt forwarding + assoc-IE cache; provisioning helper (fast resume,
  pre-commit retries, user_add -> 0x07D2 1/3 -> per-user cfg family with retries for all six bodies +
  band-ctx family -> per-station 0x00E3 -> 0x014D); completeness flag + fast-path/AUTHORIZED repair;
  sta_del keeps cache + firmware user; decider rows.
* hi5622_mgmt.c/.h + hi5622_mgmt_logic.c/.h: 0x01F3 decode (exact, fix11b), last-8 ring, labelled dmesg
  (diagnostic only); **fix14b portable fill/body sanity guard himg_tx_ctl_fill_body_ok()** with the
  LLC offset documented as 24 (B1 bug fixed).
* hi5622_rx_parse.c: mode 2 skips the rx_parse mgmt duplicate delivery.
* hi5622_sta_ops.c: host-SME always-succeed station lifecycle + decider row.
* hi5622_data_tx.c/.h + h2d_send.c: class-5 direct EAPOL mirror - 8-attempt pre-commit retry (committed
  never retried, A115), 60 ms A107 priority wait, rotating cookie, 0x01F3 correlation diagnostics,
  **A27 vendor class fill on BOTH the initial post and the fallback re-post (fix14/fix14b)** with
  ctlfill_posts/initial/fallback/body_bad deciders and the portable frame-region sanity guard,
  unconditional bounded fallback (max 4/fire), uid/fc/kick deciders, shared `struct hdtx_mirror_diag`
  in hi5622_data_tx.h, A34 eapol{... kick} + probe_state/peer_drop rows.
* No firmware/register writes beyond the existing H2D posts; no new parameter; params 111.

## 3. Configs, fire line, capture deltas

hostapd WPA3-SAE config and wpa_supplicant SAE profile unchanged from A118 (key_mgmt=SAE,
ieee80211w=2, sae_pwe=0, psk="CHANGEME-lab-only!").  Fire line = the audited A33 line with ONE delta:
**AP_MLME=2**; round398's line (CLIENT_EARLY=1) is the radiating template.  Wrapper: (a) A28 identity
gates expect ap_mlme=2; (b) restrict the A69 data census to our BSSID/client (round404 fromds counters
were foreign-BSS); (c) print direct-eapol post/prio/txdone/txframe/fallback/ctlfill deciders, a34
eapol{... kick}, data-tx eapol probe_state/peer_drop; (d) keep the labelled 0x01F3 dmesg stream and the
hostapd -s capture; (e) the client-restart-on-TEMP-DISABLED loop (lead) covers the PMKSA desync.

## 4. Expected first-fire reads (round406, in order)

1. SAE completes; provisioning complete (A37 cfg_posts=6 cfg_refused=0 incomplete=0; rate cfg ok).
2. **Initial-post fill:** direct-eapol row **ctlfill_initial>=1** (first post filled), ctlfill_fallback>=1,
   ctlfill_posts=initial+fallback, **ctlfill_body_bad=0** (the fix14b guard now reads the right offsets:
   frame region identical to the host MPDU; LLC 0xaaaa at frame offset 24, so no false positive), dmesg
   `direct EAPOL initial post ctlfill=N (ctl[4]=0x01 ctl[5]=0x00 frame_fc=0x08 len=153)`.
3. **EAPOL msg1 on air from the INITIAL post:** A69 restricted to our BSSID shows the 153-B FromDS EAPOL
   to the client in the first-msg1 window; client logs "EAPOL-Key msg 1/4" and sends msg2 (with the
   wrapper restart loop).
4. hostapd receives msg2 and sends **"Send EAPOL-Key msg 3/4"**; 4-way completes: hostapd PTKINITDONE /
   **AP-STA-CONNECTED**, change **AUTHORIZED found=1** (A104 repost), client **CTRL-EVENT-CONNECTED**,
   then A69 protected mgmt.
5. Discrimination: ctlfill_initial=0 -> host-SME gate/path; **ctlfill_body_bad>0 -> guard bug (must be 0
   now; if it ever fires, inspect the offsets/len)**; msg1 on air + client ignores -> client PMKSA desync
   (wrapper loop); no msg1 with initial+fallback filled -> firmware/MAC class-5 data-type consumer.

## 5. Risks (honest list)

1. The fill is a TX-control class byte change only; the 802.11 frame body is unchanged (portable guard +
   body_bad counter, vector-tested positive/negative).
2. Fallback stays (max 4/fire) as the second transmission; duplicates harmless for EAPOL, monitor may
   see two 153-B copies.
3. Client PMKSA-cache/desync is out of driver scope; wrapper restart loop mitigates.
4. Data-plane wedge (A115) orthogonal; flags mirrored, not enforced; A69 HW MMIE [U]; RX MMIE validation
   absent; hostapd -s capture required.

## 6. Tests / verification pins (host-only)

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **619c91a75655397b3fab3489c4f66c479eeb5374533dee14d0602e76247b2b66 2278200 B**
  deploy   **d7e588c8165f8babd7d97e6a424aeced05c3f0515e6ac35e112ac11020b81438  705820 B**
* KAT suite: KAT_RC=0, 28/28 blocks PASS; A68 **72/72** (new A118-fix14b vector: real 24-byte 802.11
  header + LLC 0xaaaa at frame offset 24 -> guard passes; corrupted wire byte -> fails; corrupted LLC ->
  fails; fixes the fix14 offset bug), A60 KAT PASS, A56 ctx-init 24/24.
* Host frame/gate harness: 55/55 PASS (sha256 cffd1e64...).
* Patch 0088 (amended in place): 106,681 B, 2568 lines, 78 hunks, 14 files, +1802/-111; forward/reverse
  identical via git apply --check/apply/-R (fwd == new tree, rev == base tree) - transcript
  build/audit/a118fix14b/fwd-rev-check.txt.

## 7. Scope / untouched

Only the driver files in patch 0088 + lane tooling (A68/A60 KAT sources) + report/pins/evidence.  No
firmware write, no register write, no device/fire contact, no build/linux-kbuild/waves/ change, no
firewall/box change, no commit.  Params 111; ap_mlme=0/1 unchanged; data path unchanged.

## 8. Pins

base (A118) module 6de1b06c... 2230844 B; patch 0087 67c1f379...
round391..fix13 as pinned before; fix13 eb1d3de5... (round405 attempt2: msg1 RADIATED via fallback fill);
fix14 f8e22a7c... (initial-post fill)
new module  619c91a75655397b3fab3489c4f66c479eeb5374533dee14d0602e76247b2b66 2278200 B 111 params
new deploy  d7e588c8165f8babd7d97e6a424aeced05c3f0515e6ac35e112ac11020b81438  705820 B
patch 0088  65e6f9724c25f9eb006cbc03365e08c5ee54ab16cf15c2f7b857cbee1822ba62 106681 B
            2568 lines 78 hunks 14 files +1802/-111
new file hashes: hi5622_data_tx.c 786dca3d...542339ad (fix14b guard call);
  hi5622_mgmt_logic.c e8bcd349...bff6642b; hi5622_mgmt_logic.h 9683ce21...b92c2879;
  others as pinned before.
KAT 28/28 blocks PASS (A68 72/72; A60 PASS; A56 24/24); host harness 55/55 PASS.
References pinned: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/
A110/A111/A112 reports; A116a sha b9c2f584; A116b sha 455e25b4; A79 sha 59d7e191; firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b (CONFIG_DEBUG_FILE off, CONFIG_DEBUG_SYSLOG on);
hostapd 2026.08.07~831364bf.
