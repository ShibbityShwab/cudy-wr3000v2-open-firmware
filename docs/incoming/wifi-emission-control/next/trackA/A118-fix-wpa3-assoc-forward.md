# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round427/fix36; module 387c4997)

STATUS: host-only driver change (NO firmware/device/box contact; fix36 is READ-ONLY instrumentation -
no writes, no firmware patch, no polling).  Base tree = A118 (module 6de1b06c...).  Current module
**387c4997...** (2,304,252 B, 111 params); strip-debug deploy **4ebbcf02...** (717,424 B).  NO new
module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **f93d47dd...**,
155,112 B / 3729 lines / 97 hunks / 20 files, +2795/-119).

## 0. Case classification evidence (round426) and this amendment

The fix35 decode memo named two candidate cases for the silent-boot scheduler gate:
case 1 = vap+0xDF0 (schedule enable, written only by H2D g0 id 0x23 handler CA 0x8D4BC) never took;
case 2 = df0=1 but the HAL request gate (*(u16 *)(req+0x22)&0x3F80) never set because the per-TID
pending/validity input (FUN_000EE4D4 / FUN_000EF2A8, A101/A102) was absent at trigger time.

**Round426 fire attempt 2 evidence:** the tx_kick row showed
`vapsched enable=0x01 count=0x01, sched submit=1158, handler_runs=3 handler_flag=513, state=0x1`
while fix34 `mac2` still showed `sch=0x00000000/0x00 cons/prod=0/0 drn=1`.
=> **case 1 is ruled out for that boot** (the id 0x23 enable/count are set and the id 0x22 handler
ran); we need to separate **case 2** (HAL request gate inputs absent at the trigger) from a
**direct-carrier accounting issue** (the class-5 direct EAPOL carrier is not represented in the
per-(uid,TID) TXQ/pending accounting at all, so FUN_0008F120 has nothing to submit for it).

**Fix36 (READ-ONLY):** the committed-direct-post sampler now also reads the classification words,
one sample per committed direct post (no writes, no polling):
1. **vap+0xDF0 / vap+0xDF1** (id-0x23-written schedule enable/count; VAP = u32[mctx+0x190], guarded);
2. **A102 fw-decide HAL-request inputs**: per-(uid,TID) pending-byte pair at
   0x167954 + 0x252C*band + 0x524 + 0x40*uid + 0x20 (+4), per-TID validity byte at
   0x1A8480 + 0x380*band + 0x1C0*vap + 0xAC ((v>>16)&0xff), class selector 0x1A6C1A, direct-request
   flag 0x1A8478;
3. **HAL request gate proxy**: the req object is not host-visible, so the pending/validity/class words
   above are the closest read-only proxy for (*(u16 *)(req+0x22)&0x3F80); the band AC0 dfd (already in
   mac2) covers the A112 2-node cap side.
Exposed as a second short line right after mac2 (bounded line length):

    data-tx gate2: en=%u cnt=%u pend=0x%08x/0x%08x val=0x%02x cls=0x%02x df=0x%08x ac=0x%02x

Everything else unchanged (fix21-35 behavior), params 111; 29-call-site census kept.

## 1. Exact new decider fields (data-tx gate2 line)

`en` u8[vap+0xDF0] schedule enable (id 0x23) · `cnt` u8[vap+0xDF1] loop count · `pend` per-(uid,TID)
pending bytes pair (A102) · `val` per-TID validity byte (A103 corrected position) · `cls` class
selector 0x1A6C1A · `df` direct-request flag 0x1A8478 · `ac` band AC0 dfd (A112 cap side).
Plus the existing mac2 (per/pub/sch/cons-prod/drn/dfd/st/db/n33/m1/m2), mac (arm/g12/gate/cnt),
e2e (ring/done/ev) and txclass fields.

## 2. Expected first-fire reads (round427)

1. Each direct EAPOL post prints `data-tx gate2: en=.. cnt=.. pend=0x..../0x.... val=0x.. cls=0x..
   df=0x........ ac=..`.
2. **Silent boot classification:** en=1 cnt=1 (case 1 excluded, matching round426) with
   **pend/val/df showing the case-2 vs direct-carrier split**: if pend/val show the per-TID request
   inputs present (pend nonzero / val=1) yet sch stays 0, the msg1 frame is **not in the TXQ accounting
   the scheduler reads** (direct-carrier accounting issue); if pend/val are zero while the ring was
   published, the id 0x22 trigger ran before the publish/validity landed (case 2, ordering).
3. Radiating boot: capture the same fields for comparison (expect en=1 cnt>=1 plus submit/handler
   progress in tx_kick and a nonzero class-ring consumer / A69 eapol_to_client>=1 within the same
   window).
4. On a radiating boot the chain continues: 153-B FromDS EAPOL -> client msg 1/4 + msg2 -> hostapd
   msg 3/4 -> AP-STA-CONNECTED / AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   387c4997a1ab5316aca102216d3fca0460e97efe19e64254643c02b6142b78f6 2304252 B
  deploy   4ebbcf02502487689b14b673bd37193ea8955a3c124de38491f7c2a73045f17c  717424 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix36/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 85/85 (new fix36 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 155,112 B, 3729 lines, 97 hunks, 20 files, +2795/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix36/.

## 4. Pins

new module  387c4997a1ab5316aca102216d3fca0460e97efe19e64254643c02b6142b78f6 2304252 B 111 params
new deploy  4ebbcf02502487689b14b673bd37193ea8955a3c124de38491f7c2a73045f17c  717424 B
patch 0088  f93d47dda3e9817e140866437400d899bb4d1ee7ecbb176f7f26fa31a43d3cac 155112 B
            3729 lines 97 hunks 20 files +2795/-119
KAT full 28/28 exit 0 (A68 85/85; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A38-tx-pump-decode (sections 3.4-3.7); A101/A102/A103
(HAL tally, notify cadence, switch validity); A110/A111/A112 read-only deciders; fix35 decode memo
build/audit/a118fix35-decode.md sha c5684fd2; firmware F1b sha bac39a19; box hostapd full/mbedtls sha
fef44f3b; hostapd 2026.08.07~831364bf.
