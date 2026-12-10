# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round431/fix37b; module bc183842)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **bc183842...** (2,311,956 B, 111 params); strip-debug deploy
**80586f78...** (720,636 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **59738fa8...**, 169,576 B / 4061 lines / 99 hunks / 20 files, +3110/-119).

## 0. Wrong-carrier evidence (round430 fix37 smoke) and this amendment

Round430 fix37 smoke (module 93d4d05b): attempt2 was a HEALTHY AP WITH MSG1 POSTED+COMPLETED (A33
PASS-STEP: eapol_posts=4 eapol_tx=4 msg1=4 ap_ready=1 recovered=1 client_eapol_rx=1) but A69
eapol_to_client=0; the fix37 decider read `data-tx ord: pub_before=0 trig=0 trig_after_pub=0
val_at_trig=0x00 cls_at_trig=0x00` and there was **no `direct-eapol` row** in the capture.
`data-tx eapol: posts=4 tx=4 msg1=4` shows the msg1 posts were made by the **fix22 MGMT-PATH EAPOL
carrier (`hi5622_mgmt_tx_eapol_host_sme`)**, not by the class-5 mirror path
(`hdtx_mirror_post_one`) where fix37's call site lived - so the ordering never ran.

**Fix37b:** wire the approved publish-first ordering into the carrier that actually posts msg1:
1. the ordering entry is now exported `hi5622_data_tx_ord_publish_trigger(ctx, user, seq_ctrl, site)`
   and called from BOTH carriers - site 1 = the class-5 mirror (kept), site 2 = the **mgmt-path EAPOL
   carrier** in `hi5622_mgmt_tx_eapol_host_sme()` after a committed msg1 post;
2. **carrier-wiring counters:** `ord_seen` (helper entries), `ord_seen_mirror`, `ord_seen_mgmt`
   prove which carrier(s) ran; exposed in the `data-tx ord` line;
3. **dedupe by (user, seq_ctrl):** the mirror and mgmt carriers can post the same committed MPDU
   (same 802.11 seq_ctrl); the ordering runs ONCE per frame - the second call is skipped
   (`ord_dedup`) so the g0 id 0x22 trigger count stays bounded;
4. each ordering run is still the same bounded sequence: ONE cfg-0x322 per-TID0 validity re-post
   (existing H2D family), one read-only val/cls sample, ONE g0 id 0x22 trigger; committed-safe A115;
   no new firmware/register writes; EAPOL body/wire copy untouched (A27 fill, host-SME gate,
   body-sanity guard unchanged).  Everything else from fix21-37 unchanged, params 111.

## 1. Exact changed line format (emitted FIRST)

    data-tx ord: pub_before=%u trig=%u trig_after_pub=%u val_at_trig=0x%02x cls_at_trig=0x%02x
                 seen=%u seen_m=%u seen_g=%u dedup=%u

(`seen_m` = entries from the class-5 mirror carrier, `seen_g` = entries from the mgmt-path carrier;
`seen = seen_m + seen_g`; `dedup` = duplicate (user,seq_ctrl) skips.)

## 2. Expected first-fire reads (round431)

1. `data-tx ord: ... seen_g>=1` (the mgmt-path carrier ran the ordering) and `seen_m` either 0 or,
   if the class-5 mirror also posted, `dedup>=1` with `trig` bounded (one trigger per committed frame,
   not two).
2. `pub_before>=1 trig>=1 trig_after_pub>=1 val_at_trig=0x01 cls_at_trig>=0x01` in the msg1 window;
   gate2 `val=0x01 cls>=0x01`; schedlast scheduler progress within the window (`diff!=0`).
3. **A69 `eapol_to_client>=1`** with a 153-B FromDS EAPOL -> client **EAPOL-Key msg 1/4** + msg2 ->
   hostapd **msg 3/4** -> **PTKINITDONE / AP-STA-CONNECTED**, **AUTHORIZED found=1**, client
   **CTRL-EVENT-CONNECTED**, then A69 protected mgmt.
4. Discrimination: `seen_g=0` with msg1 posts>0 => the mgmt carrier call site was not reached (wiring
   regression); `dedup>0 trig>1` => dedupe key issue; `pub_before=0` => 0x322 re-post refused (H2D
   gate); val/cls live but no scheduler progress => HAL tally input still incomplete (option B direct
   (user,tid) id 0x22 variant when CA 0x1A8478==1 is the decoded next lever); scheduler progress but
   no air => MAC class-ring consumer (A112 family).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   bc183842f2ff49c3329bbee4c72b43363c518d53614154b69a5168db53d67799 2311956 B
  deploy   80586f78a0e396dde36a15b85cd9d533957551fd5bbe77d293e94c049b272999  720636 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix37b/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 89/89 (new fix37b guard + adjusted fix37 guard), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 169,576 B, 4061 lines, 99 hunks, 20 files, +3110/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix37b/.

## 4. Pins

new module  bc183842f2ff49c3329bbee4c72b43363c518d53614154b69a5168db53d67799 2311956 B 111 params
new deploy  80586f78a0e396dde36a15b85cd9d533957551fd5bbe77d293e94c049b272999  720636 B
patch 0088  59738fa8ff408db7b38f3b5a157dc6d14c4b554d34eb0277eead1b6682f04b82 169576 B
            4061 lines 99 hunks 20 files +3110/-119
KAT full 28/28 exit 0 (A68 89/89; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A38-tx-pump-decode; A101/A102/A103; A110/A111/A112
read-only deciders; fix35 decode memo build/audit/a118fix35-decode.md sha c5684fd2; round429 fix36c
CASE-2 fire evidence; round430 fix37 wrong-carrier smoke; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
