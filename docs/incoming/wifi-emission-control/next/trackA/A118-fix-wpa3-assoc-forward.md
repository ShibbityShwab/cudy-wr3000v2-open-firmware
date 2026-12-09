# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round414/fix22; module 17058576)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **17058576...** (2,288,736 B, 111 params); strip-debug deploy
**0558e820...** (709,964 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **1ba42bb8...**, 126,872 B / 3058 lines / 88 hunks / 18 files, +2206/-113).

## 0. Round413 fire evidence and this amendment

The round413 fire (fix21d) proved the **host-SME MGMT TX path works**:
* `mgmt_fill: posts=15 initial=15 body_bad=0 auth=2 assoc=2 action=0 other=11` (own short line) -
  the A27 g0-id6 class fill applies to the mgmt frames and the fix21d body guard is clean;
* A69: `auth_to_client=2` (the SAE auth responses and assoc response radiate; hostapd logs
  **Frame TX status ack=1**), `our_bss_mgmt` consistent;
* hostapd processes the association: **hostapd_new_assoc_sta**, sends **EAPOL msg1 "RSN: Message 1/4
  PMKID from SAE"**, and the client-side DEL_STATION is host-only (mode-2 semantics);
* but **A69 `eapol_to_client=0`** - the msg1 DATA frames still do not radiate, even though the
  class-5 direct mirror commits (post-state deciders from round409/412 unchanged).

**Fix22:** route the host-SME-protected EAPOL msg1 (and msg3 if present) through the **PROVEN MGMT TX
path** instead of relying only on the class-5 data mirror.  When the data-tx direct-mirror work sees an
unprotected unicast EAPOL MPDU in **ap_mlme=2 host-SME mode**, it additionally posts the SAME 153-byte
FromDS data MPDU through `hi5622_mgmt_tx_eapol_host_sme()`:
* built with `himg_build_hcc_mgmt_tx_data()` (the g0-id6 data variant) with the **A27 class fill**
  (`ctl[4]=0x01`, `ctl[5]=(frame[0]>>4)&0x0f` = data class 0) - the same control-block shape that made the
  auth/assoc responses and the earlier EAPOL fallback re-posts radiate;
* posted through the same fail-closed `hi5622_frame_post_phase()` carrier as .mgmt_tx, with **bounded
  3-attempt pre-commit retries** and **A115 committed-never-retried** - no unbounded retry loop;
* **body-sanity guarded** with `himg_tx_ctl_fill_body_ok()`: only the 48-byte vendor ctl block may
  differ; the EAPOL bytes (LLC/SNAP 0xaaaa at frame offset 24) must be identical
  (`eapol_body_bad` must stay 0);
* deciders on their own short cfg80211_status line (emitted before the long mgmt row, fix21c rule):

      mgmt_eapol: posts=%u ok=%u committed=%u fail=%u retries=%u body_bad=%u

  plus a rate-limited dmesg line.  The existing class-5 direct mirror + extended bounded re-post
  fallback (fix17) stays unchanged as the second carrier; mgmt_ctl_parity/params untouched; no extra
  firmware/register writes.

## 1. Expected first-fire reads (round414, in order)

1. `mgmt_eapol: posts>0 ok>0 committed>0 fail=0 retries<...> body_bad=0` during the hostapd msg1 window
   (the EAPOL MPDU posted through the mgmt carrier); the class-5 mirror deciders keep their usual values
   (second carrier).
2. **A69: `eapol_to_client>=1`** with a 153-B FromDS EAPOL frame to the client (this is the gap the fire
   must close) and `fromds_client_min=max=153`; the client logs **EAPOL-Key msg 1/4** and sends msg2.
3. hostapd receives msg2 and sends **msg 3/4**; the 4-way completes: hostapd **PTKINITDONE /
   AP-STA-CONNECTED**, change **AUTHORIZED found=1** (A104 repost), client **CTRL-EVENT-CONNECTED**,
   then A69 protected mgmt.
4. Discrimination: `mgmt_eapol_posts=0` => call site not reached (host-SME gate/association state);
   `body_bad>0` => EAPOL bytes corrupted (must be 0); posts>0 committed>0 but no air => even the mgmt
   carrier's post state is boot-dependent for data-shape frames (compare the direct-eapol post_state
   deciders and the mgmt ack evidence); air but client ignores msg1 => client PMKSA desync (wrapper
   restart loop).

## 2. Implementation (patch 0088: 18 files, +2206/-113 lines, 88 hunks)

* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host userspace AP-SME mode, provisioning, lifecycle, deciders (fixes 1..17).
* hi5622_mgmt_logic.h/.c: per-frame `ctl_fill`; builder fill condition
  `hi5622_mgmt_ctl_parity || p->ctl_fill`; exact 0x01F3 decode; fill/body guards (fix14b/fix21d).
* hi5622_mgmt.c/.h: host-SME gate sets `p.ctl_fill`; body sanity; mgmt_fill + **fix22
  `hi5622_mgmt_tx_eapol_host_sme()`** (g0-id6 data carrier with A27 fill, bounded 3-attempt post,
  committed-safe, body guard) + `mgmt_eapol` deciders/dmesg.
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h: direct EAPOL mirror (class-5) with A27
  fill on the initial post and extended bounded re-posts (3/frame, 6/fire), post-time state deciders
  (fix17); **fix22 call site** in the mirror work (host-SME gate).
* hi5622_frames_api.h + hi5622_vapscan_provider.c: `ctl_fill` passthrough.
* No new parameter; params 111; no extra firmware/register writes.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **170585763cf66457f01d323a4396858acad0e06d2d192bf7db366fc2d98d058e 2288736 B**
  deploy   **0558e820ec8f116bef8a481122185c42c527e90a4655a13bfab313bd65e2d690  709964 B**
* KAT: 28/28 blocks PASS; A68 **76/76** (new A118-fix22 vector: a real 153-byte FromDS EAPOL data
  MPDU builds through the data builder with the fill on, keeps every frame byte and LLC 0xaaaa at 24,
  data class ctl[5]=0; plain build without fill; source pins for the host-SME gated call, bounded
  retries, committed-safe branch and the mgmt_eapol line), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 126,872 B, 3058 lines, 88 hunks, 18 files, +2206/-113; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix22/.

## 4. Pins

new module  170585763cf66457f01d323a4396858acad0e06d2d192bf7db366fc2d98d058e 2288736 B 111 params
new deploy  0558e820ec8f116bef8a481122185c42c527e90a4655a13bfab313bd65e2d690  709964 B
patch 0088  1ba42bb83256c9fe9a9ffe280b16f31bd3c43bfa377109cf0c176af4db011e8f 126872 B
            3058 lines 88 hunks 18 files +2206/-113
KAT 28/28 (A68 76/76; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
