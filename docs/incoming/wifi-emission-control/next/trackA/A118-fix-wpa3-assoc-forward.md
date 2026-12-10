# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round430/fix37; module 93d4d05b)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **93d4d05b...** (2,310,512 B, 111 params); strip-debug deploy
**7d8b33da...** (720,140 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **93d39f56...**, 166,260 B / 3991 lines / 98 hunks / 20 files, +3050/-119).

## 0. CASE-2 evidence (round429 fix36c, audited FINAL GO) and this approved fix

Round429 fire (module b6c713bb, healthy AP + msg1 posted+completed: A33 `eapol_posts=4 eapol_tx=4
msg1=4 ap_ready=1 recovered=1 client_eapol_rx=1`, but A69 `eapol_to_client=0`) gave:

| sampling point | gate2 | schedlast |
| --- | --- | --- |
| AT THE DIRECT POST | en=1 cnt=10 vw=0x00000a01 mctx=0x00119758 vap=0x01010f18 **pend=0x000000c4/0x00000000 val=0x00 cls=0x00 df=0x0 ac=0x00** | n=3 sch=0x00000000/0x00 cons/prod=0/0 drn=1 dfd=0 m1=0 m2=0 ev=7 ms=1020 diff=0x0 |
| AT THE LATE REFRESH (~156 s later) | en=1 cnt=1 vw=0x00000101 **pend=0x0000021c/0x00000000 val=0x01 cls=0x01 df=0x0 ac=0x02** | n=10 **sch=0x00001554/0x01 cons/prod=3/32768** drn=1 dfd=1 m1=0x4 m2=0x4 ev=15 ms=156560 **diff=0xf fin=1** |

=> **CASE 2 confirmed:** the g0 id 0x22 trigger runs BEFORE the per-TID TXQ publish/validity update;
the HAL request gate ((*(u16 *)(req+0x22) & 0x3F80), set by the per-(uid,TID) filler when the pending
bytes/validity/AC-flow are present) is not satisfiable at the msg1 trigger, so the scheduler submits
only ~156 s later (outside the msg1 window).

**Fix37 (approved behavior fix, option A PUBLISH-FIRST ORDERING; bounded, existing H2D families only):**
for each committed direct EAPOL post in host-SME mode:
1. **re-post the existing per-TID0 validity writer (cfg 0x322)** - the same H2D config-event family the
   assoc path already uses (`hi5622_ap_mlme_republish_valid_0x322()`, one post per call with the
   helper's existing bounded pre-commit retry; no new firmware/register writes);
2. **sample the read-only val/cls** just before the trigger;
3. **send ONE g0 id 0x22 trigger** (`h2d_post_tx_sched_notify()`, existing family, existing per-load
   cap) - after the publish, one trigger per committed direct post, no unbounded loop, no re-commit
   after A115.
The EAPOL body/wire copy is untouched (A27 fill, host-SME gate, body-sanity guard unchanged);
option B (direct (user,tid) id 0x22 variant when CA 0x1A8478==1) remains as the decoded fallback if the
fire shows the ordering fix insufficient.

## 1. Exact new deciders (emitted FIRST with gate2/schedlast)

    data-tx ord: pub_before=%u trig=%u trig_after_pub=%u val_at_trig=0x%02x cls_at_trig=0x%02x

`pub_before` = successful cfg-0x322 validity re-posts, `trig` = g0 id 0x22 triggers, `trig_after_pub`
= both succeeded for the same committed direct post, `val_at_trig`/`cls_at_trig` = the read-only
per-TID validity / class selector sampled at the trigger.  Plus the existing `data-tx gate2` /
`data-tx schedlast` lines (fix36c format) and mac2/txclass.

## 2. Expected first-fire reads (round430)

1. `data-tx ord: pub_before>=1 trig>=1 trig_after_pub>=1 val_at_trig=0x01 cls_at_trig>=0x01` in the
   msg1 window (the validity is now live at the trigger).
2. **At the msg1 point** gate2 `val=0x01 cls>=0x01` (not 0x00), pend nonzero, and `schedlast` shows
   scheduler progress **within the window** (sch/cons-prod/dfd/m1-m2 moving, `diff!=0`) instead of only
   after ~156 s.
3. **A69 `eapol_to_client>=1`** with a 153-B FromDS EAPOL to the client; client logs **EAPOL-Key
   msg 1/4** and sends msg2 -> hostapd receives msg2 -> **msg 3/4** -> 4-way completes:
   **PTKINITDONE / AP-STA-CONNECTED**, change **AUTHORIZED found=1**, client **CTRL-EVENT-CONNECTED**,
   then A69 protected mgmt.
4. Discrimination: `pub_before=0` => the 0x322 re-post was refused (H2D gate; check ord dmesg rc);
   `trig_after_pub=0` but posts say ok => the id 0x22 was gated by the per-load notify cap (raise
   analysis) or refused (-EBUSY); val/cls live but no scheduler progress => the HAL tally input still
   incomplete (fall back to option B direct variant / next decode); scheduler progress but no air =>
   MAC-side class-ring consumer (A112 family, downstream of this ordering fix).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   93d4d05bec8d5ed927a7c01786f40250a20eb21f71a1a345704cf67ad7badf7d 2310512 B
  deploy   7d8b33daad543eba570b87977079de3e943a4d9d537639f3d32e5df30b858b89  720140 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix37/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held - the new post is in hi5622_ap_mlme.c via the existing frame family); A68 88/88
  (new fix37 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 166,260 B, 3991 lines, 98 hunks, 20 files, +3050/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix37/.

## 4. Pins

new module  93d4d05bec8d5ed927a7c01786f40250a20eb21f71a1a345704cf67ad7badf7d 2310512 B 111 params
new deploy  7d8b33daad543eba570b87977079de3e943a4d9d537639f3d32e5df30b858b89  720140 B
patch 0088  93d39f56b223faaa485eb7fb22ffd2faaf2de118388c8c2407b0668bc9276784 166260 B
            3991 lines 98 hunks 20 files +3050/-119
KAT full 28/28 exit 0 (A68 88/88; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A38-tx-pump-decode; A101/A102/A103 (HAL tally,
notify cadence, 0x322 validity); A110/A111/A112 read-only deciders; fix35 decode memo
build/audit/a118fix35-decode.md sha c5684fd2; round429 fix36c fire evidence (CASE 2); firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
