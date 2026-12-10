# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round425/fix33; module f7f0a70f)

STATUS: host-only driver change (NO firmware/device/box contact; fix33 is READ-ONLY instrumentation -
no writes, no firmware patch, no unbounded polling).  Base tree = A118 (module 6de1b06c...).  Current
module **f7f0a70f...** (2,300,084 B, 111 params); strip-debug deploy **3ad8be78...** (715,568 B).
NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.  Patch 0088 (sha **f67b59e0...**,
147,763 B / 3568 lines / 96 hunks / 20 files, +2641/-119).

## 0. The emission-gate evidence (radiating vs silent) and this amendment

The WPA3 lane's systemic blocker is the boot-class MAC emission gate: posted DATA-class EAPOL frames
are suppressed on most boots while MGMT frames radiate.

| fire | client | hostapd | A69 | post-level deciders |
| --- | --- | --- | --- | --- |
| round423 fire 1 | SAE auth+assoc complete (assoc_req STA=14:ac:60:46:83:9d capab_info=0x1431 listen=5 seq=0x40) | EAPOL Message 1/4 PMKID from SAE x4 | **eapol_to_client=0** | posts/committed normal; carrier silent |
| round424 attempt2 | A33 PARTIAL-TX "EAPOL posts exist but msg1 did not complete" | msg1 x? | eapol_posts=3 eapol_tx=0 msg1=0 | post_ok=4 post_committed=10 fallback_reposts=6 e2e{ring=0/2 done=0 ev=15} |
| round416 attempt2 (RADIATING ref) | - | - | **eapol_to_client=2 fromds_client=2 min=max=155** | post_ok=5 post_committed=11 fallback_reposts=6 |

The post-level deciders are identical between radiating and silent boots up to what was visible, so the
difference lies in MAC/firmware DATA-class emission state.

**Fix33 (READ-ONLY):** a new read-only sampler exposes the already-decoded MAC gate state at each direct
EAPOL post:
* `hi5622_scan_gate_sample()` (hi5622_scan.c) resolves the runtime mctx exactly like the band-start
  read state (module-table slot0 + base -> `hi5622_beacon5g_mctx_ca`) and reads, read-only:
  **u32[mctx+0x0C]** (the A2 gate word), **u8[mctx+0x0E]** (G12: 1 = the 0x0242 may arm),
  **bandobj = u32[mctx+0x4B8]**, and **u8[bandobj+0x14D0+1]** (ARM/start marker; 2 = armed),
  u8[+4] (VAP index; 0xFF = no bound VAP) and the start counter u32[+0x64].
* Sampled ONCE per committed direct post (no polling, no writes) into the mirror witness and exposed as
  a compact suffix on the **direct-eapol** row:

      mac{arm=%u g12=%u gate=0x%08x cnt=%u}

  (arm = MAC started marker, g12 = G12 byte, gate = mctx+0x0C word, cnt = start counter), next to the
  existing `e2e{ring=%u/%u done=%u ev=%u}` (bound-user DP ring rptr/wptr, TX-done, 0x01F3 count).
  The txclass line keeps the boot-class values (prb/ring/done/ev/prio/g18r/g18rc/gap/gaprc/gapv/gapa).
Everything else unchanged: fix21-32 behavior (fills, host-SME gate, body guards, bounded retries, A115,
fix17 re-posts (12/fire), EAPOL carriers user=0, fix26 G18 retry/txclass, fix27 mgmt dup, fix28/30
green_ap arm), params 111; the arm still uses `hi5622_frame_post_phase` (29-call-site census kept).

## 1. Exact new decider fields (direct-eapol row)

* `mac{arm=%u g12=%u gate=0x%08x cnt=%u}` - READ-ONLY MAC DATA-class emission-gate snapshot at the
  last direct post: ARM/start marker (2 = armed), G12 byte, mctx+0x0C gate word, band start counter.
* existing `e2e{ring=%u/%u done=%u ev=%u}` - bound-user DP MSDU ring rptr/wptr, TX-done count,
  D2H 0x01F3 count at that post.
* existing txclass `... gap=%u gaprc=%d gapv=%u gapa=%u` + g18/gapa green_ap deciders.

## 2. Expected first-fire reads (round425)

1. Every boot prints the direct-eapol `mac{arm=.. g12=.. gate=0x........ cnt=..}` and
   `e2e{ring=../.. done=.. ev=..}` at the msg1 post(s).
2. **Compare a radiating vs a silent boot:** expect a gate signature difference (e.g. arm=2/g12=1/gate
   word vs arm!=2/g12!=1/lower gate bits, or ev/ring/done divergence).  The round424 silent sample
   already reported e2e{ring=0/2 done=0 ev=15}; a radiating boot's mac/e2e suffix is the comparison
   target.
3. If the gate fields are identical across boots too, the emission gate is downstream of these words
   (MAC TXQ/DDM scheduler state) - the next fix round targets that decode (a separate change).
4. On a radiating boot: A69 eapol_to_client>=1 (153-B FromDS; round416 min=max=155) -> client msg 1/4 +
   msg2 -> hostapd msg 3/4 -> AP-STA-CONNECTED / AUTHORIZED found=1 / client CTRL-EVENT-CONNECTED.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **f7f0a70f987c7fe7a397dad44ae9467b28272064200c532f4d99be30ee8dd691 2300084 B**
  deploy   **3ad8be787a02554475f478836c04808e8b8346f4cf5ace3a360a7877d7df1e75  715568 B**
* **FULL `run-kat.sh` all 28 blocks: exit 0 (FULL_KAT_RC=0), 28/28 blocks `KAT: PASS`, 0 FAIL**
  (log build/audit/a118fix33/fullkat.log); **TrackA-5 stock_setmac_once 87/87 PASS** (29-call-site
  census held); A68 **83/83** (new fix33 guard + earlier), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 147,763 B, 3568 lines, 96 hunks, 20 files, +2641/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix33/.

## 4. Pins

new module  f7f0a70f987c7fe7a397dad44ae9467b28272064200c532f4d99be30ee8dd691 2300084 B 111 params
new deploy  3ad8be787a02554475f478836c04808e8b8346f4cf5ace3a360a7877d7df1e75  715568 B
patch 0088  f67b59e0228ea4c84534471703e4f9d3b0e852cf2485eb3964cea5150ec98e47 147763 B
            3568 lines 96 hunks 20 files +2641/-119
KAT full 28/28 exit 0 (A68 83/83; A60 PASS; A56 24/24; TrackA-5 87/87); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; wifi-band1-start TABLES T1/T2/T5 (CA 0x4AF0C, key 0x0242); firmware F1b sha
bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd 2026.08.07~831364bf.
