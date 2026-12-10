# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round450/fix50; module 2a134b4c)

STATUS: host-only driver change (NO firmware/device/box contact; fix50 = READ-ONLY class-5
submit-chain stop decoders - no behavior change).  Base tree = A118 (module 6de1b06c...).  Current
module **2a134b4c...** (2,335,952 B, **params 115**); strip-debug deploy **00a73564...** (730,604 B).
NO new params (115 unchanged).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **b722d336...**,
210,795 B / 4990 lines / 103 hunks / 20 files, +3994/-122).

## 0. Round449 pre-drain evidence and the pcap finding

Round449 pre-drain fire (module 87d17b6c): healthy msg1 boot (A33 eapol_posts=4 eapol_tx=4 msg1=4
ap_ready=1 recovered=1 client_eapol_rx=1); mgmt_del auth=5 a30=3 ctl=01/00/00 ap_posts=4 ap_applied=4
cls5_rp=4/4/0/0; cls5p posts=4 applied=4 ctl=01/00/00 wedge=1/1/1/0 dfdb=2 dfda=0 wh=1 dfde=2 -
**PRE-DRAIN ordering VERIFIED WORKING**: fresh early dfde=2 armed the one-shot recovery, it ran
BEFORE the class-5 re-post and drained dfd 2->0 (ring ctrl w8 -> 0x00000000); then 4 class-5 direct
re-posts ran (cls5_rp 4/4/0/0).  BUT the ring diagnostic afterwards still shows NO class-5 node
(cls5 node=0 cand=0 cons=0 prod=0 db=sts=0 dfd=0; cls5d rw=0 ran/rh/rt=0x0015D860) and A69
eapol_to_client=0.  Independent pcap parse: 240 frames, **0 with ethertype 0x888e** (no EAPOL on air;
the 21 protected FromDS frames are non-EAPOL data).  So the class-5 direct re-post path creates NO
class-5 ring node / PPDU at all even with the ring drained.

## 1. Fix50 - READ-ONLY class-5 submit-chain stop deciders (new `cls5q:` line)

Chain (fix43 memo): CA 0xBFE54 -> B8528 -> 0x93C70 -> B7334 -> desc CA 0xA7234/B739C -> CA 0xA7044
class-5 ring push+doorbell (anchor 0x0015D860, ring ctrl literal 0x001750C8).  The new sampler pairs
the SAME read-only set used by cls5/cls5d AROUND the L3' mirror re-post (tag 0 = pre, tag 1 = post):

* class-5 ring ctrl literal **0x001750C8** words w0/w4/w8/wC/w10 (fw-RAM read);
* class-5 anchor **0x0015D860** head/tail (fw-RAM; A59 A(5) = 0x0015CA08+0xDF4+0x14*5 - addresses
  re-verified against the A59 sampler constants);
* class-ring ctrl perlink+0x410 doorbell/status CA values (reg reads);
* the 0x01F3 mgmt-TX status count; plus the mirror `post_ok` delta across the re-post.

New line (emitted with the other instrumentation, before gate2):

    data-tx cls5q: n=%u pok=%u ev=%u/%u
                   ctlpre=0x%08x/0x%08x/0x%08x/0x%08x/0x%08x
                   ctlpost=0x%08x/0x%08x/0x%08x/0x%08x/0x%08x
                   db=0x%08x/0x%08x sts=0x%08x/0x%08x an=0x%08x/0x%08x ant=0x%08x/0x%08x

All reads read-only, one bounded set per sample, no writes/loops, no new register addresses beyond
the existing read-only cls5 set.  Everything else unchanged (fix21-49).

## 2. Chain-stop hypothesis list (what the next fire discriminates)

1. **Push never happens:** the class-5 push/doorbell word (w8/db/sts) is unchanged pre->post and no
   anchor node appears => the host-side mirror re-post does not reach the firmware class-5 submit
   (g0-id6 path returns before CA 0xBFE54 / class selection) - then the fix22 mgmt-carrier build is
   not a class-5 direct submit at all and a different carrier/ctl sequence is needed.
2. **Push happens but no node:** w8/db moves while the anchor node stays absent => the firmware pushed
   a descriptor but it was not enqueued on the class-5 ring we sample (different ring/ctrl than
   literal 0x001750C8), or the push is gated by a per-boot state word that is zero on our boots.
3. **Node enqueued but not fetched/emitted:** anchor node present (rw=1) but no PPDU => fetch/emit gate
   (P3/A112 class) - the L2 drain already ran, so it would be a deeper MAC/DDM stop.
4. **0x01F3/txdone evidence:** ev pre/post delta and pok (mirror post_ok) show whether the H2D post
   itself committed and whether any TX-done status came back.

## 3. Expected first-fire reads (round450, CLS5=1 + WEDGE_RECOVER=1 + WEDGE_WHEN=1)

* `cls5q n>=1 pok>=1` per L3' re-post; compare ctlpre vs ctlpost (especially w8), db/sts pre/post,
  anchor an/ant pre/post, and ev pre/post.
* If all pre==post and anchor stays 0x0015D860 => hypothesis 1 (push never happens) - the decisive
  chain-stop answer; if w8/db move but no anchor node => hypothesis 2; if anchor node appears =>
  hypothesis 3 (fetch/emit gate).
* Then either **A69 eapol_to_client>=1** (153-B FromDS EAPOL -> handshake) or the precise chain link
  that stops, to drive the next bounded fix.

## 4. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=115,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   2a134b4c66ab816d5b67f4df3174c4ffaa9946899110d868cef612ebb9415a16 2335952 B
  deploy   00a73564bebf8fc07eb3f2d9aa64561853c9102ab5e8cb9e6570707ccc266299  730604 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix50/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 107/107 (new fix50 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 210,795 B, 4990 lines, 103 hunks, 20 files, +3994/-122; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix50/.

## 5. Pins

new module  2a134b4c66ab816d5b67f4df3174c4ffaa9946899110d868cef612ebb9415a16 2335952 B 115 params
new deploy  00a73564bebf8fc07eb3f2d9aa64561853c9102ab5e8cb9e6570707ccc266299  730604 B
patch 0088  b722d3361a18bd0f5fb166f26ee415b0d29af984f50f6a69fc2ef9447c1fcf59 210795 B
            4990 lines 103 hunks 20 files +3994/-122
KAT full 28/28 exit 0 (A68 107/107; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path + corrected sampler; A115
wedge-recovery (0x0516 family); fix43 memo sha ab0b2808; fix35 memo c5684fd2; fix38 memo dccd8830;
D256/D258/D259/D261 owner approvals; firmware F1b sha bac39a19; box hostapd full/mbedtls sha
fef44f3b; hostapd 2026.08.07~831364bf; round449 monitor pcap (240 frames, 0 x 0x888e).
