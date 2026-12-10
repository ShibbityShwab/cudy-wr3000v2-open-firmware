# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round454/fix54; module 977252d6)

STATUS: host-only driver change (NO firmware/device/box contact; fix54 = bounded V1 CADENCE variant
behind NEW default-OFF param CLS5_RP_DELAY_MS).  Base tree = A118 (module 6de1b06c...).  Current
module **977252d6...** (2,342,936 B, **params 117**); strip-debug deploy **6001e615...** (732,688 B).
params 117 = 116 + CLS5_RP_DELAY_MS (default 0).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**287272a3...**, 221,010 B / 5224 lines / 106 hunks / 20 files, +4207/-122).

## 0. Round453 V2-2 evidence (stamp confirmed, chain still flat)

* fix53 visibility fix WORKED and V2 was CONFIRMED APPLIED to all re-posts: cls5h n=10 nrp=4 nout=6
  st=4 rp=0 ctl=01/00/00 **rpctl=01/00/50** cookie=0x90 user=0x0fff f=0x08/0x02 rc=0 c=1 (the round452
  invisibility was an overwrite artifact);
* BUT the class-5 chain still did not move: cls5q n=4 pok=4 ev=15/15, ctlpre==ctlpost, db/sts=0x0,
  an/ant=0x0015d860; cls5p posts=4 applied=4 wedge=0/0/0/0 wh=1 dfde=0; mgmt_del auth=2 ap_posts=4
  ap_applied=4 cls5_rp=4/4/0/0; A33 eapol_posts=4 eapol_tx=0 msg1=0; A69 eapol_to_client=0.
=> the class-selector stamp is NOT the blocker; the remaining candidate is V1 (cadence): the L3'
re-post is issued back-to-back with/inside the outer mgmt-carrier post, so the firmware g0-id6 handler
may coalesce/suppress back-to-back frames.

## 1. Fix54 - V1 bounded cadence variant (NEW param, DEFAULT 0)

* **NEW module param `CLS5_RP_DELAY_MS`** (uint 0644, default **0**; params 117).
* When `CLS5_RP_DELAY_MS > 0` AND `CLS5_MGMT_CLASS=1`, the L3' class-5 mirror re-post for a committed
  msg1 is **DEFERRED**: the MPDU is copied into a dedicated one-shot work item
  (`cls5_rp_work` + `cls5_rp_buf[HDTX_MPDU_MAX]`, pending flag under d->lock) and posted from that
  work item after **min(CLS5_RP_DELAY_MS, 20) ms**, as an **independent g0-id6 invocation** after the
  outer mgmt-carrier post completes.  The worker runs the SAME bounded L3' body (dedupe, mirror fill,
  cls5/cls5q samplers, L2 check) with a kmalloc'd copy of the MPDU - no lifetime race.
* Bounds: at most ONE deferred re-post per committed msg1 (single work item, latest msg1 wins, no
  loops), committed-safe A115 additional bounded transmission, existing g0-id6 family only, no new
  register addresses/writes.  Worker is INIT'd with the mirror workqueue setup and `cancel_work_sync`
  on teardown.
* **Default 0 keeps the fix53 inline path byte-identical** (KAT clause).  CLS5_CTL7 stamping still
  applies only to the (now possibly deferred) re-post; WEDGE_RECOVER/WEDGE_WHEN unchanged; all cls5h/
  cls5q/cls5p instrumentation kept.
* Diagnostics: cls5h gains `dfr=%u/%u` = deferred-scheduled/deferred-run at the end of the line.

## 2. Expected first-fire reads (round454)

* **CLS5_MGMT_CLASS=1 + WEDGE_RECOVER=1 + WEDGE_WHEN=1 + CLS5_CTL7=1 + CLS5_RP_DELAY_MS=5:**
  cls5h keeps `st>=nrp>=1` and **rpctl=01/00/50** and now shows `dfr=4/4` (each committed msg1's
  re-post scheduled AND run from the deferred work item, i.e. after the outer post);
* then the decisive question: do `cls5q` pre/post ring words / `ev` delta / `cls5` anchor node
  (`rw=1`) move?  If YES => the class-5 submit was entered (then **A69 eapol_to_client>=1** /
  0x888e PPDU -> client msg1/msg2 -> hostapd msg3 -> 4-way).  If still flat => the back-to-back
  cadence is not the blocker either and the next step is the A112-4 firmware-side instrumentation
  proposal (no host-side lever left in this family).
* **Defaults 0:** byte-identical to fix53 - `dfr=0/0`, inline path, no new behavior.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=117;
  module 977252d61f32a7dd1015c6ce2ec0104300d27f1aeb13fc1cd888a42ac7df0e41 2342936 B,
  deploy 6001e615da166e786ab99b8c9f56281bb7084aa4e5cc7d5e03460f927e4bb233 732688 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix54/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 111/111 (new fix54 guard: deferred path + single work item + inertness), A60 PASS, A56 24/24;
  harness 55/55.
* Patch 0088: 221,010 B, 5224 lines, 106 hunks, 20 files, +4207/-122; fwd/rev identical
  (build/audit/a118fix54/).
* build.sh EXPECT_PARAMS updated 116 -> 117 (A118-fix54 CLS5_RP_DELAY_MS; comment records the reason).

## 4. Pins

new module  977252d61f32a7dd1015c6ce2ec0104300d27f1aeb13fc1cd888a42ac7df0e41 2342936 B 117 params
new deploy  6001e615da166e786ab99b8c9f56281bb7084aa4e5cc7d5e03460f927e4bb233  732688 B
patch 0088  287272a3ffd506f9ce37ee2dfba0974f648df6f382a3f42c708239ea64549ad6 221010 B
            5224 lines 106 hunks 20 files +4207/-122
KAT full 28/28 exit 0 (A68 111/111; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A59/A60/A112 decodes; fix43 memo sha ab0b2808; fix51 decode memo sha
df8b0a6b; D256/D258/D259/D261/D264 owner approvals; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
