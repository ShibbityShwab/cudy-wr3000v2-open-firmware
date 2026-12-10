# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round462/fix64; module e5acef09)

STATUS: host-only driver change (NO firmware/device/box contact; fix64 = round461 fire D279 fix on
the R1 re-arm eligibility gating).  Base tree = A118 (module 6de1b06c...).  Current module
**e5acef09...** (2,349,540 B, **params 120**); strip-debug deploy **cc967b78...** (735,568 B).  NO new
params (120 unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **60c5441a...**, 235,124 B /
5509 lines / 107 hunks / 20 files, +4485/-122).

## 0. Round461 fire D279 evidence and this fix

MGMT_REARM=1 fire (module f26a53fd) was a HEALTHY msg1 boot (A33 eapol_posts=4 eapol_tx=4 msg1=4
ap_ready=1; mgmt_del seen=17 ok=17 auth=2 filt=0x3c15 fv=1) but rearm=1/0/1/1: the single attempt ran
BEFORE the AP start cached the filter bitmap (filter_last_bitmap=0 -> fail, done=1, no post).  On a
genuine no-auth boot (fv=0/filt=0) this would consume the one-shot latch before the intended post and
the re-arm would never fire.  The healthy fv=1 early-out itself was fine.

**Fix64 - eligibility gating:** hi5622_mgmt_rearm_try() now returns BEFORE touching the latch or the
attempt counters unless the re-arm is eligible:

    if (!hi5622_mgmt_rearm || mgmt_state.rearm_done)
            return;
    /* A118-fix64 (D279): ELIGIBILITY GATE - only AFTER the AP start sequence
     * completed AND the mgmt filter bitmap is cached. */
    if (!hi5622_data_tx_ap_ready || !mgmt_state.filter_last_bitmap)
            return;
    if (mgmt_state.filter_valid && mgmt_state.filter_last_bitmap)
            return;          /* healthy early-out, kept after the gate */
    mgmt_state.rearm_done = 1u;    /* latch only when a real decision is possible */
    ...

* AP-start-completed signal = `hi5622_data_tx_ap_ready` (the existing driver AP-start flag); cached
  bitmap = `filter_last_bitmap != 0`.  A status read before either is true leaves
  **rearm=0/0/0/0 and does not consume the latch** (documented: if the boot never caches a bitmap the
  re-arm stays 0/0/0/0 - R2/R3 are the fallbacks).
* Healthy fv=1 early-out kept AFTER the gate; one-shot latch/counters unchanged after it; post path
  unchanged (existing per-VAP config: himg_build_mgmt_filter + g0 id1 key 0x02EA frame post, last
  cached bitmap).
* Bounds unchanged: one bounded action per boot, existing config/frame-post path only, committed-safe
  A115 additional bounded transmission, no loops/new register addresses; defaults 0 byte-identical
  (KAT).

## 1. Expected first-fire reads (round462)

* **MGMT_REARM=1 on a NO-AUTH boot class:** once the AP start has cached the bitmap, the post-AP-start
  status read yields **`rearm=1/1/0/1`** + dmesg **RE-ARMED** (the post actually executed);
  post-re-arm `fv`/`filt` visible on the next status read; if delivery recovers ->
  **auth_to_client>=1** and the boot becomes a msg1 boot (A33 `msg1>=1`) -> WPA3 lane proceeds; if
  auth stays 0 => R1 insufficient -> R2/R3 or A27 TX-state reads next.
* **Healthy fv=1 boot:** `rearm=0/0/0/0` (early-out after the gate, no frames).
* **Boot that never caches a bitmap:** `rearm=0/0/0/0`, latch untouched (R2/R3 fallback documented).
* **Default 0:** byte-identical to fix61/fix62/fix63 - `rearm=0/0/0/0`, no frame.

## 2. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=120;
  module e5acef094c74aec8058b27a1a8c932b81a74ca0290e6f654887c6d7389f3714d 2349540 B,
  deploy cc967b7837ef4a7381d6ef4e1357d1ecc7da81d181942fe93cc7dbf29d27f687 735568 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix64/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 119/119 (new fix64 guard: eligibility gating / no latch before AP start cache / single-shot /
  inertness), A60 PASS, A56 24/24; harness 55/55.
* Patch 0088: 235,124 B, 5509 lines, 107 hunks, 20 files, +4485/-122; fwd/rev identical
  (build/audit/a118fix64/).

## 3. Pins

new module  e5acef094c74aec8058b27a1a8c932b81a74ca0290e6f654887c6d7389f3714d 2349540 B 120 params
new deploy  cc967b7837ef4a7381d6ef4e1357d1ecc7da81d181942fe93cc7dbf29d27f687  735568 B
patch 0088  60c5441aa11f3c577c82d83867c634270e77329bab533090aa645d0fac3f353a 235124 B
            5509 lines 107 hunks 20 files +4485/-122
KAT full 28/28 exit 0 (A68 119/119; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; fix42 mgmt-delivery classifier; A27 sections 3.1-3.6 [V]; D256/D258/D259/
D261/D264/D267/D270 approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b;
hostapd 2026.08.07~831364bf.
