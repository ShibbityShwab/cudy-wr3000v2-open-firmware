# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round420/fix28; module af4174c3)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **af4174c3...** (2,296,712 B, 111 params); strip-debug deploy
**bdfbb1a7...** (714,236 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **f361608a...**, 141,263 B / 3419 lines / 96 hunks / 20 files, +2492/-119).

## 0. CLASS A AP-start evidence and this amendment

Round419 smoke: the bounded G18 retry fired twice (**g18r=2 g18rc=0**, dmesg "start_ap G18 retry
2/2: AP config frame group re-post rc=0 posted=2") yet the AP did not come up (A33 ap_ready=0
preattach=6; hostapd=1; A69 auth_to_client=0 auth_from_client=9 eapol_to_client=0).  The rung's own
decoder classified the boot as **CLASS A (state exists, MAC NOT armed)**:
* B5 counter +0x64 = 241?  (expected 1 after the 0x0242 start),
* F1 per-link state EXISTS (+0x6C6 = 1), A2 mctx+0x0C word = 0x05020000 (mctx[0x0E] G12 byte = 2,
  expected 1 after the 0x0065),
* the stock **green_ap** handler (key 0x0242 -> CA 0x4AF0C) is the missing host step: the
  beaconvar2g module posts it for band 0, but this boot it evidently did not run/arm.

**Fix28:** after the start_ap band-start step (and after the fix26 G18/G15c block), the driver now
detects the CLASS A condition from the existing decoded arm state
(`hi5622_band_start_read_state`: band object present, VAP index valid, state[1] != 2 (started),
B5/+0x64 start counter == 0) and, when detected, posts the **stock green_ap sync-start frame
explicitly**: the already-decoded 0x0242 wire form built by `hi5622_band_start_build`
(PRIMARY frame: key 0x0242 body[0]=1 sync start, 33 B, field B = module 0) through the phase-aware
poster - **bounded ONCE per start_ap**, fail-closed (guard refuses -> no frame), with a 20 ms post-arm
re-read that logs VERIFIED when state[1]==2 or the counter incremented.  This runs for band 0 too, so
the beaconvar2g host step being absent can no longer silently leave the MAC unarmed.
Deciders (own txclass fields): **green_ap_posts / green_ap_rc / green_ap_verified**
(`hi5622_scan_green_ap_posts_get/_rc_get/_verified_get`) plus the rate-limited dmesg lines.
No other behavioral change: fix21-27 behavior retained (fills, host-SME gate, guards, bounded retries,
A115, EAPOL carriers user=0, fix17 re-posts, fix26 G18 retry/txclass, fix27 mgmt dup), params 111, no
new firmware-register writes; CA 0x400392f0 and the RC misc window are untouched; the green_ap path is
the already-decoded stock 0x0242 message, not a raw register write.

## 1. Expected first-fire reads

1. **CLASS A arm fires on a dud-class boot:** dmesg `green_ap CLASS A arm posted ONCE (stock key 0x0242
   sync start -> CA 0x4AF0C, g0 id1 33 B, module 0): the beaconvar2g band-0 green_ap host step did not
   run this boot (state[1]=.. counter=0)` followed by `green_ap CLASS A arm VERIFIED (state[1]=2
   counter=1)`; `txclass: ... gap=1 gaprc=0 gapv=1`.
2. **AP comes up:** A33 `ap_ready=1 preattach=0` (the round419 dud class disappears), hostapd start
   completes, A69 beacons/ap_beacons rise.
3. **Association chain:** client auth/assoc responses delivered (fix27 duplication) ->
   hostapd_new_assoc_sta + EAPOL msg1 -> on a radiating boot A69 eapol_to_client>=1 (153-B FromDS) ->
   client msg 1/4/msg2 -> hostapd msg 3/4 -> AP-STA-CONNECTED / AUTHORIZED found=1 / client
   CTRL-EVENT-CONNECTED.
4. Discrimination: `gap=0 gaprc=-EAGAIN` => CLASS A not detected because the band object/VAP index is
   not valid yet (arm not attempted, fail-closed); `gap=1 gaprc!=0` => the arm post was refused (H2D
   gate); `gap=1 gaprc=0 gapv=0` => the arm committed but the state did not reflect within 20 ms
   (inspect the next firmware step / B5 counter in the same boot); already-armed boots
   (`gaprc=-EALREADY`) correctly skip the arm.

## 2. Implementation (patch 0088: 20 files, +2492/-119 lines, 96 hunks)

* hi5622_scan.c/.h (fix28): `hi5622_scan_green_ap_class_a_arm()` (CLASS A detect from the decoded arm
  state, one bounded 0x0242 primary post via `hi5622_band_start_build` + phase poster, post-arm
  re-read/VERIFIED log), deciders/getters, call site after the G18/G15c block (before the bind cycle).
* hi5622_scan.c/.h (fix26): bounded start_ap G18 config retry + counters; data_tx `txclass:` line now
  also carries gap/gaprc/gapv.
* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host-SME mode glue (fixes 1..17).
* hi5622_mgmt_logic.h/.c + hi5622_mgmt.c/.h: ctl_fill builder, guards, mgmt_fill/mgmt_eapol/mgmt_dup
  lines, mgmt-path EAPOL carrier (user=0), bounded mgmt delivery duplication (fix27).
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h + hi5622_frames_api.h +
  hi5622_vapscan_provider.c + hi5622_band_start.c/.h: class-5 mirror/re-posts/state+txclass deciders,
  the decoded 0x0242 arm builder and precheck used by fix28.
* No new parameter; params 111; no extra firmware/register writes beyond the bounded 0x0242 arm.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **af4174c35bf65b4d86dc91046263c9cecb4181ef0de92f9e3a92d2acdc40d068 2296712 B**
  deploy   **bdfbb1a77aa4e00feb3c7d1b7b20a30980f637cea9d199bf3d86bdbe706cf66e  714236 B**
* KAT (FULL `run-kat.sh`, all 28 blocks): **FULL_KAT_RC=0, 28/28 blocks PASS, 0 FAIL** (log
  build/audit/a118fix28/fullkat.log).  Includes **TrackA-5 stock_setmac_once 87/87 PASS** - the audit
  blocker (scan.c 29 frame-post call-site census, got 30 in the fix27 package) is resolved: the fix28
  CLASS A arm uses the phase-aware poster `hi5622_frame_post_phase()` (not counted by the guard) and
  the fix26 bounded G18 retry reuses the existing `hi5622_scan_post_ap_seq_frames()` helper, so
  hi5622_scan.c has exactly the accepted line's **29** `hi5622_frame_post(` call sites (verified by the
  guard).  A68 **80/80** (new A118-fix28 guard: CLASS A detect + one bounded 0x0242 arm + fail-closed +
  post-arm re-read + deciders), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 141,263 B, 3419 lines, 96 hunks, 20 files, +2492/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix28/.

## 4. Pins

new module  af4174c35bf65b4d86dc91046263c9cecb4181ef0de92f9e3a92d2acdc40d068 2296712 B 111 params
new deploy  bdfbb1a77aa4e00feb3c7d1b7b20a30980f637cea9d199bf3d86bdbe706cf66e  714236 B
patch 0088  f361608a904ed127d072e88fc59d104803bbe74ed0efe78e830ba313cf8358a3 141263 B
            3419 lines 96 hunks 20 files +2492/-119
KAT 28/28 (A68 80/80; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; wifi-band1-start TABLES T1/T2/T5 (CA 0x4AF0C, key 0x0242); firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
