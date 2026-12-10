# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round452/fix52; module b43d6265)

STATUS: host-only driver change (NO firmware/device/box contact; fix52 = bounded V2 class-selector
test behind NEW default-OFF param CLS5_CTL7; owner approval D264).  Base tree = A118 (module
6de1b06c...).  Current module **b43d6265...** (2,337,864 B, **params 116**); strip-debug deploy
**bcb4c771...** (731,448 B).  params 116 = 115 + CLS5_CTL7 (default 0).  ap_mlme=0/1 + WPA2
unchanged.  Patch 0088 (sha **10b2a556...**, 214,784 B / 5071 lines / 103 hunks / 20 files,
+4075/-122).

## 0. Round451 evidence (fix51 fire)

* cls5h captured the actual re-post frames: n=10 len=213 w4=0x000600d5 w8=0x5a5a0000 ctl=01/00/00
  cookie=0x90 user=0x0fff f=0x08/0x02 rc=0 c=1 - same g0-id6 family/layout as normal mirror posts;
* cls5q: n=4 pok=4 ev=12/12, ctlpre==ctlpost, db=0x2/0x2 sts=0x2/0x2, an/ant=0x0015d860 - still no
  class-5 chain entry; wedge 1/1/1/0 dfdb=2 dfda=0 wh=1 dfde=2 (pre-drain worked).

=> hypothesis 1 stands: the mirror re-post never enters the firmware class-5 submit; the next cheap
bounded test is V2 (host-stamp the class-selector byte the fallback normally writes).

## 1. Fix52 - V2 bounded ctl[7]=0x50 stamp (NEW param, DEFAULT 0)

* **NEW module param `CLS5_CTL7`** (uint 0644, default **0**; params 116).
* When `CLS5_CTL7=1` **AND** the L3' experiment is enabled (`CLS5_MGMT_CLASS=1`), the deliberate L3'
  class-5 mirror re-post host-stamps **ctl[7]=0x50** (the value the firmware CA 0x60860 fallback body
  stamps) on ITS wire only.  Scoped in hdtx_mirror_post_one by the existing
  `hdtx_cls5_repost_active` flag (only the deliberate re-post; normal mirror posts and the fix22 mgmt
  carrier keep ctl[7]=0).  New read-only accessor `hi5622_mgmt_cls5_enabled()` exposes the static
  CLS5_MGMT_CLASS state to data_tx.
* Bounds unchanged: one bounded frame per committed msg1, existing H2D g0-id6 family only,
  committed-safe A115 (an additional bounded transmission, never a retry of the committed post), no
  new register addresses/writes/loops.
* **Defaults 0 (CLS5_CTL7=0 and/or CLS5_MGMT_CLASS=0) are byte-identical to fix51** (KAT clause).
* Diagnostics: cls5h already shows the posted ctl bytes (`ctl=01/00/50` when applied); cls5q keeps the
  pre/post ring words + 0x01F3 delta; all existing deciders kept.

## 2. Expected first-fire reads (round452)

* **CLS5_MGMT_CLASS=1 + WEDGE_RECOVER=1 + WEDGE_WHEN=1 + CLS5_CTL7=1:** cls5h `ctl=01/00/50` on the
  L3' re-post frames (normal mirror posts/mgmt carrier remain 01/00/00); then either
  **cls5q pre/post ring words move and/or ev delta > 0 and/or cls5 anchor node appears (rw=1)** =>
  the class-5 submit was entered, and finally **A69 eapol_to_client>=1** (0x888e PPDU) -> client
  msg1/msg2 -> hostapd msg3 -> 4-way; or the next precise stop link (if nothing moves, the class
  selector is not the blocker and the cadence variant V1 is next).
* **Defaults 0:** byte-identical to fix51 - cls5h ctl=01/00/00, cls5q flat, ev unchanged, no new
  behavior.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=116;
  module b43d62656f83820d0a0922a8bd8a4dc30fecdd319ff9ff3dae0d3ee231fcf03d 2337864 B,
  deploy bcb4c771180524cb3ddf5299365871e781e4909031f067c58bdf17e0b6c594d4 731448 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix52/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 109/109 (new fix52 guard: V2 scoping + inertness), A60 PASS, A56 24/24; harness 55/55.
* Patch 0088: 214,784 B, 5071 lines, 103 hunks, 20 files, +4075/-122; fwd/rev identical
  (build/audit/a118fix52/).
* build.sh EXPECT_PARAMS updated 115 -> 116 (A118-fix52 CLS5_CTL7; comment records the reason).

## 4. Pins

new module  b43d62656f83820d0a0922a8bd8a4dc30fecdd319ff9ff3dae0d3ee231fcf03d 2337864 B 116 params
new deploy  bcb4c771180524cb3ddf5299365871e781e4909031f067c58bdf17e0b6c594d4  731448 B
patch 0088  10b2a5561e6d3bdc14bd03bf197d76f4c1069a5889c1d36f06e5f25369aa288c 214784 B
            5071 lines 103 hunks 20 files +4075/-122
KAT full 28/28 exit 0 (A68 109/109; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A59/A60/A112 decodes; fix43 memo sha ab0b2808; fix51 decode memo sha
df8b0a6b; D256/D258/D259/D261/D264 owner approvals; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
