# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round415/fix23; module 48c60d69)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **48c60d69...** (2,288,668 B, 111 params); strip-debug deploy
**3626ba85...** (709,928 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **c1562f7d...**, 128,136 B / 3086 lines / 89 hunks / 18 files, +2225/-114).

## 0. Round414 smoke evidence and this amendment

Round414 smoke (fix22): A28 MGMT EAPOL `mgmt_eapol: posts=4 ok=4 committed=4 fail=0 retries=0
body_bad=0`; A28 MGMT FILL `posts=15 body_bad=0 auth=2 assoc=1 other=12`; A69 **eapol_to_client=0**
(no 153-B FromDS EAPOL to the client), auth_to_client=2 vs auth_from_client=20; hostapd capture
43,836 B (assoc + "RSN: Message 1/4 PMKID from SAE").  So the mgmt-path EAPOL carrier commits but the
MAC does not emit the DATA-shape frame, while mgmt-class frames radiate.

**State comparison (task 1):**
* The in-driver WPA2 accepted line and the host-SME path post the SAME per-station firmware context at
  assoc: g0-id7 user_add, then 0x07D2 asoc states 1 and 3 (HSOP_ASOC_STATE_ASSOC=1,
  HSOP_ASOC_STATE_FT=3), the per-user cfg family, rate-vector cfg and rate-context init (A118 fix2/3/5).
  No additional "authorized"/data-enable 0x07D2 state exists in the decoded family to add (the firmware
  worker writes body[2] to user+0x3d; states 1/3 are the only decoded ones).
* The functional difference is the **station firmware USER attached to the TX**:
  - the WPA2 accepted line's radiated msg1 went through the DP path where `tx_user = station AID`
    (A34 per-user queue; the known-good attempt7 capture shows `A55 DIRECT-EAPOL ... user=2`);
  - the host-SME class-5 EAPOL mirror set its user ONLY for PROTECTED frames (A70 rule) - unprotected
    msg1 got user 0, which the builder maps to **0x0fff (no user context)**; the mgmt-path EAPOL carrier
    (fix22) also hard-coded user 0.  A DATA-class frame without the station user context is not emitted
    by the MAC for this firmware; mgmt-class frames do not need it.  This is exactly the
    attempt7-vs-host-SME difference (item 3 of the task).

**Fix23:** attach the bound station firmware user (AID) to the unprotected unicast EAPOL carriers:
* the class-5 mirror FIFO entry now stores `d->peer_user` for unprotected unicast EAPOL too (was only
  for protected frames), so the mirror builds with `p.user_id = station user` (was 0 -> 0x0fff);
* the mgmt-path EAPOL carrier takes a `user_id` argument and sets `hp.user_id` from the same bound user;
* deciders: the short line is now
  `mgmt_eapol: posts=%u ok=%u committed=%u fail=%u retries=%u body_bad=%u user=%u`
  (user = AID used), and the direct-eapol row's `last_enq_user` becomes the same nonzero station user.
* everything else from fix21/21b/21c/21d/22 is unchanged (per-frame ctl_fill, host-SME gate, body-sanity
  guard, bounded 3-attempt pre-commit retries, committed-safe A115, class-5 fill/re-post policy,
  mgmt_ctl_parity/params, no extra firmware/register writes).

## 1. Expected first-fire reads (round415, in order)

1. `data-tx a34 eapol{user=<AID> ...}` / direct-eapol `last_enq_user=<AID> last_enq_len=153` and
   `mgmt_eapol: posts>0 ok>0 committed>0 fail=0 body_bad=0 **user=<AID>**` during the msg1 window -
   the EAPOL carriers now carry the station user (AID) rather than 0.
2. **A69: `eapol_to_client>=1`** with a 153-B FromDS EAPOL to the client; client logs **EAPOL-Key
   msg 1/4** and sends msg2.
3. hostapd receives msg2 -> **msg 3/4**; 4-way completes -> **AP-STA-CONNECTED**, **AUTHORIZED
   found=1**, client **CTRL-EVENT-CONNECTED**, A69 protected mgmt.
4. Discrimination: user=0 still => `d->peer_bound/peer_user` not set at msg1 (station lifecycle
   churn; check a34 peer_gate and the add/remove timing); user=<AID> but no air on either carrier =>
   the firmware user context exists but the DATA-class TX path still refuses pre-4-way (next: decode the
   firmware data-class consumer/per-user TXQ state); air + client ignores => PMKSA desync (wrapper loop).

## 2. Implementation (patch 0088: 18 files, +2225/-114 lines, 89 hunks)

* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host userspace AP-SME mode, provisioning, lifecycle, deciders (fixes 1..17).
* hi5622_mgmt_logic.h/.c: per-frame `ctl_fill`; builder fill condition
  `hi5622_mgmt_ctl_parity || p->ctl_fill`; exact 0x01F3 decode; fill/body guards.
* hi5622_mgmt.c/.h: host-SME gate; body sanity; `mgmt_fill`/`mgmt_eapol` short status lines;
  fix22 mgmt-path EAPOL carrier with **fix23 station user** (`user_id` argument).
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h: direct EAPOL mirror (class-5) with A27 fill,
  extended bounded re-posts, post-time state deciders; **fix23: unprotected unicast EAPOL mirrors carry
  the bound station user**.
* hi5622_frames_api.h + hi5622_vapscan_provider.c: `ctl_fill` passthrough.
* No new parameter; params 111; no extra firmware/register writes.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **48c60d69351d119bb7fab1f30d1609c12d911f70a653fa234c436456d525186a 2288668 B**
  deploy   **3626ba850cd5b8ca01276189c4071f72453b0c143a3ddf44279fa73d92bc5658  709928 B**
* KAT: 28/28 blocks PASS; A68 **77/77** (fix22 vector + new A118-fix23 guard: station user on both
  EAPOL carriers, mgmt_eapol user decider), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 128,136 B, 3086 lines, 89 hunks, 18 files, +2225/-114; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix23/.

## 4. Pins

new module  48c60d69351d119bb7fab1f30d1609c12d911f70a653fa234c436456d525186a 2288668 B 111 params
new deploy  3626ba850cd5b8ca01276189c4071f72453b0c143a3ddf44279fa73d92bc5658  709928 B
patch 0088  c1562f7df0645ea9f7e27491033f7396cd9875077ff22a87365f6c94b1debc82 128136 B
            3086 lines 89 hunks 18 files +2225/-114
KAT 28/28 (A68 77/77; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.

## 5. Recommendation to the lead

Fix23 is a small additive change on top of fix22 (station user attached to the two EAPOL carriers +
deciders; everything else unchanged) and the full package is built/tested/patched.  Recommend:
(a) keep the staged round414 **fix22** package intact as the fallback comparison boot;
(b) audit and fire **fix23 (48c60d69)** as round415 - it subsumes fix22 and adds the one measured
difference (user=2 vs user=0); if audit bandwidth prefers the staged fix22 boot first, fix23 can follow
immediately in the same session without blocking.  Either way the class-5/mgmt EAPOL deciders
(post_state + user) make the radiating vs non-radiating comparison explicit.
