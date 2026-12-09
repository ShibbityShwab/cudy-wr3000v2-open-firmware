# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round413/fix21; module 4989b0b3)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **4989b0b3...** (2,285,420 B, 111 params); strip-debug deploy
**3f82f69e...** (707,652 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **56759b7c...**, 118,751 B / 2856 lines / 88 hunks / 18 files, +2006/-112).

## 0. Evidence and this amendment

Round412 smoke (fix20) A69 census (monitor-sniff.log A50MON tag=end): frames=188 beacons=120
ap_beacons=43 data=1 fromds=1 eapol_to_client=0 **mgmt_to_client=33 auth_to_client=2
auth_from_client=20 assocresp_to_client=0 our_bss_mgmt=34**; the box log shows hostapd posted EAPOL
msg1 4x but the client never associated.  I.e. the host-SME MGMT TX path (nl80211 mgmt_tx -> HCC g0-id6
carrier) is lossy exactly the way the EAPOL direct mirror was before the A27 vendor class fill made it
radiate (round405 A69 eapol_to_client=1).

**Fix21:** apply the SAME A27 g0-id6 vendor TX-control class fill (ctl[4]=0x01, ctl[5]=(frame[0]>>4)&0x0f)
to the **host-SME MGMT TX path** (auth/assoc/SAE-response frames) - **ap_mlme=2 host-SME mode only**:
* the fill is a per-frame parameter (`himg_tx_params.ctl_fill` / `hi5622_mgmt_tx_params.ctl_fill`)
  passed through the provider bridge into the shared builder, so **mgmt_ctl_parity stays 0** and the
  accepted line's wire bytes are unchanged at parity 0 (the builder applies the fill when
  `hi5622_mgmt_ctl_parity || p->ctl_fill`).  The EAPOL direct mirror has its own copy of the fill, so
  its behavior is unchanged.
* body-sanity guard: after the build, the frame region at HIMG_MGMT_TX_FRAME_OFF is compared against
  the caller's MPDU buffer; only the 48-byte vendor ctl block may change (`mgmt_fill_body_bad` must stay
  0).  Rate-limited dmesg line `mgmt_tx host-SME vendor class fill ctlfill=... subtype=... len=...
  body_bad=... (ctl[4]=ct l[5]=...)`.
* deciders in the cfg80211 status `mgmt:` row: **`mgmt_fill{posts=%u initial=%u body_bad=%u}`**.
* bounded/committed-safe: the existing 3-attempt pre-commit retry and A115 committed-no-retry rule are
  untouched; no new retry loop; no extra firmware/register writes.

## 1. Expected first-fire reads (round413-a118fix21, in order)

1. **mgmt:** row shows `mgmt_fill{posts>0 initial>0 body_bad=0}` during the SAE/auth window, plus the
   dmesg fill lines for auth/assoc/SAE-response subtypes (`subtype=0x0b` SAE commit/confirm,
   `0x00` assoc response, etc.).
2. **A69 census should shift:** `auth_to_client` rises towards `auth_from_client` (round412: 2 vs 20;
   expect the SAE response frames on air now); `assocresp_to_client>0`; `our_bss_mgmt` consistent.
3. **Client SAE completes** and sends assoc; hostapd authorizes.  Then the EAPOL chain: msg1 on air
   (EAPOL mirror path unchanged, class fill already proven round405/407), client logs EAPOL-Key msg 1/4
   + sends msg2, hostapd sends **msg 3/4**, 4-way completes -> hostapd **PTKINITDONE / AP-STA-CONNECTED**,
   change **AUTHORIZED found=1**, client **CTRL-EVENT-CONNECTED**, A69 protected mgmt.
4. Discrimination: `mgmt_fill_posts=0` => host-SME gate not reached (check ap_mlme=2 + mgmt_tx=1);
   `mgmt_fill_body_bad>0` => sanity regression (must be 0); fill present but auth_to_client still low
   => the mgmt carrier has the same boot-dependent post-state issue as EAPOL (compare the round409
   post-state deciders); assoc responses on air but client still resets => client-side PMKSA desync
   (wrapper loop).

## 2. Implementation (patch 0088: 18 files, +2006/-112 lines, 88 hunks)

* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  as in fixes 1..17 (host userspace AP-SME mode, provisioning, lifecycle, deciders).
* hi5622_mgmt_logic.h/.c: per-frame `ctl_fill` field; builder applies the A27 fill when
  `hi5622_mgmt_ctl_parity || p->ctl_fill` (body copy unchanged); exact 0x01F3 decode + fill/body guard.
* hi5622_mgmt.c: host-SME gate sets `p.ctl_fill`; post-build body sanity + `mgmt_fill` deciders + dmesg.
* hi5622_frames_api.h + hi5622_vapscan_provider.c: `ctl_fill` parameter passthrough.
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h: direct EAPOL mirror with A27 fill on
  initial + extended bounded re-posts, post-time state deciders (fix17), shared diag struct.
* No new parameter; params 111; no extra firmware/register writes.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **4989b0b34f0f425f8c5f5e9fc0988a7e0411aa87f0b73d0164a65b28a04e2f29 2285420 B**
  deploy   **3f82f69e9a9948ffd26f3b2985e2b00cfb08fca779b3c98e13e0c2071616cdba  707652 B**
* KAT: 28/28 blocks PASS; A68 **74/74** (new A118-fix21 vector: builder with per-frame ctl_fill ->
  ctl[4]=1/ctl[5]=subtype class with body unchanged; plain (fill off, parity 0) -> ctl 0; parity=1 path
  still works; source guard for the host-SME gate, body sanity and deciders), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 118,751 B, 2856 lines, 88 hunks, 18 files, +2006/-112; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix21/.

## 4. Pins

new module  4989b0b34f0f425f8c5f5e9fc0988a7e0411aa87f0b73d0164a65b28a04e2f29 2285420 B 111 params
new deploy  3f82f69e9a9948ffd26f3b2985e2b00cfb08fca779b3c98e13e0c2071616cdba  707652 B
patch 0088  56759b7c315dcc0a372982777a3a839c636111d2f89a7a1c4b1f6a9bef9489f3 118751 B
            2856 lines 88 hunks 18 files +2006/-112
KAT 28/28 (A68 74/74; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
