# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round461/fix63; module f26a53fd)

STATUS: host-only driver change (NO firmware/device/box contact; fix63 = round460 audit-B1 fix on the
R1 re-arm path reachability).  Base tree = A118 (module 6de1b06c...).  Current module **f26a53fd...**
(2,349,460 B, **params 120**); strip-debug deploy **a8cc536b...** (735,544 B).  NO new params (120
unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **871afbf0...**, 234,736 B / 5503 lines /
107 hunks / 20 files, +4479/-122).

## 0. Round460 audit B1 evidence and this fix

hi5622_mgmt_rearm_try() had: (1) healthy early-out `if (filter_valid && filter_last_bitmap) return;`,
then (2) `rearm_done=1; rearm_attempts++;`, then (3) the post condition
`!ctx || !hi5622_mgmt_filter || !filter_valid || !filter_last_bitmap -> fail`.  The intended trigger is
**fv=0/filt=0**, which makes filter_valid FALSE - so the intended boot took the FAIL branch without
posting; a boot with filter_valid && bitmap had already returned at step 1.  The only state that could
reach the post was exactly the state excluded by the early-out => **the re-arm could NEVER post**
(decider could only read 1/0/1/1).

**Fix63:** the post condition now requires only a usable cached bitmap:

    if (!ctx || !hi5622_mgmt_filter || !mgmt_state.filter_last_bitmap) { rearm_fail++; return; }

* the healthy early-out (`filter_valid && filter_last_bitmap`) is kept;
* the one-shot `rearm_done` latch and attempt counters are kept;
* an fv=0/filt=0 boot now reaches the actual post (existing per-VAP config path:
  `himg_build_mgmt_filter()` + `hi5622_frame_post(..., "mgmt_rearm_filter", ...)`, g0 id1 key 0x02EA,
  last cached bitmap) and the dmesg RE-ARMED line fires on success;
* decider `rearm=%u/%u/%u/%u` (attempts/ok/fail/done) now reflects reality: an invalid-state boot with
  a cached bitmap reads **1/1/0/1**; with no cached bitmap it reads 1/0/1/1 (nothing usable - then R2/R3
  or a different cache source is the next option);
* bounds unchanged: ONE bounded action per boot, existing config/frame-post path only, committed-safe
  A115 additional bounded transmission, no loops/new register addresses; defaults 0 byte-identical to
  fix61/fix62 (KAT).

## 1. Expected first-fire reads (round461)

* **MGMT_REARM=1 on a NO-AUTH boot class:** mgmt_del `rearm=1/1/0/1` + dmesg `RE-ARMED` (the post
  actually executed) with the cached bitmap; post-re-arm `fv`/`filt` visible on the next status read;
  if delivery recovers: auth frames arrive -> `auth_to_client>=1` -> the boot becomes a msg1 boot
  (A33 `msg1>=1`) -> WPA3 lane can proceed (carrier lane if enabled); if auth stays 0 after the
  re-arm => **R1 insufficient** -> R2 (per-VAP config when fv=0 && id13>0) / R3 (H2D liveness kick) /
  A27 TX-state reads next.
* **Healthy fv=1 boot:** `rearm=0/0/0/0` (healthy early-out, no frames).
* **Default 0:** byte-identical to fix61/fix62 - no call effect, `rearm=0/0/0/0`.

## 2. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=120;
  module f26a53fde40d7b1d899427ac6afab839e8999c68e1e83a05b38cffcbd7d8915e 2349460 B,
  deploy a8cc536b248cc5c8c6d630cd67dfb8da009ac84990b38a43e2c4d97c2bc4522c 735544 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix63/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 118/118 (new fix63 guard: reachability of the post on the invalid-state path + early-out +
  one-shot latch), A60 PASS, A56 24/24; harness 55/55.
* Patch 0088: 234,736 B, 5503 lines, 107 hunks, 20 files, +4479/-122; fwd/rev identical
  (build/audit/a118fix63/).

## 3. Pins

new module  f26a53fde40d7b1d899427ac6afab839e8999c68e1e83a05b38cffcbd7d8915e 2349460 B 120 params
new deploy  a8cc536b248cc5c8c6d630cd67dfb8da009ac84990b38a43e2c4d97c2bc4522c  735544 B
patch 0088  871afbf0d17253bd21478e07e25092c4ceeea717a6ee0944e9b3d1264cee67e9 234736 B
            5503 lines 107 hunks 20 files +4479/-122
KAT full 28/28 exit 0 (A68 118/118; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; fix42 mgmt-delivery classifier; A27 sections 3.1-3.6 [V]; D256/D258/D259/
D261/D264/D267/D270 approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b;
hostapd 2026.08.07~831364bf.
