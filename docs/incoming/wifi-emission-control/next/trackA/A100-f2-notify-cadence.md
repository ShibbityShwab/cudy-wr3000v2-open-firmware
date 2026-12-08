# A100 - F2: restore the vendor g0/id22 notify cadence (remove the A40 DP-rptr early stop)

STATUS: host-only; params stay 110; no new param; no firmware writes. Implements F2 from build/audit/a98-ap-data-context-decode.md section 4 (sha cb0d0f89...) on top of A99 (0x320 user-MAC post confirmed at band_ctx=6/0 band_ctx_320=2, 0 refused, but still no air).

## Finding (F2)
The firmware TX scheduler FUN_0008f120 is called by the g0/id22 notify handler (CA 0x8F668); the g0/id23 switch (CA 0x8D4BC) only sets band+0xDF0/0xDF1 and runs a diagnostic. Our A40 per-push notify mode stopped early: after the switch, `if (d->peer_bound && hi5622_dp_tx_data_poll_user(...) == 0 && r > 0u) { d->kick_phase = 3u; d->notify_pending = 0u; return; }`. The DP user-ring rptr advances even when the firmware builds no request, so this permanently disabled the notify cadence (A99 fire: kick switch=1 notifies=0).

## Change (hi5622_data_tx.c, hdtx_kick_work mode-1 only)
- REMOVED the A40 early-stop block (the r>0 -> phase 3 / notify_pending=0 return).
- Kept the vendor cadence unchanged otherwise: one g0/id23 switch per association (kick_switch_sent), then one g0/id22 notify per pending user-keyed post (`notify_pending`), bounded by H2D_TX_SCHED_MAX_NOTIFY (8/association), the 32-attempt cap (kick_attempts) and the HDTX_KICK_DRAIN_MS reschedule drain; the direct-vs-vendor notify choice via H2D_TX_SCHED_DIRECT_FLAG_CPU is untouched. When notify_pending reaches 0 the cadence stops naturally (no reschedule).
- Unchanged: 0x320 post, payload/ctl/TXE/ring/TXQ publish, user_add/0x0078/0x07D5, mirror, protect/peer logic, all other lanes, params (110).
- Witness: the existing kick row already prints switch/frames/notifies/pending/phase/err (no new field needed); the expected fire shows switch=1 and notifies rising with each user-keyed post and no early phase-3.

## Tests
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110).
- KAT suite KAT_RC=0 (19/19 blocks); host A49 harness 55/55 PASS.
- Patch 0069: 1 file (hi5622_data_tx.c); forward/reverse identical + git apply --check OK.

## Expected fire evidence
- Kick row: switch=1, notifies rising per user-keyed post, no early phase-3 (bounded by 8/assoc and 32 attempts).
- DTX posts/completed advance; monitor shows our-BSSID FromDS data (MAC-built header + Protected + CCMP); client link RX rises; box ping replies / ping both ways.

## Diff summary
Removed 7-line A40 early-stop block in hdtx_kick_work (replaced with an A100/F2 comment explaining the vendor cadence); no other logic/counters changed.

## Pins
module 060ac51631e99dd5f937a151ebc435b13843ec47a09163311fb03cf2e9c4549d size 2163244 params 110
deploy b9e66e4134b91bfdbead18983b843dfce7fdf85685083e688046b8cb61d61962 size 657976
patch 0069 f2a7d691af1128767a718f43522898f8e02182e1b710dc7dcdd9d9ed2dcd210a size 1042 B lines 25 hunks 1 files 1