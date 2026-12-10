# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (amended for round456/fix56; module dcd3a51c, params 117)

STATUS: host-only driver tree, unchanged since fix55 (module **dcd3a51c** 2,343,240 B, params 117;
deploy **fbfb0c03** 732,816 B; patch 0088 sha **69832f41**).  fix56 is a READ-ONLY static-decode round:
NO behavior change, NO rebuild, NO writes/loops/new register addresses, NO firmware patch.  Deliverable:
decode memo build/audit/a118fix56-decode.md sha 4945c090.

## A118-fix56 - decisive route decode: ctl[4] selects the branch; our frames take the WRONG one

**Round455 V1 evidence (recap):** V1 cadence verified in-vivo (cls5h n=10 nrp=4 nout=6 st=4 rp=1
ctl=01/00/50 rpctl=01/00/50 dfr=4/4/0 - 4 deferred re-posts, all ctl[7]=0x50, no inline) yet the
class-5 chain stayed flat (cls5q ctlpre==ctlpost, db/sts=0x0, anchor 0x0015D860, ev=14/14).  V1 and V2
both negative => the branch is never taken.

**Decode (A27 sections 3.1-3.4, handler CA 0x601FC-0x608B8):**
* **0x602B4-0x602B6: cmp r3,#1 / bne.w 0x60860** - the route selector is **ctl[4]**:
  - **ctl[4] != 1 -> CA 0x60860 FALLBACK**: forces ctl[7] class 5, auth-user pre-sync, then
    **queue manager CA 0xBFE54** (0x60896: bl 0xBFE54) -> class-5 enqueue (band+0xD78) -> drain
    CA 0xB889E -> publish CA 0xB8820 -> submit wrapper CA 0xB8528.  This is the leg our cls5q
    samples, and the A59b PASS-STEP that radiated used exactly this (parity=0 => ctl[4]=0).
  - **ctl[4] == 1 -> class dispatch** on ctl[5] (frame class): 0x602C6/0x6031C guards, tbh targets
    class 0 -> 0x60332, class 1 -> 0x604E8, class 2 -> 0x60774, classes 3/4 -> 0x60860, class 5 ->
    0x60332.  Classes 0/5 share the DIRECT per-class TX-descriptor path (0x60332-0x603F0, stages a
    TX descriptor at [r8+r9*32+0xFC..0x104]) - **NOT the CA 0xBFE54 class-5 queue manager**.
* Our A27 fill sets **ctl[4]=0x01** and for the EAPOL data frame (frame[0]=0x08) **ctl[5]=0x00** ->
  handler takes class-dispatch class 0 -> **0x60332** descriptor lane, so the class-5 ring/doorbell/
  anchor (and 0x01F3 completion) never move.  V2's ctl[7]=0x50 is irrelevant on this route.
* **Missing host-side field:** ctl[4]=0x00 on the deliberate L3' class-5 re-post (do not apply the A27
  type-class fill to that frame).  A host-posted g0-id6 frame CAN reach the class-5 submit - via the
  ctl[4]!=1 fallback - so the host lever is NOT closed and no firmware patch / alternative lane is
  required yet.

**Read-only distinguishers (existing verified sets):** cls5h ctl[4]/[5]/[7] (post side; expected
ctl=00/00/00 for V5), cls5q ring ctrl 0x001750C8 + doorbell/status movement, anchor 0x0015D860
head/tail + cls5 node/st, 0x01F3 ev delta; if the queue moves but no PPDU, the A27 3.5/3.6 stops
(per-class credit band+class*20+0xDFD; per-link window [perlink+0x115] / staged desc [perlink+0x40])
are the next read-only targets.

**Recommended next bounded step (owner approval + audit; NOT implemented): V5** - post the L3' class-5
re-post with **ctl[4]=0x00** (route to CA 0x60860 fallback -> class 5 -> CA 0xBFE54 queue), behind a NEW
default-off param (e.g. CLS5_CTL4=0, params 118); one bounded frame per committed msg1, existing g0-id6
family only, committed-safe A115, no new register addresses/writes.  Deciders: cls5h ctl=00/.., then
cls5q ring/anchor movement + 0x01F3 delta, then cls5 node/st, then A69 eapol_to_client>=1 (0x888e PPDU)
-> client msg1/msg2 -> hostapd msg3 -> 4-way.

## Tests / pins (unchanged module; memo-only round)

* Module dcd3a51c (params 117), deploy fbfb0c03, patch 0088 69832f41 - NO rebuild this round; last
  full-KAT result remains 28/28 exit 0 (A68 112/112; A60 PASS; A56 24/24; TrackA-5 87/87; harness
  55/55, build/audit/a118fix55/fullkat.log).
* Decode memo: build/audit/a118fix56-decode.md sha
  4945c090906ec17438ba807ad9fd81da5ad7e99599f7b7467b55a2b016f7240c (102 lines).

## Pins

module      dcd3a51c1a75abb63d236226bf5ec4a9a9a546dd83c065695e1efb8a69c608ff 2343240 B 117 params
deploy      fbfb0c03c7a045c7e7123ab85478d4d96140fd8f295cd597ee306b3b73859a8c  732816 B
patch 0088  69832f413547ddac2973e870545dc7a7b32c07ef6a560d3aae98dc5abf09d3e9 222020 B
memo        build/audit/a118fix56-decode.md sha 4945c090906ec17438ba807ad9fd81da5ad7e99599f7b7467b55a2b016f7240c
KAT         last full run 28/28 exit 0 (A68 112/112; TrackA-5 87/87; harness 55/55) - unchanged by fix56.
References: A27-auth-rsp-tx-decode (sections 3.1-3.6 [V]); A28-mgmt-ctl-parity; A29-assoc-rsp-decode;
A59/A60 (class-5 direct PASS-STEP, parity=0); fix43 memo ab0b2808; fix51 decode memo df8b0a6b;
round455 V1 fire evidence; D256/D258/D259/D261/D264 approvals; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
