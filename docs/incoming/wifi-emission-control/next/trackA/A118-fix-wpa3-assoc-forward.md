# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round424/fix32; module 8c21dbf5)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **8c21dbf5...** (2,298,180 B, 111 params); strip-debug deploy
**365b68d7...** (715,036 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **0179408e...**, 144,546 B / 3487 lines / 96 hunks / 20 files, +2560/-119).

## 0. Round423 fire evidence and this amendment

**Round423 fire 1:** the client completed **SAE auth AND association** (hostapd:
hostapd_new_assoc_sta reschedule ap_handle_timer, mgmt::assoc_req, association request
STA=14:ac:60:46:83:9d capab_info=0x1431 listen_interval=5 seq_ctrl=0x40) and hostapd sent **EAPOL
Message 1/4 PMKID from SAE x4** - but **A69 eapol_to_client=0** (the class-5 direct EAPOL data
carrier was silent that boot) and the client looped after DEL_STATION.  **Fire 3:** AP healthy
(ap_ready=1, ap_beacons=194) but same silent carrier (eapol_to_client=0, auth_to_client=4 vs
auth_from_client=65).  On the radiating boot (round416 attempt2) A69 saw eapol_to_client=2
fromds_client=2 min=max=155 with mgmt_eapol posts=5 ok=4 committed=4 user=0 and direct-eapol
post_ok=5 post_committed=11 fallback_reposts=6 - the post-level deciders are identical between
radiating and silent boots, so the difference is firmware/MAC DATA-class TX state or burst coverage.

**Fix32 (bounded levers, no decode-dependent behaviour change):**
1. **Extended bounded data-class re-post schedule:** the per-fire bounded extra-transmission budget
   for the EAPOL msg1/msg3 direct carrier is raised from 6 to **12** (still max 3 re-posts per frame,
   spaced 20/50/50 ms, committed-safe - never a re-commit after A115 committed, no unbounded loop).
   A hostapd msg1 burst (4-5 frames) can now be covered within one fire.
2. **DATA-class TX-state deciders sampled at each direct post:** the direct-eapol row now carries
   `e2e{ring=%u/%u done=%u ev=%u}` = the bound-user DP MSDU ring rptr/wptr, the TX-done count and
   the D2H 0x01F3 event count at the last direct post - so a radiating vs silent boot can be separated
   from box-out alone (the existing txclass line keeps the boot-class values).
3. Everything else retained unchanged: fix21-31 behavior (fills, host-SME gate, body guards, bounded
   retries, A115, fix17 re-post loop, EAPOL carriers user=0, fix26 G18 retry/txclass, fix27 mgmt dup,
   fix28/30 green_ap CLASS A arm), params 111, no extra firmware/register writes beyond the bounded
   posts/read-only reads; the arm still uses `hi5622_frame_post_phase` (29-frame-post census kept).

## 1. Expected first-fire reads

1. **Coverage:** direct-eapol `fallback_reposts` may reach up to 12 per fire during the hostapd msg1
   burst (`repost_later` rises); the posts are bounded and committed-safe.
2. **Radiating vs silent separation:** the new `e2e{ring=../.. done=.. ev=..}` values at the msg1
   window on a radiating boot vs silent boot - compare with the round416 attempt2 reference
   (radiating: post_ok=5 post_committed=11 fallback_reposts=6) and round423 fire 3 (silent).
3. **Radiation:** A69 eapol_to_client>=1 with a 153-B FromDS EAPOL (round416: min=max=155); client
   logs EAPOL-Key msg 1/4 and sends msg2.
4. **4-way:** hostapd receives msg2 and sends msg 3/4 -> AP-STA-CONNECTED, AUTHORIZED found=1, client
   CTRL-EVENT-CONNECTED, then A69 protected mgmt.
5. Discrimination: if e2e ring/done advance only on radiating boots, the MAC user-ring consumer is the
   boot-class factor; if e2e values match across boots, the difference is upstream of the driver
   samples (firmware TXQ/DDM selection - next decode), and the 12/fire budget is the delivery
   probability lever.

## 2. Implementation (patch 0088: 20 files, +2560/-119 lines, 96 hunks)

* hi5622_data_tx.c/.h (fix32): HDTX_MIRROR_FALLBACK_MAX 6 -> 12 (bounded, committed-safe),
  post_ring_rptr/wptr/post_done/post_ev sampled at every committed direct post,
  getter/row fields; all earlier mirror behavior unchanged.
* hi5622_mgmt*.c/.h: ctl_fill builder, guards, mgmt_fill/mgmt_eapol/mgmt_dup lines, mgmt-path EAPOL
  carrier (user=0), bounded mgmt delivery duplication (fix27).
* hi5622_scan.c/.h: fix26 G18 retry + txclass, fix28/30 CLASS A green_ap arm (bounded 2 attempts).
* hi5622_data_tx.c + h2d_send.c + frame-post/frames-api/vapscan/band-start modules: class-5 mirror,
  re-posts, dir deciders, arm builder.
* No new parameter; params 111; no extra firmware/register writes beyond the bounded posts/reads.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **8c21dbf5ec2c6f02937717c426e1d15a3d6052ee8770c6e8994055ac4353dced 2298180 B**
  deploy   **365b68d7ce58fa762634a2043784e058da8486ae4c444e4b09f169056ad94792  715036 B**
* **FULL `run-kat.sh` all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks `KAT: PASS`, 0 FAIL**
  (log build/audit/a118fix32/fullkat.log); **TrackA-5 stock_setmac_once 87/87 PASS** (29-call-site
  census held); A68 **82/82** (new fix32 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 144,546 B, 3487 lines, 96 hunks, 20 files, +2560/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix32/.

## 4. Pins

new module  8c21dbf5ec2c6f02937717c426e1d15a3d6052ee8770c6e8994055ac4353dced 2298180 B 111 params
new deploy  365b68d7ce58fa762634a2043784e058da8486ae4c444e4b09f169056ad94792  715036 B
patch 0088  0179408e4d9fdaaefe2ce653f8115d29fe513d42fffdb9300d2acee48762b975 144546 B
            3487 lines 96 hunks 20 files +2560/-119
KAT full 28/28 exit 0 (A68 82/82; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; wifi-band1-start TABLES T1/T2/T5 (CA 0x4AF0C, key 0x0242); firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
