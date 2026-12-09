# A118-fix - WPA3-SAE bring-up in ap_mlme=2 HOST USERS-SPACE AP-SME mode (patch 0088, amended for round418/fix26; module b5c9c8f2)

STATUS: host-only driver change (NO firmware/device/box contact).  Base tree = A118 (module
6de1b06c...).  Current module **b5c9c8f2...** (2,291,088 B, 111 params); strip-debug deploy
**abd2f146...** (711,152 B).  NO new module parameter; params 111; ap_mlme=0/1 + WPA2 unchanged.
Patch 0088 (sha **f662165d...**, 133,567 B / 3223 lines / 94 hunks / **20 files**, +2310/-119;
hi5622_scan.c/.h join the patch for the bounded start_ap retry).

## 0. Two bench-driven needs and this amendment

**(A) AP-START dud rate.**  start_ap fails on some boots with

    cfg80211: start_ap beacon_static: ap_cfg staged - G18 timeout after 300 ms
    (no config_syn response; out0=0x00000000)

and hostapd rc=1 (A33 ap_ready=0, preattach=6).  The G18 observation (the ap_cfg's chained
config_syn D2H ack) is evidence-only today; the dud costs the whole boot.

**(B) RADIATING vs SILENT EAPOL boot class.**  The direct-eapol deciders are IDENTICAL between the
radiating round416 attempt2 and the silent round417 attempt3:

| fire | A69 | direct-eapol deciders |
| --- | --- | --- |
| round416 attempt2 | **RADIATING** | mirrored=5 post_ok=5 post_committed=11 fallback_reposts=6 post_state clean ring identical last_enq_len=153 |
| round417 attempt3 | silent | mirrored=5 post_ok=5 post_committed=11 fallback_reposts=6 post_state clean ring identical last_enq_len=153 |

So the difference is in firmware/MAC TX state that the driver was not sampling.

**Fix26:**
1. **Bounded start_ap G18 retry (A):** when the G18 gate times out during start_ap (before
   AP-ENABLED), the driver now re-posts the AP config frame group (ap_ssid/ap_auth/ap_cfg) at most
   **twice** (explicit bounded retransmissions of idempotent config frames - committed-safe, no
   unbounded loop), re-runs the bounded G18 observation after each, and exposes
   **start_ap_retries / start_ap_retry_rc** deciders (scan.c getters).  A successful retry logs the
   normal "G18 wait" line and the sequence continues; the retry itself is logged per attempt.
2. **Compact `txclass:` boot-class deciders (B):** a read-only line in the data-tx status output
   sampled for the EAPOL-carrier comparison:

       txclass: prb=%u ring=%u/%u done=%u ev=%u prio=%u g18r=%u g18rc=%d

   prb = A112 DP-probe state; ring = bound-user DP MSDU ring rptr/wptr; done = TX-done/completed
   count; ev = D2H 0x01F3 config-syn event count; prio = A107 H2D priority window active; g18r/g18rc =
   the bounded start_ap G18 retry count and last rc.  Together with the existing direct-eapol post
   deciders this lets a fire separate radiating vs silent boots from box-out alone.
   Everything else stays: fix21/21b/21c/21d/22 fills, host-SME gate, body guards, bounded 3-attempt
   pre-commit retries, A115 committed-safe, fix17 extended re-posts, user=0 (fix24 revert),
   parity/params 111, no extra firmware/register writes.

## 1. Expected first-fire reads

1. **AP-start:** no G18-timeout dud; on a would-be dud boot the log shows `start_ap G18 retry 1/2:
   AP config frame group re-post rc=0 posted=N` and then the normal `G18 wait` line; A33
   ap_ready=1, preattach=0.  `txclass: ... g18r>0 g18rc=0` confirms a retried boot.
2. **Boot-class separation:** on every boot the `txclass:` line is present; compare prb/ring/done/ev/prio
   between a radiating and a silent boot (the direct-eapol deciders are identical, so the difference
   must show here or below the driver - e.g. done/ring advancing on radiating boots only).
3. **WPA3 chain on a radiating boot:** A69 eapol_to_client>=1 with a 153-B FromDS EAPOL; client logs
   EAPOL-Key msg 1/4 and sends msg2; hostapd msg 3/4; 4-way -> AP-STA-CONNECTED, AUTHORIZED found=1,
   client CTRL-EVENT-CONNECTED, A69 protected mgmt.
4. Discrimination: g18r>0 && g18rc!=0 => the retry post itself failed (H2D gate); g18r=0 but dud =>
   the timeout path was not reached (check ap_cfg staged order); txclass identical across radiating vs
   silent => the difference is outside these samples (next: MAC TX-done/reap decode or the firmware
   TXQ/DDM state).

## 2. Implementation (patch 0088: 20 files, +2310/-119 lines, 94 hunks)

* hi5622_scan.c/.h (fix26): G18 gate returns whether the ack was seen; start_ap re-posts the AP config
  frame group at most twice on timeout with bounded 20 ms spacing and re-observes; counters/deciders
  `hi5622_scan_g18_retries / hi5622_scan_g18_last_rc` + getters; dmesg retry lines.
* hi5622_data_tx.c: `txclass:` compact boot-class deciders line (probe state, DP ring rptr/wptr,
  done count, 0x01F3 events, H2D priority, G18 retry deciders).
* hi5622_ap_mlme_logic.h/.c, hi5622_cfg80211.c, hi5622_ap_mlme.c, hi5622_sta_ops.c, hi5622_rx_parse.c:
  host-SME mode glue (fixes 1..17).
* hi5622_mgmt_logic.h/.c + hi5622_mgmt.c/.h: per-frame ctl_fill builder, guards, mgmt_fill/mgmt_eapol
  short lines, mgmt-path EAPOL carrier (user=0 per fix24).
* hi5622_data_tx.h + h2d_send.c + hi5622_frame_post.c/.h + hi5622_frames_api.h + hi5622_vapscan_provider.c:
  class-5 mirror, re-posts, state deciders, ctl_fill passthrough.
* No new parameter; params 111; no extra firmware/register writes beyond the bounded start_ap retry.

## 3. Tests / pins

* Clean builds byte-identical: CC=64, warnings=0, errors=0, ALL GATES PASS, params=111,
  vermagic 6.18.60 SMP mod_unload ARMv7 p2v8.
  module   **b5c9c8f2c03ff566ae2d4af24875457f32b010b32470cb4b8b829957dab60bf0 2291088 B**
  deploy   **abd2f146f20b3775c2abc44cf7e18e2a5bf8eee39ca399cd856995c045a5036f  711152 B**
* KAT: 28/28 blocks PASS; A68 **78/78** (new A118-fix26 guard: bounded G18 retry loop (max 2) +
  counters/getters + txclass line; scan.c slurped), A60 PASS, A56 24/24.
* Host harness: 55/55 PASS.
* Patch 0088: 133,567 B, 3223 lines, 94 hunks, 20 files, +2310/-119; forward/reverse identical
  (git apply --check/apply/-R) - build/audit/a118fix26/.

## 4. Pins

new module  b5c9c8f2c03ff566ae2d4af24875457f32b010b32470cb4b8b829957dab60bf0 2291088 B 111 params
new deploy  abd2f146f20b3775c2abc44cf7e18e2a5bf8eee39ca399cd856995c045a5036f  711152 B
patch 0088  f662165d0af3f93a7135d776d99bb32a928085ad6dcbd7ea2517f77c3f9cddf1 133567 B
            3223 lines 94 hunks 20 files +2310/-119
KAT 28/28 (A68 78/78; A60 PASS; A56 24/24); harness 55/55.
References: A118 report; A27-auth-rsp-tx-decode; A55f/A55g/A55h/A55j/A59/A60/A96/A99/A103/A107/A110/
A111/A112 reports; firmware F1b sha bac39a19; box hostapd full/mbedtls sha fef44f3b; hostapd
2026.08.07~831364bf.
