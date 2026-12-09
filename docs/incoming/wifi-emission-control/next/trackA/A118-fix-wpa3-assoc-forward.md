# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round413/fix21d; module 71ed72f3)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **71ed72f3...** (2,285,184 B, 111 params); strip-debug deploy
**213aed15...** (708,180 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **cc2d2343...**, 121,485 B / 2929 lines / 88 hunks / 18 files, +2079/-113).

## 0. Evidence and this amendment

Round412 smoke (fix20) A69 census: frames=188 beacons=120 ap_beacons=43 data=1 fromds=1
eapol_to_client=0 mgmt_to_client=33 **auth_to_client=2 auth_from_client=20 assocresp_to_client=0**
our_bss_mgmt=34 - the host-SME MGMT TX path is lossy like the EAPOL mirror was before the A27 class fill
(round405 eapol_to_client=1).

**Fix21** applied the SAME A27 g0-id6 vendor class fill (ctl[4]=0x01, ctl[5]=(frame[0]>>4)&0x0f) to the
host-SME MGMT TX path (per-frame `ctl_fill` through the provider bridge; builder fills when
`hi5622_mgmt_ctl_parity || p->ctl_fill`; parity stays 0; host-SME ap_mlme=2 gate; body-sanity guard;
rate-limited dmesg).  **Fix21b/21c:** deciders emitted as their own short line, BEFORE the long mgmt row
so they fit the cfg80211 status buffer.  **Fix21c smoke result: `mgmt_fill: posts=14 initial=14
body_bad=1`** - the fill works on 14 mgmt frames, and the guard counted ONE mismatch.

**Fix21d (this amendment):** the mismatch is the **protected robust mgmt frame false positive**: for a
PMF robust frame (protect=1) the builder legitimately sets the Protected bit in the wire copy
(frame[1] |= 0x40; the 16-byte MMIE is appended later by the firmware/MAC, not in this wire), while the
guard compared all `params->len` bytes.  The guard is now a portable, host-KATed helper
`himg_mgmt_fill_body_ok()` that:
* compares the whole frame region against the caller's MPDU,
* allows exactly the Protected-bit difference for protect=1 frames (and requires it),
* still rejects any body/length mismatch (unprotected auth/assoc/SAE frames must have body_bad=0),
and the short status line now also carries **per-subtype fill counters**:
`mgmt_fill: posts=%u initial=%u body_bad=%u auth=%u assoc=%u action=%u other=%u`
so the fire can confirm auth/SAE responses are among the filled posts (14 in the fix21c smoke).
Everything else from fix21/fix21b/fix21c is unchanged.

## 1. Expected first-fire reads (round413, in order)

1. **`mgmt_fill: posts>0 initial>0 body_bad=0 auth>0 assoc>0 ...`** (own short line, emitted first) -
   `auth` counts subtype 0x0b frames (SAE auth responses), `assoc` subtype 0x00/0x01; body_bad must be 0
   now (fix21d removes the protected-frame false positive).
2. **A69 census shift:** `auth_to_client` rises towards `auth_from_client` (round412: 2 vs 20);
   `assocresp_to_client>0`.
3. **Client SAE completes** and associates; then the EAPOL chain (mirror path unchanged): msg1 on air,
   client logs msg 1/4 + sends msg2, hostapd msg 3/4, 4-way -> **AP-STA-CONNECTED**, **AUTHORIZED
   found=1**, client **CTRL-EVENT-CONNECTED**, A69 protected mgmt.
4. Discrimination: body_bad>0 again => real body mismatch (inspect the dmesg subtype/len/protect);
   auth=0 while posts>0 => filled frames are not auth (check hostapd mgmt_tx classes); fill present but
   auth_to_client low => boot-dependent post-state issue (compare round409 post-state deciders).

## 2. Implementation (patch 0088: 18 files, +2079/-113 lines, 88 hunks)

* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host userspace AP-SME mode, provisioning, lifecycle, deciders (fixes 1..17).
* hi5622_mgmt_logic.h/.c: per-frame `ctl_fill`; builder fill condition
  `hi5622_mgmt_ctl_parity || p->ctl_fill`; exact 0x01F3 decode; fill/body guards incl. **fix21d
  `himg_mgmt_fill_body_ok()`** (protected-bit allowance).
* hi5622_mgmt.c: host-SME gate sets `p.ctl_fill`; fix21d body guard + per-subtype fill counters
  (auth/assoc/action/other); short `mgmt_fill:` status line emitted FIRST; rate-limited dmesg with
  subtype/len/protect/bad.
* hi5622_frames_api.h + hi5622_vapscan_provider.c: `ctl_fill` passthrough.
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h: direct EAPOL mirror with A27 fill on the
  initial post and extended bounded re-posts (3/frame, 6/fire), post-time state deciders (fix17).
* No new parameter; params 111; no extra firmware/register writes; bounded retry semantics kept.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **71ed72f3a9dbeaa9fd0eccf470cd5a002bff3d75c789dc51e11bf392a8a1c176 2285184 B**
  deploy   **213aed15d381f4bd1f3cc06b1e9b8b5b9b0307695cee7fd9401ed8548f644386  708180 B**
* KAT: 28/28 blocks PASS; A68 **75/75** (new A118-fix21d vector: protected robust frame with the
  builder-set Protected bit accepted; the same bit without protect=1 rejected; body mismatch and
  length<=24 rejected; guard + per-subtype counter source pins), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 121,485 B, 2929 lines, 88 hunks, 18 files, +2079/-113; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix21d/.

## 4. Pins

new module  71ed72f3a9dbeaa9fd0eccf470cd5a002bff3d75c789dc51e11bf392a8a1c176 2285184 B 111 params
new deploy  213aed15d381f4bd1f3cc06b1e9b8b5b9b0307695cee7fd9401ed8548f644386  708180 B
patch 0088  cc2d2343a802f4a1799318e7b58de7c7e10bb6cee3f6622ec078c7d8af23540c 121485 B
            2929 lines 88 hunks 18 files +2079/-113
KAT 28/28 (A68 75/75; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
