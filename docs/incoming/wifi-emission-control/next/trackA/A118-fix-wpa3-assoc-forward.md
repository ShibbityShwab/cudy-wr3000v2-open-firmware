# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round457/fix59; module 6e1a4b45)

STATUS: host-only driver change (NO firmware/device/box contact; fix59 = READ-ONLY cls5qd
fallback-route queue instrumentation; no behavior change).  Base tree = A118 (module 6de1b06c...).
Current module **6e1a4b45...** (2,346,704 B, **params 118**); strip-debug deploy **6b731590...**
(734,176 B).  NO new params (118 unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**5a3b0bc9...**, 227,705 B / 5365 lines / 106 hunks / 20 files, +4348/-122).

## 0. fix58 memo conclusion (build/audit/a118fix58-decode.md sha 3d85b810, 120 lines)

V5 is verified ON THE WIRE (round456: rpctl=00/00/50 => ctl[4]=0/ctl[5]=0/ctl[7]=0x50 on committed
re-posts) yet cls5q stayed flat (pre==post, db/sts=0, ev 15/15, anchor 0x0015D860).  The memo ruled
out candidate 1 (host ctl offset mismatch: ctl[4]=wire[16] in the 48-B block at HIMG_HCC_HDR_LEN=12,
exactly the block A27 fills and handler gate 0x602B4 reads) and candidate 2 (parity is a host builder
switch; fallback tests only ctl[32] bit0=0; auth pre-sync harmless for 0x0fff; A59b radiated a data
frame through the same fallback).  Candidates 3/4 are most likely: the CA 0x60860 fallback calls queue
manager CA 0xBFE54 which class-5-ENQUEUES into the **per-class TX queue at [band+0xD78]** (drain
CA 0xB889E, publish CA 0xB8820; credit gate band+class*20+0xDFD, class 5 = band+0xE61), NOT the
fixed literals 0x001750C8/0x0015D860 that cls5q samples - so a successful fallback enqueue is
invisible and a flat cls5q is not proof the fallback was not taken.

## 1. Fix59 - READ-ONLY `cls5qd:` fallback-route queue deciders

New bounded sampler `hdtx_cls5qd_sample(ctx, tag)` read pre (tag 0) and post (tag 1) around the
L3' re-post, alongside the existing cls5q pairing, reading ONLY already-verified address sets:
* band object u32[mctx+0x4B8] (same read the cls5 sampler uses);
* **per-class queue words bandobj+0xD78 / +0xD7C / +0xD80 / +0xD84** (A27 3.4: class-5 enqueue target);
* **credit byte bandobj+0xE61** (band+class*20+0xDFD with class 5; A27 3.5);
* **per-link SMAC window byte perlink+0x115** and **staged descriptor perlink+0x40** (A27 3.5/3.6);
* the 0x01F3 count (ev).
No writes/loops/new register addresses; one bounded read set per call, no behavior change; params 118.

New line (emitted with the other instrumentation, adjacent to cls5q/cls5h, before gate2):

    data-tx cls5qd: n=%u band=0x%08x
                    q=0x%08x/0x%08x/0x%08x/0x%08x -> 0x%08x/0x%08x/0x%08x/0x%08x
                    cred=0x%02x/0x%02x win=0x%02x/0x%02x desc=0x%08x/0x%08x ev=%u/%u

(`->` separates the PRE and POST queue-word sets; cred/win/desc likewise pre/post; ev = 0x01F3 count.)
cls5qd is INDEPENDENT of cls5q (it does not share the literal 0x001750C8/0x0015D860 set), so the two
lines together distinguish 'fallback not taken' from 'fallback taken but different structure'.  All
existing deciders unchanged (cls5h rpctl, cls5q, cls5p, dfr, wedge, mgmt_del).

## 2. Expected first-fire reads (round457)

Fuel: CLS5_MGMT_CLASS=1 WEDGE_RECOVER=1 WEDGE_WHEN=1 CLS5_CTL7=1 CLS5_CTL4=0 (V5).

| cls5qd | cls5q | cls5h | classification |
| --- | --- | --- | --- |
| q unchanged (pre==post) | flat | rpctl=00/00/50 | **fallback NOT taken** (handler missed/exhausted host lane) |
| q MOVED | (may stay flat) | rpctl=00/00/50 | **fallback ENTERED** (enqueued into [band+0xD78]); then check cred/window |
| q MOVED + cred<=1 | flat | - | enqueue ok, **drain gated by per-class credit** (A27 3.5) |
| q MOVED + win!=0 / desc stale | flat | - | enqueue ok, **SMAC window stop** (A27 3.6) |
| q unchanged + ev advances | flat | - | **structure mismatch confirmed** (completion without sampled queue) |

* If fallback entered and drain/window is the stop: host-side lever = bounded TX-event/window
  keep-alive re-post (A27 H1) - testable without firmware changes.
* If fallback entered and drain completes but no 0x888e PPDU: decode the MAC/DDM path for the
  per-class TX queue (A36/A110/A111/A112 family) next.
* If fallback NOT taken: the host-side emission lane through this H2D family is EXHAUSTED (V1/V2/V5
  all negative with wire-verified frames) -> firmware patch (owner approval) or the alternative
  mgmt-class carrier lane (round437 radiation path with a data-shape body).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=118;
  module 6e1a4b457ec64fb6ca19087054b6a0c21289a097e621c34fd2cb0764978c1cd7 2346704 B,
  deploy 6b731590c93000aa1cfd5382fdff81da27de05c384af8ece9390aa31641568b2 734176 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix59/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 114/114 (new fix59 guard: passivity/read-only + pairing + line), A60 PASS, A56 24/24;
  harness 55/55.
* Patch 0088: 227,705 B, 5365 lines, 106 hunks, 20 files, +4348/-122; fwd/rev identical
  (build/audit/a118fix59/).

## 4. Pins

new module  6e1a4b457ec64fb6ca19087054b6a0c21289a097e621c34fd2cb0764978c1cd7 2346704 B 118 params
new deploy  6b731590c93000aa1cfd5382fdff81da27de05c384af8ece9390aa31641568b2  734176 B
patch 0088  5a3b0bc98357c4b4e261f677d5a33cd28362783184867eddff47bceb4f8b2cf9 227705 B
            5365 lines 106 hunks 20 files +4348/-122
memo        build/audit/a118fix58-decode.md sha 3d85b81095a71a2b41db75b7f1e2d67c14e1d4db252894a4411845d29d3d3bc4
KAT full 28/28 exit 0 (A68 114/114; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A27-auth-rsp-tx-decode sections 3.1-3.6 [V]; A28; A29; A59/A60; fix56 memo sha 4945c090;
fix58 memo sha 3d85b810; round456 V5 evidence; D256/D258/D259/D261/D264/D267 approvals; firmware F1b
sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
