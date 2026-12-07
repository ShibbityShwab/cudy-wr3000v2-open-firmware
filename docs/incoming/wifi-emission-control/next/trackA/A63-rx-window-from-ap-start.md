# A63 - early RX arm+drain window scheduled from AP START (timeline rescue)

STATUS: host-only, not fired. Behavior change: with data_tx_notify_mode==2 only, the bounded early RX arm+drain window is now scheduled at AP START instead of the data_tx peer bind (first drain ~45-46 s, before the client associates ~50 s); plus read-only timeline diagnostics. params 109, no new param, no firmware change; default ntm=1 -> helper returns, no schedule/arm/drain, byte-identical.

## 1. Why
The A62 fire came within ~0.3 s of PASS-FULL: the work armed/drained from 57.87 s onward, but the peer-bind trigger at association (~57 s) was too late - by the first drain hostapd had already deleted the station (stations=0 added=1 deleted=1; rx frames=4 eapol=0 delivered=0 bad=4), so the eth delivery found no live station and the client failed the 4-way.

## 2. New trigger
hi5622_scan_op_start_ap(): right after c->ctx->ap_started = true (AP up / start_ap committed) it calls hi5622_data_tx_rx_early_start(c). The helper (hi5622_data_tx.c) requires data_tx_notify_mode==2 and rx_early_active==false, sets rx_early_left=120 / rx_early_first=true / rx_early_active=true, logs `data_tx: early rx window start ntm=2 (AP start -> bounded arm+drain)` and schedules the delayed work immediately (single instance). The peer-bind scheduling is retained only as a guarded fallback (!rx_early_active), so it cannot double-schedule. The work resets active at window end; hi5622_data_tx_remove cancels it.

## 3. Work behavior (unchanged)
First iteration arms via hi5622_dp_rx_arm_now: 0 -> `data_tx: early rx arm ok (ntm=2, before the client window)`; -EALREADY ignored; other errors ratelimited `early rx arm failed rc=...` while the bounded schedule continues. Then drains every 500 ms up to 120 iterations with the N1 fix rc>=0 and `data_tx: early rx_drain ok (drained=%d, left=%u)`.

## 4. Timeline diagnostics (read-only)
- `data_tx: early rx window start ntm=2` (AP start);
- `sta-ops: station added mac=<STA> t=<boottime>s (A63 timeline)` / `station deleted ...`;
- eth delivery success: `sta-ops rx eth: EAPOL-Key delivered pre-auth eapol_type=3 key_info=0x....`; failure: `sta-ops rx eth: drop reason=<no-sta|not-eapol|bad|dev-down> et=0x.... len=...` (ratelimited).

## 5. Expected dmesg timeline (round328 acceptance)
~45 s: `early rx window start ntm=2` -> `early rx arm ok` -> station added -> msg1 (hostapd) mirrored via class-5 direct -> client msg2 arrives -> early drains (500 ms) pick it WHILE the station exists -> `EAPOL-Key delivered pre-auth key_info=0x010a` -> hostapd received 2/4 -> msg3 mirror -> `received 4/4` -> `CTRL-EVENT-CONNECTED` (A33 connected=1 = PASS-FULL). Failure diagnostics: drop reason=no-sta means the drain still ran after the delete; reason=not-eapol means a non-Key ethertype reached the lane; dev-down/bad mean the netdev/skb step.

## 6. Residual risks
- Earlier arm safety [U]: the arm now happens ~45 s (AP start) with the same read-only validation; the rung's own dp_rx_arm later becomes -EALREADY (no double arm, no writes).
- Station-added timing: drains before association may find no completion (bounded/harmless); the window covers the client association at ~50 s and the 4-way at ~54-57 s.
- If AP start itself is late, the window still starts only after ap_started; the diagnostics make that visible.

## 7. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 434e81887832e2dc8910dca6c061c3e178c4764b1b7561699450ed2a6457da91 (2,111,296 B); strip-debug deploy 94cb42355feeec98b69b88b240722a0a981f87014c6b1e9825fb1f57b6bb3444 (646,980 B).
- KATs 116/116 .. A62 9/9 + new A63 10/10 (AP-start trigger, single instance, no peer-bind double schedule, timeline diagnostics, no writes); host harness 55/55; A55c guard PASS.
- Patch 0049: 5,131 B, 149 lines, 10 hunks, 4 files; forward/reverse identical; git apply --check OK.

## 8. Fire plan (round328-a63)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0, EAPOL_RX=1. One attended cold boot, no rmmod, recovery armed. Accept: the expected dmesg timeline; PASS-FULL = CTRL-EVENT-CONNECTED / A33 connected=1.
