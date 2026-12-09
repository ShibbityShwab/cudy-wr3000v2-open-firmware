# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round422/fix30; module acb4b799)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **acb4b799...** (2,297,724 B, 111 params); strip-debug deploy
**c3c66d83...** (714,892 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **30184cde...**, 143,213 B / 3460 lines / 96 hunks / 20 files, +2533/-119).

## 0. The -61 gate evidence and this amendment

Round421 smoke (fix28): A33 ap_ready=0 preattach=6; txclass `... g18r=2 g18rc=0 **gap=0 gaprc=-61
gapv=0**`; the green_ap arm dmesg line did not appear.  Round420 (healthy boot): same
`gap=0 gaprc=-61 gapv=0` yet the AP came up (beacons radiated).  So the arm gate's -ENODATA/-EAGAIN
condition is NOT equal to a dud: on those boots the arm function either never ran or refused early
because the band object/VAP was not valid yet (the getter returned the stale initial -ENODATA), so the
MAC arm was never posted when the boot actually needed it.

**Fix30:** the CLASS A green_ap arm is now attempted **twice (bounded, max 2 per start_ap)**:
* **first attempt** right after the fix26 G18 retry block (inside the start_ap sequence, before the
  G15c gate can abort the function) - this is where a dud boot can still arm;
* **second attempt** at the settled point after the band-start/G18/G15c block (the fix28 call site),
  only if the first did not post/verify;
* the attempts counter caps the total at 2 (no unbounded loop), each attempt is the same bounded
  single 0x0242 primary frame via the **phase-aware poster** (NOT `hi5622_frame_post`, preserving the
  TrackA-5 no-new-post census of 29 call sites), fail-closed (gate refusal posts nothing), with a
  20 ms post-arm re-read (VERIFIED when state[1]==2 or counter != 0);
* a gate refusal now RECORDS -EAGAIN in the rc decider (the stale -ENODATA is gone) and logs
  `green_ap CLASS A arm attempt N: gate not ready (bandobj=.. vap=0x..) - will retry later (bounded 2)`;
* deciders: **green_ap_posts / green_ap_attempts / green_ap_rc / green_ap_verified**, exposed in
  `txclass: ... gap=%u gaprc=%d gapv=%u gapa=%u` (gapa = attempts) + rate-limited dmesg.
No other behavioral change: fix21-29 behavior retained (fills, host-SME gate, guards, bounded retries,
A115, EAPOL carriers user=0, fix17 re-posts, fix26 G18 retry/txclass, fix27 mgmt dup), params 111, no
extra firmware/register writes beyond the bounded 0x0242 arm; CA 0x400392f0 / RC misc untouched.

## 1. Expected first-fire reads

1. **Dud-class boot:** dmesg `green_ap CLASS A arm attempt 1: gate not ready ...` (if early) then
   attempt 2 either posts `green_ap CLASS A arm posted ONCE (stock key 0x0242 sync start -> CA 0x4AF0C,
   33 B, module 0)` + `VERIFIED (state[1]=2 counter=1)`, or records the final gate refusal/post rc;
   txclass `gap=1 gaprc=0 gapv=1 gapa=2` on a successfully armed boot; `gapa>=1` proves the arm was
   attempted (previously gaprc=-61 meant "never attempted").
2. **AP comes up:** A33 `ap_ready=1 preattach=0`, beacons/ap_beacons rise (the round421 dud class
   disappears).
3. **Association chain:** client auth/assoc delivered (fix27 dup) -> hostapd_new_assoc_sta + EAPOL
   msg1 -> on a radiating boot A69 eapol_to_client>=1 (153-B FromDS) -> client msg 1/4 + msg2 ->
   hostapd msg 3/4 -> AP-STA-CONNECTED / AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED.
4. Discrimination: `gapa=1 gaprc=-EAGAIN` => both? (only one attempt ran because the sequence aborted
   before the second point) - band object/VAP still not valid; `gapa=2 gaprc=-EAGAIN` => both attempts
   refused (the arm cannot be posted in this boot state; inspect the band-obj/VAP evidence);
   `gap=1 gaprc=0 gapv=0` => committed but not yet reflected; `gaprc=-EALREADY` => already armed.

## 2. Implementation (patch 0088: 20 files, +2533/-119 lines, 96 hunks)

* hi5622_scan.c/.h (fix30): attempts counter + getter, early (post-G18-retry) arm attempt, guarded
  second attempt at the settled point, gate-refusal rc recording/log, bounded max 2.
* hi5622_scan.c/.h (fix26/28): bounded G18 config retry + green_ap CLASS A arm (0x0242 primary via the
  phase-aware poster), deciders/getters; data_tx `txclass:` line carries g18r/g18rc/gap/gaprc/gapv/gapa.
* hi5622_mgmt*.c/.h: ctl_fill builder, guards, mgmt_fill/mgmt_eapol/mgmt_dup lines, mgmt-path EAPOL
  carrier (user=0), bounded mgmt delivery duplication (fix27).
* hi5622_data_tx.c/.h + h2d_send.c + hi5622_frame_post.c/.h + hi5622_frames_api.h +
  hi5622_vapscan_provider.c + hi5622_band_start.c/.h: class-5 mirror/re-posts/state+txclass deciders,
  decoded 0x0242 arm builder/precheck.
* No new parameter; params 111; no extra firmware/register writes beyond the bounded 0x0242 arm.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **acb4b799c9c757178fba43b33dd52c0b4e5839d9aaa5f4511127861d4b78e60b 2297724 B**
  deploy   **c3c66d83425567ab3a32fae66908ffd4d3b03444d77a8a1448695e3ad016628e  714892 B**
* **FULL `run-kat.sh` all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks `KAT: PASS`, 0 FAIL**
  (log build/audit/a118fix30/fullkat.log); **TrackA-5 stock_setmac_once 87/87 PASS** (the no-new-post
  guard sees the accepted line's 29 `hi5622_frame_post(` call sites - the arm uses the phase-aware
  poster; census unchanged); A68 **81/81** (new fix30 guard + earlier guards), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 143,213 B, 3460 lines, 96 hunks, 20 files, +2533/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix30/.

## 4. Pins

new module  acb4b799c9c757178fba43b33dd52c0b4e5839d9aaa5f4511127861d4b78e60b 2297724 B 111 params
new deploy  c3c66d83425567ab3a32fae66908ffd4d3b03444d77a8a1448695e3ad016628e  714892 B
patch 0088  30184cdea812d71b3c25ef68764c9da955f38c408af8382fc1e7ac7afb5c77e2 143213 B
            3460 lines 96 hunks 20 files +2533/-119
KAT full 28/28 exit 0 (A68 81/81; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; wifi-band1-start TABLES T1/T2/T5 (CA 0x4AF0C, key 0x0242); firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
