# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round460/fix62; module 50b52f82)

STATUS: host-only driver change (NO firmware/device/box contact; fix62 = R1 bounded one-shot mgmt
filter re-arm behind NEW default-0 param MGMT_REARM).  Base tree = A118 (module 6de1b06c...).  Current
module **50b52f82...** (2,348,832 B, **params 120**); strip-debug deploy **fb0cd93c...** (735,040 B).
params 120 = 119 + MGMT_REARM (default 0).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**6bfae7cd...**, 234,424 B / 5499 lines / 107 hunks / 20 files, +4475/-122).

## 0. Original 0x0B delivery defect and the R1/R2/R3 designs

Original mission defect: intermittent firmware->host UNICAST mgmt auth (subtype 0x0B) delivery.
Healthy msg1 boots: mgmt_del seen=17 ok=17 drop=0 auth=2-5 filt=0x3c15 fv=1; no-auth boots: the same
17 mgmt frames delivered but ZERO auth frames reach the host (auth_to_client=0 vs auth_from_client=15)
=> SAE auth never starts and hostapd never posts msg1.  Audited re-arm designs (fix42 work):
* **R1** = re-post the RX mgmt filter when the classifier reads fv=0/filt=0 (re-apply the per-VAP RX
  mgmt filter word once after AP start);
* **R2** = re-post per-VAP config when fv=0 && id13>0;
* **R3** = H2D liveness kick once after AP start.
Choice for this round: **R1 alone** (simplest safe action through the EXISTING per-VAP config path,
single-shot, no new registers); R2/R3 remain documented alternatives if the fire shows R1 insufficient.

## 1. Fix62 - MGMT_REARM R1 (NEW param, DEFAULT 0)

* **NEW module param `MGMT_REARM`** (uint 0644, default **0**; params 120).
* When `MGMT_REARM=1` and the mgmt_del classifier state reads **fv=0/filt=0** on a mgmt status read
  (bounded, after the AP start sequence), the driver re-applies ONCE the RX mgmt filter config through
  the SAME per-VAP config write path the AP start uses: `himg_build_mgmt_filter()` +
  `hi5622_frame_post(..., "mgmt_rearm_filter", ...)` with the last cached bitmap (g0 id1 key 0x02EA).
* **One bounded action per boot total:** `rearm_done` one-shot latch is set on the first qualifying
  read regardless of outcome; no loops; no new register addresses; committed-safe A115 additional
  bounded transmission.  When no cached bitmap exists (filter never programmed) the attempt is counted
  as fail and never retried.
* **Decider:** the mgmt_del first line gains
  **`rearm=%u/%u/%u/%u`** = attempts/ok/fail/done; the pre-existing `filt`/`fv` fields show the cached
  filter state before the re-arm, and the dmesg line `mgmt RX filter RE-ARMED once (...)` records the
  bitmap/attempts/ok/fail.  (Post-re-arm device state is read back through the existing mgmt_del
  filt/fv fields on the next status read.)
* **Defaults 0 are byte-identical to fix61** (no call effect, no frames; KAT clause).

## 2. Expected first-fire reads (round460)

* **MGMT_REARM=1 on a NO-AUTH boot class:** mgmt_del `rearm=1/<0|1>/<0|1>/1` (one attempt, latch set)
  and the dmesg RE-ARMED line; if the re-arm fixes delivery, later mgmt_del shows auth frames arriving,
  **auth_to_client>=1**, and the boot becomes a msg1 boot (A33 `msg1>=1`) -> the WPA3 lane can proceed
  (A69 eapol_to_client/msg1/msg2 -> 4-way on the carrier lane if also enabled);
  if auth still 0 after re-arm, R1 alone is insufficient -> next options: R2 (per-VAP config re-post
  when fv=0 && id13>0) or R3 (H2D liveness kick once), or the A27 TX-path state reads;
* **MGMT_REARM=0 (default):** byte-identical to fix61 - `rearm=0/0/0/0`, no additional frame.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=120;
  module 50b52f820f0abe69e0d070972cb761c6992ee5b99e0ae9d1f83ff0e084c8729c 2348832 B,
  deploy fb0cd93c500d7bd23d99bfd9c394a7aab3d5d9cd4f853f984880dc585470aca6 735040 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix62/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 117/117 (new fix62 guard: re-arm scoping/single-shot/inertness), A60 PASS, A56 24/24;
  harness 55/55.
* Patch 0088: 234,424 B, 5499 lines, 107 hunks, 20 files, +4475/-122; fwd/rev identical
  (build/audit/a118fix62/).
* build.sh EXPECT_PARAMS updated 119 -> 120 (A118-fix62 MGMT_REARM; comment records the reason).

## 4. Pins

new module  50b52f820f0abe69e0d070972cb761c6992ee5b99e0ae9d1f83ff0e084c8729c 2348832 B 120 params
new deploy  fb0cd93c500d7bd23d99bfd9c394a7aab3d5d9cd4f853f984880dc585470aca6  735040 B
patch 0088  6bfae7cd5ab96d5ae8c9b3649d7b63d8d93a919c1fc7c1e96dc76492894b0feb 234424 B
            5499 lines 107 hunks 20 files +4475/-122
KAT full 28/28 exit 0 (A68 117/117; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; fix42 mgmt-delivery classifier line; A27 sections 3.1-3.6 [V] (TX-path
stops); D256/D258/D259/D261/D264/D267/D270 approvals; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
