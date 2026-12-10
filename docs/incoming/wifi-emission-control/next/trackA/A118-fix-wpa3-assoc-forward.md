# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round439/fix39f; module 69b200e8)

STATUS: host-only driver change (NO firmware/device/box contact; fix39f is READ-ONLY instrumentation -
no writes, no firmware patch, no polling loops).  Base tree = A118 (module 6de1b06c...).  Current module
**69b200e8...** (2,317,336 B, 111 params); strip-debug deploy **e7e13af6...** (722,720 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **3d6c3d0b...**,
180,079 B / 4304 lines / 99 hunks / 20 files, +3353/-119).

## 0. Round438 audit B1 (fix39e) and this amendment

a51-verify round438: the fix39e field-read guard `(node && (node != datalast || c5_cand == 1u))` is
correct - it decodes cand=1 and sets dec=1.  BUT the qualification block remained
`if (c5_cls==5 && c5_flags==0 && len 26..588 && c5_cc==0 && c5_e4==0) c5_qual=1u;` with **no**
`node != datalast` test and **no** `c5_cand != 1u` test, so a dt node whose fields match would set
`qual=1` for cand=1 - contradicting the documented Test-A semantics ("for cand=1 qual stays 0 by
definition").

**Fix39f (READ-ONLY):** the qualification gate now starts with `hdtx_mirror.c5_cand != 1u &&`, so
**cand=1 (node == dt) is NEVER qual=1**; qual is only meaningful for the tailp/head fallbacks
(cand 2/3).  dec=1 for decoded cand=1 and the D2 markers remain the Test-A datum.  Everything else
unchanged (fix21-39e): cand marker, cls5 line FIRST, literal np/nl/n sampling contract, read-only
(hdtx fw/reg reads only), one sample per committed direct EAPOL post + one on the bounded late
refresh, params 111.

## 1. Line format (unchanged; cand=1 qual=0 now enforced)

    data-tx cls5: node=0x%08x head=0x%08x tailp=0x%08x dt=0x%08x cand=%u st=0x%02x f28=0x%08x f2c=0x%08x
                  cons=%u prod=%u db=0x%08x sts=0x%08x dfd=%u cc=%u e4=%u cls=0x%02x len=%u fl=0x%02x
                  ctl=0x%02x/0x%02x/0x%02x qual=%u dec=%u nd=%u drn=%u n=%u np=%u nl=%u ev=%u kf=%u kn=%u

cand=1 => node=dt, dec=1, **qual=0 always** (enforced), D2 markers populated; cand=2/3 => qual can be
1 when the class-5 ring node matches the gate.

## 2. Expected first-fire cls5 reads (round439; priority: radiating boot + client association)

* `cand=1 dec=1 node=dt qual=0` (round436/437 pattern): D2 markers now classify the tracked node -
  `st==0` while dfd==2 => A112 wedge class (P3); `st==0x7` + f28/f2c set and no air => P2.
* `cand=2/3 qual=1`: class-5 ring node present - classify P2 vs P3 from D2/D4.
* `cand=0 nd>0`: anchor self-reference persists; absence of a class-5 ring node is submit-side (L3)
  evidence and dt remains the classification datum.
* Contract check: `np` = committed direct EAPOL posts, `nl <= np`, `n = np + nl`.
* Then Test A classification -> lever L2 (bounded 0x0516 wedge recovery), L3 (mgmt-class ctl[5]
  variant) or L4 (option-B direct (user,tid) id0x22 when CA 0x1A8478==1) with owner approval + audit.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   69b200e870b10794b7b105ff03cb1ade8d3ae994b73ff439d7077740df2efab9 2317336 B
  deploy   e7e13af6107731c949f4227c6e626360aee7473d25cc7dd9283488f6388d2da0  722720 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix39f/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 96/96 (new fix39f guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 180,079 B, 4304 lines, 99 hunks, 20 files, +3353/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix39f/.

## 4. Pins

new module  69b200e870b10794b7b105ff03cb1ade8d3ae994b73ff439d7077740df2efab9 2317336 B 111 params
new deploy  e7e13af6107731c949f4227c6e626360aee7473d25cc7dd9283488f6388d2da0  722720 B
patch 0088  3d6c3d0bf0209f0ce1bfc07a1cf51f3dd60962ea9eeb5a87ae806b2c94dd30f9 180079 B
            4304 lines 99 hunks 20 files +3353/-119
KAT full 28/28 exit 0 (A68 96/96; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38-tx-pump-decode; A55j/A59/A60 (class-5 direct path + corrected sampler);
A101/A102/A103; A110/A111 (P1-P4); A112 (+a112-dp-fetch-stall-decode); A113a; A115; fix35 memo sha
c5684fd2; fix38 memo sha dccd8830; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b;
hostapd 2026.08.07~831364bf.
