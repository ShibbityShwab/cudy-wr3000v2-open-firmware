# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (amended for round457/fix58; module 0ab85e55, params 118)

STATUS: host-only tree UNCHANGED since fix57 (module **0ab85e55** 2,343,788 B, params 118; deploy
**d8b08c87** 733,092 B; patch 0088 sha **6cd8f124**).  fix58 is a READ-ONLY analysis round: NO
behavior change, NO rebuild, NO writes/loops/new register addresses, NO firmware patch.  Deliverable:
decode memo build/audit/a118fix58-decode.md sha 3d85b810.

## A118-fix58 - why the V5 fallback route does not 'register' on our sampler

**Round456 V5 fire:** rpctl=00/00/50 proves ctl[4]=0x00 / ctl[5]=0x00 / ctl[7]=0x50 ON THE WIRE for
the deliberate re-posts (committed, rc=0 c=1, nrp=3, st=3), yet cls5q stayed flat
(ctlpre==ctlpost, db/sts=0x0, anchor 0x0015D860, ev=15/15) and A69 eapol_to_client=0.

**Memo conclusions:**
* **Candidate 1 (host ctl offset mismatch) RULED OUT:** our ctl[4] is wire[16] in the 48-B ctl block
  at HIMG_HCC_HDR_LEN=12, exactly the block the A27 fill writes and the handler gate at
  0x602B4-0x602B6 (cmp r3,#1 / bne.w 0x60860) reads; cls5h captures the actual posted bytes
  (V2 ctl[7]=0x50 appeared only after the stamp), and round456 shows the 0x00 is there on committed
  frames.
* **Candidate 2 (extra gates) mostly RULED OUT:** parity is a host builder switch, not a firmware
  gate; the fallback tests only ctl[32] bit0 (0 in our frames -> class-override applies), the
  auth-user pre-sync is a harmless miss for 0x0fff (A27 3.3), and A59b radiated a host data frame
  through this same fallback (parity=0 => ctl[4]=0).
* **Candidates 3/4 (wrong structure / per-class offsets) MOST LIKELY:** the CA 0x60860 fallback calls
  the queue manager CA 0xBFE54 which class-5-**enqueues into the per-class TX queue at
  [band+0xD78]**, drained by CA 0xB889E / published by CA 0xB8820; the per-class credit gate is
  [band + class*20 + 0xDFD] (class 5 => band+0xE61).  Our cls5q samples the A59 **fixed literals**
  0x001750C8 / 0x0015D860 (mgmt-class direct descriptor structures), NOT the queue-manager per-class
  queue inside the band object - so a successful fallback enqueue is INVISIBLE to the sampler and a
  flat cls5q is not proof the fallback was not taken.  Remaining possibility for 'not taken': the
  g0-id6 handler never runs (frame-post rc=0 proves SR0 commit only; A27 residual [U]).

**Proposed bounded read-only diagnostic (existing verified address sets; params unchanged): new
`cls5qd:` line sampled pre/post the re-post:** band object u32[mctx+0x4B8]; queue words
bandobj+0xD78/+0xD7C/+0xD80/+0xD84; per-class credit byte bandobj+0xE61; per-link window perlink+0x115
and staged descriptor perlink+0x40; side-by-side existing cls5q set + 0x01F3 ev.  Interpretation:
unchanged queue words => fallback not taken (handler/exhausted host lane); queue MOVED => fallback
entered (then check credit byte / window: A27 3.5/3.6 stops); ev advances without queue movement =>
structure mismatch confirmed.

**Consequence / next options:** if the queue words move, host levers remain (bounded TX-event/window
keep-alive re-post, A27 H1); if they do not move, the host-side emission lane through this H2D family
is EXHAUSTED (V1/V2/V5 all negative with wire-verified frames) and the decision moves to a firmware
patch (owner approval) or the alternative mgmt-class carrier lane (round437 radiation path with a
data-shape body).  No behavior change this round.

## Tests / pins (unchanged module; memo-only round)

* Module 0ab85e55 (params 118), deploy d8b08c87, patch 0088 6cd8f124 - NO rebuild; last full KAT
  remains 28/28 exit 0 (A68 113/113; A60 PASS; A56 24/24; TrackA-5 87/87; harness 55/55,
  build/audit/a118fix57/fullkat.log).
* Decode memo: build/audit/a118fix58-decode.md sha
  3d85b81095a71a2b41db75b7f1e2d67c14e1d4db252894a4411845d29d3d3bc4 (120 lines).

## Pins

module      0ab85e55757e2b7ab63f1748ef5ac1b7e740dc75524acb930e7ee91ac210c3ae 2343788 B 118 params
deploy      d8b08c877bf3f97393a8493ced447c4429b6652a64d73dfdf9fb2b76c9798fb4  733092 B
patch 0088  6cd8f1247575d388012ed742d7b56df1d06c5ce0f185ee1334382dbc599b50bf 223559 B
memo        build/audit/a118fix58-decode.md sha 3d85b81095a71a2b41db75b7f1e2d67c14e1d4db252894a4411845d29d3d3bc4
KAT         last full run 28/28 exit 0 (A68 113/113; TrackA-5 87/87; harness 55/55) - unchanged by fix58.
References: A27-auth-rsp-tx-decode sections 3.1-3.6 [V]; A28; A29; A59/A60; fix56 memo sha 4945c090;
round456 V5 fire evidence; D256/D258/D259/D261/D264/D267 approvals; firmware F1b sha bac39a19; box
hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
