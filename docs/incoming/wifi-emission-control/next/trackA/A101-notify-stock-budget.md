# A101 - stock-exact id22 notify wire + TX-sched handshake excluded from the per-load probe budget

STATUS: host-only; params 110; no new param; no firmware writes. Implements A100 decode fixes 1+2 (build/audit/a100-notify-ebusy-decode.md sha 75394a29...): the notify -EBUSY was our own H2D per-load probe budget, and our vendor notify wire differed from stock in hdr[3]/FB and body[2].

## Change 1: budget subtraction (h2d_send_logic.c h2d_gate_check_post)
- Was: `if (live->frames_sent >= live->budget) return H2D_GATE_BUDGET;` - the 8/load per-idea budget was consumed by ctx_create+txq_sync+txq_addr+switch+4 notifies (8/8), so the 5th id22 hit budget_exhausted -> h2d_gate_errno default -EBUSY; h2d_status refused=32. The four earlier id22 were delivered/consumed.
- Now: `if (live->frames_sent - live->tx_sched_switch_sent - live->tx_sched_notify_sent >= live->budget) return H2D_GATE_BUDGET;` - the A38/A40 TX-schedule handshake (one switch + up to H2D_TX_SCHED_MAX_NOTIFY notifies per load) is explicit protocol traffic, not a probe, so it no longer charges the probe budget; normal probe frames still get their 8. The 8/load DUP_TX_SCHED_NOTIFY cap and errno mapping are unchanged (real oversends still -EBUSY/EPERM as before).

## Change 2: stock-exact per-post notify wire (h2d_send_logic.c)
- Vendor notify payload is now 8 all-zero bytes (was `00 00 01 00 00 00 00 00`); the per-post notify no longer carries the WAL cfg-req body[2]=1 force variant. No separate force path exists in the tree, so nothing else changed.
- The vendor notify h2d_build_raw() call now passes FB=1: dst=0, fa=0, fb=1, fc=0.
- Resulting exact 20-B wire, byte-identical to the stock capture (build/stock-session/capture/h2d-trace2.log, 7 frames):
  `00 01 00 01 14 00 22 00 00 00 5a 5a | 00 00 00 00 00 00 00 00`
  (A39 direct-shape notify H2D_MSG_TX_SCHED_NOTIFY unchanged: payload 00 00 01 00 01 00 00 00.)

## Tests / pins
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110): module b4626d73dfbcd6476b419a0eb89efc05635a003c21cec18530085a2821250935 size 2163332; deploy c3892f87dfe82b502b15e60bd360c9dd72d3d1787faf626d2c50459143ac3300 size 658040.
- KAT suite KAT_RC=0 (19/19 blocks, incl. the new A101 source guard for the zeros payload, FB=1 call and budget subtraction); host harness 55/55 PASS (A49 pin updated: want_vendor zeros + wire[3]==1 in the existing id check, same check count).
- Patch 0070: 2018 B, 51 lines, 3 hunks, 1 file (h2d_send_logic.c); sha 99402ba800daa37106751f932ba084d819f87594db6ad97b3dc1e6934789ba44; forward/reverse identical + git apply --check OK.

## Expected fire evidence
- Kick row: err no longer -EBUSY; notifies rise with each user-keyed post up to the 8/assoc cap without budget refusals; h2d_status refused stops growing for id22.
- Stock-shape id22 on the wire (FB=1, zero body) delivered per post; DTX posts/completed advance; monitor shows our-BSSID FromDS data (MAC-built header + Protected + CCMP); client link RX rises; ping both ways.

## Caveat (decode [I], must be noted)
This gate did not block the first four notifies, and the scheduler was already submitting (submit 22264->22679, +415) while state=0x0 meant the last call hit the silent (req+0x22 & 0x3f80)==0 per-user-count skip. If ping still fails after A101, the next decode target is the HAL request-build user-count/uid source (class-1 builder 0xec8a8 -> assembler FUN_000ef2a8: per-TID pending bytes, 0x320 current-user MAC, user flags +0x96/+0x44), not more notify variants. F2 cadence removal from A100 is kept.