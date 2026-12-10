# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round446/fix46; module de211819)

STATUS: host-only driver change (NO firmware/device/box contact; fix46 = NEW default-OFF param
WEDGE_RECOVER gating the fix43-memo L2 ONE-SHOT cfg 0x0516 wedge recovery; owner approval D259).
Base tree = A118 (module 6de1b06c...).  Current module **de211819...** (2,330,812 B, **params 114**);
strip-debug deploy **4aa28b2c...** (728,524 B).  params 114 = 113 + WEDGE_RECOVER (default 0).
ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **871e2abc...**, 201,428 B / 4798 lines / 102 hunks /
20 files, +3810/-121).

## 0. Round445 L3' success evidence and the A112 wedge signature

Round445 (fix45, CLS5_MGMT_CLASS=1): the L3' class-5 direct re-post WORKS EXACTLY AS DESIGNED -
mgmt_del cls5_rp=3/3/0/0 (3 committed msg1 posts -> 3 re-post attempts, 3 ok, 0 dedup, 0 fail),
ap_posts=3 ap_applied=3, one outer mgmt post + one class-5 direct re-post per msg1, A33
eapol_posts=3 eapol_tx=3 msg1=3 ap_ready=1 recovered=1 client_eapol_rx=1.  BUT A69 eapol_to_client=0
(no EAPOL on air) and the ring diagnostic shows the A112 wedge signature: cls5 node=0x0101cf48 cand=1
dec=1 st=0x71 f28=0x01c87bfe f2c=0x01c78f89 cons=1 prod=3 db=3 sts=3 **dfd=2** cc=3839 e4=4 cls=0x00
len=0 fl=0x02 qual=0 n=13 np=8 nl=5; cls5d w00=0x0015d7fc w04=0x0101d068 rw=0 ran/rh/rt=0x0015d860
r0=0 (class-5 ring walk finds NO class-5 node; dfd==2 = the per-AC 2-node in-flight cap / A112 wedge).

## 1. Fix46 - L2 one-shot wedge recovery (NEW param, DEFAULT OFF)

* **NEW module param `WEDGE_RECOVER`** (uint 0644, default **0**; params 114).  When enabled and the
  read-only cls5 sample shows the A112 signature (**g2_dfd==2 && d5_rw==0**) after a committed msg1
  + the L3' class-5 re-post, the driver performs **ONE** bounded recovery action using the EXISTING
  cfg 0x0516 family (`h2d_build_cfg_0516` - the previously audited A115/A112 mechanism; no new
  register addresses or writes beyond that family).
* **Bounds:** at most ONE attempt per boot (l2_done one-shot latch, never loops); only after the
  classifier evidence; committed-safe per A115 (never retry a committed frame); the normal post paths
  are unaffected; default 0 is byte-identical to fix45 (KAT clause).
* **Deciders** on the cls5p line:

    data-tx cls5p: ... wedge=%u/%u/%u/%u dfdb=%u dfda=%u

  wedge = armed / ran / ok / fail (armed = the classifier saw dfd==2 && rw==0; ran = one-shot started;
  ok = cfg 0x0516 posted/committed; fail = build/post refused), dfdb/dfda = per-AC dfd before/after
  the recovery (read-only, one bounded read each).

## 2. Expected first-fire reads (round446)

* **WEDGE_RECOVER=1:** cls5p wedge armed>=1 ran=1 ok=1 fail=0 on the wedge boot with dfdb=2 and
  dfda<=1 (the in-flight cap drained/reset), then either **A69 eapol_to_client>=1** (153-B FromDS
  EAPOL -> client msg1/msg2 -> hostapd msg3 -> PTKINITDONE/AP-STA-CONNECTED / AUTHORIZED found=1 /
  client CTRL-EVENT-CONNECTED) or a new ring diagnostic (cls5/cls5d after the recovery) showing the
  class-5 ring still empty - in which case the L3'/class-5 submit path needs a firmware-side decode
  (A112-4 proposal).
* **WEDGE_RECOVER=0:** byte-identical to fix45; wedge=0/0/0/0 dfdb=0 dfda=0; cls5_rp semantics
  unchanged (1/1/0/0 per committed msg1 with CLS5_MGMT_CLASS=1).
* Keep fix43/fix45 diagnostics (mgmt_del ctl actual submitted mgmt wire, cls5_rp, cls5d rw).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=114,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   de21181943e6c3fa35ab111e1207ce3f247c5bda9728deaf34e61e354fc45127 2330812 B
  deploy   4aa28b2ce91bc6825214df15a589b03bcbd842eae693c4760c75f67b877fecbf  728524 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix46/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 103/103 (new fix46 guard: default-off + latch + signature gate + 0x0516 family),
  A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 201,428 B, 4798 lines, 102 hunks, 20 files, +3810/-121; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix46/.
* build.sh EXPECT_PARAMS updated 113 -> 114 (A118-fix46 WEDGE_RECOVER; comment records the reason).

## 4. Pins

new module  de21181943e6c3fa35ab111e1207ce3f247c5bda9728deaf34e61e354fc45127 2330812 B 114 params
new deploy  4aa28b2ce91bc6825214df15a589b03bcbd842eae693c4760c75f67b877fecbf  728524 B
patch 0088  871e2abc0c953057fc50468b5193ca37d383bc070c18956fd72111447b45d8c9 201428 B
            4798 lines 102 hunks 20 files +3810/-121
KAT full 28/28 exit 0 (A68 103/103; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path; A115 wedge-recovery
(0x0516 family); fix43 memo sha ab0b2808; fix35 memo c5684fd2; fix38 memo dccd8830; D256/D258/D259
owner approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
