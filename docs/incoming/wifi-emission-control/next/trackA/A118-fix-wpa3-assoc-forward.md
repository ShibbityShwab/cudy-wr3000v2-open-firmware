# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round429/fix36c; module b6c713bb)

STATUS: host-only driver change (NO firmware/device/box contact; fix36c is READ-ONLY instrumentation -
no writes, no firmware patch, no polling).  Base tree = A118 (module 6de1b06c...).  Current module
**b6c713bb...** (2,307,532 B, 111 params); strip-debug deploy **1921063d...** (718,728 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **3a1a9b2a...**,
161,298 B / 3881 lines / 98 hunks / 20 files, +2940/-119).

## 0. Round428 invalid-VAP evidence and this amendment

Round428 fix36b smoke:
`data-tx gate2: en=255 cnt=255 pend=0x00000062/0x00000000 val=0x00 cls=0x00 df=0x00000000 ac=0x00`
(en/cnt=0xFF: the vap+0xDF0/0xDF1 read through VAP=u32[mctx+0x190] hit an invalid object/wrong offset)
and `data-tx schedlast: n=2 sch=0x00000000/0x00 cons/prod=0/0 drn=1 dfd=0 m1=0 m2=0 ev=2 ms=2160`
(snapshot at the msg1/TX-done point still all-zero although round427's post-run status showed real
state `sch=0x00000b6a/0x01 cons/prod=0/2 drn=0 dfd=2 m1=0x4 m2=0x3`).

**Fix36c (READ-ONLY):**
1. **Corrected VAP/scheduler word path:** the schedule enable/count word is now read from the SAME CA
   the working `tx_kick:` row uses (`H2D_TX_SCHED_VAP_DF_WORD_CPU = 0x0015D7F8`), NOT from
   u32[mctx+0x190]+0xDF0.  The line also emits the raw `vw`, `mctx` and `u32[mctx+0x190] (vap)`
   evidence so the object path can be validated in the capture.
2. **Later last-sched snapshot:** the msg1/TX-done sample remains, and a second **late refresh** now runs
   once on a later existing status read (>=100 ms after the direct post, bounded, `g2s_fin` ensures
   exactly one late refresh per post - no polling loop).  It records a **direct-vs-late difference mask**
   (`diff`: bit0 sch progress, bit1 cons/prod progress, bit2 dfd change, bit3 m1/m2 advance) - that
   difference is the classification datum for case 2 vs direct-carrier accounting.
3. Emit order kept: the short read-only lines are FIRST in `hi5622_data_tx_status()` (fix36b rule).
   Everything else unchanged (fix21-36b), params 111; 29-call-site census kept.

## 1. Exact new/changed line formats (emitted FIRST)

    data-tx gate2: en=%u cnt=%u vw=0x%08x mctx=0x%08x vap=0x%08x pend=0x%08x/0x%08x val=0x%02x
                   cls=0x%02x df=0x%08x ac=0x%02x
    data-tx schedlast: n=%u sch=0x%08x/0x%02x cons/prod=%u/%u drn=%u dfd=%u m1=0x%08x m2=0x%08x
                       ev=%u ms=%u diff=0x%x fin=%u

* gate2: en/cnt now from CA 0x0015D7F8 (vapsched, the tx_kick row's source); vw = that raw word;
  mctx / vap = raw pointer evidence (vap = u32[mctx+0x190], NOT used for en/cnt any more); pend/val/
  cls/df/ac as before (A102/A103 HAL-request inputs + direct flag + band AC0 dfd).
* schedlast: the msg1/TX-done sample, then ONE late refresh on a later status read; `diff` is the
  direct-vs-late difference mask, `fin=1` marks the late refresh done, `ms` the snapshot age.

## 2. Expected first-fire reads (round429)

1. gate2: `en/cnt` now read 0/0 on a pre-switch boot or 1/1 on a switched boot (no more 255/255);
   `vw/mctx/vap` validate the object path (`vw` matching the tx_kick vapsched word).
2. **Direct-vs-late classification:** the fix36b smoke showed the direct sample zeros vs a later status
   read with real scheduler state; with the late refresh the schedlast line now carries
   `diff=0x.. fin=1` after the msg1 window - `diff` bit0/1/2/3 set tells WHICH counters moved after the
   direct post (sch progress / cons-prod / dfd / m1-m2).  Combined with gate2 `pend/val/df` this
   separates case 2 (inputs absent at trigger -> schedlast progress but no timely submit) from
   direct-carrier accounting (scheduler fetches other traffic but the direct EAPOL frame is not in the
   per-(uid,TID) TXQ accounting).
3. Radiating boot: the same fields on a boot where A69 eapol_to_client>=1 (153-B FromDS) in the same
   window; then client msg 1/4 + msg2 -> hostapd msg 3/4 -> AP-STA-CONNECTED / AUTHORIZED found=1 /
   client CTRL-EVENT-CONNECTED.
4. After this last instrumentation fix-up, the next step is the bounded behavior fix (owner approval +
   audit): case 2 -> order the g0 id 0x22 trigger after the TXQ publish (or direct (user,tid) id 0x22
   when CA 0x1A8478==1); direct-carrier accounting -> put the class-5 direct EAPOL frame into the
   per-(uid,TID) TXQ accounting (or carry it via the mgmt TX path with the data-shape body).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   b6c713bb7aa71d4801f249e02546af16f89e8f6ed0889269785659154ac92ede 2307532 B
  deploy   1921063d2c45ecb3e8d6022b055def7c9a1f0ef7c0e63c079a012a45cc48cea9  718728 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix36c/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 87/87 (new fix36c guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 161,298 B, 3881 lines, 98 hunks, 20 files, +2940/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix36c/.

## 4. Pins

new module  b6c713bb7aa71d4801f249e02546af16f89e8f6ed0889269785659154ac92ede 2307532 B 111 params
new deploy  1921063d2c45ecb3e8d6022b055def7c9a1f0ef7c0e63c079a012a45cc48cea9  718728 B
patch 0088  3a1a9b2ada1ffdb6ce7eb0c882a22d36dcb1e0e7856a4457c65a421111f0278a 161298 B
            3881 lines 98 hunks 20 files +2940/-119
KAT full 28/28 exit 0 (A68 87/87; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A38-tx-pump-decode; A101/A102/A103; A110/A111/A112
read-only deciders; fix35 decode memo build/audit/a118fix35-decode.md sha c5684fd2; firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
