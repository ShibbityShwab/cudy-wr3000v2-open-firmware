# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round445/fix45; module 01c28d6f)

STATUS: host-only driver change (NO firmware/device/box contact; fix45 = audit-B1 fix on the fix44 L3'
bounded behavior option; owner approval D258 remains).  Base tree = A118 (module 6de1b06c...).  Current
module **01c28d6f...** (2,326,604 B, **params 113**); strip-debug deploy **0d6ffa28...** (726,752 B).
NO new params (reuses CLS5_MGMT_CLASS/CLS5_MGMT_CLS).  ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha
**45cc896e...**, 195,869 B / 4662 lines / 101 hunks / 20 files, +3685/-121).

## 0. Round444 audit B1 (fix44 recursion) and this fix

a51-verify round444: hi5622_data_tx_cls5_repost() calls hdtx_mirror_post_one(), but that function
itself calls hi5622_mgmt_tx_eapol_host_sme() for the same unicast EAPOL MPDU.  Because the re-post is
invoked FROM INSIDE the mgmt carrier after a committed post, the inner mirror post re-enters the mgmt
carrier: the mgmt carrier posts msg1 a SECOND time, and the inner carrier's post-commit cls5_repost
call hits the (seq,key) dedupe -> cls5_rp would be attempts=2/ok=1/dedup=1 (not attempts>=1/ok>=1/
dedup=0), violating 'mgmt carrier unchanged / once per msg1'.

**Fix45: re-post-active guard (class5-only emission).**  A file-scope bool
`hdtx_cls5_repost_active` is set TRUE only around the L3' call to hdtx_mirror_post_one() and cleared
immediately after.  The mgmt-carrier call inside hdtx_mirror_post_one() is now guarded:

    if (!hdtx_cls5_repost_active && is_uni_eapol && hi5622_ap_mlme &&
        hap_mlme_host_sme(hi5622_ap_mlme)) { ... hi5622_mgmt_tx_eapol_host_sme ... }

so during the L3' path the mirror post emits the CLASS-5 DIRECT carrier only - it never re-enters the
fix22 mgmt carrier.  The outer/original mgmt post is unaffected (the flag is false everywhere except
inside the L3' call), so there is exactly ONE outer mgmt post and exactly ONE class-5 direct-carrier
re-post per committed msg1; no recursion, no double posts.  Bounds/frame families unchanged: one
re-post per msg1, (seq_ctrl, frame_key) dedupe, committed-safe A115, existing frame families only, no
new register writes/loops.  Default 0 (CLS5_MGMT_CLASS=0) is still byte-identical to fix43 (gated call
in the mgmt carrier; KAT clause).

**Expected semantics per committed msg1 with CLS5_MGMT_CLASS=1:** mgmt_del cls5_rp = attempts=1
/ ok=1 / dedup=0 / fail=0; one outer mgmt post; one class-5 direct-carrier re-post.

## 1. Changed code / line

* hi5622_data_tx.c: new `static bool hdtx_cls5_repost_active;`; post_one mgmt call guarded with
  `!hdtx_cls5_repost_active`; cls5_repost() sets/clears the flag around hdtx_mirror_post_one().
* mgmt_del first line unchanged besides the fix44 counters already there:
  `... ctl=%02x/%02x/%02x ap_posts=%u ap_applied=%u cls5_rp=%u/%u/%u/%u`
  (now attempts=1/ok=1/dedup=0 for one committed msg1 when enabled; 0/0/0/0 when disabled).

## 2. Expected first-fire reads (round445)

* **flag=1:** mgmt_del `cls5_rp=1/1/0/0` for one committed msg1 (single mgmt post + single class-5
  re-post), then either **A69 eapol_to_client>=1** (153-B FromDS EAPOL -> client msg1/msg2 -> hostapd
  msg3 -> PTKINITDONE/AP-STA-CONNECTED / AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED) or the
  ring diagnostic (cls5 rw=0/ran/rh/rt + cls5p ring ctrl words) showing the class-5 ring still never
  receives the node - then L2 bounded 0x0516 wedge recovery is the next lever.
* **flag=0:** byte-identical to fix43, cls5_rp=0/0/0/0, no new frames.
* Keep fix43 diagnostics (mgmt_del ctl=actual submitted mgmt wire) and the A33 note that
  eapol_posts/msg1 count the DP-ring path only (0 expected for the mgmt carrier).

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=113,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   01c28d6faf56e64ea58ad65902c00a39293294207823ecf7a03d30805963501b 2326604 B
  deploy   0d6ffa289472d5c950ca663c9a1a59a1820408735e8db7ac7a0df861cce8b43a  726752 B
* FULL run-kat.sh all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks KAT: PASS, 0 FAIL
  (log build/audit/a118fix45/fullkat.log); TrackA-5 stock_setmac_once 87/87 PASS (29-call-site
  census held); A68 102/102 (new fix45 guard: single-repost + inertness), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 195,869 B, 4662 lines, 101 hunks, 20 files, +3685/-121; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix45/.

## 4. Pins

new module  01c28d6faf56e64ea58ad65902c00a39293294207823ecf7a03d30805963501b 2326604 B 113 params
new deploy  0d6ffa289472d5c950ca663c9a1a59a1820408735e8db7ac7a0df861cce8b43a  726752 B
patch 0088  45cc896e265a837b3542cfd28c3b1dced89cb1323769996c1e5c18e4d2f3ab14 195869 B
            4662 lines 101 hunks 20 files +3685/-121
KAT full 28/28 exit 0 (A68 102/102; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A38/A112 decodes; A59/A60 class-5 direct path; fix43 memo sha ab0b2808;
fix35 memo c5684fd2; fix38 memo dccd8830; D256 (fix41 L3 approval); D258 (fix44/fix45 L3' approval);
firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
