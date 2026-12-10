# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round432/fix37c; module 7445c437)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **7445c437...** (2,312,184 B, 111 params); strip-debug deploy
**16e5b5de...** (720,708 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **f0f72dbd...**, 170,099 B / 4074 lines / 99 hunks / 20 files, +3123/-119).

## 0. Audit B1 (dedupe-user mismatch) evidence and this amendment

a51-verify round431 B1: the fix37b dedupe key was (user, seq_ctrl), but the two carriers pass
DIFFERENT user values - the class-5 mirror site passes `d->peer_user` (the bound AID) while the
mgmt-path carrier site passes `user_id`, which the fix24 caller hard-codes as **0u** by design.  The
same committed msg1 MPDU therefore arrives once with user=AID and once with user=0 -> no dedupe,
`ord_dedup` stays 0, and one cfg-0x322 re-post + one g0 id 0x22 trigger per frame runs TWICE.

**Fix37c:** the dedupe key is now **carrier-independent**: **(seq_ctrl, frame_key)** where
`frame_key` packs the 802.11 fc bytes and the MPDU length:
`frame_key = (frame[0] << 16) | (frame[1] << 24) | len`, computed identically at both call sites
(mirror uses snap[0]/snap[1]/len from the mirrored MPDU; the mgmt carrier uses mpdu[0]/mpdu[1]/len).
The last-only dedupe (no loops, bounded) now fires on the second carrier's call, so the ordering runs
**exactly ONCE per committed MPDU** regardless of carrier/user.  Each ordering run is unchanged: ONE
cfg-0x322 per-TID0 validity re-post + one read-only val/cls sample + ONE g0 id 0x22 trigger
(committed-safe A115, existing H2D families only, no new firmware/register writes).  Everything else
(fix21-37b) unchanged, params 111.

## 1. Changed line format (emitted FIRST)

    data-tx ord: pub_before=%u trig=%u trig_after_pub=%u val_at_trig=0x%02x cls_at_trig=0x%02x
                 seen=%u seen_m=%u seen_g=%u dedup=%u

(same format as fix37b; `dedup` now counts the frame-key dedupe, so on a healthy msg1 boot with both
carriers posting the same frame the expected reading is `seen_g>=1`, `dedup>=1`, and
`pub_before/trig/trig_after_pub` counting ONE publish + ONE trigger per MPDU.)

## 2. Expected first-fire reads (round432, healthy msg1 boot)

1. `data-tx ord: ... seen_g>=1 dedup>=1 ...` - the mgmt carrier ran the ordering and the mirror
   carrier's duplicate call was deduped by the carrier-independent key (trigger count bounded: one
   0x322 re-post + one id 0x22 per committed MPDU, not two).
2. `pub_before>=1 trig>=1 trig_after_pub>=1 val_at_trig=0x01 cls_at_trig>=0x01` in the msg1 window;
   `gate2 val=0x01 cls>=0x01`; `schedlast` scheduler progress within the window (`diff!=0`).
3. **A69 `eapol_to_client>=1`** with a 153-B FromDS EAPOL -> client **EAPOL-Key msg 1/4** + msg2 ->
   hostapd **msg 3/4** -> **PTKINITDONE / AP-STA-CONNECTED**, **AUTHORIZED found=1**, client
   **CTRL-EVENT-CONNECTED**, then A69 protected mgmt.
4. Discrimination: `seen_g=0 dedup=0` with msg1 posts>0 => mgmt carrier wiring regression;
   `dedup=0` while both `seen_m` and `seen_g` increment for the same MPDU => frame-key mismatch
   (fc/len differ between carriers); `trig>1` per MPDU => still double-running; `pub_before=0` =>
   0x322 re-post refused; val/cls live but no scheduler progress => HAL tally input still incomplete
   (option B direct (user,tid) id 0x22 when CA 0x1A8478==1); scheduler progress but no air => MAC
   class-ring consumer (A112 family).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   7445c4377e222478b0ac74698e92d9abce037b57c86da244799c9aaf33488b13 2312184 B
  deploy   16e5b5dec0bb3783382797474c0a3d1be52b8f1fc1efe1bb8c1d777aa9f38c82  720708 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix37c/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 90/90 (new fix37c guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 170,099 B, 4074 lines, 99 hunks, 20 files, +3123/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix37c/.

## 4. Pins

new module  7445c4377e222478b0ac74698e92d9abce037b57c86da244799c9aaf33488b13 2312184 B 111 params
new deploy  16e5b5dec0bb3783382797474c0a3d1be52b8f1fc1efe1bb8c1d777aa9f38c82  720708 B
patch 0088  f0f72dbd9fa4b02e3c3016fde34bb7f14ee8553130ee246a9c3a80badf62012f 170099 B
            4074 lines 99 hunks 20 files +3123/-119
KAT full 28/28 exit 0 (A68 90/90; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A38-tx-pump-decode; A101/A102/A103;
A110/A111/A112 read-only deciders; fix35 decode memo build/audit/a118fix35-decode.md sha c5684fd2;
round429 fix36c CASE-2 fire evidence; round430 fix37 wrong-carrier smoke; round431 audit B1; firmware
F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
