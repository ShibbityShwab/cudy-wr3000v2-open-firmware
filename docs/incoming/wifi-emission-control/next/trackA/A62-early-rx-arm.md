# A62 - early-drain work arms the RX bank itself (client-window rescue)

STATUS: host-only, not fired. Behavior change: with data_tx_notify_mode==2 only, the bounded early-drain work now arms the read-only RX bank on its first iteration before draining; plus the N1 log fix (drain success is rc>=0, the store returns count). params 109, no new param, no firmware change; default ntm=1 -> byte-identical (no arm, no drain work).

## 1. Why
The A61 RX fix never got its chance: the rung's dp_rx_arm store only runs in the late keepalive/RX block (~155 s), after the client 4-way window (54-57 s) and after hostapd deletes the station (57.59 s). The early-drain calls at ~60-63 s were all REFUSED with 'dp_rx_arm has not validated the live bank in this load', so the drain consumed the 4 msg2 frames LATE when hsop_sta_find failed -> bad++ (rx frames=4 eapol=0 delivered=0 bad=4) and the EAPOL-eth delivery never saw a live station.

## 2. Fix
1) hi5622_dp_rx_arm_now(ctx) helper: exactly the sysfs store body (bound/failed/rx_failed/armed/-EALREADY, rx_enable=0 fail-closed, windows+armed gate, ring pointer checks, live-bank read-only validation incl mask/15-bit idx depth, sets rx_armed + snapshots, logs the same two DP rx_arm lines, same arm_refuse log). The sysfs store now delegates: sysfs_streq('1') then hi5622_dp_rx_arm_now(); success returns count, failure rc (no behavior change).
2) The early-drain work (ntm==2 only) on its FIRST iteration arms the bank: rc==0 -> 'data_tx: early rx arm ok'; -EALREADY ignored; other rc -> ratelimited 'data_tx: early rx arm failed rc=...' and the bounded schedule continues (no spam). Then it drains every 500 ms up to 120 iterations.
3) N1 fix: hi5622_dp_rx_drain_store returns (ssize_t)count (1 on success); the ok line is now logged for rc >= 0 and prints 'data_tx: early rx_drain ok (drained=%d, left=%u)'. Cancels on remove unchanged (poll/kick/rx_early/rate_probe/mirror).

## 3. Expected dmesg / rows (round327 acceptance)
- `data_tx: early rx arm ok (ntm=2, before the client window)`;
- `data_tx: early rx_drain ok (drained=1, left=...)` during the 4-way;
- `sta-ops rx eth: EAPOL-Key delivered pre-auth eapol_type=3 key_info=0x010a` then `0x030a`;
- `sta-ops wire: rx frames>=2 eapol>=2 delivered>=2 dropped=0 bad=0`;
- hostapd received 2/4 -> sent 3/4 (mirrored) -> received 4/4 -> `CTRL-EVENT-CONNECTED` (A33 connected=1 = PASS-FULL); direct-eapol mirrored>=5.

## 4. Residual risks
- Earlier arm safety [U]: the helper runs the same read-only validation as the sysfs store but ~90 s earlier in the load (right after the peer bind); the rung's own arm may then be a no-op (-EALREADY) - no double arm, no writes.
- Station-added timing: the work starts at the peer bind; if the station/authorization lands later the first drains may find no completion (harmless, bounded).
- Self-arm means the driver now arms the RX lane as a side effect of ntm==2 (gated, default off); all other lanes/gates unchanged.

## 5. Verification
- Two clean builds byte-identical: CC=63 warnings=0 errors=0, ALL GATES PASS, params=109. Module 900955195047a17cea9c91199673b9448ed291b3baef8ead4eb38b4343e05aa4 (2,105,768 B); strip-debug deploy 9ce46642da2d15b4d5a3d9d817cdf0c0301c6b1f5a27b954b8f96c5b44c56bee (645,024 B).
- KATs 116/116 .. A61 15/15 + new A62 9/9 (helper/store parity, work arms once, rc>=0 logging, bounded/gated schedule, no writes); host harness 55/55; A55c guard PASS.
- Patch 0048: 4,791 B, 130 lines, 7 hunks, 3 files; forward/reverse identical; git apply --check OK.

## 6. Fire plan (round327-a62)
Line: A55f package (urie=5, rate_probe=2, rate_vector_cfg=1, 109 params) + this module, DATA_TX_NOTIFY_MODE=2, MGMT_CTL_PARITY=0, EAPOL_RX=1. One attended cold boot, no rmmod, recovery armed. Accept: the expected dmesg/rows above; PASS-FULL = CTRL-EVENT-CONNECTED / A33 connected=1.
