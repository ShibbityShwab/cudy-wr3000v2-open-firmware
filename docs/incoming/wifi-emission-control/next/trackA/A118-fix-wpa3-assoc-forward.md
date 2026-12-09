# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round416/fix24; module a3ab43c8)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **a3ab43c8...** (2,288,888 B, 111 params); strip-debug deploy
**0e314bc6...** (709,996 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **284cc88e...**, 128,396 B / 3087 lines / 89 hunks / 18 files, +2228/-113).

## 0. Post-level comparison of the saved waves (the basis of this revert)

| fire | A69 | direct-eapol deciders | user evidence |
| --- | --- | --- | --- |
| round409-a118fix17 | **RADIATING** eapol_to_client=2 fromds_client=2 | mirrored=4 post_ok=4 post_fail=0 post_committed=11 fallback_reposts=6 post_state{inflight=0x0 pending=0x0 out0=0x00000000 ready_ms=0 ap_ms=10570} | **txframe_uid=0, last_enq_user=0** |
| round412-a118fix20 | silent eapol_to_client=0 | mirrored=5 post_ok=5 post_committed=12 fallback_reposts=6 post_state clean | txframe_uid=0, last_enq_user=0 |
| round415-a118fix23 attempt1 | silent eapol_to_client=0 | mirrored=4 post_ok=4 post_committed=11 fallback_reposts=6 post_state clean | **txframe_uid=1, last_enq_user=1** (fix23 attach) |

The direct-post deciders are essentially identical across radiating and silent boots - they cannot
separate them.  The ONLY difference is fix23's station-user attachment (user=1 vs user=0), and fix23's
two attempts were both silent.  Hypothesis (lead): with user=AID the EAPOL mirror/mgmt carrier routes
the DATA-class frame to the per-user DP ring/user TXQ (wedged/boot-dependent) instead of the class-5
direct carrier that sometimes radiates with user=0 -> 0x0fff.

**Fix24 (controlled revert):** revert the fix23 station-user attachment for BOTH EAPOL carriers - the
class-5 direct mirror FIFO entry (back to protected-frames-only user, unprotected EAPOL posts with
user 0 -> 0x0fff) and the fix22 mgmt-path EAPOL carrier (call site passes 0u; `hp.user_id = user_id`
retained as plumbing).  This restores the **exact fix17/fix21d carrier behavior that radiated in rounds
405/407/409**.  The fix23 deciders are KEPT and now report 0: `mgmt_eapol: ... body_bad=%u user=%u`
(user=0) and the direct-eapol `last_enq_user=0` / `txframe_uid=0`, so the fire can confirm the revert.
Everything else stays: A27 fills (mgmt + initial/re-posts), host-SME gate, body-sanity guards, bounded
3-attempt pre-commit retries, A115 committed-safe, fix17 extended bounded re-posts (3/frame, max 6/fire),
mgmt_ctl_parity/params 111, no extra firmware/register writes.

## 1. Expected first-fire reads (round416, repeat attempts allowed)

1. **Revert confirmed:** direct-eapol `txframe_uid=0 last_enq_user=0` and
   `mgmt_eapol: posts>0 ... body_bad=0 user=0` in the msg1 window (fix23 showed 1/1 there).
2. **Radiation (boot-dependent):** A69 `eapol_to_client>=1` with a 153-B FromDS EAPOL to the client;
   client logs **EAPOL-Key msg 1/4** and sends msg2.  Since radiation is boot-dependent (405/407/409
   radiated; 400/401/402/404/406/408/412/414/415 did not), the fire plan allows repeat attempts and
   compares the user=0 revert boots against fix23's two silent attempts.
3. hostapd receives msg2 -> **msg 3/4**; 4-way completes -> **AP-STA-CONNECTED**, **AUTHORIZED
   found=1**, client **CTRL-EVENT-CONNECTED**, A69 protected mgmt.
4. Discrimination: user=0 restored but still no air across repeats => the class-5 carrier's radiation is
   post-state/boot dependent (compare the post_state ring/ready_ms/ap_ms values across radiating vs
   silent boots, as in the fix17/round409 reference); air + client ignores => PMKSA desync (wrapper
   loop).  If a later boot radiates with user=0, keep this shape; do not re-attach the user.

## 2. Implementation (patch 0088: 18 files, +2228/-113 lines, 89 hunks)

* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host userspace AP-SME mode, provisioning, lifecycle, deciders (fixes 1..17).
* hi5622_mgmt_logic.h/.c: per-frame `ctl_fill`; builder fill condition; exact 0x01F3 decode;
  fill/body guards (fix14b/fix21d).
* hi5622_mgmt.c/.h: host-SME gate; body sanity; mgmt_fill/mgmt_eapol short lines; fix22 EAPOL carrier
  with the fix24 revert (user 0) and the user decider.
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h: class-5 EAPOL mirror with A27 fill,
  fix17 extended bounded re-posts, post-time state deciders; fix24 reverts the mirror user attach.
* hi5622_frames_api.h + hi5622_vapscan_provider.c: ctl_fill passthrough.
* No new parameter; params 111; no extra firmware/register writes.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **a3ab43c8714b55f363e2bcd16415853deae5b8202a23de905e699531e0737855 2288888 B**
  deploy   **0e314bc66e20d880b23cb0fbae1566d062f06101290340e27e60b0877bc004ac  709996 B**
* KAT: 28/28 blocks PASS; A68 **77/77** (fix24 guard: fix23 user attach reverted to user=0 on both
  carriers, deciders kept; fix22 vector intact), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 128,396 B, 3087 lines, 89 hunks, 18 files, +2228/-113; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix24/.

## 4. Pins

new module  a3ab43c8714b55f363e2bcd16415853deae5b8202a23de905e699531e0737855 2288888 B 111 params
new deploy  0e314bc66e20d880b23cb0fbae1566d062f06101290340e27e60b0877bc004ac  709996 B
patch 0088  284cc88ea4ccf1ba66cb3025a205e209ace0820b1dfcbcd779138ce826f1254d 128396 B
            3087 lines 89 hunks 18 files +2228/-113
KAT 28/28 (A68 77/77; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
