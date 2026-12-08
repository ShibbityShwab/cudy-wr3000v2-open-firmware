# A102 - per-post g0/id22 notify cadence (the A101 HAL-request decode fix)

STATUS: host-only; params 110; no new param; no firmware writes. Read: build/audit/a101-hal-req-user-count-decode.md sha dfd59118... [V]. The missing input was timing, not a new frame: the stock post-path g0/id22 notify must follow the ACTUAL data posts; our A101 fire spent all 8 notifies in the early kick burst (t=95.6-98.3 s) before association/data, so the firmware TXQ pump/scheduler never ran at the host-triggered builds.

## Decode findings applied
- (a) u16[req+0x22]&0x3f80 is the class-1 HAL request filled-entry tally (cleared CA 0xEF2CC-0xEF2D4, set at CA 0xEE5DE by the per-(uid,TID) filler FUN_000ee4d4, tested CA 0x8F2CE-0x8F2D6); it becomes 1 only when the assembler FUN_000ef2a8 finds per-TID pending bytes nonzero / validity / AC-flow conditions.
- (b) our TXQ publish is vendor-identical (fw-RAM rows user 1 cnt 4 / bytes 0x20C).
- (c) the 0x167954 table is DMA-copied by the pump FUN_0008d19c from the host 0x2524-B TXQ table (devva via g0/id1 0x0320 txq_addr_sync, implemented).
- (d) WHAT WAS MISSING: the stock post-path g0/id22 notify after each data post (our notifies burst before data).
- (e) A100 state=0x0 was the FUN_000961b6 binding-failure path (log 0x34a) [U], not the count==0 path.

## Changes (patch 0071)
1. hi5622_data_tx.c hdtx_kick_work (mode-1): replaced the up-to-8-frame drain loop with EXACTLY ONE stock g0/id22 per work pass (vendor shape from A101: hdr 00 01 00 01 14 00 22 00 00 00 5a 5a + 8 zero body bytes; direct-vs-vendor choice unchanged); decrement notify_pending, re-schedule after HDTX_KICK_DRAIN_MS while pending>0 and caps allow; switch-first ordering and kick counters unchanged. The post site already arms one notify_pending per successful user-keyed DP ring post (A40 block, peer_bound-gated) - kept as the per-post arm point (no xmit-time H2D call).
2. h2d_send_logic.h: H2D_TX_SCHED_MAX_NOTIFY 8u -> 32u (absolute per-load cap) so per-post notifies are not dropped; gate in h2d_send_logic.c uses the macro unchanged, the 0x0320 txq_addr dedup and the A101 budget exclusion (handshake frames not charged to the probe budget) are unchanged; g0/id23 switch still once per association.
3. hi5622_data_tx.c data_tx_status: new read-only row (gated like other fw-RAM witnesses, fail-safe): `data-tx fw-decide: fw-pending=0x%08x/0x%08x fw-usermac=%pM fw-valid0=%u fw-class=0x%08x uid=%u band=%u vap=0` - per-TID pending bytes u32 at 0x167954+0x2524*band+0x524+0x40*uid+0x20 (+4), cfg-0x0320 MAC at 0x1A8480+band*0x380+0xA4 (alias 0x1A8524 band0/vap0), TID0 validity byte at 0x1A8480+band*0x70+0xAE (alias 0x1A852E), class selector 0x1A6C1A.
4. No change to: DP payload/len/TXE ctl, 0x320 cfg-param post, g0/id1 0x0320 txq_addr_sync, user_add/0x0078/0x07D5, mirror, protect/peer logic, other lanes.

## Tests / pins
- Two clean builds byte-identical (CC warnings=0, ALL GATES PASS, params=110): module 0a198cc24215bb0028f7236f039846a116ccc2bf41ced48a216a8422d7c9dba6 size 2164212; deploy 184f278f81fa6ad92d8be7f062dba9b21ef253148806836d62b7fbe709ba0d85 size 658540.
- KAT suite KAT_RC=0 (19/19 blocks, incl. A102 guard: one-notify-per-pass comment/code, cap 32, fw-decide row); host harness 55/55 PASS.
- Patch 0071: 3770 B, 87 lines, 4 hunks, 2 files (hi5622_data_tx.c, h2d_send_logic.h); sha c250c12db6420709336e9e6bb3f31582c4988bda061aece1b4793d10bec55c9c; forward/reverse identical + git apply --check OK.

## Expected fire evidence
- kick row: notifies rise one per post pass, pending follows posts, no early pre-assoc burst, err not -EBUSY; switch once per association.
- fw-decide row: fw-pending nonzero for uid1/tid0 after a post, fw-usermac = the STA MAC, fw-valid0=1, fw-class=0x... - proving the pump/tally state.
- DTX posts/completed advance; monitor shows our-BSSID FromDS data (MAC-built header+Protected+CCMP); client link RX rises; box ping replies / ping both ways.
- If fw-pending stays 0 while fw-usermac/valid are right, the next decode target is the class-1 request builder 0xec8a8 -> assembler FUN_000ef2a8 input chain (per-TID pending source), not notify frames.

## Pins
module 0a198cc24215bb0028f7236f039846a116ccc2bf41ced48a216a8422d7c9dba6 size 2164212 params 110
deploy 184f278f81fa6ad92d8be7f062dba9b21ef253148806836d62b7fbe709ba0d85 size 658540
patch 0071 c250c12db6420709336e9e6bb3f31582c4988bda061aece1b4793d10bec55c9c 3770 B lines 87 hunks 4 files 2