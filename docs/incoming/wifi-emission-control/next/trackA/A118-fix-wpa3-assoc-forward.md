# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round443/fix43; module acab09a7)

STATUS: host-only driver change (NO firmware/device/box contact; fix43 = READ-ONLY instrumentation only
+ decode memo).  Base tree = A118 (module 6de1b06c...).  Current module **acab09a7...** (2,323,396 B,
**params 113**); strip-debug deploy **184637cb...** (725,736 B).  NO new params (113 = 111 + the
A118-fix41 CLS5 params).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **f66c6e41...**, 191,160 B /
4552 lines / 101 hunks / 20 files, +3575/-121).  Decode memo: build/audit/a118fix43-decode.md sha
ab0b2808 (106 lines).

## 0. Round442 L3 fires and the fix43 decode

Two L3 experiment fires (CLS5_MGMT_CLASS=1, CLS5_MGMT_CLS=0 and 1) on AP-up boots with a healthy
mgmt delivery path (mgmt_del seen=17 ok=17 drop=0 cntonly=0 auth=2 filt=0x3c15 fv=1 sme=1): the A27-fill
override APPLIED to all msg1 posts (cls5p posts=3 applied=3 parity=0 mode=2), but A33
eapol_posts=3 eapol_tx=0 msg1=0 and A69 eapol_to_client=0 in BOTH runs; cls5p ctl read 01/00/00 even
with CLS5_MGMT_CLS=1; ring ctrl w8 differed per boot (0x8003 / 0x80038002).  Round437 (pre-fix39) DID
radiate via the class-5 direct carrier (eapol_to_client=2, min=max=155).

**Decode findings (memo, with addresses):**
* the fix22 mgmt carrier builds its own wire (A27 fill ctl[4]=0x01, ctl[5]=(frame[0]>>4)&0x0f = 0 for
  the data-type EAPOL) and posts it through g0-id6; with parity=0 the firmware CA 0x60860 fallback
  stamps ctl[7]=0x50 and selects class 5 -> submit chain CA 0xBFE54 -> B8528 -> 0x93C70 -> B7334 ->
  desc CA 0xA7234/B739C -> CA 0xA7044 class-5 push+doorbell (ring ctrl CA 0x001750C8, anchor
  0x0015D860);
* **observation (b) explained:** the cls5p ctl= fields sample the CLASS-5 MIRROR wire (hdtx_cls5_sample
  is called only from hdtx_mirror_post_one with that wire; the late refresh passes NULL), never the
  mgmt carrier's wire -> the 01/00/00 reading is stale and does not reflect the override; ctl[7]=0x00
  host-side is expected because the 0x50 stamp is firmware-side;
* **observation (a) explained:** A33 eapol_tx/msg1 count the DP-ring EAPOL path, which the host-SME
  mgmt carrier bypasses by design -> 0 is expected and not a drop signal; the real datum is A69
  eapol_to_client=0, i.e. the committed mgmt-carrier posts produced no class-5 PPDU in those boots
  (same intermittency class as the fix40 rw=0 / ring-ctrl state variability);
* **override analysis:** offsets are correct, but ctl[5] is the frame-class nibble that must match the
  802.11 type for a data-type EAPOL (0), so a MGMT class value there is semantically invalid and can
  route the g0-id6 handler away from the class-5 submit; the emitting class is selected FIRMWARE-side
  (parity=0 fallback), not by host ctl[5].  ctl[5] is NOT the lever.

## 1. Fix43 instrumentation (READ-ONLY, no behavior change)

The mgmt carrier now copies the ACTUAL submitted ctl[4]/ctl[5]/ctl[7] bytes of its wire after the L3
override into mgmt_state.cls5_ctl4/5/7 (host-buffer copy) and exposes them on the first short line:

    mgmt_del: seen=%u ok=%u drop=%u cntonly=%u auth=%u rx_ev=%u id13=%u a30=%u p191=%u
              filt=0x%04x fv=%u fp=%u fe=%u ap=%u sme=%u ctl=%02x/%02x/%02x ap_posts=%u ap_applied=%u

so the next fire can prove the override landed at the right offsets (and that ctl[7]=0x00 host-side).
Everything else unchanged (fix21-42); no writes/loops; params 113.

## 2. Recommended minimal bounded fix candidate (owner approval + audit; not implemented here)

**L3' - class-5 direct-carrier re-post of the same committed msg1 intent (bounded):** keep the fix22
mgmt carrier as-is (A27 fill, ctl[5]=data class 0x00, parity=0), and when the L3 flag is enabled,
after a committed msg1 post ALSO run the existing class-5 direct mirror post for the same MPDU
(existing frame family + A27 fill, committed-safe A115, ONE bounded re-post per msg1, no new register
writes, no loops) - this targets the path that radiated in round437 while keeping the mgmt-carrier
delivery for the handshake.  Alternative if the class-ring state is the blocker: **L2** bounded one-shot
wedge recovery (existing 0x0516 family, owner approval) when cls5 rw=0 / ring ctrl stuck.  Do NOT stamp
ctl[7] host-side and do NOT use ctl[5] to select the emitting class.

## 3. Expected first-fire reads (round443)

* mgmt_del ctl=%02x/%02x/%02x = actual submitted mgmt wire: expect 01/00/00 for the data-class EAPOL
  and 01/<CLS5_MGMT_CLS>/00 only when the override runs (0x50 is firmware-side) + ap_posts/ap_applied;
* cls5p posts/applied, ring ctrl w8 per boot, cls5 rw/ran/rh/rt, cls5d dt/desc words;
* A69 eapol_to_client (the real emission datum), A33 eapol_posts/msg1 (expected 0 on the mgmt-carrier
  path - not a drop signal); on a radiating boot expect A33 msg1=4 and A69 eapol_to_client>=1 ->
  client msg1/msg2 -> hostapd msg3 -> AP-STA-CONNECTED / AUTHORIZED found=1 / CTRL-EVENT-CONNECTED.

## 4. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=113,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   acab09a7a820baf0167a02a6d010d44f51d8a9274d19424644f511e6ee19b4fe 2323396 B
  deploy   184637cb6dcbec557a353ca4b99a3d3fdcca3d16b69bf3650d943ccae9b0fb20  725736 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix43/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 100/100 (new fix43 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 191,160 B, 4552 lines, 101 hunks, 20 files, +3575/-121; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix43/.

## 5. Pins

new module  acab09a7a820baf0167a02a6d010d44f51d8a9274d19424644f511e6ee19b4fe 2323396 B 113 params
new deploy  184637cb6dcbec557a353ca4b99a3d3fdcca3d16b69bf3650d943ccae9b0fb20  725736 B
patch 0088  f66c6e41d1ed6f998d0f16a1bf7a0da769854ad7ce4a4342c393a18e45ebce6c 191160 B
            4552 lines 101 hunks 20 files +3575/-121
memo        build/audit/a118fix43-decode.md sha ab0b28088204514eadbb68d90302c1ef5f80f078daff33715ac60c933266b52e
KAT full 28/28 exit 0 (A68 100/100; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path + CA 0x60860 fallback; fix35
memo c5684fd2; fix38 memo dccd8830; fix40 rw=0 evidence; round437 radiation reference; D256 (fix41 L3
approval); firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
