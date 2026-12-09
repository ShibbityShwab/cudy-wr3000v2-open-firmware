# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round413/fix21c; module 3e23a8a4)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **3e23a8a4...** (2,285,544 B, 111 params); strip-debug deploy
**3e27fb94...** (707,744 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **5b23dc32...**, 119,113 B / 2867 lines / 88 hunks / 18 files, +2017/-113).

## 0. Evidence and this amendment

Round412 smoke (fix20) A69 census: frames=188 beacons=120 ap_beacons=43 data=1 fromds=1
eapol_to_client=0 **mgmt_to_client=33 auth_to_client=2 auth_from_client=20 assocresp_to_client=0
our_bss_mgmt=34** - the host-SME MGMT TX path is lossy like the EAPOL mirror was before the A27 class
fill (round405 eapol_to_client=1).

**Fix21** applied the SAME A27 g0-id6 vendor class fill (ctl[4]=0x01, ctl[5]=(frame[0]>>4)&0x0f) to the
host-SME MGMT TX path: per-frame `ctl_fill` parameter through the provider bridge, builder fills when
`hi5622_mgmt_ctl_parity || p->ctl_fill` (parity stays 0 on the accepted line), host-SME gate sets it
(ap_mlme=2 only), body-sanity guard (`mgmt_fill_body_bad`), rate-limited dmesg, deciders.

**Fix21b:** the deciders were appended to the LONG cfg80211 `mgmt:` row (already truncated in the A28
capture), so they were invisible; they are now emitted as their own short line

    mgmt_fill: posts=%u initial=%u body_bad=%u

**Fix21c (this amendment):** the fix21b line was appended AFTER the very long mgmt row, but the
cfg80211 status buffer is near-full by then, so the line was skipped/empty in the A28 capture (box-out
A28 MGMT FILL was empty even in the fix21b smoke).  The `mgmt_fill:` scnprintf now runs **FIRST**,
before the long mgmt row, so it always fits; the long row is appended only if room remains.  Everything
else from fix21/fix21b is unchanged (per-frame ctl_fill routing, host-SME gate, body-sanity guard,
rate-limited dmesg, parity/params, KAT vector).

## 1. Expected first-fire reads (round413, in order)

1. **`mgmt_fill: posts>0 initial>0 body_bad=0`** emitted FIRST in the cfg80211 status (own short line,
   always fits now) and the dmesg fill lines for auth/assoc/SAE-response subtypes.
2. **A69 census shift:** `auth_to_client` rises towards `auth_from_client` (round412: 2 vs 20);
   `assocresp_to_client>0`; `our_bss_mgmt` consistent.
3. **Client SAE completes** and associates.  Then the EAPOL chain (mirror path unchanged): msg1 on air,
   client logs EAPOL-Key msg 1/4 + sends msg2, hostapd msg 3/4, 4-way -> **AP-STA-CONNECTED**,
   **AUTHORIZED found=1**, client **CTRL-EVENT-CONNECTED**, A69 protected mgmt.
4. Discrimination: `mgmt_fill_posts=0` => host-SME gate not reached; `body_bad>0` => sanity regression
   (must be 0); fill present but auth_to_client still low => boot-dependent post-state issue (compare the
   round409 post-state deciders); assoc on air but client resets => client PMKSA desync (wrapper loop).

## 2. Implementation (patch 0088: 18 files, +2017/-113 lines, 88 hunks)

* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host userspace AP-SME mode, provisioning, lifecycle, deciders (fixes 1..17).
* hi5622_mgmt_logic.h/.c: per-frame `ctl_fill`; builder fill condition
  `hi5622_mgmt_ctl_parity || p->ctl_fill`; exact 0x01F3 decode + fill/body guard.
* hi5622_mgmt.c: host-SME gate sets `p.ctl_fill`; post-build body sanity; counters
  `mgmt_fill_posts/initial/body_bad`; **fix21c: own short status line emitted FIRST**; rate-limited
  dmesg.
* hi5622_frames_api.h + hi5622_vapscan_provider.c: `ctl_fill` passthrough.
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h: direct EAPOL mirror with A27 fill on the
  initial post and extended bounded re-posts (3/frame, 6/fire), post-time state deciders (fix17).
* No new parameter; params 111; no extra firmware/register writes; existing bounded retry semantics kept.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **3e23a8a4b9e849609a931d64a6038a8a32e0b133992dffc3500778bc03504dbf 2285544 B**
  deploy   **3e27fb941dc35cf3482daf88502113a94ce1a1cd2c4d6d8da7b3eaf0dd977353  707744 B**
* KAT: 28/28 blocks PASS; A68 **74/74** (fix21 fill vector kept; guard now also pins the fix21c
  emit-first ordering marker), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 119,113 B, 2867 lines, 88 hunks, 18 files, +2017/-113; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix21c/.

## 4. Pins

new module  3e23a8a4b9e849609a931d64a6038a8a32e0b133992dffc3500778bc03504dbf 2285544 B 111 params
new deploy  3e27fb941dc35cf3482daf88502113a94ce1a1cd2c4d6d8da7b3eaf0dd977353  707744 B
patch 0088  5b23dc320d609a9b4b5181ae8a285ca63800535d9f1f95d4af292a48a98f3bc5 119113 B
            2867 lines 88 hunks 18 files +2017/-113
KAT 28/28 (A68 74/74; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
