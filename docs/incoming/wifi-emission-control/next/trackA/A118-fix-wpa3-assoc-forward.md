# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round451/fix51; module 5bf32b60)

STATUS: host-only driver change (NO firmware/device/box contact; fix51 = READ-ONLY decode + one
read-only instrumentation addition (cls5h); no behavior change).  Base tree = A118 (module
6de1b06c...).  Current module **5bf32b60...** (2,337,068 B, **params 115**); strip-debug deploy
**c4a95bd7...** (731,088 B).  NO new params.  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**c346155d...**, 213,124 B / 5042 lines / 103 hunks / 20 files, +4046/-122).  Decode memo:
build/audit/a118fix51-decode.md sha df8b0a6b (109 lines).

## 0. Round450 cls5q evidence: hypothesis 1 CONFIRMED

    data-tx cls5q: n=3 pok=3 ev=16/16
      ctlpre =0x00000001/0x00040004/0x80018000/0x0041651c/0x400441a4
      ctlpost=IDENTICAL
      db=0x0/0x0 sts=0x0/0x0 an=0x0015d860/0x0015d860 ant=0x0015d860/0x0015d860

Across 3 committed mirror re-posts NOT ONE class-5 ring word, doorbell, status or anchor head/tail
changed and the 0x01F3 count did not advance (ev=16/16): the host mirror re-post never reaches the
firmware class-5 submit (CA 0xBFE54 / g0-id6 class selection).  The same boot's 3 mgmt-carrier posts
also produced no 0x01F3, so the whole g0-id6 transmitter path appeared stalled that boot; round437
proves the same family CAN radiate.

## 1. Exact H2D family/path + selection condition (decode memo)

* our mirror re-post = himg_build_hcc_mgmt_tx_data(data=true) -> hdtx_mirror_post_wire ->
  hi5622_frame_post_phase("data_eapol_direct"): 12-byte header, wire[6..7]=HIMG_HCC_ID_MGMT (g0 id 6),
  48-byte ctl block, ctl[4]=0x01 / ctl[5]=(frame[0]>>4)&0xf (=0x00 for the data EAPOL), **ctl[7]=0
  host-side**, MPDU at HIMG_MGMT_TX_FRAME_OFF;
* the fix22 mgmt carrier uses THE SAME builder/fields - the two carriers are the same g0-id6 family;
  the class-5 direct submit is a FIRMWARE handler branch (CA 0x601FC; parity=0 -> CA 0x60860 fallback
  stamps ctl[7]=0x50 + class 5 -> CA 0xBFE54 chain -> CA 0xA7044 push+doorbell), not a separate host
  path;
* the round450 stop is therefore at the firmware g0-id6 processing stage (H1 cadence/coalescing of the
  back-to-back g0-id6 frames, or H2 the fallback/class selector needing the ctl[7]=0x50 stamp) - H3/H4
  are downstream/other hypotheses listed in the memo.

## 2. Fix51 instrumentation (READ-ONLY)

New `cls5h:` line captures the EXACT posted H2D header/ctl words of the mirror direct post
(host-buffer copy, no device access):

    data-tx cls5h: n=%u len=%u w4=0x%08x w8=0x%08x ctl=%02x/%02x/%02x cookie=0x%02x
                   user=0x%04x f=0x%02x/0x%02x rc=%d c=%u

w4 = wire[4..7] (total len | id; id should be HIMG_HCC_ID_MGMT=g0 id 6), w8 = wire[8..11],
ctl = ctl[4]/ctl[5]/ctl[7] as posted, cookie/user = ctl cookie/user u16, f = frame fc bytes,
rc/c = final post rc + committed flag.

## 3. Proposed bounded variants (design only; owner approval + audit)

* **V2 (recommended first, cheapest):** host-stamp ctl[7]=0x50 on the L3' re-post wire only (existing
  g0-id6 family, one bounded frame per msg1, committed-safe A115, no new register addresses); tests
  whether the class-5 selection needs that stamp on our boots.
* **V1:** decouple the re-post cadence from the mgmt carrier stack (post via the existing mirror
  workqueue with a bounded delay) so two g0-id6 frames are not back-to-back.
* **V3:** post the re-post via the mgmt carrier poster itself as an independent invocation
  (net-identical frame, different cadence/stack).
Deciders for all: cls5h (family/id/ctl/rc), cls5q pre/post ring words + 0x01F3 delta, cls5 anchor node
(rw=1), then A69 eapol_to_client>=1 -> msg1/msg2 -> hostapd msg3 -> 4-way.

## 4. Expected first-fire reads (round451)

* cls5h confirms family/id = g0 id 6, MPDU f=0x08/0x02, ctl=01/00/00 (or 01/00/50 after V2), rc=0/c=1;
* with V2: cls5q shows w8/db movement and/or anchor node appears (cls5 rw=1) + 0x01F3 delta => class-5
  submit entered; then A69 eapol_to_client>=1 (0x888e PPDU) -> handshake, or the next precise stop link;
* default flags unchanged (fix50 behavior byte-identical except the new read-only cls5h line).

## 5. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=115;
  module 5bf32b609fc51e4d0788cdaa054659eed39db04d6de0048ca5fa36055a1173af 2337068 B,
  deploy c4a95bd77f4f56c887d7770dd4141d5e0513f79341e75d0c829a73b7ed9c2363 731088 B.
* FULL run-kat.sh all 28 blocks: exit 0, 28/28 KAT: PASS, 0 FAIL (build/audit/a118fix51/fullkat.log);
  TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census); A68 108/108; A60 PASS; A56 24/24;
  harness 55/55; patch fwd/rev identical.
* PATCH 0088 c346155dc0b2c784d671bf6dbe0ff324346351668925a5bfb81e330ac9f97810 213124 B,
  5042 lines, 103 hunks, 20 files, +4046/-122.
* Memo build/audit/a118fix51-decode.md sha df8b0a6b732b02b4db0146f87239d36bca945f21303950edebff810f5ca53210.

## 6. Pins

new module  5bf32b609fc51e4d0788cdaa054659eed39db04d6de0048ca5fa36055a1173af 2337068 B 115 params
new deploy  c4a95bd77f4f56c887d7770dd4141d5e0513f79341e75d0c829a73b7ed9c2363  731088 B
patch 0088  c346155dc0b2c784d671bf6dbe0ff324346351668925a5bfb81e330ac9f97810 213124 B
            5042 lines 103 hunks 20 files +4046/-122
memo        build/audit/a118fix51-decode.md sha df8b0a6b732b02b4db0146f87239d36bca945f21303950edebff810f5ca53210
KAT full 28/28 exit 0 (A68 108/108; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A59/A60/A112 decodes; fix43 memo sha ab0b2808; fix50 cls5q evidence;
D256/D258/D259/D261 owner approvals; D263 pending for the next bounded variant; firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
