# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round453/fix53; module cd6d242e)

STATUS: host-only driver change (NO firmware/device/box contact; fix53 = READ-ONLY stamp-path
instrumentation correction on the fix52 V2 test).  Base tree = A118 (module 6de1b06c...).  Current
module **cd6d242e...** (2,338,176 B, **params 116**); strip-debug deploy **5cf0a44d...** (731,544 B).
NO new params.  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **73712970...**, 216,002 B / 5098
lines / 103 hunks / 20 files, +4102/-122).

## 0. Round452 V2 evidence and the cls5h visibility problem

On-box params CORRECT (/sys/module/hi5622_wifi/parameters: CLS5_CTL7=1, CLS5_MGMT_CLASS=1,
CLS5_MGMT_CLS=0, WEDGE_RECOVER=1, WEDGE_WHEN=1; module bcb4c771 / 731448 B / 116 params; A28 identity
gate PASS).  Yet cls5h read: n=10 len=213 w4=0x000600d5 w8=0x5a5a0000 **ctl=01/00/00**
cookie=0x90 user=0x0fff f=0x08/0x02 rc=0 c=1 (NO 0x50) and cls5q n=4 pok=4 ev=14/14 ctlpre==ctlpost
db=0x2/0x2 sts=0x2/0x2 an/ant=0x0015d860 (no class-5 chain entry); cls5p posts=4 applied=4 wedge
1/1/1/0 dfdb=2 dfda=0 wh=1 dfde=2; mgmt_del auth=2 ap_posts=4 ap_applied=4 cls5_rp=4/4/0/0; A33
eapol_posts=4 eapol_tx=0 msg1=0 ap_ready=1 recovered=3 client_eapol_rx=1; A69 eapol_to_client=0.

**Analysis:** cls5h stores only the LAST captured mirror-post ctl bytes, and the capture is shared by
the L3' re-post and by normal/outer mirror posts.  With n=10 captures vs cls5_rp=4 re-posts, a later
NORMAL mirror post overwrote ctl back to 01/00/00 - the stamped re-post wire (if the stamp branch ran)
was NOT visible.  The stamp branch itself was untagged/uncounted, so the round452 data could not
distinguish 'stamp not applied' from 'stamp applied but overwritten in the display'.

## 1. Fix53 - stamp-path visibility (READ-ONLY)

* **stamp counter**: the ctl[7]=0x50 branch now increments `hh_st` when it actually executes;
* **path tag + counters**: each cls5h capture records `rp = hdtx_cls5_repost_active ? 1 : 0` and
  increments `hh_n_rp` (L3' re-post samples) or `hh_n_out` (normal/outer samples);
* **dedicated stamped bytes**: when the sample is an L3' re-post, its ctl[4]/[5]/[7] are saved to
  `hh_rp_ctl4/5/7` so a later normal post cannot hide the stamped sample;
* cls5h line extended:

    data-tx cls5h: n=%u nrp=%u nout=%u st=%u rp=%u len=%u w4=0x%08x w8=0x%08x
                   ctl=%02x/%02x/%02x rpctl=%02x/%02x/%02x cookie=0x%02x user=0x%04x
                   f=0x%02x/0x%02x rc=%d c=%u

* Bounds/scoping unchanged: the stamp still runs ONLY inside
  `hdtx_cls5_repost_active && hi5622_cls5_ctl7 && hi5622_mgmt_cls5_enabled()`; one bounded g0-id6
  frame per committed msg1, committed-safe A115, no new register addresses/writes/loops; defaults 0
  remain byte-identical (KAT).

## 2. Expected first-fire reads (round453)

* With CLS5_MGMT_CLASS=1 + WEDGE_RECOVER=1 + WEDGE_WHEN=1 + CLS5_CTL7=1:
  - `st >= nrp >= 1` and `rp=1` on the last L3' re-post sample;
  - **`rpctl=01/00/50`** (the stamped re-post wire) while plain `ctl` may be 01/00/00 (last normal
    post) - this is the decisive visibility fix;
  - if `st >= 1` but `rpctl` still reads 00, the capture point/ordering is wrong (next: move the
    capture after the stamp - already the case - or a scoping bug) and that would be fixed before any
    further behavior test;
  - then cls5q pre/post ring words / ev delta / cls5 anchor node (rw=1): if the stamped re-post enters
    the class-5 submit, expect movement and eventually **A69 eapol_to_client>=1** (0x888e PPDU) ->
    client msg1/msg2 -> hostapd msg3 -> 4-way; if the stamp applies but the chain stays flat, the
    memo's V1 (cadence decoupling via the mirror workqueue) is next.
* Defaults 0: cls5h st=0 nrp=0 rp=0, ctl/rpctl unchanged (byte-identical behavior).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=116;
  module cd6d242e628b353f99b56b5615848b696ebec10686bbd4e74677b9385558f0a5 2338176 B,
  deploy 5cf0a44d078aeb4e2046b00573c8c3a2ec7537c36879d4e4b392b5061b67d57c 731544 B.
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 KAT: PASS, 0 FAIL
  (build/audit/a118fix53/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site census);
  A68 110/110 (new fix53 guard + adjusted fix51 line clause), A60 PASS, A56 24/24; harness 55/55.
* Patch 0088: 216,002 B, 5098 lines, 103 hunks, 20 files, +4102/-122; fwd/rev identical
  (build/audit/a118fix53/).

## 4. Pins

new module  cd6d242e628b353f99b56b5615848b696ebec10686bbd4e74677b9385558f0a5 2338176 B 116 params
new deploy  5cf0a44d078aeb4e2046b00573c8c3a2ec7537c36879d4e4b392b5061b67d57c  731544 B
patch 0088  737129708ad1ed6630079a5a4a7f480c3f546e158955ac1e08baebb69de8dd30 216002 B
            5098 lines 103 hunks 20 files +4102/-122
KAT full 28/28 exit 0 (A68 110/110; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A59/A60/A112 decodes; fix43 memo sha ab0b2808; fix51 decode memo sha
df8b0a6b; D256/D258/D259/D261/D264 owner approvals; firmware F1b sha bac39a19; box hostapd
full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
