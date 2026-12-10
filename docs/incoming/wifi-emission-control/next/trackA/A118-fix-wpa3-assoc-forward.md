# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round459/fix61; module 5c6aae73)

STATUS: host-only driver change (NO firmware/device/box contact; fix61 = round458 audit-B1 fix on the
CLS5_LANE carrier lane: re-entry guard + sticky lane tag).  Base tree = A118 (module 6de1b06c...).
Current module **5c6aae73...** (2,347,804 B, **params 119**); strip-debug deploy **1377d1bb...**
(734,652 B).  NO new params (119 unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**e18e8fa0...**, 231,025 B / 5428 lines / 106 hunks / 20 files, +4411/-122).

## 0. Round458 audit B1 evidence and this fix

With CLS5_LANE=1, hi5622_data_tx_cls5_repost() called hi5622_mgmt_tx_eapol_host_sme(ctx, mpdu, len,
0u); that function after its committed post calls hi5622_data_tx_cls5_repost(ctx, mpdu, len) (fix44
hook) whenever CLS5_MGMT_CLASS=1 - so the lane path called the mgmt carrier again.  No lane-active
guard existed (hi5622_cls5_lane is only the module param); each new committed msg1 re-entered the
lane => recursion/re-posts beyond the announced ONE bounded additional frame (violating A115/no-loops).
Also hh_lane was the last-sample tag (reset to 0 by normal mirror posts), so ln=1 was not sticky.

**Fix61:**
1. **Re-entry guard:** new file-scope `static bool hdtx_cls5_lane_active`, set TRUE only around the
   lane's carrier call and cleared immediately after; the public L3' entry now starts with
   `if (hdtx_cls5_lane_active) return 0;` so the nested entry from the carrier's own fix44 post-commit
   hook returns immediately.  Result: **exactly ONE bounded additional carrier frame per committed
   msg1, no recursion, no loops** (documented choice: guard at the public entry - simplest safe
   combination; the fix44 hook remains untouched for non-lane paths).
2. **Sticky lane tag for the fire verdict:** new `hh_lane_sticky` set to 1 whenever a lane sample
   occurs; cls5h keeps `ln=%u` (last-sample lane) and now also prints **`hls=%u`** (sticky lane-used
   tag) at the end of the line, so a later normal mirror post cannot hide that lane 1 ran.
3. Bounds unchanged: one bounded additional frame per committed msg1, existing fix37c carrier function
   only, committed-safe A115 additional bounded transmission, no new register addresses/writes/loops.
   Defaults 0 (CLS5_LANE=0 or CLS5_MGMT_CLASS=0) remain byte-identical to fix59 (KAT clause).

## 1. Expected first-fire reads (round459)

Fuel: CLS5_MGMT_CLASS=1 WEDGE_RECOVER=1 (+WEDGE_WHEN=1) **CLS5_LANE=1**:
* `cls5_lane_posts/ok = 1 per committed msg1` with NO recursion (guarded) - the counters in the mgmt
  summary / cls5h context;
* cls5h `ln=1` and sticky **`hls=1`** (lane tag survives later mirror posts); posted fc/ctl on cls5h;
* then **A69 eapol_to_client>=1** + hostapd **RSN Message 1/4** => the carrier lane emits (round437
  radiation path) -> client msg1/msg2 -> hostapd msg3 -> 4-way (AUTHORIZED/CONNECTED);
* if no air: `cls5q`/`cls5qd` show which firmware route the carrier frame takes (both lanes now
  instrumented); the carrier frame itself is wire-verified by the earlier rounds (round443 mgmt_del
  ctl evidence).
* **Defaults 0:** byte-identical to fix59 (`ln=0 hls=0`, mirror lane, no new behavior).

## 2. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=119;
  module 5c6aae7340bac6341601fed859eba56c62b92ee2064a55e354112d0b72571cd0 2347804 B,
  deploy 1377d1bb1aac1b4623fba82268352290f3238715b324b7474872f8868ec86754 734652 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix61/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 116/116 (new fix61 guard: re-entry guard/no-recursion/one-additional-frame + sticky tag),
  A60 PASS, A56 24/24; harness 55/55.
* Patch 0088: 231,025 B, 5428 lines, 106 hunks, 20 files, +4411/-122; fwd/rev identical
  (build/audit/a118fix61/).

## 3. Pins

new module  5c6aae7340bac6341601fed859eba56c62b92ee2064a55e354112d0b72571cd0 2347804 B 119 params
new deploy  1377d1bb1aac1b4623fba82268352290f3238715b324b7474872f8868ec86754  734652 B
patch 0088  e18e8fa07a0a240abf063b0586abd4169af659f48c60a8162afa3c71880e3ab0 231025 B
            5428 lines 106 hunks 20 files +4411/-122
KAT full 28/28 exit 0 (A68 116/116; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27 sections 3.1-3.6 [V]; A28; A29; A59/A60; fix56 memo sha 4945c090;
fix58 memo sha 3d85b810; D256/D258/D259/D261/D264/D267/D270 approvals; firmware F1b sha bac39a19; box
hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
