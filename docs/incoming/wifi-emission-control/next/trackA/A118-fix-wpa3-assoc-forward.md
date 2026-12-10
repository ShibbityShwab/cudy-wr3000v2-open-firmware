# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round448/fix48; module 57bb9aa2)

STATUS: host-only driver change (NO firmware/device/box contact; fix48 = NEW default-OFF wedge TIMING
selector WEDGE_WHEN on top of the fix46/47 L2 one-shot recovery; owner approval D261).  Base tree =
A118 (module 6de1b06c...).  Current module **57bb9aa2...** (2,331,744 B, **params 115**); strip-debug
deploy **cda1d734...** (728,936 B).  params 115 = 114 + WEDGE_WHEN (default 0).  ap_mlme=0/1 + WPA2
unchanged.  Patch 0088 (sha **944755df...**, 204,811 B / 4864 lines / 103 hunks / 20 files,
+3868/-122).

## 0. Round447 A/B fire evidence and the pre-drain rationale

* **fire A** (CLS5_MGMT_CLASS=1, WEDGE_RECOVER=1, dfd=2 boot): mgmt_del ap_posts=5 ap_applied=5
  cls5_rp=5/5/0/0 (5 REAL class-5 re-posts) and cls5p wedge=1/1/1/0 dfdb=2 dfda=0 - the one-shot
  0x0516 recovery ran and drained dfd 2->0, BUT A69 eapol_to_client=0: the re-posts had already
  happened BEFORE the wedge drain.
* **fire B** (same flags, dfd=0 boot): cls5_rp=3/3/0/0, wedge=0/0/0/0 (signature not met, recovery
  correctly skipped), A69 eapol_to_client=0.

=> the L2 gating/one-shot semantics are verified, but the ORDERING (re-post -> recovery) may be wrong:
if the class-5 node can only be fetched/emitted when the ring is drained, the wedge must be drained
BEFORE the first msg1 re-post (or at least before the re-post window that matters).

## 1. Fix48 - WEDGE_WHEN timing selector (NEW param, DEFAULT 0)

* **NEW module param `WEDGE_WHEN`** (uint 0644, default **0**; params 115):
  - **0 (default)** = current fix46/47 ordering: recover AFTER the L3' re-post when the refreshed
    sample still shows dfd==2 && rw==0;
  - **1 = PRE-DRAIN:** when WEDGE_RECOVER=1 and the early read-only sample shows the A112 signature
    (**dfd==2**) BEFORE the first committed msg1 class-5 re-post, run the SAME existing 0x0516
    one-shot recovery BEFORE the re-post window, then proceed normally.
* **Shared one-shot latch:** the pre-drain path uses the SAME `l2_done` latch as the post-repost path,
  so at most ONE recovery attempt per boot TOTAL across both timings.  With WEDGE_WHEN=1 only the
  pre-drain timing is used; with WEDGE_WHEN=0 only the post-repost timing (fix46/47 behavior).
* Bounds unchanged: signature-gated (dfd==2), existing cfg 0x0516 family only
  (`h2d_build_cfg_0516`, A115 audited), committed-safe A115, no loops, no new register addresses.
* **Decider:** the cls5p line now exposes the timing actually used:

    data-tx cls5p: ... wedge=%u/%u/%u/%u dfdb=%u dfda=%u wh=%u

  wh = 0 (post-repost) / 1 (pre-drain); all existing deciders kept.
* **Defaults WEDGE_WHEN=0 + WEDGE_RECOVER=0 are byte-identical to fix47** (both params zero-init,
  gates scoped; KAT clause).

## 2. Expected first-fire reads (round448)

* **WEDGE_WHEN=1 + WEDGE_RECOVER=1 + CLS5_MGMT_CLASS=1:** cls5p wedge ran=1 ok=1 with dfdb=2 ->
  dfda<=1 **BEFORE the first class-5 re-post** (wh=1), then cls5_rp attempts/ok>=1 with a fresh real
  class-5 push, then either **A69 eapol_to_client>=1** (153-B FromDS EAPOL -> client msg1/msg2 ->
  hostapd msg3 -> PTKINITDONE/AP-STA-CONNECTED / AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED) or
  a new ring diagnostic (cls5/cls5d after the drain).
* **Defaults 0:** byte-identical to fix47 - wedge=0/0/0/0 dfdb=0 dfda=0 wh=0, cls5_rp=0/0/0/0, no
  new frames.
* Keep all existing diagnostics (mgmt_del ctl actual submitted mgmt wire, cls5_rp honesty, cls5/
  cls5d ring words).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=115,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   57bb9aa2ee3aab30e9786cff183108941724e1a75a7c4de0cc17159bb4ea111c 2331744 B
  deploy   cda1d734fae59d1b4081850ed9e114127246d1ff19ce6150b55a3a890df53a9f  728936 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix48/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 105/105 (new fix48 guard: pre-drain ordering + shared latch + inertness),
  A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 204,811 B, 4864 lines, 103 hunks, 20 files, +3868/-122; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix48/.
* build.sh EXPECT_PARAMS updated 114 -> 115 (A118-fix48 WEDGE_WHEN; comment records the reason).

## 4. Pins

new module  57bb9aa2ee3aab30e9786cff183108941724e1a75a7c4de0cc17159bb4ea111c 2331744 B 115 params
new deploy  cda1d734fae59d1b4081850ed9e114127246d1ff19ce6150b55a3a890df53a9f  728936 B
patch 0088  944755dff830f22a2a07e6e45270c88854d85657bece261c6976c65f461d7a35 204811 B
            4864 lines 103 hunks 20 files +3868/-122
KAT full 28/28 exit 0 (A68 105/105; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path; A115 wedge-recovery (0x0516
family); fix43 memo sha ab0b2808; fix35 memo c5684fd2; fix38 memo dccd8830; D256/D258/D259/D261
owner approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
