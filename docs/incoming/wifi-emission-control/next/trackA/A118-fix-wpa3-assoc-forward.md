# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round447/fix47; module 4fd42d58)

STATUS: host-only driver change (NO firmware/device/box contact; fix47 = audit-B1 fix on the fix46
L3'/L2 bounded experiment; owner approvals D258/D259(/D260) apply).  Base tree = A118 (module
6de1b06c...).  Current module **4fd42d58...** (2,331,100 B, **params 114**); strip-debug deploy
**3e4648cc...** (728,620 B).  NO new params (114 unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch
0088 (sha **7bf51ff7...**, 203,035 B / 4835 lines / 103 hunks / 20 files, +3839/-122).

## 0. Round446 audit B1 evidence and this fix

a51-verify round446: hi5622_data_tx_cls5_repost() calls hdtx_mirror_post_one() for the SAME MPDU
while the OUTER hdtx_mirror_post_one() is already in progress; the outer call latched the MPDU hash in
hdtx_mirror_dedup_check() at its entry, so the inner L3' call hit the same hash/len within the 40 ms
window and returned BEFORE the class-5 post.  cls5_rp incremented (ok counted the attempt) but no
class-5 frame was re-posted, no fresh cls5/cls5d sample was taken, and the L2 signature check
(g2_dfd==2 && d5_rw==0) ran on the outer/stale sample - so the one-shot 0x0516 recovery could fire
without the required L3' re-post.  The fix45 hdtx_cls5_repost_active guard only stopped mgmt re-entry;
it did not bypass the mirror dedup.

**Fix47:**
1. **Scoped dedup bypass:** new file-scope bool `hdtx_repost_bypass_dedup`, set TRUE only around the
   inner L3' post and cleared immediately after.  The normal mirror dedup check in
   hdtx_mirror_post_one() is now `if (!hdtx_repost_bypass_dedup && hdtx_mirror_dedup_check(...))`, so
   the deliberate re-post reaches the class-5 direct post path while dedup stays active for ALL normal
   posts (no latch is recorded for the bypassed re-post).
2. **Post-re-post sample ordering:** after the inner post returns, the driver refreshes the read-only
   samples (`hdtx_gate2_sample(d); hdtx_cls5_sample(ctx, d, NULL, 0u);`) and ONLY THEN evaluates the
   L2 signature, so g2_dfd/d5_rw describe the state after the actual class-5 re-post.
3. **Honest cls5_rp semantics:** ok is counted only if `post_ok` advanced and `dup` did not; otherwise
   `cls5_rp_fail++`.  attempts = every L3' attempt; ok = attempts that reached the class-5 post path.
4. The L2 one-shot recovery is unchanged (l2_done latch, only after the refreshed signature, existing
   0x0516 family, committed-safe A115).  Defaults 0 (CLS5_MGMT_CLASS=0 and/or WEDGE_RECOVER=0) stay
   byte-identical to fix46 (KAT clause).

## 1. Changed code / lines

* new `static bool hdtx_repost_bypass_dedup;` (next to hdtx_cls5_repost_active);
* post_one dedup gate: `if (!hdtx_repost_bypass_dedup && hdtx_mirror_dedup_check(...))`;
* cls5_repost(): set/clear the bypass around hdtx_mirror_post_one(); capture post_ok/dup before/after;
  count cls5_rp_ok only on a real post (post_ok advanced, dup unchanged), else cls5_rp_fail; refresh
  `hdtx_gate2_sample(d)` + `hdtx_cls5_sample(ctx, d, NULL, 0u)` after the re-post; then the L2
  signature check + one-shot recovery.
* Deciders unchanged in format: mgmt_del `... cls5_rp=%u/%u/%u/%u`; cls5p `... wedge=%u/%u/%u/%u
  dfdb=%u dfda=%u`.  With the bypass, cls5_rp=attempts/ok=attempts/0/0 is expected when the re-post
  actually reaches the class-5 path; a fail>0 now means the inner post was refused/early-returned.

## 2. Expected first-fire reads (round447)

* **CLS5_MGMT_CLASS=1 + WEDGE_RECOVER=1:** mgmt_del cls5_rp = attempts/attempts/0/0 (honest ok) with
  the class-5 post actually running, a FRESH cls5/cls5d sample after the re-post, then wedge
  ran>=1 ok>=1 with dfdb=2 -> dfda<=1, then either **A69 eapol_to_client>=1** (153-B FromDS EAPOL ->
  client msg1/msg2 -> hostapd msg3 -> PTKINITDONE/AP-STA-CONNECTED / AUTHORIZED found=1 / client
  CTRL-EVENT-CONNECTED) or a new ring diagnostic (cls5/cls5d after the recovery).
* **Defaults 0:** byte-identical to fix46 - cls5_rp=0/0/0/0, wedge=0/0/0/0, dfdb=0 dfda=0, no new
  frames.
* Keep fix43/fix45/fix46 diagnostics (mgmt_del ctl actual submitted mgmt wire, cls5p posts/applied,
  cls5 rw/ring words).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=114,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   4fd42d58d897dfc91ef1950cd91aa273e47cd02ecbb42c39fb13641adb8cff6e 2331100 B
  deploy   3e4648cccb16d4f75c92c7133f1f19e7d7f0e76a56211acc02eb6b23e3ca5d48  728620 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix47/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 104/104 (new fix47 guard: scoped dedup bypass + post-repost sampling +
  inertness), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 203,035 B, 4835 lines, 103 hunks, 20 files, +3839/-122; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix47/.

## 4. Pins

new module  4fd42d58d897dfc91ef1950cd91aa273e47cd02ecbb42c39fb13641adb8cff6e 2331100 B 114 params
new deploy  3e4648cccb16d4f75c92c7133f1f19e7d7f0e76a56211acc02eb6b23e3ca5d48  728620 B
patch 0088  7bf51ff79f9e772fe9452cf2d3d5bf8a21e694889586d6a93430798d51e41c97 203035 B
            4835 lines 103 hunks 20 files +3839/-122
KAT full 28/28 exit 0 (A68 104/104; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path; A115 wedge-recovery (0x0516
family); fix43 memo sha ab0b2808; fix35 memo c5684fd2; fix38 memo dccd8830; D256/D258/D259(/D260)
owner approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
