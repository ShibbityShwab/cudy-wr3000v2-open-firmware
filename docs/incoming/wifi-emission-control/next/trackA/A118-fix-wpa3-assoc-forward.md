# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round444/fix44; module ec6e9c58)

STATUS: host-only driver change (NO firmware/device/box contact; fix44 = the memo's bounded L3'
behavior option behind the EXISTING default-OFF CLS5_MGMT_CLASS flag; owner approval D258).  Base tree
= A118 (module 6de1b06c...).  Current module **ec6e9c58...** (2,326,420 B, **params 113**); strip-debug
deploy **e41affaa...** (726,640 B).  NO new params (reuses CLS5_MGMT_CLASS/CLS5_MGMT_CLS; params 113).
ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **055601e2...**, 195,083 B / 4649 lines / 101 hunks /
20 files, +3672/-121).

## 0. Round443 L3 ctl evidence and the L3' design

Round443 (fix43) captured the ACTUAL submitted mgmt-carrier wire: mgmt_del ctl=01/00/00 ap_posts=3
ap_applied=3 - so the fix41 A27-fill override DID land at the right offsets, but the frames did not
emit (A69 eapol_to_client=0).  The fix43 memo (build/audit/a118fix43-decode.md sha ab0b2808)
established: ctl[5] is the frame-class nibble (must stay data=0x00), ctl[7]=0x50 is firmware-side
(CA 0x60860 fallback), neither is the lever; the emitting path is the CLASS-5 DIRECT carrier
(CA 0xBFE54 -> B8528 -> 0x93C70 -> B7334 -> desc CA 0xA7234/B739C -> CA 0xA7044 class-5 push +
doorbell) - the one that radiated in round437 (A69 eapol_to_client=2 fromds_client=2 min=max=155).

**Fix44 (L3', owner approval D258):** when CLS5_MGMT_CLASS is enabled, after a COMMITTED msg1 post on
the fix22 mgmt carrier, the driver also runs the EXISTING class-5 DIRECT carrier mirror post
(hdtx_mirror_post_one - the proven path) ONCE for the same MPDU:

* bounded: one re-post per msg1, last-only (seq_ctrl, frame_key) dedupe, committed-safe per A115
  (an additional bounded transmission, never a retry of the committed post);
* existing frame family/A27 fill (parity=0) only - no new register writes, no loops;
* the mgmt carrier behaviour itself is unchanged (the fix22 post still happens first);
* **default 0 (CLS5_MGMT_CLASS=0) is byte-identical to fix43** - the call is inside
  if (hi5622_cls5_mgmt_class && ...), KAT clause pins it.

## 1. New counter / line

The mgmt_del first line gains the re-post counters:

    mgmt_del: ... ctl=%02x/%02x/%02x ap_posts=%u ap_applied=%u cls5_rp=%u/%u/%u/%u

cls5_rp = attempts / ok / dedup / fail (dedup = same seq_ctrl+frame_key already re-posted).  The
existing cls5p posts/applied and cls5 rw/ring fields are unchanged and read-only.

## 2. Expected first-fire reads (round444)

* **flag=1 (CLS5_MGMT_CLASS=1):** mgmt_del cls5_rp>=1 (re-post ran; dedup=0 for distinct msg1s),
  cls5/cls5p/cls5d update with the re-post sample, and then either **A69 eapol_to_client>=1** (153-B
  FromDS EAPOL on air -> client msg1/msg2 -> hostapd msg3 -> PTKINITDONE/AP-STA-CONNECTED /
  AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED) or a ring diagnostic (cls5 rw=0/ran/rh/rt +.
  cls5p ring ctrl words) showing the class-5 ring still never receives the node (then L2 bounded
  0x0516 wedge recovery is the next lever).
* **flag=0 (default):** behavior byte-identical to fix43; cls5_rp=0/0/0/0 and no new frames.
* Keep the fix43 diagnostics: mgmt_del ctl=%02x/%02x/%02x = actual submitted mgmt wire, ap_posts/
  ap_applied; A33 eapol_posts/msg1 expected 0 on the mgmt-carrier path (not a drop signal).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=113,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   ec6e9c585234080e14bb9b26783d3a1a06e08321346feeb35150d289e5cbec11 2326420 B
  deploy   e41affaa1d2847c5c816b5d2c5c2a0b91e52d446336cdf92dacdf87d2594a64b  726640 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix44/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 101/101 (new fix44 guard incl. default-off inertness + L3' boundedness),
  A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 195,083 B, 4649 lines, 101 hunks, 20 files, +3672/-121; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix44/.

## 4. Pins

new module  ec6e9c585234080e14bb9b26783d3a1a06e08321346feeb35150d289e5cbec11 2326420 B 113 params
new deploy  e41affaa1d2847c5c816b5d2c5c2a0b91e52d446336cdf92dacdf87d2594a64b  726640 B
patch 0088  055601e2e69b77d265466cfcdd1a8d6f132c01c056f907ff157fce2f8731511b 195083 B
            4649 lines 101 hunks 20 files +3672/-121
KAT full 28/28 exit 0 (A68 101/101; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path; fix43 memo sha ab0b2808;
fix35 memo c5684fd2; fix38 memo dccd8830; D256 (fix41 L3 approval); D258 (fix44 L3' approval);
firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
