# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round456/fix57; module 0ab85e55)

STATUS: host-only driver change (NO firmware/device/box contact; fix57 = V5 route test behind NEW
default-1 param CLS5_CTL4).  Base tree = A118 (module 6de1b06c...).  Current module **0ab85e55...**
(2,343,788 B, **params 118**); strip-debug deploy **d8b08c87...** (733,092 B).  params 118 = 117 +
CLS5_CTL4 (default 1 = fix55 behavior).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **6cd8f124...**,
223,559 B / 5273 lines / 106 hunks / 20 files, +4256/-122).

## 0. fix56 decisive decode (recap) and this V5 change

fix56 memo (build/audit/a118fix56-decode.md sha 4945c090) decoded the firmware g0-id6 handler
CA 0x601FC-0x608B8: **0x602B4-0x602B6 cmp r3,#1 / bne.w 0x60860** - the route selector is **ctl[4]**:
* ctl[4] != 1 -> **CA 0x60860 FALLBACK**: forces ctl[7] class 5, auth-user pre-sync, then queue manager
  **CA 0xBFE54** (0x60896: bl 0xBFE54) -> class-5 enqueue (band+0xD78) -> drain CA 0xB889E -> publish
  CA 0xB8820 -> submit wrapper CA 0xB8528 (the cls5q-sampled leg; A59b PASS-STEP radiated with
  parity=0 => ctl[4]=0);
* ctl[4] == 1 -> class dispatch on ctl[5]: class 0 -> 0x60332, class 1 -> 0x604E8, class 2 -> 0x60774,
  classes 3/4 -> 0x60860, class 5 -> 0x60332; classes 0/5 share the DIRECT per-class TX-descriptor path
  staging at [r8+r9*32+0xFC..0x104] - NOT the CA 0xBFE54 class-5 queue manager.
Our frames carry ctl[4]=0x01 (A27 fill) + ctl[5]=0x00 for the EAPOL data MPDU => class-dispatch
class 0 => 0x60332 descriptor lane => cls5q ring/doorbell/anchor and 0x01F3 never move (V1/V2 negative
fully explained).  The host lever is NOT closed: the ctl[4]!=1 fallback is reachable from a host-posted
g0-id6 frame.

## 1. Fix57 - V5 route test (NEW param, DEFAULT 1 = current behavior)

* **NEW module param `CLS5_CTL4`** (uint 0644, **default 1**; params 118):
  - **1 (default)** = keep the A27 type-class fill (ctl[4]=0x01) on the deliberate L3' class-5
    re-post - byte-identical to fix55 behavior;
  - **0 = V5 active:** on THE DELIBERATE L3' RE-POST ONLY (scoped by `hdtx_cls5_repost_active` and
    `CLS5_MGMT_CLASS=1`), clear **ctl[4]=0x00** (and ctl[5]=0x00) so the firmware takes the
    **CA 0x60860 fallback -> class 5 -> queue manager CA 0xBFE54 -> class-5 enqueue/drain/publish**, the
    A59b PASS-STEP route.  Normal mirror posts and the fix22 mgmt carrier keep ctl[4]=0x01.
* Bounds unchanged: one bounded frame per committed msg1, existing g0-id6 family only, committed-safe
  A115 additional bounded transmission, no new register addresses/writes/loops; CLS5_CTL7 stamping
  kept and still scoped to the re-post.
* **Defaults (CLS5_CTL4=1 and/or CLS5_MGMT_CLASS=0) are byte-identical to fix55** (KAT clause).
* cls5h already shows the posted ctl bytes: expect **ctl=00/00/00** on the re-post when V5 is active.

## 2. Expected first-fire reads (round456)

* **CLS5_MGMT_CLASS=1 + WEDGE_RECOVER=1 + WEDGE_WHEN=1 + CLS5_CTL7=1 + CLS5_CTL4=0:**
  cls5h `ctl=00/00/00` on the re-post (rpctl likewise); then **cls5q ring ctrl literal 0x001750C8 /
  doorbell / status movement + 0x01F3 `ev` delta** => the CA 0x60860 fallback was entered; then
  **cls5 node/st** via the existing sampler; then **A69 `eapol_to_client>=1`** (0x888e PPDU) ->
  client msg1/msg2 -> hostapd msg3 -> 4-way.
* If the queue moves but no PPDU appears, the A27 3.5/3.6 stops are next (per-class credit
  band+class*20+0xDFD; per-link window [perlink+0x115] / staged descriptor [perlink+0x40]) - all
  existing verified read-only sets, no new addresses.
* **Defaults:** byte-identical to fix55 (ctl=01/00/xx, no behavior change).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=118;
  module 0ab85e55757e2b7ab63f1748ef5ac1b7e740dc75524acb930e7ee91ac210c3ae 2343788 B,
  deploy d8b08c877bf3f97393a8493ced447c4429b6652a64d73dfdf9fb2b76c9798fb4 733092 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix57/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 113/113 (new fix57 guard: V5 scoping + default-1 inertness), A60 PASS, A56 24/24;
  harness 55/55.
* Patch 0088: 223,559 B, 5273 lines, 106 hunks, 20 files, +4256/-122; fwd/rev identical
  (build/audit/a118fix57/).
* build.sh EXPECT_PARAMS updated 117 -> 118 (A118-fix57 CLS5_CTL4; comment records the reason).

## 4. Pins

new module  0ab85e55757e2b7ab63f1748ef5ac1b7e740dc75524acb930e7ee91ac210c3ae 2343788 B 118 params
new deploy  d8b08c877bf3f97393a8493ced447c4429b6652a64d73dfdf9fb2b76c9798fb4  733092 B
patch 0088  6cd8f1247575d388012ed742d7b56df1d06c5ce0f185ee1334382dbc599b50bf 223559 B
            5273 lines 106 hunks 20 files +4256/-122
KAT full 28/28 exit 0 (A68 113/113; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode sections 3.1-3.4 [V]; A28-mgmt-ctl-parity;
A29-assoc-rsp-decode; A59/A60 (class-5 direct PASS-STEP, parity=0); fix56 memo sha 4945c090;
D256/D258/D259/D261/D264/D267 owner approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls
sha fef44f3b; hostapd 2026.08.07~831364bf.
